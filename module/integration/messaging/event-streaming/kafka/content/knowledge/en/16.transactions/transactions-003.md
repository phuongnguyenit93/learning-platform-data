# `initTransactions`, `beginTransaction`, `commitTransaction`, and `abortTransaction`

## Lifecycle of a Kafka transaction

Kafka transactions allow a producer to write multiple records to one or more partitions as a transactional unit. A consumer using `read_committed` sees non-transactional records and records belonging to committed transactions; records of open or aborted transactions are not returned.

In the Java Kafka Producer, the transactional lifecycle is controlled by four main APIs:

1. `initTransactions()` initializes the transactional producer, retrieves or recovers producer state, and registers the epoch with the transaction coordinator.
2. `beginTransaction()` opens a new transaction.
3. `send()` sends records to partitions; the producer groups the sends into the open transaction.
4. `commitTransaction()` confirms the transaction succeeded, or `abortTransaction()` cancels the transaction.

These APIs must be called in the right order and with `transactional.id` configured. Kafka uses the transaction coordinator, producer ID/epoch, transaction log, and transaction markers to ensure consistent transaction state across participating partitions.

In the KAFKA module, transactions are the foundation for building consume-transform-produce flows that can commit output and consumer offsets in the same Kafka transaction. However, Kafka transactions do not automatically cover external databases or systems; those side effects still require separate design.

## 1. What configuration does a transactional producer need?

### 1.1 `transactional.id` enables transactional mode

The producer must declare a non-null `transactional.id` to use the transaction APIs:

```java
Properties props = new Properties();
props.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
props.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
        StringSerializer.class.getName());
props.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
        StringSerializer.class.getName());
props.put(ProducerConfig.TRANSACTIONAL_ID_CONFIG, "order-transformer-0");

KafkaProducer<String, String> producer = new KafkaProducer<>(props);
```

`transactional.id` represents a stable logical producer identity. When a new producer starts with the same ID, Kafka can increment the producer epoch and fence any old producer still running. This mechanism prevents two processes from continuing to write under the same transactional identity.

In an application running multiple concurrent instances, each active instance needs its own `transactional.id`. When an instance restarts and replaces the previous logical instance, it can reuse that instance's ID so Kafka fences the old producer. Do not assign the same ID to all pods running in parallel.

### 1.2 Idempotence is enabled with transactions

A transactional producer requires idempotent delivery. When `transactional.id` is configured, the Kafka producer enables the necessary conditions for idempotence according to the client configuration. Idempotence uses the producer ID and sequence number so brokers can detect retries and avoid appending duplicate batches within Kafka's supported scope.

Related properties typically include:

| Configuration | Role |
|---|---|
| `transactional.id` | Identifies the logical producer and enables transactional mode |
| `enable.idempotence` | Protects against duplicates from producer retries |
| `acks=all` | Waits for acknowledgment based on replication/ISR |
| `retries` | Allows the client to retry retriable errors |
| `max.in.flight.requests.per.connection` | Limits concurrent requests; idempotence imposes compatibility constraints |

Do not disable idempotence or set properties that conflict with transactional producer requirements. Let the Kafka client apply compatible defaults or declare configurations verified for your version.

### 1.3 Transaction coordinator and transaction log

Kafka selects a transaction coordinator to manage transactions by `transactional.id`. The coordinator stores transaction state in the internal topic `__transaction_state`, tracking participating partitions, producer ID/epoch, and commit/abort outcomes.

The transaction coordinator is a broker role, distinct from the KRaft active controller and the group coordinator. One broker can perform multiple roles, but each role manages a separate kind of state.

```mermaid
flowchart TD
    P[Transactional producer] -->|transactional.id| T[Transaction coordinator]
    T --> S[__transaction_state]
    P -->|Produce batches| L1[Partition leader A]
    P -->|Produce batches| L2[Partition leader B]
    T -->|Prepare / commit / abort markers| L1
    T -->|Prepare / commit / abort markers| L2
    C[read_committed consumer] --> L1
    C --> L2
```

The transaction coordinator manages transaction state; partition leaders store record batches and markers in partition logs. Consumers check transaction state/markers to determine which records are eligible to be exposed under their isolation level.

