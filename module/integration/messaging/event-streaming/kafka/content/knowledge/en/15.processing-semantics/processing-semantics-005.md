# Deduplication by Event ID and Durable Processing Markers

Kafka consumers must typically accept the possibility that a record is redelivered. For example, a consumer might update the database successfully and then stop before committing the offset; upon restart, Kafka delivers that record again. If the application applies side effects without checking, an order might be credited twice, a balance updated repeatedly, or a notification sent multiple times.

A common approach is **deduplication by event ID** and storing processed markers in a durable store. The consumer checks the event ID before applying business logic. Writing the marker and updating business data must share the same database transaction so you never end up in a state of "marked as processed but not yet processed" or "processed without a marker".

## 1. Why can Kafka redeliver the same event?

Kafka stores records in partitions and tracks consumer group progress with committed offsets. Processing records and committing offsets are two separate operations when an application writes results to a database outside Kafka.

A typical processing flow:

1. Consumer reads a record at offset 120.
2. Application updates the database successfully.
3. Process stops before committing offset 121.
4. Consumer restarts and re-reads offset 120.
5. Application receives the same event a second time.

This is common under **at-least-once** semantics: the application prioritizes not skipping records, so it may reprocess when unsure whether progress was committed. Consumers must prepare for duplicates rather than assuming each record arrives exactly once.

Other causes can also produce duplicates:

- Producer resending the same event due to application-layer retries.
- An event being republished during a recovery or replay procedure.
- A consumer group resetting offsets back to an earlier position.
- A rebalance causing uncommitted records to be assigned to a new member.
- An intermediate pipeline re-emitting records to another topic.
- A source system resending the same message after failing to receive a response.

An idempotent producer prevents duplicates from retries within the supported producer session and Kafka mechanisms, but does not eliminate all independent sends of the same event. Consumer-side deduplication remains essential when side effects must be safe against replays or duplicates from other sources.

## 2. What is an Event ID and where should it be generated?

`eventId` is the stable identifier of a specific business event. Each new event gets its own ID; when the same event is retried or replayed, the ID must remain unchanged.

Payload example:

```json
{
  "eventId": "evt-01JCV7YQ9K4M8R2N6T3A",
  "eventType": "PaymentAuthorized",
  "orderId": "ORD-2048",
  "amount": 1250000,
  "currency": "VND",
  "occurredAt": "2026-11-20T09:15:00Z"
}
```

An Event ID can be a UUID, ULID, or source-assigned identifier. What matters is that the ID is stable and unique within the defined scope.

Design principles:

- Generate the ID where the business event is created, not each time a consumer receives the record.
- Keep the ID unchanged during producer retries or application replays of the same event.
- If the ID is unique only within one source, include `eventSource` or tenant in the deduplication key.
- Do not use Kafka offsets as event IDs: offsets are meaningful only within one partition and change when events are published to another topic/partition.
- Do not use correlation IDs in place of event IDs. A correlation ID groups multiple events in a workflow; an event ID identifies a single individual event.
- Do not rely solely on arbitrary headers if the payload lacks a durable identifier or headers might be altered in pipelines.

If a producer generates a new event ID on every retry of the same business operation, consumers cannot recognize it as the same event. Therefore, the event ID must be created and persisted alongside the source business record before publishing, or derived deterministically from a stable business key with clear rules.

## 3. Inbox/processed events table for durable markers

Consumers can store processed event IDs in a database table. This common pattern is called the **Inbox Pattern** or processed-message table.

PostgreSQL example:

```sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(200) NOT NULL,
    event_source  VARCHAR(200) NOT NULL,
    event_id      VARCHAR(200) NOT NULL,
    payload_hash  VARCHAR(128) NOT NULL,
    processed_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_source, event_id)
);
```

Column meanings:

| Column | Purpose |
|---|---|
| `consumer_name` | Stable logical name of the handler or projection needing deduplication |
| `event_source` | Event emission source, used when event IDs are not globally unique |
| `event_id` | Identifier of the event |
| `payload_hash` | Canonicalized payload hash to detect same ID with different content |
| `processed_at` | Timestamp when the processing marker was committed |

The primary key guarantees that the same event is marked only once per logical consumer. Using `consumer_name` allows two independent applications to process the same event for their respective purposes. If using the Kafka group ID as a namespace, consider the impact of renaming the group ID or creating a new replay group: a new group name may cause the same event to be reprocessed under the new namespace.

If event IDs are globally unique, `event_source` may be omitted; if one consumer maintains multiple independent projections, each projection should have its own namespace. Key design must reflect the business's "process once" boundary.

