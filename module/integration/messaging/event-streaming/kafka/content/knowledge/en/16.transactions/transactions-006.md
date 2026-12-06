# `isolation.level=read_committed` and `read_uncommitted`

## Objectives

A Kafka producer can write multiple records within a transaction and then commit or abort the entire transaction. Consumers need to decide whether to read records belonging to unfinished or aborted transactions. The `isolation.level` configuration controls the data boundary a consumer observes.

`read_uncommitted` allows consumers to read records already appended and replicated to the level the broker permits, including records belonging to open transactions or transactions later aborted. `read_committed` only returns non-transactional records or records belonging to committed transactions; records in open transactions are held back and records in aborted transactions are skipped.

After this lesson, you can:

- Distinguish `read_uncommitted` and `read_committed` when reading transactional data.
- Explain High Watermark (HW), Last Stable Offset (LSO), and the impact of open transactions.
- Understand why consumer offsets may have gaps when reading committed records.
- Configure `isolation.level` in Java Kafka Consumer and Spring Kafka.
- Design a consume-transform-produce flow with transactional offset commits.
- Recognize the limits of Kafka transactions for databases and external side effects.
- Verify commit/abort behavior using producers and consumers in a lab.

## 1. Why do consumers need an isolation level?

A transactional producer can write multiple records to one or more partitions. Records are appended to the log before the transaction ends, while the transaction's final outcome is not yet decided. The producer may later commit the transaction to publish the records, or abort to invalidate them.

Consumers need a consistent policy:

- Can every appended record be read, including records in unfinished transactions?
- Or should only data committed by a transaction be read?

Kafka provides two modes:

| `isolation.level` | What does the consumer see? | When to use? |
|---|---|---|
| `read_uncommitted` | Appended non-transactional and transactional records, including open or aborted transactions | Flows not dependent on transactional visibility, telemetry, or workloads accepting data that may abort |
| `read_committed` | Non-transactional records and records from committed transactions; skips aborted transactional records, waits for open transactions | Consumers reading topics with transactional producers, especially Kafka-to-Kafka exactly-once flows |

The default for Kafka consumers is `read_uncommitted`. If an application must only see output from committed transactions, `read_committed` must be configured explicitly.

```mermaid
flowchart LR
    P[Transactional producer] -->|Append records| L[Kafka partition log]
    P -->|Commit / Abort| C[Transaction coordinator]
    L --> U[Consumer read_uncommitted]
    L --> R[Consumer read_committed]
    U -->|May see open and aborted records| A[Application]
    R -->|Only sees committed transactional records| B[Application]
```

`isolation.level` is a consumer-side read policy. It does not turn a regular producer into a transactional producer, does not create transactions, and does not replace the producer calling `commitTransaction()` or `abortTransaction()`.

## 2. `read_uncommitted`: reading appended records

With `read_uncommitted`, the consumer does not filter by transaction outcome. Once a record falls within the readable range of a partition, the consumer can receive it even if its transaction has not committed or ultimately aborts.

For example, a producer starts a transaction and sends two records:

```text
beginTransaction()
  send(order-created)
  send(order-audited)
  // Transaction is still open
```

A `read_uncommitted` consumer can read these two records before the producer decides to commit or abort. If the producer later aborts, the consumer application has already received that data and Kafka has no mechanism to automatically retract side effects already performed.

This can produce incorrect outcomes:

1. The producer opens a transaction to write `PaymentCaptured` and `AccountBalanceUpdated`.
2. A `read_uncommitted` consumer receives `PaymentCaptured` and sends a payment-success notification.
3. The producer hits an error and aborts the transaction.
4. Transactional output is not committed, yet the sent email/notification cannot be recalled automatically.

For consumers reading topics with no transactional producers, the two modes generally yield the same results. Differences appear only when a topic contains transactional records.

## 3. `read_committed`: reading only committed data

With `read_committed`, the consumer only receives:

- Non-transactional records once they fall within the partition's stable read range.
- Records belonging to committed transactions.

The consumer skips records belonging to aborted transactions. Records belonging to open transactions are not returned to the application until the transaction resolves to commit or abort.

Example:

```text
Transaction T1: begin
  offset 10: order-created
  offset 11: order-audited
Transaction T1: COMMIT

Transaction T2: begin
  offset 12: payment-authorized
  offset 13: payment-captured
Transaction T2: ABORT

offset 14: inventory-snapshot (non-transactional)
```

