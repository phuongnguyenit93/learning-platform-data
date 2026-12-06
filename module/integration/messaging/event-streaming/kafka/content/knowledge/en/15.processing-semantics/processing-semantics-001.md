# At-most-once, At-least-once, and Exactly-once

## Lesson Objectives

When a consumer reads a record, performs processing, and then commits the offset, failures can occur at any point between steps. If the application commits too early, records may be skipped; if it commits too late, records may be reprocessed. Kafka provides mechanisms to choose among at-most-once, at-least-once, and exactly-once within defined scopes.

After this lesson, you will be able to:

- Distinguish the three processing semantics and the trade-offs between data loss and duplicate processing.
- Explain the failure windows between reading a record, executing a side effect, and committing an offset.
- Configure a Java consumer to achieve at-most-once or at-least-once.
- Design an idempotent consumer using event IDs, inbox/deduplication, and database transactions.
- Explain how producer idempotence differs from Kafka transactions.
- Use Kafka transactions to write output and commit input offsets atomically.
- Understand the limits of exactly-once when side effects live outside Kafka.
- Choose suitable semantics for each business workflow and test process crashes.

## 1. What are processing semantics?

Processing semantics describe how many times an event can produce an observable processing effect in a system under retries, crashes, timeouts, or restarts. Three common terms are:

- **At-most-once:** a record is processed no more than once; in exchange, the record can be lost from processing if a failure occurs at the right moment.
- **At-least-once:** a record is processed one or more times until it succeeds; in exchange, side effects may be duplicated.
- **Exactly-once:** within a defined scope, the processing result is recorded exactly once despite retries or crashes.

There is no single switch that turns an entire distributed system into exactly-once. You must clearly define the scope: from producer to Kafka, from Kafka through a consumer group, between Kafka topics, or from Kafka to a database/HTTP service.

### 1.1. Distinguishing delivery from processing

Producer delivery semantics describe how records are received and acknowledged by brokers. Consumer processing semantics describe the relationship between processing records and persisting reading progress.

For example:

- `acks=all` requires the broker to acknowledge writes according to the ISR state and min ISR configuration.
- Producer idempotence eliminates duplicates caused by retries of the same producer sequence within the scope supported by Kafka.
- Consumer offset commits after processing determine whether a record can be re-read after a restart.
- Kafka transactions can combine writing Kafka output with committing input offsets.

A producer writing records reliably does not guarantee that a consumer executes side effects only once. Conversely, an idempotent consumer can ensure repeated processing does not cause repeated business impact, even if a record is delivered multiple times.

### 1.2. Offset commit is a progress marker, not a side-effect confirmation

The committed offset of a topic-partition is usually the next offset the consumer needs to read. When a consumer commits offset 25, the group resumes from 25 on subsequent reads if that offset is still valid.

Kafka does not automatically know whether a database was updated, an email was sent, or an HTTP request succeeded. Offset commits and external side effects are two separate operations unless the application coordinates them using an appropriate transaction.

## 2. Failure windows between processing and commit

A basic consumer flow consists of:

```text
poll record
    |
    v
process business logic
    |
    v
write side effect (database/API)
    |
    v
commit consumer offset
```

If the process crashes between steps, the outcome depends on when the commit happens.

### 2.1. Crash before processing

The consumer has polled the record, but the process crashes before the side effect completes and before the offset is committed. When the member restarts, the group resumes from the old committed offset, so the record is read again.

Re-reading is expected with at-least-once. The application must tolerate cases where a record is delivered multiple times.

### 2.2. Crash after side effect but before commit

The consumer successfully updated the database but crashed before committing the offset. After restarting, Kafka still sees the old offset and redelivers the record. If the consumer performs the database update again without deduplicating, the side effect may be duplicated.

This is the classic duplicate window of at-least-once.

### 2.3. Crash after commit but before side effect

If the consumer commits the offset before executing the side effect and then the process crashes, Kafka considers the record processed and will not redeliver it to the group. The side effect has not happened, so data is skipped.

This is the classic risk of at-most-once.

### 2.4. Failure window comparison table

