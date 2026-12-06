# auto.offset.reset When No Offset Exists or the Offset Is No Longer Valid

## Lesson Objectives

A Kafka consumer uses its consumer group's committed offset to resume reading after a restart. However, a new group may not have an offset yet, an old offset may have expired, or the log may have been deleted past the position the consumer needs to read due to retention. In those situations, the consumer needs a policy to determine where to start. The `auto.offset.reset` configuration decides whether the consumer will read from the earliest remaining data, start at the end of the log, or stop so the application can handle it explicitly.

After this lesson, you will be able to:

- Explain when Kafka applies `auto.offset.reset`.
- Distinguish between a group with no committed offset and a committed offset outside the current log range.
- Choose `earliest`, `latest`, `none`, or `by_duration` when supported by the client version.
- Understand why `earliest` does not always mean reading from offset 0 and why `latest` can skip old data.
- Distinguish auto offset reset from offset commits, topic retention, and manual replay operations.
- Configure a Java consumer and verify behavior when a group is new, a topic is new, or data has been deleted.
- Reset offsets in a controlled manner using the Kafka CLI.

## 1. Why Does a Consumer Need an Offset Reset Policy?

A Kafka consumer group stores reading progress per topic-partition. When a consumer starts, it normally fetches the group's committed offset and resumes reading from that position. However, sometimes there is no valid position to resume from:

- A new group has never committed an offset for the partition.
- An existing group no longer has a committed offset because offset metadata expired.
- A topic gets new partitions for which the group does not yet have offsets.
- Retention deleted the segments containing the offset the group committed.
- The log was truncated or altered after an incident, leaving the saved offset outside the valid range.

When the consumer has no valid committed offset, `auto.offset.reset` specifies how to determine an alternative starting position.

Example state of a partition:

```text
Partition orders-0

Log start offset                         Log end offset
       500                                      900
        |----------------------------------------|
        500 ... 899: offsets remaining in the log

Group A committed offset = 650  -> valid, resume from 650
Group B committed offset = none -> use auto.offset.reset
Group C committed offset = 420  -> out of range, use auto.offset.reset
```

The committed offset typically represents the next offset to read. Thus, Group A with committed offset 650 will resume reading from 650; it does not mean the record at offset 650 has already been processed.

## 2. When Is `auto.offset.reset` Applied?

### 2.1. Group Has No Committed Offset

The most common case is a new `group.id`. The group has no saved reading progress for the partition, so the consumer must choose an initial position.

Example:

```properties
group.id=order-projection-v2
auto.offset.reset=earliest
```

If group `order-projection-v2` has never committed offsets, the consumer starts at the earliest readable offset of each partition. Changing `group.id` creates an independent consumption progress; committed offsets from an old group are not automatically copied to a new group.

### 2.2. Committed Offset Is No Longer in the Log

Suppose a group committed offset 420, but topic retention deleted old segments and the log start offset is now 500. The consumer cannot read offset 420 because the corresponding data is no longer in the log.

When the client detects that the saved offset is no longer valid, `auto.offset.reset` determines the replacement position:

- `earliest`: move to the current log start offset.
- `latest`: move to the current log end offset.
- `none`: do not choose automatically; throw an error for the application or operator to decide.

Resetting does not recover records already deleted by retention. If data older than the log start offset is required, it must be retrieved from another archive, backup, or original data source.

### 2.3. New Partitions in an Existing Topic

Suppose the `orders` topic originally had four partitions and a consumer group committed offsets for all four. Later, the topic is increased to six partitions. The group may be assigned partitions 4 and 5, for which it has no committed offsets yet.

`auto.offset.reset` is applied to the partitions without valid offsets. Existing partitions still resume from their committed offsets. The entire group is not sent to the beginning or end of the log just because the topic gained new partitions.

### 2.4. Group Offset Expiry Differs from Topic Data Expiry

Kafka manages records in a topic and committed offsets of a consumer group using two distinct retention mechanisms:

- **Topic retention:** deletes log segments based on time/size or cleanup policy. It makes old records unreadable.
- **Consumer offset retention:** retains committed offsets and group metadata per broker policy. An inactive group can lose its committed offsets even while records remain in the topic.

