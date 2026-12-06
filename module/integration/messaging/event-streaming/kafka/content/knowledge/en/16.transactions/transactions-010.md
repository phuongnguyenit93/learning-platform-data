# Why Kafka Transactions Do Not Automatically Cover HTTP or Databases

Kafka transactions can write multiple records across multiple topics/partitions and commit consumer offsets within a single Kafka transaction. This helps a consume-transform-produce flow avoid situations where output is published yet input offsets are not recorded, or vice versa. However, when an application calls an HTTP API, updates PostgreSQL/MySQL, or sends notifications to another system, those operations lie outside the Kafka transaction.

This boundary is critical: **a Kafka transaction does not automatically roll back an HTTP request or a database commit**. If an application performs external side effects and the Kafka transaction then aborts, the input record can be replayed and the side effects can repeat. For reliable processing, you must combine each system's local transactions with idempotency, inbox/outbox, retries, and reconciliation.

## 1. What does a Kafka transaction actually manage?

Kafka transactions are coordinated by the cluster's transaction coordinator. A producer with `transactional.id` registers with the coordinator, begins a transaction, sends records to one or more partitions, and can send consumer group offsets into the same transaction. Upon commit, Kafka finalizes the transaction and writes the necessary markers so `read_committed` consumers know which records are eligible to be seen.

A Kafka transaction can include:

- Multiple records sent by the producer to multiple topics and partitions.
- Consumer group input offsets via `sendOffsetsToTransaction()`.
- Commit/abort state managed by the Kafka transaction coordinator.
- Visibility consistency for consumers using `isolation.level=read_committed`.

A Kafka transaction does not automatically include:

- A SQL transaction in PostgreSQL, MySQL, Oracle, or another database.
- An HTTP/REST/gRPC request to a payment provider or microservice.
- Sending email, SMS, push notifications, or writing files to object storage.
- Any side effect where the target system does not participate in the same coordinated distributed transaction.

```mermaid
flowchart TD
    subgraph K["Kafka transaction scope"]
        P["Transactional producer"] --> O["Output topic A / partition"]
        P --> O2["Output topic B / partition"]
        P --> C["Consumer group offsets"]
        TC["Transaction coordinator"] -.-> P
        TC -.-> O
        TC -.-> O2
        TC -.-> C
    end
    P -.-> X["HTTP API / Database outside Kafka"]
    X -->|Separate local commit| S["External side effect"]
```

The Kafka coordinator does not open SQL transactions, hold database locks, or possess authority to roll back an HTTP command already executed by an external server. A Kafka transaction can only decide the status of Kafka operations placed inside that transaction.

## 2. Consume-transform-produce can be atomic within Kafka

A typical use case of Kafka transactions is reading an input topic, transforming records, writing an output topic, and committing input offsets in the same transaction.

For example, a consumer reads `orders.raw`, transforms into `orders.validated`, and records input offsets. A transactional producer can perform the following operations:

1. Call `beginTransaction()`.
2. Send output records to `orders.validated`.
3. Build the next offset to read for each input partition.
4. Call `sendOffsetsToTransaction(offsets, consumer.groupMetadata())`.
5. Call `commitTransaction()`.

If the transaction commits, output records and input offsets commit together under the Kafka transaction. If the transaction aborts, output is not visible to `read_committed` consumers, and input offsets were not committed by that transaction so input records can be reprocessed.

```mermaid
sequenceDiagram
    participant C as Consumer
    participant P as Transactional producer
    participant K as Kafka transaction coordinator
    participant O as Output topic

    C->>C: poll input records
    P->>K: beginTransaction
    P->>O: send output records
    P->>K: sendOffsetsToTransaction
    P->>K: commitTransaction
    K-->>P: Commit successful
    Note over C,O: Output and input offset share commit outcome
```

This is atomicity within Kafka. It does not mean a database or HTTP API called during processing also rolls back automatically if the transaction aborts.

### Configuring the transactional producer

Java producer configuration example:

