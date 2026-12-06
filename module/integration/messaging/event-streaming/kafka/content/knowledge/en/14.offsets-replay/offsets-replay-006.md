# Replaying with a New Group and Protecting Active Consumers

Kafka stores reading progress by consumer group, topic, and partition. Therefore, an application can read the same topic using multiple independent groups: the production consumer continues processing from its own offsets, while a replay consumer uses a different group ID to re-read data from the beginning or from a chosen mark.

This approach fits when you need to rebuild a read model, regenerate analytics data, validate new processing logic, or run a backfill. The key point is creating a dedicated group for the replay run and controlling its impact on downstream systems. Do not share a group ID with active consumers when the goal is an independent re-read.

## 1. Offsets Are Stored Separately per Consumer Group

Kafka does not store a single offset for a topic. Reading progress is stored by the combination:

`(group.id, topic, partition)`

For example, topic `orders` has three partitions and two consumer groups:

| Group | orders-0 | orders-1 | orders-2 |
|---|---:|---:|---:|
| `orders-service` | 1200 | 980 | 1500 |
| `orders-replay-run-01` | 0 | 0 | 0 |

Both groups read the same partitions but maintain independent offsets. The replay consumer can start from older data while the production consumer continues from its checkpoint.

~~~mermaid
flowchart TB
    T["Topic: orders<br/>Partition 0, 1, 2"]
    T --> P["Consumer group: orders-service"]
    T --> R["Consumer group: orders-replay-run-01"]
    P --> PO["Production offsets<br/>1200 / 980 / 1500"]
    R --> RO["Replay offsets<br/>earliest retained offsets"]
    PO --> DB["Production database"]
    RO --> RE["Replay target / staging"]
~~~

Group offsets are stored in the internal topic `__consumer_offsets`. Committing offsets in one group does not overwrite offsets of another group.

This allows running replays independently, but it also means both groups can execute side effects against an external system simultaneously. Offset independence does not automatically create database, API, or business data independence.

## 2. Why Use a New Group ID for Replay?

Suppose the production consumer is using:

~~~properties
group.id=orders-service
~~~

If you create a replay consumer that also uses `orders-service`, Kafka treats it as another member of the same group. The consumers will divide partitions via assignment. The replay consumer could take over some partitions, causing production consumers to lose assignments or triggering rebalances. It does not create an independent read stream.

Instead, use a dedicated group:

~~~properties
group.id=orders-replay-run-01
auto.offset.reset=earliest
enable.auto.commit=false
~~~

Since the new group has no committed offsets yet, `auto.offset.reset=earliest` directs the consumer to start from the earliest retained offset of each partition. The production consumer continues using the offsets of `orders-service`.

| Choice | Behavior | Appropriate When |
|---|---|---|
| Same production group ID | Shares partitions and offsets with production consumers | Scaling out consumers to handle the same workload |
| New group ID | Has its own checkpoint, reads independently | Replay, backfill, rebuilding read models |
| Resetting old group's offsets | Changes the checkpoint of that group | Intentionally rewinding a stopped group that is allowed to change |

If the goal is replaying without disrupting active consumers, a new group ID is the clearest choice.

## 3. auto.offset.reset=earliest Is Not an Offset Reset Command

`auto.offset.reset` is only applied when a group has no valid committed offset for a partition, or the saved offset is no longer within the current log range.

Common values:

| Value | Behavior when no valid offset exists |
|---|---|
| `earliest` | Start from the earliest offset currently remaining in the log |
| `latest` | Start from the end of the log at the time the read position is resolved |
| `none` | Throw an error if no valid offset is found |

Key points to remember:

- New group without offsets: `earliest` starts from the oldest retained data.
- Group with existing valid offsets: the consumer resumes from those offsets; `earliest` does not rewind the group to the beginning.
- Group with old offsets deleted by retention: offsets may be out of range; the reset policy applies.
- `earliest` does not guarantee starting at offset 0. If older data was deleted, the consumer can only read from the current log start offset.

