# Committing Offsets per Partition and the Next-Offset Rule

A Kafka consumer reads data per partition. Each partition has its own offset sequence, so consumer group progress is also stored separately for each topic-partition pair. When committing, the application must record **the next offset to read**, only after records preceding that position have been processed successfully.

Understanding this rule prevents two critical mistakes: committing too early and losing records when the consumer restarts, or committing too late and causing already processed records to be read repeatedly. This lesson covers per-partition commits, using **ConsumerRecords.nextOffsets()**, choosing between **commitSync()**/**commitAsync()**, rebalance handling, and Spring Kafka configuration.

## 1. Offsets and the Consumer's Reading Position

An offset is a record's position within a single partition. It is not a topic-wide global sequence number and cannot be compared directly across two different partitions.

For example, topic **orders** has three partitions:

| Partition | Offsets in Partition | Consumer Reading |
|---|---|---|
| `orders-0` | 0, 1, 2, 3, ... | Independent position |
| `orders-1` | 0, 1, 2, 3, ... | Independent position |
| `orders-2` | 0, 1, 2, 3, ... | Independent position |

A consumer group might be reading **orders-0** up to offset 120, **orders-1** up to offset 87, and **orders-2** up to offset 305. These three values do not need to match because each partition has its own write and processing rate.

Kafka has two important position concepts:

- **Consumer position:** the next position that **poll()** will return. Position advances automatically when the consumer receives records from **poll()**.
- **Committed position:** the position durably persisted for the consumer group. When a consumer fails or restarts, it uses this position to resume.

Position may have already advanced in memory while the application is still processing records. Therefore, receiving records from **poll()** does not mean those records have been successfully processed or committed.

## 2. Committing an Offset Commits the Next Position to Read

This is the most important rule:

> The committed offset must be the offset of the next record the application needs to read.

Suppose a partition has consecutive records:

| Record | Offset | Processing Status |
|---|---:|---|
| A | 10 | Succeeded |
| B | 11 | Succeeded |
| C | 12 | Succeeded |

After processing all three records, the consumer commits **13**. If it commits 12, the next startup will read record C again.

This can be represented as:

~~~text
Read and process:  10 -> 11 -> 12
                                  |
                                  v
Commit:                            13
                                  |
                                  v
Next read starts at 13
~~~

Do not commit the last processed offset. Commit the next position.

### 2.1. Offsets Are Not Necessarily Consecutive

Do not assume that two consecutive records received by a consumer always have offsets differing by exactly 1. Kafka can have offset gaps due to:

- Topics using log compaction where older records were removed.
- Consumers using **isolation.level=read_committed**, skipping records from aborted transactions.
- Transaction markers and certain control records not returned as business records.
- Log segments deleted by retention or offset ranges with no remaining records.

For example, a consumer receives records at offsets 20 and 23. Offsets 21 and 22 may have no records visible to the application. After processing record 23, the next position may be 24.

Do not always compute the commit offset by taking the last offset plus 1. With the Kafka Java client, once all data returned by a **poll()** call has been processed, use **ConsumerRecords.nextOffsets()** to obtain the exact next position for each partition.

### 2.2. Offsets Are Stored by Consumer Group and Partition

Kafka stores consumption progress by:

- **group.id:** consumer group identifier.
- Topic and partition: the data stream the group is reading.
- Offset: the next position to read.
- Leader epoch if available: leader generation metadata associated with the read position.

A group's committed offsets are stored in the internal **__consumer_offsets** topic and managed through the group coordinator. Two different consumer groups reading the same topic maintain independent progress.

A partition is assigned to only one consumer within the same consumer group at a time under group assignment. However, a topic can be read independently by multiple groups.

## 3. Why Commit Separately per Partition?

A single **poll()** call can return records from multiple partitions. Partitions have different processing speeds; one partition may finish in a few milliseconds, while another needs slower database or external service calls.

For example, one poll returns:

| Partition | Received Records | Processing Progress |
|---|---|---|
| `orders-0` | 10, 11, 12 | Processed all three |
| `orders-1` | 40, 41 | Processed record 40, record 41 failed |
| `orders-2` | 7, 8, 9 | Processed all three |

You can commit:

- **orders-0** at the next position after record 12.
- **orders-2** at the next position after record 9.
- Do not commit past record 41 of **orders-1**.

If you commit the poll positions of all three partitions, the consumer may skip record 41 upon restart. Therefore, track completion positions separately for each partition.

### 3.1. Commit Map

Kafka Java Consumer accepts a map of **TopicPartition** to **OffsetAndMetadata**:

~~~java
Map<TopicPartition, OffsetAndMetadata> offsets = new HashMap<>();

offsets.put(
    new TopicPartition("orders", 0),
    new OffsetAndMetadata(13)
);

offsets.put(
    new TopicPartition("orders", 2),
    new OffsetAndMetadata(10)
);

consumer.commitSync(offsets);
~~~

In the example, the group commits partition 0 progress to position 13 and partition 2 progress to position 10. Partition 1 is absent from the map, so its committed offset is not modified by this call.

In real code, preserve leader epoch inside **OffsetAndMetadata** whenever possible. **ConsumerRecords.nextOffsets()** provides both the next offset and the corresponding metadata to commit.

## 4. Auto Commit and Manual Commit

Kafka Java Consumer supports two ways of managing offsets.

### 4.1. Auto Commit

When **enable.auto.commit=true**, the Kafka client commits positions automatically on the **auto.commit.interval.ms** schedule.

Kafka 4.4 defaults:

| Configuration | Default | Meaning |
|---|---:|---|
| **enable.auto.commit** | true | Enables automatic commit |
| **auto.commit.interval.ms** | 5,000 ms | Offset commit interval |

Auto commit fits simple consumers that process fast and do not need to tie commits tightly to the outcome of each business operation.

Risk arises when the application receives a batch from **poll()** and calls **poll()** again or closes the consumer before finishing all of it. Position may have moved further than completed work; committed offsets can overtake unprocessed records, leading to lost business data.

If using auto commit, the application must finish processing all records returned by one **poll()** before the next **poll()** and before closing the consumer. For processing involving database calls, HTTP requests, or multi-step logic that can fail, manual commit is usually easier to control.

### 4.2. Manual Commit

When **enable.auto.commit=false**, the application decides when to commit.

Example configuration:

~~~properties
enable.auto.commit=false
group.id=orders-processor
~~~

Typical workflow:

1. Call **poll()** to receive records.
2. Process records and persist business outcomes.
3. Only upon success, update the partition's completed position.
4. Commit the corresponding offsets.
5. If processing fails, do not commit past the failed record.

Manual commit helps control delivery semantics:

- **At-least-once:** process first, commit after. If the application fails after writing results but before committing, the record may be read again. Duplicates must be handled safely.
- **At-most-once:** commit before processing. If the application fails after committing but before finishing business logic, the record may be lost from the group's processing stream.
- **Exactly-once:** requires an appropriate transactional mechanism. Simply committing a Kafka offset after a database write does not create exactly-once for the database.

## 5. Using `ConsumerRecords.nextOffsets()` in Kafka 4.4

**ConsumerRecords.nextOffsets()** returns a **TopicPartition -> OffsetAndMetadata** map for partitions whose positions advanced during that **poll()**.

This map provides two benefits:

- The offset is the next position the consumer will read, already accounting for offset gaps.
- **OffsetAndMetadata** can carry leader epoch so Kafka can detect log truncation in certain leadership-change scenarios.

If the application has successfully processed all records returned from a poll, it can commit this map directly:

~~~java
ConsumerRecords<String, String> records =
        consumer.poll(Duration.ofMillis(500));

for (ConsumerRecord<String, String> record : records) {
    process(record);
}

Map<TopicPartition, OffsetAndMetadata> nextOffsets =
        records.nextOffsets();

if (!nextOffsets.isEmpty()) {
    consumer.commitSync(nextOffsets);
}
~~~

This is clean when the entire batch succeeds. If **process(record)** throws an error, execution does not reach the commit; the consumer will resume from its previously committed position upon restart or receiving a new assignment.

Do not use **records.nextOffsets()** to commit the whole poll if the application only processed part of the batch. That map describes the positions traversed by the consumer during the poll, not which business work has actually completed.

### 5.1. Committing After Processing Each Partition

If you want a finished partition to be committed right away while another partition is still processing, you can commit each entry in the map individually:

~~~java
for (Map.Entry<TopicPartition, OffsetAndMetadata> entry
        : records.nextOffsets().entrySet()) {

    TopicPartition partition = entry.getKey();

    for (ConsumerRecord<String, String> record
            : records.records(partition)) {
        process(record);
    }

    OffsetAndMetadata nextOffset = entry.getValue();

    consumer.commitSync(
        Collections.singletonMap(partition, nextOffset)
    );
}
~~~

With this approach:

- A partition is committed only after all its records in the batch succeed.
- If partition 0 commits and then partition 1 fails, partition 0 retains its new progress.
- The failed partition is not committed past unprocessed records.
- If the consumer restarts, the uncommitted partition is read again from its old committed offset.

This aligns per-partition commits with each partition's independent processing progress.

## 6. Commit Once or Commit per Partition?

| Commit Approach | Timing | Advantages | Trade-offs |
|---|---|---|---|
| Commit one map after the whole poll | All records in the batch are done | Fewer commit requests, simple logic | One slow partition delays commits for other partitions |
| Commit per partition | As soon as a partition finishes, commit it | Reduces reprocessing on already completed partitions | Can generate more commit requests |
| Commit after each record | After each successful record | Smallest reprocessing window | Higher commit overhead, requires exact next offset tracking |
| Auto commit | Periodic | Simple, less code | Hard to tie commits to business processing outcomes |

There is no single strategy for every application. If processing is fast and batches are uniform, committing one map after each batch is usually sufficient. If partitions vary widely in processing latency, per-partition commits reduce replaying completed data.

## 7. `commitSync` and `commitAsync`

The two primary APIs for manual commits are **commitSync()** and **commitAsync()**.

### 7.1. `commitSync`

**commitSync()** sends the commit request and waits for the result.

~~~java
consumer.commitSync(records.nextOffsets());
~~~

Characteristics:

- Proceeds only after the commit succeeds or fails/times out.
- Easy to know when the broker confirmed the checkpoint.
- Can slow down the **poll()** loop if commit latency is high.
- Fits critical checkpoints, committing before leaving partitions, or finishing batch processing.

An explicit timeout can be passed:

~~~java
consumer.commitSync(
    records.nextOffsets(),
    Duration.ofSeconds(10)
);
~~~

If the group has rebalanced and the consumer no longer owns the partition, the commit may fail with **CommitFailedException**. If a rebalance is in progress, the client may need to finish rebalancing via **poll()** before reconsidering commits with the new assignment and positions.

### 7.2. `commitAsync`

**commitAsync()** sends the commit request without waiting for the result:

~~~java
consumer.commitAsync(
    records.nextOffsets(),
    (offsets, exception) -> {
        if (exception != null) {
            System.err.println(
                "Offset commit failed: " + exception.getMessage()
            );
        }
    }
);
~~~

Characteristics:

- Does not block the processing thread waiting for broker confirmation.
- Can improve throughput when committing frequently.
- Commit errors must be logged via the callback.
- The application must not consider a commit successful just because the async call returned.

Calls to **commitAsync** are sent in call order. However, do not manually retry an old offset inside the callback after newer commits have already been sent: the old commit could overwrite newer progress if the application re-queues it afterward. Design monotonically increasing checkpoints and consider **commitSync()** at boundaries needing definite confirmation.

### 7.3. Which API to Choose?

- Use **commitSync()** when needing checkpoint confirmation before handing off partitions or finishing a critical batch.
- Use **commitAsync()** in high-throughput loops when you have an error-monitoring callback and a clear checkpointing strategy.
- You can use async in normal loops and sync on shutdown/rebalance, while ensuring you never commit an offset older than already completed positions.

## 8. Handling Errors and Ensuring Offsets Never Overtake Unfinished Records

Suppose partition **orders-0** has records:

| Offset | Processing Result |
|---:|---|
| 100 | Succeeded |
| 101 | Succeeded |
| 102 | Failed |
| 103 | Succeeded |

You must not commit a position past 103 while record 102 remains unprocessed. If you commit past 102, a restarted consumer will resume after that record and will not automatically re-read the failed record.

Handling options:

1. **In-place retry:** retry the failed record with a bounded count and backoff. Do not commit past that record yet.
2. **Retry topic:** publish the record to a retry topic with attempt count and retry timestamp metadata. Ensure the original record is not committed before the retry handoff is confirmed.
3. **Dead Letter Topic (DLT/DLQ):** once retries are exhausted, write the failed record and exception details to the DLQ before allowing partition progress to advance past it.
4. **Pause partition or stop consumer:** used when errors could corrupt business state or require manual intervention.

If publishing to the DLQ succeeds but committing the source offset fails, the record may be sent to the DLQ again after consumer restart. Use **eventId** for deduplication. If Kafka-to-Kafka transactionality is required, send the DLQ record and source offset in the same Kafka transaction.

### 8.1. Committing by Contiguous Completed Prefix

During parallel processing, records may finish out of arrival order:

| Record | Offset | Worker Status |
|---|---:|---|
| A | 200 | Completed |
| B | 201 | Processing |
| C | 202 | Completed |

Even though C is done, you still cannot commit past 202 because B has not finished. The consumer may commit only past the **contiguous prefix** of records that succeeded in partition order.

Once B finishes, A, B, and C are all complete; only then can the consumer advance its checkpoint to the position after C.

With offset gaps, track the order of records received by the consumer rather than assuming every integer offset exists. If the first unfinished record has offset 201, the commit position must stop at 201 even if offset 200 is done.

When committing a partial batch, the offset to record is the offset of the first unprocessed record. The leader epoch in `OffsetAndMetadata` should come from the last successfully processed record:

~~~java
ConsumerRecord<String, String> lastFinished = ...;
ConsumerRecord<String, String> firstUnprocessed = ...;

OffsetAndMetadata checkpoint = new OffsetAndMetadata(
    firstUnprocessed.offset(),
    lastFinished.leaderEpoch(),
    ""
);

consumer.commitSync(Map.of(partition, checkpoint));
~~~

If no record in the partition has succeeded yet, keep the previous committed offset unchanged. In production code, store `lastFinished` per partition and update it only when business work has genuinely completed.

## 9. Rebalances and Committing Offsets at the Right Time

A consumer group can rebalance when:

- A new consumer joins the group.
- A consumer stops or loses heartbeats.
- A consumer exceeds **max.poll.interval.ms**.
- Partitions are added to a topic or subscriptions change.
- The group undergoes an assignment change.

When partitions are revoked from a consumer, the application must handle in-flight work and commit progress safely before yielding the partitions.

### 9.1. `ConsumerRebalanceListener`

A listener can be registered during `subscribe`:

~~~java
consumer.subscribe(
    Collections.singletonList("orders"),
    new ConsumerRebalanceListener() {
        @Override
        public void onPartitionsRevoked(
                Collection<TopicPartition> partitions) {
            // Finish/flush processed work.
            // Commit safe checkpoints for partitions about to be revoked.
        }

        @Override
        public void onPartitionsAssigned(
                Collection<TopicPartition> partitions) {
            // Initialize state for newly assigned partitions.
        }
    }
);
~~~

Inside **onPartitionsRevoked()**:

- Stop accepting new work for partitions about to be revoked.
- Wait for workers to finish work that can be safely completed.
- Commit offsets of the contiguously completed prefix.
- Clear partition-bound state or caches if needed.

Inside **onPartitionsAssigned()**:

- Restore corresponding local state.
- Read committed offsets if inspection is needed.
- Begin processing from the positions assigned by the group coordinator.

If ownership of a partition has already been lost, do not attempt to commit offsets for it. Committing may fail because the consumer is no longer the member authorized to commit for that partition.

### 9.2. `max.poll.interval.ms` and `max.poll.records`

Kafka 4.4 defaults:

| Configuration | Default | Role |
|---|---:|---|
| **max.poll.interval.ms** | 300,000 ms (5 minutes) | Maximum time between two **poll()** calls when using group management |
| **max.poll.records** | 500 | Maximum number of records returned in a single **poll()** |

If batch processing takes longer than **max.poll.interval.ms**, the consumer may be considered not making progress and its partitions rebalanced to other members. Commits may then fail because assignments changed.

You can lower **max.poll.records**, optimize processing, or intentionally increase the interval. For workloads with unpredictable processing times, separate the poll thread and worker threads, use **pause()**/**resume()** per partition, and commit only the completed prefix. **KafkaConsumer** is not thread-safe; only the consumer-owning thread may call APIs such as **poll**, **commit**, **pause**, **resume**, and **seek**.

