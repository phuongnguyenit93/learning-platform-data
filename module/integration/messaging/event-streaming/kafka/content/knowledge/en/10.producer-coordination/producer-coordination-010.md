# Producer deduplication limits vs. duplicate business events

The Kafka producer has an idempotence mechanism to avoid writing a record batch twice when the client has to retry due to network errors or ambiguous broker responses. This mechanism is very important, yet its scope is narrower than event deduplication at the business layer.

An idempotent producer does not understand that two payloads with the same `eventId`, same `orderId`, or identical content represent a single event. If the application calls `send()` twice for the same event, Kafka can write two separate records. To prevent the same business action from executing twice, the system needs stable command/event identifiers and idempotency mechanisms at the application or consumer layer.

## 1. Two different kinds of duplicates

Distinguish two scenarios:

1. **Duplicate from send-protocol retries:** the producer sent a batch, the broker may have appended it, but the response was lost. The Kafka client resends that exact batch. Producer idempotence helps the broker recognize the retry and avoid appending another copy.
2. **Duplicate from business or application logic:** an API request is retried, an outbox relay replays an event, two services both emit an event for one action, or code calls `send()` again. From the producer's perspective, this is a new send; idempotence does not know it duplicates an earlier event.

| Scenario | Example | Handled by producer idempotence? |
|---|---|---|
| Broker wrote batch but ACK was lost; client retries same batch internally | Retry due to timeout/network | Yes, within the producer identity and sequence managed by Kafka |
| Application calls `send()` a second time with the same event object | Two API send calls | Not automatically deduplicated |
| HTTP client retries same create-order command; service emits event again | Same command processed twice | No |
| Outbox relay sends event, crashes before marking sent, then sends again | Same outbox row published again | Does not deduplicate the new send automatically |
| Two independent producer instances send the same event | Two different producer IDs | No |

```mermaid
flowchart TD
    A[Producer sends batch with sequence N] --> B[Broker appends batch]
    B --> C[ACK lost on network]
    C --> D[Producer retries same batch, same sequence N]
    D --> E{Broker recognizes sequence already processed?}
    E -->|Yes| F[Do not append duplicate; return matching result]
    E -->|No| G[Process as new batch]
    H[Application calls send again for same event] --> I[New sequence]
    I --> J[Broker writes a new record]
```

Key takeaway: producer idempotence recognizes retries of a single send at the protocol level. It does not compare business payloads across separate `send()` calls.

## 2. How does producer idempotence work?

When idempotence is enabled, Kafka assigns the producer a **Producer ID (PID)**. The producer maintains sequence numbers per topic-partition and attaches this metadata to record batches. The broker tracks PID, epoch, and sequence to detect batches that have already been processed.

Example of a producer sending three batches to partition 2:

| Batch | PID | Partition | Illustrative sequence range |
|---|---:|---:|---:|
| Batch A | 7401 | 2 | 0-9 |
| Batch B | 7401 | 2 | 10-19 |
| Batch C | 7401 | 2 | 20-29 |

If Batch B's response is lost and the client retries Batch B, the retried request still carries the same PID and corresponding sequence. The broker can recognize that the batch was already written and avoid appending another copy. Sequences are tracked per partition, so they are not a global counter across all topics.

Idempotence must be configured with compatible settings. Common settings are:

```properties
acks=all
enable.idempotence=true
max.in.flight.requests.per.connection=5
```

Kafka requires `acks=all`, `retries` greater than 0, and `max.in.flight.requests.per.connection` no greater than 5 when using idempotence. Modern Kafka versions usually enable idempotence by default if no conflicting settings exist; in critical systems, declaring it explicitly makes configurations and intent easier to audit. `delivery.timeout.ms` still limits the total time the producer tries to complete a send, so a huge `retries` count does not mean the producer retries forever.

### What is the scope of idempotence?

Producer idempotence protects internal producer retries of already-sent batches, based on Kafka-managed producer identity and sequence numbers. It is not a deduplication table storing every `eventId` ever seen in a topic.

The following cases can still produce business duplicates:

- The application constructs a new `ProducerRecord` for the same event and calls `send()` again. The producer assigns a new sequence.
- The application starts a new producer and replays an event already written earlier. The new producer session may receive a new PID.
- Two application instances receive the same command and each creates and sends an event.
- A producer sends the same event to two topics or two partitions in two independent send calls.

Kafka does not read `eventId` inside JSON to compare automatically, nor does it hash values to drop records. Two records with identical keys and values can still become two distinct records at different offsets.

## 3. Why can application-layer retries create duplicates?

Suppose Order Service creates an `OrderCreated` event for order `order-1042`. The producer sends successfully, but the application does not receive the result due to a caller timeout or the process crashing before persisting the published state.

