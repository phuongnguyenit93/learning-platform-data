# Failure Windows Between Reading, Processing, and Offset Commit

When a Kafka consumer reads a record, executes business logic, and then commits the offset, these three operations do not automatically belong to the same transaction. The application can stop at any point between them. Where the failure occurs determines whether the record will be re-read, skipped, or produce duplicate side effects.

This is the **failure window between reading, processing, and offset commit**. To design a reliable consumer, you need to understand how position differs from committed offset, define the ordering between side effects and commits, and choose the right mechanism: at-most-once, at-least-once, idempotent processing, or Kafka transactions.

## 1. Three steps in a record's processing lifecycle

A consumer typically executes three logical steps:

1. **Read:** call poll to receive records from a partition. The consumer's position advances past the polled records.
2. **Process:** execute business logic, such as updating a database, calling an API, or producing output events.
3. **Commit:** persist the next offset to read for the consumer group to recover after a restart or rebalance.

The committed offset is the group's durable checkpoint. If the record at offset N has finished processing and you want the next run to start at the subsequent record, the consumer commits N+1.

~~~mermaid
flowchart LR
    A["poll() reads record N"] --> B["Position advances to N+1"]
    B --> C["Execute business logic"]
    C --> D["Commit offset N+1"]
    D --> E["Group checkpoint"]
~~~

The challenge is that business processing and offset committing usually belong to two different systems. Kafka manages offsets; a database or external API manages side effects. If the application crashes between the two steps, Kafka cannot automatically know whether the external side effect completed.

## 2. Position is not committed offset

After poll returns records, the position may have already advanced to the next offset even if the application has not finished processing the records. The committed offset changes only when a commit succeeds.

Suppose a partition has records at offsets 40, 41, and 42:

| Point in time | Position | Committed offset | State |
|---|---:|---:|---|
| Before poll | 40 | 40 | Ready to read record 40 |
| Poll returns records 40–42 | 43 | 40 | Records fetched, not yet committed |
| Finished processing records 40–42 | 43 | 40 | Business logic completed, checkpoint not updated |
| Commit succeeds | 43 | 43 | Next run resumes from 43 |

If the consumer stops at the third row, the group still recovers from committed offset 40 and can re-read all three records. This mechanism prevents skipping data when uncommitted, but it can also cause business logic to run again.

## 3. Critical failure windows

Suppose a consumer processes record offset 40 and updates a balance in a database.

| Crash point | Offset committed? | Side effect occurred? | Result on restart |
|---|---|---|---|
| Before processing | No | No | Re-reads record 40 and processes normally |
| During processing, DB transaction rolls back | No | Not committed in DB | Re-reads and retries processing |
| After DB commit, before Kafka offset commit | No | Yes | Re-reads record 40; risk of applying side effect twice |
| After Kafka offset commit, before processing finishes | Yes | Not yet or partial | Consumer resumes from 41; missing business work may be lost |
| After both DB and Kafka offset commit | Yes | Yes | Resumes from 41 |

Two scenarios deserve special attention:

- **Commit first, process later:** if the application crashes after committing but before the side effect, the record is skipped on restart. This risks lost processing.
- **Process first, commit later:** if the side effect succeeds but the application crashes before committing, the record is re-read. This risks duplicate processing.

No simple ordering can both guarantee zero lost processing and automatically eliminate duplicates when side effects and offsets belong to two systems without a shared transaction.

## 4. At-most-once and at-least-once

Commit timing determines delivery semantics on the consumer side:

| Semantics | Main order | Risk on crash |
|---|---|---|
| At-most-once | Commit offset before processing | Record may be skipped if crashing after commit |
| At-least-once | Finish processing then commit offset | Record may be reprocessed if crashing before commit |

### At-most-once

The consumer persists the checkpoint before executing business logic. If the process stops after committing, Kafka will not redeliver that record to the group even though the business logic may not have run.

This fits when missing some less-critical updates is acceptable and duplicate processing causes greater harm. Do not use it for payments, orders, or data requiring guaranteed processing.

### At-least-once

The consumer finishes processing successfully before committing. If a crash occurs after the side effect commits but before the Kafka offset is saved, the record will be re-read. Therefore, the consumer must tolerate receiving the same event multiple times.

