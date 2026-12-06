# Immutability and Idempotency in Event Processing

Event streaming systems frequently experience retries, consumer restarts, rebalances, and data replays. Consequently, an event can be delivered to an application multiple times even when the producer created only one business event. If every delivery triggers an additional side effect, the system might debit an account twice, send duplicate notifications, or corrupt a read model.

Two principles help control this issue: **event immutability** and **processing idempotency**:

- An immutable event describes a fact that already happened. When information needs to be corrected or supplemented, the system emits a new event instead of mutating historical events.
- Idempotent processing ensures that processing the same event multiple times produces the same business result as processing it once.

These two principles complement each other rather than replacing one another. Event immutability keeps history auditable and replayable; idempotency protects the system from duplicates during repeated delivery or processing.

## 1. Distinguishing immutable events from idempotent processing

### 1.1. Immutable event

An event is a record describing something that has happened, for example:

- `OrderCreated`: an order was created.
- `PaymentAuthorized`: a payment was authorized.
- `OrderShipped`: an order was handed over to the carrier.
- `AccountCredited`: an account was credited.

Once an event is published, its content should be treated as immutable. If a shipping address changes, do not edit the old `OrderCreated` event; emit a new event such as `ShippingAddressChanged`. If a transaction requires a refund, emit `PaymentRefunded` or the corresponding business event.

Immutable events help:

- Preserve an auditable history of changes.
- Reconstruct state by replaying events.
- Investigate incident root causes from recorded facts.
- Allow multiple consumers to build different read models.
- Separate historical facts from computed current state.

### 1.2. Idempotent processing

An idempotent handler ensures that processing the same event multiple times does not multiply side effects.

This can be expressed simply as:

`apply(apply(state, event), event) = apply(state, event)`

For example, upon receiving `PaymentAuthorized` with event ID `evt-1001`, the handler records the transaction in the database. If Kafka redelivers this event after a consumer restart, the handler recognizes that the ID has already been processed and does not record the payment a second time.

Idempotency must be implemented where side effects occur. Kafka cannot automatically know whether two database or external API calls belong to the same business operation.

| Concept | Question addressed | Example |
|---|---|---|
| Immutable event | Can historical events be modified after publication? | Emit `OrderAddressChanged` instead of editing `OrderCreated` |
| Idempotent producer | Does retrying the same Kafka send request create duplicate records? | PID and sequence number |
| Idempotent consumer | Does receiving the same event again trigger side effects again? | Inbox table with unique event ID |
| Idempotent API | Does repeating the same request create a new business operation? | HTTP Idempotency-Key |

## 2. Why can an event be processed multiple times?

Kafka stores records in partition logs, and consumers track progress using offsets. Business processing and offset commits usually do not share a transaction when the target is a database or external service.

A typical scenario:

1. Consumer reads an event at offset 120.
2. Application updates the database successfully.
3. Process stops before committing offset 121.
4. Consumer restarts and re-reads offset 120.
5. Database receives the same business operation a second time.

~~~mermaid
sequenceDiagram
    participant K as Kafka
    participant C as Consumer
    participant DB as Database

    K->>C: Event evt-1001, offset 120
    C->>DB: Record payment
    DB-->>C: Commit succeeded
    Note over C: Process crashes before OffsetCommit
    K->>C: Redeliver event evt-1001
    C->>DB: Reprocess same event
    DB-->>C: Inbox detects duplicate
    C->>K: Commit offset 121
~~~

This is a common reason consumers must tolerate repeated processing. Beyond crashes, duplicates can also come from:

- Producer retries after a lost acknowledgment.
- An application resending an event after a timeout without knowing whether the previous attempt succeeded.
- Consumer group rebalances when a batch has not yet been committed.
- Operators intentionally resetting offsets or running a replay with a new group.
- Retry topics or dead-letter topics being re-injected into the processing stream.
- An upstream service emitting the same event multiple times.

Do not treat duplicates as rare anomalies. In distributed systems, designing idempotent processing is usually simpler and more resilient than trying to eliminate every possibility of repeated delivery.

## 3. At-most-once, at-least-once, and exactly-once

These three terms describe how many times a record is processed or produces an effect within a defined scope.

| Semantics | Common approach | Trade-off |
|---|---|---|
| At-most-once | Commit offset before processing | Processing may be lost if process fails after commit |
| At-least-once | Process first, commit offset later | Processing may repeat if failing before commit |
| Exactly-once | Combine transactions or dedup mechanisms at the right boundaries | Guarantee scope depends on participating systems |

### 3.1. At-most-once

