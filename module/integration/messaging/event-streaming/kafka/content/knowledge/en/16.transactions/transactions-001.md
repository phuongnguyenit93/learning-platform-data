# How Idempotent Producers and Transactional Producers Differ

In the **KAFKA** module, learners build event streaming systems with Apache Kafka, understand topics, partitions, offsets, producers, consumer groups, replication, and KRaft; implement Java/Spring Kafka event flows, handle retries, ordering, and transactions; integrate Kafka Connect/Streams; and monitor, optimize, and recover clusters. This lesson distinguishes two producer-side guarantee mechanisms: **idempotent producer** and **transactional producer**.

An idempotent producer helps Kafka recognize resent requests caused by retries to avoid writing duplicate records within the scope of a producer identity and partition. A transactional producer uses a transaction coordinator to group multiple Kafka operations into a single commit or abort unit, which can include output records across multiple partitions and consumer offsets. A transactional producer uses idempotence, but idempotence alone does not create a multi-partition transaction.

## 1. Learning objectives

After this lesson, you can:

- Explain how duplicates can appear when a producer retries after a timeout.
- Describe how Producer ID, producer epoch, and sequence number support idempotence.
- Identify the guarantee scope and limitations of an idempotent producer.
- Explain `transactional.id`, transaction coordinator, and transaction markers.
- Distinguish idempotent retries from transaction commit/abort.
- Compare the atomicity scope of an idempotent producer and a transactional producer.
- Write a Java producer with idempotence enabled and a Java transactional producer.
- Combine output records with consumer offsets using `sendOffsetsToTransaction()`.
- Configure and use transactions with Spring Kafka.
- Recognize why Kafka transactions do not automatically extend to external databases or HTTP APIs.

## 2. Why are two different mechanisms needed?

Suppose an application emits an `OrderCreated` event to the `orders` topic. The producer sends the record, the broker writes it successfully, but the response is lost on the return path. The producer sees a timeout and does not know whether the broker wrote the record or not.

If the producer resends the record as a new request, the broker could write another copy. An idempotent producer solves this protocol retry case by identifying the request based on producer identity and sequence number.

Another problem is more complex: the application reads events from the `orders` topic, processes them, and writes events to the `shipments` topic. At the same time, the application must commit input offsets. If output is written while the input offset is not committed, when the application restarts, the input event may be re-read and produce duplicate output. If the offset is committed before the output succeeds, the application may lose output.

A transactional producer solves this problem by placing output records and consumer offsets into the same Kafka transaction. Kafka decides to commit or abort that entire group of operations.

The two mechanisms handle two different scopes:

- Idempotence: a resent request due to retry does not create extra duplicate records within the Kafka producer protocol scope.
- Transaction: multiple Kafka operations are committed or aborted as a single unit.

## 3. How do duplicates happen when a producer retries?

Suppose a producer sends record R to partition `orders-0`:

~~~text
1. Producer sends request containing R.
2. Leader appends R at offset 100.
3. Broker sends success response.
4. Response is lost due to network.
5. Producer does not receive response and times out.
6. Producer resends request.
~~~

If the broker does not recognize the resent request, R may be appended again at offset 101. Consumers will see two records even though the application intended to send once.

This is an **ambiguous outcome** situation: the producer does not know whether the previous request was already written by the broker. Retrying is necessary to recover from transient errors, but retrying without an identification mechanism can create duplicates.

Two types of duplication must be distinguished:

- **Protocol retry duplicate:** the same request is resent due to a timeout or network error. An idempotent producer is designed to handle this situation.
- **Application duplicate:** the application calls `send()` twice for the same business event, or reruns work after a restart using a new producer identity. An idempotent producer does not automatically infer that those two `send()` calls represent the same business action.

If the business domain has an event ID such as `order-event-123`, the consumer or target system may still need deduplication by event ID.

## 4. What is an idempotent producer?

An **idempotent producer** is a Kafka producer that uses a producer identifier and sequence number so the broker can detect retry requests that were already written earlier. When the same batch is resent according to the protocol, the broker does not append another copy of that batch.

Idempotence focuses on protecting a producer's write operations to partitions. It does not group multiple partitions into an atomic transaction.

### 4.1. Key components

