# `enable.auto.commit` and Scenarios Where Processing Can Be Lost or Duplicated

## Objectives

A Kafka consumer has two positions to distinguish: the current in-memory reading position and the offset committed to Kafka. The reading position advances when `poll()` returns records; the committed offset is the point from which the consumer will resume reading after a restart or rebalance. `enable.auto.commit` lets the Kafka client save the position periodically, but the broker does not know whether the application has finished business processing.

If commits advance ahead of completed work, the application can lose records upon restart. If processing finishes without committing, the application can reprocess records after a failure. This lesson helps you understand both failure windows accurately and choose the right commit approach.

After this lesson, you will be able to:

- Distinguish consumer position, committed offset, and the next offset to read.
- Explain `enable.auto.commit` and `auto.commit.interval.ms`.
- Identify scenarios causing lost processing and duplicate processing due to crashes, subsequent polls, or rebalances.
- Use `commitSync()`, `commitAsync()`, and per-partition offset commits at the right time.
- Choose at-most-once, at-least-once, or an appropriate exactly-once mechanism based on where results are stored.
- Design safe poll loops, rebalance handling, and Spring Kafka acknowledgements.

## 1. Consumer Position and Committed Offset

A Kafka consumer maintains two position concepts:

| Concept | Meaning | On Process Restart |
|---|---|---|
| Consumer position | Offset of the next record the consumer will return to the application; advances automatically when `poll()` returns records | Not restored solely from old memory |
| Committed offset | Next offset durably saved for the consumer group in Kafka | Consumer uses it as the starting point on startup or when receiving partitions after rebalance |

For example, the consumer has read a record at offset `40`. Its position may be `41`, meaning the next read starts from offset 41. If the committed offset is still `40`, a new consumer will read the record at offset 40 again. If the committed offset is `41`, the new consumer continues from the next record.

Kafka stores the next offset to read, not "the last processed offset." Therefore, if the application processes record offset `40` successfully, the offset to commit is `41`.

Offsets are not necessarily contiguous. Compacted topics, aborted transactions, or log operations can create gaps. When using explicit commit APIs, prefer `ConsumerRecords.nextOffsets()` or compute the exact next position per partition; do not assume every offset integer contains a record.

## 2. How Does `enable.auto.commit` Work?

`enable.auto.commit=true` allows the Kafka consumer to commit offsets automatically on a schedule. In Kafka 4.1:

- `enable.auto.commit` defaults to `true`.
- `auto.commit.interval.ms` defaults to `5000` ms (5 seconds).

The consumer manages the committed position periodically on its own. The application does not have to call `commitSync()` or `commitAsync()` to save offsets in this mode.

Explicitly writing the default configuration example:

```properties
enable.auto.commit=true
auto.commit.interval.ms=5000
```

Crucially, Kafka only knows that records were returned to the application and the consumer's position advanced. Kafka does not know whether the application has written to a database, called a REST API, sent an email, or completed an external side effect.

Kafka documentation notes that auto commit can provide at-least-once delivery if the application finishes processing all data returned from each `poll()` before calling `poll()` again or closing the consumer. If the application hands records off to asynchronous processing and keeps polling or closes while older work is incomplete, committed offsets can get ahead of processing results and lead to lost records.

### 2.1. Safe Poll Loop with Auto Commit

Auto commit can fit simple consumers that process synchronously, do not hand off records to other queues/threads, and always finish the whole batch before the next poll:

```java
Properties props = new Properties();
props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
props.put(ConsumerConfig.GROUP_ID_CONFIG, "order-audit");
props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, true);
props.put(ConsumerConfig.AUTO_COMMIT_INTERVAL_MS_CONFIG, 5_000);
props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class.getName());
props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class.getName());

try (KafkaConsumer<String, String> consumer = new KafkaConsumer<>(props)) {
    consumer.subscribe(List.of("commerce.orders.events.v1"));

    while (running) {
        ConsumerRecords<String, String> records =
                consumer.poll(Duration.ofMillis(500));

        // Process the entire batch synchronously before the next poll.
        for (ConsumerRecord<String, String> record : records) {
            processSynchronously(record);
        }
    }
}
```

