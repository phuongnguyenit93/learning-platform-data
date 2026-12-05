# Offsets and Acknowledgments

In Kafka, consumers read messages by partition and track progress using an **offset**. In an application, acknowledgment typically means confirming that a record has been processed so the consumer can commit the corresponding offset. Understanding the relationship between business processing, acknowledgment, and offset commits helps prevent two serious bugs: acknowledging too early and losing business side effects, or acknowledging too late and causing messages to be redelivered and create duplicates.

With Spring Modulith, application events enable modules within the same application to communicate through event contracts; the Event Publication Registry tracks publications to listeners via the framework's mechanism. When events are externalized through a Kafka adapter, Kafka brings its own consumer group and offset mechanism. Spring Modulith's publication state, the producer's send acknowledgment, and Kafka's offset commit are distinct milestones that must be observed at each stage.

## 1. Offsets as the Read Position in a Partition

Kafka stores messages in partitions of a topic. Each record in a partition has an increasing offset. The offset identifies a record's position within that partition; it is not a global event ID and does not by itself prove business processing succeeded.

A consumer group maintains one committed offset per partition it owns. The committed offset typically represents the **position of the next record to read**. Therefore, if the record at offset `42` has been processed and acknowledged, the consumer commits offset `43`.

For example, a topic has two partitions:

| Partition | Records Read | Committed Offset | Next Read Position |
| --- | --- | --- | --- |
| `orders-0` | 40, 41, 42 | 43 | 43 |
| `orders-1` | 17, 18 | 19 | 19 |

Offsets represent a consumer group's progress per partition. Two independent consumer groups can read the same topic at different offsets. When a group restarts or receives partitions after a rebalance, Kafka uses the group's committed offset to determine where to resume reading.

Kafka does not delete individual records upon consumer acknowledgment. Records remain retained according to the topic's retention policy; committing an offset only updates the consumer group's read progress. Consequently, other consumer groups can still read the same data, and the current group can reset offsets if operational policy permits.

## 2. Distinguishing Producer Acknowledgments from Consumer Acknowledgments

From publisher to consumer, there are at least two types of acknowledgments:

| Acknowledgment | Emitted By | Meaning |
| --- | --- | --- |
| Producer acknowledgment (`acks`) | Kafka broker responding to producer | The broker received and confirmed writing the record according to producer/broker configuration. |
| Consumer acknowledgment/offset commit | Consumer or listener container | The consumer group's processing progress has been recorded so reading can continue. |

Producer `acks` does not prove a consumer has processed the message. Conversely, a consumer committing an offset does not prove the producer wrote the message with the durability required by the business. Be explicit about what each side confirms.

On the producer side, `acks=all` instructs the broker to wait for acknowledgment from replicas currently in the in-sync replicas set per cluster configuration; `min.insync.replicas` and replication factor affect fault tolerance. `acks=0` does not wait for broker confirmation, whereas `acks=1` waits for the leader's confirmation. These options affect durability and latency, not consumer delivery guarantees.

On the consumer side, committing an offset updates group progress. If the consumer commits the offset before writing to the database, the process might stop after the offset commit but before the business commit; the record will not be re-read from the old position and the business effect can be lost. If the consumer commits the database first and stops before committing the offset, the record may be re-read and create a duplicate. Thus, at-least-once consumers typically process business logic first, commit the offset afterward, and guard against duplicates with idempotency.

## 3. Consumer Groups and Partition Assignment

Within a consumer group, each partition is assigned to only one consumer member at a time. Multiple partitions can be processed in parallel by different members. If there are more members than partitions, some members receive no partitions.

When a member joins or leaves the group, Kafka may perform a rebalance to redistribute partitions. Rebalances can occur during deployments, scaling, lost consumer heartbeats, or excessively slow processing. During a rebalance, partitions may be revoked and handed to other members.

A common scenario:

1. Consumer A reads the record at offset `42`.
2. A writes business data to the database and commits the transaction.
3. A stops before committing offset `43`.
4. After a rebalance, consumer B receives the partition and re-reads offset `42`.
5. B reprocesses that record.

This is valid redelivery under at-least-once semantics. The consumer must be idempotent so re-reading does not create another reservation, invoice, or other business side effect.

Record processing time must align with poll/heartbeat settings and consumer processing limits. If a listener holds a record for too long, the group may consider the member dead and rebalance. For long-running tasks, consider splitting the work, tuning poll limits sensibly, or moving to a controlled worker model; do not raise timeouts blindly.