## 2. `initTransactions()` initializes the producer

### 2.1 Call once per producer lifecycle

After creating `KafkaProducer`, the application calls `initTransactions()` before starting the first transaction:

```java
producer.initTransactions();
```

This call performs the tasks required to make the producer ready for transactions, including finding the transaction coordinator, obtaining the appropriate producer ID and epoch, and resolving any unfinished transaction state for the same `transactional.id` from a prior session.

`initTransactions()` may wait for the coordinator to recover state and complete unfinished transactions of the old producer identity. Therefore, initialization time can be longer than normal producer creation, especially after a failure or restart.

Typically, call `initTransactions()` once after creating the producer and before the processing loop. Do not call it again before each transaction. If the producer enters a fatal state, close the producer and create a new lifecycle following proper recovery procedures rather than arbitrarily calling init again on a broken instance.

### 2.2 Producer fencing

Suppose instance `order-transformer-0` hangs without exiting. The orchestration system starts a replacement instance with the same `transactional.id`. When the new producer initializes, Kafka issues a new epoch. The old producer using the old epoch is fenced and can no longer commit or write transactions as before.

```mermaid
sequenceDiagram
    participant Old as Old producer
    participant TC as Transaction coordinator
    participant New as New producer
    Old->>TC: Init with transactional.id=order-transformer-0
    TC-->>Old: Producer ID, epoch 4
    Note over Old: Process hung but not stopped
    New->>TC: Init same transactional.id
    TC-->>New: Producer ID, epoch 5
    Old->>TC: Send request with epoch 4
    TC-->>Old: ProducerFencedException
    New->>TC: Send transaction with epoch 5
    TC-->>New: New producer accepted
```

Fencing only works properly when `transactional.id` is managed per logical producer slot. If all replicas of a deployment use the same ID, they can continuously fence one another and transactions cannot stabilize.

### 2.3 Assign stable and unique transactional IDs

A common convention is combining the application name with a stable shard/slot:

```text
payment-projector-0
payment-projector-1
payment-projector-2
```

Each slot has only one active producer. When the instance in slot 1 restarts, it reuses `payment-projector-1`; slot 2 must not use this ID. With Kubernetes, design the mapping based on StatefulSet ordinal or a stable lease/ownership mechanism, avoiding generating a random ID on each restart when fencing old producers of the same slot is needed.

## 3. `beginTransaction()` opens a transaction

After calling `initTransactions()`, the producer can open a transaction:

```java
producer.beginTransaction();
```

At any given time, a producer has at most one open transaction. `beginTransaction()` starts a new transaction scope; records sent via `send()` afterward belong to this transaction until commit or abort is called.

Do not nest `beginTransaction()` calls. Ensure every execution branch closes the current transaction with commit or abort before opening the next transaction.

### 3.1 Sending multiple records to multiple partitions

Within a transaction, the producer can send multiple records to multiple topics/partitions:

```java
producer.beginTransaction();

producer.send(new ProducerRecord<>("orders-processed", "order-101", "processed"));
producer.send(new ProducerRecord<>("audit-events", "order-101", "updated"));
producer.send(new ProducerRecord<>("metrics", "orders", "1"));

producer.commitTransaction();
```

If the transaction commits successfully, records belonging to the transaction are marked committed and become visible to `read_committed` consumers as partition updates progress. If the transaction is aborted, the records are not treated as committed data for `read_committed` consumers.

### 3.2 Atomic visibility does not mean all partitions write to one file

Kafka does not write a single physical file for all partitions. Records are appended to each partition's log, and then the transaction coordinator coordinates commit/abort state using markers and transaction metadata.

For `read_committed` consumers, a transaction is treated as a unit of visibility: the consumer does not return records of uncommitted or aborted transactions. Partitions may receive markers at different times; the last stable offset (LSO) prevents consumers from reading past an undecided transaction region.

Therefore, a successful producer commit is a Kafka-level transaction decision, while the exact moment each consumer fetch sees the data can depend on markers and LSO advancing on the relevant partitions.

## 4. `commitTransaction()` confirms the transaction

### 4.1 Commit after all sends succeed

