# Testing Duplicate Records, Commit Failures, and Aborted Transactions

Kafka commonly provides **at-least-once** processing when a consumer performs side effects before committing offsets. If an application finishes processing a record yet the offset commit fails, the record can be redelivered after a consumer restart or partition reassignment. Producer retries can also create situations requiring duplicate control. Therefore, applications must test handling duplicates safely.

Kafka transactions add the ability to write multiple records and commit consumed offsets within a single Kafka transaction. An aborted transaction is not visible as committed data to consumers using `read_committed`. A `read_uncommitted` consumer can read even records belonging to aborted transactions. These differences must be tested directly against a broker to confirm actual configuration and behavior.

This lesson guides you in writing tests for three failure-prone scenarios in event-streaming systems: duplicate delivery, failed offset commits, and aborted transactional records. Examples are framed in Java/Spring Kafka, where producers, consumers, databases, and transactions must coordinate properly.

## Learning Objectives

After this lesson, you will be able to:

- Distinguish duplicates caused by producer retries from duplicates caused by consumer reprocessing.
- Explain why failed offset commits can lead to redelivery.
- Design idempotent consumers using event IDs, inbox tables, or unique constraints.
- Write unit tests simulating commit failures and verifying side effects occur only once.
- Write integration tests confirming `read_committed` skips records from aborted transactions.
- Test transaction commits/aborts and consumer behavior when reading transactional topics.
- Test committing output records together with consumed offsets in one Kafka transaction.
- Choose Embedded Kafka or Testcontainers appropriately for the required test depth.

## 1. Classifying Duplicate Types

A record can appear multiple times at the processing layer for different reasons. Before writing tests, identify where the duplicate originates.

### Producer Retries

A producer sends a record yet receives no response due to a timeout or network error. The producer may retry the request. With an idempotent producer, Kafka uses a producer ID and sequence number to recognize retries of the same batch within a session and prevent duplicate appends from supported retries.

However, idempotence does not eliminate two separate business sends. If the application calls `send()` twice for the same event ID, those are two independent sends and Kafka may store both. Nor does an idempotent producer replace deduplication across producer sessions or across different applications.

### Consumer Redelivery

A consumer reads a record, executes side effects, and then commits the offset. If the process stops before the commit succeeds, the group may re-read that record. This is normal at-least-once behavior.

Example:

~~~mermaid
sequenceDiagram
    participant K as Kafka
    participant C as Consumer
    participant DB as Database

    K->>C: Record offset 25
    C->>DB: Update order
    DB-->>C: Commit succeeded
    C->>K: Commit offset 26
    K--xC: Commit failed or response timeout
    Note over C,K: Group may re-read offset 25
    K->>C: Redelivery offset 25
    C->>DB: Reprocess record
~~~

If the database updated yet the offset was not committed, the re-read may execute the side effect a second time. Consumers must be idempotent so the same event does not mutate business state repeatedly.

### Duplicates from Re-Sending Business Events

An upstream service may re-emit the same event due to HTTP-layer retries, re-run batch jobs, or users clicking submit twice. Even when Kafka producer idempotence is enabled, two separate `send()` calls still create two records.

Consequently, an event ID should flow end-to-end and be used at the consumer or target system to identify already-processed events.

| Duplicate Source | Example | Control Mechanism |
|---|---|---|
| Producer retry of same batch | Broker wrote batch yet response was lost | Idempotent producer |
| Business re-submission | API emits the same event twice | Event ID and deduplication |
| Consumer processed yet offset commit failed | Record re-read after restart/rebalance | Idempotent consumer, inbox |
| Intentional replay | Re-reading topic from earliest | Idempotency key and suitable target store |

## 2. Consumer Idempotency

An idempotent operation can execute multiple times with the same input without altering the final business outcome beyond the first application.

In event-driven applications, a common pattern is storing the event ID in an inbox table with a unique constraint. Inserting the event ID and updating business data must happen inside the same database transaction.

Table example:

~~~sql
CREATE TABLE processed_events (
    event_id VARCHAR(100) PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL
);
~~~

The consumer receives an event with ID `evt-1001`. If the ID does not yet exist, the application inserts the ID and applies the business change. If the ID already exists, the application skips the side effect while still allowing the offset to advance after confirming the record was already handled.

Illustrative Spring code:

~~~java
public record OrderPaid(
        String eventId,
        String orderId,
        BigDecimal amount
) {
}
~~~

~~~java
@Service
public class OrderPaidHandler {

