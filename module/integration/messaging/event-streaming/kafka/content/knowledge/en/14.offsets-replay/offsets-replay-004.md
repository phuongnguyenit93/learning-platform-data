# Finding Offsets by Timestamp with offsetsForTimes

In the **KAFKA** module, learners build event streaming systems with Apache Kafka, understanding topics, partitions, offsets, producers, consumer groups, replication, and KRaft; implement Java/Spring Kafka event flows, handling retries, ordering, and transactions; integrate Kafka Connect/Streams; and monitor, optimize, and recover clusters. This lesson guides you through finding read positions by time using the Java Kafka Consumer API **offsetsForTimes()**.

When you need to replay data from a specific point in time, you often do not know the corresponding offsets beforehand. `offsetsForTimes()` lets you submit a target timestamp per partition and receive the first offset whose timestamp is greater than or equal to the requested mark according to Kafka's lookup mechanism. Then, the application uses `seek()` to set the consumer's read position.

It is essential to distinguish two operations: **offsetsForTimes() looks up positions**, whereas **seek() changes the consumer's read position**. Calling `offsetsForTimes()` alone does not move the consumer to that point in time and does not commit new offsets for the consumer group.

## 1. Learning Objectives

After this lesson, you will be able to:

- Explain why time-based replay requires looking up offsets separately per partition.
- Use `offsetsForTimes()` with timestamps in milliseconds since the Unix epoch.
- Read and handle `OffsetAndTimestamp` results, including cases where no result is found.
- Use `seek()` to start reading from the discovered offset.
- Distinguish Kafka record timestamps from business timestamps inside payloads.
- Understand the impact of `CreateTime`, `LogAppendTime`, retention, compaction, and transactions.
- Combine `offsetsForTimes()`, `beginningOffsets()`, and `endOffsets()` to choose a policy when no match exists.
- Execute a replay on a multi-partition topic and control offset commits.
- Recognize limitations when querying a time range or requiring global time ordering.

## 2. Why Look Up Offsets by Timestamp?

Kafka locates records by offset within each partition. An offset is a sequential position in the log, whereas a timestamp represents a point in time associated with a record.

Suppose topic **orders** has three partitions:

~~~text
orders-0:
  offset 100 -> timestamp 10:00
  offset 101 -> timestamp 10:02
  offset 102 -> timestamp 10:04

orders-1:
  offset 80  -> timestamp 10:01
  offset 81  -> timestamp 10:03
  offset 82  -> timestamp 10:05

orders-2:
  offset 40  -> timestamp 09:59
  offset 41  -> timestamp 10:02
  offset 42  -> timestamp 10:06
~~~

If you need to replay data starting from 10:02, the starting offset differs for each partition:

| Partition | Target Timestamp | Starting Offset |
|---|---|---:|
| orders-0 | 10:02 | 101 |
| orders-1 | 10:02 | 81 |
| orders-2 | 10:02 | 41 |

You cannot find a single offset and apply it across all partitions. Each partition has its own log and offset sequence.

If using a group with prior progress, the consumer might be at offset 500 on partition 0 and offset 200 on partition 1. To replay from another point in time, the application must look up the target offset per partition and seek each partition individually.

## 3. How Does offsetsForTimes() Work?

Java Kafka Consumer provides the method:

~~~java
Map<TopicPartition, OffsetAndTimestamp> offsetsForTimes(
    Map<TopicPartition, Long> timestampsToSearch
);
~~~

The parameter is a map containing:

- Key: `TopicPartition` to look up.
- Value: target timestamp in milliseconds since the Unix epoch.

For each partition, Kafka returns an `OffsetAndTimestamp` corresponding to the earliest offset whose timestamp is greater than or equal to the target timestamp according to Kafka's timestamp lookup rules.

The result contains these key properties:

| Property | Meaning |
|---|---|
| TopicPartition | The queried partition, taken from the input map key. |
| OffsetAndTimestamp.offset() | The offset found. |
| OffsetAndTimestamp.timestamp() | The timestamp of the record at the found offset. |
| OffsetAndTimestamp.leaderEpoch() | The leader epoch associated with the result, if provided by the client/broker version. |

