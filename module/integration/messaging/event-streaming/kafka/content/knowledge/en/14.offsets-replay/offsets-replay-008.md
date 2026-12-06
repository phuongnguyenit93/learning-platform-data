# Retention, Expired Offsets, and `OffsetOutOfRangeException`

## Why Can a Consumer Fail to Read a Saved Offset?

Kafka stores records in each partition's log and retains them according to retention policies. Consumer groups also store committed offsets to know where the next read should begin. These two types of data have independent lifecycles:

- **Topic retention** determines how long records in the log are kept or up to what storage threshold.
- **Consumer offset retention** determines how long a group's committed offsets are kept when the group becomes inactive.

A consumer can encounter a situation where its committed offset still exists while the corresponding record has already been deleted from the log by topic retention. Conversely, records may remain in the topic while the group's committed offsets have expired. When a consumer asks a broker to read an offset outside the current log bounds, Kafka may return `OffsetOutOfRangeException`.

Understanding both retention policies, offset boundaries, and reset behavior prevents silently skipping data after prolonged consumer downtime, managing lag, or performing replays. This is a critical part of the KAFKA module, where Java/Spring Kafka applications must manage offsets, retries, ordering, and event-streaming recovery.

## 1. Distinguishing Topic Retention and Offset Retention

### 1.1 Topic Retention Keeps Records in Partition Logs

Topic retention controls business data retained on brokers. Under the delete policy (`cleanup.policy=delete`), Kafka deletes eligible log segments by time or size.

Common settings:

| Setting | Scope | Meaning |
|---|---|---|
| `retention.ms` | Topic | Maximum time data is kept under the delete policy |
| `retention.bytes` | Topic/partition | Log size limit per partition |
| `cleanup.policy` | Topic | Choose `delete`, `compact`, or combined `compact,delete` |
| `segment.bytes` | Topic/broker | Target size for rolling a log segment |
| `segment.ms` | Topic/broker | Maximum time before rolling a segment by time |
| `log.retention.check.interval.ms` | Broker | Interval at which the broker checks for segments eligible for deletion |

`retention.bytes` applies per partition, not as a total limit across the whole topic. If a topic has 12 partitions and each partition has a 10 GB limit, total log size can be roughly 120 GB before overhead and segment variance.

### 1.2 Consumer Offset Retention Keeps Group Progress

Committed offsets are stored in the internal topic `__consumer_offsets`. Brokers have the `offsets.retention.minutes` setting to control how long offsets of inactive groups are retained according to the rules of the running Kafka version.

When a group remains inactive longer than the retention period, its committed offsets can be deleted. If the group returns later, the consumer no longer has valid offsets to resume from, and `auto.offset.reset` determines the starting position.

This does not mean records in the business topic were deleted. The topic may still hold ample data for replay while the group lost its old checkpoint. Conversely, group offsets may still exist even though old topic data was deleted by retention.

### 1.3 The Two Retention Types Do Not Replace Each Other

| Scenario | Topic Data | Committed Offset | Consequence |
|---|---|---|---|
| Topic retains data, group offset exists | Present | Present | Consumer resumes from committed offset if still valid |
| Topic deleted old data, group offset exists | Partially lost | Present | Offset may be lower than log start and cause out-of-range |
| Topic retains data, group offset expired | Present | Lost | Consumer uses `auto.offset.reset` to select starting position |
| Both topic data and group offset expired | Partially or fully lost | Lost | Deleted history cannot be recovered merely by resetting offsets |

Therefore, when designing for replay, determine business data retention and consumer group checkpoint retention separately.

## 2. How Does Kafka Delete Data by Segment?

### 2.1 Partition Logs Consist of Multiple Segments

Each partition is stored as multiple log segments. The active segment receives new records; once a size or time threshold is reached, the broker rolls a new segment. Closed segments become eligible for deletion under retention.

```mermaid
flowchart LR
    P[Partition orders-0] --> S1[Segment 000: old]
    P --> S2[Segment 001: old]
    P --> S3[Segment 002: active]
    S1 -->|Eligible for retention| D[Delete segment]
    S2 -->|Eligible for retention| K[Retain]
    S3 -->|Being written| A[Not deleted like closed segments]
```

Kafka does not delete individual records the exact instant `retention.ms` expires. Retention is enforced per segment and check interval. Hence, data may stay slightly longer than the configured duration, depending on when segments roll and when the next check runs.

### 2.2 Time-Based Retention

For example, a topic has `retention.ms=604800000` (7 days). The broker evaluates segments whose data is older than the retention window and deletes them once eligible. This is a policy allowing data to be kept for a time window, not a guarantee that every record is deleted exactly 7 days after an application timestamp.

