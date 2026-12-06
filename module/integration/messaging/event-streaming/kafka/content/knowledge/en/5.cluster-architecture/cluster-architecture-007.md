# Transaction coordinator and transaction state

In the **KAFKA** module, learners build an event streaming system with Apache Kafka, covering topics, partitions, offsets, producers, and consumer groups through replication, KRaft, Java/Spring Kafka, retries, ordering, transactions, Kafka Connect/Streams, and cluster operations. This lesson explains how Kafka coordinates transactions via the **transaction coordinator**, how transaction state is durably stored, and how brokers complete commits or aborts across multiple partitions.

The transaction coordinator is the component that enables Kafka to reach a consistent transaction decision even when records are written to multiple partitions. Understanding its role and state machine helps you understand transactional producers, producer fencing, transaction markers, read_committed, and the boundaries of exactly-once processing.

## 1. Learning objectives

After this lesson, you can:

- Explain why Kafka needs a transaction coordinator.
- Identify which broker holds the coordinator role for a given transactional.id.
- Describe the relationship among the transaction coordinator, producer ID, producer epoch, and partitions participating in a transaction.
- Present the main states of a transaction from Ongoing to CompleteCommit or CompleteAbort.
- Explain how the coordinator records state in the internal __transaction_state topic.
- Describe the commit, abort, transaction marker writing, and recovery processes when the coordinator fails.
- Distinguish an idempotent producer from a transactional producer.
- Explain how transactions combine output records and consumer offsets to support consume-transform-produce.
- Identify the limits of Kafka transactions when business logic also updates a database or external system.

## 2. Why does Kafka need a transaction coordinator?

A producer can send records to multiple partitions, or even multiple topics. Suppose Order Processor receives a payment event and must perform two changes:

1. Write a PaymentCompleted event to topic payment.events.
2. Write an OrderReadyToShip event to topic orders.events.

If the two records are sent as two independent operations, a situation may occur where the first record is written successfully while the second record fails. Downstream consumers would see a partial result, whereas business logic requires both changes to succeed together or be aborted together.

Kafka transactions provide a mechanism for producers to group multiple write operations into a single commit/abort unit. Kafka needs a coordinating component to know:

- Which transactions are active.
- Which producer owns a transaction.
- Which partitions have participated.
- Whether the transaction has been decided as commit or abort.
- Which partitions have received transaction markers.
- How to continue recovery if the coordinating broker stops mid-way.

The component managing this information and these decisions is the **transaction coordinator**.

The coordinator does not forward every event payload through itself. The producer still sends records directly to the leader of each partition. The coordinator manages transaction metadata, records decisions, and instructs involved partitions to finalize that decision.

## 3. Where does the transaction coordinator reside in the cluster?

Kafka does not have a single transaction coordinator for the entire cluster. The coordinator role is distributed across brokers.

Kafka uses the internal **__transaction_state** topic to store transaction metadata. This topic is divided into multiple partitions and configured with replication. Each transactional.id is mapped to a partition of this topic; the broker currently acting as the leader of the corresponding partition assumes the transaction coordinator role for that transactional.id.

The routing flow can be visualized as follows:

~~~mermaid
flowchart TD
    P[Transactional Producer] -->|transactional.id| M[Hash transactional.id]
    M --> TP[Partition of __transaction_state]
    TP --> TC[Broker leader: Transaction Coordinator]
    P -->|Send record| L1[Partition leader: orders.events-0]
    P -->|Send record| L2[Partition leader: payments.events-1]
    TC -->|WriteTxnMarkers| L1
    TC -->|WriteTxnMarkers| L2
    TC --> S[(__transaction_state)]
~~~

Points to remember:

- The coordinator is determined by transactional.id, not per individual record.
- The leader of the partition in __transaction_state holds the corresponding coordinator state.
- When a partition of __transaction_state changes leaders, the new broker can take over the coordinator role after recovering state.
- Each data partition still has its own leader to receive records from producers and write transaction markers.
- Different transactional.ids can be coordinated by different brokers, helping distribute transaction coordination load.