## 4. Writing the marker and updating business state in the same transaction

The most important rule is that **inserting the processed marker and updating business data must commit or roll back together**.

Correct flow:

1. Start the database transaction.
2. Attempt to insert `(consumer_name, event_source, event_id)` into `processed_events`.
3. If the insert succeeds, apply business changes in the same transaction.
4. Commit the database transaction.
5. Only after the database transaction succeeds, commit the Kafka offset.

If the insert hits a duplicate key, the event was processed previously. The consumer can skip the business side effect and return success to advance the offset, after verifying the duplicate record matches the same event.

PostgreSQL SQL example:

```sql
INSERT INTO processed_events (
    consumer_name, event_source, event_id, payload_hash
)
VALUES (
    :consumer_name, :event_source, :event_id, :payload_hash
)
ON CONFLICT (consumer_name, event_source, event_id) DO NOTHING;
```

The application inspects the number of inserted rows:

- `1`: new event ID; proceed to update business state.
- `0`: key already exists; do not reapply the side effect.

With PostgreSQL, `ON CONFLICT DO NOTHING` handles races between two consumers trying to insert the same event ID simultaneously. The unique constraint is the final barrier; never rely solely on a `SELECT` before `INSERT`, because two transactions could both read absence and both proceed to process.

### Why must they share the same transaction?

If you commit the processing marker first and update business state later, the process might stop in between. On redelivery, the consumer sees the marker and skips the event, while business data was never updated.

If you update business state first and commit the marker later in a separate transaction, the process might stop between the two steps. On redelivery, the consumer does not see the marker and applies the business logic a second time.

When the marker and business state share a single transaction, the database guarantees that both appear or both roll back together.

## 5. Java example: deduplication with JDBC

The following example uses PostgreSQL and `JdbcTemplate`. Inserting the marker and updating the order run inside the same Spring transaction.

```java
public enum ProcessingResult {
    PROCESSED,
    DUPLICATE
}
```

Processing service:

```java
@Service
public class PaymentEventHandler {

    private final JdbcTemplate jdbcTemplate;

    public PaymentEventHandler(JdbcTemplate jdbcTemplate) {
        this.jdbcTemplate = jdbcTemplate;
    }

    @Transactional
    public ProcessingResult handle(PaymentAuthorized event) {
        String payloadHash = sha256(canonicalPayload(event));

        int inserted = jdbcTemplate.update("""
            INSERT INTO processed_events (
                consumer_name, event_source, event_id, payload_hash
            ) VALUES (?, ?, ?, ?)
            ON CONFLICT (consumer_name, event_source, event_id) DO NOTHING
            """,
            "payment-projection",
            event.source(),
            event.eventId(),
            payloadHash);

        if (inserted == 0) {
            verifyExistingPayloadHash(event, payloadHash);
            return ProcessingResult.DUPLICATE;
        }

        jdbcTemplate.update("""
            UPDATE orders
            SET payment_status = 'AUTHORIZED',
                paid_amount = ?,
                updated_at = CURRENT_TIMESTAMP
            WHERE order_id = ?
            """,
            event.amount(),
            event.orderId());

        return ProcessingResult.PROCESSED;
    }

    private void verifyExistingPayloadHash(
            PaymentAuthorized event, String incomingHash) {
        String storedHash = jdbcTemplate.queryForObject("""
            SELECT payload_hash
            FROM processed_events
            WHERE consumer_name = ?
              AND event_source = ?
              AND event_id = ?
            """,
            String.class,
            "payment-projection",
            event.source(),
            event.eventId());

        if (!storedHash.equals(incomingHash)) {
            throw new IllegalStateException(
                    "Event ID reused with different payload: " + event.eventId());
        }
    }

    // canonicalPayload() and sha256() are helpers implemented by the application.
}
```

This is an illustrative example; `PaymentAuthorized`, `canonicalPayload()`, and `sha256()` are defined by the application. The payload hash should be computed from a canonical representation of the business content, independent of JSON field ordering or changing metadata such as resend timestamps.

If the event ID already exists with a different payload hash, do not silently treat it as a valid duplicate. This could indicate a producer bug reusing IDs, data corruption, or a security issue. Log the error and route to an appropriate investigation/DLQ workflow.

## 6. Consumer commits offset only after database transaction completes

Java consumer example processing each record synchronously:

```java
props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, false);

try (KafkaConsumer<String, String> consumer = new KafkaConsumer<>(props)) {
    consumer.subscribe(List.of("payments.events"));

    while (running) {
        ConsumerRecords<String, String> records =
                consumer.poll(Duration.ofMillis(500));

        for (ConsumerRecord<String, String> record : records) {
            PaymentAuthorized event = deserialize(record.value());

            // Spring proxy completes the DB transaction before the method returns.
            handler.handle(event);

            TopicPartition tp =
                    new TopicPartition(record.topic(), record.partition());
            consumer.commitSync(Map.of(
                    tp, new OffsetAndMetadata(record.offset() + 1)));
        }
    }
}
```

In this example, `handler` must be a Spring bean injected through a proxy so `@Transactional` actually takes effect. Do not invoke the transactional method via self-invocation inside the same object if the application's proxy mechanism does not intercept that call. `deserialize()` and `running` are implemented by the application.

The order is DB commit first, Kafka offset commit second. If the DB transaction rolls back, the exception must propagate out so the application does not commit the offset. If the DB commit succeeds but `commitSync()` fails or the process stops, Kafka may redeliver the record; the `processed_events` table detects the duplicate and prevents a second business update.

Committing per record is simple and clear, though it can reduce throughput. With batches, commit only the next offset after a contiguous sequence of successfully processed records per partition. If a record mid-batch fails, do not commit past the failing record.

## 7. Crash matrix: what happens if the process stops?

| When process stops | DB marker | Business change | Kafka offset | Next run |
|---|---|---|---|---|
| Before DB transaction | Absent | Absent | Uncommitted | Re-reads and processes normally |
| After marker insert but before DB commit | Transaction rolled back | Transaction rolled back | Uncommitted | Re-reads; marker absent so reprocesses |
| After DB commit, before offset commit | Present | Present | Uncommitted | Re-reads; dedup detects duplicate and skips side effect |
| After offset commit | Present | Present | Committed | Continues with next record |

This design enables safe reprocessing when the DB committed but the offset did not. It does not create a distributed transaction between Kafka and the database; instead, it leverages at-least-once delivery alongside database transactions and deduplication.

The dangerous case is committing the Kafka offset before the DB transaction finishes. If the offset advances while the DB rolls back or the process stops before writing business data, the record will not be redelivered from the committed offset and the side effect is lost. Therefore, with this model always commit the database first and the offset afterward.

## 8. Why detect same event ID with different payload?

Suppose event `evt-100` first carried `amount=100000`, and later a producer sends the same event ID with `amount=900000`. If the consumer merely checks the event ID and skips it, a serious data error is masked.

Storing `payload_hash` distinguishes:

- Same event ID, same payload hash: valid duplicate, safe to skip.
- Same event ID, different payload hash: identifier contract violation, requiring alert and investigation.

The hash must be computed from stable data. If a JSON serializer reorders fields or adds non-business metadata, raw byte hashes may differ even when event content is identical. Canonicalize JSON, hash normalized business fields, or use a schema-aware canonical representation.

Avoid storing raw sensitive data in the dedup table solely for comparison. Hashing does not replace encryption and can leak information for small value spaces; apply your system's data protection policies.

## 9. Deduplication when multiple consumers process concurrently

Within a consumer group, a partition is assigned to at most one member at a time, yet duplicates can still occur due to replays, application-level producer retries, multiple topics, or multiple pipelines. Two different consumers can also receive the same event ID if the same event was published to two partitions/topics.

A database unique constraint protects against concurrent races. Two transactions attempting to insert the same dedup key are serialized by the database on the unique index; only one transaction inserts successfully. The other sees the conflict and does not apply the side effect twice.

Do not use a read-first workflow:

```sql
SELECT 1 FROM processed_events WHERE event_id = :event_id;
-- If no row exists, then INSERT and update business state.
```

Two consumers could both run `SELECT` before either inserts. Both would see no row and both would execute the business logic. The unique constraint must be the final barrier, and inserting the marker must occur before side effects within the same transaction.

## 10. Deduplication with side effects outside the database

A database transaction protects only operations participating in that transaction. If a consumer calls an HTTP API, sends an email, charges a payment gateway, or publishes to another system, the database cannot roll back external side effects.

Unsafe example:

1. Call payment API successfully.
2. Write processed marker to database.
3. Database transaction fails.
4. Kafka redelivers the event and the consumer calls the payment API again.

Solutions:

- **Idempotency key on target API:** pass `eventId` as an idempotency key if supported by the provider, ensuring the same key returns the same result.
- **Transactional outbox:** within the DB transaction, write the processed marker, update business state, and insert an outbox command. A separate dispatcher sends the command externally; the dispatcher may retry and needs target-side idempotency.
- **Inbox on the receiving service:** if you control the target system, it persists the event/command ID and side effect in its own transaction.
- **Saga and reconciliation:** for multi-system workflows without a shared transaction, track states, use bounded retries, and include compensation/reconciliation steps.

Do not keep a database transaction open while waiting on long HTTP calls hoping for atomicity. That holds locks longer, increases contention, and still cannot roll back an external side effect that already happened.

## 11. Combining Inbox and Transactional Outbox

Inbox helps consumers detect already-processed events; outbox helps a service durably emit outgoing events/commands alongside database changes.

Example Order service receiving `PaymentAuthorized`:

1. Open database transaction.
2. Insert event ID into inbox.
3. Update order status.
4. Insert `OrderPaid` into outbox table.
5. Commit database transaction.
6. Commit Kafka offset after the database transaction finishes.
7. Outbox publisher reads unsent rows and publishes to Kafka; after acknowledgment, marks rows sent using a safe retry flow.

The outbox publisher may publish the same event multiple times if the broker received it but the publisher stopped before marking the row sent. Downstream consumers still need deduplication by event ID. Inbox/outbox support reliable delivery per system boundary; they do not automatically make every database, Kafka cluster, and HTTP service globally exactly-once.

## 12. Distinguishing deduplication, idempotency, and Kafka exactly-once

| Concept | Meaning | Example |
|---|---|---|
| Deduplication | Detecting and skipping an already-processed event | Unique key `(consumer_name, event_id)` |
| Idempotent operation | Repeating the same operation leaves the final result unchanged | Upsert state by event version or API with idempotency key |
| Idempotent producer | Kafka broker recognizes retries of the same producer sequence to avoid retry duplicates | `enable.idempotence=true` |
| Kafka transaction / exactly-once in Kafka | Combining Kafka outputs and input offsets in a single Kafka transaction | Consume-transform-produce with `sendOffsetsToTransaction()` |
| Exactly-once with external DB/API | Requires separate coordination or protocols across participating systems | Inbox/outbox, unique constraint, idempotency key, saga |

Do not advertise a dedup table as an exactly-once guarantee for all side effects. It protects exactly the scope covered by the database transaction. An external API lacking idempotency can still receive two requests if a consumer stops at an uncertain moment.

## 13. Spring Kafka: listener calling a transactional service

A basic configuration using manual database transactions while letting the listener container manage offsets:

```yaml
spring:
  kafka:
    consumer:
      enable-auto-commit: false
    listener:
      ack-mode: record
```

Listener invoking the transactional service:

```java
@Component
public class PaymentListener {

    private final PaymentEventHandler handler;

    public PaymentListener(PaymentEventHandler handler) {
        this.handler = handler;
    }

    @KafkaListener(topics = "payments.events", groupId = "payment-projection")
    public void listen(ConsumerRecord<String, String> record) {
        PaymentAuthorized event = deserialize(record.value());

        // Method returns after the DB transaction commits.
        handler.handle(event);
    }
}
```

With `AckMode.RECORD`, the listener container commits the offset after the listener processes the record successfully per container mechanics. If `handler.handle()` throws an exception, the listener is not considered successful; error handler/retry configuration governs retrying, recovering, or routing to a DLQ. Configure the error handler so offsets do not commit before errors are handled per the desired policy.

Do not enable a Kafka transaction manager assuming it automatically merges atomically with a database transaction. When synchronizing two resources, explicitly design commit ordering, recovery, or outbox/inbox; separate Kafka and database transaction managers do not automatically form one shared distributed transaction.

## 14. Using `@Transactional` properly

Key points in Spring:

- Transactional methods should be called through a Spring proxy, usually from another bean.
- By default, runtime exceptions roll back transactions; checked exceptions require configuring `rollbackFor` if rollback is desired.
- Do not catch and swallow exceptions inside the service before the transaction interceptor knows an error occurred, unless explicitly marking rollback-only.
- Return from the listener only after the database transaction has committed.
- Do not acknowledge or commit offsets before the transactional service completes.
- If a batch processes multiple events, decide whether transactions are per-record or per-batch and ensure offsets never advance past failing records.

Example if checked exceptions must also roll back:

```java
@Transactional(rollbackFor = Exception.class)
public ProcessingResult handle(PaymentAuthorized event) throws Exception {
    // Insert marker and update business state.
}
```

Size transaction boundaries to business scope. Overly large transactions hold locks too long; overly small transactions can leave multi-table updates for a single event non-atomic.

## 15. Dedup marker retention and replay

