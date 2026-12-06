# __consumer_offsets and the Committed Offset Lifecycle

## Lesson Objectives

A Kafka consumer group needs to persist its read progress so that consumers can restart or participate in a rebalance without having to remember processed positions themselves. When an application commits offsets, the group coordinator stores that information in the internal topic `__consumer_offsets`. This is an internal Kafka topic managed through replication and log compaction.

This lesson explains what metadata `__consumer_offsets` stores, how the group coordinator writes and reads committed offsets, how long offsets are retained, and what happens when a consumer restarts. You will also practice inspecting, resetting, and replaying offsets using the Kafka CLI, the Java Consumer API, and Spring Kafka.

After this lesson, you will be able to:

- Explain the role of the internal topic `__consumer_offsets`.
- Describe the relationship between group ID, group coordinator, and partitions of the offsets topic.
- Distinguish between consumer position, committed offset, and log end offset.
- Explain the commit and offset fetch lifecycle when a consumer restarts.
- Understand log compaction, tombstones, and retention of committed offsets.
- Configure replication and retention for the internal offsets topic.
- Inspect consumer groups and safely reset offsets to replay data.
- Manage offset commits in Java and Spring Kafka, including when using transactions.

## 1. Why Does Kafka Need to Store Committed Offsets?

A consumer reads records by offset within each partition. If a consumer stops and restarts, it needs to know where to resume reading. Kafka allows a consumer group to commit offsets to the broker so that read progress is stored durably and shared across instances of the same group.

For example, the group `order-projection` reads the topic `orders`, partition 0. The consumer has processed records up to offset 41. The next position to read is 42, so the group commits offset 42.

~~~mermaid
flowchart LR
    A[Consumer processes record at offset 41] --> B[Commit next offset 42]
    B --> C[Group coordinator]
    C --> D[Internal topic __consumer_offsets]
    D --> E[Offset is stored and replicated]
    E --> F[Consumer restarts]
    F --> G[OffsetFetch]
    G --> H[Resumes from offset 42]
~~~

Committed offset is the progress saved by the consumer group. It is neither the last position written by the broker nor automatic proof that all business side effects succeeded. The application must commit only after properly processing the records that the offset represents.

## 2. What Is __consumer_offsets?

`__consumer_offsets` is an internal Kafka topic used to store metadata related to consumer groups, specifically committed offsets per group, topic, and partition. It also stores group metadata required for managing group membership and group state.

This topic is automatically created and managed by Kafka. Applications must not publish business events into this topic and should not directly manipulate its internal log files or records.

### 2.1. Information Stored

At a conceptual level, the data in `__consumer_offsets` includes:

| Data Category | Contents |
|---|---|
| Committed offset | The next offset the group intends to read for a topic-partition |
| Offset metadata | Optional metadata accompanying the committed offset, provided by the application/client |
| Commit timestamp/expiration data | Timing information used for managing the offset lifecycle |
| Group metadata | Membership, generation/protocol, and group state information needed for coordination |

The binary key/value format of the internal topic is an implementation detail dependent on the Kafka version. Do not parse, write, or modify internal records directly. Use the Consumer API, Admin API, Kafka CLI, and metrics for observation.

### 2.2. Logical Structure of a Committed Offset

A committed offset is associated with a tuple of three elements:

- Consumer group ID.
- Topic name.
- Partition number.

For example:

| Group | Topic | Partition | Committed offset |
|---|---|---:|---:|
| order-projection | orders | 0 | 42 |
| order-projection | orders | 1 | 38 |
| billing-service | orders | 0 | 17 |

Two groups can commit different offsets for the same partition. The offset of partition 0 in group `order-projection` does not affect the offset of partition 0 in group `billing-service`.

### 2.3. Why Is This an Internal Compacted Topic?

Kafka configures `__consumer_offsets` to use log compaction. For the same key representing a group/topic/partition, Kafka can retain the latest value and remove older commit versions when the cleaner runs.

For example, a group commits multiple times:

| Time | Group/topic/partition | Committed offset |
|---|---|---:|
| T1 | order-projection / orders / 0 | 20 |
| T2 | order-projection / orders / 0 | 30 |
| T3 | order-projection / orders / 0 | 42 |

New commits update the progress state for the same key. After compaction, Kafka can discard older versions and keep the latest value. Compaction happens in the background and does not necessarily delete old records immediately after every commit.

