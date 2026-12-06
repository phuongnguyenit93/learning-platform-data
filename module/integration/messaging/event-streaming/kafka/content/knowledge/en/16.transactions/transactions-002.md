# transactional.id, producer epoch, and fencing mechanism

## Lesson Objectives

Kafka transactions allow a producer to write multiple records to one or more partitions as an atomic unit. To recover transactions when a producer restarts and prevent an old process from continuing to write after ownership has moved to a new process, Kafka uses a transactional ID, producer ID, producer epoch, and a fencing mechanism.

The focus of this lesson is how Kafka identifies a logical producer via its transactional ID, how the transaction coordinator assigns or recovers producer identity, how the epoch distinguishes the current producer from an old producer, and why a fenced producer must stop operating. You will configure `KafkaProducer` and Spring Kafka, implement transactions, handle `ProducerFencedException`, and apply transactional IDs properly when running multiple instances.

After this lesson, you can:

- Distinguish between `transactional.id`, producer ID, producer epoch, and `client.id`.
- Explain the role of the transaction coordinator and the internal topic `__transaction_state`.
- Describe how `initTransactions` registers a producer and increments the epoch.
- Explain fencing and why old producers are rejected.
- Choose a stable, unique transactional ID for each active logical producer.
- Distinguish between an idempotent producer and a transactional producer.
- Use `KafkaProducer` transactions to write multiple records and commit/abort.
- Use transactions for consume-transform-produce and atomically commit input offsets with output.
- Configure transactions in Spring Kafka and handle fencing errors.

## 1. The problem that producer fencing solves

Imagine an order-processing application with a logical worker named `order-transformer-0`. This worker is writing results to Kafka. The process hangs or loses connection, and the orchestration system starts a new process to take over the same work. The old process may recover after a pause and continue sending requests.

If Kafka cannot distinguish the old process from the new process, both could write transactions for the same logical worker. This could produce duplicate output, overlapping transactions, or incorrect processing order.

Kafka solves this with fencing:

1. A logical producer is identified by a stable transactional ID.
2. When a new producer initializes with the same transactional ID, the transaction coordinator assigns a new producer epoch.
3. The old producer still holds the old epoch.
4. Requests from the old producer are rejected by the broker/coordinator because the epoch is stale.
5. Only the producer holding the new epoch continues controlling transactions for that logical producer.

~~~mermaid
sequenceDiagram
    participant Old as Old producer
    participant TC as Transaction coordinator
    participant New as New producer
    Old->>TC: initTransactions(transactional.id)
    TC-->>Old: PID=700, epoch=4
    Note over Old: Old process hangs/disconnects
    New->>TC: initTransactions(same transactional.id)
    TC->>TC: Increment producer epoch
    TC-->>New: PID=700, epoch=5
    Old->>TC: Send request with epoch=4
    TC-->>Old: Producer fenced
    New->>TC: Send transaction with epoch=5
    TC-->>New: Request accepted
~~~

Fencing protects ownership of a logical producer. It is not a user authorization mechanism and does not replace ACL/SASL/TLS. A producer with valid credentials can still be fenced if it uses a transactional ID that a new producer has already taken over.

## 2. Four concepts to distinguish

| Concept | Meaning | Lifecycle |
|---|---|---|
| `client.id` | Client name used for logs, metrics, and connection observability | Configured by the application; does not determine transaction ownership |
| `transactional.id` | Stable identifier of a logical transactional producer | Used to locate the transaction coordinator and recover ownership across restarts |
| producer ID (PID) | Producer identifier assigned by Kafka | Used in the producer protocol, idempotence, and transactions |
| producer epoch | Current generation of the producer ID/transactional producer | Incremented when a new producer takes over the same transactional ID to fence the old epoch |

Do not use `client.id` in place of `transactional.id`. Two producers can share the same client ID without fencing based on transaction identity. Conversely, two producers using the same transactional ID compete for the same ownership even if their `client.id` values differ.

### 2.1. transactional.id

`transactional.id` is a logical producer name chosen by the application. Kafka uses this ID to determine the transaction coordinator managing the producer and its corresponding transaction state.

Design requirements:

- Stable across restarts of the same logical producer so Kafka recognizes the takeover.
- Unique among concurrently active logical producers in the same cluster.
- Can be derived from service, environment, and shard/instance identity.
- Do not generate a random new ID on each restart if you want to fence the old producer.
- Do not let multiple independent instances share one ID if they must operate in parallel.

Examples:

| Logical worker | Suggested transactional.id |
|---|---|
| Worker 0 of production order transformer | prod-order-transformer-0 |
| Worker 1 of production order transformer | prod-order-transformer-1 |
| Worker 0 of staging environment | staging-order-transformer-0 |
| Worker 0 of billing projection | prod-billing-projection-0 |

Including the environment in the ID helps prevent staging and production applications from accidentally sharing a transactional ID when connected to the same Kafka cluster.

### 2.2. Producer ID

A Producer ID is a numeric identifier assigned by Kafka when the producer initializes. The Producer ID together with the sequence number helps the broker identify batches and retries from the same producer, supporting idempotence.

Applications do not choose the PID themselves and should not store the PID as a business identifier. When using a transactional ID, the producer receives the PID/epoch from the transaction coordinator during `initTransactions`.

### 2.3. Producer epoch

The epoch is the producer's generation number. When a new producer initializes with the same transactional ID, the coordinator increments the epoch to distinguish the new producer from the old one. Requests carrying an old epoch no longer have permission to perform transaction operations.

You can think of the epoch as a time-ordered ownership token:

- A newer epoch represents the current owner.
- An older epoch represents a replaced process.
- Brokers reject requests from the old owner after the new epoch is registered.

The epoch is not a timestamp and does not indicate the number of records sent. It is part of the protocol so Kafka can detect stale producers.

## 3. Transaction coordinator and __transaction_state

Kafka has a transaction coordinator to manage transaction state and the producer identity tied to a transactional ID. The coordinator is determined based on the partition of the internal topic `__transaction_state` corresponding to the transactional ID.

The internal topic `__transaction_state` stores transaction state metadata needed for recovery after a coordinator failure or producer restart. This topic is managed by Kafka via internal state storage and compaction; applications do not write business records to it and must not edit log files directly.

General flow:

1. Producer sends `InitProducerId` via `initTransactions`.
2. Kafka locates the transaction coordinator for the transactional ID.
3. The coordinator assigns or recovers the producer ID and epoch.
4. The coordinator manages transaction state, participant partitions, and commit/abort outcomes.
5. When the producer restarts with the same transactional ID, the coordinator increments the epoch and fences the old owner.

~~~mermaid
flowchart TB
    P[Transactional producer] -->|transactional.id| TC[Transaction coordinator]
    TC --> TS[__transaction_state partition]
    TS -->|Replicated metadata| R1[Replica broker 1]
    TS -->|Replicated metadata| R2[Replica broker 2]
    TC -->|PID and epoch| P
    P -->|Begin / Produce / Commit / Abort| TC
    TC -->|Prepare and marker coordination| B[Partition leaders]
~~~

The diagram illustrates logical relationships. In a real cluster, multiple transaction coordinators are distributed across brokers; each transactional ID is mapped to a partition of `__transaction_state`.

### 3.1. Why does transaction state need replication?

If the broker acting as the transaction coordinator stops, Kafka must be able to recover transaction state from the replicated internal topic. Replication of `__transaction_state` allows a new coordinator to take over after partition leadership changes.

If the internal transaction topic lacks sufficient replicas or encounters storage errors, producers may fail to initialize or commit transactions. Therefore, production needs properly designed replication factor, min ISR, and broker health for the internal topic.

### 3.2. Observing the internal topic

You can inspect partitions, leaders, replicas, and ISR of the internal topic:

~~~bash
kafka-topics.sh --bootstrap-server localhost:9092 \
  --describe --topic __transaction_state
~~~

This is a topic metadata observation command. Do not use a console producer/consumer to write directly to `__transaction_state` and do not manually modify internal keys/values.

## 4. initTransactions and epoch assignment flow

With `KafkaProducer`, when `transactional.id` is configured, the application must call `initTransactions` before starting a transaction. This call registers the producer with the transaction coordinator, retrieves the producer identity, and completes handling of any remaining transaction state from the previous instance according to the Kafka protocol.

Basic lifecycle:

1. Create `KafkaProducer` with `transactional.id`.
2. Call `initTransactions` once before the first transaction.
3. Call `beginTransaction` to start a transaction.
4. Send the records belonging to the transaction.
5. Call `commitTransaction` if all work succeeds.
6. Call `abortTransaction` if the transaction needs to be canceled.
7. Continue to the next transaction on that producer.

~~~mermaid
flowchart TD
    A[Create KafkaProducer] --> B[initTransactions]
    B --> C[Receive current PID and epoch]
    C --> D[beginTransaction]
    D --> E[Send records]
    E --> F{Processing succeeded?}
    F -->|Yes| G[commitTransaction]
    F -->|No| H[abortTransaction]
    G --> I[Next transaction]
    H --> I
    I --> D
~~~

Do not call `initTransactions` before every transaction. This method is the producer instance initialization/registration step; `beginTransaction` and commit/abort are the operations repeated per transaction.

### 4.1. What happens when a new producer starts?

Suppose the old producer was using:

~~~properties
transactional.id=prod-order-transformer-0
~~~

A new process takes over the same logical worker and initializes a producer with the same ID. The coordinator increments the epoch, handles previous transaction state according to recovery rules, and then returns the new producer identity. The old producer can no longer commit transactions using the old epoch.

This is especially important when the old process has not completely died but only experienced a long pause, temporary network loss, or disconnection from the coordination system. Fencing prevents a zombie process from continuing to write after the new owner has taken over.

### 4.2. Producer initialization may have to wait

`initTransactions` may need to contact the coordinator, recover transaction state, and finish processing old transactions. Therefore, it should not be called on the per-record request path. Initialize the producer in the worker/service lifecycle and handle startup errors explicitly.

## 5. How does fencing work?

When the coordinator issues a new epoch for a transactional ID, the old producer becomes a stale producer. Brokers and coordinators check the epoch in relevant requests. Requests using an old epoch are rejected.

Typical scenarios:

- A new process starts with the same transactional ID while the old process is still alive.
- An orchestrator moves a logical shard to another node, but the old node has not fully stopped.
- Two processes accidentally configure the same transactional ID.
- An old producer continues sending or committing after the new owner has registered.

### 5.1. ProducerFencedException

The Java client can throw `ProducerFencedException` when the producer has lost ownership of the transactional ID. This is a fatal error for the fenced producer instance.

When encountering fencing:

- Stop using the old producer instance.
- Do not retry the transaction with the fenced instance itself.
- Close the producer and terminate the old worker.
- Check configuration to avoid two instances concurrently using the same ID unintentionally.
- Let the current logical owner continue the work.

Do not catch `ProducerFencedException` and then repeat `beginTransaction`/`commitTransaction` on the same producer. That instance's epoch is stale; retrying cannot restore ownership.

### 5.2. Fencing vs. network errors

| Situation | Meaning | How to handle |
|---|---|---|
| Transient network timeout | Response not received yet; outcome of a request may be unknown | Let the producer retry per protocol or handle transaction state according to the exception |
| Coordinator unavailable | Unable to reach the current coordinator | Wait for coordinator recovery with appropriate timeout/retry |
| ProducerFencedException | Producer has lost epoch/transactional ID ownership | Stop and close the old producer |
| Transaction timeout | Transaction exceeded time limit | Abort or handle according to producer state/error semantics |
| Authorization failure | Principal lacks required permissions | Fix ACL/credentials; do not change transactional ID to bypass permissions |

Do not classify every exception as fencing. Only conclude a producer was fenced when the exception/response explicitly indicates ownership was replaced.

## 6. Choosing transactional.id for multiple instances

Designing the transactional ID is an important operational decision. Two requirements must be balanced:

- The same logical worker must reuse its ID across restarts so the new producer fences the old process.
- Two logical workers operating in parallel must use different IDs so they do not fence each other.

Example deployment with three shards:

~~~text
prod-inventory-projector-0
prod-inventory-projector-1
prod-inventory-projector-2
~~~

Each shard keeps a stable ID. If shard 1 restarts, the new instance of shard 1 reuses the ID ending in `-1`. Shard 0 and shard 2 are unaffected.

### 6.1. Error-prone ID naming patterns