```java
Properties props = new Properties();
props.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG, "broker-1:9092,broker-2:9092");
props.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
        StringSerializer.class.getName());
props.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
        StringSerializer.class.getName());
props.put(ProducerConfig.TRANSACTIONAL_ID_CONFIG,
        "order-transformer-instance-1");
props.put(ProducerConfig.ENABLE_IDEMPOTENCE_CONFIG, "true");
props.put(ProducerConfig.ACKS_CONFIG, "all");

KafkaProducer<String, String> producer = new KafkaProducer<>(props);
producer.initTransactions();
```

`transactional.id` must be unique among concurrently active producer instances. A logical instance can reuse its ID after restart so the new producer fences any leftover old instance. Do not configure the same ID across multiple instances running in parallel, as the new producer can fence the previous one.

When `transactional.id` is configured, idempotence is enabled subject to the Kafka client's constraints. `acks=all` is appropriate for transactional producers and is typically enforced automatically depending on version/configuration. Verify behavior with your deployed client version.

### Sending output and offsets in the same transaction

The skeleton below illustrates consume-transform-produce. It assumes the consumer is subscribed, receives a batch, and processes sequentially; exception handling and shutdown must be added per service lifecycle.

```java
ConsumerRecords<String, String> records =
        consumer.poll(Duration.ofMillis(500));

if (!records.isEmpty()) {
    producer.beginTransaction();
    try {
        Map<TopicPartition, OffsetAndMetadata> offsets = new HashMap<>();

        for (ConsumerRecord<String, String> record : records) {
            String transformed = validateAndTransform(record.value());
            producer.send(new ProducerRecord<>(
                    "orders.validated", record.key(), transformed));

            TopicPartition partition =
                    new TopicPartition(record.topic(), record.partition());
            offsets.put(partition,
                    new OffsetAndMetadata(record.offset() + 1));
        }

        producer.sendOffsetsToTransaction(offsets, consumer.groupMetadata());
        producer.commitTransaction();
    } catch (RuntimeException e) {
        producer.abortTransaction();
        throw e;
    }
}
```

This is a simplified example to clarify transaction boundaries. Production code must separately handle fatal errors such as fenced producers or sequence errors, commit timeouts with ambiguous outcomes, rebalances, and shutdown. Do not continue using a producer after fencing errors; for transaction errors, inspect state per API/version and abort/reinitialize or close the producer according to rules.

Downstream consumers must set `isolation.level=read_committed` if they should only see output from committed transactions. `read_uncommitted` consumers can read records belonging to open or aborted transactions, making them unsuitable when applications rely on transaction visibility.

## 3. Adding an HTTP call to a Kafka transaction does not make HTTP atomic

Consider the same example, except before committing Kafka, the application calls a payment API:

```java
producer.beginTransaction();
try {
    PaymentResult result = paymentClient.charge(order);
    producer.send(new ProducerRecord<>("payments.result", order.id(), result.toJson()));
    producer.sendOffsetsToTransaction(offsets, consumer.groupMetadata());
    producer.commitTransaction();
} catch (Exception e) {
    producer.abortTransaction();
    throw e;
}
```

This snippet **does not** create a distributed transaction encompassing the payment API. If `charge()` already collected the payment, yet `commitTransaction()` fails or the application crashes before commit, Kafka may abort the output and leave the input offset uncommitted. When the consumer re-reads the event, `charge()` may be called a second time.

```mermaid
sequenceDiagram
    participant C as Consumer
    participant P as Kafka producer transaction
    participant K as Kafka
    participant H as Payment HTTP API

    C->>P: beginTransaction
    P->>H: POST /charge
    H-->>P: Payment successful
    P->>K: Send output + input offsets
    P->>K: commitTransaction
    K--xP: Commit fails / process crashes
    Note over K: Input offset uncommitted; transactional output not visible
    C->>H: Retry same input event
    Note over H: Risk of charging a second time
```

A Kafka abort affects only records and offsets inside the Kafka transaction. It sends no compensating command to the payment API and cannot reverse a payment already processed.

### Failure windows to recognize

| Failure timing | Kafka state | External HTTP state | Risk |
|---|---|---|---|
| Before calling HTTP | Transaction uncommitted | No request yet | Input can replay normally |
| Request never reached server | Transaction may abort | No side effect yet | Retry is usually safe if confirmed request never arrived |
| Server executed, response timed out | Transaction may abort | Outcome unknown to client | Retry can create duplicate side effect |
| HTTP succeeded, Kafka commit succeeded | Output and offset committed | Side effect occurred | Flow completed as expected |
| HTTP succeeded, Kafka commit failed | Input offset uncommitted or commit outcome unknown | Side effect occurred | Input replay may call HTTP again |