Therefore, each independent replay should have its own group ID. If you want a replay job to be restartable and resume from its checkpoint, keep the same group ID for that job across restarts. If you generate a new ID on every restart, the consumer will have no offsets again and may re-read all data.

## 4. Workflow for Replay with a New Group

A safe workflow can be implemented as follows:

1. Identify the topic, partitions, and data range to replay.
2. Create a dedicated group ID for the replay run, e.g., `orders-replay-2026-11-20-run-01`.
3. Configure `auto.offset.reset=earliest` if you want to read from the earliest retained data.
4. Disable auto commit and commit only after a batch has been processed successfully.
5. Direct replay output to a controlled target database/index/topic.
6. Monitor consumer lag, read rate, broker load, and downstream load.
7. Verify results using event IDs, record counts, partitions/offsets, and business rules.
8. Stop the replay when the goal is met; keep the group ID if the job may need to resume later.

### 4.1. Defining the Data Scope

Before running replay, answer:

- Should we replay all retained data or only a specific time window?
- Should new events produced during the replay also be read?
- Does the consumer need to preserve ordering by key?
- Is the replay allowed to update production data again?
- Do we need a staging environment or a separate target table?

If you only need to reconstruct data up to a fixed mark, capture the end offset for each partition at startup. The consumer must stop once it has processed up to that boundary. If you simply use `earliest` without a cutoff, the consumer will keep reading new events written during the replay and may catch up to the live stream.

### 4.2. Replaying All Retained Data

With a new group and `auto.offset.reset=earliest`, the consumer reads from each partition's log start offset. After processing and committing, the group persists its own progress. If the process restarts with the same group ID, it resumes from its committed offsets.

~~~mermaid
sequenceDiagram
    participant App as Replay consumer
    participant Coord as Group coordinator
    participant Broker as Partition leaders
    participant Target as Replay target

    App->>Coord: Join group orders-replay-run-01
    App->>Coord: OffsetFetch
    Coord-->>App: No committed offset yet
    App->>Broker: Fetch from earliest retained offset
    Broker-->>App: Record batches
    App->>Target: Process events
    App->>Coord: OffsetCommit after successful processing
    Coord-->>App: Commit result
~~~

A full replay can take time depending on retention, partition count, downstream speed, and consumer settings. Do not increase read speed to the point of impacting production consumers or shared databases.

## 5. Java Example: Independent Replay Consumer

The example below uses a separate group ID, reads from the earliest retained data, and commits manually after processing a batch.

~~~java
import java.time.Duration;
import java.util.List;
import java.util.Properties;

import org.apache.kafka.clients.consumer.ConsumerConfig;
import org.apache.kafka.clients.consumer.ConsumerRecords;
import org.apache.kafka.clients.consumer.KafkaConsumer;
import org.apache.kafka.common.serialization.StringDeserializer;

public class OrdersReplayConsumer {

    public static void main(String[] args) {
        Properties props = new Properties();

        props.put(
            ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG,
            "localhost:9092"
        );
        props.put(
            ConsumerConfig.GROUP_ID_CONFIG,
            "orders-replay-2026-11-20-run-01"
        );
        props.put(
            ConsumerConfig.CLIENT_ID_CONFIG,
            "orders-replay-worker-0"
        );
        props.put(
            ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
            StringDeserializer.class.getName()
        );
        props.put(
            ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
            StringDeserializer.class.getName()
        );
        props.put(
            ConsumerConfig.AUTO_OFFSET_RESET_CONFIG,
            "earliest"
        );
        props.put(
            ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG,
            false
        );

        try (KafkaConsumer<String, String> consumer =
                 new KafkaConsumer<>(props)) {

            consumer.subscribe(List.of("orders"));

            while (true) {
                ConsumerRecords<String, String> records =
                    consumer.poll(Duration.ofMillis(500));

                if (records.isEmpty()) {
                    continue;
                }

                for (var record : records) {
                    replayOrderEvent(
                        record.key(),
                        record.value(),
                        record.topic(),
                        record.partition(),
                        record.offset()
                    );
                }

                // Commit only after the entire batch has processed successfully.
                consumer.commitSync();
            }
        }
    }