If a consumer commits the offset before executing business logic, Kafka considers the record consumed even if the application fails afterward. The record may never be reprocessed.

This is suitable only when missing some records is tolerable, or when another source can regenerate the data.

### 3.2. At-least-once

If a consumer finishes processing and then commits the offset, a record may be redelivered when the process fails between the two operations. This is common because it prioritizes not missing records.

To prevent duplicated side effects, the handler must be idempotent. For example, record the event ID and update the read model in the same database transaction.

### 3.3. Exactly-once has a specific scope

Kafka supports transactions for read-transform-write flows between Kafka topics and consumer offsets. Kafka Streams also provides an appropriate exactly-once processing mode.

However, Kafka transactions do not automatically cover a PostgreSQL transaction, a REST call, an email, or an external payment operation. If an application writes to a database and then commits a Kafka offset, those two operations do not automatically become one atomic transaction.

Therefore, when speaking of exactly-once, clarify the scope: within Kafka, within a database, or across multiple systems. For external side effects, inbox/outbox, idempotency keys, or transaction mechanisms supported jointly by the participating systems are usually required.

## 4. Designing immutable events with a clear envelope

An event should contain sufficient identifiers and metadata for consumers to process, check duplicates, and trace.

Envelope example:

~~~json
{
  "eventId": "evt-1001",
  "eventType": "PaymentAuthorized",
  "aggregateType": "Order",
  "aggregateId": "order-123",
  "aggregateVersion": 7,
  "occurredAt": "2026-11-20T10:15:30Z",
  "schemaVersion": 1,
  "correlationId": "req-8f91",
  "data": {
    "paymentId": "pay-456",
    "amount": 1250000,
    "currency": "VND"
  }
}
~~~

Field meanings:

| Field | Purpose |
|---|---|
| `eventId` | Unique identifier, stable across retries and replays |
| `eventType` | Business event type |
| `aggregateType` | Type of entity emitting the event |
| `aggregateId` | Entity ID, often also the Kafka key to preserve per-entity ordering |
| `aggregateVersion` | Aggregate business version or sequence |
| `occurredAt` | Timestamp when the business event occurred |
| `schemaVersion` | Payload structure version |
| `correlationId` | Links activities belonging to the same request/flow |
| `data` | Business payload of the event |

### 4.1. Rules for generating event IDs

An event ID must be generated once per business event and stay unchanged across all publish retries. Do not generate a new UUID each time a producer resends an event already saved in an outbox.

If the event ID changes on every retry, the consumer's inbox cannot recognize that it is the same event.

An event ID should:

- Be unique within the chosen system or namespace.
- Remain stable across the outbox and subsequent republications.
- Be preserved through retry topics and dead-letter topics.
- Not depend on Kafka offsets, because an offset is a storage location rather than business identity.

### 4.2. Correcting data with a new event

Suppose an order initially has address A, and the customer later changes it to address B. Do not edit the historical `OrderCreated` record; emit an additional event:

~~~json
{
  "eventId": "evt-1002",
  "eventType": "ShippingAddressChanged",
  "aggregateId": "order-123",
  "aggregateVersion": 8,
  "data": {
    "previousAddress": "A",
    "newAddress": "B"
  }
}
~~~

Consumers can rebuild current state by applying events in aggregate version order. The older event retains its exact meaning at the time it occurred.

## 5. Idempotency keys and the inbox pattern

A common way to build an idempotent consumer is to store processed event IDs in the same database transaction as the side effect.

A minimal inbox table:

~~~sql
CREATE TABLE processed_events (
    consumer_name VARCHAR(120) NOT NULL,
    event_id      VARCHAR(160) NOT NULL,
    processed_at  TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (consumer_name, event_id)
);
~~~

The primary key ensures the same consumer cannot record the same event ID twice. You can add topic/partition/offset to trace the source record, but do not use the offset as a business idempotency key because the same event can be republished at a different offset.

Processing flow:

1. Start the database transaction.
2. Attempt to insert the event ID into the inbox.
3. If the event ID already exists, skip the side effect and finish the transaction.
4. If the insert succeeds, perform the business update.
5. Commit the database transaction.
6. After the batch processes successfully, commit the Kafka offset.

~~~mermaid
flowchart TD
    A["Consumer receives event"] --> B["BEGIN DB transaction"]
    B --> C["INSERT eventId into inbox"]
    C --> D{"New insert?"}
    D -->|No, already exists| E["Skip side effect"]
    D -->|Yes| F["Update read model / business state"]
    F --> G["COMMIT DB transaction"]
    E --> H["Record processed successfully"]
    G --> H
    H --> I["Commit Kafka offset"]