| Component | Role |
|---|---|
| Producer ID (PID) | Producer identifier at the Kafka protocol level. |
| Producer epoch | Producer generation, helping distinguish the current producer session from old sessions. |
| Sequence number | Sequence number of the producer's record batches per partition. |
| Partition leader | Tracks producer state and sequence to identify valid batches or retry batches. |

Sequence numbers are tracked per producer identity and partition. The broker uses them to detect new batches, resent batches, and invalid sequence cases.

### 4.2. Retry flow with an idempotent producer

~~~mermaid
sequenceDiagram
    participant P as Idempotent Producer
    participant L as Partition Leader

    P->>L: Produce batch (PID, epoch, sequence=10)
    L->>L: Append batch at offset 100
    L--xP: Response lost
    P->>L: Retry same batch, sequence=10
    L->>L: Recognize batch already appended
    L-->>P: Return result without appending duplicate
~~~

The broker recognizes the retry request based on producer metadata and sequence. The retry request is not written a second time.

### 4.3. What does idempotence guarantee?

When configured and used properly:

- Producer retries do not create duplicates from resending the same batch.
- Write order within a partition is preserved during request retries.
- The producer can recover from certain transient errors without creating extra records from retries.
- Applications can combine idempotence with `acks=all` to increase write reliability.

### 4.4. What does idempotence not guarantee?

An idempotent producer does not automatically guarantee:

- Two separate `send()` calls for the same business event produce only one record.
- Duplicates caused by the application actively resending after restart are always eliminated.
- Writes across multiple topics/partitions are atomic.
- Consumers process records exactly once.
- A database and Kafka commit or roll back together.
- External HTTP APIs are called only once.

Idempotence's guarantee scope is tied to the producer protocol and producer identity managed by Kafka. If an application creates a new producer identity and resends the same data, the broker has no basis to assume it is a retry of the previous session.

## 5. Configuring an idempotent producer in Java

Example producer sending an event to the `orders` topic:

~~~java
import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerConfig;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.common.serialization.StringSerializer;

import java.util.Properties;
import java.util.concurrent.ExecutionException;

public class IdempotentOrderProducer {

    public static void main(String[] args) throws Exception {
        Properties properties = new Properties();

        properties.put(
            ProducerConfig.BOOTSTRAP_SERVERS_CONFIG,
            "localhost:9092"
        );
        properties.put(
            ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
            StringSerializer.class.getName()
        );
        properties.put(
            ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
            StringSerializer.class.getName()
        );

        properties.put(ProducerConfig.ENABLE_IDEMPOTENCE_CONFIG, true);
        properties.put(ProducerConfig.ACKS_CONFIG, "all");
        properties.put(ProducerConfig.RETRIES_CONFIG, Integer.MAX_VALUE);
        properties.put(
            ProducerConfig.MAX_IN_FLIGHT_REQUESTS_PER_CONNECTION,
            5
        );

        try (KafkaProducer<String, String> producer =
                 new KafkaProducer<>(properties)) {

            ProducerRecord<String, String> record =
                new ProducerRecord<>(
                    "orders",
                    "ORD-1001",
                    "OrderCreated"
                );

            producer.send(record).get();
            System.out.println("Record acknowledged by Kafka");
        } catch (ExecutionException exception) {
            throw new RuntimeException(
                "Could not publish order event",
                exception.getCause()
            );
        }
    }
}
~~~

Important configurations:

- `enable.idempotence=true` enables the idempotent producer mechanism.
- `acks=all` requires acknowledgment according to ISR.
- `retries` allows retrying requests when errors are classified as retriable.
- `max.in.flight.requests.per.connection` must be within limits compatible with idempotence; modern Kafka clients support up to 5.

In modern Kafka client versions, idempotence may be enabled by default when compatible configurations are set. However, declare it explicitly when it is a durability requirement of the application and verify the effective configuration for the exact client version running.

## 6. What is a transactional producer?

A **transactional producer** is a producer that can group multiple Kafka write operations into a transaction. The Kafka transaction coordinator tracks the transaction lifecycle and decides whether to commit or abort.

A transactional producer uses idempotence to protect writes within the transaction, and also adds:

- A stable `transactional.id` for a logical producer.
- A transaction coordinator.
- A transaction state log.
- A list of participating partitions.
- Commit/abort transaction markers.
- The `read_committed` mechanism so consumers only receive committed data.

A transaction can span records across multiple topics and partitions. Consumers configured with `read_committed` will not receive records belonging to aborted transactions or unfinished transactions past the Last Stable Offset.

### 6.1. transactional.id

`transactional.id` is the stable identifier of a logical transactional producer. The coordinator uses it to identify transaction state and manage producer epoch.

Example:

~~~properties
transactional.id=orders-publisher-instance-1
~~~

Principles:

- Each independently active producer instance must have its own `transactional.id`.
- When the same logical producer restarts, `transactional.id` should remain stable so Kafka can recover and fence the old session.
- If two producers concurrently use the same `transactional.id`, the new producer can fence the old producer.
- Do not generate a random `transactional.id` on every startup if you want to preserve logical producer identity across restarts.

`transactional.id` differs from `group.id`. A Group ID identifies a consumer group; `transactional.id` identifies a producer participating in transactions.

### 6.2. Transaction coordinator

The transaction coordinator is the broker responsible for coordinating transactions for a `transactional.id`. Kafka maps `transactional.id` to a corresponding partition of the internal topic `__transaction_state`. The leader broker of that partition assumes the coordinator role.

The coordinator tracks:

- Producer ID and epoch.
- Transaction timeout.
- Transaction state.
- Participating topic-partitions.
- Commit or abort decision.
- Progress of writing transaction markers.

The producer still sends records directly to each data partition's leader. The coordinator manages metadata and transaction decisions; it does not funnel all record payloads through a central broker.

### 6.3. Transaction commit flow

~~~mermaid
sequenceDiagram
    participant P as Transactional Producer
    participant TC as Transaction Coordinator
    participant TS as __transaction_state
    participant L1 as orders-0 leader
    participant L2 as shipments-1 leader

    P->>TC: initTransactions()
    P->>P: beginTransaction()
    P->>L1: Write output record
    P->>L2: Write output record
    P->>TC: commitTransaction()
    TC->>TS: Write PrepareCommit
    TC->>L1: WriteTxnMarkers(COMMIT)
    TC->>L2: WriteTxnMarkers(COMMIT)
    L1-->>TC: Marker written
    L2-->>TC: Marker written
    TC->>TS: Write CompleteCommit
    TC-->>P: Commit completed
~~~

High-level flow:

1. The producer calls `initTransactions()` to register `transactional.id`.
2. The producer calls `beginTransaction()`.
3. The producer sends records to one or more partitions.
4. The coordinator records participating partitions.
5. The producer calls `commitTransaction()`.
6. The coordinator writes the commit decision to the transaction state log.
7. The coordinator instructs partitions to write commit markers.
8. When the transaction finishes, the producer receives the commit result.

If the application calls `abortTransaction()`, the coordinator coordinates writing abort markers. `read_committed` consumers ignore records belonging to aborted transactions.

## 7. Direct comparison: idempotent vs. transactional producer

| Criterion | Idempotent producer | Transactional producer |
|---|---|---|
| Primary goal | Avoid duplicates from retries of the same producer protocol | Commit/abort multiple Kafka operations as a single unit |
| Identity | Producer ID and epoch managed by Kafka | `transactional.id` combined with producer ID and epoch |
| Sequence number | Yes | Yes, because transactional producer uses idempotence |
| Single partition | Yes | Yes |
| Multiple partitions | Does not provide cross-partition atomicity | Can group multiple partitions in one transaction |
| Multiple topics | Can send to multiple topics, but individual writes are not jointly atomic | Can commit/abort records across multiple topics |
| Consumer offsets | Does not automatically include offsets in the same write | Can use `sendOffsetsToTransaction()` |
| Transaction coordinator | No transaction coordinator needed for pure idempotence | Requires transaction coordinator |
| Commit/abort | No transaction API | Has begin, commit, and abort |
| Consumer `read_committed` | Not required | Needed when consumers should only see committed transactions |
| Exactly-once within Kafka | Prevents producer retry duplicates; insufficient alone for consume-transform-produce | Supports exactly-once consume-transform-produce when output and offsets share a transaction |