When an offset or group metadata expires, Kafka can write a tombstone for the corresponding key. The tombstone tells the log cleaner that the key should be removed during compaction. Therefore, the internal topic both stores the latest state and cleans up metadata that is no longer valid.

## 3. Group Coordinator and Partitions of __consumer_offsets

Each consumer group is managed by a group coordinator. Kafka determines the coordinator based on the partition of `__consumer_offsets` corresponding to the group ID. The broker serving as the leader of that internal partition acts as the coordinator for the groups mapped to that partition.

High-level flow:

1. The consumer uses bootstrap servers to discover the coordinator for the group ID.
2. The consumer sends membership/offset requests to the coordinator.
3. The coordinator handles offset commits and fetches for the group.
4. Committed offsets are written to the corresponding partition of `__consumer_offsets`.
5. The internal partition is replicated according to the internal topic's replication factor.

~~~mermaid
flowchart TB
    subgraph CLIENTS[Consumer applications]
        C1[Consumer A<br/>group order-projection]
        C2[Consumer B<br/>group billing-service]
    end
    subgraph BROKERS[Kafka brokers]
        B1[Broker 1<br/>Group coordinator]
        B2[Broker 2<br/>Replica]
        B3[Broker 3<br/>Replica]
    end
    subgraph INTERNAL[__consumer_offsets partition]
        O[Committed offset records<br/>and group metadata]
    end
    C1 -->|OffsetCommit / OffsetFetch| B1
    C2 -->|OffsetCommit / OffsetFetch| B1
    B1 --> O
    O -->|Replication| B2
    O -->|Replication| B3
~~~

The diagram illustrates a single partition of the internal topic. In a real cluster, `__consumer_offsets` has multiple partitions distributed across brokers. Different groups may be managed by different coordinators.

### 3.1. offsets.topic.num.partitions

`offsets.topic.num.partitions` determines the number of partitions of `__consumer_offsets` when the internal topic is created. Groups are distributed across these partitions to balance coordinator load and storage.

The default value depends on the Kafka version and configuration; check the broker configuration rather than assuming a fixed number. The partition count of the internal topic is an important infrastructure decision and should not be changed arbitrarily after the cluster is in operation because mapping groups to partitions depends on this structure.

### 3.2. offsets.topic.replication.factor

`offsets.topic.replication.factor` determines the replication factor of the internal topic. In production, enough replicas are needed so committed offsets can survive broker failures according to durability requirements.

If the replication factor is greater than the number of available brokers, Kafka may fail to create the internal topic when groups start using it. In a single-broker lab, the replication factor can be set to 1; that configuration has no broker fault tolerance.

Committed offsets are critical data. If offsets are lost, consumers may re-read from an old position or apply `auto.offset.reset` when no valid offset exists, leading to unexpected replays.

## 4. Offset Commit Lifecycle

When a consumer commits an offset, it sends an `OffsetCommit` request to the group coordinator. The coordinator validates membership state and writes the offset data to the corresponding partition of `__consumer_offsets`. Once the internal storage/replication conditions are satisfied per configuration, the coordinator returns the commit result.

~~~mermaid
sequenceDiagram
    participant C as Consumer
    participant G as Group Coordinator
    participant O as __consumer_offsets
    C->>G: OffsetCommit(group, topic, partition, nextOffset)
    G->>G: Validate membership/generation
    G->>O: Append offset commit record
    O-->>G: Write/replication completed per requirements
    G-->>C: OffsetCommit response
~~~

If the consumer receives commit success, the committed offset has been accepted by the coordinator according to the protocol. If the response is lost, the commit outcome may be unknown to the client; committing the same next offset again usually does not change the progress meaning, though the application must still handle errors and group state.

### 4.1. Committed Offset Is the Next Position

A common point of confusion: `ConsumerRecord.offset()` is the offset of the record just read, whereas the committed offset is normally the next position to read.

For example:

~~~text
Processed record at offset 41
Committed offset = 42
Next read starts from offset 42
~~~

If you commit 41 after processing record 41, the consumer may re-read record 41 after a restart. For manual per-record commits, use `record.offset() + 1`.

### 4.2. Consumer Position and Committed Offset

