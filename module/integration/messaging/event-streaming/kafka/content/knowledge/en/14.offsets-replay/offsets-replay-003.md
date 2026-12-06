# seek, seekToBeginning, and seekToEnd

A Kafka consumer maintains a separate read position for each partition. When you need to replay data, skip a backlog, or resume from an application-determined offset, the Java Kafka Consumer provides three key APIs: `seek()`, `seekToBeginning()`, and `seekToEnd()`.

These APIs modify the read position within the current consumer instance. They do not duplicate records, do not alter record ordering in the partition, and do not automatically write a new committed offset for the consumer group. To ensure the new position is used after the consumer restarts, the application must commit the appropriate offset or manage offsets via a separate mechanism.

## 1. Position, Committed Offset, and Partition Offset

Before calling `seek`, distinguish three concepts:

| Concept | Meaning | Example |
|---|---|---|
| Consumer position | The next offset the consumer will read in the current session | After reading up to offset 41, position is typically 42 |
| Committed offset | The next position saved by the group to recover when the consumer restarts | Group commits 42, so on next startup it resumes from 42 |
| Partition end offset | The current end boundary of readable data according to the isolation level | Partition has end offset 1000 |

Position changes as the consumer reads records or when the application calls `seek`. Committed offset is the progress persisted for the group. The two values can differ: the consumer may have read up to position 100 while having committed only 90; if the process stops, the group may re-read from 90.

Offsets are scoped per topic-partition. A topic with multiple partitions does not have a single global offset. If you want to replay multiple partitions, the application must determine the position separately for each partition.

```mermaid
flowchart LR
    A[Consumer poll] --> B[Position advances with received records]
    B --> C[Application processes records]
    C --> D[Commit next offset]
    D --> E[__consumer_offsets]
    F[Consumer restarts] --> E
    E --> G[Recover from committed offset]
```

Committed offset normally represents the **next offset to read**, not the last processed offset. If record offset 41 is processed successfully, the consumer typically commits 42.

## 2. `seek()`: Setting the Read Position to a Specific Offset

`seek(TopicPartition, long)` sets the consumer's position for the specified partition. The next `poll()` will fetch data starting from that offset, provided the offset is still valid and readable.

For example, to re-read from offset 120 of partition 0:

```java
TopicPartition partition = new TopicPartition("orders.events", 0);

consumer.assign(List.of(partition));
consumer.seek(partition, 120L);

ConsumerRecords<String, String> records =
    consumer.poll(Duration.ofSeconds(1));
```

`seek` may only be called for partitions that the consumer currently owns (has been assigned). If called for an unassigned partition, `KafkaConsumer` throws `IllegalStateException`. The offset must be non-negative; an offset outside the log range can lead to `OffsetOutOfRangeException` when the consumer attempts to read.

### `seek` Does Not Auto-Commit Offsets

After `seek(partition, 120)`, the position in the current consumer is set to 120. If the group previously committed 500, the committed offset remains 500 until the application commits a new position. If the consumer restarts before committing, the group may recover from 500 and ignore the seek to 120.

To persist the new position for subsequent restarts, commit the position after processing the data according to an appropriate policy:

```java
consumer.seek(partition, 120L);

ConsumerRecords<String, String> records =
    consumer.poll(Duration.ofSeconds(1));

process(records);
consumer.commitSync();
```

The code above is only suitable if `process(records)` completed safely and the consumer only commits offsets corresponding to processed data. With asynchronous processing or multiple partitions, commit an explicit offset map per partition and commit only the contiguous completed prefix.

If `enable.auto.commit=true`, Kafka may periodically auto-commit the current position. When replay requires exact control, disable auto commit and manage commits manually to avoid accidentally saving a position that does not reflect business processing results.

## 3. `seekToBeginning()`: Reading from the Start of Retained Log

`seekToBeginning(Collection<TopicPartition>)` sets the position of the specified partitions to the earliest offset currently available to read.

```java
Set<TopicPartition> partitions = consumer.assignment();
consumer.seekToBeginning(partitions);
```

Do not assume "beginning" is always offset 0. Kafka may have deleted older segments via retention or removed older records via log compaction. If a partition currently has data starting from offset 250, `seekToBeginning()` moves the consumer to the earliest available position, such as 250.

Offsets in a log can have gaps due to compaction or transactions. Therefore, after seeking to the beginning, the first record the consumer receives does not necessarily have offset 0 or equal the previous offset plus one.

### When to Use `seekToBeginning()`?

- Rebuilding a projection or read model from retained events.
- Running a replay consumer in a separate group to inspect or regenerate data.
- Replaying partitions in a lab environment to observe processing behavior.
- Recovering local state when the application has an explicit rebuild procedure.