### 3.1. Distinguishing coordinator and leader roles

The names in Kafka sound similar, yet each role manages a different scope:

| Component | Primary responsibility |
|---|---|
| Controller | Manages cluster metadata and control state, such as brokers, topics, partitions, and replica assignments. |
| Partition leader | Receives write/read requests for a partition and coordinates replication for that partition. |
| Group coordinator | Manages consumer group membership, assignments, heartbeats, and group offset progress. |
| Transaction coordinator | Manages transaction lifecycle by transactional.id, decides commit/abort, and issues transaction markers. |

The transaction coordinator does not replace the controller, group coordinator, or partition leader. A single broker can simultaneously serve multiple roles across different partitions or groups.

## 4. Identifiers and metadata in transactions

Kafka uses several pieces of information to link a producer to a transaction and prevent an old producer from continuing to write data.

### 4.1. transactional.id

**transactional.id** is the stable logical identifier of a transactional producer. The producer uses this identifier when initializing transactions via initTransactions().

Examples:

- orders-producer-instance-1
- payments-producer-instance-1
- inventory-producer-instance-2

The transactional ID helps the coordinator locate the right transaction state when a producer restarts. It must remain stable for the same logical producer across restarts, yet must differ among producer instances operating concurrently and independently.

If two concurrently running producers use the same transactional.id, the newly initialized producer can fence the old producer. This is a protective behavior to prevent two producer sessions from controlling the same transaction stream simultaneously.

Do not generate a random transactional.id on every startup if you want to recover the logical producer identity across restarts. Nor should you share the same ID across multiple concurrent instances if they are genuinely independent producers.

### 4.2. Producer ID and producer epoch

When a producer calls initTransactions(), Kafka assigns or recovers a **producer ID (PID)** along with a **producer epoch**.

- Producer ID identifies the producer session at the protocol level.
- Producer epoch is a generation number helping the coordinator and partitions recognize newer producer sessions.
- When the same transactional.id is re-initialized, the epoch can increment to invalidate the old producer.
- Partitions can reject requests from a producer carrying an old epoch.

This mechanism is called **producer fencing**. It prevents an old, stalled, or disconnected process from continuing to write data after a new process has taken over the transactional.id.

Producer ID and epoch also participate in the idempotent producer mechanism to detect resent requests and protect sequence ordering within partitions.

### 4.3. Metadata tracked by the coordinator

The coordinator must maintain information such as:

- transactional.id and producer ID.
- Current producer epoch.
- Transaction timeout.
- Transaction state.
- List of participating topic-partitions.
- Consumer group and offsets included with the transaction, if any.
- Commit/abort decision currently being finalized.

This metadata is written to __transaction_state so it can be recovered after a coordinator broker failure.

## 5. Internal topic __transaction_state

__transaction_state is the internal topic storing transaction state. It is the metadata log of the transaction coordinator, distinct from business topics containing application events.

The coordinator writes state transitions to this topic so transaction decisions can be recovered after a broker restart or partition leader change.

Several key characteristics:

- It is an internal topic managed by Kafka.
- Records contain transaction metadata, not business event payloads.
- The topic is configured with log compaction to retain the latest state per transactional.id.
- Topic partitions are replicated to increase recoverability.
- The leader of each partition is the broker coordinating transactional.ids mapped to that partition.

Several related broker configurations:

| Configuration | Role |
|---|---|
| transaction.state.log.replication.factor | Replication factor for __transaction_state partitions. |
| transaction.state.log.min.isr | Minimum in-sync replicas required to write transaction metadata per configuration. |
| transaction.max.timeout.ms | Upper limit for the transaction timeout a producer can request. |
| transactional.id.expiration.ms | Duration Kafka retains inactive transactional.id metadata before becoming eligible for expiration. |