| Operation order | If crash happens in between | Possible consequence |
|---|---|---|
| Commit offset then process | After commit, before side effect | Record is skipped; at-most-once |
| Process side effect then commit | After side effect, before commit | Record is redelivered; duplicates possible; at-least-once |
| Write Kafka output and commit input offset in the same Kafka transaction | Transaction not committed | Neither output nor transactional offset is published as a committed transaction |
| Update database and commit Kafka offset as two independent operations | Crash between the two systems | Can duplicate or lose progress depending on order; requires inbox/outbox or coordinated transactions |

## 3. At-most-once

### 3.1. Principle

At-most-once prioritizes avoiding duplicate processing. The consumer commits the offset before executing the side effect. If the side effect fails after the commit, the record will not be re-read by the group at that offset.

```text
poll record
    |
    v
commit offset
    |
    v
process record
    |
    v
side effect succeeds or fails
```

If the process crashes after committing, the record can be lost from the processing stream. Therefore, at-most-once is only appropriate when losing some events is acceptable or when the side effect matters less than avoiding repetition.

### 3.2. Java example with commit before processing

```java
Properties props = new Properties();
props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
props.put(ConsumerConfig.GROUP_ID_CONFIG, "metrics-live-view");
props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
    StringDeserializer.class.getName());
props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
    StringDeserializer.class.getName());
props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, "false");
props.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "latest");

try (KafkaConsumer<String, String> consumer = new KafkaConsumer<>(props)) {
    consumer.subscribe(List.of("telemetry"));

    while (running) {
        ConsumerRecords<String, String> records =
            consumer.poll(Duration.ofMillis(500));

        // Commit the position after the batch before running side effects.
        // If the process crashes after this, records in the batch may be skipped.
        consumer.commitSync();

        for (ConsumerRecord<String, String> record : records) {
            updateBestEffortLiveView(record);
        }
    }
}
```

This example uses manual commit to make the ordering explicit. `commitSync()` after `poll()` commits the position the consumer has advanced to, typically covering the records just returned in the batch. If processing the first record fails, the remaining records in the batch may also already be committed and will not be redelivered.

### 3.3. When to use at-most-once?

Consider it when:

- Data is telemetry or best-effort statistics where losing some samples does not invalidate critical decisions.
- The side effect only updates a temporary UI view and newer data will quickly replace older data.
- The system prioritizes not creating repeated impacts while accepting lost events on failure.

Do not choose at-most-once for payments, ledgers, inventory, orders, or flows where missing an event causes business discrepancies.

## 4. At-least-once

### 4.1. Principle

At-least-once prioritizes not skipping records. The consumer commits the offset only after the side effect has completed successfully.

```text
poll record
    |
    v
process record
    |
    v
side effect succeeds
    |
    v
commit offset
```

If the process crashes before the side effect completes, the offset has not been committed, so the record is redelivered. If it crashes after the side effect but before committing, the record is also redelivered and the side effect may run again.

This is the common approach because duplicates can be controlled with idempotency, whereas skipped records are usually harder to recover.

### 4.2. Java example: process successfully then commit

```java
Properties props = new Properties();
props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
props.put(ConsumerConfig.GROUP_ID_CONFIG, "order-projection");
props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
    StringDeserializer.class.getName());
props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
    StringDeserializer.class.getName());
props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, "false");
props.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest");

try (KafkaConsumer<String, String> consumer = new KafkaConsumer<>(props)) {
    consumer.subscribe(List.of("orders"));

    while (running) {
        ConsumerRecords<String, String> records =
            consumer.poll(Duration.ofMillis(500));

        try {
            for (ConsumerRecord<String, String> record : records) {
                updateOrderProjectionDurably(record);
            }

            // Commit only after all records in the batch have been processed successfully.
            consumer.commitSync();
        } catch (Exception processingError) {
            // Do not commit this batch. Records may be redelivered.
            // Side effects that succeeded before the error may be repeated.
            handleBatchFailure(processingError);
            // Stop the consumer so the next run re-reads from the old committed offset.
            throw new RuntimeException("Batch processing failed", processingError);
        }
    }
}
```