If no matching offset is found, the corresponding value in the result map is **null**. For example, this can happen when the target timestamp is after the timestamps of all existing records in the partition.

This method is a synchronous call: the consumer waits for the broker to return the lookup result. The API provides an overload taking a `Duration` timeout in supported client versions.

**The consumer does not need to have the partition assigned to call offsetsForTimes().** The API queries offset metadata directly by `TopicPartition`. However, to call `seek()` and poll data from a partition, the consumer must own that partition via `assign()` or a completed `subscribe()` assignment.

The call can raise errors if the timestamp is negative, the request times out, the client lacks read permissions on the topic, or the broker does not support timestamp lookup. Very old brokers may return `UnsupportedVersionException`; records using legacy message formats without timestamps may yield `null`.

### 3.1. Timestamp Must Be in Milliseconds

Java `Instant` represents time unambiguously and can be converted to epoch milliseconds:

~~~java
Instant targetTime = Instant.parse("2026-11-20T10:00:00Z");
long targetTimestamp = targetTime.toEpochMilli();
~~~

Do not pass directly:

- Unix seconds.
- Nanosecond values.
- Unconverted date-time strings.
- Partition offset numbers.

If you pass a timestamp in seconds instead of milliseconds, the value is thousands of times smaller than intended and the lookup result will be wrong.

Use ISO-8601 with an explicit time zone, typically UTC with the `Z` suffix. If the input time is local time, convert with the appropriate `ZoneId` before calling `toEpochMilli()`.

### 3.2. Lookup Does Not Change the Read Position

Suppose the consumer is at position 500 on partition `orders-0`. You call `offsetsForTimes()` and receive offset 120.

The current read position does not automatically become 120. You must call:

~~~java
consumer.seek(new TopicPartition("orders", 0), 120);
~~~

After `seek()`, the next `poll()` will start reading from the set position, subject to log state and isolation level.

## 4. What Time Is a Kafka Timestamp?

`offsetsForTimes()` looks up by the Kafka record's timestamp. By default, this is not necessarily the business time when the event occurred in the system.

Kafka has two common timestamp types:

### 4.1. CreateTime

With **CreateTime**, the timestamp is attached by the producer when creating the record. Usually, it is close to when the producer generated or sent the event.

Example:

~~~java
ProducerRecord<String, String> record =
    new ProducerRecord<>(
        "orders",
        null,
        System.currentTimeMillis(),
        "ORD-1001",
        "OrderCreated"
    );
~~~

The application can provide the timestamp explicitly when creating a `ProducerRecord`.

`CreateTime` is useful when you need to find records by the time the producer created the event. However, note:

- Clocks across producers can drift.
- Producers may send records late.
- A retried or replayed record may carry an old timestamp.
- Record timestamps might not increase monotonically with offset.

### 4.2. LogAppendTime

With **LogAppendTime**, the broker attaches the timestamp when appending the record to the log. The timestamp reflects when the broker received/wrote the record according to Kafka configuration.

This timestamp type is useful when querying near the time the record entered Kafka. It does not necessarily match when the business event happened or when the producer created the event.

### 4.3. Choosing Timestamp by Requirement

| Requirement | Timestamp to Consider |
|---|---|
| Find events by when producer created/sent them | CreateTime |
| Find events by when broker received the record | LogAppendTime |
| Find events by when business event occurred | Business timestamp in payload or standardized header |
| Investigate delayed events | Compare event time, CreateTime, and LogAppendTime if the system stores sufficient info |

If the business requires searching by `eventTime` inside a JSON or Avro payload, `offsetsForTimes()` does not automatically parse and search that field. The API only queries the Kafka record's timestamp metadata. To search by payload, you need a separate index, a Kafka Streams state/index, a queryable storage system, or scanning and filtering data.

## 5. Java Example: Finding an Offset for One Partition

The example below demonstrates timestamp lookup for partition `orders-0`:

~~~java
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.clients.consumer.OffsetAndTimestamp;
import org.apache.kafka.common.TopicPartition;

import java.time.Instant;
import java.util.Map;

public class FindOffsetByTimestamp {

