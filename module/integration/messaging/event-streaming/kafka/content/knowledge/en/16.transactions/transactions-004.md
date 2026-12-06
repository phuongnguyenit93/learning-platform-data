# Atomic Writes to Multiple Topics and Partitions

A business operation may need to emit multiple records at the same time. For example, when an order is confirmed, the system needs to write an event to topic `orders`, create an inventory reservation request in `inventory-commands`, and send a payment request to `payment-commands`. If each record is simply sent using a regular producer, some records may succeed while others fail. Consumers could then observe a partial state of the business operation.

Kafka transactions allow a producer to group multiple writes into a single transaction. The records can belong to multiple partitions and multiple topics within the **same Kafka cluster**. The producer ends the transaction with a commit or abort; consumers configured with `isolation.level=read_committed` only see data from committed transactions. This is the foundation for atomic writes across multiple topics/partitions and for consume-transform-produce flows with exactly-once semantics within Kafka's scope.

This lesson belongs to the **Transactions** chapter of the **KAFKA** module. The module guides building event streaming systems with topics, partitions, offsets, producers, consumer groups, replication, and KRaft; while implementing Java/Spring Kafka, handling retries, ordering, and transactions. This lesson focuses on the scope, mechanisms, and usage of Kafka transactions to write multiple outputs consistently.

After this lesson, you can:

- Explain why multiple independent `send()` calls do not form an atomic business operation.
- Describe the roles of the transactional producer and transaction coordinator.
- Write records to multiple topics/partitions within one transaction and commit or abort.
- Distinguish between Producer ID, producer epoch, transaction markers, and Last Stable Offset.
- Configure a `read_committed` consumer to process only committed transactions.
- Combine output records and consumer offsets in a single transaction for consume-transform-produce processing.
- Identify the limits of Kafka transactions when a business flow also writes to a database or calls external systems.

## 1. Why are atomic writes across multiple topics and partitions needed?

### 1.1. Writing multiple records with a regular producer

Suppose a service receives an order confirmation request. It needs to write three records:

1. `OrderConfirmed` to topic `orders`.
2. `ReserveInventory` to topic `inventory-commands`.
3. `ChargePayment` to topic `payment-commands`.

If the service sends each record independently, the result might be:

| Record | Result |
|---|---|
| `OrderConfirmed` | Written successfully |
| `ReserveInventory` | Written successfully |
| `ChargePayment` | Timeout or broker error |

The first two records exist in Kafka while the third record has not been written. The inventory consumer may reserve stock, the payment consumer does not receive the charge request, and the order consumer assumes the order is confirmed. The application must build its own compensation or reconciliation mechanism to detect partial states.

Even if `flush()` is called after each `send()`, the producer only waits for each individual send result; that does not turn multiple sends into an atomic commit unit. `acks=all` also only controls the acknowledgment level of each write batch, not combining multiple requests into a transaction.

### 1.2. Transactions group multiple writes into one unit

With a transactional producer, the application begins a transaction, sends all required records, and then commits. If a processing step fails before commit, the application aborts the transaction. For consumers configured with `read_committed`, records in the transaction are only exposed to the application after the transaction commits successfully.

```mermaid
flowchart TD
    A[Begin transaction] --> B[Send OrderConfirmed]
    B --> C[Send ReserveInventory]
    C --> D[Send ChargePayment]
    D --> E{Business work succeeded?}
    E -->|Yes| F[Commit transaction]
    E -->|No| G[Abort transaction]
    F --> H[read_committed consumers see records]
    G --> I[read_committed consumers ignore aborted records]
```

Atomicity here means records belonging to a transaction are published as a unit to consumers reading committed data: if the transaction commits, the transaction's valid records become visible; if the transaction aborts, they are not returned as committed data. This is not a promise that every broker writes to storage devices at the exact same physical instant.

## 2. Scope and conditions of Kafka transactions

Kafka transactions support a producer writing atomically to multiple partitions, including partitions across multiple topics, within the **same Kafka cluster**. The transaction coordinator coordinates transaction state; partition leaders store records and transaction markers for participating partitions.

A transaction can include:

- Multiple records in the same partition.
- Multiple partitions of the same topic.
- Multiple different topics in the same cluster.
- Consumer group offsets, if the application uses the API to send offsets into the transaction.