Do not call `seekToBeginning()` unconditionally after every rebalance. If a consumer is reassigned partitions in an active group, rewinding can cause all historical data to be reprocessed and produce duplicate side effects.

## 4. `seekToEnd()`: Skipping Backlog and Starting at the End of the Log

`seekToEnd(Collection<TopicPartition>)` sets the position of the specified partitions to the end offset at the time the consumer resolves that position. Once the position is set, the consumer will receive records written after this boundary.

```java
Set<TopicPartition> partitions = consumer.assignment();
consumer.seekToEnd(partitions);

ConsumerRecords<String, String> newRecords =
    consumer.poll(Duration.ofSeconds(1));
```

The `seekToEnd()` API can resolve the end offset lazily: the actual offset is fetched when the consumer needs the position, such as during the next `poll()` or when calling `position()`. If you need to capture an exact boundary to log or reuse, fetch end offsets with `endOffsets()` and call `seek()` with those values.

### Example: Capturing the End Offset Boundary

```java
Set<TopicPartition> partitions = consumer.assignment();
Map<TopicPartition, Long> endOffsets = consumer.endOffsets(partitions);

for (Map.Entry<TopicPartition, Long> entry : endOffsets.entrySet()) {
    consumer.seek(entry.getKey(), entry.getValue());
}
```

When using `isolation.level=read_committed`, the end offset visible to the consumer is bounded by the Last Stable Offset (LSO) if transactions are open. A `read_uncommitted` consumer can see a wider range of data. Therefore, the `seekToEnd()` boundary depends on isolation level and transaction state and should not be mechanically equated with the leader's physical log end offset.

### When to Use `seekToEnd()`?

- Skipping an old backlog when starting a consumer dedicated to receiving only new data.
- Starting a monitoring stream from the current moment.
- Bypassing historical data in an intentional run.

If a new group should only receive events produced after the application starts, you can use a dedicated group ID and configure `auto.offset.reset=latest`. `seekToEnd()` is useful when the application wants to actively set positions for already assigned partitions.

## 5. Comparing the Three APIs

| API | Read Position Set To | Typical Scenario | Key Caveats |
|---|---|---|---|
| `seek(tp, offset)` | Specific offset specified by the application | Replaying from a checkpoint or saved offset | Offset must be valid and partition must be assigned |
| `seekToBeginning(partitions)` | Earliest available offset of each partition | Rebuilding or replaying historical data | Not guaranteed to start at 0 due to retention/compaction |
| `seekToEnd(partitions)` | Current end offset per isolation level | Skipping backlog, receiving only new data | Position may be resolved lazily; use `endOffsets()` if an exact snapshot is needed |

All three APIs change only the position in the current consumer. They do not modify topic contents and do not automatically update committed offsets in `__consumer_offsets`.

## 6. Prerequisite: Partitions Must Be Assigned

`KafkaConsumer` only allows seeking on partitions that the consumer owns. There are two common ways to own partitions:

- `assign(Collection<TopicPartition>)`: the application specifies partitions manually; the consumer does not participate in automatic group partition assignment.
- `subscribe(Collection<String>)`: the consumer joins a group and Kafka distributes partitions via the coordinator/assignor; assignment becomes available after the consumer polls and completes group joining.

With `subscribe()`, calling `consumer.assignment()` immediately after `subscribe()` usually returns an empty set because the group has not yet completed assignment. Wait for `poll()` and use `ConsumerRebalanceListener.onPartitionsAssigned()` to seek on newly assigned partitions.

Example of a group-managed consumer needing to replay a specific offset once per partition:

```java
Map<TopicPartition, Long> replayTargets = loadReplayOffsets();
Set<TopicPartition> pendingReplay = new HashSet<>(replayTargets.keySet());

consumer.subscribe(List.of("orders.events"), new ConsumerRebalanceListener() {
    @Override
    public void onPartitionsAssigned(Collection<TopicPartition> partitions) {
        for (TopicPartition partition : partitions) {
            if (pendingReplay.remove(partition)) {
                Long target = replayTargets.get(partition);
                if (target != null) {
                    consumer.seek(partition, target);
                }
            }
        }
    }

    @Override
    public void onPartitionsRevoked(Collection<TopicPartition> partitions) {
        // Safely commit processed offsets and flush state if needed.
    }
});
```

`loadReplayOffsets()` is an application method that reads a prepared checkpoint. This example seeks only once for partitions in the replay list; it does not rewind whenever partitions are reassigned after normal rebalances. If the application needs replay under a different policy, clearly define when and to which partitions seeking applies.