| Pattern | Problem |
|---|---|
| All pods use orders-producer | A new pod fences other pods even though they need to run in parallel |
| Generating a new UUID on every process start | Fails to recognize the old logical producer across restarts |
| Using random pod hostnames | Restarts may generate a new ID and fail to fence the right old owner |
| Using the same ID for staging and production on the same cluster | Two environments can fence each other |
| Using a fixed ID while scaling multiple replicas without ordinal distinction | Replicas contend for the same transactional ID |

### 6.2. ID naming rules

A pattern you can use:

~~~text
<environment>-<service>-<logical-shard>
~~~

Examples:

~~~text
prod-payment-projector-0
prod-payment-projector-1
staging-payment-projector-0
~~~

With a StatefulSet, the ordinal can be part of the logical shard. With dynamic workload partitioning systems, a lease/ownership mechanism is needed to ensure a logical shard has only one active owner; the transactional ID is the Kafka-side fencing layer and does not completely replace work coordination mechanisms.

## 7. Idempotent producer vs. transactional producer

Idempotence and transactions are related but not identical.

| Characteristic | Idempotent producer | Transactional producer |
|---|---|---|
| Goal | Avoid duplicates caused by producer protocol retries | Write multiple records/partitions as an atomic transaction |
| Identity | Producer ID and sequence number | `transactional.id`, producer ID, and epoch |
| Scope | Batches of a producer session | Multiple records and partitions in a transaction |
| Commit/abort | No business transaction | Has `commitTransaction`/`abortTransaction` |
| Fencing logical producer across restarts | Not the primary goal | Yes, via transactional ID and epoch |
| Consume-transform-produce with offsets | Does not perform automatically | Can commit output and input offsets in the same transaction |

When `transactional.id` is configured, Kafka enables the idempotence conditions required for a transactional producer. You can explicitly declare `enable.idempotence=true` to clarify intent.

An idempotent producer makes request retries safe within the scope of producer identity/sequence. Transactions allow multiple outputs to become visible together or not be visible to `read_committed` consumers. Neither turns side effects outside Kafka into a distributed transaction.

## 8. Configuring KafkaProducer with transactional.id

Java configuration example:

~~~java
import java.util.Properties;

import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerConfig;
import org.apache.kafka.common.serialization.StringSerializer;

public class TransactionalProducerFactory {

    public static KafkaProducer<String, String> create(String instanceId) {
        Properties props = new Properties();
        props.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
        props.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
            StringSerializer.class.getName());
        props.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
            StringSerializer.class.getName());

        // Stable across restarts of the same logical worker, unique across parallel workers.
        props.put(ProducerConfig.TRANSACTIONAL_ID_CONFIG,
            "prod-order-transformer-" + instanceId);

        props.put(ProducerConfig.ENABLE_IDEMPOTENCE_CONFIG, true);
        props.put(ProducerConfig.ACKS_CONFIG, "all");
        props.put(ProducerConfig.TRANSACTION_TIMEOUT_CONFIG, 60000);

        return new KafkaProducer<>(props);
    }
}
~~~

In the example, `instanceId` must be a stable logical shard identity, not a random UUID generated on each restart. Two parallel workers must have different `instanceId` values.

### 8.1. transaction.timeout.ms

`transaction.timeout.ms` sets the time limit a transaction can remain open before the coordinator considers it expired and aborts it. The client value must stay within the broker limit, typically controlled by `transaction.max.timeout.ms`.

A transaction timeout that is too short can cause transactions to abort when batches process slowly. A timeout that is too long leaves transactions open longer, holding back the Last Stable Offset (LSO) and blocking `read_committed` consumers from reading past unfinished transactions on affected partitions.

Keep transactions short:

- Poll a moderate batch.
- Perform fast, bounded processing.
- Send output and offsets in the same transaction.
- Commit or abort immediately upon completion.
- Avoid waiting on long HTTP/database operations inside a Kafka transaction if you can redesign the flow.

### 8.2. transaction.max.timeout.ms

`transaction.max.timeout.ms` is the broker limit for the transaction timeout requested by clients. If a client configures `transaction.timeout.ms` beyond the broker limit, the producer may be rejected when initializing transactions.

Do not increase timeouts just to mask hanging transactions. First identify batch processing time, downstream wait time, and why transactions take long.