~~~

If the process crashes after step 5 but before step 6, Kafka redelivers the event. On the next processing attempt, the inbox detects that the event ID already exists and does not repeat the side effect; the consumer can commit the offset.

If the database transaction rolls back, both the inbox insert and the business update roll back. When Kafka redelivers, the event can be processed from the beginning.

### 5.1. SQL example with PostgreSQL

~~~sql
BEGIN;

INSERT INTO processed_events (consumer_name, event_id)
VALUES ('billing-projection', 'evt-1001')
ON CONFLICT (consumer_name, event_id) DO NOTHING;

-- Application checks the number of inserted rows.
-- Only execute the business update when a new row is inserted.

UPDATE order_payment_projection
SET payment_status = 'AUTHORIZED'
WHERE order_id = 'order-123';

COMMIT;
~~~

This SQL illustrates the concept; in an application, run the UPDATE only if the INSERT actually created a new row. You can inspect the row count from JDBC or use a CTE/transaction logic to bind the two operations. Never run the UPDATE unconditionally when the inbox insert conflicts.

### 5.2. Java example with JDBC

~~~java
public boolean processOnce(
        DataSource dataSource,
        String consumerName,
        String eventId,
        String orderId,
        String paymentStatus) throws SQLException {

    try (Connection connection = dataSource.getConnection()) {
        connection.setAutoCommit(false);

        try {
            int inserted;

            String inboxSql = """
                INSERT INTO processed_events (consumer_name, event_id)
                VALUES (?, ?)
                ON CONFLICT (consumer_name, event_id) DO NOTHING
                """;

            try (PreparedStatement statement =
                     connection.prepareStatement(inboxSql)) {
                statement.setString(1, consumerName);
                statement.setString(2, eventId);
                inserted = statement.executeUpdate();
            }

            if (inserted == 0) {
                // Event already processed earlier; do not repeat side effect.
                connection.commit();
                return false;
            }

            String updateSql = """
                UPDATE order_payment_projection
                SET payment_status = ?
                WHERE order_id = ?
                """;

            try (PreparedStatement statement =
                     connection.prepareStatement(updateSql)) {
                statement.setString(1, paymentStatus);
                statement.setString(2, orderId);
                statement.executeUpdate();
            }

            connection.commit();
            return true;

        } catch (SQLException exception) {
            connection.rollback();
            throw exception;
        }
    }
}
~~~

The method returns `false` when the event has already been processed. The caller still treats that record as successfully handled and can commit Kafka offsets once the entire batch meets requirements.

This approach relies on PostgreSQL `ON CONFLICT`; other databases have corresponding upsert or unique-constraint syntax. When updating multiple tables, all side effects within the same database should share the same transaction as the inbox insert.

## 6. Committing offsets after the database transaction

With a KafkaConsumer using manual commit, the usual order is:

1. Poll records.
2. Process records and commit the database transaction.
3. Once all records in the batch have been processed successfully, commit the Kafka offset.

Condensed example:

~~~java
ConsumerRecords<String, PaymentEvent> records =
    consumer.poll(Duration.ofMillis(500));

for (ConsumerRecord<String, PaymentEvent> record : records) {
    processOnce(
        dataSource,
        "billing-projection",
        record.value().eventId(),
        record.value().orderId(),
        "AUTHORIZED"
    );
}

if (!records.isEmpty()) {
    consumer.commitSync();
}
~~~

If a record throws an error, do not commit past that record. With multiple partitions and parallel processing, track contiguously completed offsets per partition; never take the highest completed offset and commit while earlier records remain unfinished.

This pattern favors at-least-once and uses the inbox to prevent repeated side effects. It does not create an atomic transaction between the database and Kafka offsets. The crash window between DB commit and offset commit still exists, but the inbox makes reprocessing safe.

## 7. Producer idempotence, event IDs, and consumer inbox are three distinct layers

Three mechanisms are often confused:

| Mechanism | Protection scope | Does not protect against |
|---|---|---|
| Kafka producer idempotence | Retries of the same batch in a producer session via PID/epoch/sequence | Resending an event via a new call, restarting with a new PID, or two independent producers |
| Stable event ID | Recognizing the same business event across retries, replays, and multiple systems | Automatically preventing side effects if the consumer does not persist/check the ID |
| Consumer inbox/dedup | Preventing a consumer from repeating a side effect recorded in the same database transaction | Side effects outside the database without separate idempotency or transactions |

A reliable system typically combines all three:

- Producer idempotence reduces duplicates from protocol retries.
- Event IDs preserve event identity across service boundaries.
- Inbox protects the database when consumers receive the same event again.