## 10. Parallel Processing Without Committing Ahead of Progress

A common pattern is having the consumer thread read records and dispatch them to a worker pool. This can increase throughput, but offsets must be managed per partition.

Recommended flow:

~~~mermaid
flowchart TD
    A["Consumer thread: poll()"] --> B["Group records by TopicPartition"]
    B --> C["Enqueue into per-partition queue"]
    C --> D["Worker processes record"]
    D --> E{"Processing succeeded?"}
    E -->|Yes| F["Mark record completed"]
    E -->|No| G["Retry / DLQ / hold checkpoint"]
    F --> H["Find contiguous completed prefix"]
    H --> I["Update partition next offset"]
    I --> J["Consumer thread commits offset"]
    G --> K["Do not commit past failed record"]
~~~

Principles:

- Preserve processing order within the same partition if business logic requires ordering.
- Each partition has its own queue or completion state.
- Track received, in-flight, and completed records.
- Commit only the position after the last record in the contiguous completed prefix.
- When a queue is full, pause the corresponding partition to prevent memory growth.
- Keep calling **poll()** periodically to keep the consumer in the group.
- Workers must not call **KafkaConsumer.commitSync()** or **poll()** directly.

If parallel processing within a single partition is not required, one sequential worker per partition is usually simpler and makes offset commits easy to control.