## 9. Basic transaction example with KafkaProducer

The producer needs to call `initTransactions` once, then wrap related records in begin/commit or abort:

~~~java
import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.common.errors.ProducerFencedException;
import org.apache.kafka.common.KafkaException;

public class OrderTransactionExample {

    public static void publishOrder(
            KafkaProducer<String, String> producer,
            String orderId,
            String orderEvent,
            String auditEvent) {

        producer.beginTransaction();
        try {
            producer.send(new ProducerRecord<>("orders", orderId, orderEvent));
            producer.send(new ProducerRecord<>("orders-audit", orderId, auditEvent));
            producer.commitTransaction();
        } catch (ProducerFencedException ex) {
            // Producer has lost ownership. Do not continue using this instance.
            producer.close();
            throw ex;
        } catch (KafkaException ex) {
            // The classification helper below is application logic, based on exception
            // semantics of the Kafka client version in use.
            if (isAbortableTransactionError(ex)) {
                producer.abortTransaction();
            } else {
                producer.close();
            }
            throw ex;
        }
    }
}
~~~

Initialization:

~~~java
KafkaProducer<String, String> producer =
    TransactionalProducerFactory.create("0");

producer.initTransactions();

try {
    publishOrder(
        producer,
        "order-42",
        "{\"status\":\"PAID\"}",
        "{\"action\":\"ORDER_PAID\"}"
    );
} finally {
    producer.close();
}
~~~

This is an illustrative skeleton; `isAbortableTransactionError` is an application-defined helper, not a Kafka API. In production applications, classify abortable and fatal errors according to the Kafka client version. If `abortTransaction` also fails because the producer was fenced or encountered a fatal error, close the producer and let the current logical owner initialize a new instance. Do not call abort blindly after every exception.

## 10. Consume-transform-produce and fencing

A common pattern is a consumer reading records from an input topic, transforming them, and a producer writing output. If output is committed but the input offset is not committed, the consumer may re-read the input and write output again. Kafka transactions allow committing output records and input offsets in the same transaction.

Flow:

1. Consumer polls input records.
2. Producer calls `beginTransaction`.
3. Producer sends output records.
4. Producer sends input offsets into the transaction using `sendOffsetsToTransaction`.
5. Producer calls `commitTransaction`.
6. Downstream consumers use `read_committed` to see only committed output.

~~~mermaid
sequenceDiagram
    participant C as Input consumer
    participant P as Transactional producer
    participant TC as Transaction coordinator
    participant K as Kafka partitions
    C->>K: Fetch input records
    P->>TC: beginTransaction
    P->>K: Produce output records
    P->>TC: sendOffsetsToTransaction
    TC->>K: Prepare/commit transaction markers
    TC-->>P: Commit result
    Note over K: Output and input offset in same transaction
~~~

### 10.1. Input consumer configuration

~~~java
props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, false);
props.put(ConsumerConfig.ISOLATION_LEVEL_CONFIG, "read_committed");
props.put(ConsumerConfig.GROUP_ID_CONFIG, "order-transformer");
~~~

`read_committed` is suitable when the input topic may contain transactional records and the application only wants to process committed data. For non-transactional input topics, this isolation level still works but may carry LSO-based read overhead/constraints.

### 10.2. Sending offsets to the transaction

~~~java
producer.beginTransaction();
try {
    for (ConsumerRecord<String, String> record : records) {
        String transformed = transform(record.value());
        producer.send(new ProducerRecord<>(
            "orders-processed",
            record.key(),
            transformed
        ));
    }

    Map<TopicPartition, OffsetAndMetadata> offsets = currentNextOffsets(records);
    producer.sendOffsetsToTransaction(offsets, consumer.groupMetadata());
    producer.commitTransaction();
} catch (ProducerFencedException ex) {
    producer.close();
    throw ex;
} catch (KafkaException ex) {
    if (isAbortableTransactionError(ex)) {
        producer.abortTransaction();
    } else {
        producer.close();
    }
    throw ex;
}
~~~

`isAbortableTransactionError` is also an application helper; only abort when the client still allows continuing after canceling the transaction. For fatal or fencing errors, close the producer and stop the logical worker.