When the service restarts, if it builds a new event and calls `send()` again, the producer treats it as a new send. The idempotence mechanism cannot tell that the new send represents the same order creation.

```mermaid
sequenceDiagram
    participant API as Order Service
    participant P as Kafka Producer
    participant K as Kafka
    API->>P: send(OrderCreated, eventId=evt-1)
    P->>K: Batch sequence 10
    K-->>P: ACK
    Note over API: Service crashes before saving publish state
    API->>P: Restart, recreate/resend event
    P->>K: Batch sequence 11, eventId=evt-2 or evt-1
    K-->>P: ACK
    Note over K: Both batches are new sends by sequence
```

If the application keeps the same `eventId=evt-1`, consumers can recognize the same event and skip duplicate processing. If the application generates `eventId=evt-2`, consumers have no basis to tell the two events came from the same command unless there is also a command ID or business key.

## 4. Distinguishing command ID, event ID, and Kafka key

Three values are often confused yet serve distinct purposes:

| Value | Role | Example |
|---|---|---|
| `commandId` / idempotency key | Identifies a business request a client may retry | `checkout-request-88` |
| `eventId` | Identifies a specific event occurrence | `evt-01934f2a` |
| Kafka record key | Routes records to partitions and preserves per-entity ordering | `order-1042` |
| `correlationId` | Links multiple activities within the same workflow | `checkout-flow-88` |

One command can produce multiple events. Each event needs its own `eventId`, while those events may share a `correlationId`. Multiple events for the same order typically use `orderId` as the Kafka key to land in the same partition; `eventId` remains in the payload or header for deduplication.

Using `eventId` as the Kafka key also does not make Kafka automatically drop duplicate records. Two records with the same key are still appended at two different offsets. Keys serve partitioning and log compaction, not uniqueness constraints.

## 5. Blocking duplicate commands at the business boundary

If a client may retry an order-creation command because it missed the HTTP response, Order Service should accept a stable idempotency key from the client or generate a command ID at the trusted boundary. The service stores this key with the processing result in a database and places a unique constraint so two concurrent requests do not create two orders.

Example table for processed commands:

```sql
CREATE TABLE processed_commands (
    command_id   VARCHAR(120) PRIMARY KEY,
    result_id    VARCHAR(120) NOT NULL,
    processed_at TIMESTAMP WITH TIME ZONE NOT NULL
);
```

Processing flow:

1. Receive command along with `commandId`.
2. Start a database transaction.
3. Attempt to insert `commandId` into `processed_commands`.
4. If the key already exists, read the stored result and return the previous outcome.
5. If the key is new, create the order, generate `eventId`, write the event to the outbox, and save the command result in the same transaction.
6. Commit the transaction.

A unique constraint is a vital safeguard when two requests carrying the same idempotency key arrive concurrently. Simply running a `SELECT` check before inserting suffers from race conditions: both requests see nothing yet and both proceed. Use a unique constraint and handle conflicts inside the transaction.

This example prevents the same command from executing twice. It does not replace consumer deduplication, since events can still be relayed or redelivered.

## 6. Transactional Outbox: keeping event ID stable on republish

A common bug is writing an order to the database and then sending to Kafka in two separate operations. The database can commit while publishing fails; or Kafka receives the event while the database rolls back. Transactional Outbox stores the business change and the intent to emit an event within the same database transaction.

Example outbox schema:

```sql
CREATE TABLE outbox_events (
    event_id       VARCHAR(120) PRIMARY KEY,
    aggregate_id   VARCHAR(120) NOT NULL,
    event_type     VARCHAR(200) NOT NULL,
    payload        TEXT NOT NULL,
    occurred_at    TIMESTAMP WITH TIME ZONE NOT NULL,
    published_at   TIMESTAMP WITH TIME ZONE NULL
);
```

Order Service generates the event ID once and stores the constructed payload in the outbox inside the same transaction as the order. A relay reads unpublished rows and sends that exact payload to Kafka. If the relay receives an ACK and crashes before updating `published_at`, the next run may resend the same row. Because `eventId` is unchanged, consumers can deduplicate.

```mermaid
flowchart TD
    A[Create order command] --> T[Database transaction]
    T --> O[Insert order]
    T --> E[Insert outbox event with stable eventId]
    O --> C[Commit]
    E --> C
    C --> R[Outbox relay]
    R --> P[Kafka producer]
    P --> K[(Kafka topic)]
    K --> D[Consumer inbox dedup by source + eventId]
```

Outbox normally provides at-least-once delivery if the relay retries until acknowledged. It does not by itself produce end-to-end exactly-once. Consumers must still safely handle the same outbox event being sent again.