## 11. Spring Kafka: `AckMode` and `Acknowledgment`

Spring Kafka uses Kafka Consumer under the hood while providing listener containers to manage polling, commits, and rebalances.

When **enable.auto.commit=false**, the container supports these **AckMode** options:

| AckMode | When Committed |
|---|---|
| **RECORD** | After the listener finishes processing each individual record |
| **BATCH** | After all records in the poll batch are processed |
| **TIME** | When the configured time elapses and the batch is finished |
| **COUNT** | When the configured record count is reached and the batch is finished |
| **COUNT_TIME** | When either the time or count condition is met |
| **MANUAL** | Listener calls **acknowledge()**; container applies semantics similar to BATCH |
| **MANUAL_IMMEDIATE** | Commits immediately when listener calls **acknowledge()** on the consumer thread |

Spring Kafka defaults to **AckMode.BATCH**. Since Spring Kafka 2.3, the framework disables **enable.auto.commit** by default if the application does not configure it explicitly, letting the container manage commits itself.

### 11.1. `MANUAL_IMMEDIATE` Example

Container configuration:

~~~java
@Bean
ConcurrentKafkaListenerContainerFactory<String, String>
kafkaListenerContainerFactory(
        ConsumerFactory<String, String> consumerFactory) {

    var factory =
            new ConcurrentKafkaListenerContainerFactory<String, String>();

    factory.setConsumerFactory(consumerFactory);
    factory.getContainerProperties()
            .setAckMode(ContainerProperties.AckMode.MANUAL_IMMEDIATE);

    return factory;
}
~~~