If producers send records with inaccurate timestamps or the broker uses a different timestamp policy, segment age determination may also differ from expectations. Understand the topic's timestamp configuration and how segments roll when designing retention.

### 2.3 Size-Based Retention

`retention.bytes` limits the log size per partition. When a partition exceeds the limit, the broker can delete older segments to bring usage back under threshold. Because deletion occurs at the segment level, actual size does not necessarily stop precisely at the configured number.

If producer throughput spikes suddenly, old data can be deleted sooner than expected even if `retention.ms` is set high. When both time and size limits are configured, whichever condition makes a segment eligible first determines the effective data window.

### 2.4 Compact Policy Differs from Delete

With `cleanup.policy=compact`, Kafka retains the latest state per key via log compaction. Older records with the same key may be removed when compaction runs; offsets are not renumbered sequentially, so consumers may observe offset gaps.

A record with a non-null key and a `null` value is a tombstone, indicating the key was deleted. Tombstones are retained for `delete.retention.ms` before becoming eligible for cleanup. Consumers must catch up with the log within an appropriate window if they need to observe tombstones to delete corresponding state.

With `cleanup.policy=compact,delete`, both compaction and retention-based deletion can apply. Compaction is not a full event-history store; if full chronological replay is required, use a topic with suitable retention and design separate storage.

## 3. Log Start Offset and Log End Offset

### 3.1 Partition Read Boundaries

To understand `OffsetOutOfRangeException`, know two boundaries:

- **Log start offset (beginning offset):** the earliest offset the partition still provides for reading after retention/compaction and related log changes.
- **Log end offset:** the next position after the last record appended to the log. This is the current end, not the offset of the last record itself.

For example, a partition has log start offset 120 and log end offset 250. Consumers can start reading from offset 120 onward; offset 250 represents the current end of log, and seeking there makes the consumer wait for new records.

```text
Log start                                             Log end
    120                                                   250
     |----------------------------------------------------|
     readable records                          position waiting for new records
```

Offsets are log sequence numbers, not the count of remaining records. If compaction removes older records, remaining offsets are not renumbered. Reading from 120 to 250 therefore does not guarantee receiving exactly 130 records.

### 3.2 Valid Offsets Do Not Necessarily Have a Record

An offset between log start and log end might have no corresponding data record due to log compaction or special control/batch records. That does not mean the offset is out of range.

Consumers read the log by offset and the broker returns the next surviving records. Do not increment offsets manually assuming every integer in the range represents a readable record.

### 3.3 Fetching Boundaries with the Java Consumer

The Kafka Java Consumer provides `beginningOffsets()` and `endOffsets()`:

```java
Set<TopicPartition> partitions = Set.of(
        new TopicPartition("orders", 0),
        new TopicPartition("orders", 1)
);

Map<TopicPartition, Long> beginnings = consumer.beginningOffsets(partitions);
Map<TopicPartition, Long> ends = consumer.endOffsets(partitions);

for (TopicPartition partition : partitions) {
    System.out.printf("%s start=%d end=%d%n",
            partition,
            beginnings.get(partition),
            ends.get(partition));
}
```

For consumers using `read_committed`, visible boundaries can be affected by open transactions and the last stable offset. When diagnosing, record `isolation.level` alongside log start/end offsets instead of looking at a single number.

## 4. What Is `OffsetOutOfRangeException`?

`OffsetOutOfRangeException` occurs when a consumer asks the broker to fetch from an offset no longer within the partition's valid log range. This error commonly happens when the committed offset is older than the log start offset due to retention, or when the offset exceeds the log end offset due to log truncation, topic recreation, or an application seeking to an invalid position.

### 4.1 Common Causes

1. **Consumer lag exceeds retention:** the consumer is down for too long; the broker deletes old segments before the consumer returns.
2. **Stale committed offset:** the group holds an offset lower than the current log start offset.
3. **Invalid reset or seek offset:** the application calls `seek()` to a position that no longer exists or exceeds log end.
4. **Topic deleted and recreated:** a topic with the same name has a new log starting at an offset lower than or different from the old committed offset.
5. **Log truncated after recovery:** a new leader has a lower end offset than what the consumer saved, e.g., after data loss or log history changes.
6. **Misunderstood retention/compaction:** compaction normally leaves offset gaps; out-of-range occurs only when the requested offset falls outside the log bounds.

### 4.2 Example: Consumer Lag Exceeding Retention

