# Choosing a Starting Point by Time or Business Marker

When replaying Kafka data, the first question is usually: where should the consumer start reading? You can choose by a point in time, such as reading events from 09:00 AM, or by a business marker, such as starting from order `ORD-2048`, a specific event ID, or sequence number 500. These two approaches use different information and cannot substitute for each other.

Kafka stores records by offset within each partition. You can use the timestamp index to find offsets near a point in time, or use known offsets to `seek()` directly. However, Kafka does not automatically search inside JSON payloads or headers by `orderId`/`eventId`; to start at a business marker, the application needs an index or must scan until it encounters that marker. This article shows how to choose a starting point safely with the CLI, Kafka Java Consumer, and Spring Kafka.

## 1. Offsets Are Positions; Timestamps Are Time Marks

Each record is written to a partition and has its own offset within that partition. An offset is a position in the log, not a time and not a topic-wide sequence number.

Example:

| Partition | Offset | Timestamp | Event |
|---:|---:|---|---|
| 0 | 120 | 09:00:02 | `OrderPlaced` |
| 0 | 121 | 09:00:05 | `PaymentAuthorized` |
| 0 | 122 | 09:00:11 | `OrderShipped` |
| 1 | 80 | 09:00:01 | `OrderPlaced` |
| 1 | 81 | 09:00:09 | `OrderCancelled` |

To read from 09:00:07, the consumer must find the corresponding offset separately for partition 0 and partition 1. There is no single offset representing that time across the whole topic.

In Kafka, `offsetsForTimes()` finds the first offset whose timestamp is greater than or equal to the requested timestamp for each partition. Results can differ between partitions. If no matching record exists in a partition, the API returns `null` for that partition.

## 2. Which Timestamp Does Kafka Use to Find Offsets?

Every Kafka record has a timestamp. How the timestamp is stored depends on the topic/broker `message.timestamp.type` configuration:

| Timestamp Type | Meaning |
|---|---|
| `CreateTime` | Uses the timestamp supplied by the producer; if omitted by the producer, the Kafka client typically sets the send time |
| `LogAppendTime` | Broker overwrites the timestamp with the time the record is appended to the log |

`offsetsForTimes()` searches by the Kafka record's timestamp. It does not inspect an `occurredAt` field in a JSON value or an `eventTime` header. If the payload contains a business timestamp but the producer did not pass that timestamp as the Kafka record timestamp, timestamp lookup will not be based on that business field.

For example, an event might contain:

```json
{
  "eventId": "evt-9001",
  "orderId": "ORD-2048",
  "occurredAt": "2026-11-20T09:00:00Z",
  "eventType": "OrderPlaced"
}
```

If the producer sends the record at 09:15 while `occurredAt` is 09:00 without passing a custom timestamp, `CreateTime` may be 09:15. `offsetsForTimes(09:00)` will not necessarily locate the exact record according to the 09:00 business time.

To look up by event time, pass `occurredAt` in epoch milliseconds as the `ProducerRecord` timestamp while using `CreateTime`. If `LogAppendTime` is used, the broker replaces the timestamp with append time; the timestamp index then reflects when Kafka received the record, not the original business time.

## 3. Choosing a Starting Point by Time with the Kafka CLI

`kafka-consumer-groups` supports resetting offsets by timestamp using `--to-datetime`. For example, to move group `order-replay` to the position corresponding to 09:00 on November 20, 2026:

```bash
kafka-consumer-groups.sh --bootstrap-server localhost:9092 \
  --group order-replay \
  --topic orders.events \
  --reset-offsets \
  --to-datetime 2026-11-20T09:00:00.000 \
  --dry-run
```

Inspect the `dry-run` output to verify planned offsets for each partition. If correct, stop all consumers in that group and execute:

```bash
kafka-consumer-groups.sh --bootstrap-server localhost:9092 \
  --group order-replay \
  --topic orders.events \
  --reset-offsets \
  --to-datetime 2026-11-20T09:00:00.000 \
  --execute
```

Then verify the new progress:

```bash
kafka-consumer-groups.sh --bootstrap-server localhost:9092 \
  --describe --group order-replay
```

The reset command modifies the group's committed offsets. It does not read or replay records itself; consumers must restart and resume from the new offsets. The group must have no active consumers when performing the reset. Always run `--dry-run` before `--execute`, especially when operating on groups serving production.