This example illustrates sequential batch processing. `updateOrderProjectionDurably` must complete durable side effects before returning. If one record in the batch fails, do not commit the batch; records processed earlier may be re-read. This is at-least-once behavior and requires business-layer idempotency.

With parallel processing, do not call `commitSync()` simply because some workers finished. Only commit the next offset after a contiguous sequence of successfully processed offsets per partition. If offset 11 is still in progress while offset 12 has completed, do not commit past 11.

### 4.3. Why disable auto commit?

To explicitly control commit timing, typically set:

```java
props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, "false");
```

If auto commit is enabled, the consumer can periodically commit the polled position before business processing completes. When the application processes slowly or crashes, records without completed side effects can still be skipped. Auto commit is simple for some workloads, but it cannot replace designing commits around business processing boundaries.

### 4.4. When to use at-least-once?

Suitable when:

- No event may be missed.
- Side effects can be made idempotent or deduplicated.
- Record redelivery during crashes or rebalances is acceptable.
- The system needs auditable processing and recovery.

This is typically the practical starting point for business-processing consumers. Design duplicate handling from the start instead of assuming each record arrives only once.

## 5. Making side effects idempotent

### 5.1. What is idempotency?

An idempotent operation can be executed repeatedly without changing the final state beyond the result of the first execution.

For example:

- `SET order_status = 'PAID'` guarded by state/version can be more idempotent than unconditional increment/decrement operations.
- Recording an event ID in a table with a unique constraint helps detect already-processed events.
- Updating a balance by adding money every time a record arrives is not idempotent without transactions/deduplication.

Idempotency does not mean ignoring every message with a duplicate payload. Two distinct valid events can have identical content but different event IDs; conversely, a retried event must keep the same event ID.

### 5.2. Using a stable event ID

Each business event should have a stable identifier generated at the source:

```json
{
  "eventId": "evt-7f1a9c",
  "eventType": "OrderPaid",
  "orderId": "ORD-101",
  "amount": 250000,
  "currency": "VND"
}
```

When the producer retries or the event is replayed, `eventId` must remain unchanged. Do not generate a new event ID for each resend of the same event; otherwise, the consumer cannot recognize it as the same logical event.

### 5.3. Inbox/deduplication table

The consumer can store processed event IDs in an inbox table within the same database transaction as the business update. A unique constraint prevents an event from being applied twice.

SQL example:

```sql
CREATE TABLE processed_events (
    event_id VARCHAR(100) PRIMARY KEY,
    processed_at TIMESTAMP NOT NULL DEFAULT CURRENT_TIMESTAMP
);
```

Processing flow within a single database transaction:

1. Attempt to insert `eventId` into `processed_events`.
2. If the insert succeeds, execute the business update.
3. Commit the database transaction.
4. After the database commit succeeds, commit the Kafka offset.
5. If the event ID already exists, skip the business update and still acknowledge that the record was previously processed.

If the process crashes after the database commit but before the Kafka offset commit, Kafka redelivers the record. Inserting the event ID again is rejected by the unique constraint or detected as a duplicate by the application; the business update does not run a second time. Afterward, the consumer can commit the offset.

### 5.4. Pseudo-code example with a database transaction

```java
void handle(ConsumerRecord<String, OrderEvent> record) {
    OrderEvent event = record.value();

    database.inTransaction(tx -> {
        boolean firstDelivery = tx.insertProcessedEventIfAbsent(event.eventId());

        if (firstDelivery) {
            tx.applyOrderEvent(event);
        }
    });

    // Only after the database transaction commits successfully
    // does the consumer commit the Kafka offsets of completed records.
}
```

`insertProcessedEventIfAbsent` must be implemented using a unique constraint or an equivalent atomic statement. Do not use a "SELECT then INSERT" sequence without a lock/constraint, because two workers could both check that it does not exist and both apply the event.

An inbox ensures one-time effective processing in the database if the dedup record and business update are in the same transaction. The Kafka offset remains a separate transaction; a crash between the two systems can cause redelivery, which is then deduplicated.

## 6. Exactly-once within Kafka's scope