Do not rely on Kafka offsets as event IDs. If the same event is replayed into another topic or republished, the offset will differ even though the business event is identical.

## 8. Transactional outbox when the database is the source of truth

A service often both updates a database and emits a Kafka event. If performed as two separate operations:

1. Database commit succeeds.
2. Kafka send fails.

The system has new business state without an event for other services to observe.

The reverse can also happen: the event sends successfully, but the database rolls back. This is the dual-write problem.

Transactional outbox solves this by writing business changes and the event in the same database transaction:

~~~mermaid
flowchart TD
    A["Business command"] --> B["BEGIN DB transaction"]
    B --> C["Update business tables"]
    B --> D["Insert outbox event with stable eventId"]
    C --> E["COMMIT DB"]
    D --> E
    E --> F["Outbox relay / CDC"]
    F --> G["Publish event to Kafka"]
    G --> H["Mark published or advance CDC"]
~~~

An outbox table may contain:

~~~sql
CREATE TABLE outbox_events (
    event_id       VARCHAR(160) PRIMARY KEY,
    aggregate_id   VARCHAR(160) NOT NULL,
    event_type     VARCHAR(160) NOT NULL,
    payload        JSONB NOT NULL,
    created_at     TIMESTAMPTZ NOT NULL DEFAULT CURRENT_TIMESTAMP,
    published_at   TIMESTAMPTZ
);
~~~

The business update and outbox insert share the same transaction. If the transaction rolls back, neither appears. If it commits, a relay or CDC can continue publishing the event even if the service stops immediately afterward.

Outbox does not automatically guarantee publishing only once. The relay might send the event successfully and crash before marking it published, leading to a republish. Preserve the event ID across republications and require idempotent consumers.

## 9. Kafka transactions for consume-transform-produce flows

When both input and output are in Kafka, transactions can write outputs and commit input offsets within the same Kafka transaction.

General flow:

1. Consumer reads records from the input topic.
2. Application transforms records.
3. Transactional producer begins a transaction.
4. Producer writes output records.
5. Producer sends consumer offsets into the transaction.
6. Commit the transaction.
7. If the transaction aborts, neither outputs nor offset commits are considered committed.

Producer configuration example:

~~~properties
transactional.id=orders-transformer-0
enable.idempotence=true
acks=all
~~~

Illustrative Java example:

~~~java
producer.initTransactions();

while (running) {
    ConsumerRecords<String, String> records =
        consumer.poll(Duration.ofMillis(500));

    if (records.isEmpty()) {
        continue;
    }

    producer.beginTransaction();

    try {
        for (ConsumerRecord<String, String> record : records) {
            ProducerRecord<String, String> output =
                transform(record);

            producer.send(output);
        }

        Map<TopicPartition, OffsetAndMetadata> offsets =
            currentOffsetsAfter(records);

        producer.sendOffsetsToTransaction(
            offsets,
            consumer.groupMetadata()
        );

        producer.commitTransaction();

    } catch (Exception exception) {
        producer.abortTransaction();
        throw exception;
    }
}
~~~

This is an illustrative skeleton; the application must properly implement calculating the next offset per partition, handling rebalances, and handling transaction exceptions according to the client version. The consumer must configure:

~~~properties
isolation.level=read_committed
enable.auto.commit=false
~~~

Consumers reading with `read_committed` see only records belonging to committed transactions. Kafka transactions provide atomicity within the scope of the Kafka topics and consumer offsets included in the transaction.

Kafka transactions do not automatically commit external databases or APIs. If the transformation updates a database, an inbox/outbox or separate coordination design is required.

With Kafka Streams, you can configure `processing.guarantee=exactly_once_v2` in supported versions so the framework manages transactions and offsets according to the Kafka Streams model.

## 10. Preserving immutability across schema evolution

Immutable events do not mean schemas never evolve. Systems can add fields, change representations, or introduce new event types, while ensuring older consumers and historical data remain correctly understood.

Some principles:

- Add new fields in a backward-compatible manner whenever possible.
- Do not change the meaning of existing fields without changing the version/contract.
- Use a schema registry and compatibility policies if the system manages schemas.
- Do not reuse an event name for a different business meaning.
- If a published fact needs correction, emit a correction/compensation event referencing the original event.
- Consumers can use upcasters/adapters to translate older schemas into newer internal models.

For example, instead of editing an old `OrderCreated` event to add a new payment status, emit `PaymentAuthorized`. Each event retains its meaning at the time it was generated.