**Selection takeaway:** if the application only needs protection against duplicates from producer retries, an idempotent producer is usually enough. If the application needs multiple Kafka outputs and consumer offsets to succeed or be canceled together, a transactional producer is needed.

## 8. Why does a transactional producer include idempotence?

A transactional producer must send records to multiple partitions and may retry requests while a transaction is in progress. If retries created duplicates, the transaction result could also be wrong.

Therefore, a transactional producer uses idempotence's producer ID, epoch, and sequence number mechanisms. Transactions add the ability to coordinate commit/abort across multiple partitions.

You can visualize it as:

~~~text
Idempotent producer:
  Producer identity
       |
  Sequence per partition
       |
  Retries do not append duplicates

Transactional producer:
  Producer identity + epoch
       |
  Transaction coordinator
       |
  Multiple participating partitions
       |
  Commit or Abort entire transaction
       |
  read_committed consumer observes result
~~~

You do not need to enable both mechanisms as two separate producers. When `transactional.id` is configured, the Kafka producer uses the idempotence mechanisms required for transactions. Verify the effective configuration according to your Kafka client version.

## 9. Java transactional producer example

Example sending two events to two topics within the same transaction:

~~~java
import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerConfig;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.common.KafkaException;
import org.apache.kafka.common.serialization.StringSerializer;

import java.util.Properties;

public class TransactionalOrderProducer {

    public static void main(String[] args) {
        Properties properties = new Properties();

        properties.put(
            ProducerConfig.BOOTSTRAP_SERVERS_CONFIG,
            "localhost:9092"
        );
        properties.put(
            ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
            StringSerializer.class.getName()
        );
        properties.put(
            ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
            StringSerializer.class.getName()
        );
        properties.put(
            ProducerConfig.TRANSACTIONAL_ID_CONFIG,
            "orders-publisher-instance-1"
        );
        properties.put("transaction.timeout.ms", 60000);

        try (KafkaProducer<String, String> producer =
                 new KafkaProducer<>(properties)) {

            producer.initTransactions();

            try {
                producer.beginTransaction();

                producer.send(
                    new ProducerRecord<>(
                        "payment.events",
                        "ORD-1001",
                        "PaymentCompleted"
                    )
                );

                producer.send(
                    new ProducerRecord<>(
                        "orders.events",
                        "ORD-1001",
                        "OrderReadyToShip"
                    )
                );

                producer.commitTransaction();

            } catch (Exception exception) {
                try {
                    producer.abortTransaction();
                } catch (KafkaException abortException) {
                    exception.addSuppressed(abortException);
                }

                throw new RuntimeException(
                    "Kafka transaction failed",
                    exception
                );
            }
        }
    }
}
~~~

Key steps to remember:

- `transactional.id` must be stable and unique across concurrently active producer instances.
- `initTransactions()` initializes the producer and registers with the coordinator.
- `beginTransaction()` starts the transaction.
- `send()` adds records to the transaction.
- `commitTransaction()` confirms the entire transaction.
- `abortTransaction()` cancels the transaction if the application decides not to commit.

In production, distinguish retriable errors from fatal errors. A fenced producer must not continue to be used. If `commitTransaction()` encounters a timeout or an error with an unknown outcome, do not guess whether the transaction committed or aborted; handle it according to the semantics and exceptions of the Kafka client in use.

## 10. Consumers must use read_committed when needing transaction results

A transactional producer writes records before the transaction is decided. While the transaction is unfinished, `read_uncommitted` consumers can see those records.

A `read_committed` consumer only returns:

- Non-transactional records.
- Records belonging to committed transactions.

It skips records belonging to aborted transactions and does not read past the Last Stable Offset while the earliest unfinished transaction in the partition remains open.

Java configuration:

~~~java
Properties properties = new Properties();

properties.put(
    ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
    "localhost:9092"
);
properties.put(
    ConsumerConfig.GROUP_ID_CONFIG,
    "orders-downstream"
);
properties.put(
    ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
    StringDeserializer.class.getName()
);
properties.put(
    ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
    StringDeserializer.class.getName()
);
properties.put(
    ConsumerConfig.ISOLATION_LEVEL_CONFIG,
    "read_committed"
);
~~~