Supported date-time formats depend on the Kafka version. Use the format documented by `kafka-consumer-groups.sh --help` for your deployed version and confirm the timezone used by the CLI environment. If the timezone is ambiguous, use the Java API with epoch milliseconds converted explicitly from UTC to avoid off-by-hours resets.

## 4. `offsetsForTimes()` in the Kafka Java Consumer

The Kafka Java Consumer provides the API:

```java
Map<TopicPartition, OffsetAndTimestamp> offsetsForTimes(
        Map<TopicPartition, Long> timestampsToSearch)
```

The application passes timestamps in milliseconds per partition. The result contains an `OffsetAndTimestamp` if a matching record is found; if no record has a timestamp greater than or equal to the search mark, the value for that partition is `null`.

Example using manual assignment to clearly show finding offsets per partition:

```java
import java.time.Instant;
import java.util.HashMap;
import java.util.List;
import java.util.Map;

import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.clients.consumer.OffsetAndTimestamp;
import org.apache.kafka.common.TopicPartition;

List<TopicPartition> partitions = List.of(
        new TopicPartition("orders.events", 0),
        new TopicPartition("orders.events", 1),
        new TopicPartition("orders.events", 2));

long startTimeMs = Instant.parse("2026-11-20T09:00:00Z").toEpochMilli();

try (KafkaConsumer<String, String> consumer = new KafkaConsumer<>(props)) {
    // This example manually assigns partitions; it does not use group subscription/rebalance.
    consumer.assign(partitions);

    Map<TopicPartition, Long> timestamps = new HashMap<>();
    for (TopicPartition partition : partitions) {
        timestamps.put(partition, startTimeMs);
    }

    Map<TopicPartition, OffsetAndTimestamp> offsets =
            consumer.offsetsForTimes(timestamps);

    for (TopicPartition partition : partitions) {
        OffsetAndTimestamp match = offsets.get(partition);
        if (match != null) {
            consumer.seek(partition, match.offset());
            System.out.printf("%s -> offset %d at %d%n",
                    partition, match.offset(), match.timestamp());
        } else {
            // No records from the requested timestamp onward: choose end of log.
            consumer.seekToEnd(List.of(partition));
            System.out.printf("%s -> no matching timestamp; seek to end%n",
                    partition);
        }
    }

    // After seeking, start polling and processing records.
    ConsumerRecords<String, String> records = consumer.poll(Duration.ofMillis(500));
    process(records);
}
```

This is a skeleton example; `props` needs bootstrap servers, deserializers, and appropriate consumer configurations, while `process` is implemented by the application. For partitions without a timestamp match, the example chooses `seekToEnd()` to avoid reading data prior to the requested mark. Other applications might skip the partition, raise an error, or use an agreed fallback. Do not default to `earliest`, as that could unintentionally replay the entire history.

### Notes on Assignment and Subscription

The example above uses `assign()` to explicitly assign partitions. When using `subscribe()` with automatic consumer group balancing, wait until partitions are assigned before calling `seek()`:

```java
consumer.subscribe(List.of("orders.events"));

while (consumer.assignment().isEmpty()) {
    consumer.poll(Duration.ofMillis(100));
}

// Here, retrieve assignment, call offsetsForTimes(), then seek()
// on the consumer thread before processing records returned in subsequent polls.
```

In real applications, avoid processing a batch returned during the `poll()` used to finish assignment before applying the new starting position. You can discard the initial batch, call `seek()` immediately on the consumer thread, and then process data from the chosen position.

Never call `seek()`, `poll()`, or `offsetsForTimes()` from another worker thread. `KafkaConsumer` is not thread-safe, and read-position control must execute on the consumer's owning thread.

## 5. Handling `null` Results and Retained Data Limits

`offsetsForTimes()` can return `null` for a partition if no record meets the timestamp condition. Common causes:

- The target time is after the newest record's timestamp in the partition.
- The partition is empty.
- Matching data was deleted by retention.
- Record timestamps do not reflect the business time the application is looking for.

Check `beginningOffsets()` and `endOffsets()` to understand the readable offset bounds:

```java
Map<TopicPartition, Long> beginnings = consumer.beginningOffsets(partitions);
Map<TopicPartition, Long> ends = consumer.endOffsets(partitions);

for (TopicPartition partition : partitions) {
    System.out.printf("%s beginning=%d end=%d%n",
            partition, beginnings.get(partition), ends.get(partition));
}
```

`beginningOffsets` is the earliest readable offset in the current log state; `endOffsets` is the end of the log representing the next offset to write/read. Values can change as producers write more data or retention/compaction runs. Offsets are not renumbered sequentially after compaction, so gaps may exist between remaining offsets.

If the target time predates retained data, the consumer can only start from the remaining log. Kafka cannot recover records deleted by retention without another storage source.

## 6. Choosing a Starting Point by Business Marker

A business marker can be:

- `eventId`: unique identifier of an event.
- `orderId` or `accountId`: entity identifier where processing should begin.
- `sequenceNumber` or `aggregateVersion`: business sequence number of an entity.
- `causationId`: ID of the event/command that caused the current change.
- A checkpoint previously saved by the application.

Kafka has no API to search arbitrarily inside payloads or headers. Brokers locate records by partition and offset; they do not execute queries like `WHERE orderId = ...` over JSON values. Therefore, to start from a marker, you must translate the marker into a Kafka position you can `seek()` to.

Three common approaches:

1. **Partition and offset already known:** directly call `consumer.seek(partition, offset)`.
2. **External index available:** maintain a mapping `eventId -> topic, partition, offset` or `businessKey -> checkpoint`, and look up the offset before replaying.
3. **Only business key/sequence known:** start from the nearest checkpoint or offset and scan records until encountering the target marker.

Example when the marker is known to correspond to partition 1, offset 8450:

```java
TopicPartition partition = new TopicPartition("orders.events", 1);
consumer.assign(List.of(partition));
consumer.seek(partition, 8450L);
```

If the marker is `eventId=evt-9001` but the offset is unknown, the application must query an index or scan records. You cannot call `seek("evt-9001")` because Kafka does not support seeking directly by value or header.

## 7. Maintaining an Event ID Index or Business Checkpoint

For workloads that frequently replay by event ID, an index can be stored in a database:

| event_id | topic | partition_id | offset | created_at |
|---|---|---:|---:|---|
| `evt-9001` | `orders.events` | 1 | 8450 | `2026-11-20T09:00:00Z` |
| `evt-9002` | `orders.events` | 0 | 1932 | `2026-11-20T09:01:12Z` |

When the producer receives metadata from a successful send, the application can store the topic, partition, and offset alongside the event ID in the index. Writing an event to Kafka and writing the index to a database are not automatically atomic; if the index is mandatory, design an outbox, retry/reconciliation, or an independent indexing pipeline to avoid missing mappings.

The index must respect the Kafka data lifecycle. Offsets do not change numbers after compaction, yet the record at that offset may no longer exist; retention can delete entire segments containing records. Before replaying, verify the offset still lies within readable data bounds and handle cases where records were compacted or deleted.

Another option is publishing periodic checkpoints by business key or sequence number to a separate compacted topic. Consumers can read the checkpoint to locate the latest safely processed position. Checkpoints must be updated consistently with side effects and offset commits; if a checkpoint advances ahead of business processing, replay can skip work.

## 8. Finding by Sequence Number or Entity Version

If each entity has an increasing sequence, consumers can use sequence numbers to determine starting points more accurately than timestamps. For example, events for `account-42` have versions 100, 101, 102. To replay from version 102:

1. Use `accountId` as the Kafka key so events for the same account land in the same partition.
2. Save checkpoints mapping `accountId + version` to the nearest partition/offset.
3. Look up the checkpoint for version 102.
4. `seek()` to the corresponding offset and validate `accountId` and version in the payload.
5. If the index only points near or before version 102, scan forward until encountering that version.

Do not assume sequence numbers of different entities can be compared globally. Version 102 of account A did not necessarily occur before or after version 102 of account B. Kafka ordering remains per-partition; business sequences must have an explicit scope.

If data can arrive late, business timestamps do not increase monotonically with offset. An event created at 09:00 may reach Kafka after a 09:05 event. In that case, timestamp lookup only locates a starting point near the mark; to reconstruct accurately by event time, the consumer must read and filter by the business field, or use an index/changelog built by event time.