`commitTransaction()` instructs the producer to complete the sends in the transaction and asks the transaction coordinator to commit the transaction. This call can block while the producer flushes batches, the coordinator processes state, and markers are written to participating partitions.

```java
producer.beginTransaction();
producer.send(new ProducerRecord<>("orders-processed", "101", "done"));
producer.send(new ProducerRecord<>("audit-events", "101", "order completed"));
producer.commitTransaction();
```

This is the minimal success flow. Error handling needs to classify abortable and fatal errors as shown in later sections. You should not catch every exception and assume you can keep using the same producer.

### 4.2 Consumers must use `read_committed`

Consumers default to `isolation.level=read_uncommitted`. In that mode, a consumer can see records from unfinished transactions or transactions that are later aborted. If you require reading only committed data, configure:

```java
props.put(ConsumerConfig.ISOLATION_LEVEL_CONFIG, "read_committed");
```

With `read_committed`, the consumer returns only records belonging to committed transactions and stops at the last stable offset if there is an open transaction ahead. This can make the consumer wait longer when a transaction lasts too long or a producer hangs.

`read_committed` returns non-transactional records along with records from committed transactions; it excludes records from open or aborted transactions. This is the consumer-side requirement to enforce transaction visibility. A successful producer commit does not automatically force every consumer to use this isolation level.

### 4.3 Commit timeout and ambiguous outcomes

Network errors or timeouts during commit can leave the producer unsure whether the coordinator received the final decision or the response was lost. Do not treat every timeout as proof that the transaction did not commit. The Kafka client has retry mechanisms for retriable errors, but the application must follow the producer's state and returned exceptions.

If the commit outcome is ambiguous, do not create a new transaction with non-idempotent business side effects assuming the previous transaction aborted. Design events with business keys, deduplication, or idempotent processing to tolerate application recovery after unknown errors.

## 5. `abortTransaction()` cancels the transaction

When business logic cannot complete or encounters an error recoverable by canceling the transaction, the producer calls:

```java
producer.abortTransaction();
```

The coordinator marks the transaction aborted and participating partitions receive abort markers. Records already appended in the transaction may still remain in the physical log, but `read_committed` consumers ignore them. `read_uncommitted` consumers may have already seen those records before the transaction was aborted.

### 5.1 Commit/abort handling pattern

A simple structure for a transactional producer:

```java
producer.initTransactions();

while (hasWork()) {
    WorkItem item = nextWork();
    producer.beginTransaction();

    try {
        producer.send(toProcessedRecord(item));
        producer.send(toAuditRecord(item));
        producer.commitTransaction();
    } catch (KafkaException error) {
        // isFatalProducerError is an application-defined classifier
        // based on the fatal error list of the Kafka client version in use.
        if (isFatalProducerError(error)) {
            producer.close();
            throw error;
        }
        // Only continue if the producer still allows aborting and reuse.
        try {
            producer.abortTransaction();
            handleFailedItem(item, error);
        } catch (KafkaException abortFailure) {
            error.addSuppressed(abortFailure);
            producer.close();
            throw error;
        }
    }
}
```

This is an illustrative skeleton. In production, classify exceptions according to Kafka client version and producer state. Some errors are fatal, some require aborting, and some can be retried internally. If `abortTransaction()` also fails or the producer is already fatal/fenced, close the producer and initialize a new lifecycle with the same logical transactional ID when that slot is allowed to run.

### 5.2 When should you abort?

- A business step within the transaction scope fails and output cannot be committed.
- The application detects invalid input data and wants to cancel all outputs already sent in the transaction.
- A producer error in an abortable state requires ending the current transaction.
- Consume-transform-produce needs to cancel both output and input offsets when processing fails.

Do not abort solely because one business record fails if the desired policy is to route that record to a dead-letter topic. In that case, clearly decide how the transaction includes main output, the DLT record, and input offsets so you do not create a half-finished state.

## 6. Classifying errors in a transactional producer

### 6.1 Abortable errors

Some errors allow the producer to cancel the current transaction and then continue using the producer if the post-abort state is valid. Examples include business errors or produce errors determined by the Kafka client to be abortable. The application must call `abortTransaction()` before opening a new transaction.