`currentNextOffsets` is an application function that must safely compute the next processed offset per partition. Do not arbitrarily take the maximum offset of the batch if processing in parallel or if a record in the middle fails; only commit through the contiguous range that has succeeded.

In this model, the consumer does not commit offsets independently using `commitSync`. Input offsets are included in the producer's Kafka transaction.

## 11. How to handle a fenced producer

When receiving `ProducerFencedException`, the producer instance is no longer the owner. This is not a transient error to retry on the same object.

Procedure:

1. Stop accepting new work on the fenced worker.
2. Mark the producer instance as no longer usable.
3. Close the old producer.
4. Check whether the transactional ID is duplicated across instances.
5. Only the current logical owner is allowed to initialize a new producer with that ID.
6. If the old worker is still considered active by the orchestration system, resolve ownership/lease at the application layer before restarting.

Do not automatically generate a new random transactional ID when encountering fencing to bypass the error. Doing so can cause two logical producers to process the same work under two different IDs and defeat the purpose of fencing.

### 11.1. Producer fencing vs. consumer group fencing

Kafka has different fencing mechanisms:

- Producer fencing is based on `transactional.id` and producer epoch.
- Static consumer membership uses `group.instance.id` and can detect duplicate/fenced member IDs.
- Consumer group generation/epoch protects a member's right to commit offsets according to group state.

These mechanisms serve different subjects. `ProducerFencedException` is not a group membership error and should not be handled by changing the group ID.

## 12. Spring Kafka and transactional.id prefix

Spring Kafka supports transactions through `DefaultKafkaProducerFactory`, `KafkaTemplate`, and `KafkaTransactionManager`. When configuring a transaction ID prefix, the producer factory creates concrete transactional IDs by combining the prefix with a factory-managed suffix.

Example `application.yml`:

~~~yaml
spring:
  kafka:
    bootstrap-servers: localhost:9092
    producer:
      transaction-id-prefix: prod-order-transformer-0-
      properties:
        transaction.timeout.ms: 60000
        enable.idempotence: true
    consumer:
      properties:
        isolation.level: read_committed
~~~

The prefix must be unique across concurrently running application instances, while remaining stable for the same logical instance across restarts so fencing remains meaningful. For example, `prod-order-transformer-0-` is for shard 0; shard 1 needs a different prefix.

### 12.1. KafkaTemplate.executeInTransaction

Example sending two records in the same transaction:

~~~java
String result = kafkaTemplate.executeInTransaction(operations -> {
    operations.send("orders", orderId, orderEvent);
    operations.send("orders-audit", orderId, auditEvent);
    return "published";
});
~~~

If the callback completes normally, the transaction is committed. If the callback throws an exception, the transaction is aborted according to Spring Kafka's mechanism. The application must handle exceptions at the caller layer and not treat calling `send()` as proof the transaction committed; the final outcome depends on transaction completion.

### 12.2. KafkaTransactionManager

You can configure `KafkaTransactionManager` from `ProducerFactory` to integrate transactions with a listener container or Spring transaction infrastructure:

~~~java
@Bean
KafkaTransactionManager<String, String> kafkaTransactionManager(
        ProducerFactory<String, String> producerFactory) {
    return new KafkaTransactionManager<>(producerFactory);
}
~~~

With a listener container configured with a Kafka transaction manager, the container can start a transaction before invoking the listener and commit when the listener succeeds. If the listener throws an exception, the transaction is rolled back/aborted according to the error handler configuration.

Spring transaction synchronization between Kafka and a database does not automatically turn them into a distributed atomic transaction. If durable synchronization between a database and Kafka is required, use transactional outbox/inbox or a solution appropriate for the data system.

## 13. Monitoring transactions and fencing

Signals to monitor:

- Count of `ProducerFencedException` per service/instance.
- Transaction commit and abort rates.
- Transaction open duration and commit time.
- Transaction timeouts and coordinator unavailable errors.
- Errors when initializing the producer or calling `initTransactions`.
- Leader/ISR health of `__transaction_state`.
- Producer restarts, container restarts, and deployment overlaps.
- Number of logical workers contending for one transactional ID.

If fencing spikes after a deployment, check whether `transaction-id-prefix` is shared across replicas. If transaction timeouts increase, measure batch processing time and downstream latency before raising the timeout.