    private final ProcessedEventRepository processedEvents;
    private final AccountRepository accounts;

    public OrderPaidHandler(
            ProcessedEventRepository processedEvents,
            AccountRepository accounts) {
        this.processedEvents = processedEvents;
        this.accounts = accounts;
    }

    @Transactional
    public void handle(OrderPaid event) {
        boolean firstDelivery =
                processedEvents.insertIfAbsent(event.eventId());

        if (!firstDelivery) {
            return;
        }

        accounts.applyPayment(event.orderId(), event.amount());
    }
}
~~~

`insertIfAbsent` must be implemented via a unique constraint or atomic conflict-handling insert statement. Never perform a `SELECT` followed by an `INSERT`, because two consumer threads could both observe the ID as absent and both execute the side effect.

When the inbox insert and account update live in the same database transaction, a failure between them rolls back both. If the side effect calls an external API, a database transaction cannot roll back that API; pass the event ID as an idempotency key to the target service or use an appropriate coordination workflow.

## 3. Unit Test: Sending the Same Event Twice Causes Only One Side Effect

Unit tests should verify business invariants without depending on how Kafka delivers records.

JUnit 5 example:

~~~java
class OrderPaidHandlerTest {

    private ProcessedEventRepository processedEvents;
    private AccountRepository accounts;
    private OrderPaidHandler handler;

    @BeforeEach
    void setUp() {
        processedEvents = new InMemoryProcessedEventRepository();
        accounts = new InMemoryAccountRepository();
        handler = new OrderPaidHandler(processedEvents, accounts);
    }

    @Test
    void duplicateEventChangesAccountOnlyOnce() {
        OrderPaid event = new OrderPaid(
                "evt-1001",
                "order-42",
                new BigDecimal("125.00")
        );

        handler.handle(event);
        handler.handle(event);

        assertEquals(
                new BigDecimal("125.00"),
                accounts.balanceFor("order-42")
        );
        assertEquals(1, processedEvents.countByEventId("evt-1001"));
    }
}
~~~

An in-memory repository is only a test double for logic. Add integration tests against a real or compatible test database to verify unique constraints, transaction rollbacks, and concurrent conflict handling.

Additional cases to include:

- Two threads processing the same event ID concurrently.
- Same event ID with different payloads: the system must detect or log the contract violation rather than silently treating it as another valid event.
- Two distinct event IDs sharing the same order ID: both are distinct events and must be applied per business rules.
- Database failure after inbox insert: transaction rolls back so a retry can still process.
- Database commit succeeds yet Kafka offset is uncommitted: redelivery causes no extra side effect.

## 4. Failed Offset Commits Can Cause Record Redelivery

For consumers with auto-commit disabled using manual commits, applications typically process records first and then call `commitSync` or `commitAsync`. If the commit fails, the group may not record the new offset. When the partition is reassigned or the consumer restarts, already-processed records can be read again.

Manual processing example:

~~~java
ConsumerRecord<String, OrderPaid> record = records.iterator().next();

handler.handle(record.value());

TopicPartition partition =
        new TopicPartition(record.topic(), record.partition());

OffsetAndMetadata nextOffset =
        new OffsetAndMetadata(record.offset() + 1);

consumer.commitSync(Map.of(partition, nextOffset));
~~~

The committed offset is the next position to read, so `record.offset() + 1` must be used. In real applications, commit only the contiguous processed offsets per partition, especially when processing asynchronously or polling batches.

### Causes of Commit Failure

- Consumer lost partition ownership after a rebalance.
- Commit sent with a stale generation or member metadata.
- Broker or group coordinator did not respond before timeout.
- Consumer closed or lost connection while commit was in flight.
- Application attempted to commit an invalid offset or one past processed positions.

`CommitFailedException` typically indicates the group no longer accepts commits from that consumer, e.g., due to a rebalance. `TimeoutException` can leave the commit outcome ambiguous: the broker might have processed the request while the response was lost. Thus, never conclude every commit exception means the offset was definitely not saved.

### Testing Commit Failure with a Test Double

Extracting the commit operation into a small dependency makes deterministic failure injection easy in unit tests:

~~~java
public interface OffsetCommitter {
    void commit(TopicPartition partition, long nextOffset);
}
~~~

~~~java
public class OrderConsumerWorker {

    private final OrderPaidHandler handler;
    private final OffsetCommitter committer;

    public OrderConsumerWorker(
            OrderPaidHandler handler,
            OffsetCommitter committer) {
        this.handler = handler;
        this.committer = committer;
    }