Specific values must be chosen based on broker count, availability requirements, and Kafka version. In production, do not arbitrarily reduce replication or min ISR of the transaction state log because the coordinator must persist state durably to handle transactions accurately after failures.

## 6. State machine of a transaction

The transaction coordinator manages transactions according to a state machine. The main lifecycle can be described by these states:

- **Empty:** transactional.id is known, but no transaction is currently active.
- **Ongoing:** a transaction is in progress and can continue registering partitions, writing records, or adding offsets.
- **PrepareCommit:** producer requested commit; coordinator has recorded the commit decision and is finalizing markers on participating partitions.
- **PrepareAbort:** producer requested abort or coordinator decided to abort; coordinator is finalizing abort markers.
- **CompleteCommit:** partitions have been notified of commit and the transaction is complete.
- **CompleteAbort:** partitions have been notified of abort and the transaction is complete.
- **Dead:** transaction metadata is no longer in use and can be cleaned up per the transactional.id lifecycle.

A simplified lifecycle:

~~~mermaid
stateDiagram-v2
    [*] --> Empty
    Empty --> Ongoing: First partition registered
    Ongoing --> PrepareCommit: EndTxn commit
    Ongoing --> PrepareAbort: EndTxn abort
    PrepareCommit --> CompleteCommit: Commit markers completed
    PrepareAbort --> CompleteAbort: Abort markers completed
    CompleteCommit --> Ongoing: Next transaction
    CompleteAbort --> Ongoing: Next transaction
    CompleteCommit --> Dead: Expiration / cleanup
    CompleteAbort --> Dead: Expiration / cleanup
~~~

The diagram is a conceptual model of the main states; transition details and internal retries depend on the Kafka version. What matters is that the coordinator must record the commit/abort decision before finalizing markers on partitions, enabling the decision to be resumed after failover.

### 6.1. Ongoing

When a producer starts a transaction and sends records, target partitions must be registered with the coordinator. The coordinator transitions the transaction state to Ongoing and tracks the set of participating partitions.

A producer can send many records to many partitions within the same transaction. When sending to a new partition, the producer/client notifies the coordinator so that partition is added to transaction metadata.

### 6.2. PrepareCommit and PrepareAbort

When the producer calls commitTransaction(), the coordinator receives a request to end the transaction with a commit outcome. The coordinator writes PrepareCommit to the transaction state log before instructing partitions to write commit markers.

When the producer calls abortTransaction(), or a transaction must be aborted due to timeout or error, the coordinator writes PrepareAbort and then instructs partitions to write abort markers.

Both Prepare states indicate that the decision has been made while completion work across all partitions may still be in progress.

### 6.3. CompleteCommit and CompleteAbort

Once involved partitions have received the corresponding markers, the coordinator updates the state to CompleteCommit or CompleteAbort.

- CompleteCommit means the transaction is confirmed successful.
- CompleteAbort means records belonging to the transaction are aborted and are not treated as committed data by read_committed consumers.

When the producer begins a subsequent transaction, the coordinator continues managing the new lifecycle for that transactional.id.

## 7. How does the commit transaction flow work?

Suppose a producer sends two records in a single transaction:

- PaymentCompleted to payment.events partition 0.
- OrderReadyToShip to orders.events partition 1.

Conceptual flow:

1. Producer calls initTransactions() to register or recover transactional.id.
2. Producer calls beginTransaction() to begin a transaction.
3. When sending records, the producer registers participating partitions with the transaction coordinator.
4. Producer sends records directly to the leader of each partition. Records carry producer ID, epoch, and transaction metadata.
5. Producer calls commitTransaction(); the client sends an EndTxn request with a commit outcome.
6. Coordinator writes PrepareCommit to __transaction_state.
7. Coordinator sends WriteTxnMarkers requests to the leader of each participating partition.
8. Each partition writes a commit marker into its log.
9. Once markers are completed, the coordinator writes CompleteCommit.
10. Consumers configured with read_committed can read records belonging to the committed transaction once they fall within the stably readable range.