Important conditions:

- The producer must be configured with `transactional.id` and call `initTransactions()` before using transactions.
- Writes must belong to the same producer instance/open transaction.
- Consumers need to use `read_committed` if they must only see committed records.
- Transactions must finish within the allowed time limit; hanging transactions can block `read_committed` consumers at the Last Stable Offset.
- Kafka transactions do not automatically extend to databases, HTTP APIs, email servers, or another Kafka cluster.

Do not confuse Kafka transactions with distributed transactions spanning every system in a business operation. If an operation updates both a database and publishes to Kafka, you need an additional pattern such as transactional outbox/CDC or a separate coordination workflow.

## 3. Internal components of a transaction

### 3.1. Transactional producer

The producer uses `transactional.id` to identify a logical transactional stream across restarts. Kafka uses this identifier to recover transaction state and issue Producer ID/epoch. `transactional.id` needs to remain stable when a producer instance restarts so Kafka recognizes the prior producer; at the same time, producer instances operating in parallel must have different transactional IDs.

If two producers concurrently use the same `transactional.id`, the new producer can fence the old producer. This is a protective behavior to prevent two processes from writing with the same transactional identity and corrupting order. In multi-instance applications, generate a transactional ID containing a stable instance identifier that is unique among running producers.

When `transactional.id` is configured, the Kafka producer enables idempotence and corresponding constraints per client version. Therefore, do not disable idempotence for a transactional producer. You still need to verify timeout, retry, and request settings suitable for your SLO.

### 3.2. Producer ID and producer epoch

Kafka assigns a Producer ID (PID) to identify the producer. The producer epoch increments when the same transactional ID is reinitialized via the transaction coordinator mechanism. Brokers use the PID/epoch pair and sequence number to:

- Identify which producer a batch belongs to.
- Detect duplicate retries by sequence.
- Fence an old producer once a new epoch takes effect.
- Distinguish batches belonging to different active sessions of the same transactional ID.

The producer epoch helps Kafka stop an old instance from continuing to write after a new instance has taken over the transactional ID. When receiving `ProducerFencedException`, the application must stop and close that producer; do not continue using a fenced instance.

### 3.3. Transaction coordinator

Kafka selects a transaction coordinator based on `transactional.id`. The coordinator manages transaction state, timeout, participating partitions, and the commit/abort decision. Transaction state is stored durably in the internal topic `__transaction_state`, allowing the coordinator to recover after the coordinating broker restarts or changes role.

The coordinator does not directly store the entire transaction payload. Records are still appended to partition logs by their respective leaders. The coordinator orchestrates the final decision and instructs partitions to write transaction markers to reflect the outcome.

### 3.4. Transaction markers

When a transaction ends, Kafka writes a commit or abort marker to participating partitions. Markers are metadata in the log indicating the transaction outcome for prior records belonging to that transaction.

`read_committed` consumers rely on transaction state and markers to distinguish committed records from records belonging to aborted transactions. `read_uncommitted` consumers do not wait for commit results and may see records from open or aborted transactions.

## 4. Lifecycle of a transaction

### 4.1. Initializing the producer

The application configures `transactional.id` and calls `initTransactions()`. The producer initializes or recovers transaction state, receives the appropriate PID/epoch, and registers with the transaction coordinator.

`initTransactions()` needs to be called once before the producer starts transactions. With the same transactional ID, a new initialization can complete or resolve unfinished transactions from the prior producer per Kafka's mechanism while fencing the old producer.

### 4.2. Starting a transaction and registering partitions

The application calls `beginTransaction()`. When the producer sends a record to a partition for the first time in a transaction, the client registers that partition with the coordinator through the appropriate protocol (such as `AddPartitionsToTxn`). The coordinator tracks the set of participating partitions.

The producer continues sending records to each partition's leader. Records are appended to the log carrying PID/epoch/sequence metadata and transactional status. At this point, records may already exist in the physical log, but are not yet considered committed data by `read_committed` consumers.

### 4.3. Commit or abort

When the application calls `commitTransaction()`, the producer asks the coordinator to end the transaction as committed. The coordinator orchestrates writing commit transaction markers to participating partitions. Once commit completes and markers take effect, `read_committed` consumers can read the records belonging to that transaction.