Listener:

~~~java
@KafkaListener(
    topics = "orders",
    groupId = "orders-projection",
    containerFactory = "kafkaListenerContainerFactory"
)
public void consume(
        ConsumerRecord<String, String> record,
        Acknowledgment acknowledgment) {

    processAndPersist(record);
    acknowledgment.acknowledge();
}
~~~

In the example, the listener calls `acknowledge` only after **processAndPersist()** finishes. If processing throws an exception, `acknowledge` is not called and the error handler/container decides retries or recovery per configuration.

Do not simultaneously call manual **consumer.commitSync()** from inside a listener container. The container already manages the consumer and offsets; pick one consistent commit mechanism.

### 11.2. Differences Between `MANUAL` and `MANUAL_IMMEDIATE`

**MANUAL** records acknowledgments from the listener and commits later using batch semantics. **MANUAL_IMMEDIATE** attempts to commit immediately when **acknowledge()** is called on the consumer thread.

If `acknowledge` is called from another thread, immediate behavior is no longer identical to calling on the listener thread. With asynchronous processing, understand out-of-order commit mechanisms and container limitations before deploying; never acknowledge a record after finishing if a preceding record in the same partition is still unfinished.

## 12. Offsets and Transactions

Kafka can combine publishing output records and committing input offsets within a single Kafka transaction. This is how consume-transform-produce pipelines achieve exactly-once semantics within Kafka's scope.