Timeouts when calling `commitTransaction()` also need careful handling: the client may not immediately know whether the coordinator already committed the transaction. Do not assume every timeout means the transaction definitely aborted. Follow the Kafka client's state/error semantics and keep external side effects idempotent.

## 4. Database commits also sit outside Kafka transactions

Similar to HTTP, a SQL statement running inside a database transaction has its own commit. For example:

1. Consumer starts a Kafka transaction.
2. Database transaction updates `orders.status='PAID'` and commits.
3. Producer sends Kafka output and input offsets.
4. Kafka transaction aborts.

The database already committed while the Kafka offset did not commit. When the input event is re-read, the consumer may update the database again.

If you reverse the order and commit Kafka before the database, a subsequent database error can leave the offset advanced while business data was never written. No simple ordering between two local transactions can eliminate all failure windows.

```mermaid
flowchart TD
    A["Consume input event"] --> B["Kafka transaction begin"]
    B --> C["DB transaction update"]
    C --> D["DB commit succeeded"]
    D --> E["Kafka output + input offset"]
    E --> F{"Kafka commit?"}
    F -->|Succeeded| G["Both systems have results"]
    F -->|Abort / crash| H["DB still committed, Kafka input may replay"]
    H --> I["Duplicate DB side effect if not idempotent"]
```

Databases do not receive transaction markers from Kafka and have no way to automatically roll back a committed SQL transaction just because Kafka aborted. Conversely, the Kafka coordinator does not know whether the database committed.

## 5. Why not automatically use XA/2-phase commit?

Distributed transactions based on XA/2PC can coordinate certain XA-capable resource managers through a transaction coordinator. However, Kafka's standard transaction API is not a general `XAResource` that any JTA transaction manager can enlist alongside a database. Kafka uses its own transaction protocol consisting of transactional producers, transaction coordinators, and transaction markers.

To have a true distributed transaction, every participating resource must support the same coordination protocol, prepare/commit/rollback, and failure recovery. Standard HTTP REST APIs do not implement XA and do not hold a transaction in a prepared state waiting for a coordinator. Wrapping an HTTP call in `@Transactional` does not make the HTTP server an XA participant.

Some frameworks can synchronize commit ordering between two local transaction managers, such as a database transaction manager and `KafkaTransactionManager`. Such synchronization is useful for choosing commit order and narrowing certain failure windows, yet it is not equivalent to atomic distributed 2PC. If the second resource's transaction fails to commit after the first resource already committed, the system can still end up with one side succeeding and the other failing.

Therefore, when designing, verify specifically:

- Which resources actually participate in the same transaction coordinator?
- Is there a prepare phase and rollback capability before commit, or merely sequential commits?
- When a coordinator/process dies between two commits, how does recovery work?
- Does the HTTP provider support operation IDs/idempotency?
- Is the cost of holding connections, locks, and open transactions acceptable?

Do not call a configuration with two `@Transactional` annotations or two transaction managers "end-to-end atomic" without proving a genuine distributed transaction mechanism.

## 6. Safe database writes via the Inbox Pattern

When a consumer needs to update a database, a common pattern is writing the event ID to an inbox table and updating business data within the **same database transaction**. Only after the database transaction succeeds does the consumer commit the Kafka offset.

### Inbox table with a unique constraint

```sql
CREATE TABLE processed_events (
    source_name   VARCHAR(80) NOT NULL,
    event_id      VARCHAR(120) NOT NULL,
    processed_at  TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    PRIMARY KEY (source_name, event_id)
);
```

Inside the database transaction:

1. Insert `(source_name, event_id)` into the inbox.
2. If the new insert succeeds, apply the business change.
3. Commit the inbox marker and business update together.
4. If the event ID already exists, skip the previously applied side effect.

PostgreSQL example:

```sql
BEGIN;

WITH newly_processed AS (
    INSERT INTO processed_events(source_name, event_id)
    VALUES ('orders', 'evt-2026-00042')
    ON CONFLICT (source_name, event_id) DO NOTHING
    RETURNING event_id
)
UPDATE orders
   SET status = 'PAID', version = version + 1
 WHERE order_id = 'order-42'
   AND EXISTS (SELECT 1 FROM newly_processed);

COMMIT;
```

The `newly_processed` CTE returns a row only when the event ID is inserted for the first time, so the business update runs only for new events. This SQL uses PostgreSQL syntax; for other databases, use the equivalent insert-if-absent/upsert syntax and check affected-row counts inside the same transaction. Do not simply `SELECT` first and `INSERT` later, because two consumers can pass the check simultaneously. The unique constraint is what prevents race conditions.

Java example with Spring `JdbcTemplate`:

```java
@Service
public class OrderProjectionService {
    private final JdbcTemplate jdbc;

    public OrderProjectionService(JdbcTemplate jdbc) {
        this.jdbc = jdbc;
    }

    @Transactional
    public void applyOnce(OrderPaid event) {
        int inserted = jdbc.update("""
            INSERT INTO processed_events(source_name, event_id)
            VALUES (?, ?)
            ON CONFLICT (source_name, event_id) DO NOTHING
            """, "orders", event.eventId());

        if (inserted == 0) {
            return; // Duplicate: side effect was already applied.
        }

        jdbc.update("""
            UPDATE orders
               SET status = ?, version = ?
             WHERE order_id = ?
            """, "PAID", event.aggregateVersion(), event.orderId());
    }
}
```

When the database commits and the process dies before committing the Kafka offset, the event is redelivered. The inbox recognizes the event ID already exists and does not repeat the update; the listener can return successfully so the offset advances. If the business update rolls back, the inbox marker also rolls back so the next processing attempt can still retry.

Key condition: the inbox marker and business update must be in the same database transaction. An inbox does not protect a separate HTTP call outside that database.

## 7. Safer HTTP calls with idempotency keys

An HTTP timeout does not tell whether the server already executed the side effect. If the target API supports idempotency, the consumer should send a stable key derived from the event/command ID and keep that same key across all retries.

```java
public PaymentResponse charge(OrderPaid event) {
    String key = "payment-charge:" + event.eventId();

    return paymentClient.post()
            .uri("/charges")
            .header("Idempotency-Key", key)
            .body(event.toRequest())
            .retrieve()
            .body(PaymentResponse.class);
}
```

That header only works if the payment API actually supports it and stores results by key. Confirm:

- Does the same key with the same payload return the stored result?
- Is the same key with a different payload rejected or reprocessed?
- How long is the key retained; does the TTL cover potential retry and replay windows?
- Is there an operation lookup API when the client times out?
- Which errors are retried and which are final business outcomes?

If the provider does not support idempotency or operation lookup, outcomes after timeouts can be indeterminate. Use a system-managed command ID, persist command state, reconcile with the provider, or design compensating steps. No Kafka transaction can by itself stop an HTTP server from executing a side effect twice.

## 8. Using a command table to decouple HTTP from the poll loop

For slow HTTP calls or complex retries, the consumer can record a command in the database rather than calling the API directly inside the poll loop.

In the same DB transaction:

1. Insert the event ID into the inbox.
2. Insert a command into `external_commands` with status `PENDING`, a stable operation key, and the required payload.
3. Commit the database transaction.
4. Listener completes and the consumer commits the Kafka offset.

A separate worker reads pending commands, calls HTTP, and updates status to `SUCCEEDED`, `FAILED`, or `UNKNOWN`. For `UNKNOWN` outcomes caused by timeouts, the worker queries the operation by key before deciding to resend.

```mermaid
flowchart LR
    K["Kafka input"] --> C["Consumer listener"]
    C --> T["DB transaction"]
    T --> I["Inbox event ID"]
    T --> Q["Command PENDING"]
    C -->|After DB commit| O["Commit Kafka offset"]
    Q --> W["HTTP command worker"]
    W --> H["External API"]
    H -->|Known success| S["SUCCEEDED"]
    H -->|Timeout / unknown| U["UNKNOWN → query/reconcile"]
    U --> W
```