This example is suitable only when `processSynchronously()` finishes side effects before the loop calls `poll()` again. If the method merely enqueues work to an executor and returns immediately, the safety condition no longer holds.

## 3. Lost Processing: Committed Offset Moves Ahead of Work

Lost processing occurs when an offset is committed before the application finishes side effects. The consumer restarts from the new offset and never receives the unfinished records again.

Example batch with record offsets `100`, `101`, `102`:

```text
poll() returns 100, 101, 102
        |
        v
Consumer position advances to 103
        |
        v
Application enqueues batch and calls next poll()
        |
        v
Auto commit saves offset 103
        |
        v
Application only finishes 100
        |
        X  Process crashes before processing 101 and 102
        |
        v
New consumer starts from 103
        |
        v
101 and 102 are never reprocessed
```

Common scenarios:

- The consumer polls a batch and pushes records into an executor, then continues polling the next batch.
- The consumer processes only part of a batch, encounters an error, and exits.
- A shutdown hook closes the consumer while background processing tasks are still running.
- The application marks a record complete before the database transaction actually commits.
- The consumer processes multiple partitions in parallel but commits the highest position while an earlier record in the same partition is still unfinished.

This is the primary risk when enabling auto commit in asynchronous processing pipelines. Increasing `auto.commit.interval.ms` changes commit frequency, but does not solve committing past unfinished work.

## 4. Duplicate Processing: Side Effects Complete Before Offset Commit

The opposite case happens when the application finishes processing a record successfully, but the process crashes before the offset is committed. A new consumer will read again from the old committed offset and may execute the side effect a second time.

Example:

```text
poll() returns record offset 200
        |
        v
Application successfully writes order to database
        |
        X  Process crashes before committing offset 201
        |
        v
New consumer reads offset 200 again
        |
        v
Order-write side effect may be executed a second time
```

This is normal at-least-once behavior. It does not mean Kafka sent the wrong record; the consumer intentionally re-reads because the previous execution was never confirmed by a committed offset.

The common solution is to make side effects idempotent:

- Attach a unique `eventId` to each event.
- Put a unique constraint on `eventId` or an inbox/deduplication table in the database.
- Update state using idempotent statements or check versions before writing.
- For external APIs, pass an idempotency key if the target service supports it.

You cannot eliminate the "side effect succeeded, commit not yet persisted" window simply by increasing the commit interval or retrying commits.

## 5. Three Common Delivery Semantics

| Approach | Commit Timing | On Crash Between Commit and Processing | On Crash After Processing Before Commit |
|---|---|---|---|
| At-most-once | Before processing | Record can be lost | Not applicable because already committed beforehand |
| At-least-once | After successful processing | Unprocessed record is still re-read | Processed record can be processed twice |
| Exactly-once | Results and progress saved atomically within an appropriate transaction | Results and offsets do not diverge within transaction scope | Results and offsets do not diverge within transaction scope |

### 5.1. At-Most-Once: Commit Before Processing

At-most-once prioritizes avoiding duplicate processing. The consumer commits offsets before executing side effects:

```java
ConsumerRecords<String, String> records =
        consumer.poll(Duration.ofMillis(500));

// Commit position before running business logic.
consumer.commitSync(records.nextOffsets());

for (ConsumerRecord<String, String> record : records) {
    process(record);
}
```

If the process crashes after committing but before processing a record, that record will be skipped when the consumer restarts. Choose this approach only when dropping data is acceptable, such as certain non-critical telemetry streams.

### 5.2. At-Least-Once: Process First, Commit After

This is the common choice for business processing. Disable auto commit, process all records in the batch, and then commit:

```java
Properties props = new Properties();
props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
props.put(ConsumerConfig.GROUP_ID_CONFIG, "order-processor");
props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, false);
props.put(ConsumerConfig.MAX_POLL_RECORDS_CONFIG, 100);
props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class.getName());
props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class.getName());

try (KafkaConsumer<String, String> consumer = new KafkaConsumer<>(props)) {
    consumer.subscribe(List.of("commerce.orders.events.v1"));

    while (running) {
        ConsumerRecords<String, String> records =
                consumer.poll(Duration.ofMillis(500));

        try {
            for (ConsumerRecord<String, String> record : records) {
                processIdempotently(record);
            }

            // Commit the next offsets after the entire batch succeeds.
            consumer.commitSync(records.nextOffsets());
        } catch (Exception processingError) {
            // Do not commit failed batch; on restart, unconfirmed records are re-read.
            throw processingError;
        }
    }
}
```

`records.nextOffsets()` returns the next offset per partition and can carry leader epoch metadata. This is safer than manually taking the max offset plus 1, especially when the log has non-contiguous offsets.

If `processIdempotently()` wrote to the database successfully but `commitSync()` fails or the process crashes right after, the batch may be read again. Therefore, side effects should have deduplication/idempotency.

### 5.3. Exactly-Once

Exactly-once depends on where the results are stored:

- **Kafka consume → Kafka produce:** use Kafka transactions, a transactional producer ID, and `sendOffsetsToTransaction()` to write output records and consumer offsets in the same transaction. Downstream consumers use `isolation.level=read_committed` to read only committed transactions.
- **Kafka consume → database:** write business results and offsets in the same database transaction if possible. Data and progress are then committed/rolled back atomically within a single database system.
- **Kafka consume → external API or system:** typically requires an idempotency key, inbox/outbox, or deduplication mechanism at the target system. Committing a Kafka offset alone cannot form an atomic transaction with an arbitrary HTTP API.

`enable.auto.commit=false` is a prerequisite for many offset-control models, but by itself does not provide exactly-once.

## 6. `commitSync()` and `commitAsync()`

When auto commit is disabled, the consumer can save offsets manually via two main APIs:

| API | Characteristics | When to Use |
|---|---|---|
| `commitSync()` | Waits for broker confirmation or throws error/timeout; easy to know commit completed before continuing | Need clear confirmation boundaries, e.g., after each batch or when partitions are revoked |
| `commitAsync()` | Sends commit asynchronously; errors are passed to callback if provided | Want to reduce blocking time on the normal path and accept monitoring errors via callback |

### 6.1. `commitSync()`

With no arguments, `commitSync()` commits the offsets returned by the most recent `poll()` for the corresponding partitions. An explicit map can be passed:

```java
consumer.commitSync(records.nextOffsets());
```

The call blocks until the commit succeeds, encounters an unrecoverable error, or times out. If commit fails, do not assume the offset was saved. With at-least-once, preserve processed business results and accept the possibility of re-reading records; ensure handlers are idempotent.

### 6.2. `commitAsync()`

Example of committing asynchronously after finishing a batch:

```java
consumer.commitAsync(records.nextOffsets(), (offsets, exception) -> {
    if (exception != null) {
        logger.warn("Offset commit failed: {}", offsets, exception);
        // Log metric/warning; do not blindly retry an old offset after newer commits.
        return;
    }

    logger.debug("Offsets committed: {}", offsets);
});
```

Calls to `commitAsync()` are sent in call order and callbacks are invoked in corresponding order. A subsequent `commitSync()` call waits for prior async commits to complete before returning; Kafka explicitly specifies callback completion before `commitSync()` finishes when using the consumer group protocol. However, if the application manually retries an old offset after a newer offset has already committed, it can roll progress backward. Therefore, do not blindly retry inside the callback; handle errors based on current state and use `commitSync()` at boundaries needing final confirmation.

### 6.3. Committing Per Partition

A single `poll()` can return records from multiple partitions. If processing per partition, the application can commit completed offsets separately for each partition:

```java
for (TopicPartition partition : records.partitions()) {
    List<ConsumerRecord<String, String>> partitionRecords =
            records.records(partition);

    for (ConsumerRecord<String, String> record : partitionRecords) {
        processIdempotently(record);
    }

    OffsetAndMetadata nextOffset = records.nextOffsets().get(partition);
    consumer.commitSync(Map.of(partition, nextOffset));
}
```