    public void process(ConsumerRecord<String, OrderPaid> record) {
        handler.handle(record.value());

        TopicPartition partition =
                new TopicPartition(record.topic(), record.partition());

        committer.commit(partition, record.offset() + 1);
    }
}
~~~

Test simulating a commit failure after the handler ran:

~~~java
@Test
void redeliveryAfterCommitFailureDoesNotRepeatSideEffect() {
    OrderPaid event = new OrderPaid(
            "evt-2001",
            "order-77",
            new BigDecimal("80.00")
    );

    ConsumerRecord<String, OrderPaid> record =
            new ConsumerRecord<>("orders.paid", 0, 15L, "order-77", event);

    OffsetCommitter failingCommitter = (partition, offset) -> {
        throw new SimulatedCommitFailure();
    };

    OrderConsumerWorker firstAttempt =
            new OrderConsumerWorker(handler, failingCommitter);

    assertThrows(
            SimulatedCommitFailure.class,
            () -> firstAttempt.process(record)
    );

    OffsetCommitter successfulCommitter = (partition, offset) -> {
        // Test double: commit succeeded.
    };

    OrderConsumerWorker retry =
            new OrderConsumerWorker(handler, successfulCommitter);

    retry.process(record);

    assertEquals(
            new BigDecimal("80.00"),
            accounts.balanceFor("order-77")
    );
}
~~~

This test proves the handler is idempotent when the same record is redelivered after a commit failure. It does not replace integration tests with the Kafka group coordinator; the test double only verifies application reaction at the commit boundary.

### Testing Redelivery with a Real Broker

An integration test can:

1. Create a single-partition topic and a consumer group with a fixed ID.
2. Send an event to the topic.
3. Consumer A reads the record and applies the side effect to the test store.
4. Stop Consumer A before committing the offset.
5. Start Consumer B with the same group ID.
6. Verify Consumer B receives the record again.
7. Run the idempotent handler and verify the side effect occurred only once.

To test specific commit failures, use a commit adapter that supports fault injection or create a controlled rebalance scenario. Do not rely on random timing of an accidental rebalance as your only test, as that causes flakiness.

For commit timeouts, test both possibilities: the broker did not save the offset, and the broker saved the offset yet the response was lost. Idempotency mechanisms must remain safe in both cases.

## 5. Idempotent Producer and Scope of Protection

A producer can enable idempotence so Kafka recognizes batch retries within the same producer session:

~~~properties
enable.idempotence=true
acks=all
retries=2147483647
max.in.flight.requests.per.connection=5
~~~

Modern Kafka clients typically enable idempotence by default when settings are compatible, though you should configure and verify explicitly per client version. When idempotence is enabled, `max.in.flight.requests.per.connection` must stay within Kafka's supported limit; the current maximum is 5.

Spring Boot configuration example:

~~~yaml
spring:
  kafka:
    producer:
      acks: all
      properties:
        enable.idempotence: true
        max.in.flight.requests.per.connection: 5
~~~

Producer idempotence guards against duplicates from retries identified by producer ID and sequence number. It does not ensure each event ID exists only once in a topic if the application explicitly calls `send` multiple times, if another producer emits the same event, or if a business replay creates a new batch.

Thus, tests must distinguish:

| Check | What to Verify |
|---|---|
| Calling `send` twice with the same event ID | Two independent sends can produce two records |
| Retrying the same batch within a producer session | Idempotence prevents duplicates from supported retries |
| Producer restarts and re-sends an old event | Consumer still requires event-ID deduplication |
| Two producers send the same event ID | Business/database idempotency protects side effects |

To test broker-level retries, use a network proxy or fault injection to drop responses after the broker receives the request. That is an advanced test; do not substitute calling `send` twice and concluding idempotence works.

## 6. Transactional Records and Aborted State

Kafka producer transactions allow grouping multiple sends into a single commit or abort unit. If a producer calls `abortTransaction`, records in that transaction are not considered committed data.

Consumers have the `isolation.level` property to choose what data to read:

| Value | Behavior |
|---|---|
| `read_uncommitted` | Reads committed, open, and aborted transactional records (per observable log progress) |
| `read_committed` | Returns only committed transactional records and non-transactional records; skips records from aborted transactions |

`read_uncommitted` is the default for Kafka consumers. For transactional pipelines, downstream applications typically need `read_committed` so they do not apply aborted records.

### Last Stable Offset (LSO)