This is a common choice when lost processing must be avoided. Combined with an idempotent consumer, at-least-once can achieve one-time business effect even when records are redelivered.

## 5. Idempotent consumers reduce replay impact

An idempotent operation can be executed multiple times while producing the same final state as executing it once. For example:

- Setting order status to PAID by order ID can be designed to be idempotent.
- Adding 100,000 VND to a balance on every received event is not idempotent without a deduplication key.
- Recording a unique event ID and skipping already-processed events creates application-level idempotency.

Each event should have a stable identifier, such as eventId. The consumer stores processed event IDs alongside business changes. When receiving the event again, the application recognizes the duplicate record and does not apply the side effect again.

### Inbox pattern with a database

The Inbox pattern records processed event markers in the same database transaction as business changes:

1. Start the database transaction.
2. Write eventId into an inbox table with a unique constraint.
3. If the event ID already exists, do not run the side effect again.
4. If it is a new event, apply the business changes.
5. Commit the database transaction.
6. After the transaction succeeds, commit the Kafka offset.

Schema example:

~~~sql
CREATE TABLE processed_events (
    event_id VARCHAR(100) PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL
);

CREATE TABLE account_balance (
    account_id VARCHAR(100) PRIMARY KEY,
    balance DECIMAL(19, 2) NOT NULL
);
~~~

With PostgreSQL, you can use INSERT ... ON CONFLICT DO NOTHING to claim the right to process an event ID:

~~~sql
INSERT INTO processed_events (event_id, processed_at)
VALUES (:eventId, CURRENT_TIMESTAMP)
ON CONFLICT (event_id) DO NOTHING;
~~~

If 1 row is inserted, this transaction is the first to process the event and can perform the business update. If 0 rows are inserted, the event was processed previously and the consumer can finish the transaction without repeating the side effect.

Crucially, the inbox insert and the business update must be in the **same database transaction**. If you write the inbox first in a separate commit and then update the balance, a crash between the two operations can mark the event as processed while the business work never happened.

### Spring service example

~~~java
import org.springframework.stereotype.Service;
import org.springframework.transaction.annotation.Transactional;

@Service
public class PaymentEventHandler {

    private final ProcessedEventRepository processedEvents;
    private final AccountRepository accounts;

    public PaymentEventHandler(
        ProcessedEventRepository processedEvents,
        AccountRepository accounts
    ) {
        this.processedEvents = processedEvents;
        this.accounts = accounts;
    }

    @Transactional
    public void handle(PaymentReceived event) {
        boolean firstDelivery =
            processedEvents.insertIfAbsent(event.eventId());

        if (!firstDelivery) {
            return;
        }

        accounts.addPayment(
            event.accountId(),
            event.amount()
        );
    }
}
~~~

insertIfAbsent must be implemented using an atomic statement backed by a unique constraint, such as PostgreSQL ON CONFLICT DO NOTHING, returning the number of inserted rows. Do not implement it as existsById() followed by save() when multiple consumers or threads may run concurrently, because two checks could both see the row as absent.

If the business update fails, the transaction must roll back both the inbox marker and the business changes. When Kafka redelivers the record, the consumer can retry from the beginning.

The Spring Kafka listener should invoke the transactional service through a bean proxy and let business exceptions propagate out to the listener container:

~~~java
@KafkaListener(
    topics = "payments.received",
    groupId = "accounting-service"
)
public void onPayment(PaymentReceived event) {
    paymentEventHandler.handle(event);
}
~~~

When the service call returns, the database transaction has committed successfully. The container then commits the offset according to AckMode. If the service throws an exception, do not catch and swallow it as if processing succeeded; let the error handler/retry policy decide whether to retry, recover, or route the record to a DLT. If the listener swallows the exception and returns normally, the container may treat processing as successful and commit the offset even though the database transaction rolled back.

## 6. Committing Kafka offsets after the database transaction

When the database and Kafka do not share a transaction, the common sequence with the inbox pattern is:

~~~mermaid
sequenceDiagram
    participant C as Kafka Consumer
    participant DB as Database
    participant K as Kafka Group Coordinator
    C->>DB: Begin transaction
    C->>DB: Insert eventId into inbox
    C->>DB: Update business state if new event
    C->>DB: Commit DB transaction
    DB-->>C: Success
    C->>K: Commit offset N+1
    K-->>C: Commit succeeded