    private static void replayOrderEvent(
            String key,
            String value,
            String topic,
            int partition,
            long offset) {
        // Write to replay target or perform idempotent processing.
    }
}
~~~

This example runs continuously and will keep reading new events once it catches up to the log. If a bounded replay is needed, add a cutoff by end offset or timestamp and exit the loop once the range is complete.

If a record in the batch fails, the example should not commit the entire batch. Successfully processed records may be re-read when the batch is reprocessed; therefore, target writes must be idempotent.

## 6. Replaying to a Fixed Point Instead of Catching Up to Live

A replay run may need to reconstruct state at a specific point in time without reading new events produced after it started. In that case, capture a snapshot boundary per partition.

Design approach:

1. After the consumer receives its assignment, call `endOffsets(partitions)` to record the end offset of each partition.
2. Process records whose offset is less than the recorded end offset.
3. Do not process records with offsets greater than or equal to that partition's boundary.
4. Track `position(partition)` for each partition.
5. Once all partitions reach their boundaries, commit the last processed offsets and terminate the job.

End offset is an exclusive boundary: if the end offset is 500, records with offsets less than 500 belong to the snapshot scope. Records at offset 500 and beyond were written after the boundary and do not belong to that replay run.

When using `read_committed`, understand end offset and last stable offset under the isolation level; open transactions may prevent data from being visible to the consumer. Record the boundaries and isolation level alongside the replay run's metadata so results are reproducible.

If you want to replay by time, use `offsetsForTimes()` to find the first offset whose timestamp is greater than or equal to the requested mark per partition. The API may return `null` if a partition has no matching record; in that case, decide explicitly whether to use end offset or log start offset per business goals.

## 7. Replaying from a Specific Timestamp or Offset

Beyond reading from the beginning, a consumer can seek to a chosen position. Common Java APIs:

- `beginningOffsets(partitions)`: gets the first retained offset.
- `endOffsets(partitions)`: gets the partition's end offset.
- `offsetsForTimes(timestampMap)`: looks up offsets by timestamp.
- `seek(partition, offset)`: sets the read position for an assigned partition.

`seek` APIs must be called after the consumer has assignments for those partitions. When using `subscribe()`, wait for assignment completion in the poll loop or use the appropriate callback before seeking.

Conceptual example of finding offsets by timestamp:

~~~java
Map<TopicPartition, Long> timestamps = new HashMap<>();

for (TopicPartition partition : consumer.assignment()) {
    timestamps.put(partition, replayStartEpochMillis);
}

Map<TopicPartition, OffsetAndTimestamp> positions =
    consumer.offsetsForTimes(timestamps);

for (var entry : positions.entrySet()) {
    OffsetAndTimestamp result = entry.getValue();

    if (result != null) {
        consumer.seek(entry.getKey(), result.offset());
    } else {
        // No records from the requested timestamp onward:
        // decide whether to use end offset or another policy.
    }
}
~~~

This snippet assumes the consumer already has assignments and `Map`, `HashMap`, `TopicPartition`, and `OffsetAndTimestamp` are imported. For an independent replay run, use a new group ID or a dedicated replay group with managed checkpoints.

Do not confuse a record's timestamp with absolute business time. A Kafka timestamp may be `CreateTime` set by the producer or `LogAppendTime` assigned by the broker, depending on topic/broker configuration. If business logic requires filtering by `occurredAt` inside the payload, you may need to read further back and filter within the application.

## 8. Protecting Active Production Consumers