| Concept | Meaning |
|---|---|
| Consumer position | The next position the client will fetch in the current session |
| Committed offset | The next position stored by the group on the broker |
| Log end offset | The end of the log; the next offset a new record can receive |
| High watermark | The boundary of data sufficiently replicated to be readable by consumers in normal mode |

Consumer position can move ahead of the committed offset because the application has fetched or processed records without committing yet. On restart, a consumer normally returns to the committed offset rather than restoring the transient position in the old process's RAM.

## 5. Offset Fetch Lifecycle When a Consumer Restarts

When a consumer restarts and joins a group:

1. The consumer locates the group coordinator.
2. The consumer joins the group and receives partition assignments.
3. The consumer sends an `OffsetFetch` request for the assigned topic-partitions.
4. The coordinator returns the committed offset if it still exists and is valid.
5. The consumer resumes reading from the committed offset.
6. If there is no valid committed offset, the client applies `auto.offset.reset`.

`auto.offset.reset` is not a policy applied on every consumer restart. It is only used when the group has no valid committed offset for a partition—for example, a new group or an offset that has fallen outside the currently retained log range.

Common values:

| Value | Behavior when no valid offset exists |
|---|---|
| earliest | Read from the earliest offset still available to read |
| latest | Start from the end of the log, skipping existing old data |
| none | Throw an error so the application makes an explicit decision |

Example:

~~~properties
auto.offset.reset=earliest
~~~

If the group already committed offset 500 and that offset is still valid, the consumer resumes from 500 even with `auto.offset.reset=earliest`. If offset 500 no longer exists due to retention, Kafka may apply the reset policy according to the offset-out-of-range scenario.

## 6. Retention of Committed Offsets

Committed offsets are not retained indefinitely in all cases. The broker has the `offsets.retention.minutes` setting to manage how long offsets of inactive groups are kept. When a group has no active members for the retention duration and makes no new commits, the offsets can expire and be cleaned from the internal topic via tombstones and compaction.

Related settings:

| Broker Setting | Role |
|---|---|
| offsets.retention.minutes | How long committed offsets are retained for inactive groups per broker policy |
| offsets.retention.check.interval.ms | Interval at which the broker checks for expired offsets |
| offsets.topic.replication.factor | Replication factor of the internal offsets topic |
| offsets.topic.num.partitions | Number of partitions of the internal offsets topic when created |
| offsets.commit.timeout.ms | Time the coordinator waits for internal offset write operations to complete before returning a timeout error |

Default values and limits may vary by Kafka version. Check the actual broker configuration before applying changes.

### 6.1. Active Groups vs. Inactive Groups

While a group has active consumers, committed offsets continue to be updated with reading progress. The retention policy matters mainly when a group has no members and does not commit for an extended period.

For example:

- A continuously running service that commits offsets regularly: the group's offsets are maintained while the group is active.
- A batch job that runs once and terminates: the group becomes empty; if it does not run again within the retention period, offsets may expire.
- An abandoned group in a staging environment: committed offsets may be cleaned up, and a subsequent run will depend on `auto.offset.reset`.

This is important for scheduled batch consumers. If progress must survive pauses longer than the retention period, configure an appropriate retention or persist a separate business checkpoint.

### 6.2. How Retention and Compaction Work Together

Offset records are compacted by key to retain the latest value. When an offset expires, Kafka can write a tombstone for the key. The tombstone is kept for the required period and can then be removed by the cleaner. Consequently, inspecting physical log files immediately after an offset expires does not necessarily show an immediate drop in disk usage.

Do not manually delete records or files of `__consumer_offsets` to force a group reset. Use the Admin API or `kafka-consumer-groups.sh` to alter committed offsets in a supported way.

## 7. Configuring the Internal Offsets Topic

Illustrative broker settings:

~~~properties
# Example values for a production cluster with at least three brokers.
offsets.topic.num.partitions=50
offsets.topic.replication.factor=3
offsets.retention.minutes=10080
offsets.retention.check.interval.ms=600000
offsets.commit.timeout.ms=5000
~~~

10080 minutes corresponds to seven days. This is only a configuration example; consider workload, batch schedules, and organizational offset retention requirements.

For a single-broker lab, configure an appropriate replication factor:

~~~properties
offsets.topic.replication.factor=1
~~~

Do not use a replication factor of 1 in production if broker fault tolerance is needed. For an existing cluster, check what partition count and replication factor the internal topic was created with before changing broker settings; changing defaults does not automatically restructure an already-created topic.