This snippet is correct only when records in each partition are processed in order and all records of that partition succeed before committing. If processing in parallel within the same partition, commit only up to the highest contiguously completed offset; do not commit past a record still in flight.

## 7. Rebalances and Committing Offsets

A consumer group rebalances when consumers join/leave the group, lose heartbeats, fail to call `poll()` on time, or topic subscriptions change. When partitions are revoked, the consumer should commit finished progress before yielding the partitions.

`ConsumerRebalanceListener` provides callbacks:

- `onPartitionsRevoked()`: partitions are about to be revoked; safely commit offsets for completed work and release related state.
- `onPartitionsAssigned()`: new partitions are assigned; initialize state or restore needed offsets.
- `onPartitionsLost()` (on supporting clients): partition ownership has already been lost; do not assume commits can still succeed.

Illustrative example with synchronous processing and committing offsets of revoked partitions:

```java
Map<TopicPartition, OffsetAndMetadata> completedOffsets = new HashMap<>();

consumer.subscribe(List.of("commerce.orders.events.v1"),
        new ConsumerRebalanceListener() {
            @Override
            public void onPartitionsRevoked(Collection<TopicPartition> partitions) {
                Map<TopicPartition, OffsetAndMetadata> offsetsToCommit =
                        new HashMap<>();

                for (TopicPartition partition : partitions) {
                    OffsetAndMetadata offset = completedOffsets.get(partition);
                    if (offset != null) {
                        offsetsToCommit.put(partition, offset);
                    }
                }

                if (!offsetsToCommit.isEmpty()) {
                    consumer.commitSync(offsetsToCommit);
                }
            }

            @Override
            public void onPartitionsAssigned(Collection<TopicPartition> partitions) {
                // Restore per-partition state if the application holds local state.
            }

            @Override
            public void onPartitionsLost(Collection<TopicPartition> partitions) {
                // Ownership lost: stop unfinished work and do not blindly commit.
            }
        });
```

In the poll loop, after successfully processing all records of the batch, update `completedOffsets` using `records.nextOffsets()` for the corresponding partitions. Do not update the map before side effects complete. This is an illustrative skeleton; real applications must synchronize the map with processing logic and hold only contiguously completed offsets.

If committing in `onPartitionsRevoked()` fails, the new owner of the partition may re-read some already processed records. This is an at-least-once duplicate; idempotency prevents repeated side effects.

## 8. `max.poll.interval.ms` and Long Processing

The consumer must continue calling `poll()` to maintain progress and participate in group coordination. In Kafka 4.1, some important defaults are:

| Configuration | Default | Meaning |
|---|---:|---|
| `max.poll.interval.ms` | 300,000 ms (5 minutes) | Maximum time between two `poll()` calls before the consumer is considered not making progress and the group may rebalance |
| `max.poll.records` | 500 | Maximum number of records returned in a single `poll()` |
| `enable.auto.commit` | `true` | Enables automatic offset commits |
| `auto.commit.interval.ms` | 5,000 ms | Auto-commit interval when auto commit is enabled |

If processing a batch takes longer than `max.poll.interval.ms`, the consumer may be removed from the group and partitions assigned to another member. A subsequent `commitSync()` may then fail because the consumer no longer owns the partition.

Ways to handle this:

- Reduce `max.poll.records` to bound the number of records processed per poll.
- Increase `max.poll.interval.ms` if long processing time is predictable and bounded.
- If processing asynchronously, disable auto commit, track completed offsets, pause partitions when enough work is in flight, and commit only contiguously finished offsets.
- Keep all `KafkaConsumer` API calls on a single consumer-owning thread; `KafkaConsumer` is not thread-safe.

Do not solve poll timeouts by increasing `max.poll.interval.ms` indefinitely. Doing so slows down the group's detection of genuinely dead consumers.

## 9. Processing Asynchronously Without Committing Ahead of Progress