### 6.2 Fatal errors and producer fencing

Errors such as `ProducerFencedException`, `InvalidProducerEpochException`, `OutOfOrderSequenceException`, or `AuthorizationException` may require the producer to terminate its current lifecycle. When a producer is fenced, a new logical producer has taken over the transactional ID or the epoch is no longer valid. Close the old producer and let the valid owner create a new producer.

In the examples, `isFatalProducerError(error)` is an application-defined classifier based on the exceptions and producer states documented for the Kafka client version in use; it is not a built-in Kafka API. Do not catch generic `Exception` and continue the loop with the same producer. That can cause repeated errors or invalid transaction state.

### 6.3 Asynchronous record send errors

`send()` typically returns a `Future<RecordMetadata>`. Errors can appear during sending or when the application reads the Future/callback result. `commitTransaction()` waits for batches belonging to the transaction to complete per producer workflow; if there is an error, commit may fail and the producer must handle it according to exception state.

If using callbacks, do not swallow send errors. Record the error, stop generating further side effects in the transaction if needed, and decide whether to abort or terminate the producer based on the error type.

## 7. Complete example: producer writing to two topics in one transaction

```java
Properties props = new Properties();
props.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
props.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
        StringSerializer.class.getName());
props.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
        StringSerializer.class.getName());
props.put(ProducerConfig.TRANSACTIONAL_ID_CONFIG, "order-writer-0");

try (KafkaProducer<String, String> producer = new KafkaProducer<>(props)) {
    producer.initTransactions();

    producer.beginTransaction();
    try {
        producer.send(new ProducerRecord<>(
                "orders-processed", "order-42", "COMPLETED"));
        producer.send(new ProducerRecord<>(
                "audit-events", "order-42", "ORDER_COMPLETED"));

        producer.commitTransaction();
    } catch (KafkaException error) {
        if (isFatalProducerError(error)) {
            throw error; // try-with-resources will close the producer
        }
        try {
            producer.abortTransaction();
        } catch (KafkaException abortFailure) {
            error.addSuppressed(abortFailure);
            throw error;
        }
        throw error;
    }
}
```

Consumers that only want committed data need `isolation.level=read_committed`. If the transaction aborts, neither record stream will be returned as committed data to `read_committed` consumers.

In a real application, clearly decide which exceptions require retrying the item, which require aborting, and which require recreating the producer. Do not use a single generic catch block for every error type.

## 8. Consume-transform-produce: committing output and offsets in the same transaction

An important use case is a consumer reading records from an input topic, transforming them, and a producer writing records to an output topic. If the consumer commits offsets separately before the output commits, data loss can occur: the offset advances, yet the output was not written. If the output commits first and the consumer dies before committing offsets, records can be reprocessed and output duplicated.

Kafka allows sending consumer offsets into the same producer transaction via `sendOffsetsToTransaction()`. When the transaction commits, output records and input offsets are committed as one Kafka unit. When aborted, neither the output nor the input offsets are committed.

### 8.1 Consumer and producer configuration

Consumer:

```java
consumerProps.put(ConsumerConfig.GROUP_ID_CONFIG, "order-transformers");
consumerProps.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, false);
consumerProps.put(ConsumerConfig.ISOLATION_LEVEL_CONFIG, "read_committed");
```

Producer:

```java
producerProps.put(ProducerConfig.TRANSACTIONAL_ID_CONFIG, "order-transformer-0");
```

### 8.2 Sending output and offsets into the same transaction