    public static void find(KafkaConsumer<String, String> consumer) {
        TopicPartition partition =
            new TopicPartition("orders", 0);

        long targetTimestamp =
            Instant.parse("2026-11-20T10:00:00Z").toEpochMilli();

        Map<TopicPartition, Long> request =
            Map.of(partition, targetTimestamp);

        Map<TopicPartition, OffsetAndTimestamp> result =
            consumer.offsetsForTimes(request);

        OffsetAndTimestamp match = result.get(partition);

        if (match == null) {
            System.out.println(
                "No record found at or after the requested timestamp"
            );
            return;
        }

        System.out.printf(
            "partition=%d offset=%d timestamp=%d%n",
            partition.partition(),
            match.offset(),
            match.timestamp()
        );
    }
}
~~~

This snippet only looks up the offset. It does not assign the partition to the consumer and does not change the position. To call `seek()`, the partition must be part of the consumer's current assignment.

## 6. Java Example: Replaying from a Timestamp Across Multiple Partitions

In a replay application, you commonly look up the same timestamp across all partitions of a topic.

The complete example below uses `assign()` to explicitly assign partitions. This focuses on `offsetsForTimes()` and `seek()` without waiting for a consumer group rebalance.

~~~java
import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.consumer.ConsumerRecord;
import org.apache.kafka.clients.consumer.ConsumerRecords;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.clients.consumer.OffsetAndTimestamp;
import org.apache.kafka.common.TopicPartition;
import org.apache.kafka.common.serialization.StringDeserializer;

import java.time.Duration;
import java.time.Instant;
import java.util.HashMap;
import java.util.List;
import java.util.Map;
import java.util.Properties;

public class ReplayOrdersFromTimestamp {

    public static void main(String[] args) {
        Properties properties = new Properties();

        properties.put(
            ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
            "localhost:9092"
        );
        properties.put(
            ConsumerConfig.GROUP_ID_CONFIG,
            "orders-replay-2026-11-20"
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
            ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG,
            false
        );
        properties.put(
            ConsumerConfig.AUTO_OFFSET_RESET_CONFIG,
            "earliest"
        );

        try (KafkaConsumer<String, String> consumer =
                 new KafkaConsumer<>(properties)) {

            List<TopicPartition> partitions = List.of(
                new TopicPartition("orders", 0),
                new TopicPartition("orders", 1),
                new TopicPartition("orders", 2)
            );

            // Manually assign partitions to seek directly.
            consumer.assign(partitions);

            long targetTimestamp =
                Instant.parse("2026-11-20T10:00:00Z").toEpochMilli();

            Map<TopicPartition, Long> timestampsToSearch =
                new HashMap<>();

            for (TopicPartition partition : partitions) {
                timestampsToSearch.put(
                    partition,
                    targetTimestamp
                );
            }

            Map<TopicPartition, OffsetAndTimestamp> matches =
                consumer.offsetsForTimes(timestampsToSearch);

            Map<TopicPartition, Long> endOffsets =
                consumer.endOffsets(partitions);

            for (TopicPartition partition : partitions) {
                OffsetAndTimestamp match = matches.get(partition);

                if (match == null) {
                    // Example policy: if no matching record exists, start at end of log.
                    long endOffset = endOffsets.get(partition);
                    consumer.seek(partition, endOffset);

                    System.out.printf(
                        "%s-%d: no match; seek to end offset %d%n",
                        partition.topic(),
                        partition.partition(),
                        endOffset
                    );
                    continue;
                }

                consumer.seek(partition, match.offset());

                System.out.printf(
                    "%s-%d: seek offset=%d actualTimestamp=%d%n",
                    partition.topic(),
                    partition.partition(),
                    match.offset(),
                    match.timestamp()
                );
            }

            while (true) {
                ConsumerRecords<String, String> records =
                    consumer.poll(Duration.ofSeconds(1));

                for (ConsumerRecord<String, String> record : records) {
                    process(record);
                }

                if (!records.isEmpty()) {
                    // Commit after the batch has been processed successfully.
                    consumer.commitSync();
                }
            }
        }
    }

    private static void process(
        ConsumerRecord<String, String> record
    ) {
        System.out.printf(
            "topic=%s partition=%d offset=%d timestamp=%d key=%s value=%s%n",
            record.topic(),
            record.partition(),
            record.offset(),
            record.timestamp(),
            record.key(),
            record.value()
        );

        // Execute business processing or write to target system.
    }
}
~~~