## 4. Auto-Commit vs. Application/Container-Managed Offsets

The Kafka consumer has an auto-commit offset mechanism. If `enable.auto.commit` is enabled, the client may commit offsets periodically without waiting for the application to confirm each record has finished. This easily leads to lost business effects if processing takes longer or fails after the offset has already been committed.

With Spring Kafka, it is generally best to let the listener container manage commits and explicitly set `enable.auto.commit=false`. The container coordinates listener invocations with an acknowledgment mode to decide when offsets are committed. Check the actual configuration of `ConcurrentKafkaListenerContainerFactory`, consumer properties, and the transaction manager; do not rely on defaults from a different version.

Common acknowledgment modes in Spring Kafka include:

| Ack Mode | General Behavior | Notes |
| --- | --- | --- |
| `RECORD` | Commits offset after each individual record finishes listener processing. | Useful for per-record confirmation; still consider transactions and listener errors. |
| `BATCH` | Commits offset after all records in a poll batch finish processing. | One failure can affect batch progress; the container handles it per error handler configuration. |
| `TIME` / `COUNT` / `COUNT_TIME` | Commits when a time interval or record count threshold is met. | Can improve throughput, though it widens the window of uncommitted records. |
| `MANUAL` | Listener calls `Acknowledgment.acknowledge()`; container manages commits per mode. | Must call acknowledge only after durable processing succeeds. |
| `MANUAL_IMMEDIATE` | Requests an immediate commit when acknowledge is called on the consumer thread. | Requires understanding thread ownership and transaction/commit configuration. |

Mode names and behavioral details can vary by Spring Kafka version. Choose a mode matching processing requirements, then verify with integration tests on the exact version and configuration in use.

## 5. Acknowledging After Business Transaction Commit

With at-least-once semantics, the rule is to acknowledge a record only after business side effects are durably persisted. The example below uses manual acknowledgment and extracts the transactional service into a separate bean:

```java
@Component
public class OrderConfirmedKafkaListener {

    private final InventoryMessageHandler handler;

    public OrderConfirmedKafkaListener(InventoryMessageHandler handler) {
        this.handler = handler;
    }

    @KafkaListener(topics = "orders", groupId = "inventory")
    public void onMessage(
            ConsumerRecord<String, OrderConfirmed> record,
            Acknowledgment acknowledgment) {

        handler.process(record.value());

        // process() returns after the handler bean's database transaction commits.
        acknowledgment.acknowledge();
    }
}
```

```java
@Service
public class InventoryMessageHandler {

    private final InboxRepository inbox;
    private final InventoryService inventory;

    public InventoryMessageHandler(
            InboxRepository inbox,
            InventoryService inventory) {
        this.inbox = inbox;
        this.inventory = inventory;
    }

    @Transactional
    public void process(OrderConfirmed event) {
        if (!inbox.insertIfAbsent("inventory", event.eventId())) {
            return;
        }

        inventory.reserveFor(event.orderId());
    }
}
```

This example assumes the listener container is configured with `AckMode.MANUAL` or an appropriate manual mode, `enable.auto.commit=false`, and `insertIfAbsent` is backed by a unique constraint. Because `InventoryMessageHandler` is a separate Spring bean, the transaction proxy commits when `process` returns to the listener. Only then does the listener invoke acknowledgment.

In `MANUAL`, calling `acknowledge()` signals the container that the record has been processed; actual broker commit timing still follows how the container manages acknowledgments and commits. `MANUAL_IMMEDIATE` has different semantics regarding commit timing. Do not interpret calling `acknowledge()` as synchronous confirmation that the broker has persisted the offset if commit configuration does not guarantee it.

If `process` throws an exception, the listener does not call acknowledge. The error handler/container decides whether to retry, seek, recover, or route the record to a dead-letter topic per configuration. If the database committed while the offset did not, the record may be redelivered; the inbox prevents duplicate processing.

## 6. Inbox and Idempotency for Handling Redelivery

Offset commits and database transactions typically belong to two separate management systems. There is no built-in atomic transaction spanning both a business database and Kafka offsets. The inbox pattern helps consumers achieve effectively-once processing within the scope of the database transaction.

An inbox table can use a composite primary key on consumer and message ID:

```sql
CREATE TABLE consumed_message (
    consumer_name VARCHAR(150) NOT NULL,
    message_id    VARCHAR(200) NOT NULL,
    processed_at  TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (consumer_name, message_id)
);
```