If the application calls `abortTransaction()`, the coordinator orchestrates abort markers. Appended records may still remain in the log until cleanup/compaction handles them per policy, but `read_committed` consumers skip them. Therefore, aborting does not necessarily delete record bytes from segment files immediately.

```mermaid
sequenceDiagram
    participant P as Transactional Producer
    participant T as Transaction Coordinator
    participant L1 as Partition A leader
    participant L2 as Partition B leader
    P->>T: initTransactions / register PID & epoch
    P->>T: begin transaction / AddPartitionsToTxn
    P->>L1: Produce batch A (transactional)
    P->>L2: Produce batch B (transactional)
    P->>T: EndTxn(COMMIT)
    T->>L1: Write COMMIT marker
    T->>L2: Write COMMIT marker
    T-->>P: Commit result
```

This diagram is simplified to illustrate the roles of the coordinator and partition leaders. The actual protocol includes partition registration, replication, error handling, and marker acknowledgment steps; requests may happen asynchronously.

## 5. Java example: atomic writes to multiple topics

The following example writes three records to three topics within a single transaction:

```java
import org.apache.kafka.clients.producer.KafkaProducer;
import org.apache.kafka.clients.producer.ProducerConfig;
import org.apache.kafka.clients.producer.ProducerRecord;
import org.apache.kafka.common.KafkaException;
import org.apache.kafka.common.errors.ProducerFencedException;
import org.apache.kafka.common.serialization.StringSerializer;

import java.util.Properties;

public class MultiTopicTransaction {
    public static void main(String[] args) {
        Properties props = new Properties();
        props.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG,
                "localhost:9092");
        props.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
                StringSerializer.class.getName());
        props.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
                StringSerializer.class.getName());
        props.put(ProducerConfig.TRANSACTIONAL_ID_CONFIG,
                "order-confirmation-instance-01");
        props.put(ProducerConfig.TRANSACTION_TIMEOUT_CONFIG, 60000);

        try (KafkaProducer<String, String> producer =
                     new KafkaProducer<>(props)) {
            producer.initTransactions();
            producer.beginTransaction();

            try {
                String orderId = "order-9001";

                producer.send(new ProducerRecord<>(
                        "orders", orderId,
                        "{\"eventType\":\"OrderConfirmed\"}"
                ));

                producer.send(new ProducerRecord<>(
                        "inventory-commands", orderId,
                        "{\"command\":\"ReserveInventory\"}"
                ));

                producer.send(new ProducerRecord<>(
                        "payment-commands", orderId,
                        "{\"command\":\"ChargePayment\"}"
                ));

                producer.commitTransaction();
            } catch (ProducerFencedException e) {
                // Producer has been fenced by another instance: must stop this instance.
                throw e;
            } catch (KafkaException e) {
                // For errors handleable by this producer, request abort.
                // If producer is already in fatal/fenced state, abort may also fail.
                try {
                    producer.abortTransaction();
                } catch (KafkaException abortError) {
                    e.addSuppressed(abortError);
                }
                throw e;
            }
        }
    }
}
```

This example illustrates the basic API. In production applications, classify exceptions by producer state and commit outcome. An error during `commitTransaction()` can leave the application unsure of the final outcome at the moment the exception is caught; do not blindly resend the entire business operation as a new transaction. Use event IDs/idempotency and proper recovery procedures. Fenced producers or those encountering fatal errors must be closed and reinitialized according to proper transactional ID/epoch.

### 5.1. Why wait for commit?

`send()` is asynchronous and immediately returns a `Future`. Calling `commitTransaction()` flushes buffered records and waits for requests/transaction steps to complete per protocol before ending the transaction. If a send fails, the producer may transition the transaction into an abortable state or report an error on commit.

Do not call `commitTransaction()` after every individual record if the goal is atomicity for the whole group. Doing so creates multiple independent transactions and consumers can observe partial results between commits.

### 5.2. One transaction can write to many partitions

Partitions are determined by topic and key/partitioner. If three records have different keys or target three topics, they may be routed to different partitions. The producer does not manually send markers; the coordinator and brokers handle coordination.

The larger the number of participating partitions, the more coordination operations and markers the transaction requires. Therefore, wide transactions can increase latency, coordinator load, and completion time. Only group records that genuinely require joint atomicity into a single transaction.