Creating a new group keeps production offsets independent, yet the replay still shares infrastructure resources. To avoid impact:

### 8.1. Never Share the Group ID

The replay group must have a different name from production. Example:

~~~properties
# Consumer serving production
group.id=orders-service

# Replay consumer
group.id=orders-replay-run-01
~~~

Do not reset offsets of `orders-service` while production consumers are active. Resetting offsets of a running group can conflict with consumers actively committing, causing unpredictable assignments/offsets or causing the application to re-read or skip data.

### 8.2. Isolate the Replay Write Target

If replay runs the exact same logic that updates the production database, it can overwrite newer state with old events or trigger side effects again.

Safe options:

- Write to a separate staging schema/database.
- Build a new read model and switch traffic after verification.
- Use event IDs and upserts/idempotency keys.
- Decouple sending emails, payments, notifications, or external side effects from replay.
- If writing to production is unavoidable, use version/sequence rules to prevent old events from overwriting newer state.

Replaying historical data and re-executing side effects are two different activities. Never assume running production handlers again is safe by default.

### 8.3. Rate-Limit the Replay

A replay consumer can read faster than a production consumer because it does not have to wait for live requests. However, high speed can spike:

- Broker network throughput and disk I/O.
- Broker fetch requests and CPU.
- Consumer lag of other workloads if shared resources become saturated.
- Database connection pools, CPU, locks, and I/O.
- Load on downstream APIs or search systems.

Use `max.poll.records`, `fetch.max.bytes`, `max.partition.fetch.bytes`, consumer count, and application-level rate limiting to stay in control. You can pause partitions or reduce concurrency if downstream begins overloading.

Do not increase the number of replay consumers beyond the partition count expecting a single partition to be processed in parallel by multiple consumers in the same group.

## 9. Retention and Compaction Limit Replay Capability

Replay can only read data still present in the topic. Offset 0 may have been deleted by retention; `earliest` means the earliest surviving offset, not the entire history ever written.

Common cleanup policies:

| cleanup.policy | Replayable Data |
|---|---|
| `delete` | Segments still within time/size retention |
| `compact` | Primarily keeps the latest value per key after compaction; does not guarantee full event history |
| `compact,delete` | Combines compaction and retention; history can be removed by both mechanisms |

With compacted topics, older records for the same key may be removed after compaction. Tombstones can also be deleted after the tombstone retention period. Therefore, compacted topics are generally suited for reconstructing the latest state per key, not replaying full event history.

Before running a long backfill, check:

- `retention.ms` and `retention.bytes`.
- `cleanup.policy`.
- Log start offset of each partition.
- Number of records actually remaining.
- Whether the topic uses compaction and tombstones.

Replication factor does not replace retention or backups. If events have been deleted from all replicas due to retention, creating a new group cannot recover them.

## 10. Offsets Commit and Restartability

For replay, disable auto commit and commit after successful processing. This establishes a clear boundary between processed data and work that must be re-run.

| Commit Timing | Consequence |
|---|---|
| Before processing | Risk of skipping events if process crashes after commit |
| After successful processing | Possible duplicate processing if crashing before commit |
| After idempotent target write | Safer retries because duplicate writes create no new side effects |
| Never committing during the job | Restart may re-read from old checkpoint and redo extensive work |

With a database target, a common pattern is inserting the event ID into a table with a unique constraint alongside updating the read model within a single database transaction. If the event ID already exists, re-processing can be skipped or return the existing result.

If the replay output is another Kafka topic and atomicity between consume and produce is required, consider Kafka transactions. If the output is a database or API, Kafka transactions do not automatically span external systems.

## 11. Monitoring Replay and Verifying Results

A replay run should track metadata for traceability:

- Replay run ID and group ID.
- Topic and list of partitions.
- Start/end offsets or timestamp range.
- Isolation level.
- Start/end times.
- Application and schema versions.
- Counts of records read, succeeded, failed, deduplicated, and skipped.
- Final checkpoints per partition.