`insertIfAbsent` should execute an atomic insert, such as `INSERT ... ON CONFLICT DO NOTHING` on databases supporting that syntax. If the insert produces no new row, the consumer has already processed the message and can return without repeating side effects.

Writing the inbox row and updating business state must occur within the same transaction:

- If business logic fails, the transaction rolls back both the inbox row and business changes; redelivery can retry.
- If the transaction commits, both the inbox row and business effects exist together.
- If the process stops before committing the offset, Kafka can redeliver; the unique key detects that the message was already processed.

An inbox does not automatically protect calls to external systems outside the transaction. If the handler calls a payment gateway or sends an email, pass an idempotency key if the target system supports one, or write to an outbox to establish an independently retriable communication step.

## 7. Kafka Transactions and Exactly-Once Limits

Kafka supports transactions to combine writing multiple records to Kafka and committing offsets of consumed records within a single Kafka transaction. This is useful for consume-transform-produce pipelines: output records and input progress can be committed together, avoiding persisted outputs when corresponding input offsets are not confirmed.

Spring Kafka supports transaction managers and transactional listener containers to coordinate producer transactions with record processing. When enabling Kafka transactions, configure a transactional producer, a transaction ID prefix tailored to each application instance, appropriate consumer isolation, and matching error handling. Exact configuration depends on your Spring Kafka version and deployment topology.

Kafka's exactly-once semantics apply within the scope of Kafka operations participating in the transaction. They do not automatically extend to a relational database, HTTP API, email provider, or payment gateway. If a consumer updates a database and then commits Kafka offsets in a separate transaction, a gap still exists between the two commits.

For flows needing to update both a database and Kafka, consider:

1. **Inbox + database processing + later offset commit:** achieves idempotent effects in the database while tolerating redelivery.
2. **Database outbox:** records business changes and outbound messages in the same transaction; a relay publishes messages post-commit.
3. **Kafka transactions for Kafka-to-Kafka pipelines:** uses transactions to write outputs and confirm input offsets within one Kafka transaction.

Choose an approach based on data boundaries and business requirements. Do not claim end-to-end exactly-once if unprotected side effects remain outside the transaction.

## 8. Offsets Under Parallel and Batch Processing

Offsets are committed per partition, so parallel processing within the same partition must be controlled carefully. Suppose a consumer reads offsets `10`, `11`, and `12` and dispatches them to independent workers. If `12` completes first while `10` is still running, committing offset `13` could cause Kafka to resume from `13` after a crash and skip the unfinished record `10`.

To avoid committing past unprocessed records:

- Preserve processing order within a partition when committing offsets based on contiguous progress.
- If processing in parallel, track completed offsets and only commit up to the highest contiguous completed position.
- Scope concurrency by partition or key so business ordering is preserved.
- Verify batch acknowledgment and error-handler behavior when one record in a batch fails.

With Spring Kafka, listener containers and acknowledgment modes provide mechanisms to manage offsets for records and batches. When using asynchronous listener return types or custom async handling, follow the documentation for your Spring Kafka version because commit rules and thread ownership can differ from synchronous listeners.

## 9. Rebalances, Retries, and Dead-Letter Topics

When a partition is revoked during a rebalance, the previous consumer may not have committed the offset for a record it just processed. The new consumer resumes from the committed offset and may re-read the record. Duplicate delivery caused by rebalances is a normal part of at-least-once semantics.

When a listener fails, Spring Kafka can coordinate with an error handler to retry, seek, or recover the record. Some setups use `DefaultErrorHandler` and `DeadLetterPublishingRecoverer` to retry and then send failing records to a dead-letter topic. Clearly specify retry counts, backoff, retryable exception types, and when offsets are acknowledged after recovery.

A dead-letter topic (DLT) stores records that cannot be processed under current policy. Retain sufficient metadata to trace the original topic, partition, offset, exception, and failure time; restrict access permissions and configure retention; and define a procedure for fixing root causes and replaying. Replays should keep the original event/message ID if it represents the same event, so the inbox can detect duplicates. If business logic decides to trigger a new action, emit a new event and link `causation_id`.

Do not retry a poison message indefinitely. Retries should have backoff and a cap, and avoid unintentionally multiplying attempt counts when the listener container, HTTP clients, and downstream services each maintain independent retries.

## 10. Integrating Kafka with Spring Modulith