Diagram:

~~~mermaid
sequenceDiagram
    participant P as Producer
    participant TC as Transaction Coordinator
    participant TS as __transaction_state
    participant L1 as payment.events-0 leader
    participant L2 as orders.events-1 leader

    P->>TC: initTransactions / transactional.id
    P->>P: beginTransaction
    P->>TC: AddPartitionsToTxn
    TC->>TS: Ongoing + participating partitions
    P->>L1: Write PaymentCompleted
    P->>L2: Write OrderReadyToShip
    P->>TC: EndTxn(commit)
    TC->>TS: PrepareCommit
    TC->>L1: WriteTxnMarkers(COMMIT)
    TC->>L2: WriteTxnMarkers(COMMIT)
    L1-->>TC: Marker written
    L2-->>TC: Marker written
    TC->>TS: CompleteCommit
    TC-->>P: Commit complete
~~~

The coordinator does not need to gather the payloads of both records onto a central broker. Each partition leader still stores its own records. The coordinator only coordinates metadata and the shared decision so partitions know the transaction has committed.

## 8. Abort transaction flow

If the producer encounters an error before committing or business logic decides to cancel, the producer calls abortTransaction().

Conceptual flow:

1. Producer sends EndTxn with an abort outcome.
2. Coordinator writes PrepareAbort to __transaction_state.
3. Coordinator sends WriteTxnMarkers of type ABORT to each participating partition.
4. Partitions write abort markers.
5. Coordinator updates state to CompleteAbort.
6. read_committed consumers skip records belonging to the aborted transaction.

Records written to partitions prior to abort are not necessarily physically deleted from the log immediately. Kafka uses markers and transaction metadata to determine which records belong to a cancelled transaction. read_uncommitted consumers can see uncommitted or aborted transactional data. read_committed consumers still read non-transactional records and records from committed transactions, while filtering out records from aborted transactions and not reading past LSO while open transactions remain.

This is why read_uncommitted should not be used if the application must process only confirmed transaction outcomes.

## 9. Transaction markers and Last Stable Offset

Each partition participating in a transaction must know the transaction outcome. The coordinator sends transaction markers so partitions record commit or abort.

A marker is a special control record in the log, not a business event that applications read as an ordinary record.

An important concept related to read_committed consumers is the **Last Stable Offset (LSO)**. LSO represents the boundary up to which read_committed consumers can safely read while unfinished transactions exist in the partition.

If a partition has an open transaction at offset 100, a read_committed consumer cannot read past that transaction boundary until the transaction is committed or aborted. This prevents consumers from seeing subsequent records in an unstable state relative to the open transaction.

You can visualize it as:

~~~text
Partition 0:
Offset 98  -> Committed record
Offset 99  -> Committed record
Offset 100 -> Record in open transaction T1
Offset 101 -> Another record
Offset 102 -> Another record

LSO = 100
~~~

In the conceptual example, the read_committed consumer reads only up to before the LSO boundary. When T1 is committed or aborted and its marker is written, LSO can advance so consumers continue reading subsequent records.

Overly long transactions can therefore increase data observation latency for read_committed consumers on the involved partitions. Keep transaction durations short and monitor transaction timeouts.

## 10. Producer fencing and the role of epoch

Suppose a producer application hangs yet remains capable of sending requests after losing connectivity. A new instance starts up with the same transactional.id and takes over the processing stream.

If Kafka accepted both producers, they could write competing data under the same transaction identity. The producer epoch resolves this scenario:

1. The new instance calls initTransactions() with the same transactional.id.
2. The coordinator assigns or recovers the producer ID and increments the epoch.
3. Requests from the old producer carrying a lower epoch are rejected.
4. The old producer receives a fencing error and cannot continue transactions.

Several commonly related errors:

- **ProducerFencedException:** the producer has been superseded by another producer with the same transactional.id.
- **InvalidProducerEpochException:** the epoch is no longer valid for the partition/coordinator state.
- **TimeoutException:** the transaction or request exceeded its timeout.
- **NotEnoughReplicasException:** insufficient in-sync replicas to meet configured write conditions.
- **CoordinatorNotAvailableException:** the coordinator is temporarily unable to serve requests.

Applications must distinguish retriable errors from fatal errors. Once a producer has been fenced, do not continue using that instance; close it and create a new producer with an appropriate identity.

## 11. Coordinator failover and state recovery

The transaction coordinator is a role bound to the leader of a partition in __transaction_state. If the broker acting as coordinator stops operating, Kafka can elect a new leader for that metadata partition if eligible replicas remain.

The new broker taking over performs these conceptual steps:

1. Assumes leadership of the corresponding __transaction_state partition.
2. Re-reads transaction metadata records from the transaction state log.
3. Restores transactional.id, producer ID, epoch, and participating partition list states.
4. Determines which state each transaction is in.
5. If a transaction is in PrepareCommit or PrepareAbort, continues completing the corresponding transaction markers.
6. Serves new requests once the coordinator is ready.

If the coordinator fails after writing PrepareCommit yet before sending markers to all partitions, the new coordinator can resume the durably recorded commit decision. The same applies to PrepareAbort.

Producers may receive transient coordinator errors and need to refresh metadata or resend requests per the Kafka client's retry mechanism. Do not infer that a transaction committed merely because some records were sent successfully; the final state depends on the transaction outcome.

Recoverability depends on replication and ISR of __transaction_state as well as the participating data partitions. If transaction metadata lacks sufficient valid replicas or data partitions lose write capability, transactions can be delayed or fail.

## 12. How does an idempotent producer differ from a transactional producer?

These two features are related yet address different scopes.

| Mechanism | Purpose | Scope |
|---|---|---|
| Idempotent producer | Detects duplicate producer retries and prevents duplicate writes from resent requests. | Per producer ID, epoch, sequence, and partition. |
| Transactional producer | Groups multiple writes and can combine consumer offsets into a single commit/abort unit. | Multiple partitions and topics within one transaction. |

An idempotent producer prevents duplicates caused by producer-layer retries. It does not automatically make multiple records across multiple partitions an atomic transaction.

A transactional producer uses the transaction coordinator, transaction markers, and transaction metadata so read_committed consumers observe the appropriate commit/abort outcome.

When transactional.id is configured, the Kafka producer uses the appropriate idempotence mechanism. In modern applications, explicitly configure enable.idempotence and related producer properties according to the documentation of the version in use.

## 13. Combining output records and consumer offsets

An important use case is consume-transform-produce:

- Consumer reads input events from orders.events.
- Application computes or transforms data.
- Producer writes result events to shipments.events.
- Consumer group must commit input offsets so completed events are not reprocessed.

If outputs are committed while input offsets remain uncommitted, a consumer restart can re-read inputs and produce duplicate outputs. If input offsets are committed before outputs commit, the application can lose outputs after a restart.

Kafka transactions support placing output records and input offsets into the same transaction:

1. Consumer reads an input batch and determines the next offset for each partition.
2. Producer begins a transaction.
3. Producer writes output records.
4. Producer sends consumer group offsets into the transaction using sendOffsetsToTransaction().
5. Producer commits the transaction.
6. Kafka finalizes output records and consumer offsets as a single transactional unit.

Illustrative code with the Java Kafka Client:

~~~java
producer.beginTransaction();

try {
    producer.send(
        new ProducerRecord<>(
            "shipments.events",
            orderId,
            shipmentEvent
        )
    );

    producer.sendOffsetsToTransaction(
        offsetsToCommit,
        consumer.groupMetadata()
    );

    producer.commitTransaction();
} catch (Exception exception) {
    producer.abortTransaction();
    throw new RuntimeException("Transaction failed", exception);
}
~~~

In the example, offsetsToCommit is a Map<TopicPartition, OffsetAndMetadata> containing the next offset to read for each partition, not the offset of the last processed record.