### 6.1. Producer idempotence is not yet exactly-once processing

`enable.idempotence=true` helps the broker recognize retries of the same producer sequence and avoid duplicates caused by retries within the producer session supported by Kafka.

It does not solve:

- The application explicitly calling `send()` twice for the same logical event.
- A consumer performing a database side effect and crashing before committing the offset.
- Sending an email/HTTP request that times out after the target service has already executed the operation.
- Two independent producers emitting the same business event.

Therefore, an idempotent producer improves publishing reliability but does not by itself create end-to-end exactly-once.

### 6.2. Kafka transactions combine output and input offsets

For consume-transform-produce pipelines operating solely within Kafka, a Kafka transaction can combine:

- Writing one or more output records to one or more topics.
- Writing committed offsets for the input consumer group.
- Committing or aborting all changes as a single atomic unit.

When a transaction commits, output records are published and input offsets are updated in the same transaction. If the transaction aborts, output belonging to the transaction is not visible to `read_committed` consumers and the transaction's input offsets are not advanced.

This prevents two inconsistent states:

- Output written while input offsets are uncommitted, causing input to be reprocessed and producing duplicate output.
- Input offsets committed while output was not written, causing lost results.

### 6.3. Consumers need `read_committed`

Downstream consumers that want to see only the output of committed transactions need to configure:

```java
props.put(ConsumerConfig.ISOLATION_LEVEL_CONFIG, "read_committed");
```

With `read_uncommitted`, consumers can read records belonging to uncommitted or aborted transactions. Therefore, producer transactions only guarantee filtered output for consumers with appropriate isolation.

`read_committed` can cause a consumer to wait when encountering an open transaction in a partition, because the stable read boundary (Last Stable Offset) has not yet passed that transaction. This is part of transactional consistency and can affect latency.

## 7. Java example: consume-transform-produce in a Kafka transaction

The example below reads from `orders`, produces output to `order-events`, and commits input offsets in the same transaction.

### 7.1. Consumer configuration

```java
Properties consumerProps = new Properties();
consumerProps.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
consumerProps.put(ConsumerConfig.GROUP_ID_CONFIG, "order-transformer");
consumerProps.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
    StringDeserializer.class.getName());
consumerProps.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
    StringDeserializer.class.getName());
consumerProps.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, "false");
consumerProps.put(ConsumerConfig.ISOLATION_LEVEL_CONFIG, "read_committed");
```

### 7.2. Transactional producer configuration

```java
Properties producerProps = new Properties();
producerProps.put(ProducerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
producerProps.put(ProducerConfig.KEY_SERIALIZER_CLASS_CONFIG,
    StringSerializer.class.getName());
producerProps.put(ProducerConfig.VALUE_SERIALIZER_CLASS_CONFIG,
    StringSerializer.class.getName());
producerProps.put(ProducerConfig.TRANSACTIONAL_ID_CONFIG,
    "order-transformer-instance-0");
```

`transactional.id` must be unique across active producers. If the same logical producer restarts, it can reuse the ID assigned to that instance so the new producer fences the old instance and resolves unfinished transactions according to Kafka's mechanism. Never use the same ID for multiple concurrent instances.

### 7.3. Processing a batch and committing offsets in a transaction

```java
KafkaConsumer<String, String> consumer = new KafkaConsumer<>(consumerProps);
KafkaProducer<String, String> producer = new KafkaProducer<>(producerProps);

producer.initTransactions();
consumer.subscribe(List.of("orders"));

try {
    while (running) {
        ConsumerRecords<String, String> records =
            consumer.poll(Duration.ofMillis(500));

        if (records.isEmpty()) {
            continue;
        }

        producer.beginTransaction();

        try {
            Map<TopicPartition, OffsetAndMetadata> offsets = new HashMap<>();

            for (ConsumerRecord<String, String> record : records) {
                String transformed = transform(record.value());

                ProducerRecord<String, String> output = new ProducerRecord<>(
                    "order-events",
                    record.key(),
                    transformed
                );
                producer.send(output);

                TopicPartition inputPartition = new TopicPartition(
                    record.topic(), record.partition()
                );
                offsets.put(
                    inputPartition,
                    new OffsetAndMetadata(record.offset() + 1)
                );
            }

            producer.sendOffsetsToTransaction(offsets, consumer.groupMetadata());
            producer.commitTransaction();
        } catch (Exception processingError) {
            try {
                producer.abortTransaction();
            } catch (Exception abortError) {
                processingError.addSuppressed(abortError);
            }
            throw new RuntimeException("Kafka transaction failed", processingError);
        }
    }
} finally {
    consumer.close();
    producer.close();
}
```