## 9. Time Lookup Does Not Mean Exact Time-Window Filtering

`offsetsForTimes()` selects starting offsets by Kafka record timestamp. It does not automatically stop the consumer at an ending timestamp.

To replay the interval `[startTime, endTime)`, you must:

1. Find the starting offset for `startTime` on each partition.
2. Capture `endOffsets` at replay startup to create a snapshot upper bound of data to read, if the goal is processing only data already present at start time.
3. Read records and inspect the timestamp or business event-time field per business rules.
4. Stop upon reaching the partition's snapshot end offset, rather than stopping immediately at the first record with timestamp greater than `endTime` if timestamps can arrive out of offset order.

If the timestamp is producer-assigned `CreateTime` and can be out of order, a record with timestamp after `endTime` might precede a late-arriving record whose timestamp belongs inside the replay window. Stopping at the first record past `endTime` would miss the late event. Read up to the snapshot end offset and filter per record, or rely on a verified monotonic timestamp guarantee.

If the timestamp type is `LogAppendTime`, timestamps usually reflect broker append order within a partition better, yet still do not represent the original business occurrence time. Choose the timestamp aligned with the question being answered.

## 10. How `seek()`, `auto.offset.reset`, and Resetting Group Offsets Differ

These three mechanisms are often confused:

| Mechanism | Effect | When to Use |
|---|---|---|
| `consumer.seek(tp, offset)` | Changes read position in the current consumer | Controlled replay within a single run |
| `auto.offset.reset` | Picks a position when a group has no valid committed offset or committed offset is no longer in log | Defines default behavior at start or when offsets are out of range |
| `kafka-consumer-groups --reset-offsets` | Changes committed offsets of a consumer group | Resets group progress so future runs resume from a new point |

`auto.offset.reset=earliest` does not pull a group that already has valid committed offsets back to the start of the topic. If the group has valid offsets, the consumer continues from them. To replay an existing group, use `seek()` or intentionally reset committed offsets.

`seek()` does not commit the new position automatically. If an application seeks to an old offset and stops before committing new progress, the next run may return to the previous committed offset. To persist the replay position across restarts, commit appropriate offsets after successful processing or use the CLI to reset group offsets.

## 11. Resetting by Offset or Timestamp Using the CLI

Beyond `--to-datetime`, the Kafka CLI supports other position selectors:

| Option | Meaning |
|---|---|
| `--to-earliest` | Set to the earliest retained offset |
| `--to-latest` | Set to the current end of log |
| `--to-offset N` | Set to offset N for selected partitions |
| `--to-datetime ...` | Find offset by timestamp |
| `--shift-by N` | Shift current committed offset forward/backward by N positions |
| `--by-duration ...` | Pick position by duration backward from now, if supported by CLI version |

Example resetting only partition 1 to offset 8450 (verify partition selection syntax for your CLI version):

```bash
kafka-consumer-groups.sh --bootstrap-server localhost:9092 \
  --group order-replay \
  --topic orders.events:1 \
  --reset-offsets --to-offset 8450 --dry-run
```

Once output is verified, re-run with `--execute`. Offsets are set per partition; do not apply a single offset across the entire topic if partitions have different progress.

Always check `--help` for your exact Kafka version before using `topic:partition` syntax, `--by-duration`, or datetime formats. Options can differ across versions.

## 12. Spring Kafka: Seeking by Timestamp or Checkpoint

Spring Kafka provides `ConsumerSeekAware` so a listener can request seeks when partitions are assigned. Skeleton example:

```java
@KafkaListener(topics = "orders.events", groupId = "order-replay")
public class OrderReplayListener implements ConsumerSeekAware {

    private final long startTimeMs =
            Instant.parse("2026-11-20T09:00:00Z").toEpochMilli();

    @Override
    public void onPartitionsAssigned(
            Map<TopicPartition, Long> assignments,
            ConsumerSeekCallback callback) {

        assignments.keySet().forEach(partition ->
                callback.seekToTimestamp(partition.topic(),
                        partition.partition(), startTimeMs));
    }

    @KafkaHandler
    public void listen(ConsumerRecord<String, String> record) {
        process(record);
    }
}
```