If a consumer dispatches records to a worker pool, track progress per partition. Suppose partition 0 receives offsets 10, 11, and 12; workers finish 10 and 12 while 11 is still running. The safe offset to commit is still only 11 (the offset immediately after record 10), not 13.

```text
Partition 0:  offset 10      offset 11      offset 12
              completed     processing    completed

Safe to commit: 11
Must not commit: 13
```

The design typically requires:

1. Consumer thread polls records and hands work off to the worker pool.
2. Track the count of in-flight tasks per partition.
3. Mark an offset complete only after the side effect has committed successfully.
4. Maintain a watermark representing the next offset after the highest contiguously completed record.
5. Call `consumer.pause(partitions)` when the worker pool is full or a partition has too many in-flight records.
6. Continue calling `poll()` periodically to maintain group membership; call `resume()` when worker pool space frees up.
7. Commit the watermark from the consumer thread; do not call `KafkaConsumer.commit*()` concurrently from worker threads.
8. On rebalance, stop accepting new work for revoked partitions, wait/cancel work per policy, and commit the contiguously completed portion.

If completion order within a partition cannot be guaranteed, consider sequential processing per partition or using a dedicated queue per partition. Never commit the offset of a later completed record while an earlier record is still running.

## 10. `auto.offset.reset` Is Not Auto Commit

The two configurations serve different purposes:

| Configuration | Function |
|---|---|
| `enable.auto.commit` | Determines whether the consumer periodically saves committed offsets automatically or the application commits manually |
| `auto.offset.reset` | Determines where to start when the group has no committed offset or the current offset no longer exists on the broker |

Common `auto.offset.reset` options:

- `earliest`: start from the earliest retained offset.
- `latest`: start from the current end of the log.
- `none`: throw an error if no valid committed offset is found.
- `by_duration:...`: choose a position by time duration in supported versions.

Changing `auto.offset.reset` does not fix auto commit having advanced ahead of side effects. It applies only when no suitable offset exists to resume from. Choosing `latest` can skip historical data when a new group starts or new partitions are added; choosing `earliest` can cause the application to read a large volume of data.

## 11. Spring Kafka and Acknowledgement Modes

When using a Spring Kafka listener container, the container manages the poll loop and offset commits per `AckMode`. Normally, let the container manage commits and disable the Kafka client's auto commit:

```yaml
spring:
  kafka:
    consumer:
      enable-auto-commit: false
    listener:
      ack-mode: batch
```

Common acknowledgement modes:

| AckMode | When the Container Commits |
|---|---|
| `RECORD` | After the listener finishes processing each record |
| `BATCH` | After the listener finishes processing all records in the poll batch |
| `MANUAL` | Application calls `acknowledge`; container commits at batch boundaries |
| `MANUAL_IMMEDIATE` | Commits immediately when `acknowledge` is called on the consumer thread; if called from another thread, behavior is coordinated by the container |

Exact names and configuration details depend on the Spring Kafka version. Do not mix container-managed acknowledgements with calling `consumer.commitSync()` directly in a listener unless configured properly for manual mode. For asynchronous processing, use the async acknowledgement mechanism supported by your Spring Kafka version and ensure the container does not commit before tasks complete.

## 12. Choosing a Strategy by Workload Type

| Use Case | Recommendation |
|---|---|
| Non-critical logs/metrics where dropping a few records is acceptable | Auto commit may be used if each poll batch is processed completely synchronously |
| Updating a database or order state | Disable auto commit, commitSync/acknowledge after processing; idempotent side effects |
| Sending emails or calling external APIs | Disable auto commit, use idempotency keys at the target system; controlled retry handling |
| Consume then produce to Kafka | Use transactions and `sendOffsetsToTransaction()` if exactly-once within Kafka is needed |
| Parallel processing of many records | Disable auto commit, manage contiguous watermarks per partition and commit from consumer thread |
| Each record takes several minutes to process | Limit batch size, tune poll interval or pause/resume and separate workers with offset management |

## 13. Common Mistakes