## 8. Inspecting Committed Offsets with the Kafka CLI

### 8.1. Viewing Group Offsets and Lag

~~~bash
kafka-consumer-groups.sh --bootstrap-server localhost:9092 \
  --describe --group order-projection
~~~

The output typically includes these columns:

| Column | Meaning |
|---|---|
| TOPIC | Topic the consumer group is reading |
| PARTITION | Corresponding partition |
| CURRENT-OFFSET | Current committed offset |
| LOG-END-OFFSET | End position of the log |
| LAG | Difference between log end offset and committed offset as calculated by the CLI |
| CONSUMER-ID | Consumer currently assigned the partition |
| HOST | Host of the consumer |
| CLIENT-ID | Client ID |

High lag can result from slow consumer processing, failure to commit, ongoing group rebalances, or producers writing faster than processing speed. Read the committed offset alongside the log end offset to distinguish processing progress from data ingestion rate.

### 8.2. Viewing Group State and Members

~~~bash
kafka-consumer-groups.sh --bootstrap-server localhost:9092 \
  --describe --group order-projection --state
~~~

~~~bash
kafka-consumer-groups.sh --bootstrap-server localhost:9092 \
  --describe --group order-projection --members --verbose
~~~

Display options depend on the Kafka version. Use the CLI script matching your cluster version and check `--help` when needed.

### 8.3. Inspecting the Internal Topic

Administrators can describe the internal topic to inspect partitions, leaders, replicas, and ISRs:

~~~bash
kafka-topics.sh --bootstrap-server localhost:9092 \
  --describe --topic __consumer_offsets
~~~

This is an observation-only operation. Do not use a console producer/consumer to write directly to the internal topic, and do not alter the internal key/value structure.

## 9. Resetting Offsets to Replay Data

Resetting offsets changes the committed position of a consumer group. It does not delete records in the topic and does not create duplicate records. When consumers re-read from an older offset, the application will reprocess those records; side effects may repeat if the consumer is not idempotent.

### 9.1. Prerequisites Before Resetting

- Stop all consumers belonging to the group being reset.
- Confirm the exact group ID, topic, and partition.
- Check retention: the target offset must still fall within the readable data range.
- Assess duplicate impact on databases, APIs, emails, or downstream systems.
- Record current offsets so you can restore them if needed.
- Run `--dry-run` before using `--execute`.

### 9.2. Resetting to Earliest

Preview the change:

~~~bash
kafka-consumer-groups.sh --bootstrap-server localhost:9092 \
  --group order-projection \
  --topic orders \
  --reset-offsets --to-earliest --dry-run
~~~

Execute after confirmation:

~~~bash
kafka-consumer-groups.sh --bootstrap-server localhost:9092 \
  --group order-projection \
  --topic orders \
  --reset-offsets --to-earliest --execute
~~~

### 9.3. Resetting to a Specific Offset

~~~bash
kafka-consumer-groups.sh --bootstrap-server localhost:9092 \
  --group order-projection \
  --topic orders:0 \
  --reset-offsets --to-offset 100 --dry-run
~~~

After verifying the result:

~~~bash
kafka-consumer-groups.sh --bootstrap-server localhost:9092 \
  --group order-projection \
  --topic orders:0 \
  --reset-offsets --to-offset 100 --execute
~~~

### 9.4. Resetting by Time or Relative Shift

In supported versions, the Kafka CLI can reset by timestamp (`--to-datetime`), shift offsets (`--shift-by`), or use other options. Check `kafka-consumer-groups.sh --help` for your version before running.

Resetting offsets affects downstream business data because records may be reprocessed. Do not run a reset on an active group; running consumers may continue using in-memory positions and commit over the newly reset offsets.

## 10. Committing Offsets with the Java Consumer API

### 10.1. Synchronous Commit

With `enable.auto.commit=false`, the application explicitly commits after successfully processing records:

~~~java
Properties props = new Properties();
props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
props.put(ConsumerConfig.GROUP_ID_CONFIG, "order-projection");
props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, false);
props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG, StringDeserializer.class.getName());
props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG, StringDeserializer.class.getName());

KafkaConsumer<String, String> consumer = new KafkaConsumer<>(props);
consumer.subscribe(List.of("orders"));