Key takeaways:

- Each partition has a timestamp entry in the lookup map.
- The target timestamp is identical, but returned offsets can differ.
- If the result is `null`, the example chooses to seek to the end offset to wait for new data.
- `seek()` sets the position for each partition.
- Auto commit is disabled so the application controls progress.
- `commitSync()` runs only after the batch completes successfully.

This is an illustrative pattern for replay. A production application should add shutdown handling, retries, per-record error handling, replay duration limits, and an appropriate commit policy. For critical data, use a separate group ID for the replay job to avoid altering the progress of the consumer group serving the main pipeline.

## 7. Using subscribe() Instead of assign()

In standard consumer group applications, you typically call `subscribe()` so Kafka automatically distributes partitions.

Because assignment completes asynchronously via group coordination, you must poll to receive partitions before seeking:

~~~java
import java.util.Set;

consumer.subscribe(List.of("orders"));

while (consumer.assignment().isEmpty()) {
    consumer.poll(Duration.ofMillis(100));
}

Set<TopicPartition> assigned = consumer.assignment();
~~~

Once assigned:

1. Build the timestamp map for the assigned partitions.
2. Call `offsetsForTimes()`.
3. Call `seek()` for each partition with a match.
4. Continue polling to read from the new positions.

Note that `poll()` while waiting for assignment might return records. If the application only uses `poll()` to complete assignment, design clearly how to handle records returned before `seek()`. For a replay job needing complete control over the starting point, consider using `assign()` or `ConsumerRebalanceListener` to apply timestamp seeks when partitions are assigned.

### 7.1. Re-seeking After a Rebalance

When using `subscribe()`, partitions may be revoked and reassigned. If your application requires starting from the target timestamp every time a partition is received, store the target timestamp and run `offsetsForTimes()` followed by `seek()` in the new assignment handler.

Do not assume a seek position prior to a rebalance is always retained after partitions are reassigned. The consumer may restore positions from committed offsets or the reset policy upon receiving a new assignment.

If you only want to replay once and then continue with normal committed offsets, clearly define the transition point from replay position to group progress and commit offsets after successful processing.

## 8. Handling `null` Returns from offsetsForTimes()

A `null` value must not be ignored arbitrarily. The application must choose an explicit policy aligned with the replay objective.

Common scenarios:

- The target timestamp is after the timestamps of all existing records.
- The partition has no records.
- Remaining data has no suitable timestamps.
- The target timestamp exceeds the data range retained by the partition.

Three common options:

| Policy | Action | When Appropriate |
|---|---|---|
| Start at end of log | `seek(endOffsets.get(partition))` | Only want to receive new records from the current time onward. |
| Start from beginning of retained data | `seek(beginningOffsets.get(partition))` | Want to process all data still present in the partition. |
| Raise error or skip partition | Do not seek and record status | Replay job needs exact results and must not decide on the operator's behalf. |

Besides cases where no record reaches the target timestamp, a `null` result can also occur when a partition contains legacy message formats without timestamps or the broker/client cannot provide timestamp lookup in the running version. Distinguish `null` results from exceptions caused by timeouts, authentication, or unsupported broker APIs.

Example of fetching beginning and end offsets:

~~~java
Map<TopicPartition, Long> beginnings =
    consumer.beginningOffsets(partitions);

Map<TopicPartition, Long> ends =
    consumer.endOffsets(partitions);
~~~

- `beginningOffsets()` returns the earliest readable position.
- `endOffsets()` returns the exclusive end position, i.e., the next offset where a new record can be written.

If replaying all retained data, seek to the beginning offset. If skipping history and waiting for new data, seek to the end offset.

Do not use offset 0 as a default for every partition. Retention may have pushed the beginning offset above 0.

## 9. Retention and Limitations of Time-Based Replay

Kafka can only replay records still present in the log. If retention has already deleted old segments, `offsetsForTimes()` cannot recover deleted data.

Example:

~~~text
Before retention:
  offset 0 -> 08:00
  offset 1 -> 08:10
  offset 2 -> 08:20
  offset 3 -> 08:30