## 7. How Does `auto.offset.reset` Relate to Seek?

`auto.offset.reset` determines how the consumer selects an initial position when the group has no valid committed offset or the offset has fallen outside the retained log range. Common values:

| Value | Behavior when an offset reset is needed |
|---|---|
| `earliest` | Start from the earliest available offset |
| `latest` | Start from the current end offset |
| `none` | Throw an error if no valid committed offset is found |

Example:

```properties
group.id=order-replay
enable.auto.commit=false
auto.offset.reset=earliest
```

`auto.offset.reset` does not run on every consumer startup. If the group has a valid committed offset, the consumer continues from that offset. If the application calls `seek()`, the position is set per the seek instruction; the reset policy only comes into play when the consumer needs to re-initialize position due to missing or out-of-range offsets.

If data has passed retention, the committed offset may precede the current beginning offset. When the consumer attempts to read from an offset that no longer exists, Kafka applies the reset policy if configured as `earliest`/`latest`, or raises an error with `none`. Setting `earliest` cannot recover data deleted by retention.

## 8. Committing After Seek and Replay

Seek changes only the local position. Once replay processing succeeds, the application must decide whether to update the group's committed offset.

For example, a group has committed offset 500. The application seeks to 200, reprocesses 200 through 249, and commits 250. On restart, the group resumes from 250. Without committing, a restart may fall back to 500 and not continue the replay.

```mermaid
sequenceDiagram
    participant C as Consumer
    participant K as Kafka
    participant O as __consumer_offsets
    C->>O: Read committed offset = 500
    C->>K: seek(partition, 200)
    C->>K: poll from offset 200
    K-->>C: Records 200..249
    C->>C: Successfully process 200..249
    C->>O: commit offset 250
    Note over C,O: Subsequent restart resumes from 250
```

Committing offsets too early can cause missed processing; committing too late can cause redelivery. For replays with side effects, idempotency or a separate consumer group is required to avoid altering the progress of production consumers.

## 9. Safe Replay Using a Separate Consumer Group

If the goal is to re-run data to rebuild reports, investigate bugs, or create a new projection, the safe approach is typically creating a separate group ID rather than rewinding a group serving production.

Example:

```properties
group.id=orders-rebuild-2026-11
auto.offset.reset=earliest
enable.auto.commit=false
isolation.level=read_committed
```

The new group has independent committed offsets. It can read data from the start of the retained log without altering the offsets of `payment-service` or `notification-service`.

When replaying, consider:

- Are the consumer's side effects safe to execute again?
- Is the target database a dedicated projection or existing production data?
- Have events passed retention or undergone compaction?
- Does the consumer need to preserve ordering by key/partition?
- Will replay speed overload brokers and downstream systems?
- Do checkpoints need to be saved to resume replay after a process stops?

Do not use a production group to replay all data without a rollback plan and side-effect controls. A separate consumer group isolates reading progress, but does not automatically isolate databases or external services called by the consumer.

## 10. Replaying from a Specific Offset or Point in Time

When the offset is known, use `seek(tp, offset)`. If only a timestamp is known, use `offsetsForTimes()` to find the first offset with a timestamp greater than or equal to the target time and seek to that offset.

```java
Map<TopicPartition, Long> timestamps = Map.of(
    partition, Instant.parse("2026-11-20T10:00:00Z").toEpochMilli()
);

Map<TopicPartition, OffsetAndTimestamp> offsets =
    consumer.offsetsForTimes(timestamps);

OffsetAndTimestamp match = offsets.get(partition);
if (match != null) {
    consumer.seek(partition, match.offset());
}
```

If `offsetsForTimes()` returns `null` for a partition, there is no matching offset for the requested timestamp in the remaining data. The application must decide whether to skip the partition, seek to end/beginning, or raise an error; do not default blindly to offset 0.

The timestamp used in lookup depends on the timestamp type and record data. If the topic uses `LogAppendTime`, the timestamp reflects when the broker appended the record; if it uses `CreateTime`, it reflects the timestamp sent by the producer. This affects the semantics of time-based replay.

## 11. Spring Kafka: Performing Seek from a Listener

Spring Kafka provides `ConsumerSeekAware` so a listener can receive callbacks and control seeks on the container-managed consumer. This is an appropriate option when repositioning reads within a `@KafkaListener`.

Illustrative example seeking to beginning once when the listener receives its initial assignment:

```java
@Component
public class OrderReplayListener implements ConsumerSeekAware {

    private final Set<TopicPartition> pendingInitialReplay;

    public OrderReplayListener(ReplayPlan replayPlan) {
        this.pendingInitialReplay = ConcurrentHashMap.newKeySet();
        this.pendingInitialReplay.addAll(replayPlan.partitions());
    }

    @Override
    public void registerSeekCallback(ConsumerSeekCallback callback) {
        // Container registers the callback used for seeking.
    }

    @Override
    public void onPartitionsAssigned(
            Map<TopicPartition, Long> assignments,
            ConsumerSeekCallback callback) {

        for (TopicPartition partition : assignments.keySet()) {
            if (pendingInitialReplay.remove(partition)) {
                callback.seekToBeginning(
                    partition.topic(), partition.partition());
            }
        }
    }

    @KafkaListener(topics = "orders.events", groupId = "orders-replay")
    public void listen(String event) {
        // Process event according to replay policy.
    }
}
```

`ReplayPlan` is an application-defined configuration supplying the list of partitions to replay at startup. Do not re-add all partitions to this set on every rebalance. The `ConsumerSeekAware` API and callback signatures can vary across Spring Kafka versions, so verify against your project's library version.

Another option is using `ConsumerSeekCallback.seek(topic, partition, offset)` to set a specific offset. For seeking outside the poll thread, Spring Kafka provides the callback so the container executes the seek on the proper thread; do not directly call methods on a container-managed `KafkaConsumer` from an arbitrary application thread.

## 12. Common Mistakes When Using Seek

| Symptom | Possible Cause | Resolution |
|---|---|---|
| `IllegalStateException` on seek | Partition is not assigned to the consumer | Wait for `poll()`/assignment or use `assign()` before seeking |
| Consumer still resumes from old offset after restart | Seek changed position without committing the new offset | Commit offsets after replay processing succeeds |
| `OffsetOutOfRangeException` | Offset is outside retained data bounds | Check beginning/end offsets and reset policy |
| Replay produces duplicate side effects | Consumer reprocessed already applied events | Use a separate group, inbox/dedup, or separate target projection |
| Consumer misses new data when using `seekToEnd` | End offset was resolved lazily or boundary was not explicitly recorded | Capture `endOffsets()` and seek to specific offsets when an exact boundary is required |
| Consumer re-reads all data after every rebalance | `seekToBeginning()` called unconditionally in assignment callback | Apply replay only once or per explicit checkpoint |
| Cannot replay very old events | Retention deleted data or compaction removed older records | Check retention/compaction; use an archive if long-term storage is needed |
| `read_committed` consumer sees fewer records | LSO is lower than log end due to open transactions or aborted records | Check transaction state and isolation level |

## 13. Hands-On Exercise: Comparing seek, Beginning, and End

Create a test topic `orders.events` with two partitions and send several records keyed by `orderId`. Use a separate consumer group to practice:

1. Call `assign()` for partition 0 and `seek(partition, 3)`; verify the first record read starts at offset 3 if that offset still exists.
2. Call `seekToBeginning()` and verify the consumer re-reads from the earliest retained offset.
3. Call `seekToEnd()`; once the position is resolved, send new records and verify the consumer receives data produced after the end boundary.
4. Use `endOffsets()` to capture the boundary, call `seek()` to that offset, and compare with `seekToEnd()`.
5. Commit offsets after a batch, stop the consumer, then restart it to verify the committed offset.
6. Try seeking to an offset smaller than the beginning offset to observe error/reset behavior under `auto.offset.reset`.
7. Create a new group ID with `auto.offset.reset=earliest` and compare it with a group that already has committed offsets.
8. Try `isolation.level=read_committed` on a topic with a transactional producer to observe the effect of LSO.

Run experiments in a lab environment. Do not seek a production group to the beginning of a topic or commit new offsets without evaluating the impact on active consumers.

## 14. Checklist Before Replaying in Production

- Clearly identify the group ID and partitions to replay.
- Record current committed offsets to allow comparison or progress restoration.
- Confirm target offsets remain within retained data bounds.
- Choose `read_committed` or `read_uncommitted` per transaction requirements.
- Assess side effects and ensure the consumer is idempotent.
- Prefer a dedicated replay group when rebuilding or inspecting historical data.
- Disable auto commit when exact replay boundary control is required.
- Commit offsets only after corresponding data is successfully processed.
- Monitor consumer lag, throughput, disk/network, and downstream load during replay.
- Have a plan for stopping replay, resuming from checkpoints, and handling failed records.

`seek()` lets you set an exact read position; `seekToBeginning()` moves the consumer to the earliest available log position; `seekToEnd()` skips backlog to start at the end of the log per the isolation level. All three only control the current consumer's position. For durable replay across restarts, commit offsets deliberately, manage assignments properly, and protect business logic from duplicate side effects.