Processed markers must be retained at least as long as the system might redeliver an event. If markers are deleted after 7 days while operators can reset offsets and replay 30 days of data, old events may be reapplied.

When designing retention for the dedup table, consider:

- Kafka topic retention and ability to replay from backups/archives.
- Maximum duration of producer retries, retry topics, and DLQs.
- Operational procedures for offset resets or backfills.
- Audit requirements and business data retention periods.
- Table size, index overhead, and database partitioning/archiving strategies.
- Data protection regulations and personal data erasure requirements.

If events can be replayed indefinitely, either keep dedup markers indefinitely or use a snapshot/checkpoint and business version mechanism strong enough to prevent reapplication. Deleting markers is a business decision, not just storage optimization.

## 16. Observing and operating deduplication

Monitor:

| Metric/log | Meaning |
|---|---|
| `events_processed_total` | Count of new events processed successfully |
| `events_duplicate_total` | Count of events skipped because a marker already existed |
| `event_id_payload_conflict_total` | Same event ID with a different payload hash |
| `inbox_insert_latency` | Time to insert marker / check unique constraint |
| `db_transaction_failure_total` | Transactions failing while writing marker or business state |
| `consumer_commit_failure_total` | DB may have committed while offset commit failed, leading to replay |
| `inbox_table_rows` | Growth rate and volume of processed markers |

Logs should include `eventId`, `eventSource`, `consumerName`, topic, partition, offset, and outcome `PROCESSED`/`DUPLICATE`. Avoid logging sensitive payloads.

A spike in duplicate rate can signal frequent rebalances, application-layer producer retries, consumer commit failures, an active replay, or upstream event re-emission. Duplicates are not necessarily errors, but must be monitored to distinguish normal operation from incidents.

## 17. Common issues

| Symptom | Possible cause | Resolution |
|---|---|---|
| Same event applied twice to business state | Checking only in memory or not persisting event ID durably | Use a unique constraint in database and share a transaction with business updates |
| Marker exists but business state not updated | Marker committed before side effect or split transaction boundaries | Place marker and business update in the same transaction |
| Business state updated but marker missing | Business update committed before marker in a separate transaction | Combine both operations into the same DB transaction |
| Two consumers process the same event | Using `SELECT` before `INSERT` without a unique constraint | Use a unique key and atomic insert/upsert |
| Same event ID with different content | Producer reusing IDs or event mutated | Store payload hash, raise conflict alert, and investigate; do not treat as normal duplicate |
| Duplicates appear after long-range replay | Dedup marker deleted before replay horizon | Extend retention or use business checkpoints/versions |
| Email/API still called twice | Side effect sits outside DB transaction | Use target-side idempotency key or outbox/inbox and reconciliation |
| Offset commits before DB | Auto commit or premature acknowledgment | Disable auto commit; commit only after DB transaction completes |
| Processed events table grows too fast | No proper retention/archiving or overly broad namespace | Design retention around replay horizon and partition/archive table |

## 18. Production design checklist

- Every event has a stable `eventId` unchanged across retries/replays.
- Define the uniqueness scope of event IDs; include source/tenant if needed.
- Namespace dedup per logical consumer/projection rather than sharing one global marker across all apps.
- Enforce a unique constraint on the deduplication key.
- Insert the marker and update business state in the same database transaction.
- Treat same ID with different payload as a data error using proper hashing/canonicalization.
- Commit Kafka offsets after the DB transaction finishes.
- Disable auto commit if the application must control DB commit / offset commit ordering.
- Make side effects outside the database idempotent or route them through an outbox.
- Do not confuse producer idempotence/Kafka transactions with database side-effect dedup.
- Retain markers for at least the replay/retry horizon or provide replacement version/checkpoint mechanisms.
- Monitor duplicate rates, payload conflicts, DB failures, and commit failures.
- Test crash windows: before DB commit, after DB commit before offset commit, and concurrent processing of the same ID.

## 19. Takeaways

An event ID identifies a specific event and must stay intact across retries/replays. Consumers record processed markers in an inbox/processed-events table backed by a unique constraint. Inserting the marker and updating business data must belong to the same database transaction; commit Kafka offsets only after the transaction succeeds.

If the process stops after the DB commit but before the offset commit, Kafka may redeliver the event. Durable markers let consumers detect the duplicate and skip the second side effect. For side effects outside the database, target-side idempotency keys or transactional outbox/inbox are required. Deduplication enables safe at-least-once processing within the protected scope; it does not automatically turn an entire multi-system pipeline into exactly-once.