Suppose group `billing-workers` committed offset 100 on partition 0. The consumer stops running for 10 days while the topic retains data for only 7 days. When the consumer returns, the log start offset has risen to 500.

```text
Group committed offset:   100
Current log start offset: 500
Current log end offset:   900
```

The consumer tries to resume from 100, but the broker no longer has data at that position. If the client lacks a suitable reset policy, it receives `OffsetOutOfRangeException`. If it automatically resets to `earliest`, the consumer starts at 500 and skips offsets 100–499 already deleted by retention. Kafka cannot recover records deleted from all replicas.

### 4.3 Offset Greater Than Log End

A committed offset can be greater than the current log end if a topic/partition was recreated or the log was truncated after an incident. For example, the group committed offset 900 while the new log only has end offset 120. Resetting to `earliest` reads from the start of the current log; resetting to `latest` starts at 120 and skips existing data.

This is why you should not assume every out-of-range error requires resetting to `earliest`. Determine whether the offset is below log start or above log end, then pick a policy matching business requirements.

## 5. What Does `auto.offset.reset` Decide?

`auto.offset.reset` applies when a group has no valid committed offset for a partition, or the committed offset is no longer valid in the log. It does not override a still-valid committed offset.

| Value | Behavior | Business Consequence |
|---|---|---|
| `earliest` | Start from the current log start offset | Re-reads all retained data; does not recover deleted data |
| `latest` | Start at the current log end offset | Skips remaining backlog and reads only new records after reset |
| `none` | Do not auto-reset; throw an error when a new offset is needed | Forces the application/operator to decide recovery steps |

Some newer Kafka client versions also offer duration-based options such as `by_duration:<duration>`. Use only when supported by deployed brokers/clients and after checking exact semantics.

### 5.1 `earliest` Does Not Mean Offset 0

If retention deleted offsets 0 through 499, `earliest` starts at log start offset 500. This is the earliest readable record, not the very first record ever written.

### 5.2 `latest` Can Skip Backlog

If a consumer group loses offsets and uses `latest`, the consumer starts from the end of the log. Records already present in the topic prior to reset are not read by that group. Choose `latest` only when the business accepts skipping old backlog or when another synchronization source already guarantees state.

### 5.3 `none` Helps Prevent Silent Resets

For financial systems or event pipelines where silently skipping data is unacceptable, `none` forces errors to be surfaced and handled deliberately. If the group has no valid committed offset, the client can raise `NoOffsetForPartitionException`; if the consumer fetches from an offset outside the log range, the client can raise `OffsetOutOfRangeException`. Applications must distinguish both cases, log group/topic/partition/offset, compare log bounds, and execute a reset after an operational decision.

## 6. Java Example Handling Out-of-Range Offsets

### 6.1 Configuring So the Application Decides

```java
Properties props = new Properties();
props.put(ConsumerConfig.BOOTSTRAP_SERVERS_CONFIG, "localhost:9092");
props.put(ConsumerConfig.GROUP_ID_CONFIG, "billing-workers");
props.put(ConsumerConfig.KEY_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class.getName());
props.put(ConsumerConfig.VALUE_DESERIALIZER_CLASS_CONFIG,
        StringDeserializer.class.getName());
props.put(ConsumerConfig.ENABLE_AUTO_COMMIT_CONFIG, false);
props.put(ConsumerConfig.AUTO_OFFSET_RESET_CONFIG, "none");
```

With `none`, the consumer will not auto-select `earliest` or `latest` when initializing or recovering offsets. If an old committed offset is outside the log range, the application may receive `OffsetOutOfRangeException` during `poll()`. If the group has no committed offset yet, the error may be `NoOffsetForPartitionException`.

### 6.2 Moving the Consumer to the Earliest Retained Offset

The snippet below illustrates one policy: when offsets are out of range, seek affected partitions to the current log start offset. This is appropriate only if the business accepts reading remaining retained data and discarding what retention already deleted.

```java
while (true) {
    ConsumerRecords<String, String> records;
    try {
        records = consumer.poll(Duration.ofMillis(500));
    } catch (OffsetOutOfRangeException exception) {
        Set<TopicPartition> invalidPartitions =
                exception.offsetOutOfRangePartitions().keySet();

        Map<TopicPartition, Long> beginnings =
                consumer.beginningOffsets(invalidPartitions);

        for (TopicPartition partition : invalidPartitions) {
            Long earliest = beginnings.get(partition);
            if (earliest != null) {
                consumer.seek(partition, earliest);
            }
        }
        continue;
    }

    for (ConsumerRecord<String, String> record : records) {
        processIdempotently(record);
    }

    if (!records.isEmpty()) {
        consumer.commitSync();
    }
}
```