| Symptom | Common Cause | Resolution |
|---|---|---|
| Record was polled but not processed after restart | Auto commit saved position before worker finished | Disable auto commit; commit offsets after side effects or after worker completion |
| Duplicate rows in database | Side effect succeeded but offset was not committed | Use event IDs, unique constraints, or inbox/dedup |
| `CommitFailedException` | Consumer is no longer a valid member or partition was revoked | Check poll interval, rebalances, and partition ownership; accept at-least-once replay |
| Committed offset jumped past an in-flight record | Committed poll position instead of contiguously completed offsets | Track completion watermark per partition |
| Consumer rebalances continuously | Long processing, missed polls, or heartbeat/network issues | Reduce `max.poll.records`, tune `max.poll.interval.ms`, inspect processing and network |
| `auto.offset.reset=latest` misses initial data | Group had no offset and consumer started at end of log | Choose `earliest` or seed offsets explicitly per business needs |
| `commitAsync` fails silently | No callback or errors ignored | Attach callback, metrics, and use `commitSync` at confirmation boundaries |

## 14. Practice Exercises and Self-Check

### Practice A — Observing Lost Processing with Auto Commit

1. Create topic `consumer-commit-lab` and send at least 20 records with increasing IDs.
2. Create consumer group `commit-lab-auto`, enable `enable.auto.commit=true`, and set `auto.commit.interval.ms=1000`.
3. Poll a batch, submit records to a slow executor, then continue polling the next batch.
4. Stop the process while some records are still processing.
5. Start a consumer in the same group and observe the committed offset.
6. Compare records polled, records successfully processed, and records that were never reprocessed.

### Practice B — Observing Duplicates with Manual Commit

1. Create a new consumer group and set `enable.auto.commit=false`.
2. Poll a batch and write each record to a database.
3. Stop the process after the database write succeeds but before `commitSync()`.
4. Restart the consumer and observe the record being read again.
5. Add a unique constraint on `eventId` or an inbox table to turn reprocessing into a safe no-op.

Run process-termination experiments only on a lab cluster and a database dedicated to this lesson.

### Self-Check Questions

1. How does consumer position differ from committed offset?
2. Why must an offset commit save the next offset rather than the offset of the just-processed record?
3. What are the default values of `enable.auto.commit` and `auto.commit.interval.ms` in Kafka 4.1?
4. Under what condition can auto commit provide at-least-once in a synchronous poll loop?
5. Why can asynchronous processing followed by continued polling lose records?
6. Why can manual commits after side effects still create duplicates?
7. When is at-most-once chosen and what is its risk?
8. How do `commitSync()` and `commitAsync()` differ?
9. Why must offset 13 not be committed if offset 11 is still processing?
10. How does `max.poll.interval.ms` affect rebalances and commits?
11. How does `auto.offset.reset` differ in purpose from `enable.auto.commit`?
12. What is required to achieve exactly-once when results reside in a database or another Kafka topic?

## Conclusion

`enable.auto.commit` saves consumer position periodically, without tracking whether business processing has completed. If the application polls again or closes the consumer while work from the previous batch is still unfinished, offsets can move ahead and lose processing. If side effects succeed before committing, records may be read again. For critical business logic, usually disable auto commit, commit after processing, design idempotent side effects, and manage offsets per partition. Exactly-once requires an atomic transaction encompassing both results and progress within systems that support it.

## References

- [Apache Kafka 4.1 — KafkaConsumer API: offsets, automatic commit and manual commit](https://kafka.apache.org/41/javadoc/org/apache/kafka/clients/consumer/KafkaConsumer.html)
- [Apache Kafka 4.1 — Consumer configuration](https://kafka.apache.org/41/configuration/consumer-configs/)
- [Apache Kafka 4.1 — Design: Message delivery semantics](https://kafka.apache.org/41/design/design/#message-delivery-semantics)
- [Spring for Apache Kafka — Message Listener Container and AckMode](https://docs.spring.io/spring-kafka/reference/kafka/receiving-messages/message-listener-container.html)