This example demonstrates the transactional producer API. You need to add shutdown coordination, fatal/fencing exception handling, and an application-specific retry policy. For each partition, the loop records the next offset after the last processed record; because `records` is iterated in partition/offset order, the final value in the map is the highest processed offset plus one. Do not commit past records that have not been successfully processed.

Key points:

- `initTransactions()` initializes the transactional producer and handles prior transactions for the `transactional.id`.
- `beginTransaction()` starts a new transaction.
- `send()` adds output records to the current transaction.
- `sendOffsetsToTransaction()` includes input offsets and group metadata in the same transaction.
- `commitTransaction()` publishes outputs and offsets as a single unit.
- `abortTransaction()` cancels the transaction when processing fails.
- Downstream consumers should use `isolation.level=read_committed` to see only committed outputs.

Do not call `consumer.commitSync()` for the same input offsets in this flow. Committing offsets independently breaks the atomicity provided by the transaction.

### 7.4. Operational requirements of a transactional producer

- Each active producer instance has a unique `transactional.id`.
- The producer is initialized with `initTransactions()` before sending transactions.
- The consumer disables auto commit and passes the correct `consumer.groupMetadata()`.
- `transaction.timeout.ms` is sufficient for batch processing time without being unnecessarily long.
- Brokers have appropriate transaction state log and replication settings for production.
- Handle `ProducerFencedException` and fatal transaction errors by stopping or creating a new producer according to a valid lifecycle; do not blindly retry on a fenced producer.
- Downstream consumers use `read_committed` if they must ignore aborted transaction outputs.

## 8. Exactly-once with databases or systems outside Kafka

### 8.1. Kafka transactions do not automatically encompass databases

Suppose a consumer reads an event, updates PostgreSQL, and then commits the Kafka offset. A Kafka transaction does not automatically turn the database transaction and the offset commit into a single distributed transaction.

If the database commits first and the Kafka offset commits later, the process can crash in between. The record is redelivered; an inbox/idempotency mechanism is needed to prevent reapplying the business update.

If the Kafka offset commits first and the database commits later, the process can crash in between and the database never receives the update. This risks data loss.

Therefore, do not label a Kafka + database flow as exactly-once merely because the producer enables idempotence or the consumer uses `read_committed`.

### 8.2. Inbox pattern for Kafka-to-database

The Inbox pattern stores the `eventId` and the business update in the same database transaction. When an event is redelivered, a unique constraint detects that the event has already been applied and skips the duplicate side effect. After the database commits, the consumer commits the Kafka offset.

Practical outcome:

- Kafka may deliver the record multiple times.
- The consumer may run the handler multiple times.
- The database applies the business effect once per event ID.

This is often called effectively-once processing at the database boundary, relying on idempotency and database transactions. Inbox records must be retained long enough to cover the potential replay/duplicate window.

### 8.3. Outbox pattern for database-to-Kafka

When a service needs to both update a database and publish an event, it can use a transactional outbox:

1. Within a single database transaction, update the business table and insert the event into an outbox table.
2. A publisher reads the outbox and sends the event to Kafka.
3. After Kafka acknowledges, the publisher marks the outbox row as published or saves a checkpoint.
4. If the publisher crashes after Kafka receives the event but before marking the outbox, the event may be sent again; downstream consumers must deduplicate by event ID or the publisher must use an appropriate mechanism.

Outbox avoids the scenario where the database commits successfully but the application crashes before publishing the event. It does not make the database and Kafka commit in a single atomic transaction; it creates a durable source of truth for retries.