In production, add logging/metrics for each reset, distinguish offsets below log start from offsets above log end, and avoid automatically choosing `earliest` for every cause. If an offset exceeds log end due to topic recreation, verify the exact topic/cluster before continuing.

### 6.3 Checking Before Seeking

You can compare requested offsets against both bounds:

```java
Map<TopicPartition, Long> beginnings = consumer.beginningOffsets(partitions);
Map<TopicPartition, Long> ends = consumer.endOffsets(partitions);

for (TopicPartition partition : partitions) {
    long start = beginnings.get(partition);
    long end = ends.get(partition);
    long requested = requestedOffsets.get(partition);

    if (requested < start) {
        // Data before log start is no longer in the log.
    } else if (requested > end) {
        // Requested offset exceeds the current end of log.
    }
}
```

This is illustrative diagnostic logic; handle cases where metadata changes between querying bounds and seeking/fetching. The broker remains the final authority when the consumer fetches.

## 7. Configuration in Spring Kafka

### 7.1 Choosing a Reset Policy

Example Spring Boot configuration starting from the earliest retained data if the group has no valid offsets:

```yaml
spring:
  kafka:
    consumer:
      group-id: billing-workers
      auto-offset-reset: earliest
      enable-auto-commit: false
```

If you need to force operator intervention on abnormal offsets, configure `auto-offset-reset: none` if supported by the Kafka client in use. In that case, ensure observability and container-level error recovery procedures exist; do not rely solely on infinite retries.

### 7.2 Listener Containers and Exceptions

The Spring Kafka listener container wraps the underlying Kafka consumer. Errors thrown directly inside `poll()` such as offset out-of-range surface at the container/consumer layer rather than inside `@KafkaListener` methods, because the listener receives records only after `poll()` succeeds.

Configure logging, container error handling, and monitoring appropriate to your Spring Kafka version. `DefaultErrorHandler` primarily handles errors while the listener processes records; do not assume it can fix every fetch/offset error occurring before the listener is invoked.

If manual seek/reset control is needed, use container-level hooks and consumer-thread APIs supported by your Spring Kafka version's documentation, or manage `KafkaConsumer` directly in a dedicated component. Respect thread safety: `KafkaConsumer` is not thread-safe and must only be accessed from its owning thread.

## 8. Resetting Committed Offsets with Admin Tools

Kafka provides `kafka-consumer-groups.sh` to view and reset offsets. Before resetting, the consumer group must be inactive (no active members) as required by the tool.

### 8.1 Inspecting Offsets and Lag

```bash
kafka-consumer-groups.sh --bootstrap-server kafka-1:9092 \
  --describe --group billing-workers
```

Compare `CURRENT-OFFSET`, `LOG-END-OFFSET`, and `LAG`. When investigating retention, also compare partition beginning offsets to see whether committed offsets fell below log start.

### 8.2 Dry Run Before Resetting

Example resetting the group to the earliest retained offset of topic `orders`:

```bash
kafka-consumer-groups.sh --bootstrap-server kafka-1:9092 \
  --group billing-workers --topic orders \
  --reset-offsets --to-earliest --dry-run
```

Only after verifying planned results and confirming business impact, execute:

```bash
kafka-consumer-groups.sh --bootstrap-server kafka-1:9092 \
  --group billing-workers --topic orders \
  --reset-offsets --to-earliest --execute
```

Other reset options may include `--to-latest`, `--to-offset`, `--shift-by`, or `--to-datetime` depending on CLI version. Verify partition scope, time marks, and record counts to be re-read before executing.

Resetting offsets changes the group's checkpoint; it does not restore records deleted by retention. If data older than log start is required, retrieve it from backups, archives, another replay source, or another cluster replica/mirror.

## 9. Designing Retention Around Replay Requirements

### 9.1 Calculating Minimum Retention Window

If the system must tolerate a maximum consumer outage \(T_{outage}\), incident detection and recovery time \(T_{recovery}\), plus a safety buffer \(T_{buffer}\), the retention window should satisfy:

\[
RetentionWindow \geq T_{outage} + T_{recovery} + T_{buffer}
\]

For example, if a service can experience a 2-day outage, needs 1 day to recover and catch up, and keeps a 2-day buffer, retention should be at least 5 days. This is a time-based minimum; also verify size-based retention and data growth rates.

### 9.2 Estimating Storage Capacity

Estimate log storage across all replicas:

\[
Storage \approx IngressRate_{avg} \times RetentionSeconds
\times CompressionRatio \times ReplicationFactor
\]