If a group's committed offsets expire while records still exist, the next run can use `auto.offset.reset` to pick a new position. If records were deleted while committed offsets still exist, those offsets may become out of range and also trigger the reset policy.

Do not confuse topic record retention time with consumer group offset retention time.

## 3. Values of `auto.offset.reset`

### 3.1. `earliest`

`earliest` instructs the consumer to start from the earliest offset still readable in the partition.

Example:

```java
props.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest");
```

Appropriate when:

- A new group needs to process all data currently remaining in the topic.
- A consumer needs to build a projection or cache from retained events.
- A lab environment wants to observe records produced before the consumer started.

Key points to remember:

- `earliest` does not guarantee starting at offset 0. The log start offset may already be greater than 0 due to retention, compaction, or administrative operations.
- `earliest` does not recover deleted records.
- For compacted topics, older versions of the same key may have been removed by compaction; reading from earliest only returns data still present in the log.
- If the group already has a valid committed offset, the consumer resumes from that offset; `earliest` does not automatically rewind the group on every restart.

### 3.2. `latest`

`latest` instructs the consumer to start from the current end of the log when no valid offset exists. The consumer skips records existing before the starting position and reads new records appended afterward.

Example:

```java
props.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "latest");
```

Appropriate when:

- A new consumer only needs events produced from the time it starts running.
- Historical data does not need to be processed by the new group.
- The application has another data source to build initial state and Kafka is used only for new updates.

The biggest risk is skipping history. If a new group uses `latest`, events that already existed in the topic before the consumer obtained its initial position may not be processed by that group.

Example:

```text
Before the new group starts:
  P0: offsets 0 ... 99 already in the log

auto.offset.reset=latest
  -> starting position is set at the end of the log, e.g. 100

Then producer writes offsets 100, 101, 102
  -> group reads new records from the starting position
```

In multi-producer/multi-consumer environments, the timing of when a consumer fetches the end offset and when a producer writes new records can interleave. Therefore, verify actual behavior if business requirements demand an exact time boundary.

### 3.3. `none`

`none` instructs the consumer not to automatically pick a position when no valid committed offset exists. The consumer raises an error so the application or operator makes an explicit decision.

```java
props.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "none");
```

Appropriate when:

- Silently skipping history or automatically replaying data is unacceptable.
- Missing offsets require operator investigation.
- The system wants explicit control over the starting position before processing business logic.

The application must catch and handle the error appropriately. Depending on the case, the client may throw errors for missing offsets or offsets outside the log range, such as `NoOffsetForPartitionException` or `OffsetOutOfRangeException`. Do not merely log and continue the loop as if the consumer had a valid read position.

### 3.4. `by_duration` on Supported Versions

Some Kafka client versions support `by_duration:<duration>` to set a starting position relative to time, for example:

```java
props.put(
    ConsumerConfig.AUTO_OFFSET_RESET_CONFIG,
    "by_duration:PT1H"
);
```

This example expresses the intent to start from data within approximately the past hour, based on the partition's timestamp index. The duration syntax uses ISO-8601 format. Feature availability and exact behavior depend on the Kafka client/broker version; verify support in your deployed version's documentation.

`by_duration` is still a fallback policy when no valid offset exists. It does not replace valid committed offsets and cannot read records already deleted by retention.

### 3.5. Quick Comparison

| Value | Starting position when no valid offset exists | Main Risk |
|---|---|---|
| `earliest` | Earliest offset remaining in the log | May replay large amounts of data; deleted history cannot be recovered |
| `latest` | End of log at reset time | May skip older records still present in the topic |
| `none` | Do not auto-select; throw error | Application must handle errors and decide manually |
| `by_duration:...` | Position by timestamp within the specified duration, if supported by version | Result depends on timestamps, retained data, and version support |

In many Kafka Java clients, the default value is `latest`; do not rely implicitly on the default. Declare it explicitly so new group behavior is reviewed and tested.

## 4. `auto.offset.reset` Is Not a Replay Command on Every Startup

A common misconception is setting `auto.offset.reset=earliest` and expecting the consumer to always read from the beginning after each restart. That is incorrect.

For example, group `order-projection` committed offset 250:

```text
Run 1:
  committed offset = 250
  consumer reads from 250
  processes up to 299
  commits offset = 300

Run 2:
  committed offset = 300 is still valid
  consumer resumes from 300
  auto.offset.reset=earliest is not used
```

`auto.offset.reset` is only used when the group has no committed offset or that offset is no longer valid. If you want to replay from the beginning while the current committed offset is still valid, you must proactively reset offsets, use a new group ID, or call the seek API according to application design.

### 4.1. Changing Group ID for Independent Progress

Changing from `order-projection` to `order-projection-rebuild` creates a new group. The new group does not inherit the old committed offsets and will apply `auto.offset.reset`.

This approach is useful for running a parallel rebuild pipeline, but you must account for increased read load, potentially repeated side effects, and topic retention. Do not change the group ID on every deployment if the goal is to continue previous progress.

### 4.2. Using `seek()` When Code-Level Position Control Is Needed

An application can control the read position using `seek()` after partitions are assigned:

```java
TopicPartition partition = new TopicPartition("orders", 0);
consumer.assign(List.of(partition));
consumer.seek(partition, 100L);
```

This example illustrates manual assignment and seeking to offset 100. If the offset is no longer valid, the consumer still must handle the appropriate error. When using group-managed `subscribe()`, `seek()` must happen after partitions are assigned, typically in an assignment callback or after `poll()` completes assignment.

`seek()` is a direct position instruction for the current consumer; it is not the same as changing `auto.offset.reset` and does not automatically commit the new position for the group. To persist the position for future runs, the application must commit offsets per its policy.

## 5. Java Example: Configuring `earliest`

The example below creates a new consumer, uses a dedicated group ID, and reads remaining data from the start of each partition's log when the group has no offsets:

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
props.put(ConsumerConfig.GROUP_ID_CONFIG, "order-projection-rebuild");
props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
    StringDeserializer.class.getName());
props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
    StringDeserializer.class.getName());
props.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "earliest");
props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, "false");

try (KafkaConsumer<String, String> consumer = new KafkaConsumer<>(props)) {
    consumer.subscribe(List.of("orders"));

    while (running) {
        ConsumerRecords<String, String> records =
            consumer.poll(Duration.ofMillis(500));

        for (ConsumerRecord<String, String> record : records) {
            processOrderEvent(record.key(), record.value());
        }

        // Commit after records in the batch have been processed successfully.
        consumer.commitSync();
    }
}
```

`running` and `processOrderEvent` belong to application logic. If a record fails and the batch is not completely processed, do not commit past that record. With parallel processing, track contiguous completed offsets per partition instead of blindly committing the whole batch.

Because `group.id` in the example is a new group, `earliest` will be used when no committed offset exists. If the same group runs again after committing, the consumer resumes from the saved offset rather than re-reading from the start.

## 6. Examples of Choosing `latest` or `none`

### 6.1. Receiving Only New Events

```java
props.put(ConsumerConfig.GROUP_ID_CONFIG, "live-notification-v1");
props.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "latest");
```

The new group will start at the end of the log when obtaining its initial position. This configuration fits when a notification service only needs events occurring after the group starts. If notifications must be sent for previously unprocessed events, `latest` may cause the group to miss older events still in the topic.

### 6.2. Requiring Operator Decision When Offsets Are Missing

```java
props.put(ConsumerConfig.GROUP_ID_CONFIG, "financial-ledger-reader");
props.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "none");
```

For financial data streams, an application may prefer to stop when no valid read position exists so operators can verify data and decide on replay. When choosing `none`, an operational procedure is needed to:

1. Identify the affected topic-partition.
2. Inspect log start/end offsets and current committed offsets.
3. Determine whether data was deleted by retention or group offsets expired.
4. Select a well-founded starting offset.
5. Reset offsets or recover data according to an approved procedure.

## 7. Log Start Offset, Log End Offset, and Out-of-Range

To understand resets, distinguish three values:

- **Log start offset:** the earliest offset still readable in the partition.
- **Log end offset:** the next position after the last record appended to the log.
- **Committed offset:** the next position saved by the consumer group to resume reading.

Example:

```text
Log start offset = 500
Committed offset = 420
Log end offset   = 900

             420        500                         900
              |          |                           |
              v          v                           v
          old offset  readable data              end of log
          deleted     500..899