So consumers receive only outputs from committed transactions, configure isolation.level as read_committed. If a consumer uses read_uncommitted, it can read outputs from aborted transactions as well.

This mechanism provides exactly-once processing within the scope of Kafka data streams participating in the transaction. It does not automatically cover updating a database or calling HTTP APIs outside Kafka.

## 14. Java transactional producer example

The example below sends two records to two topics within the same transaction. If all operations succeed, the producer commits; if an error occurs, the producer requests an abort.

~~~java
import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerConfig;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.common.KafkaException;
import org.apache.kafka.common.serialization.StringSerializer;

import java.util.Properties;

public class TransactionalOrderPublisher {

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
        properties.put(
            ProducerConfig.ENABLE_IDEMPOTENCE_CONFIG,
            "true"
        );

        try (KafkaProducer<String, String> producer =
                 new KafkaProducer<>(properties)) {

            producer.initTransactions();
            producer.beginTransaction();

            try {
                producer.send(
                    new ProducerRecord<>(
                        "payment.events",
                        "ORD-1001",
                        "PaymentCompleted"
                    )
                ).get();

                producer.send(
                    new ProducerRecord<>(
                        "orders.events",
                        "ORD-1001",
                        "OrderReadyToShip"
                    )
                ).get();

                producer.commitTransaction();

            } catch (Exception exception) {
                try {
                    producer.abortTransaction();
                } catch (KafkaException abortException) {
                    exception.addSuppressed(abortException);
                }

                throw new RuntimeException(
                    "Could not complete Kafka transaction",
                    exception
                );
            }
        } catch (Exception exception) {
            exception.printStackTrace();
        }
    }
}
~~~

Key steps:

- transactional.id is configured stably for the logical producer instance.
- initTransactions() registers the producer with the coordinator and recovers necessary state.
- beginTransaction() opens a new transaction.
- send() writes records to the corresponding partitions.
- commitTransaction() asks the coordinator to commit the entire transaction.
- abortTransaction() asks the coordinator to abort the transaction if processing fails.

This is a learning example. Production applications must classify fatal errors such as producer fencing, manage retries, timeouts, shutdown, and producer state after abort. Never continue using a fenced producer. Calling get() in the example illustrates how send errors can be detected before committing; practical handling strategies must weigh throughput and batching.

## 15. Using transactions in Spring Kafka

Spring Kafka provides transaction support via ProducerFactory, KafkaTemplate, and KafkaTransactionManager.

A ProducerFactory can be configured with a transaction ID prefix. With multiple concurrent producer instances, the factory needs to generate unique suffixes per producer to avoid transactional.id collisions.

Conceptual configuration example:

~~~java
@Bean
public ProducerFactory<String, String> producerFactory() {
    Map<String, Object> properties = new HashMap<>();

    properties.put(
        ProducerConfig.BOOTSTRAP_SERVERS_CONFIG,
        "localhost:9092"
    );
    properties.put(
        ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
        StringSerializer.class
    );
    properties.put(
        ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
        StringSerializer.class
    );

    DefaultKafkaProducerFactory<String, String> factory =
        new DefaultKafkaProducerFactory<>(properties);

    factory.setTransactionIdPrefix("orders-tx-");
    return factory;
}
~~~

KafkaTemplate can execute a group of sends within a transaction:

~~~java
kafkaTemplate.executeInTransaction(operations -> {
    operations.send(
        "payment.events",
        "ORD-1001",
        "PaymentCompleted"
    );

    operations.send(
        "orders.events",
        "ORD-1001",
        "OrderReadyToShip"
    );

    return true;
});
~~~

Spring Kafka manages the transaction lifecycle for this callback. If the callback completes normally, the transaction is committed; if the callback throws an exception, the transaction is rolled back/aborted per framework mechanics.

With transactional listener containers, Spring Kafka can combine record processing and consumer offset commits into a Kafka transaction. Configure the right transaction manager and listener container according to the Spring Kafka version in use. Do not merely add the @Transactional annotation without understanding which transaction manager governs the resource.