## 6. How do consumers see transactions?

### 6.1. `read_uncommitted`

Consumers have a default isolation level of `read_uncommitted` unless configured otherwise. Consumers can read transactional records before the transaction commits, and may also receive records belonging to a transaction that ultimately aborts. This behavior is suitable when the application tolerates reading data that has not been transactionally committed.

### 6.2. `read_committed`

For consumers that must process only committed transaction outcomes, configure:

```properties
isolation.level=read_committed
```

A `read_committed` consumer:

- Returns non-transactional records following normal read rules.
- Returns records belonging to committed transactions.
- Skips records belonging to aborted transactions.
- Does not read past the partition's Last Stable Offset (LSO).

The LSO is the stability boundary for `read_committed` consumers. If an earlier transaction on the partition is still open, the LSO may be lower than the High Watermark. The `read_committed` consumer waits for that transaction to finish before reading past the blocked region. Therefore, hanging transactions or long timeouts can increase consumer lag even when records have been appended and replication has progressed.

```mermaid
flowchart LR
    A[Committed records] --> B[LSO]
    B --> C[Open transaction records]
    C --> D[Later records]
    E[read_committed consumer] -->|Reads up to LSO| B
    B -->|Waits for transaction end| F[Commit/Abort marker]
    F --> G[LSO advances]
```

The diagram depicts a case where an unfinished transaction holds the LSO before subsequent data. Once the commit/abort marker is written and transaction state is determined, the LSO can advance; the consumer continues reading valid data.

### 6.3. Java consumer configuration

```java
Properties consumerProps = new Properties();
consumerProps.put("bootstrap.servers", "localhost:9092");
consumerProps.put("group.id", "order-projection");
consumerProps.put("enable.auto.commit", "false");
consumerProps.put("isolation.level", "read_committed");
consumerProps.put("key.deserializer",
        "org.apache.kafka.common.serialization.StringDeserializer");
consumerProps.put("value.deserializer",
        "org.apache.kafka.common.serialization.StringDeserializer");
```

If a consumer reads output from a transactional producer while still using `read_uncommitted`, the application can see records belonging to aborted transactions. This is a common configuration mistake when expecting end-to-end exactly-once behavior.

## 7. Exactly-once consume-transform-produce

An important scenario is a consumer reading input, transforming data, and writing output to another topic. If the consumer commits input offsets independently from writing output, two situations can happen:

- Output is written successfully, but the consumer dies before committing offsets: the input record is re-read and output may be written twice.
- Offsets are committed, but output has not been written successfully: the input is treated as processed, leading to lost output.

Kafka transactions can combine output records and input offsets in the same transaction. When commit succeeds, output and input progress commit together; when aborted, neither transactional output nor offsets in the transaction are considered committed.

### 7.1. Processing flow

1. Consumer reads input with `enable.auto.commit=false`.
2. Transactional producer begins a transaction.
3. Application processes records and sends output records.
4. Application computes the next offset to commit for each input partition.
5. Producer calls `sendOffsetsToTransaction()` to add offsets to the transaction.
6. Producer commits the transaction.

### 7.2. Java API example

```java
// consumer: enable.auto.commit=false, isolation.level=read_committed
// producer: transactional.id configured and initTransactions() already called

ConsumerRecords<String, String> records = consumer.poll(Duration.ofMillis(500));

if (!records.isEmpty()) {
    producer.beginTransaction();
    try {
        for (ConsumerRecord<String, String> input : records) {
            String outputValue = transform(input.value());
            producer.send(new ProducerRecord<>(
                    "orders-projected",
                    input.key(),
                    outputValue
            ));
        }

        Map<TopicPartition, OffsetAndMetadata> offsets =
                new HashMap<>();
        for (TopicPartition partition : records.partitions()) {
            // position() is the next offset after polled/consumed records,
            // even when offsets were skipped due to compaction or aborted records.
            long nextOffset = consumer.position(partition);
            offsets.put(partition, new OffsetAndMetadata(nextOffset));
        }

        producer.sendOffsetsToTransaction(
                offsets,
                consumer.groupMetadata()
        );
        producer.commitTransaction();
    } catch (KafkaException e) {
        try {
            producer.abortTransaction();
        } catch (KafkaException abortError) {
            e.addSuppressed(abortError);
        }
        throw e;
    }
}
```