Spring Modulith helps the source module emit application events and tracks internal publications. When events need to reach Kafka, the application can use the externalization mechanism and Kafka integration matching its Spring Modulith version. Example of an event marked for externalization:

```java
@Externalized("orders")
public record OrderConfirmed(
        UUID eventId,
        UUID orderId,
        Instant occurredAt
) {}
```

The value `orders` acts as a routing value per externalization configuration; the Kafka adapter determines how to translate it into a destination and message. Configure the corresponding integration dependency/module, serializers, `KafkaTemplate`, or adapter for the version in use. Do not assume the annotation automatically creates topics or consumer groups.

On the receiving side, `@KafkaListener` from Spring Kafka processes records from a topic and consumer group. This is the Kafka consumer stage, with offsets and acknowledgments managed by the Kafka client/Spring Kafka container. The Event Publication Registry tracks publications within the Spring Modulith model; Kafka offsets track consumer group read progress. The two mechanisms do not replace one another.

If the application has both an internal `@ApplicationModuleListener` and externalization for the same event, observe internal publication state and the Kafka send stage separately. Broker publish confirmation does not mean the consumer group has processed it; a consumer group committing an offset does not mean all internal listeners have finished.

## 11. Testing Offsets and Acknowledgments

Tests should verify offset commit positions and business state when failures happen at each boundary:

1. When the listener succeeds and the database transaction commits, acknowledgment is sent according to the selected ack mode.
2. When the listener throws an exception before commit, the offset is not acknowledged prematurely and the record can be retried per policy.
3. When the database commits but the consumer stops before offset commit, the record is redelivered yet the inbox prevents duplicate side effects.
4. When an offset commits before database commit under a misconfiguration, tests demonstrate the risk of lost business effects.
5. When the consumer group rebalances, uncommitted records can be re-read and processed idempotently.
6. When one record in a batch fails, offset commits do not advance past unprocessed records.
7. When retries are exhausted, the record is recovered to the DLT with complete source metadata.
8. With Kafka transactions, output records and input offsets are committed/aborted in the same transaction.
9. With Spring Modulith externalization, verify separately that events reach the Kafka adapter and check publication state per the active integration.

`@EmbeddedKafka` or Testcontainers can support integration testing with a broker. Verify actual group offsets after listener completion, after failures, and after rebalances; merely asserting the listener method was called is insufficient. Test semantics using the exact Kafka broker/client and Spring Kafka versions your application runs.

## 12. Observing Offsets and Acknowledgments

Useful operational metrics include:

- consumer lag by group and partition;
- read offset, committed offset, and age of unacknowledged records;
- counts of in-flight records, retries, redeliveries, and DLT records;
- record processing duration and offset commit latency;
- rebalance counts, revoked partitions, and heartbeat/poll errors;
- rate of duplicates deduplicated by the inbox;
- commit failures, serialization errors, and errors publishing to the DLT.

Logs should include topic, partition, offset, consumer group, message ID, event type, aggregate ID, and correlation/trace ID. Do not use offsets or message IDs as high-cardinality metric labels; they belong in logs and traces. When investigating a message, cross-reference group offsets, inbox state, and business transactions together.

## 13. Implementation Checklist

- [ ] Distinguish producer `acks` from consumer acknowledgments and offset commits.
- [ ] Identify the consumer group and partition responsible for each record.
- [ ] Explicitly configure `enable.auto.commit` and the listener container's acknowledgment mode.
- [ ] Only acknowledge/commit after business side effects have durably committed.
- [ ] Use inbox/idempotency to handle redelivery and rebalances.
- [ ] Never commit offsets past unprocessed records within the same partition.
- [ ] Choose Kafka transactions when coordinating input offsets and output Kafka records.
- [ ] Use outbox/inbox or idempotency at boundaries with databases and systems outside Kafka.
- [ ] Configure bounded retries, backoff, a DLT, and a replay procedure.
- [ ] Distinguish Spring Modulith's Event Publication Registry from Kafka consumer group offsets.
- [ ] Test against a real/embedded broker and inspect offsets after failure scenarios.

Offsets and acknowledgments determine where a consumer group resumes reading after processing or failure. When acknowledgments are sent only after business commits, duplicates are guarded by inbox/idempotency, and parallel processing respects offset ordering within each partition, Kafka can provide reliable at-least-once delivery. In a Spring Modulith architecture, maintain clear boundaries between internal publications, adapter-based externalization, and consumer group progress so each stage has proper confirmation and recovery mechanisms.