This is an illustrative example of Spring Kafka's seek API; class structure, method annotations, and callbacks may need adjustment depending on your Spring Kafka version. `seekToTimestamp` uses the Kafka record's timestamp and does not search for an `occurredAt` field inside the payload. If seeking by business marker is needed, query an index first and call `callback.seek(topic, partition, offset)`.

When using a listener container, never call `KafkaConsumer.seek()` directly from a business thread. Use `ConsumerSeekCallback` or container seek hooks so execution occurs on the consumer thread at the right lifecycle point. On partition rebalance, the callback runs again for new assignments; seek logic must distinguish between one-time initialization and every reassignment.

## 13. Safe Replay Workflow

Before replaying data, define scope and impact:

1. Determine whether replay targets Kafka record time, event time, event ID, entity version, or checkpoint.
2. Identify affected topics, partitions, and groups.
3. Check retention, compaction, and offset bounds to verify data still exists.
4. Prefer creating a separate replay group if you must avoid changing production consumer progress.
5. Determine offsets by timestamp or by querying a business marker index.
6. For CLI resets, stop the group, run `--dry-run`, verify each partition, and only then `--execute`.
7. Ensure the replay consumer is idempotent or writes to an isolated target to prevent duplicate side effects.
8. Monitor lag, replay rate, errors, and broker/downstream resources.
9. After replay, persist new checkpoints and verify business outcomes.

If replay could re-send emails, create orders, charge money, or call external APIs, enable safe replay mode or suppress unwanted side effects. Resetting offsets only changes the read position; it understands nothing about business semantics and does not protect downstream systems from duplicate processing.

## 14. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `offsetsForTimes()` returns `null` | No record at or after that mark, empty partition, or mismatched timestamp | Check beginning/end offsets and define a clear fallback |
| Timezone offset mismatch during replay | CLI/JVM timezone differs from assumption | Use UTC and epoch milliseconds; verify dry-run results |
| Replay misses expected business time | Kafka timestamp reflects send/append time rather than `occurredAt` | Attach event time as record timestamp with `CreateTime` or filter by payload/index |
| `auto.offset.reset=earliest` does not read from start | Group already has valid committed offsets | Use `seek()` or reset committed offsets |
| CLI reset reports active group | Consumer members remain in the group | Stop all instances using that group, then re-run dry-run/execute |
| After `seek()`, restart reads old position | Seek position was never committed | Commit new progress after processing or reset group offsets |
| Cannot find event ID via Kafka CLI | Kafka does not index payloads/headers by event ID | Use an external index or scan from a known checkpoint/offset |
| Offset in index has no record | Retention/compaction removed data at that position | Check offset bounds and keep the index synchronized with retention |
| Stopping at end timestamp misses late events | Timestamps do not increase monotonically with offset | Read to snapshot end offset and filter each record by event time |

## 15. Design Checklist for Time- and Business-Marker Replay

- Clearly distinguish whether the target timestamp is `CreateTime`, `LogAppendTime`, or a payload event-time field.
- Standardize timezones and millisecond units.
- Look up offsets individually per partition.
- Handle `null` from `offsetsForTimes()` with an explicit policy.
- Check `beginningOffsets`/`endOffsets` and retention limits.
- Use stable keys when per-entity ordering is needed.
- Maintain an event ID/checkpoint mapping to partition and offset when exact marker-based replay is needed.
- Account for indexes pointing to records already removed by compaction or retention.
- Do not confuse `seek()` with group offset commits.
- Use a separate replay group if production progress must remain untouched.
- Run CLI resets with `--dry-run` before `--execute` and stop the group first.
- Guard side effects via idempotency, deduplication, or isolated outputs.
- When filtering a time window, handle timestamps arriving out of offset order.

## 16. Takeaways

Choosing a starting point by time uses the timestamp index and `offsetsForTimes()` or `--to-datetime`; the result is a per-partition offset based on the Kafka record timestamp. Choosing by business marker requires knowing the partition/offset from a checkpoint or index, or scanning records to find the event ID, business key, or sequence number. Kafka does not query payloads or headers directly by business marker.

`seek()` changes the current consumer's read position; `auto.offset.reset` applies only when no valid committed offset exists; `--reset-offsets` alters a group's committed progress. Before replaying, verify timestamp semantics, timezones, retention, compaction, offset bounds, and downstream side effects. A sound replay plan picks the right starting point, preserves unrelated group progress, and safely handles re-read records.