A `read_uncommitted` consumer can receive records at offsets 10, 11, 12, 13, and 14 (once those offsets are within the replicated fetch limit). A `read_committed` consumer receives records 10, 11, and 14; records 12 and 13 are skipped because transaction T2 aborted.

A `read_committed` consumer does not receive commit/abort control records as normal business records. Kafka uses those markers internally to determine transaction status and filter data before returning records to the application.

### 3.1. `read_committed` does not mean waiting for every record in the cluster

Isolation is applied per partition log. A consumer can continue reading other partitions if those partitions have stable data. Within a single partition, however, an unfinished transaction can block reading subsequent offsets, even if later records do not belong to a transaction.

This is a consequence of Kafka preserving log order within a partition and using the Last Stable Offset as the read limit for committed consumers.

## 4. High Watermark and Last Stable Offset

To understand `read_committed`, distinguish two offsets:

- **High Watermark (HW):** the boundary of data replicated to required replicas according to partition state; normal consumers do not read beyond HW.
- **Last Stable Offset (LSO):** the stability boundary for `read_committed` consumers; consumers do not read records at offsets equal to or greater than LSO when an earlier open transaction exists.

When there is no open transaction, LSO usually advances to HW. When a transaction remains open, LSO stops at the first position where a committed consumer cannot yet confirm transaction status.

```mermaid
flowchart LR
    subgraph Log[Partition log]
        O10[10: committed]
        O11[11: committed]
        O12[12: transaction open]
        O13[13: transaction open]
        O14[14: later record]
    end
    LSO[LSO = 12] -. read_committed stops here .-> O12
    HW[HW = 15] -. read_uncommitted may read below HW .-> O14
```

Example with HW equal to 15 and LSO equal to 12:

- A `read_uncommitted` consumer can read records with offsets below HW, including records in open transactions.
- A `read_committed` consumer only reads up to offsets below LSO; records from offset 12 onward are not yet returned.
- Once the transaction commits or aborts, LSO can advance and the consumer resumes reading.

LSO is not the last committed offset across an entire topic. It is the stable read boundary of a single partition and can differ across partitions.

### 4.1. Open transactions increase read latency

If a producer leaves a transaction open too long, a `read_committed` consumer may observe new data arriving slowly even though the broker has already received subsequent records. Once the transaction ends, LSO advances and the consumer continues.

Common causes:

- The application opens a transaction and performs lengthy work before committing.
- The producer hangs or loses connection mid-transaction.
- The transaction contains too many records or spans too many partitions.
- The transaction coordinator is recovering after a failure.
- `transaction.timeout.ms` is set too high, keeping open transactions alive longer when producers fail to finish.

Keep transactions short, wrapping only the Kafka operations requiring atomicity. Do not execute HTTP requests or long CPU-bound work while a transaction is open if it can be completed beforehand or redesigned.

## 5. Offsets can have gaps when reading committed records

A Kafka offset is a position in a partition log, not a counter of records guaranteed to be seen by the application. Control records and records belonging to aborted transactions can occupy offsets without being returned to a `read_committed` consumer.

Example:

| Offset | Content | Transaction | `read_uncommitted` | `read_committed` |
|---:|---|---|---|---|
| 20 | `order-created` | T1 commit | Received | Received |
| 21 | `order-audited` | T1 commit | Received | Received |
| 22 | `payment-requested` | T2 abort | Received | Skipped |
| 23 | `payment-authorized` | T2 abort | Received | Skipped |
| 24 | `inventory-updated` | Non-transactional | Received | Received |

A `read_committed` consumer may receive offsets 20, 21, and then 24. The gap at 22 and 23 does not mean the consumer lost records due to an error. It is the expected result of isolation.

When committing offsets, the application stores the **next position to read**, typically `record.offset() + 1` for processed records. Do not infer that the next offset must equal the current offset plus one returned record, because gaps can exist from aborted transactions or control records.

Lag dashboards must also be interpreted by isolation level. With `read_committed`, a consumer may not yet have read up to HW because LSO is still lower. Temporarily increasing lag does not necessarily mean a slow consumer; check open transactions and the partition's LSO.

## 6. Comparing the two modes by scenario