Group inspection commands:

~~~bash
kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --group orders-service
~~~

~~~bash
kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --group orders-replay-run-01
~~~

Both commands allow comparing committed offsets and lag between the production group and the replay group. When a replay just starts, the group may not appear in listings until consumers join or commit offsets.

You can inspect topics and partitions:

~~~bash
kafka-topics.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --topic orders
~~~

After replay, verify using unique event ID counts, record totals per partition, processed offset ranges, and business rules. Simply seeing consumer lag drop to 0 is insufficient proof that the read model was built accurately.

## 12. When Should You Reset Offsets of an Existing Group?

Replaying with a new group does not require resetting offsets. However, sometimes you need to rewind a stopped consumer group and keep using that same group. In that case, you can use `kafka-consumer-groups.sh --reset-offsets`.

Example illustrating resetting a stopped group to earliest:

~~~bash
kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --group orders-recovery \
  --topic orders \
  --reset-offsets \
  --to-earliest \
  --dry-run
~~~

Only after reviewing the output and confirming scope, execute:

~~~bash
kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --group orders-recovery \
  --topic orders \
  --reset-offsets \
  --to-earliest \
  --execute
~~~

Offset reset commands normally require the consumer group to have no active members. Check the CLI syntax for your version and confirm the group is stopped before executing. Never run a reset on an active production group for a test replay.

Other reset options depending on version include `--to-offset`, `--to-datetime`, `--by-duration`, `--shift-by`, or `--to-latest`. Always run `--dry-run` first and inspect target offsets per partition.

## 13. Common Errors When Replaying with a New Group

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Replay starts near the end of the topic | `auto.offset.reset=latest` or group already had valid offsets | Use a new group ID and `earliest` |
| Replay does not read from offset 0 | Retention deleted older data | Check log start offset and retention |
| Production consumers rebalance when replay starts | Replay accidentally used the production group ID | Use a separate group ID |
| Replay keeps processing new events endlessly | No end offset/timestamp cutoff configured | Capture boundaries per partition |
| Database contains duplicate data | Replay re-triggered side effects without idempotency | Use event IDs, unique constraints, or a separate target |
| Read model regresses to old state | Old events overwrote newer state | Use versions/sequences or build a separate read model |
| Replay slows down production | Increased load on brokers and downstream | Rate-limit throughput, concurrency, and batch sizes |
| Cannot find needed events to replay | Compaction/retention removed records | Check cleanup policy and archives/backups |
| Offset reset fails to run | Group still has active members or wrong CLI syntax | Stop group, dry-run, and use matching tool version |

## 14. Safe Replay Checklist

- [ ] Topic, partitions, and data scope to replay are clearly defined.
- [ ] Replay uses a group ID separate from production.
- [ ] `auto.offset.reset=earliest` is configured when the replay group has no valid offsets yet.
- [ ] Group ID is kept stable if the same replay job needs to resume.
- [ ] Retention, cleanup policy, and log start offsets have been checked.
- [ ] Decision made between replaying all retained data vs. snapshotting up to an end offset/timestamp.
- [ ] Auto commit is disabled when post-processing checkpoint control is needed.
- [ ] Side effects are isolated or protected by event IDs/idempotency.
- [ ] Impact on brokers and downstream has been evaluated.
- [ ] Rate, concurrency, and batch limits are in place.
- [ ] Offsets/lag of both production and replay groups are monitored.
- [ ] Results verified via event IDs, offsets, and business rules.
- [ ] Production group offsets are never reset while active.

Replaying with a new group leverages Kafka's independent offset storage per consumer group. The replay group can read older data without changing the production group's checkpoints. To replay safely, choose the right data scope, understand retention/compaction limits, keep group IDs stable when resuming is required, and control side effects and downstream load. A new group ID protects the read progress of active consumers; safety of target data still depends on application idempotency and verification procedures.