~~~

If the application crashes after the DB commit but before the Kafka offset commit, Kafka redelivers the event. The inbox recognizes that the event ID already exists, skips the duplicate side effect, and then the consumer commits the offset.

If the DB transaction rolls back, the inbox marker also rolls back. The Kafka offset has not been committed, so the record is redelivered for retry.

If the offset commit fails or its outcome is unknown due to a lost response, the application must accept that the record may be redelivered. The inbox pattern protects database side effects in this situation.

## 7. Why do Kafka transactions not automatically include databases?

A Kafka transaction can coordinate writing output records and committing input offsets within the same Kafka transaction. However, that transaction manages only Kafka resources. It does not roll back a committed SQL statement or an HTTP request already sent to another service.

For example, a consumer reads orders, updates a database, and commits Kafka offsets:

1. The database commits successfully.
2. The Kafka transaction aborts or the offset is not committed.
3. The consumer re-reads the event.
4. The database may receive the same side effect a second time without idempotency.

To ensure one-time effective processing in the database, you still need an inbox/deduplication mechanism or a suitable coordinated transaction mechanism with the database. Do not call external systems as though they were part of a Kafka transaction.

## 8. Exactly-once semantics in Kafka-to-Kafka flows

Kafka supports transactions to process a consume-process-produce pipeline within Kafka's scope:

1. Consumer reads records from an input topic.
2. Transactional producer writes output records.
3. Producer sends the consumer group's processed offsets into the same transaction via sendOffsetsToTransaction.
4. If the transaction commits, output records and input offsets are committed together.
5. If the transaction aborts, outputs are not visible to consumers using read_committed, and input offsets do not advance.

~~~mermaid
flowchart TD
    A["Consumer reads input record"] --> B["Process"]
    B --> C["Producer writes output in transaction"]
    C --> D["Send input offsets to transaction"]
    D --> E{"Commit transaction?"}
    E -->|"Commit"| F["Output visible<br/>Input offset committed"]
    E -->|"Abort"| G["Output not visible to read_committed<br/>Input offset not advanced"]
~~~

Java skeleton example:

~~~java
producer.initTransactions();

while (running) {
    ConsumerRecords<String, InputEvent> records =
        consumer.poll(Duration.ofMillis(500));

    if (records.isEmpty()) {
        continue;
    }

    producer.beginTransaction();
    try {
        for (ConsumerRecord<String, InputEvent> record : records) {
            OutputEvent output = transform(record.value());
            producer.send(
                new ProducerRecord<>(
                    "derived.events",
                    record.key(),
                    output
                )
            );
        }

        producer.sendOffsetsToTransaction(
            offsetsAfter(records),
            consumer.groupMetadata()
        );
        producer.commitTransaction();
    } catch (Exception exception) {
        producer.abortTransaction();
        throw exception;
    }
}
~~~

This is an illustrative skeleton; offsetsAfter must compute the next offset N+1 for each contiguously processed partition. The producer needs a stable transactional.id that is unique across concurrently running producers; the consumer disables auto commit. Consumers reading the output must set isolation.level=read_committed so they do not see records from aborted transactions.

Overview configuration example:

~~~properties
# Producer
transactional.id=orders-transformer-0
enable.idempotence=true
acks=all

# Consumer
enable.auto.commit=false
isolation.level=read_committed
~~~

When the transaction commits, Kafka writes the output and input offsets as an atomic unit within Kafka. When it aborts, the consumer re-reads the input after the old offset is restored and can retry the transformation.

## 9. Exactly-once has a clear scope

"Exactly-once" is not a promise that every line of code, API, or side effect across the entire system runs only once. State the scope of the guarantee clearly:

| Scope | Mechanism | What is guaranteed |
|---|---|---|
| Producer resending batch on retry | Idempotent producer | Broker avoids appending duplicate batches within the producer session/protocol |
| Kafka input → processing → Kafka output | Kafka transaction + offsets in transaction + read_committed | Output and input offsets commit atomically within Kafka |
| Kafka input → database | Inbox/idempotent write and DB transaction | DB side effects do not repeat even though records may be redelivered |
| Kafka input → external HTTP/API | Idempotency key or idempotent API contract | Target service identifies and rejects/deduplicates repeated requests |
| Database update → Kafka output | Transactional Outbox + idempotent relay | Event is stored durably alongside DB change and can be replayed safely |