| Scenario | `read_uncommitted` | `read_committed` |
|---|---|---|
| Topic has only non-transactional records | Reads records | Reads records similarly |
| Committed transaction | Reads records | Reads records |
| Open transaction | May read appended records | Waits for LSO to advance past the transaction |
| Aborted transaction | May have read records before abort | Does not return that transaction's records |
| Open transaction blocking later offsets | Can continue reading below HW | Stops at LSO in that partition |
| Latency | Potentially lower since it does not wait for transaction end | Potentially higher when transactions stay open long |
| Suitability for transactional output | Risks seeing aborted data | Suitable when processing only committed data |

### 6.1. When to choose `read_committed`?

Use `read_committed` when:

- Consumers read output from producers configured with `transactional.id`.
- The consumer is a stage in a consume-transform-produce pipeline with exactly-once semantics.
- The application must never process data belonging to aborted transactions.
- Consumers trigger side effects from transactional events and must react only to committed outcomes.

### 6.2. When might `read_uncommitted` be suitable?

You can keep `read_uncommitted` when:

- The topic does not use transactions and requires low latency.
- The application tolerates seeing provisional data or data that may be aborted.
- Observability tooling needs to inspect appended records to debug transactions.
- The processing flow produces no irreversible side effects from uncommitted records.

Do not choose `read_uncommitted` merely to shave off a few milliseconds of latency if transactional data carries critical business meaning.

## 7. Configuring Java Kafka Consumer

Set the isolation level using `ConsumerConfig.ISOLATION_LEVEL_CONFIG`:

```java
import java.time.Duration;
import java.util.List;
import java.util.Properties;

import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.ConsumerRecords;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.common.serialization.StringDeserializer;

Properties props = new Properties();
props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
props.put(ConsumerConfig.GROUP_ID_CONFIG, "orders-projection");
props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class.getName());
props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class.getName());
props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, false);
props.put(ConsumerConfig.ISOLATION_LEVEL_CONFIG, "read_committed");

try (KafkaConsumer<String, String> consumer = new KafkaConsumer<>(props)) {
    consumer.subscribe(List.of("orders.events"));

    while (running) {
        ConsumerRecords<String, String> records =
                consumer.poll(Duration.ofMillis(250));

        for (ConsumerRecord<String, String> record : records) {
            process(record);
        }

        consumer.commitSync();
    }
}
```

This example illustrates a consumer reading only committed records and committing offsets after processing the whole batch successfully. In a real application, handle errors per partition/record and commit only safely processed offsets. `read_committed` does not automatically guarantee that database side effects commit together with Kafka offsets.

Switch to `read_uncommitted`:

```java
props.put(ConsumerConfig.ISOLATION_LEVEL_CONFIG, "read_uncommitted");
```

If omitted, the consumer uses the Kafka client default of `read_uncommitted`.

## 8. Configuring Spring Boot and Spring Kafka

With Spring Boot, configure the consumer property in `application.yml`:

```yaml
spring:
  kafka:
    bootstrap-servers: localhost:9092
    consumer:
      group-id: orders-projection
      enable-auto-commit: false
      properties:
        isolation.level: read_committed
```

Or set the property directly:

```properties
spring.kafka.consumer.properties.isolation.level=read_committed
```

Listeners can keep their regular structure:

```java
@KafkaListener(topics = "orders.events", groupId = "orders-projection")
public void onOrderEvent(ConsumerRecord<String, String> record) {
    orderProjection.apply(record.value());
}
```

`isolation.level` applies to the Kafka consumer created by the listener container. It does not automatically enable transactions for `KafkaTemplate` or producers. If an application both consumes and produces transactionally, configure both the producer transaction manager/factory and consumer isolation/offset handling according to the chosen processing model.

## 9. Combining `read_committed` with consume-transform-produce

A Kafka-to-Kafka flow can read input, produce output, and commit input offsets in the same transaction. The goal is to ensure output and consumer progress commit together or abort together.

```mermaid
sequenceDiagram
    participant C as Consumer
    participant P as Transactional producer
    participant K as Kafka brokers / coordinator
    C->>K: poll input records
    C->>P: beginTransaction()
    C->>P: send output records
    P->>K: Produce transactional records
    C->>P: sendOffsetsToTransaction(offsets, groupMetadata)
    P->>K: Commit transaction
    K-->>P: Transaction committed
    Note over C,K: Output records and input offsets committed together
    Note over C: Downstream consumer uses read_committed
```