```

Committed offset 420 is lower than log start 500 and is therefore no longer valid. The consumer needs to apply `auto.offset.reset` or throw an error if `none` is configured.

An offset greater than log end can also be invalid, for example after log truncation or state changes. Do not assume all out-of-range errors are caused by retention; check log start/end, broker logs, and incident history.

### 7.1. Offset Gaps Do Not Mean Data Loss

Offsets are not necessarily contiguous across the records observed by an application. Transaction control records, aborted transactions, compaction, or log mechanisms can create gaps. A consumer may read the next record at a higher offset without intervening business records having been deleted by retention.

When investigating, compare the committed offset with log start/end and inspect actual readable records. Do not conclude data loss solely because two offsets are not consecutive.

### 7.2. How Compaction Affects the Meaning of `earliest`

For topics with `cleanup.policy=compact`, Kafka can remove older versions of the same key during compaction. `earliest` only brings the consumer to the earliest offset remaining in the log; it does not reconstruct the full original change history.

If full event history is needed, use a topic with appropriate retention or store history in another storage system. Compacted topics are typically better suited for rebuilding the latest state per key.

## 8. Manual Offset Reset Using the Kafka CLI

`auto.offset.reset` is an automatic fallback. When you need to proactively replay a group that already has valid committed offsets, operators can reset offsets via the Kafka CLI.

### 8.1. Inspect Group State Before Resetting

```bash
kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --group order-projection
```

Record the topic, partition, current offset, log end offset, and lag. Clearly verify which group needs replay; do not accidentally reset a group actively serving production.

### 8.2. Plan a Reset to Earliest

```bash
kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --group order-projection-rebuild \
  --topic orders \
  --reset-offsets \
  --to-earliest \
  --dry-run
```

`--dry-run` displays the planned offsets without making changes. Carefully review the output for each partition and confirm the group/topic scope.

### 8.3. Execute After Verification

Once the plan is confirmed and the group has no active consumers as required by the tool, run:

```bash
kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --group order-projection-rebuild \
  --topic orders \
  --reset-offsets \
  --to-earliest \
  --execute