If a consumer uses `read_uncommitted`, it may process records belonging to a transaction that is later aborted. Therefore, `read_committed` is an essential part of an exactly-once consume-transform-produce flow in Kafka.

## 11. Exactly-once consume-transform-produce

An event-processing application typically needs to:

1. Read input records from the `orders` topic.
2. Transform the data.
3. Write output records to the `shipments` topic.
4. Commit input offsets so processed records are not re-read.

If output and offsets are not committed together, two situations can occur:

- Output commits first, offset not committed: a restart can re-read input and produce duplicate output.
- Offset commits first, output not committed: a restart can skip input even though output was never created.

Kafka transactions allow sending output records and consumer offsets in the same transaction.

### 11.1. Processing flow

~~~mermaid
sequenceDiagram
    participant C as Consumer
    participant P as Transactional Producer
    participant TC as Transaction Coordinator
    participant K as Kafka partitions

    C->>K: poll input records
    C->>P: beginTransaction()
    P->>K: Write output records
    C->>P: sendOffsetsToTransaction()
    P->>TC: commitTransaction()
    TC->>K: Commit output and offsets
    TC-->>P: Transaction completed
~~~

If the transaction commits successfully, output records and input offsets are confirmed in the same transaction. If aborted, output is excluded from `read_committed` results and input offsets are not committed by that transaction.

### 11.2. Java example

~~~java
ConsumerRecords<String, String> records =
    consumer.poll(Duration.ofSeconds(1));

if (!records.isEmpty()) {
    producer.beginTransaction();

    try {
        for (ConsumerRecord<String, String> record : records) {
            ProducerRecord<String, String> output =
                new ProducerRecord<>(
                    "shipments.events",
                    record.key(),
                    transform(record.value())
                );

            producer.send(output);
        }

        Map<TopicPartition, OffsetAndMetadata> offsets =
            new HashMap<>();

        for (TopicPartition partition : records.partitions()) {
            List<ConsumerRecord<String, String>> partitionRecords =
                records.records(partition);

            long nextOffset =
                partitionRecords.get(partitionRecords.size() - 1).offset() + 1;

            offsets.put(
                partition,
                new OffsetAndMetadata(nextOffset)
            );
        }

        producer.sendOffsetsToTransaction(
            offsets,
            consumer.groupMetadata()
        );

        producer.commitTransaction();

    } catch (Exception exception) {
        producer.abortTransaction();
        throw new RuntimeException(
            "Consume-transform-produce failed",
            exception
        );
    }
}
~~~

This is an illustrative example for a sequential batch. Production applications must manage consumer rebalances, transaction timeouts, retries, producer fencing, and fatal errors. When a partition is revoked during processing, the application must coordinate stopping work and must not commit offsets for a lost assignment.

If the consumer processes in parallel, include in the transaction only the next offset after the contiguous sequence of completed records per partition. Do not commit past records that are still in flight.

### 11.3. Conditions to achieve exactly-once within Kafka

- Output records are sent via a transactional producer.
- Consumer offsets are included in the same transaction via `sendOffsetsToTransaction()`.
- Transactions are committed/aborted according to processing outcomes.
- Downstream consumers use `read_committed` if they only accept committed output.
- The application properly manages rebalances and partition assignments.
- Side effects outside Kafka are handled by a separate mechanism.

Exactly-once here refers to results within the Kafka flow protected by transactions. It does not automatically extend to every system the application calls.

## 12. Spring Kafka configuration

Spring Kafka supports transactions through a transactional `ProducerFactory`, `KafkaTemplate`, and `KafkaTransactionManager`.

Example configuration in `application.yml`:

~~~yaml
spring:
  kafka:
    bootstrap-servers: localhost:9092
    producer:
      transaction-id-prefix: orders-tx-
      properties:
        transaction.timeout.ms: 60000
    consumer:
      enable-auto-commit: false
      properties:
        isolation.level: read_committed
~~~

`transaction-id-prefix` must generate a unique `transactional.id` for each producer instance. For example, you can include an instance identifier supplied by the deployment environment in the prefix; do not use the same prefix causing `transactional.id` collisions across independently active instances.

Spring Kafka can create transactional producers and manage transactions for `KafkaTemplate`.