## 16. Timeouts and operational limits

A transaction should not remain open indefinitely. Kafka enforces timeout limits so the coordinator can handle hung transactions.

Properties to watch:

- **transaction.timeout.ms:** duration the producer requests for a transaction.
- **transaction.max.timeout.ms:** upper limit permitted by the broker.
- **transactional.id.expiration.ms:** duration inactive transactional.id metadata is retained before becoming eligible for expiration.
- **request.timeout.ms:** time waiting for a single client request.
- **delivery.timeout.ms:** total time limit for delivering a record before the producer reports a delivery failure.

If a transaction stays open too long, the coordinator can abort the transaction upon timeout. Records belonging to an unfinished transaction can stall LSO, delaying read_committed consumers from seeing subsequent records in the partition.

Operational principles:

1. Keep transactions short; avoid performing lengthy work outside Kafka inside a transaction.
2. Do not call slow HTTP services or wait for user actions between beginTransaction and commitTransaction.
3. Choose timeouts fitting batch sizes, broker latency, and processing durations.
4. Use stable and unique transactional.ids across concurrent producer instances.
5. Monitor transaction abort rates, transaction timeouts, and coordinator errors.
6. Ensure __transaction_state has appropriate replication and ISR.
7. Monitor LSO and consumer lag when using read_committed.
8. Classify retriable and fatal errors; fenced producers must be replaced.

## 17. What Kafka transactions do not solve automatically

Kafka transactions guarantee atomicity within the scope of Kafka operations included in the transaction. They do not automatically extend into a distributed transaction across every external system.

For example, an application:

1. Writes an order to PostgreSQL.
2. Sends an OrderCreated event to Kafka.
3. Commits the Kafka transaction.

If the database commits successfully while the Kafka transaction fails, the two systems can still diverge. The Kafka coordinator cannot roll back a standard database transaction.

For writing to a database and emitting events, consider transactional outbox or CDC:

- Write business data and the outbox record in the same database transaction.
- A relay or CDC connector reads the outbox and publishes events to Kafka.
- Consumers process events idempotently to tolerate relay redeliveries.

Similarly, if a consumer calls an HTTP API or updates an external system outside Kafka, that operation is not automatically part of a Kafka transaction. Use idempotency keys, outbox/inbox tables, sagas, or suitable business coordination mechanisms.

## 18. Diagnosing the transaction coordinator

When a transaction fails, identify whether the fault lies in the producer, coordinator, transaction state log, or data partitions.

| Symptom | Possible cause | What to check |
|---|---|---|
| CoordinatorNotAvailableException | Coordinator is changing leaders or not ready after failover. | Check brokers, __transaction_state leader, and coordinator logs. |
| ProducerFencedException | Another producer initialized the same transactional.id and incremented the epoch. | Check whether transactional.id is duplicated across instances. |
| Transaction timed out | Producer held the transaction too long or stalled between operations. | Check transaction.timeout.ms, processing time, and slow requests. |
| NotEnoughReplicasException | Data partition or transaction state log lacks sufficient ISR for write requirements. | Check replicas, ISR, broker availability, and min ISR. |
| read_committed consumers lag | An unfinished transaction is holding back LSO on the partition. | Check transaction durations, failing producers, and coordinator state. |
| Repeated commit/abort retries | Coordinator or partition leader experiencing transient errors. | Check broker logs, networking, leader changes, and transaction metrics. |

Useful observability signals include:

- Counts of started, committed, and aborted transactions.
- Transaction duration and transaction timeout count.
- Coordinator request latency and coordinator errors.
- Leader/ISR status of __transaction_state partitions.
- Under-replicated partitions and offline partitions.
- Consumer lag and Last Stable Offset when using read_committed.
- Producer fencing or epoch errors.

During coordinator failover, give clients enough time to refresh metadata and retry per Kafka client policy. Do not automatically generate a new transactional.id on every error because that can sever the link to the previous logical producer state.