Steps:

1. Consumer reads input with `enable.auto.commit=false`.
2. Producer is configured with `transactional.id` and calls `initTransactions()`.
3. Consumer polls input records.
4. Producer calls `beginTransaction()`.
5. Application processes input and sends output using the transactional producer.
6. Call `sendOffsetsToTransaction()` to include input offsets in the transaction.
7. Call `commitTransaction()` to commit output records and input offsets together.
8. If processing fails, call `abortTransaction()`; transactional output is aborted and input offsets are not committed.

### 9.1. Concise Java example

```java
Properties consumerProps = new Properties();
consumerProps.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
consumerProps.put(ConsumerConfig.GROUP_ID_CONFIG, "orders-transformer");
consumerProps.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class.getName());
consumerProps.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class.getName());
consumerProps.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, false);
consumerProps.put(ConsumerConfig.ISOLATION_LEVEL_CONFIG, "read_committed");

Properties producerProps = new Properties();
producerProps.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
producerProps.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
        StringSerializer.class.getName());
producerProps.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
        StringSerializer.class.getName());
producerProps.put(ProducerConfig.TRANSACTIONAL_ID_CONFIG,
        "orders-transformer-instance-1");

try (KafkaConsumer<String, String> consumer =
             new KafkaConsumer<>(consumerProps);
     KafkaProducer<String, String> producer =
             new KafkaProducer<>(producerProps)) {

    producer.initTransactions();
    consumer.subscribe(List.of("orders.input"));

    while (running) {
        ConsumerRecords<String, String> records =
                consumer.poll(Duration.ofMillis(250));
        if (records.isEmpty()) {
            continue;
        }

        producer.beginTransaction();
        try {
            for (ConsumerRecord<String, String> input : records) {
                String output = transform(input.value());
                producer.send(new ProducerRecord<>(
                        "orders.output", input.key(), output));
            }

            Map<TopicPartition, OffsetAndMetadata> offsets = new HashMap<>();
            for (TopicPartition partition : records.partitions()) {
                // position() is the consumer's next position after poll;
                // it accounts for offsets skipped due to aborted/control records.
                offsets.put(partition,
                        new OffsetAndMetadata(consumer.position(partition)));
            }

            producer.sendOffsetsToTransaction(offsets, consumer.groupMetadata());
            producer.commitTransaction();
        } catch (Exception e) {
            producer.abortTransaction();
            throw e;
        }
    }
}
```

This is an illustrative skeleton for sequential batches: every record in the batch finishes processing before the corresponding offset is included in the transaction. If processing in parallel, compute the contiguous completed offset per partition; do not commit the highest offset while earlier records are still pending. Add imports, `WakeupException` handling, fencing errors, transaction timeouts, and appropriate retries in a real application.

`transactional.id` must be unique among active producer instances. A restarting instance can reuse its logical ID so Kafka fences the old producer; do not assign the same ID to multiple replicas running concurrently.

### 9.2. Why do output consumers need `read_committed`?

Transactions ensure output records and input offsets commit together. If a downstream consumer uses `read_uncommitted`, it can still see output records from a transaction before it finishes or records that are later aborted. For downstream consumers to process only committed output, consumers must use `read_committed`.

Kafka-to-Kafka exactly-once is a property of the entire pipeline: transactional producer, transactional offset commit, and downstream consumers reading committed data. Simply setting `isolation.level=read_committed` does not create exactly-once processing on its own.

## 10. Limitation: Kafka transactions do not cover arbitrary databases

Kafka transactions can make Kafka writes and consumer offsets sent into the transaction atomic. They do not automatically cover JDBC operations, REST API calls, sending emails, or updating systems outside Kafka.

Example:

1. Consumer reads `OrderCreated`.
2. Application updates PostgreSQL successfully.
3. Producer transaction writes `OrderIndexed`, yet the transaction aborts.
4. Input offset does not commit, so the record is re-read.
5. PostgreSQL may receive the update a second time.

To protect database side effects, you need a design such as inbox/deduplication by event ID, outbox, an application-layer transaction coordinator, or an appropriate saga pattern. Do not call this end-to-end exactly-once merely because the producer uses transactions.