After retention:
  beginning offset = 2
  offset 2 -> 08:20
  offset 3 -> 08:30
~~~

If replay is requested from 08:05, record offset 1 has been deleted. Kafka can only return a matching position within the remaining log. The result may start at offset 2; offset 1 cannot be retrieved from Kafka.

To assess the retained data range, combine:

- `beginningOffsets()` of each partition.
- The result of `offsetsForTimes()`.
- The actual timestamp of the first readable record.
- The topic's retention policy and compaction state.

If the lookup result equals the beginning offset and the first record's timestamp is greater than the requested timestamp, it indicates there are no older records in the current log. However, that alone does not prove retention deleted data; there may simply have been no events written during that time interval.

## 10. Log Compaction and Timestamp Lookup

For topics with log compaction enabled, Kafka can remove older records for the same key during compaction. Offsets of remaining records are not renumbered from 0.

Therefore:

- Some offsets may no longer have a corresponding data record.
- `offsetsForTimes()` can only search within the current log.
- Replay cannot recover older versions of a key removed by compaction.
- If a complete history of all changes is required, a plain compacted topic may not satisfy that requirement.

Topics using `delete` retention, `compact`, or `compact,delete` have different storage characteristics. Verify the retention policy before promising time-based replay capabilities.

## 11. Timestamps Do Not Establish a Global Order

`offsetsForTimes()` looks up independently per partition. If the same timestamp is sent for three partitions, each partition may return a different offset.

You cannot compare those offsets to conclude which record occurred earlier across the entire topic.

Furthermore, record timestamps may not increase monotonically with offset, especially with `CreateTime`:

- Producer clocks drift.
- Events arrive at Kafka out of business chronological order.
- Producers re-send old events.
- Events are produced by different systems.

If global event-time ordering across the topic is needed, the consumer must read data from the partitions and apply a merge strategy using timestamps, watermarks, or business rules. You cannot rely on offsets across partitions to establish a global order.

When querying a time interval, be careful about stopping at the first record whose timestamp exceeds the end time. That is only safe if the system guarantees timestamps never decrease with offset within a partition. If timestamps can go backward, you need to continue scanning under an appropriate policy and filter by event time, or maintain a separate index.

## 12. Replaying a Time Range

Suppose you want to read events within the range:

~~~text
[startTime, endTime)
~~~

One implementation approach is to look up the offset at `startTime` for each partition, seek to those positions, and read and filter records by timestamp until reaching a stop condition.

For each partition:

1. Call `offsetsForTimes(startTime)`.
2. If found, seek to the discovered offset.
3. Poll records.
4. Inspect `record.timestamp()`.
5. Process only records within the desired time interval.
6. Stop the partition according to the defined termination rule.

If timestamps in the partition are guaranteed non-decreasing with offset, `offsetsForTimes(endTime)` can serve as an ending offset boundary for the partition. If timestamps are not monotonic, do not assume a single ending offset covers all records with timestamps earlier than `endTime`. Scan and filter per data policy or design an event-time index.

In particular, if the business timestamp resides in the payload, you must deserialize and filter by that business field. Kafka's record timestamp metadata does not replace the business timestamp.

## 13. CLI: Looking Up Offsets by Timestamp

Some Kafka distributions provide the **kafka-get-offsets** script to look up offsets by time.

Example using epoch milliseconds:

Linux or macOS:

~~~bash
bin/kafka-get-offsets.sh \
  --bootstrap-server localhost:9092 \
  --topic orders \
  --time 1795168800000
~~~

Windows PowerShell:

~~~powershell
.\bin\windows\kafka-get-offsets.bat --bootstrap-server localhost:9092 --topic orders --time 1795168800000
~~~

The `--time` value is a timestamp in milliseconds. Special values `-1` and `-2` typically request the latest and earliest offsets, respectively; check the script's help output for your Kafka version.

The CLI is useful for quickly verifying lookup results. In Java applications, `offsetsForTimes()` retrieves results for multiple partitions and integrates directly with `seek()`.

Do not confuse the latest offset result with the offset of the last record. The end offset is the next position, so if the last record is at offset 100, the end offset is usually 101.

## 14. Committing Offsets After Replay