### 13.1. Checking the internal topic and broker logs

~~~bash
kafka-topics.sh --bootstrap-server localhost:9092 \
  --describe --topic __transaction_state
~~~

Check broker logs for transaction coordinator movement, transaction timeouts, producer fencing, and internal topic replication errors. Do not read or write binary data directly in `__transaction_state` to fix transactions.

## 14. Common troubleshooting

| Symptom | Possible cause | How to handle |
|---|---|---|
| ProducerFencedException right after startup | Another producer is using the same transactional.id | Find the duplicate ID instance, ensure unique prefix/ID |
| Old producer keeps writing and gets fenced | A new instance has taken over the logical producer | Stop the old worker, check orchestrator/lease and lifecycle |
| initTransactions timeout | Coordinator unavailable, internal topic error, or network | Check coordinator, `__transaction_state`, broker, and network |
| Transaction timeout | Transaction open too long or slow batch processing | Reduce batch, optimize processing, check `transaction.timeout.ms` |
| Transactions repeatedly aborted | Processing exception, producer fencing, or timeout | Classify the root cause, check producer epoch and coordinator logs |
| Consumer read_committed stuck on a partition | An open transaction keeps LSO from advancing | Find the uncommitted/unaborted producer transaction and check transaction timeout |
| Spring Kafka instances fencing each other | `transaction-id-prefix` is shared | Create a unique prefix per logical instance |
| Partial output appears | Consumer uses `read_uncommitted` or transaction aborted | Check `isolation.level` and transaction state |
| Internal transaction topic under-replicated ISR | Broker down or replica lag | Recover broker/replica and check replication factor |

## 15. Hands-on exercises

### Exercise 1: Observe producer epoch and fencing

1. Create a producer with a stable `transactional.id` `lab-transformer-0`.
2. Call `initTransactions` and send a transaction.
3. Start a second producer with the same `transactional.id` in another process.
4. Call `initTransactions` on the second producer.
5. Attempt to send/commit using the old producer and observe `ProducerFencedException`.
6. Explain why the old producer cannot continue using its current instance.

Only perform this exercise on a lab cluster. Do not use a production application's transactional ID.

### Exercise 2: Choose transactional IDs for multiple replicas

Design transactional IDs for a service with four logical shards. Requirements:

- Each shard can restart and still fence the old process.
- Parallel shards do not fence each other.
- Staging and production do not collide on IDs when sharing a cluster.

Write the ID generation rule and simulate a rolling restart.

### Exercise 3: Consume-transform-produce

1. Create an input topic and an output topic.
2. Configure the consumer with auto commit disabled.
3. Configure a producer with `transactional.id`.
4. Poll a batch, transform records, send output, and send input offsets into the transaction.
5. Commit the transaction.
6. Use a `read_committed` consumer to verify the output.
7. Try aborting a transaction and confirm that output from the aborted transaction is not seen by the `read_committed` consumer.

### Exercise 4: Spring Kafka transactions

1. Configure a unique `transaction-id-prefix` for the instance.
2. Use `KafkaTemplate.executeInTransaction` to send two records.
3. Throw an exception mid-callback to observe abort.
4. Use a `read_committed` consumer to verify the result.
5. Start two instances using the same prefix in the lab to observe fencing.

## 16. Self-check questions

1. How does `transactional.id` differ from `client.id`?
2. What are Producer ID and producer epoch used for by Kafka?
3. Which internal topic does the transaction coordinator store transaction state in?
4. Why can a new producer using the same `transactional.id` fence an old producer?
5. When does `transactional.id` need to be stable across restarts?
6. Why must replicas running in parallel have different transactional IDs?
7. Should `ProducerFencedException` be retried on the same producer instance?
8. How does an idempotent producer differ from a transactional producer?
9. How are `transaction.timeout.ms` and `transaction.max.timeout.ms` related?
10. Why can a `read_committed` consumer be blocked by an unfinished transaction?
11. Does a Kafka transaction automatically guarantee atomicity with an external database?
12. How does Spring Kafka use `transaction-id-prefix` to generate transactional IDs for producers?

When `transactional.id` is designed accurately around the logical producer, Kafka can use the producer epoch to eliminate stale processes, protect transaction control, and support safe recovery after restarts or failovers.