| Scope | Protected by Kafka transaction? | Additional mechanism |
|---|---|---|
| Writing multiple Kafka partitions | Yes | Transactional producer |
| Writing output and committing input consumer offsets | Yes | `sendOffsetsToTransaction()` |
| Downstream consumer avoiding aborted output | Requires `read_committed` | Configure isolation for downstream |
| Writing PostgreSQL alongside Kafka output | Not automatically | Outbox/inbox, idempotency, transaction orchestration |
| Calling REST APIs or sending emails | No | Idempotency key, deduplication, retry/reconciliation |

## 11. Verifying isolation level with Kafka CLI

The console consumer can set the isolation level via consumer property:

```bash
bin/kafka-console-consumer.sh --bootstrap-server localhost:9092 \
  --topic orders.output \
  --from-beginning \
  --consumer-property isolation.level=read_committed
```

Switch to:

```bash
bin/kafka-console-consumer.sh --bootstrap-server localhost:9092 \
  --topic orders.output \
  --from-beginning \
  --consumer-property isolation.level=read_uncommitted
```

The default console consumer may show no difference if the topic contains no transactional records. Use a transactional producer to create one committed transaction and one aborted transaction to clearly observe the semantics.

## 12. Hands-on: observing committed and aborted records

Run this on a Kafka lab with brokers supporting transactions. Create a topic `isolation-lab` with at least one partition.

### 12.1. Prepare the transactional producer

Create a Java producer with a unique `transactional.id` and call `initTransactions()`. Send two records in the first transaction and commit. Send two other records in the second transaction and abort.

```java
producer.initTransactions();

producer.beginTransaction();
producer.send(new ProducerRecord<>("isolation-lab", "committed-1"));
producer.send(new ProducerRecord<>("isolation-lab", "committed-2"));
producer.commitTransaction();

producer.beginTransaction();
producer.send(new ProducerRecord<>("isolation-lab", "aborted-1"));
producer.send(new ProducerRecord<>("isolation-lab", "aborted-2"));
producer.abortTransaction();

producer.send(new ProducerRecord<>("isolation-lab", "plain-record"));
```

The last send outside a transaction creates a non-transactional record. Close the producer when finished.

### 12.2. Reading with `read_uncommitted`

Run a console consumer with `isolation.level=read_uncommitted`. Observe the values `committed-1`, `committed-2`, `aborted-1`, `aborted-2`, and `plain-record` in the log once they fall within the readable range.

### 12.3. Reading with `read_committed`

Run a new console consumer with `isolation.level=read_committed`. The consumer receives only `committed-1`, `committed-2`, and `plain-record`; values belonging to the aborted transaction are not returned.

If the consumer is running concurrently with an open transaction, you can observe the committed consumer stopping at LSO. Once the transaction commits or aborts, the consumer resumes reading.

### 12.4. Results to record

| Record | Transaction outcome | `read_uncommitted` | `read_committed` |
|---|---|---|---|
| committed-1 | Commit | Received | Received |
| committed-2 | Commit | Received | Received |
| aborted-1 | Abort | Received | Skipped |
| aborted-2 | Abort | Received | Skipped |
| plain-record | Non-transactional | Received | Received |

Record the actual offset of each record. You can see the committed consumer jump over offsets of aborted records. This is expected behavior, not a lost-record bug.

## 13. Monitoring and troubleshooting

When a `read_committed` consumer appears slow, check transaction state rather than looking only at consumer CPU.

| Symptom | Possible cause | What to check |
|---|---|---|
| Consumer does not see new records even though broker received them | Records belong to an open transaction, LSO has not advanced | Check producer transaction lifecycle and transaction coordinator |
| `read_uncommitted` consumer sees records that committed consumer does not | Records belong to an uncommitted or aborted transaction | Check commit/abort markers and transaction status |
| Offsets have gaps | Aborted records or control records are not returned | Correlate transaction state; do not infer lost records from offset gaps |
| Consumer lag increases while CPU is low | Low LSO due to long-running open transaction | Check open transaction duration, transaction timeout, and producer logs |
| Transactions abort repeatedly | Producer error, fencing, timeout, or coordinator instability | Check `transactional.id`, producer epoch, coordinator, and exceptions |
| Downstream consumer processes aborted records | Consumer is using `read_uncommitted` | Switch to `read_committed` and test the pipeline |
| Transactional producer gets fenced | Two instances share `transactional.id` or stale producer epoch | Ensure unique ID per active instance |