This is an illustrative skeleton for a single poll batch; production code must handle rebalances, fencing exceptions, transaction timeouts, shutdown, and commits with unknown outcomes. You must commit the next offset after the last successfully processed record per partition, not the offset of the last record without adding one. If processing in parallel within a partition, ensure you do not commit past incomplete records.

### 7.3. Required configurations to verify

| Component | Configuration/condition | Reason |
|---|---|---|
| Producer | `transactional.id` stable and unique across concurrently active instances | Enables transactions and fencing |
| Producer | `initTransactions()` before `beginTransaction()` | Initializes/recovers transaction state |
| Consumer | `enable.auto.commit=false` | Avoids committing offsets independently outside the transaction |
| Consumer | `isolation.level=read_committed` | Avoids processing output from uncommitted or aborted transactions |
| Consumer group | Pass `consumer.groupMetadata()` with offsets | Ties offsets to the right group generation/metadata |
| Application | Only commit offsets of completed records | Avoids skipping unfinished data |

Exactly-once in this model applies to reading Kafka input, writing Kafka output, and committing Kafka offsets within the supported transaction scope. It does not automatically guarantee that an external database update or HTTP request runs only once.

## 8. Transactions in Spring Kafka

Spring Kafka supports transactions via `KafkaTransactionManager` and transactional producer factory configuration. In Spring Boot, you can configure a transaction ID prefix so each producer instance generates its own transactional ID. The prefix must be designed not to collide across concurrently running instances.

Illustrative configuration example:

```yaml
spring:
  kafka:
    producer:
      transaction-id-prefix: order-service-${INSTANCE_ID}-
```

`INSTANCE_ID` must be supplied by the deployment environment and be unique across concurrent instances. Depending on the Spring Boot/Spring Kafka version, configuration properties and transaction manager beans may vary; cross-check the reference documentation for your exact version.

When using `KafkaTransactionManager`, Kafka send operations within the Spring transaction scope participate in the corresponding Kafka transaction. If the method also writes to a database, understand the commit order of the transaction managers and coordination limitations. Placing two transaction managers in the same method does not automatically create a distributed atomic commit between the database and Kafka.

## 9. Timeouts, fencing, and transaction errors

### 9.1. Transaction timeout

`transaction.timeout.ms` limits how long the broker allows a transaction to complete. Brokers enforce a maximum limit via `transaction.max.timeout.ms`. If an application keeps a transaction open too long, the coordinator can mark the transaction expired and abort it.

Overly long transactions also hold back the LSO, forcing `read_committed` consumers to wait. Therefore:

- Avoid slow I/O operations or external API calls while a Kafka transaction is open if avoidable.
- Split large workloads into reasonably sized transactions.
- Set a timeout sufficient for realistic load, yet not so large that hanging transactions stay open for a long time.
- Monitor transaction duration and consumer lag/LSO.

### 9.2. Fenced producer

`ProducerFencedException` indicates the transactional producer has lost the right to use its transactional ID, usually because another producer initialized with the same ID and a higher epoch. A fenced producer must not continue sending or committing; close the instance and verify ID assignment across application replicas.

### 9.3. Errors during commit

Not every error from `commitTransaction()` means the transaction definitely failed to commit. The coordinator may have completed the commit while the response was lost, or the producer encountered an error while the transaction was being decided. Applications must handle exceptions by type and producer state, close the producer on fatal errors, and rely on event IDs/idempotency or inspect output state to reconcile when outcomes are unclear.

Do not automatically resend records as a new transaction simply because the previous commit timed out. If the previous transaction actually committed, resending can execute a second business operation.

### 9.4. Common errors

| Symptom | Possible cause | How to handle |
|---|---|---|
| `ProducerFencedException` | Another producer used the transactional ID with a newer epoch | Ensure unique IDs across running instances; close the fenced producer |
| `InvalidTxnStateException` | Transaction APIs called out of order or transaction no longer in valid state | Check begin/send/commit/abort lifecycle and handle exceptions before reuse |
| `TimeoutException` on commit | Slow coordinator/broker/network or long-running transaction | Check transaction coordinator, timeout, and outcome state; do not blindly send a second time |
| `TransactionTimedOutException` | Transaction exceeded `transaction.timeout.ms` or broker limit | Shorten transaction, review timeout and processing load |
| `read_committed` consumer slowed down | Long open transaction or incomplete markers blocking LSO advancement | Check transaction duration, coordinator, marker replication, and relevant partitions |
| Consumer sees aborted records | Consumer is using `read_uncommitted` | Set `isolation.level=read_committed` if only committed data should be read |
| Input offset advanced yet output missing | Offsets committed independently or outside the same transaction | Disable auto commit and use `sendOffsetsToTransaction()` |