```java
producer.initTransactions();

while (true) {
    ConsumerRecords<String, String> records =
            consumer.poll(Duration.ofMillis(500));

    if (records.isEmpty()) {
        continue;
    }

    producer.beginTransaction();
    try {
        for (ConsumerRecord<String, String> record : records) {
            String transformed = transform(record.value());
            producer.send(new ProducerRecord<>(
                    "orders-transformed", record.key(), transformed));
        }

        Map<TopicPartition, OffsetAndMetadata> offsets = new HashMap<>();
        for (TopicPartition partition : records.partitions()) {
            // position() accounts for offset gaps (for example aborted batches).
            long nextOffset = consumer.position(partition);
            offsets.put(partition, new OffsetAndMetadata(nextOffset));
        }

        producer.sendOffsetsToTransaction(offsets, consumer.groupMetadata());
        producer.commitTransaction();
    } catch (KafkaException error) {
        if (isFatalProducerError(error)) {
            producer.close();
            throw error;
        }
        try {
            producer.abortTransaction();
        } catch (KafkaException abortFailure) {
            error.addSuppressed(abortFailure);
            producer.close();
            throw error;
        }
        // Consumer position has advanced past the batch while committed offset is unchanged.
        // Seek back to the first record of the batch to re-read visible records.
        for (TopicPartition partition : records.partitions()) {
            if (consumer.assignment().contains(partition)) {
                long firstOffset = records.records(partition).get(0).offset();
                consumer.seek(partition, firstOffset);
            }
        }
    } catch (RuntimeException processingError) {
        // Transform/business errors must also terminate the open transaction.
        try {
            producer.abortTransaction();
        } catch (KafkaException abortFailure) {
            processingError.addSuppressed(abortFailure);
            producer.close();
            throw processingError;
        }
        for (TopicPartition partition : records.partitions()) {
            if (consumer.assignment().contains(partition)) {
                long firstOffset = records.records(partition).get(0).offset();
                consumer.seek(partition, firstOffset);
            }
        }
        handleProcessingFailure(records, processingError);
    }
}
```

The illustrative snippet assumes sequential per-partition processing and that every record in the batch succeeded before computing commit offsets. `consumer.position(partition)` returns the next position after polled data, preserving offset gaps from compaction or aborted transactions. If processing in parallel, commit only the offset of the contiguous completed record sequence; do not mechanically take the highest offset.

If the transaction aborts, the in-memory consumer position has advanced past the batch even though the committed offset has not changed. Therefore, the example seeks back to the offset of the first received record in each still-owned partition. If a partition was revoked/lost, do not seek that partition; let the group reassign the partition so the new consumer resumes from the committed offset.

`handleProcessingFailure()` is an application-defined policy: it may perform bounded retries, stop the consumer for operator intervention, or write a dead-letter record in a separately designed transaction. Do not ignore transform errors and proceed to commit the batch's offsets.

`consumer.groupMetadata()` provides current group metadata so Kafka can validate offset commit authorization for the right member/generation. If the group rebalances while the transaction is running, sending offsets may be rejected; in that case the application must abort the transaction and reprocess under the new assignment.

### 8.3 Atomicity covers only Kafka

`sendOffsetsToTransaction()` combines output records and input offsets in a single Kafka transaction. It does not cover database updates, HTTP calls, or file writes. If transform logic updates an external database before the Kafka transaction commits, the database side effect does not automatically roll back when the transaction aborts.

To coordinate Kafka with a database, consider outbox/inbox, idempotent updates, CDC, or compensation workflows. Do not call a Kafka transaction a distributed transaction covering every system.

## 9. Transaction markers, HW, and LSO

### 9.1 Commit/abort markers

After the coordinator decides to commit or abort, participating partitions receive the corresponding transaction marker. Markers help brokers and consumers determine how records belonging to a finished transaction ended.

Transactional records may already be appended before the final decision. Therefore, a record's physical presence in the log does not mean a `read_committed` consumer is allowed to see it.

### 9.2 Last stable offset

The Last Stable Offset (LSO) is the read boundary for `read_committed` consumers, never advancing past the earliest open transaction affecting the partition. If a transaction remains unfinished, consumers can read up to the LSO and then wait even if the log end offset is higher.

This explains why a hung transaction can increase consumer lag or prevent subsequent records from becoming visible to `read_committed`. Set an appropriate transaction timeout and monitor long-running transactions.

### 9.3 Transaction timeout

Brokers have `transaction.max.timeout.ms` setting the maximum limit for the timeout a producer can request via `transaction.timeout.ms`. Producers should set a timeout long enough for expected transaction processing time, yet not so large that a hung transaction holds the LSO back for long when an application dies.