For example, a topic receives 20 MB/s on average, retains 5 days, has a 0.5 compression ratio, and RF=3:

\[
20 \times 432000 \times 0.5 \times 3
= 12,960,000\ MB \approx 12.96\ TB
\]

This estimates replica data before overhead. Add indexes, segments, headroom, growth, reassignments, and broker recovery space. When configuring `retention.bytes`, check per-partition limits so a hot partition does not expire data faster than the rest.

### 9.3 Consumer Lag Must Stay Inside the Retention Window

Consumer lag should be monitored in both offset count and backlog time. A lag of 1 million records may represent a few minutes at high throughput or several days at low throughput. To assess out-of-range risk, estimate how long the consumer needs to catch up and compare it against the remaining retention window.

If consumer processing speed is equal to or slower than the ingestion rate, lag will not shrink. Increasing retention alone only delays when old data gets deleted; you must scale processing capacity, eliminate bottlenecks, or adjust data flow.

## 10. Recovery Runbook for `OffsetOutOfRangeException`

1. **Capture context:** group ID, topic, partition, committed/requested offset, `isolation.level`, and error timestamp.
2. **Read log bounds:** retrieve beginning offset and end offset of the failing partition.
3. **Identify cause:** offset below log start from retention, above log end from topic recreate/truncation, or an invalid application seek.
4. **Assess lost data:** determine the unreadable offset range and whether archives/backups/source replays exist.
5. **Choose policy:** `earliest` to read retained data, `latest` to skip backlog, or reset to an approved specific offset/datetime.
6. **Stop group before admin reset:** ensure no active members exist if using CLI reset.
7. **Dry run and confirm:** inspect new offsets per partition and estimate records to replay or skip.
8. **Execute and restart:** reset offsets or seek per chosen policy.
9. **Reconcile:** verify lag, duplicates, business data, and commit progress after recovery.
10. **Prevent recurrence:** adjust retention, consumer capacity, lag alerts, and restart procedures.

Do not immediately reset to `latest` just to clear the error. That can make the consumer silently skip the entire remaining backlog. Nor should you blindly reset to `earliest` if replaying could cause duplicate side effects or heavy database load.

## 11. Common Misconceptions

**"Offset retention and topic retention are the same."** Incorrect. One keeps records in partition logs; the other keeps consumer group committed offsets.

**"`earliest` always reads from offset 0."** It reads from the current log start offset, which may be higher than 0 due to retention.

**"Compaction restarts offsets from zero."** Compaction removes older records per key without renumbering offsets; consumers normally observe offset gaps.

**"Expired offsets mean the topic lost data."** Incorrect. A group can lose its checkpoint while records still remain in the topic.

**"OffsetOutOfRange is always caused by retention."** It can result from invalid seeks, recreated topics, or truncated logs where requested offsets exceed end offsets.

**"Resetting offsets recovers deleted records."** Resetting only moves the read position. Data removed from the log cannot be restored by an offset reset.

**"`latest` is safe because the consumer starts at the newest record."** It can skip the backlog currently in the topic. Use only when the business accepts dropping older data.

## 12. Operational Checklist

- `retention.ms` and `retention.bytes` match outage durations and catch-up capacity.
- Topic retention is tracked separately from `offsets.retention.minutes`.
- `cleanup.policy` is chosen appropriately for event history vs. compacted state.
- Storage capacity is sized for average ingress, compression, and replication factor.
- Beginning/end offsets, committed offsets, and lag are monitored per partition.
- Alerts fire when backlog age approaches the retention window.
- `auto.offset.reset` matches the business impact of missing offsets.
- Dry-run, approval, and execute procedures exist for group offset resets.
- Consumers are idempotent when replay may reprocess records.
- Independent archives/backups or replay sources exist when data older than retention is needed.
- Scenarios where consumers stop longer than retention, group offsets expire, and topics are truncated/recreated have been tested in staging.

## Conclusion

Topic retention governs how long records survive in partition logs; offset retention governs whether a group's committed offsets remain saved. When a consumer requests an offset below log start or above log end, the broker may return `OffsetOutOfRangeException`. `auto.offset.reset` chooses `earliest`, `latest`, or `none` when no valid offset exists, but it cannot recover deleted data.

When operating KAFKA, design retention for outage and catch-up windows, track lag against log start, understand segment deletion and compaction, and handle out-of-range errors by inspecting log bounds before resetting. For critical business systems, use dry runs, reconciliation, and idempotency for safe replay. This ensures controlled consumer recovery and avoids silently skipping data.