Under `read_committed`, a consumer does not read past the Last Stable Offset (LSO)—the safe boundary preceding the earliest open transaction in the partition. If an unfinished transaction exists, subsequent records may not yet be returned to a `read_committed` consumer until that transaction commits or aborts.

This can temporarily prevent a consumer from seeing records appended behind an open transaction even though the log end offset has increased. When testing, distinguish log end offset from LSO and do not conclude data was lost just because records did not appear yet in a poll.

~~~mermaid
flowchart TD
    A["Append record in transaction T1"] --> B["T1 is open"]
    B --> C["Subsequent regular record"]
    C --> D{"How does T1 end?"}
    D -->|Commit| E["read_committed can read T1 and subsequent records"]
    D -->|Abort| F["read_committed skips T1 records"]
    F --> G["read_committed continues to subsequent records"]
    B --> H["read_uncommitted may see T1 records before completion"]
~~~

## 7. Integration Test: read_committed Skips Aborted Transactions

Transaction semantics must be tested against a real Kafka broker or a transaction-capable test environment. Mock producers/consumers cannot prove the broker wrote transaction markers and enforced isolation properly.

A transactional producer needs a unique `transactional.id` across active producers and must call `initTransactions()` before sending:

~~~java
Properties producerProps = new Properties();
producerProps.put(
        ProducerConfig.BOOTSTRAP_SERVERS_CONFIG,
        bootstrapServers
);
producerProps.put(
        ProducerConfig.TRANSACTIONAL_ID_CONFIG,
        "testing-abort-" + UUID.randomUUID()
);
producerProps.put(
        ProducerConfig.ENABLE_IDEMPOTENCE_CONFIG,
        "true"
);
producerProps.put(
        ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
        StringSerializer.class.getName()
);
producerProps.put(
        ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
        StringSerializer.class.getName()
);

KafkaProducer<String, String> producer =
        new KafkaProducer<>(producerProps);

producer.initTransactions();
~~~

Send a record and abort:

~~~java
producer.beginTransaction();

producer.send(
        new ProducerRecord<>(
                "tx-events",
                "order-42",
                "must-not-be-visible-as-committed"
        )
).get();

producer.abortTransaction();
~~~

Once the abort completes, send a regular record as an end marker for the test:

~~~java
nonTransactionalProducer.send(
        new ProducerRecord<>("tx-events", "marker", "after-abort")
).get();
~~~

Create two consumers with distinct group IDs and different configurations:

~~~java
Properties consumerProps = new Properties();
consumerProps.put(
        ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
        bootstrapServers
);
consumerProps.put(
        ConsumerConfig.GROUP_ID_CONFIG,
        "abort-test-" + UUID.randomUUID()
);
consumerProps.put(
        ConsumerConfig.AUTO_OFFSET_RESET_CONFIG,
        "earliest"
);
consumerProps.put(
        ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG,
        "false"
);
consumerProps.put(
        ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class.getName()
);
consumerProps.put(
        ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class.getName()
);

// Choose one of the two modes:
consumerProps.put(
        ConsumerConfig.ISOLATION_LEVEL_CONFIG,
        "read_committed"
);
~~~

Expected outcomes:

| Consumer | Record in Aborted Transaction | Marker Record After Abort |
|---|---|---|
| `read_uncommitted` | May be read | Read |
| `read_committed` | Not returned | Read |

In the test, poll until the marker arrives or the timeout expires. With `read_committed`, the marker confirms the consumer has passed the aborted transaction's boundary. Polling only once and observing an empty list could cause a false conclusion simply because the broker had not yet returned data or LSO had not advanced to the marker.

After verification, close consumers and producers in `finally` or `try-with-resources` to release connections.

## 8. Testing Kafka Transaction Commits and Aborts

Beyond verifying consumers skip aborted records, test that committed transactions expose all expected records.

### Transaction Commit

1. Producer calls `beginTransaction()`.
2. Producer sends one or more records.
3. Producer calls `commitTransaction()`.
4. A `read_committed` consumer reads all records in the transaction.

If a transaction includes multiple output records, a `read_committed` consumer must never observe a partial transaction as committed. Transaction markers govern record visibility.

### Transaction Abort

1. Producer calls `beginTransaction()`.
2. Producer sends records.
3. Producer calls `abortTransaction()`.
4. A `read_committed` consumer returns no records from that transaction.
5. A `read_uncommitted` consumer may return the aborted records.

Test both commit and abort, because testing only abort does not prove the commit path works.