This pattern decouples HTTP processing time from the poll loop and improves retry observability. However, the worker still needs an idempotency key or operation lookup to handle crashes after the API succeeds yet before the command row is updated.

## 9. Transactional Outbox for the database → Kafka direction

Another problem arises when a service both updates a database and emits a Kafka event. Sending to Kafka and then committing the database can emit events for uncommitted changes; committing the database and then sending to Kafka can lose events if the process dies between the two operations.

Transactional outbox solves dual write by writing the business update and an outbox row inside the same database transaction:

```sql
CREATE TABLE outbox_events (
    event_id      VARCHAR(120) PRIMARY KEY,
    aggregate_id  VARCHAR(120) NOT NULL,
    event_type    VARCHAR(100) NOT NULL,
    payload       JSONB NOT NULL,
    created_at    TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP,
    published_at  TIMESTAMP NULL
);
```

The service commits business data and the outbox event together. A relay worker or CDC connector reads the outbox and publishes to Kafka. If the relay publishes successfully yet dies before saving progress, the event may be published again. Downstream consumers still need to deduplicate by event ID.

Outbox guarantees that the intent to emit an event is stored together with the business update in the database. It does not turn the database and Kafka into an XA transaction, and does not guarantee the relay sends only once in all scenarios.

## 10. Spring Kafka: two transaction managers do not automatically create distributed atomicity

Spring Kafka provides `KafkaTransactionManager` to manage Kafka transactions. When using a transactional listener container, the container can coordinate input processing, sending Kafka output, and committing offsets within a Kafka transaction.

Example producer transaction configuration in Spring Boot:

```yaml
spring:
  kafka:
    producer:
      transaction-id-prefix: order-service-${INSTANCE_ID}-
    consumer:
      enable-auto-commit: false
      properties:
        isolation.level: read_committed
```

`transaction-id-prefix` must produce non-colliding IDs across active application instances. Spring Kafka uses the producer factory to create transactional producers, and the listener container can participate in Kafka transactions per configuration.

Example service publishing Kafka output inside a transaction:

```java
@Service
public class OrderEventPublisher {
    private final KafkaTemplate<String, String> kafkaTemplate;

    public OrderEventPublisher(KafkaTemplate<String, String> kafkaTemplate) {
        this.kafkaTemplate = kafkaTemplate;
    }

    @Transactional("kafkaTransactionManager")
    public void publish(String orderId, String payload) {
        kafkaTemplate.send("orders.validated", orderId, payload);
    }
}
```

The exact transaction manager bean name and configuration depend on the application. `@Transactional("kafkaTransactionManager")` only manages the Kafka resource owned by that transaction manager.

If a service uses both `JpaTransactionManager` for the database and `KafkaTransactionManager` for Kafka, Spring can synchronize commit ordering between the local transactions per configuration. That does not mean both systems participate in an XA/2PC transaction. One resource may have committed while the other resource fails to commit. When no event loss between database and Kafka is required, transactional outbox is usually easier to recover and verify.

For consumer listeners calling a database, ensure the database transaction completes before the Kafka offset is committed if choosing at-least-once. The inbox pattern protects the case where the database commits while the offset has not committed. Do not assume merely adding `@Transactional` on a listener automatically spans Kafka, database, and HTTP.

## 11. Kafka Connect and target systems

Kafka Connect can move data between Kafka and databases/object storage/HTTP-capable sink connectors. However, delivery semantics depend on the connector, sink API, how the connector records offsets, and the target system's idempotency/transaction capabilities.

Before claiming a Connect pipeline is exactly-once, verify:

- Does the connector support exactly-once source/sink in your running version?
- Does the sink have transactions or upsert/idempotent keys?
- In what order does the connector save offsets and write target data?
- When a task restarts between sink write and offset commit, can data be written twice?
- Can you deduplicate by primary key/event ID or reconcile after restart?

Do not infer that because a connector uses Kafka transactions, every database sink or HTTP endpoint is covered by Kafka transactions. Connector guarantees must be verified in the documentation and tests of that specific connector.

## 12. Pattern selection matrix