## 10. Limitations and design principles

Kafka transactions provide atomicity within a Kafka cluster, but the scope must remain clear:

- **Does not cover databases:** a Kafka transaction does not roll back SQL transactions.
- **Does not cover HTTP/APIs:** calling a payment gateway or sending an email inside a Kafka transaction does not roll back that effect if Kafka aborts.
- **Does not automatically deduplicate all business duplicates:** an event created twice by the application is still two distinct events to Kafka.
- **Does not create global ordering:** transactions can write to multiple partitions atomically in terms of visibility, but do not establish a single total order across partitions.
- **Does not replace consumer idempotency:** consumers triggering external side effects still need idempotency keys or inbox/deduplication.
- **Carries coordination overhead:** coordinators, transaction markers, and transaction state increase latency and load compared to non-transactional producers.

A transaction should contain a group of records with genuine atomicity needs. Avoid packing thousands of unrelated business operations into one long transaction. Topic/key/partition design remains important because transactions only guarantee commit/abort outcomes of participating records and do not replace ordering within each partition.

## 11. Checklist before enabling transactions in production

- [ ] Clearly identified which records must commit/abort together.
- [ ] All participating topics/partitions belong to the same Kafka cluster.
- [ ] Each concurrent producer instance has its own `transactional.id`; IDs remain stable across instance restarts per design.
- [ ] `initTransactions()` is called before the first transaction.
- [ ] Every code path terminates the transaction with commit or abort; fatal/fenced producers are handled properly.
- [ ] `transaction.timeout.ms` is configured and verified against broker `transaction.max.timeout.ms`.
- [ ] Consumers requiring atomicity use `isolation.level=read_committed`.
- [ ] For consume-transform-produce, auto commit is disabled and offsets are sent via `sendOffsetsToTransaction()`.
- [ ] Tested broker restarts, network timeouts, coordinator failover, and producer fencing.
- [ ] Event IDs/idempotency and reconciliation procedures exist for ambiguous commit outcomes.
- [ ] Database/API operations outside Kafka have outbox, inbox, or appropriate coordination mechanisms.
- [ ] Transaction duration, abort rate, coordinator health, and consumer lag are monitored.

## 12. Self-check questions

1. Why does `acks=all` not replace Kafka transactions when writing to multiple topics?
2. What role does `transactional.id` play and why must concurrently running producers not share the same ID?
3. What information does the transaction coordinator store and coordinate?
4. How do transaction markers help consumers distinguish committed and aborted transactions?
5. Why can an already-appended record still not be visible to a `read_committed` consumer?
6. How does the LSO differ from the High Watermark when an open transaction exists?
7. Why can a transaction left open too long slow down a `read_committed` consumer?
8. In consume-transform-produce, why must output records and input offsets be in the same transaction?
9. Do Kafka transactions guarantee atomicity between Kafka and a database? Which design pattern addresses dual-write?
10. When `commitTransaction()` times out, why should you not automatically resend the entire business operation?

## 13. References

- Apache Kafka documentation — Transactions: <https://kafka.apache.org/documentation/#transactions> — transactional producer, coordinator, consumer isolation, and exactly-once processing.
- Apache Kafka design: <https://kafka.apache.org/documentation/#design> — replication, log, and producer/consumer semantics.
- Apache Kafka protocol: <https://kafka.apache.org/protocol> — transaction APIs, markers, and offset commit protocol.
- Spring for Apache Kafka reference — Transactions: <https://docs.spring.io/spring-kafka/reference/kafka/transactions.html> — transaction manager and transactional listener/template configuration.

Transaction APIs, default configurations, and Spring integration details can vary by version. When implementing, cross-check the documentation for your exact Kafka broker, Java client, and Spring Kafka releases, and test commits, aborts, timeouts, fencing, and coordinator recovery.