### Transaction Timeout and Producer Fencing

A transaction may abort due to explicit application abort, timeout, or producer fencing. If two producers use the same `transactional.id`, the newer producer can fence the older one. The older producer must not be able to keep committing transactions once fenced.

Tests should verify:

- A fenced producer receives an error on subsequent transactional operations.
- Aborted transactions remain invisible to `read_committed` consumers.
- The new producer with that transactional ID can initialize a fresh session properly.
- The application handles transaction errors and stops treating those records as committed.

Never share a fixed `transactional.id` across parallel tests. Generate a distinct ID per test or worker so tests do not fence each other.

## 9. Consume-Transform-Produce: Atomic Output and Offset Commits

An important processing pattern is a consumer reading input, a producer writing output, and committing input offsets within the same Kafka transaction. If the transaction commits, both output and offsets take effect. If the transaction aborts, output stays invisible to `read_committed` and input offsets do not advance via that transaction.

A transactional producer supports this operation:

~~~java
producer.beginTransaction();

producer.send(
        new ProducerRecord<>(
                "orders.enriched",
                orderId,
                enrichedEvent
        )
);

producer.sendOffsetsToTransaction(
        Map.of(
                inputPartition,
                new OffsetAndMetadata(inputRecord.offset() + 1)
        ),
        consumer.groupMetadata()
);

producer.commitTransaction();
~~~

The input consumer must have auto-commit disabled. The offset passed to `sendOffsetsToTransaction` is the next offset to read, not the offset just processed.

Test both branches:

| Transaction Outcome | Output Topic with `read_committed` | Input Group Offset |
|---|---|---|
| Commit | Output record appears | Offset advances |
| Abort | Output record does not appear | Offset is not committed by that transaction |

After the abort branch, restart a consumer in the same group ID and verify the input record is re-read. This is a critical check to catch applications writing output without committing offsets atomically or committing offsets outside the transaction.

When checking offsets, use `AdminClient` or consumer group describe to read committed offsets after the transaction finishes. Do not rely solely on the old consumer's in-memory position because polling can advance position even when committed offsets did not change.

## 10. Spring Kafka: Transactions and Testing

Spring Kafka supports transactions via a transactional producer factory and `KafkaTransactionManager` or listener-container transactions. When using transactions, the producer factory requires a `transactionIdPrefix` unique across running producer instances.

Configuration example:

~~~yaml
spring:
  kafka:
    producer:
      transaction-id-prefix: local-orders-tx-
      properties:
        acks: all
        enable.idempotence: true
    consumer:
      enable-auto-commit: false
      properties:
        isolation.level: read_committed
~~~

The prefix must be unique across application instances running concurrently in the same cluster. Spring Kafka builds specific transactional IDs from the prefix and a producer suffix.

With `KafkaTemplate`, you can test local transactions using `executeInTransaction`:

~~~java
@Test
void abortedTemplateTransactionIsInvisibleToReadCommittedConsumer() {
    assertThrows(
            IllegalStateException.class,
            () -> kafkaTemplate.executeInTransaction(operations -> {
                operations.send(
                        "orders.transactional",
                        "order-42",
                        "temporary-output"
                );

                throw new IllegalStateException("force abort");
            })
    );

    // Poll a consumer configured with isolation.level=read_committed.
    // Confirm temporary-output is absent.
}
~~~

When the callback throws an exception, the transaction aborts and the exception propagates to the caller. Tests must wait for a consumer to read past a suitable log marker before asserting the record is absent.

For listener containers using a transaction manager, test both exceptions inside listeners and rollback behavior. Depending on configuration, an exception may abort the transaction, trigger redelivery, or route to an error handler/recoverer. Explicitly verify the application's retry and DLT policies instead of assuming all exceptions behave identically.

### Embedded Kafka or Testcontainers?

| Tool | Suitable For | Notes |
|---|---|---|
| Embedded Kafka | Fast Spring Kafka tests in the JVM, verifying basic listeners and serialization | Broker version and config must be compatible; verify transaction support in the version used |
| Testcontainers Kafka | Integration tests close to deployment broker, transactions, isolation, groups, and networking | Slower startup, requires Docker |
| MockConsumer / test double | Unit testing processing logic, commit failure injection, retry policies | Does not verify broker transaction markers, replication, or real metadata |

For aborted transactions and `read_committed`, prefer integration tests with a real broker. For deduplication logic, test doubles and database integration tests usually provide faster feedback. You do not have to force every test into a single category.