| Workflow | Transaction boundary | Patterns to consider |
|---|---|---|
| Kafka input → Kafka output | Kafka transaction covers output and input offsets | Transactional producer, `sendOffsetsToTransaction()`, downstream `read_committed` |
| Kafka input → database | Separate DB transaction, separate Kafka offset | Inbox/unique event ID; DB commit before offset commit |
| Kafka input → HTTP API | HTTP side effect outside Kafka transaction | Idempotency key, operation lookup, command table, and reconciliation |
| Database update → Kafka event | DB and Kafka are two resources | Transactional outbox + relay/CDC; idempotent consumer |
| Kafka input → DB command → HTTP worker | DB transaction writes inbox and command | Command state machine, idempotency, and controlled retries |
| Multi-service workflow | Multiple independent local transactions | Saga, timeouts, compensating actions, and reconciliation |
| Kafka Connect → external sink | Depends on connector and sink | Verify connector guarantees, upsert/dedup, and recovery |

## 13. Testing failure windows

To verify semantics, do not test only the happy path. Deliberately stop processes or disrupt connections at these points:

1. Before external side effects begin.
2. After the external server performs the side effect yet before the client receives the response.
3. After the database commits yet before Kafka offset commit.
4. After Kafka output is sent yet before `commitTransaction()`.
5. While `commitTransaction()` times out and the outcome is unknown.
6. After the outbox relay publishes yet before saving the published state.
7. When retrying an event that was already processed successfully.

For each test, verify:

- Did the Kafka input offset advance properly?
- Is transactional output visible to `read_committed` consumers?
- Did the database receive one or multiple side effects for the same event ID?
- Did the HTTP provider receive one or multiple operations for the same idempotency key?
- Is inbox/outbox/command state sufficient to recover?
- Does reconciliation detect `UNKNOWN` outcomes?

## 14. Common misconceptions

- **"A Kafka transaction includes every statement running inside the `try` block."** Only Kafka operations managed by the transactional producer belong to that transaction.
- **"Aborting a Kafka transaction refunds an HTTP payment."** Kafka cannot roll back a side effect already executed on an HTTP provider.
- **"Database `@Transactional` and Kafka `@Transactional` automatically create atomicity."** Two local transaction managers do not automatically become distributed 2PC.
- **"`sendOffsetsToTransaction()` commits database offsets."** This API sends consumer group offsets into the Kafka transaction; it does not control DB transactions.
- **"An idempotent producer prevents duplicate HTTP calls."** Producer idempotence only protects retries during Kafka writes within its supported scope.
- **"`read_committed` makes HTTP side effects exactly-once."** Isolation level only controls which Kafka transaction records consumers see.
- **"Outbox never publishes duplicates."** A relay can republish after a crash; event IDs and downstream deduplication are still necessary.
- **"Kafka Connect sinks are always exactly-once."** Guarantees depend on the specific connector, sink, and configuration.

## 15. Production design checklist

- [ ] Clearly map which resources sit inside the Kafka transaction and which sit outside.
- [ ] Use a unique `transactional.id` for each active producer instance.
- [ ] Consume-transform-produce sends output and input offsets in the same Kafka transaction.
- [ ] Consumers needing transaction visibility use `isolation.level=read_committed`.
- [ ] Never call HTTP/database assuming a Kafka abort will roll back side effects.
- [ ] Database consumers put inbox/event ID and business updates in the same DB transaction.
- [ ] HTTP requests use stable idempotency keys or operation lookup/reconciliation.
- [ ] Use outbox for database updates that must emit Kafka events.
- [ ] Never call two local transaction managers XA/atomic without an actual distributed coordinator/resource.
- [ ] Retries are bounded with backoff, jitter, and explicit handling of unknown timeout outcomes.
- [ ] Kafka Connect guarantees are verified per specific connector/version/sink.
- [ ] Fault-injection tested across windows between external side effects and Kafka commits.
- [ ] Metrics, event IDs, correlation IDs, and recovery/reconciliation runbooks exist.

Kafka transactions are very useful for coordinating output records and input offsets within Kafka's scope. When a workflow touches HTTP or a database, each system has its own transactions and failure windows. Reliable design keeps that boundary clear: use Kafka transactions for Kafka, inbox/idempotency for side effects when consuming, outbox for database-to-Kafka, and retries/reconciliation/Sagas for services that cannot roll back together.