After seeking to the timestamp-based offset, the consumer holds a new position in client memory. That position does not automatically change the group's committed offset.

Example:

~~~text
Committed offset before replay = 500
Timestamp lookup returns offset = 120
consumer.seek(partition, 120)

Consumer starts reading from offset 120.
Committed offset may remain 500 until the application commits new progress.
~~~

If the consumer restarts before committing, the group may resume from the old committed offset instead of replay offset 120.

Design options:

- Use a dedicated group ID for the replay job so it does not affect the main consumer group.
- Use the existing group and deliberately commit replay progress.
- Store replay checkpoints in a separate job management system.
- After replay, decide explicitly whether to continue from the replay position or return to the main stream.

Do not run a replay on the same group serving production without understanding the impact on committed offsets. A replay job can change the group's read position and cause active consumers to re-read or skip data depending on coordination.

## 15. Isolation Level When Replaying Transactional Data

If a topic contains records written with Kafka transactions, the consumer must choose an appropriate isolation level.

- **read_uncommitted:** can read records from unfinished or aborted transactions, within what the broker exposes.
- **read_committed:** returns only non-transactional records or records belonging to committed transactions; skips records from aborted transactions and does not read past the Last Stable Offset.

If the replay goal is to reconstruct committed business events, `read_committed` should typically be used.

Timestamp lookup and isolation level are two separate concepts. `offsetsForTimes()` finds positions by timestamp; `isolation.level` determines which transactional records are returned on `poll()`.

## 16. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `offsetsForTimes()` returns `null` | No matching record at or after requested timestamp. | Define an explicit end, beginning, or error policy. |
| Result is off by thousands of times | Passed epoch seconds instead of milliseconds. | Use `Instant.toEpochMilli()`. |
| `seek()` reports partition not assigned | Consumer has not assigned or `subscribe()` has not finished rebalancing. | Call `assign()` or `poll()` until assigned, then `seek()`. |
| Restart does not replay from timestamp | Called `seek()` without committing or did not use a separate group. | Design explicit checkpoints and committed offsets. |
| Replay misses old data | Retention or compaction removed records. | Check beginning offsets, record timestamps, and retention policy. |
| Replay has wrong business time | Kafka record timestamp differs from `eventTime` in payload. | Use standardized event time and filter payload or maintain a separate index. |
| Record order incorrect by time | `CreateTime` is non-monotonic or events arrived late. | Do not infer global order from offsets; apply suitable merge/watermarking. |
| Consumer reads uncommitted transactional records | Consumer uses `read_uncommitted`. | Use `read_committed` if only committed data is desired. |
| Main consumer group progress altered | Replay job shared the group ID and committed offsets. | Use a separate group ID or controlled checkpoint coordination. |

## 17. Time-Based Replay Implementation Checklist

Before running replay, verify:

1. Has the input timestamp been converted to epoch milliseconds?
2. Have the time zone and clock source been determined?
3. Do Kafka records use `CreateTime` or `LogAppendTime`?
4. Is the requirement based on Kafka timestamp or payload event time?
5. Have all partitions of the topic been retrieved?
6. Was `offsetsForTimes()` called individually for every partition?
7. Has a policy been defined for `null` results?
8. Have beginning offsets and retention been checked?
9. Has `read_committed` vs. `read_uncommitted` been decided?
10. Is a separate group ID used if replay must not affect the main group?
11. Are checkpoint committing and failure resumption defined?
12. Have non-monotonic timestamps and late-arriving events been accounted for?
13. Is replay speed rate-limited to avoid overloading target systems?
14. Are requested timestamp, partition, found offset, and actual timestamp logged?

## 18. Hands-On Exercises

### Exercise 1: Look Up Offsets per Partition

Create a topic **orders-replay-lab** with three partitions. Send records with different timestamps to each partition.

1. Record the target timestamp in ISO-8601.
2. Convert the timestamp to epoch milliseconds.
3. Build a `TopicPartition -> timestamp` map.
4. Call `offsetsForTimes()`.
5. Print the partition, returned offset, and timestamp.
6. Compare the offsets across the three partitions.
7. Explain why a single common offset cannot be used for the entire topic.

### Exercise 2: Seek and Replay