```

Then describe the group again to verify the new committed offsets. Start the consumer and monitor lag, throughput, duplicate processing errors, and downstream impact.

### 8.4. Other Reset Options

| Option | Purpose |
|---|---|
| `--to-earliest` | Set to the earliest offset remaining in the log |
| `--to-latest` | Set to the current end of the log |
| `--to-offset <n>` | Set to a specific requested offset |
| `--shift-by <n>` | Shift the committed offset by a relative number of positions |
| `--to-datetime <timestamp>` | Choose a position by timestamp if the topic has a suitable timestamp index |

Offset reset changes a group's reading progress. Replay can cause side effects to run again; skipping can bypass unprocessed data. Use dry-run, stop the consumer group, and have an idempotency plan before executing.

## 9. `auto.offset.reset` and Related Configurations

| Configuration/Mechanism | Role | Does it replace `auto.offset.reset`? |
|---|---|---|
| `group.id` | Identifies the group's reading progress | No; a new group may not have offsets yet |
| `enable.auto.commit` | Enables/disables automatic offset commits | No; determines how progress is saved after reading |
| `auto.commit.interval.ms` | Commit interval when auto commit is enabled | No; does not choose the starting position |
| `auto.offset.reset` | Selects fallback when offset is missing/invalid | This is the automatic reset policy |
| `seek()` | Sets read position for the current consumer | Can override read position after assignment but does not auto-commit |
| CLI `--reset-offsets` | Operator modifies the group's committed offsets | An explicit administrative operation |
| Topic retention | Determines how long data remains | No; retention can cause old offsets to become invalid |

Important point: `auto.offset.reset` does not commit offsets on behalf of the application. After the consumer begins reading, progress is saved only via auto commit or manual commit policies.

## 10. Common Errors and Scenarios

| Scenario | What Can Happen | Resolution |
|---|---|---|
| New group uses `earliest` | Reads remaining data from the start of each partition's log | Check retention and replay load on downstream |
| New group uses `latest` | Skips records existing before the starting position | Use only when the business accepts receiving only new events |
| Group restarts with valid committed offset | Resumes from committed offset | Do not expect `earliest` to auto-rewind |
| Committed offset lower than log start | Offset out of range because old data is gone | Choose reset policy or recover from another storage source |
| Group offset expired while topic still has data | Group has no committed offset and uses fallback | Review group retention and reset policy |
| Topic increases partitions | New partitions have no offsets for the group | `auto.offset.reset` applies only to the new partitions |
| Using `none` without an operational procedure | Consumer stops with an offset error | Establish a runbook for inspecting and controlled resetting |
| CLI reset while consumers are still running | Consumers may re-commit offsets or race | Stop group, dry-run, execute, then verify |
| Replaying data into a system with side effects | Emails, payments, or updates may repeat | Use event IDs, idempotency keys, and replay controls |
| Using `earliest` on a compacted topic expecting full history | Older versions may have been deleted by compaction | Choose an appropriate event history source |

## 11. Workflow for Choosing a Reset Policy

Before choosing a value, answer:

1. Is this a new group or an active group with committed offsets?
2. Does the group need to process historical data still in the topic?
3. If offsets expired or are out of range, is skipping data permitted?
4. Does the topic use `delete`, `compact`, or both?
5. Is the topic's retention sufficient for outage duration and replay?
6. If choosing `earliest`, can downstream handle the volume of replayed data?
7. If choosing `latest`, does the business accept skipping events already in the log?
8. If choosing `none`, who is responsible for investigating and deciding the offset?
9. Do you need to reset by timestamp or specific offset instead of automatic fallback?
10. Is the consumer idempotent enough to withstand replay?

Selection guidelines:

- Choose `earliest` for groups that need to re-read retained data or rebuild state.
- Choose `latest` for groups that only need new events and already have another source of initial state.
- Choose `none` when missing offsets must halt for operator verification.
- Choose `by_duration` if supported by the client and starting at a relative time window is required.

This is a business-driven choice, not a uniform rule applied to every topic.

## 12. Operational Checklist

- Declare `auto.offset.reset` explicitly in consumer configuration.
- Keep `group.id` stable if previous progress must continue across restarts/deployments.
- Intentionally use a new group ID when independent consumption progress is desired.
- Distinguish committed offset from log start and log end offset.
- Confirm `earliest` means the earliest surviving offset, not necessarily 0.
- Confirm `latest` can skip older data still in the topic.
- Do not treat `auto.offset.reset` as a replay command for every startup.
- Design retention sufficient for consumer lag and replay requirements.
- Monitor offset out-of-range errors, group offset expiry, and consumer lag.
- With `none`, maintain a runbook for handling errors and selecting offsets.
- With CLI resets, stop the group, run `--dry-run`, verify, and only then `--execute`.
- Ensure downstream idempotency before replaying historical data.

## 13. Self-Check Questions

1. In what situations does Kafka apply `auto.offset.reset`?
2. Why does a new group without committed offsets need a starting position policy?
3. Does `earliest` always place the consumer at offset 0? Why or why not?
4. Which records can `latest` cause a new group to miss processing?
5. Why does `auto.offset.reset=earliest` not make a group re-read from the beginning on every restart?
6. What situation arises when committed offset 420 is lower than log start 500?
7. How do topic retention and consumer offset retention differ?
8. When a topic adds partitions, why does the reset policy apply only to partitions without valid offsets?
9. What kind of operational requirement suits `none`?
10. What does `by_duration` mean, and what should be noted regarding versions?
11. What are the differences between `auto.offset.reset`, `seek()`, and CLI `--reset-offsets`?
12. Why are `--dry-run` and stopping the consumer group necessary before resetting offsets?

## Conclusion

`auto.offset.reset` is a fallback policy used when a consumer group has no committed offset or the saved offset is no longer valid. `earliest` reads from the earliest data remaining in the log, `latest` starts at the end of the log, `none` requires the application to handle the error explicitly, and `by_duration` can select a position by time on supported versions. This setting does not rewind a group that has valid offsets, does not recover data deleted by retention, and does not replace explicit commit or reset operations. Understanding those boundaries enables controlled consumer replay and prevents accidental data skipping or reprocessing.