## 11. Test Matrix for a Kafka Pipeline

A good test suite verifies observable outcomes at consumers and target systems, not merely that a producer method was invoked.

| Scenario | Setup | Expected Outcome |
|---|---|---|
| Sending same event ID twice | Call producer twice or replay record | Consumer produces only one business side effect |
| Producer retries same batch | Idempotence enabled and fault injection | No duplicate appends for supported retries |
| Database commits, Kafka offset commit fails | Process record then inject commit failure | Record may be redelivered yet side effects do not repeat |
| Committing offset before processing completes | Simulate wrong commit order | Test exposes risk of skipping records after restart |
| Transaction commit | Send record in transaction then commit | `read_committed` observes the record |
| Transaction abort | Send record then abort | `read_committed` does not observe the record |
| Reading aborted records | Same topic with `read_uncommitted` | May observe aborted records |
| Open transaction | Send record, keep transaction unfinished | `read_committed` pauses at LSO |
| Consume-transform-produce commit | Output and input offset in one transaction | Both output and offset commit |
| Consume-transform-produce abort | Abort transaction after sending output | Output stays invisible and input offset does not advance via transaction |
| Producer fenced | Two producers share the same transactional ID | Old producer cannot keep committing |

Run tests with isolated group and topic state. Use unique topic/group IDs per test or clean up data deterministically so tests do not depend on execution order.

## 12. Avoiding Flaky Tests and False Positives

### Never Assert Based on a Single Poll

Consumers may need time to fetch metadata, receive assignments, wait for transaction markers, or wait for LSO to advance. Use a finite deadline and loop polling until the expected condition is met. Avoid long fixed sleeps that slow the suite without guaranteeing synchronization.

### Separate Topics and Groups Between Tests

If multiple tests share topics and group IDs, records from an earlier test can cause later tests to read wrong data. Give each test its own topic/group names or a fixture with controlled cleanup and offsets.

### Wait for Assignment Before Sending Records

If a consumer test subscribes via a group, wait for partition assignment to finish before sending or inspecting data. If using manual `assign`, specify the exact partition and seek to the intended offset.

### Never Treat an Empty Poll as Proof of Abort

An empty poll can happen simply because data is not ready yet, metadata has not arrived, or a transaction has not completed. Use a post-transaction marker and a deadline to confirm the consumer moved past the region under test.

### Verify Committed Offsets Separately from Consumer Position

Consumer position is the current cursor inside the consumer process, whereas committed offset is the progress saved for the group. When testing transactions or commit failures, query committed offsets from the broker after operations finish.

### Manage Resources and Timeouts

Close producers, consumers, AdminClient, and containers after tests. Transaction timeouts, request timeouts, and test deadlines must be large enough for CI yet finite. When waiting for broker startup or transaction completion, synchronize on observable conditions rather than raising timeouts indefinitely.

## 13. Pre-Completion Test Checklist

- [ ] Distinguished duplicates from producer retries, business duplicates, and consumer redelivery.
- [ ] Producer idempotence is configured and tested within its scope.
- [ ] Consumers have event IDs or suitable idempotency mechanisms.
- [ ] Inbox insert and database side effects execute in the same transaction.
- [ ] Tests simulate commit failures after side effects complete.
- [ ] Integration tests verify records can be redelivered when offsets remain uncommitted.
- [ ] `read_committed` skips records from aborted transactions.
- [ ] `read_uncommitted` demonstrates the difference from `read_committed`.
- [ ] Both transaction commit and abort tests have assertions.
- [ ] LSO behavior during open transactions is tested.
- [ ] For consume-transform-produce, outputs and input offsets commit in the same transaction.
- [ ] Tests use isolated topics/groups/transactional IDs and close resources afterward.
- [ ] A single empty poll is never used as sole proof that aborted records are unreadable.

## Conclusion

Duplicate delivery must be anticipated in Kafka systems, especially when consumers execute side effects before committing offsets. Producer idempotence handles batch retries within its supported scope, while event IDs and consumer idempotency protect business state when records are re-sent or reprocessed. Commit failures can trigger redelivery, and timeouts can even leave commit status ambiguous.

Kafka transactions allow committing or aborting groups of records; `read_committed` returns only committed data and respects the Last Stable Offset. Combining output records with consumed offsets in the same transaction lets applications control pipeline atomicity. Use unit tests for idempotency logic and commit failures, integration tests with a real broker for transactions/isolation, and verify outcomes across topics, committed offsets, and target systems.