High-level flow:

1. Consumer reads input records.
2. Application processes and produces output records.
3. Producer starts a transaction.
4. Output records are sent to Kafka.
5. Input offsets are sent into the transaction using **sendOffsetsToTransaction** or listener container transactions.
6. When the transaction commits, both outputs and offsets are recognized together.
7. If the transaction aborts, the consumer can read the inputs again.

Downstream consumers must configure **isolation.level=read_committed** to receive only committed transaction outputs.

If processing results reside in a database outside Kafka, Kafka transactions do not automatically encompass database transactions. You can persist results and offsets in the same database transaction, or use inbox/outbox and deduplication to control replay.

## 13. `auto.offset.reset` Is Not an Offset Commit

**auto.offset.reset** is used only when the group has no valid committed offset or the committed offset no longer exists in the log, such as when data has been removed by retention.

Common options in Kafka 4.4:

- **earliest:** start from the earliest existing offset.
- **latest:** start from the current end of the log.
- **by_duration:<duration>:** start from the position corresponding to a duration prior to the current time.
- **none:** throw an error if no valid committed offset is found.

If the group already has a valid committed offset, the consumer resumes from that offset; **auto.offset.reset** does not rewind the consumer to the beginning of the topic on every restart.

When increasing partition counts while using **latest**, watch the window before the consumer discovers the new partition. Records written to the new partition during that window can be skipped if its initial position resets to log end. Choose a reset policy aligned with zero-data-loss requirements.