Avoid storing secrets or unnecessary personal data in immutable events. Retention and compaction are not mechanisms that guarantee data deletion under legal requirements. Design data minimization, tokenization, or references to data stores with proper governance policies.

## 11. Ordering and aggregate versions

Idempotency does not automatically guarantee business ordering. Two different events can arrive out of order due to independent producers, retries, multiple partitions, or parallel processing.

To control this:

- Use `aggregateId` as the Kafka key so events for the same aggregate land in the same partition.
- Attach a monotonically increasing `aggregateVersion` or business sequence.
- Have consumers check the version before updating state.
- Reject or send to retry when a missing or older version is detected.
- Do not apply version 8 before version 7 if business rules require strict ordering.

Conditional update example:

~~~sql
UPDATE order_projection
SET status = :new_status,
    version = :incoming_version
WHERE order_id = :order_id
  AND version = :incoming_version - 1;
~~~

If the update affects zero rows, the event might be stale, already applied, or missing an earlier version. The application must distinguish these cases by reading the current version and applying the appropriate retry/ignore/alert policy.

Do not rely solely on timestamps as an absolute ordering mechanism. Clocks across producers can drift and two events can share the same timestamp.

## 12. Retry topics and dead-letter topics must still preserve event identity

When consumer processing fails, events can be routed to a retry topic or dead-letter topic (DLT). When re-driving from retry/DLT, preserve:

- `eventId`.
- `aggregateId` and key.
- `aggregateVersion`.
- Event type and schema version.
- Tracing metadata such as correlation ID and original topic/partition/offset.

If a retry handler creates a new event ID for the same original event, the inbox will treat it as a new event and may execute the side effect again.

The DLT should add error metadata such as exception type, failure timestamp, consumer group, and attempt count without altering the original event content. After fixing code and re-driving, idempotent handlers must still guard against cases where the event was partially processed earlier.

## 13. Testing immutability and idempotency

A useful test suite should verify both event content and behavior upon duplicate delivery.

| Scenario | How to test | Expected outcome |
|---|---|---|
| Same event sent twice due to retry | Send the same event ID across two publishes | Consumer produces only one side effect |
| Crash after DB commit before offset commit | Stop consumer right after database transaction | Record is redelivered, but inbox skips duplicate |
| Two consumers process same event concurrently | Run two handlers in parallel with same event ID | Unique constraint allows only one transaction to perform side effect |
| Replay with a new group | Re-read all historical events | Read model rebuilds accurately without repeating external side effects |
| Event versions arrive out of order | Send version 8 before version 7 | Handler detects gap and applies policy |
| Legacy event schema | Read older-version event fixture | Adapter/upcaster converts accurately |
| Outbox relay crashes after publish | Stop relay before marking published | Publish may repeat, but event ID stays unchanged and consumer is idempotent |
| Kafka transaction aborts | Abort after sending output before commit | `read_committed` consumer does not see uncommitted output |

Tests should assert database outcomes, actual side-effect counts, event IDs, offsets, and logs/metrics. Verifying only that the producer received an acknowledgment does not prove idempotent consumer processing.

## 14. Event processing design checklist

- [ ] Events describe facts that happened and are not edited after publication.
- [ ] Changes or corrections are represented by new events.
- [ ] Every event has a unique, stable event ID across retries/replays.
- [ ] Event envelopes include appropriate aggregate ID, version, type, and schema version.
- [ ] Kafka keys are chosen according to the required ordering scope.
- [ ] Consumers record inbox/dedup keys in the same database transaction as side effects.
- [ ] Offsets commit only after successful processing per partition.
- [ ] Duplicates after crashes between DB commit and offset commit are handled.
- [ ] Producer idempotence is not confused with business idempotency.
- [ ] Outbox is used when database updates and Kafka publishing must avoid dual-writes.
- [ ] Kafka transactions are used for atomicity within Kafka where appropriate.
- [ ] External APIs have idempotency keys or dedicated deduplication mechanisms.
- [ ] Retry/DLT preserves original event IDs and business metadata.
- [ ] Ordering is protected using keys and aggregate versions when needed.
- [ ] Tests cover crashes, retries, replays, concurrent duplicates, and transaction aborts.
- [ ] Duplicate counts, retry rates, outbox backlog, and processing lag are monitored.

Immutability keeps events a trustworthy history; idempotency allows applications to receive and reprocess that history without generating repeated side effects. Kafka provides useful mechanisms like producer idempotence, consumer offsets, and transactions, each with its own scope. A solid design requires stable event IDs, inbox/outbox at database boundaries, post-processing offset commits, and ordering and retry rules aligned with business requirements.