### 8.4. HTTP, email, and side effects without idempotency

If a consumer calls a payment service or sends an email, a timeout can occur after the target system has executed the operation but before the consumer receives the response. The consumer cannot know for sure whether the operation occurred.

Typical solutions include:

- Passing a stable idempotency key, usually derived from the event ID.
- Having the target system store results by key and return the previous result on duplicate requests.
- Providing a status lookup API when timeout outcomes are ambiguous.
- Storing requests/outcomes in a database for reconciliation.

If the target system supports neither idempotency nor status lookup, exactly-once side effects cannot be guaranteed by Kafka consumer offsets alone.

## 9. Kafka Streams and exactly-once processing

Kafka Streams provides stream processing capabilities with integrated Kafka transactions. When the appropriate processing guarantee is enabled, Streams coordinates output topics, state store changelogs, and input offsets so processing results within Kafka are committed consistently.

For Kafka Streams versions supporting EOS v2, the commonly used configuration is:

```properties
processing.guarantee=exactly_once_v2
```

Verify the supported value for your Kafka Streams version. Kafka Streams exactly-once applies to operations managed by the framework within Kafka and state stores integrated by design. If a processor calls an external database or HTTP service outside Kafka, those side effects still require separate idempotency or transactions.

## 10. Comparing the three semantics

| Criterion | At-most-once | At-least-once | Exactly-once within Kafka transactions |
|---|---|---|---|
| Input offset commit timing | Before side effect | After successful side effect | In the same transaction as Kafka output |
| Risk of record loss on crash | Yes | Minimized; record is redelivered | Output and input offset commit/abort together in Kafka |
| Risk of duplicate processing | Lower, at the cost of possible loss | Yes | Controlled within Kafka transaction scope |
| Needs idempotent side effects outside Kafka | Depends on business logic | Strongly recommended | Still needed if external side effects exist |
| Complexity | Low | Medium | Higher; requires transactional producer/consumer |
| Best-fit scenarios | Best-effort, event loss tolerable | Most business consumers | Consume-transform-produce in Kafka needing atomicity |

Exactly-once does not mean a message is never re-read under any circumstances. A transaction abort can cause inputs to be re-read; what is guaranteed is that aborted transaction outputs are not treated as committed outputs and input offsets are not advanced independently.

## 11. Choosing semantics by business case

| Business case | Recommendation | Reason |
|---|---|---|
| Best-effort telemetry, real-time charts | At-most-once possible | Tolerates losing some samples to avoid backlog/duplicates |
| Syncing order state into a database | At-least-once + inbox/idempotency | No missed events; duplicates removed at the database |
| Computing output from Kafka input and writing to another topic | Kafka transactions or Kafka Streams EOS | Output and input offsets must commit atomically |
| Updating ledgers or balances | At-least-once + unique event ID + DB transaction/inbox | Side effects must be durable and never applied repeatedly |
| Sending emails or calling payment APIs | At-least-once + idempotency key on target system | Timeouts leave uncertainty about whether side effects ran |
| Rebuilding a projection from scratch | New group or controlled offset reset + idempotent handler | Intentional replay where events may repeat |

Do not choose exactly-once merely because the name sounds safer. If the application does not need transactional outputs or has side effects outside Kafka, at-least-once combined with idempotency is usually simpler and easier to operate.

## 12. Testing failure scenarios

To verify semantics, actively test failure windows instead of running only the happy path.

| Failure point | What to observe |
|---|---|
| Kill consumer after `poll()` before processing | Is the record redelivered? |
| Kill consumer after DB commit before Kafka commit | Does the inbox prevent repeated business updates? |
| Kill consumer after commit before DB update | Does at-most-once lose the side effect as expected? |
| Drop network after broker append before producer receives ACK | Does producer retry create duplicates? |
| Abort Kafka transaction after sending output | Do `read_committed` consumers ignore aborted outputs? |
| Kill process while transaction is open | Does transaction timeout/recovery keep input offsets and outputs consistent? |
| Rebalance while worker is processing | Does the offset commit past incomplete records? |
| Replay the same event ID multiple times | Does the database or downstream deduplicate properly? |