## 14. Inspecting Committed Offsets and Consumer Lag

Use this command to view group progress:

~~~bash
bin/kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --group orders-projection \
  --describe
~~~

Commonly observed columns:

| Column | Meaning |
|---|---|
| **TOPIC** | Topic the consumer group is reading |
| **PARTITION** | Specific partition |
| **CURRENT-OFFSET** | Committed offset, i.e., next position to read |
| **LOG-END-OFFSET** | Current end position of the log |
| **LAG** | Difference between log end and committed position |

Example:

| Topic | Partition | CURRENT-OFFSET | LOG-END-OFFSET | LAG |
|---|---|---:|---:|---:|
| orders | 0 | 120 | 130 | 10 |
| orders | 1 | 85 | 100 | 15 |
| orders | 2 | 310 | 312 | 2 |

Lag is a useful metric, but it does not fully reflect processing time. Combine it with consumption rate, write rate, record processing duration, and commit latency.

### 14.1. Metrics to Monitor

- Consumer lag per partition.
- Successful and failed record counts.
- Processing latency p50, p95, p99.
- Commit latency and commit error rate.
- Rebalance count and rebalance completion duration.
- Retry counts and records sent to DLQ.
- Gap between consumer position and committed position.
- Active worker count and pending records per partition.

If lag grows continuously, determine whether the consumer lacks throughput, record processing is too slow, commits are slow, partition distribution is skewed, or brokers have issues.

## 15. Common Offset Commit Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Records lost after consumer restart | Committed before processing finished or auto commit moved ahead | Disable auto commit and commit after successful processing |
| Records processed repeatedly | Application failed after processing but before committing | Design idempotent handlers and use event IDs |
| Consumer repeatedly re-reads a batch | Commit failed or offset map was not updated | Check callbacks, **commitSync()** exceptions, and group assignment |
| **CommitFailedException** | Consumer lost partition ownership after rebalance | Complete poll/rebalance and commit only currently assigned partitions |
| Offset jumped past a failed record | Committed poll position instead of completed prefix | Track progress separately per partition |
| Consumer lag grows despite fast processing | Slow commits, continuous rebalances, or one congested partition | Check commit latency, poll interval, assignments, and per-partition lag |
| Parallel processing scrambles order | Workers finish out of record arrival order | Use sequential queues per partition and contiguous completion |
| Spring listener commits too early | Ack called before business logic finished | Acknowledge only after processing and saving results successfully |