Example sending multiple records in a transaction:

~~~java
@Service
public class OrderEventPublisher {

    private final KafkaTemplate<String, String> kafkaTemplate;

    public OrderEventPublisher(
        KafkaTemplate<String, String> kafkaTemplate
    ) {
        this.kafkaTemplate = kafkaTemplate;
    }

    public void publishOrderEvents(
        String orderId,
        String paymentEvent,
        String orderEvent
    ) {
        kafkaTemplate.executeInTransaction(operations -> {
            operations.send(
                "payment.events",
                orderId,
                paymentEvent
            );

            operations.send(
                "orders.events",
                orderId,
                orderEvent
            );

            return true;
        });
    }
}
~~~

If the callback completes normally, the transaction is committed. If the callback throws an exception, the framework aborts the transaction according to the configured transaction mechanism.

With `@KafkaListener`, Spring Kafka can combine listener processing and Kafka transactions. Configure the transaction manager, listener container, `AckMode`, and error handler appropriately for your Spring Kafka version. Do not assume the `@Transactional` annotation automatically creates a distributed transaction between Kafka and a database.

## 13. Transactional producer and producer fencing

`transactional.id` allows Kafka to recognize a logical producer across restarts. When a new producer initializes with the same `transactional.id`, the coordinator can increment the producer epoch to fence the old session.

Example:

~~~text
Instance A:
  transactional.id = orders-publisher-1
  producer epoch = 3

Instance B starts with the same transactional.id:
  coordinator assigns new epoch = 4

Instance A continues sending:
  request carrying epoch 3 is rejected
  Producer A is fenced
~~~

Fencing prevents two instances from controlling transactions with the same `transactional.id`. This is a mechanism to protect transaction consistency.

Related errors:

- `ProducerFencedException`: the old producer was replaced by a new producer.
- `InvalidProducerEpochException`: the epoch is no longer valid.
- `TransactionalIdAuthorizationException`: the producer lacks permission to use `transactional.id`.
- `CoordinatorNotAvailableException`: the coordinator is temporarily unavailable.
- `TimeoutException`: the request or transaction exceeded the wait timeout.

If a producer is fenced, close that instance and check whether `transactional.id` is duplicated across instances. Do not retry indefinitely on a producer that has already been fenced.

## 14. Timeouts and operating transactions

Transactions must be time-bounded so the coordinator can handle hung producers.

Related configurations:

| Configuration | Role |
|---|---|
| `transactional.id` | Identifier of the logical producer. |
| `transaction.timeout.ms` | Duration requested by the producer for a transaction. |
| `transaction.max.timeout.ms` | Upper limit on the broker for transaction timeout. |
| `transaction.state.log.replication.factor` | Replication factor of the internal `__transaction_state` topic. |
| `transaction.state.log.min.isr` | Min ISR of the transaction state log. |
| `transactional.id.expiration.ms` | Inactivity duration of `transactional.id` metadata before becoming eligible for expiration. |

Operational principles:

1. Keep transactions short and bounded.
2. Do not call slow HTTP APIs or wait for users while a transaction is open.
3. Choose a transaction timeout suitable for batch size and broker latency.
4. Ensure `__transaction_state` has appropriate replication.
5. Monitor transaction duration, commit rate, abort rate, and timeouts.
6. Monitor coordinator errors and producer fencing.
7. Use a `transactional.id` that is stable yet unique across producer instances.
8. Have an error-handling procedure when commit or abort does not complete on time.

Long-running transactions can hold the Last Stable Offset at one position, preventing `read_committed` consumers from reading subsequent records on the affected partitions.

## 15. Kafka transactions do not include databases or HTTP APIs

A common misconception is that a transactional producer makes the entire business operation exactly-once. In reality, Kafka transactions only manage Kafka operations included in the transaction.

Example:

1. Application updates PostgreSQL.
2. Application sends `OrderCreated` to Kafka.
3. Kafka transaction commits successfully.

If the database commits while the Kafka transaction aborts, the database and Kafka can diverge. Kafka's transaction coordinator cannot roll back a normal PostgreSQL transaction.

### 15.1. Transactional outbox

A common approach is the transactional outbox:

1. In the same database transaction, the application updates the business table and writes an outbox event.
2. A CDC connector or relay reads the outbox.
3. The relay publishes events to Kafka.
4. Downstream consumers process events idempotently.

The database guarantees the business update and outbox row commit together. Kafka receives events from the outbox via a separate delivery flow capable of retrying.

### 15.2. Idempotent consumer and inbox

If a consumer calls APIs or writes to databases outside Kafka, design idempotent processing:

- Use a stable event ID.
- Store processed event IDs in the database.
- Use a unique constraint or inbox table to prevent duplicate processing.
- Combine the business update and recording the event ID in the same database transaction.

### 15.3. Saga

For workflows spanning multiple services, you can use a saga to coordinate business steps and compensating actions. A saga does not create an overarching ACID transaction, but helps manage state when a step fails after a previous step has already committed.

## 16. Mechanism selection table

| Requirement | Idempotent producer | Transactional producer |
|---|---|---|
| Retries due to timeout do not create protocol duplicates | Yes | Yes, because transactional producers use idempotence |
| Send one record to one partition | Yes | Yes |
| Atomic writes across multiple partitions | No | Yes |
| Commit output alongside consumer offsets | No | Yes |
| Consumers only see committed transactions | Not needed for pure idempotence | Use `read_committed` |
| Prevent application from resending same event ID after restart | Requires business deduplication | Still needed if resent as a new transaction |
| Include database transactions | No | Not automatically |
| Operational complexity | Lower | Higher due to coordinator and transaction lifecycle |

Choose an idempotent producer if the requirement is only protecting against retries in the Kafka producer protocol. Choose a transactional producer if you need to commit/abort multiple Kafka operations together. Do not add transactions just to prevent retry duplicates; transactions increase operational and state-management requirements.

## 17. Troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| Duplicate records after retry | Idempotence disabled or retry executed as a new business send | Enable idempotence and check producer identity; use event ID if business dedup is needed |
| Producer throws `ProducerFencedException` | Two instances use the same `transactional.id` | Ensure `transactional.id` is unique across concurrent instances and stable across restarts of the same logical producer |
| Transaction timeout | Transaction open too long or producer failed to finish commit/abort | Reduce processing time inside transaction and check timeout |
| `CoordinatorNotAvailableException` | Coordinator broker failover or not yet ready | Check brokers, `__transaction_state` leader, and retry per client policy |
| Consumer sees aborted records | Consumer is using `read_uncommitted` | Switch to `read_committed` if only committed data is needed |
| Duplicate output in consume-transform-produce | Output and input offsets were not included in the same transaction | Use `sendOffsetsToTransaction()` and commit a shared transaction |
| Transaction cannot commit | Partition lacks ISR, coordinator error, or producer already fenced | Check ISR, broker logs, coordinator errors, and producer epoch |
| Database and Kafka state out of sync | Application assumed Kafka transaction covers the database | Use transactional outbox, CDC, inbox, or saga |

## 18. Production deployment checklist

Before deploying a producer to production, confirm:

1. Is the real requirement preventing retry duplicates or multi-operation atomicity?
2. Is idempotent producer enabled with compatible configurations?
3. Does the producer use `acks=all` when high durability is required?
4. Is `transactional.id` stable and unique across instances?
5. Does the transaction timeout match processing duration?
6. Does the producer handle `ProducerFencedException` properly?
7. Do downstream consumers use `read_committed` when needed?
8. Does consume-transform-produce send input offsets into the transaction?
9. Does the consumer commit contiguous offsets only after processed records?
10. Does `__transaction_state` have suitable replication and min ISR?
11. Are transaction duration, abort rate, and coordinator errors monitored?
12. Do database or HTTP side effects have separate outbox/inbox/idempotency mechanisms?
13. Were broker failover, producer restarts, and transaction timeouts tested in a lab environment?

## 19. Hands-on exercises

### Exercise 1: Observe retries with an idempotent producer

1. Create a topic `orders-lab` with one partition.
2. Write a producer with `enable.idempotence=true`.
3. Send records and observe callbacks or offset metadata.
4. Introduce a brief network disruption in the lab environment to force producer retries.
5. Check logs and the number of appended records.
6. Disable idempotence in a test run and compare retry behavior.
7. Explain why application-level resends can still create duplicates.