## 19. Hands-on exercises

### Exercise 1: Send multiple records in one transaction

Create two topics payment.events and orders.events. Write a transactional producer that sends one record to each topic within the same transaction.

- Run the producer and verify both records are committed.
- Simulate an error before commit and call abortTransaction().
- Use two consumer groups with isolation.level=read_committed to read both topics.
- Verify consumers do not see records belonging to the aborted transaction.

### Exercise 2: Observe read_committed and read_uncommitted

Create a producer that opens a transaction, sends a record, and keeps the transaction uncommitted.

- Open a consumer with isolation.level=read_uncommitted.
- Open another consumer with isolation.level=read_committed.
- Observe the difference in data read by the two consumers.
- Commit or abort the transaction and observe the read_committed consumer continuing to read.

### Exercise 3: Producer fencing

- Start a producer with a fixed transactional.id.
- Start a second instance using the same transactional.id.
- Observe the first instance receiving a fencing error when continuing operations.
- Explain the role of producer epoch in protecting transactions.

### Exercise 4: Consume-transform-produce

- Consumer reads events from orders.events.
- Producer writes result events to shipments.events.
- Include input offsets in the transaction using sendOffsetsToTransaction().
- Configure the downstream consumer with read_committed.
- Verify that outputs and input offsets are committed as one Kafka transaction unit.

## 20. Self-check questions

1. Based on what information is the transaction coordinator determined?
2. Why does Kafka store transaction metadata in __transaction_state?
3. What roles do producer ID and producer epoch play?
4. What scenario does producer fencing protect the system against?
5. What does the coordinator do upon receiving EndTxn(commit)?
6. Why are the PrepareCommit and PrepareAbort states needed?
7. Where are transaction markers written, and are they business events?
8. How does Last Stable Offset affect read_committed consumers?
9. In what guarantee scope does an idempotent producer differ from a transactional producer?
10. How are output records and consumer offsets included in the same transaction?
11. How does coordinator failover recover a transaction currently in PrepareCommit?
12. Why don't Kafka transactions automatically guarantee atomicity between Kafka and PostgreSQL?

## Conclusion

The transaction coordinator is the component managing Kafka transaction lifecycles by transactional.id. The coordinator stores state in __transaction_state, tracks producer ID/epoch and participating partitions, and coordinates commit or abort using transaction markers.

The state machine with Ongoing, PrepareCommit, PrepareAbort, CompleteCommit, and CompleteAbort allows the coordinator to recover transaction decisions when brokers fail. Producer fencing prevents old producer sessions from continuing to write, while read_committed and Last Stable Offset ensure consumers only observe committed transaction data up to a stable boundary.

Kafka transactions can combine output records and consumer offsets to support consume-transform-produce exactly-once within Kafka's scope. When business logic also updates a database or calls external systems, add outbox, inbox, idempotency, or saga patterns for consistent coordination.

## Key terms to remember

| Term | Meaning |
|---|---|
| Transaction coordinator | Broker managing metadata and commit/abort decisions for a transactional.id. |
| transactional.id | Stable identifier of a logical transactional producer. |
| Producer ID | Producer identifier at the Kafka protocol level. |
| Producer epoch | Producer generation used to fence old sessions. |
| __transaction_state | Internal topic storing transaction metadata and state. |
| Ongoing | Transaction is active. |
| PrepareCommit | Commit decided and commit markers are being written. |
| PrepareAbort | Abort decided and abort markers are being written. |
| Transaction marker | Control record marking commit/abort outcome on a partition. |
| Last Stable Offset | Stable read boundary for read_committed consumers. |
| Producer fencing | Mechanism invalidating an old producer with a lower epoch. |
| read_committed | Isolation level returning non-transactional records or records from committed transactions; filters out records from aborted transactions. |
| sendOffsetsToTransaction | Includes consumer offsets in the same Kafka transaction as output records. |