## 16. Lab: Committing Offsets Separately per Partition

Goal: create a topic with three partitions, process records per partition, and observe committed offsets changing independently.

### Step 1: Create the Topic

~~~bash
bin/kafka-topics.sh --create \
  --bootstrap-server localhost:9092 \
  --topic orders \
  --partitions 3 \
  --replication-factor 1
~~~

### Step 2: Run a Consumer with Manual Commit

Consumer configuration:

~~~java
Properties props = new Properties();
props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
props.put(ConsumerConfig.GROUP_ID_CONFIG, "orders-lab");
props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, false);
props.put(
    ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
    StringDeserializer.class.getName()
);
props.put(
    ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
    StringDeserializer.class.getName()
);
~~~

After each **poll()**, group records by partition. Once a partition finishes processing, commit the **OffsetAndMetadata** retrieved from **records.nextOffsets()** for that partition.

### Step 3: Send Data to Multiple Partitions

Use a producer to send records with various keys so data is distributed across partitions. Record partition and offset values from producer callbacks.

### Step 4: Observe Progress

Run:

~~~bash
bin/kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --group orders-lab \
  --describe
~~~

Observe **CURRENT-OFFSET** changing per partition.

### Step 5: Simulate a Processing Error

- Make processing on partition 1 fail on one record.
- Let partitions 0 and 2 finish and commit.
- Stop and restart the consumer.
- Verify partitions 0 and 2 resume after their new committed offsets.
- Verify partition 1 re-reads from the position before the failed record.

### Step 6: Experiment with Auto Commit

Enable **enable.auto.commit=true**, lower **auto.commit.interval.ms** in the lab environment, and create a slow-processing batch. Observe the difference when the consumer polls again before finishing the batch.

Never use experimental configurations to draw production conclusions without checking actual processing times and failure behavior.

## 17. Pre-Deployment Checklist

- [ ] Understand that committed offset is the next position to read.
- [ ] Do not confuse consumer position with committed position.
- [ ] Track offsets independently for each **TopicPartition**.
- [ ] Do not assume offsets within a partition are always consecutive.
- [ ] Use **ConsumerRecords.nextOffsets()** when the entire batch is finished.
- [ ] Commit per partition if partitions complete at different times.
- [ ] Disable auto commit if commits must align with business processing outcomes.
- [ ] Choose **commitSync** or **commitAsync** based on latency and reliability requirements.
- [ ] Never commit past failed or unfinished records.
- [ ] Handle rebalances and commit checkpoints before yielding partitions.
- [ ] Keep poll intervals aligned with processing durations.
- [ ] With parallel processing, commit only the contiguously completed prefix.
- [ ] In Spring Kafka, choose the right **AckMode** and let the container manage commits.
- [ ] If using Kafka transactions, commit offsets inside the transaction when Kafka-to-Kafka exactly-once is needed.
- [ ] Have metrics for lag, commit latency, retries, and rebalances.
- [ ] Test crashes before commit, after commit, and mid-rebalance.

## 18. References

- [Apache Kafka 4.4 – KafkaConsumer Javadoc](https://kafka.apache.org/44/javadoc/org/apache/kafka/clients/consumer/KafkaConsumer.html)
- [Apache Kafka 4.4 – Consumer Configs](https://kafka.apache.org/44/configuration/consumer-configs/)
- [Apache Kafka 4.4 – ConsumerRecords Javadoc](https://kafka.apache.org/44/javadoc/org/apache/kafka/clients/consumer/ConsumerRecords.html)
- [Apache Kafka 4.4 – OffsetAndMetadata Javadoc](https://kafka.apache.org/44/javadoc/org/apache/kafka/clients/consumer/OffsetAndMetadata.html)
- [Spring Kafka – Message Listener Containers and Offset Commits](https://docs.spring.io/spring-kafka/reference/kafka/receiving-messages/message-listener-container.html)

An offset commit is the progress checkpoint within each partition. Commit the exact next position to read, only after data preceding that position has been safely processed. Combined with per-partition commits, rebalance handling, and idempotent processing, consumers can recover from failures without skipping unfinished records.