### Exercise 2: Write to multiple topics using a transaction

1. Create topics `payment.events` and `orders.events`.
2. Write a transactional producer with a fixed `transactional.id`.
3. Send one record to each topic within the same transaction.
4. Commit the transaction and read using a `read_committed` consumer.
5. Run again, intentionally aborting before commit.
6. Compare `read_committed` and `read_uncommitted` results.

### Exercise 3: Producer fencing

1. Start producer A with `transactional.id` set to `orders-publisher-1`.
2. Start producer B with the same `transactional.id`.
3. Observe producer A getting fenced when it continues operating.
4. Explain the role of producer epoch and why each concurrent instance needs its own ID.

### Exercise 4: Exactly-once consume-transform-produce

1. Create topics `input.orders` and `output.shipments`.
2. Have the consumer read a batch from `input.orders`.
3. Have the producer start a transaction and write output.
4. Call `sendOffsetsToTransaction()` with the next offset of each partition.
5. Commit the transaction.
6. Restart the application at different points to inspect output and input offsets.
7. Use a `read_committed` consumer to confirm only committed output is seen.

### Exercise 5: Kafka and database

Design an order-creation flow that updates PostgreSQL and emits a Kafka event. Point out a scenario where the database commits while Kafka aborts. Propose a transactional outbox and explain why a Kafka transaction alone cannot solve this problem.

## 20. Self-check questions

1. Why can a producer timeout lead to duplicates?
2. What roles do Producer ID, epoch, and sequence number play?
3. What type of duplicates does an idempotent producer prevent?
4. Why does idempotence not eliminate two separate sends for the same event ID?
5. How does `transactional.id` differ from `group.id`?
6. What information does the transaction coordinator manage?
7. Why does a transactional producer use idempotence?
8. Where are transaction markers written?
9. How does `read_committed` differ from `read_uncommitted`?
10. Why do output records and consumer offsets need to be in the same transaction?
11. Which offset does `sendOffsetsToTransaction()` take: the last record's offset or the next offset to read?
12. In what situation does `ProducerFencedException` occur?
13. Does a Kafka transaction include a PostgreSQL transaction?
14. What consistency gap does the transactional outbox solve?
15. When should you choose an idempotent producer instead of a transactional producer?

## Conclusion

An idempotent producer protects write operations against duplicates arising from retries of the same producer protocol using Producer ID, epoch, and sequence number. It is suitable when an application needs more reliable record delivery without grouping multiple operations into one transaction.

A transactional producer uses idempotence and adds `transactional.id`, transaction coordinator, transaction markers, and commit/abort. It can group records across multiple partitions and consumer offsets into one Kafka transaction unit. For consumers to receive only committed data, `read_committed` must be used.

The two mechanisms do not completely replace each other. Idempotence handles producer-level retries; transactions handle atomicity within Kafka's scope. When business logic also updates a database or calls external services, add transactional outbox, inbox, idempotency, or sagas to coordinate state.

## Key terms

| Term | Meaning |
|---|---|
| Idempotent producer | Producer using PID, epoch, and sequence so brokers recognize retry requests. |
| Transactional producer | Producer capable of committing/aborting multiple Kafka operations in one transaction. |
| Producer ID (PID) | Producer identifier at the Kafka protocol level. |
| Producer epoch | Producer generation used to fence old sessions. |
| Sequence number | Sequence number of the producer's record batches per partition. |
| `transactional.id` | Stable identifier of a logical transactional producer. |
| Transaction coordinator | Broker coordinating the transaction lifecycle. |
| `__transaction_state` | Internal topic storing transaction metadata and state. |
| Transaction marker | Control record marking commit or abort on a partition. |
| Producer fencing | Mechanism preventing an old producer from continuing to write after being replaced. |
| `read_committed` | Isolation level returning only non-transactional records or records belonging to committed transactions. |
| `sendOffsetsToTransaction()` | Includes consumer offsets in the same Kafka transaction as output records. |
| Transactional outbox | Pattern writing events to an outbox in the same database transaction and publishing them to Kafka. |
| Exactly-once processing | Guarantee that processing results are not duplicated within the scope protected by transactions. |