1. Assign the three partitions to the consumer using `assign()`.
2. Call `offsetsForTimes()` with a target timestamp.
3. Call `seek()` for each partition that has a result.
4. Poll and print records.
5. Disable auto commit.
6. Process a batch and call `commitSync()` upon completion.
7. Restart the consumer and observe the read position from the committed offset.

### Exercise 3: Handle Null Results

Test three timestamps:

- A timestamp earlier than the oldest retained record.
- A timestamp between existing records.
- A timestamp later than the newest record.

Record the results of `offsetsForTimes()` and compare with `beginningOffsets()` and `endOffsets()`. Propose an appropriate policy for each case.

### Exercise 4: CreateTime vs. LogAppendTime

1. Create two lab topics with different timestamp policies if the environment permits.
2. Send records with controlled producer timestamps.
3. Read records and print `record.timestamp()`.
4. Call `offsetsForTimes()` with the same target timestamp.
5. Compare results and explain the difference between producer creation time and broker append time.

### Exercise 5: Time-Bounded Replay

1. Choose `startTime` and `endTime`.
2. Look up the starting offset on each partition.
3. Seek to the starting offsets.
4. Read records and filter by timestamp.
5. Try producing an event with an out-of-order `CreateTime` going backward to see why you cannot always stop at the first record exceeding `endTime`.
6. Propose a scanning or indexing strategy suited to business requirements.

## 19. Self-Check Questions

1. What map type does `offsetsForTimes()` accept?
2. What unit must input timestamps use?
3. What primary information does `OffsetAndTimestamp` contain?
4. Why can `offsetsForTimes()` return `null`?
5. Does `offsetsForTimes()` automatically change the consumer position?
6. Why is it necessary to call `seek()` after finding an offset?
7. Why must each partition be looked up individually?
8. How do `CreateTime` and `LogAppendTime` differ?
9. Why does a Kafka timestamp not necessarily equal the event time inside the payload?
10. How does retention affect replay capability?
11. Why does the committed offset not change automatically after `seek()`?
12. What is the benefit of using a separate group ID when running a replay?
13. How does `read_committed` affect polled data?
14. Why do non-monotonic timestamps complicate replaying a time interval?
15. When no offset is found, which policies can the application choose?

## Conclusion

`offsetsForTimes()` helps find starting offsets by Kafka record timestamp on each partition. Timestamps must be passed in epoch milliseconds; the result is `OffsetAndTimestamp` or `null` if no matching position is found. After lookup, the application must call `seek()` to change the read position.

Time-based replay can only read data still present in the log and depends on the record's timestamp type. `CreateTime` can drift due to producer clocks or delayed events; `LogAppendTime` reflects broker append time. Business timestamps inside payloads are not automatically queried by `offsetsForTimes()`.

When implementing replay, handle `null` explicitly, check retention, select the isolation level, use an appropriate group ID, and commit checkpoints deliberately. With multiple partitions, each partition has its own offsets; global ordering cannot be inferred solely from offsets or timestamps.

## References

- [Apache Kafka 4.2 Java API — KafkaConsumer](https://kafka.apache.org/42/javadoc/org/apache/kafka/clients/consumer/KafkaConsumer.html)

## Key Terms to Remember

| Term | Meaning |
|---|---|
| offsetsForTimes() | Look up offsets by timestamp for each TopicPartition. |
| TopicPartition | Identifies a partition by topic name and partition number. |
| OffsetAndTimestamp | Result containing the offset and timestamp of the matched record. |
| Epoch milliseconds | Number of milliseconds since the Unix epoch. |
| CreateTime | Timestamp attached to a record by the producer. |
| LogAppendTime | Timestamp attached by the broker when appending a record. |
| seek() | Sets the consumer's next read position for an assigned partition. |
| beginningOffsets() | Gets the earliest readable position of a partition. |
| endOffsets() | Gets the exclusive end position of a partition. |
| Retention | Policy for retaining and deleting log data. |
| Log compaction | Mechanism that retains data by key and can remove older records. |
| Replay | Re-reading data from a defined position or point in time. |
| read_committed | Returns only non-transactional records or records from committed transactions. |
| Event time | Business time when the event actually occurred. |