### Producer idempotence remains useful in an outbox relay

The relay can use producer idempotence to handle internal Kafka client retries when sending a batch. However, if the relay finished one `send()` and later actively re-reads the row and calls `send()` again, that is a new send. A stable event ID lets consumers recognize both deliveries.

## 7. Deduplicating on the consumer with an Inbox

Consumers usually have sufficient context to decide whether an event has already been applied to business state. A common pattern is the **Inbox**: record processed event IDs under a unique key and update business data within the same database transaction.

Example:

```sql
CREATE TABLE processed_events (
    source       VARCHAR(300) NOT NULL,
    event_id     VARCHAR(120) NOT NULL,
    processed_at TIMESTAMP WITH TIME ZONE NOT NULL,
    PRIMARY KEY (source, event_id)
);
```

Consumers use the pair `(source, eventId)` when events follow CloudEvents; if the system guarantees globally unique event IDs, `eventId` alone can be the key. Processing flow:

1. Receive event and read `source`, `eventId`.
2. Start a database transaction.
3. Insert the identifier pair into the inbox.
4. If the unique constraint reports a duplicate, skip re-applying the business change.
5. If the insert succeeds, update business state in the same transaction.
6. Commit the database transaction and then commit the Kafka offset according to consumer policy.

If the database transaction rolls back, both the inbox marker and the business update roll back. If the database committed but the consumer crashed before committing the offset, Kafka can redeliver the record; the inbox recognizes the already-processed event and prevents a second execution.

For calls to external systems such as a payment gateway, a database transaction does not cover HTTP requests. Pass the provider's idempotency key if supported, persist workflow state, and design retries/compensation. You cannot claim exactly-once for an external call just by enabling producer idempotence.

## 8. What do Kafka transactions solve?

Kafka transactions extend idempotent producers to write multiple records atomically in one transaction and coordinate offset commits in consume-transform-produce flows. A transactional producer typically configures a stable `transactional.id` for the logical producer, calls `initTransactions()`, `beginTransaction()`, sends records, and then commits or aborts the transaction.

Consumers that want to see only committed data use:

```properties
isolation.level=read_committed
```

In consume-transform-produce pipelines, the application can send output records and input offsets in the same Kafka transaction. This supports exactly-once processing within Kafka's scope: output and offsets commit or abort together.

`transactional.id` also lets Kafka identify producer instances sharing a logical identity and fence older producers by epoch when a new producer initializes with the same ID. This ID should be stable across restarts of the same logical producer and must not be used concurrently by two active independent producer instances. However, it is not a business lock. If an application reprocesses the same command after an earlier transaction committed and starts a new transaction, the event can still be written again.

Kafka transactions do not automatically span relational databases, HTTP APIs, email, or external systems. When consistency between a database and Kafka is required, use Outbox/CDC or a workflow with appropriate idempotency and recovery.

## 9. Log compaction is not a produce-time duplicate filter

A topic with `cleanup.policy=compact` retains the latest value per key when the log cleaner runs. If two records with the same key are sent, both can still be appended and consumers can read both before compaction removes the older entry.

| Mechanism | Purpose | Blocks business duplicates at produce time? |
|---|---|---|
| Producer idempotence | Prevents duplicates from retrying the same batch | No |
| Event ID + consumer inbox | Recognizes and skips redeliveries of the same event | Yes, at the consumer processing layer |
| Unique constraint on command ID | Prevents the same command from causing duplicate effects | Yes, at the business/database boundary |
| Log compaction | Retains latest state per key after cleanup | No |
| Kafka transaction | Commits/aborts a group of records and offsets inside Kafka | Does not deduplicate the same event across two separate transactions |

Do not use compaction as a substitute for an inbox or unique constraints. It serves key-based state topics, not guaranteeing consumers only ever see one entry for that key.

## 10. Java/Spring Kafka configuration examples

### Enabling producer idempotence

Java producer configuration example:

```java
import java.util.Properties;

import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerConfig;
import org.apache.kafka.common.serialization.StringSerializer;

Properties props = new Properties();
props.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
props.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
          StringSerializer.class.getName());
props.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
          StringSerializer.class.getName());
props.put(ProducerConfig.ACKS_CONFIG, "all");
props.put(ProducerConfig.ENABLE_IDEMPOTENCE_CONFIG, true);
props.put(ProducerConfig.MAX_IN_FLIGHT_REQUESTS_PER_CONNECTION, 5);
// Kafka client defaults retries > 0; can be set explicitly if desired.
props.put(ProducerConfig.RETRIES_CONFIG, Integer.MAX_VALUE);
props.put(ProducerConfig.DELIVERY_TIMEOUT_MS_CONFIG, 120_000);
```