The transaction timeout does not replace calling commit/abort properly. It is a safeguard for abandoned transactions; applications must still handle coordinator errors, producer fencing, and restarts.

## 10. Configuring transactions in Spring Kafka

Spring Kafka provides transaction support through the producer factory, `KafkaTransactionManager`, and `KafkaTemplate`. Example producer transaction ID prefix configuration:

```yaml
spring:
  kafka:
    producer:
      transaction-id-prefix: order-service-${INSTANCE_SLOT}-
      acks: all
```

`INSTANCE_SLOT` must be assigned stably and differ across active instances so generated transaction IDs do not collide. Across Spring Kafka versions, transaction IDs are formed from the prefix combined with an internal counter; check how producer caching and prefix uniqueness are managed for your version.

Example using `KafkaTemplate.executeInTransaction()`:

```java
kafkaTemplate.executeInTransaction(operations -> {
    operations.send("orders-processed", "order-42", "COMPLETED");
    operations.send("audit-events", "order-42", "ORDER_COMPLETED");
    return null;
});
```

If the callback completes normally, Spring Kafka commits the transaction; if the callback throws an exception, the transaction is aborted per the template's mechanism. When coordinating listener containers with transactions, configure `KafkaTransactionManager` and understand container offset commit and transaction semantics for your Spring Kafka version.

## 11. Common mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Not configuring `transactional.id` | Transaction API does not operate as a transactional producer | Set a transactional ID for the logical producer |
| Calling `beginTransaction()` before `initTransactions()` | Producer is not ready for transactions | Call init once before the first transaction |
| Using the same transactional ID for multiple active instances | Producers fence each other, transactions fail repeatedly | Assign a unique ID per stable slot |
| Neither committing nor aborting a transaction | Transaction hangs, LSO may be held back | Ensure every branch terminates the transaction |
| Catching every exception and continuing | Continues using a fatal or fenced producer | Classify abortable and fatal errors |
| Consumer using `read_uncommitted` | Can see uncommitted or aborted transaction records | Use `read_committed` when committed-only visibility is needed |
| Assuming transactions roll back databases | Database side effects persist | Use outbox/inbox, idempotency, or dedicated coordination mechanisms |
| Committing offsets outside the transaction in consume-transform-produce | Can lose output or process duplicates | Use `sendOffsetsToTransaction()` |
| Committing an offset higher than contiguous processed work | Skips unprocessed records | Track completed offsets per partition |
| Transaction timeout too long | Subsequent records may wait long on LSO | Set timeout per SLA and monitor transaction age |

## 12. Production checklist

- Each logical producer slot has a stable `transactional.id` that is unique while active.
- `initTransactions()` is called before sending the first transaction.
- Every transaction has an explicit commit or abort path.
- Abortable and fatal exceptions are classified; fenced producers are not reused.
- Consumers requiring committed-only visibility use `isolation.level=read_committed`.
- Consume-transform-produce sends offsets via `sendOffsetsToTransaction()` and disables auto commit.
- Only offsets of contiguously succeeded records per partition are committed.
- Transaction timeout fits processing time and broker maximum.
- Transaction coordinator, `__transaction_state`, producer fencing, abort rate, and transaction duration are monitored.
- Database/API side effects have idempotency or outbox/inbox if outside the Kafka transaction.
- Producer restarts, duplicate transactional IDs, coordinator failover, aborts, and `read_committed` consumers have been tested in staging.

## Conclusion

`initTransactions()` initializes the transactional producer and recovers the state of the logical producer identity; `beginTransaction()` opens a transaction; `send()` adds records to the transaction; `commitTransaction()` confirms or `abortTransaction()` cancels all writes belonging to the transaction. `transactional.id`, producer epoch, and the transaction coordinator help fence old producers and maintain consistent transaction decisions.

To use transactions properly, consumers need `read_committed` when they should only see committed data. For consume-transform-produce flows, send consumer offsets with `sendOffsetsToTransaction()` so output and input progress commit atomically in Kafka. Finally, clearly distinguish Kafka transaction scope from external databases or services, classify producer errors, and ensure every execution branch terminates the transaction. These principles help build resilient KAFKA pipelines and avoid half-finished states across input, output, and offsets.