while (running) {
    ConsumerRecords<String, String> records =
        consumer.poll(Duration.ofMillis(500));

    for (ConsumerRecord<String, String> record : records) {
        processBusiness(record);
    }

    consumer.commitSync();
}
~~~

`commitSync()` commits the consumer's current offsets. This example assumes all records returned in `poll()` were processed successfully. If one record fails and the application still commits the entire batch, the failed record may be skipped after a restart.

### 10.2. Committing Specific Offsets per Partition

The application can construct an offset map directly:

~~~java
TopicPartition partition = new TopicPartition("orders", 0);
long nextOffset = 42L;

Map<TopicPartition, OffsetAndMetadata> offsets = Map.of(
    partition,
    new OffsetAndMetadata(nextOffset)
);

consumer.commitSync(offsets);
~~~

The value 42 is the next position to read. If the record just processed has offset 41, commit offset 42.

### 10.3. Asynchronous Commit

~~~java
consumer.commitAsync((offsets, exception) -> {
    if (exception != null) {
        logger.error("Offset commit failed: {}", offsets, exception);
        return;
    }

    logger.debug("Offset commit succeeded: {}", offsets);
});
~~~

`commitAsync()` does not block the thread waiting for the broker response. The application needs to handle errors in the callback and avoid sending stale commits that could overwrite newer progress. On shutdown or at boundaries where a final commit must be guaranteed, `commitSync()` can be used according to the appropriate lifecycle.

### 10.4. Checking Committed Offsets via API

~~~java
Set<TopicPartition> partitions = Set.of(
    new TopicPartition("orders", 0)
);

Map<TopicPartition, OffsetAndMetadata> committed =
    consumer.committed(partitions);

OffsetAndMetadata metadata =
    committed.get(new TopicPartition("orders", 0));

if (metadata != null) {
    System.out.println("Committed offset = " + metadata.offset());
}
~~~

The Consumer API also provides `position(partition)` to read the current position in the consumer session. Comparing `position()` and `committed()` helps detect whether the consumer has fetched/processed further ahead than what has been saved.

## 11. Spring Kafka and the Commit Lifecycle

The Spring Kafka listener container manages the poll loop and offset commits. `AckMode` determines when the container commits offsets based on listener processing.

Common modes:

| AckMode | General Behavior |
|---|---|
| RECORD | Commit after the listener successfully processes each individual record |
| BATCH | Commit after successfully processing the entire polled batch |
| TIME | Commit on a time interval when records have been processed |
| COUNT | Commit after a configured number of processed records |
| MANUAL | The listener explicitly acknowledges; the container performs the commit according to the mode's semantics |
| MANUAL_IMMEDIATE | Commit immediately upon acknowledgment when thread/container conditions allow |

Configuration example:

~~~yaml
spring:
  kafka:
    consumer:
      group-id: order-projection
      enable-auto-commit: false
    listener:
      ack-mode: record
~~~

Listener:

~~~java
@KafkaListener(topics = "orders", groupId = "order-projection")
public void consume(ConsumerRecord<String, String> record) {
    processBusiness(record);
}
~~~

With `AckMode.RECORD`, the container commits after the listener successfully processes a record according to the container's error handling mechanism. If the listener throws an exception, the error handler and retry policy determine whether the record is retried, recovered, or sent to a dead-letter topic.

Do not enable `enable.auto.commit=true` while expecting the Spring listener container to fully control commits. Let the container manage commits via `AckMode` in standard Spring Kafka configurations.

## 12. Kafka Transactions and Committed Offsets

For consume-transform-produce flows, Kafka can commit output records and input offsets within the same Kafka transaction. This prevents downstream consumers from seeing committed output if the transaction has not completed.

Conceptual example with the Kafka Java client:

~~~java
producer.beginTransaction();

producer.send(new ProducerRecord<>("orders-processed", key, transformedValue));

Map<TopicPartition, OffsetAndMetadata> offsets =
    Map.of(inputPartition, new OffsetAndMetadata(inputRecord.offset() + 1));

producer.sendOffsetsToTransaction(offsets, consumer.groupMetadata());
producer.commitTransaction();
~~~

The input consumer should disable auto commit, and downstream consumers typically use `isolation.level=read_committed` to read only records from committed transactions. The producer requires a properly configured `transactional.id` and transaction initialization via the API.