Metrics to monitor:

- Transaction commit/abort rate.
- Transaction duration and number of transaction timeouts.
- Producer request latency and error rate.
- Consumer lag along with LSO/HW per partition if metrics/CLI for your version expose them.
- Number of pending records and age of open transactions.
- Coordinator availability and producer fencing errors.

Do not keep a transaction open while the application waits for user input or calls external services with unbounded latency. Keep transactions short with suitable timeouts.

## 14. Common misconceptions

| Misconception | Consequence | Fix |
|---|---|---|
| Thinking `read_committed` is the default | Consumers may read records from aborted transactions | Explicitly configure for consumers reading transactional output |
| Thinking `read_committed` automatically enables transactions | Regular producers still write non-transactionally | Configure a transactional producer and manage the transaction lifecycle |
| Using `read_uncommitted` for critical side effects | May process a record before its transaction aborts | Use `read_committed` |
| Thinking offsets must be contiguous | Mistaking aborted/control offsets for lost records | Treat offsets as log positions and expect gaps |
| Blaming all lag on a slow consumer | An open transaction may hold LSO behind HW | Check transaction duration and LSO |
| Calling Kafka transactions end-to-end exactly-once | Databases/APIs outside Kafka are not covered | Use inbox/outbox and idempotency at target systems |
| Sharing `transactional.id` across multiple pods | New producers fence old ones, transactions fail | Assign a unique transactional ID per producer instance |
| Keeping transactions open too long | Committed consumers are blocked from reading later data | Shrink transaction batches and avoid slow I/O inside transactions |

## 15. Production configuration checklist

- [ ] Identified whether topics have transactional producers.
- [ ] Consumers reading transactional output use `isolation.level=read_committed`.
- [ ] Transactional producers call `initTransactions`, `beginTransaction`, `commitTransaction`/`abortTransaction` following the proper lifecycle.
- [ ] `transactional.id` is unique across active producer instances.
- [ ] Consumers disable auto commit when offsets must be included in a Kafka transaction.
- [ ] Consume-transform-produce uses `sendOffsetsToTransaction()` with proper group metadata.
- [ ] Downstream consumers also use `read_committed`.
- [ ] Transactions are short with appropriate timeouts.
- [ ] Transaction duration, commit/abort rate, LSO/HW, and consumer lag are monitored.
- [ ] Database/API side effects have separate inbox/outbox or idempotency.
- [ ] Both commit and abort paths have been tested in the lab.

## 16. Self-check questions

1. Which records inside a transaction can `read_uncommitted` see?
2. How does `read_committed` handle records of an aborted transaction?
3. Why can a committed consumer be blocked at LSO even when HW has advanced?
4. How does LSO differ from HW?
5. Why can returned record offsets jump from 21 to 24?
6. When a topic has no transactional producers, do the two isolation levels normally differ?
7. Does `read_committed` create exactly-once processing on its own? Why?
8. How do you commit output records and input offsets in the same Kafka transaction?
9. Why do downstream consumers of transactional output also need `read_committed`?
10. Do Kafka transactions cover PostgreSQL writes or REST API calls?
11. Why must active producer instances not share the same `transactional.id`?
12. When committed consumer lag increases while CPU is low, what transaction details should you inspect?

## References

- [Apache Kafka — Consumer Configurations](https://kafka.apache.org/documentation/#consumerconfigs): `isolation.level`, `read_committed`, and `read_uncommitted`.
- [Apache Kafka — Design: Message Delivery Semantics](https://kafka.apache.org/documentation/#semantics): at-least-once, at-most-once, and exactly-once semantics.
- [Apache Kafka — Transactions](https://kafka.apache.org/documentation/#transactions): transactional producer, transaction coordinator, and consume-transform-produce.
- [Apache Kafka — Producer Configurations](https://kafka.apache.org/documentation/#producerconfigs): `transactional.id`, idempotence, and transaction timeout.
- [Spring for Apache Kafka — Transactions](https://docs.spring.io/spring-kafka/reference/kafka/transactions.html): transactional producer factory, transaction manager, and listener integration.

> `read_committed` ensures consumers only see transactional records committed according to the Kafka transaction protocol. It is part of a Kafka-to-Kafka exactly-once design and does not replace idempotency or transactions in databases and external systems.