Log at least `eventId`, topic, partition, offset, group ID, transaction ID (if any), processing start/end timestamps, and side-effect outcomes. These fields help correlate duplicates, replays, and commits.

## 13. Common mistakes and anti-patterns

| Anti-pattern | Consequence | Proper approach |
|---|---|---|
| Committing offset before side effect while expecting no lost events | Crash after commit loses processing | Commit after side effect if at-least-once is needed |
| Committing after side effect without deduplication | Crash between the two steps creates duplicates | Use event ID and inbox/unique constraint |
| Enabling auto commit and assuming processing succeeds before committing | Offsets may commit before handlers finish | Disable auto commit and commit on business boundaries |
| Assuming producer idempotence protects the database | Producer idempotence applies only to Kafka publishing | Use DB transactions and inbox/outbox |
| Using Kafka transactions while downstream reads `read_uncommitted` | May see uncommitted/aborted transaction records | Use `read_committed` for consumers needing transaction isolation |
| Sharing `transactional.id` across concurrent active producers | Producers may fence each other | Ensure a unique transactional ID per active instance |
| Committing offsets independently in consume-transform-produce EOS | Breaks atomicity between output and input offsets | Use `sendOffsetsToTransaction()` |
| Calling email/HTTP expecting Kafka transactions to roll back side effects | External side effects are not rolled back | Use idempotency keys, inbox/outbox, or target-service transactions |
| Infinite retries on failing events | Poison messages stall partitions or cause retry storms | Have clear retry policies, DLT, and error-handling workflows |

## 14. Processing semantics design checklist

Before deploying a consumer, verify:

- Is the required exactly-once scope defined: Kafka-to-Kafka or including databases/APIs?
- Is it decided whether event loss or duplicates are acceptable?
- Is `enable.auto.commit` configured to match the processing/commit order?
- If at-least-once, are side effects idempotent or deduplicated?
- Are event IDs stable across retries and replays?
- Are the inbox record and business update inside the same database transaction?
- Do offsets commit only across contiguously completed records?
- If using Kafka transactions, does the producer have a unique `transactional.id` and call `initTransactions()`?
- Are input offsets sent via `sendOffsetsToTransaction()` instead of committed independently?
- Do downstream consumers requiring transaction isolation use `read_committed`?
- Are fencing, aborts, transaction timeouts, and rebalances handled?
- Have crashes been tested at critical failure windows?
- Are metrics/logs available to trace event IDs, offsets, groups, and transactions?

## 15. Self-check questions

1. How do at-most-once and at-least-once differ in the order of side effects and offset commits?
2. Why can committing an offset before processing lose events?
3. Why can committing after a side effect cause the side effect to run twice?
4. Does the committed offset represent the last processed record or the next offset to read?
5. Why is `enable.auto.commit=true` unsuitable when strict control over processing completion timing is needed?
6. How does idempotency differ from exactly-once delivery?
7. Which field does an inbox table need a unique constraint on, and why must the business update share the same transaction?
8. In which scenarios does producer idempotence prevent duplicates, and in which scenarios does it not?
9. Which operations does a Kafka transaction combine to provide consume-transform-produce atomicity?
10. Why do downstream consumers need `isolation.level=read_committed`?
11. Why does a Kafka transaction not automatically turn a database update and offset commit into a single transaction?
12. Which failure window between a database and Kafka does the Outbox pattern address?
13. What condition must `transactional.id` satisfy when running multiple producer instances?
14. When is at-least-once combined with idempotency better suited than Kafka transactions?

## Conclusion

At-most-once commits offsets before side effects, avoiding duplicate processing at the cost of potentially skipping events. At-least-once executes side effects before committing, reducing the risk of event loss while requiring consumers to tolerate duplicates. Exactly-once in Kafka is built with transactions to atomically write outputs and input offsets, combined with `read_committed` downstream. When side effects reside in databases or external services, inbox/outbox, idempotency keys, or separate coordinated transactions are required. The right choice starts by defining the guarantee scope and the failure windows the business can tolerate.