A Kafka transaction can coordinate output topics and committed offsets within Kafka. It does not automatically include external databases; if the listener updates a database, consider outbox/inbox or a separate idempotency mechanism.

## 13. Common Issues Related to __consumer_offsets

| Symptom | Possible Cause | Investigation Direction |
|---|---|---|
| Consumer restarts and re-reads many records | Offsets were not committed or post-processing commit failed | Compare committed offset with position and business logs |
| Consumer skips records | Committed offset too early or committed past unprocessed records | Inspect commit logic, batching, and async processing |
| Group cannot find coordinator | Broker holding coordinator or offsets topic partition has issues | Check broker availability and internal topic leader/ISR |
| Offset commit timeout | Coordinator overloaded, slow replication, or internal topic missing ISR | Check broker request latency, ISR, and disk/network |
| New group reads from start/end unexpectedly | No valid committed offset and `auto.offset.reset` was applied | Check retention, group ID, and reset policy |
| Re-run batch job does not resume old progress | Group offsets expired past retention | Check `offsets.retention.minutes` and run schedule |
| Lag grows even though consumer is still processing | Slow commits or not committing | Check `AckMode`, commit callbacks, and exceptions |
| Offset reset does not take effect as expected | Consumer group is still active or consumer overwrote with old position | Stop all members, reset, then verify before restarting |

Do not delete or edit `__consumer_offsets` directly to fix these issues. Inspect the coordinator, internal topic replication, commit responses, and consumer group using supported tools.

## 14. Safe Operational Workflow for Replay

Before replaying a group:

1. Identify the exact group ID, topic, and partitions to re-read.
2. Check current committed offsets and log end offsets.
3. Confirm data from the target offset is still within retention.
4. Stop all consumers belonging to the group.
5. Export/save current offsets or record the dry-run output.
6. Run the reset with `--dry-run`.
7. Evaluate duplicate side effects on databases, APIs, and downstream systems.
8. Execute the reset with `--execute`.
9. Verify committed offsets again after the reset.
10. Start the consumers and monitor lag, throughput, and processing errors.

If you need to replay while keeping the production stream running, consider creating a new consumer group with a separate group ID. The new group has independent progress and does not alter the production group's committed offsets. However, downstream systems may still receive the same events again and require idempotency.

## 15. Hands-on Exercises and Self-Check Questions

### Exercise 1: Observe the Committed Offset Lifecycle

1. Create a topic `orders-lab` with two partitions.
2. Run a consumer group `offset-lab` with auto commit disabled.
3. Read and process several records, then commit.
4. Stop the consumer and use the CLI to inspect committed offsets.
5. Restart the same group and confirm the consumer resumes from the committed offset.

### Exercise 2: Compare Position and Committed Offset

1. Read multiple records but commit only partially.
2. Log `consumer.position(partition)` and `consumer.committed(partitions)`.
3. Stop the process before the next commit.
4. Restart and observe which records are re-read.
5. Explain the difference between position in RAM and offsets stored on the broker.

### Exercise 3: Reset and Replay

1. Stop all consumers in group `offset-lab`.
2. Run a reset to earliest with `--dry-run`.
3. Verify the target topic, partitions, and offsets.
4. Execute the reset in the lab environment.
5. Start the consumer and observe the data being re-read.
6. Check whether downstream exhibits duplicate processing.

### Exercise 4: Retention of an Inactive Group

1. Use a lab environment configured with short offsets retention.
2. Run a batch consumer, commit offsets, and stop the group.
3. Observe group state and committed offsets over time.
4. Restart after offsets expire if observable in your version.
5. Explain the role of `auto.offset.reset`.

### Self-Check Questions

1. What types of metadata does `__consumer_offsets` store?
2. How is the group coordinator associated with a partition of the offsets topic?
3. Why is the committed offset the next position to read?
4. How does consumer position differ from committed offset?
5. How does log compaction help the internal offsets topic manage data?
6. When can committed offsets of an inactive group expire?
7. Is `auto.offset.reset` applied on every consumer restart?
8. Why must consumers be stopped before resetting offsets?
9. Does resetting offsets delete records in the topic?
10. How can a Kafka transaction commit output records and input offsets together?

Understanding `__consumer_offsets` as the place where Kafka stores consumer group progress and metadata allows operators to inspect commits, recover consumers after restarts, and perform controlled data replays without directly touching internal logs.