If a flow spans Kafka, databases, caches, and HTTP services, separate guarantees must be designed for each boundary. Kafka transactions do not turn those systems into a single distributed transaction.

## 10. Auto commit can widen the failure window

With enable.auto.commit=true, the consumer periodically commits poll progress automatically. This mechanism has no awareness of whether business logic has finished.

If an application processes each batch synchronously and only calls poll again after processing finishes, auto commit may work for simple cases. However, if the application dispatches records to async workers, swallows exceptions and keeps polling, or allows incomplete work when the commit interval fires, the committed offset can overtake unprocessed records.

For workflows requiring tight control, typically set:

~~~properties
enable.auto.commit=false
~~~

Then commit offsets after the corresponding work completes. When processing in parallel, only commit contiguously completed offsets per partition; never commit the highest offset while earlier offsets remain unfinished.

## 11. Retries, poison messages, and failure windows

If record processing fails, the consumer can retry. Distinguish between:

- Transient errors such as database timeouts: retry with bounds and backoff.
- Permanent data errors such as invalid schemas: quarantine or dead-letter so partitions are not blocked forever.
- Errors after a side effect but before offset commit: retries may repeat the side effect; inbox/idempotency must protect against this.

A dead-letter topic isolates records that cannot be processed after the retry policy. When moving a record to a DLT, the application must determine when to commit the original offset. If publishing to the DLT succeeds but committing the original offset fails, the failing record may be re-read and published to the DLT again. Use event IDs and idempotent handling in the DLT consumer to prevent duplicate entries.

For Kafka-to-Kafka, a Kafka transaction can write the DLT record and commit the original offset in the same transaction if the design fits. For databases or external APIs, separate idempotency mechanisms are required.

## 12. Observing and testing failure windows

Do not test only the happy path. Actively simulate crashes at each boundary:

1. Stop the consumer right after poll but before processing.
2. Stop the consumer after the DB transaction rolls back.
3. Stop the consumer right after the DB commit but before the Kafka offset commit.
4. Drop the connection during an offset commit to observe uncertain outcomes.
5. Stop the consumer after the offset commit but before the side effect (to verify whether the design commits too early).
6. Abort a Kafka transaction after sending output but before committing.
7. Resend the same event ID to confirm that inbox/deduplication prevents duplicate side effects.

Metrics and logs to include:

- Topic, partition, offset, and event ID.
- Time from poll to start of processing and business processing duration.
- Timestamp of DB transaction commit/rollback.
- Offset commit or Kafka transaction result.
- Number of deliveries/retries for the same event ID.
- Number of deduplicated events, DLT error count, and consumer lag.

Do not log sensitive payloads. Use event ID/correlation ID to link consumer, database, and downstream service logs.

## 13. Safe consumer design checklist

- Identify whether side effects reside in Kafka, a database, or an external API.
- Define processing and commit ordering matching the desired semantics.
- Use at-least-once when avoiding lost processing and make side effects idempotent.
- Generate stable event IDs to detect replays.
- For databases, persist the inbox marker and business changes in the same DB transaction.
- Commit Kafka offsets after the DB transaction succeeds.
- For Kafka-to-Kafka, use Kafka transactions to write output and input offsets together.
- Consumers reading transactional output use isolation.level=read_committed.
- Do not assume Kafka transactions cover databases or HTTP APIs.
- With parallel processing, only commit contiguously completed offsets per partition.
- Have bounded retries, backoff, and a DLT for unrecoverable errors.
- Test crashes at points between poll, side effects, and commits.

## Conclusion

Failure windows arise because reading a record, executing a side effect, and committing an offset are separate steps. Committing before processing can lose work; processing before committing can cause records to be re-read and side effects to repeat. Position advances on poll, whereas the committed offset is the checkpoint used to recover the consumer group.

For database side effects, the inbox pattern combined with unique event IDs and database transactions handles replays safely; commit Kafka offsets after the DB commit. For Kafka-to-Kafka flows, Kafka transactions can commit outputs and input offsets as a single unit, with output consumers using read_committed. Always define the scope of exactly-once and protect each system boundary rather than assuming a single Kafka transaction covers the entire application.