This configuration protects retries inside the producer client. It does not replace event IDs, command IDs, or database deduplication.

In Spring Boot, the equivalent configuration can be written:

```yaml
spring:
  kafka:
    bootstrap-servers: localhost:9092
    producer:
      acks: all
      properties:
        enable.idempotence: true
        max.in.flight.requests.per.connection: 5
        retries: 2147483647
        delivery.timeout.ms: 120000
```

### Sending an event with a stable ID

The event ID must be created when the business logic creates the event and saved alongside the outbox row. The relay only reads back the saved event, never generating a new ID per publish attempt:

```java
public record OrderCreated(
    String eventId,
    String orderId,
    Instant occurredAt,
    BigDecimal total
) {}

// deserialize(...) is the relay's helper to read the payload saved in the outbox.
public void publish(OutboxEvent row) {
    OrderCreated event = deserialize(row.payload());

    kafkaTemplate.send(
        "orders.events",
        event.orderId(),   // Kafka key to preserve per-order ordering
        event              // stable eventId carried inside payload
    );
}
```

Do not generate `UUID.randomUUID()` inside `publish()` if that method can be called again for the same outbox row. Generate the ID when writing to the outbox, then reuse the exact stored event.

## 11. Choosing idempotency layers by failure type

| Layer | Identifier key | Which case does it block? | Where implemented |
|---|---|---|---|
| Producer protocol idempotence | PID + epoch + sequence per partition | Internal retries of the same producer batch | Kafka producer/broker |
| Command idempotency | `commandId` or HTTP idempotency key | Client resending the same business command | API/service + database unique constraint |
| Event identity | `source` + `eventId` | Same event relayed or redelivered | Event envelope/outbox |
| Consumer inbox | `source` + `eventId` | Consumer receiving the same event multiple times | Consumer + database transaction |
| Kafka transaction | `transactional.id` + transaction/offset | Atomic output and offsets within Kafka | Kafka producer/consumer |

A reliable system typically combines multiple layers. Producer idempotence eliminates duplicates from protocol retries; command idempotency prevents one request from creating business state twice; outbox preserves a stable event ID; consumer inbox prevents business side effects from being applied repeatedly.

## 12. Lab: observing the limits of producer idempotence

Run on local Kafka with a test topic. Use a producer configured with `acks=all` and `enable.idempotence=true`.

1. Send a record and observe topic/partition/offset.
2. Induce an internal retry in the test environment, such as simulating a short network fault while the producer is sending; watch the producer retry and verify no duplicate is created by protocol retry.
3. Call `send()` twice with the same payload and same key; read the topic to see two distinct records with different offsets.
4. Send two records with the same `eventId` from two producer instances; observe both records can still appear.
5. Add `eventId` to the payload and implement a consumer inbox with a unique constraint; resend the same event and verify business effects occur only once.
6. Resend the same `commandId` to the create-order API; verify the service returns the old result without creating a new order.
7. Test stopping the outbox relay after Kafka ACK but before marking the row published; when the relay restarts, the event is resent with the same ID and the consumer inbox skips the duplicate delivery.

Do not disrupt the network or kill brokers in production. Labs must run in a recoverable lab environment.

## 13. Common misconceptions

- **Assuming `enable.idempotence=true` eliminates all duplicate events:** it protects retries of the same batch in the protocol; it does not compare event IDs or payloads.
- **Assuming two `send()` calls with the same object are one send:** each call is a new send and normally receives a new sequence.
- **Using a Kafka key as a unique key:** keys route partitions; Kafka still stores multiple records with the same key.
- **Generating a new event ID on each retry:** turns one event into multiple different IDs, making consumer deduplication difficult.
- **Using correlation ID for deduplication:** multiple valid events can share one correlation ID.
- **Assuming `transactional.id` stops the same event from being sent across two transactions:** a new transaction can still commit a business entry that appeared in a previous transaction.
- **Assuming log compaction removes duplicates immediately:** compaction runs asynchronously and consumers may already have read all prior records.
- **Deduplicating only on the producer:** duplicates can still arise from outbox replay, another producer, client retries, or consumer redelivery.
- **Assuming a producer ACK means consumers finished processing:** an ACK only reflects the Kafka write result according to producer configuration.

Producer idempotence solves duplicates caused by retries at the send protocol level. Duplicate business events must be identified with stable command IDs and event IDs, recorded in a database or inbox, and processed inside an appropriate business transaction. Combining producer idempotence, transactional outbox, and consumer deduplication protects against duplication at every boundary without mistaking a local guarantee for end-to-end exactly-once.
