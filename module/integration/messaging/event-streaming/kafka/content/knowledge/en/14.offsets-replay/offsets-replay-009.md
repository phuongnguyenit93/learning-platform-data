# Replaying Compacted Topics and Unrecoverable Data

Kafka allows consumers to replay data by starting from an older offset or using a new consumer group. However, replay capability depends on what data still exists in the log. For topics with **log compaction** enabled, Kafka actively removes older versions of the same key; tombstones representing key deletions can also be cleaned up after a period of time. Therefore, replaying a compacted topic does not mean recovering the complete event history.

It is important to distinguish **replaying the remaining log** from **recovering deleted history**. An offset reset only changes the read position. It does not make Kafka regenerate records removed by compaction or retention. If audit trails or historical data recovery are required, the system must maintain another storage source such as an append-only event log, database backup, or archive.

## 1. What Does Replay Actually Mean in Kafka?

Each partition is a log with monotonically increasing offsets. A consumer group saves committed offsets individually per partition; when a consumer restarts, it normally resumes from the committed position. Replay is the deliberate act of moving the read position back to an older offset to reprocess records still present in the log.

Ways to start replaying:

- Create a new consumer group and use `auto.offset.reset=earliest` to read from the earliest retained offset.
- Stop all consumers in a group and reset offsets using `kafka-consumer-groups.sh`.
- Use the `seek()` API to set the read position for manually assigned partitions or within a dedicated control flow.
- Choose offsets by timestamp using `offsetsForTimes()` when starting from a point in time that still has data.

`auto.offset.reset=earliest` applies only when the group has no valid committed offset—for example, a new group or an offset outside the retained log range. If the group already has valid offsets, Kafka resumes from those offsets; changing the setting to `earliest` does not automatically rewind the group to the start of the topic.

"Beginning of the topic" in a replay context means the partition's **current log start offset**. It may be greater than 0 because retention or compaction removed older data. Hence, `earliest` does not mean offset 0 or the very first record ever written.

## 2. Compacted Topics Retain the Latest State, Not Every Version

With `cleanup.policy=compact`, the Kafka log cleaner runs in the background on eligible segments to remove older records sharing the same key. Once compaction finishes on a log region, the remaining data represents the latest value per key within the retained log range.

For example, topic `customer-state` contains the following records:

| Offset | Key | Value | Meaning |
|---:|---|---|---|
| 10 | `customer-42` | `{"tier":"BASIC"}` | Initial state |
| 18 | `customer-42` | `{"tier":"SILVER"}` | State update |
| 25 | `customer-42` | `{"tier":"GOLD"}` | Latest state |
| 31 | `customer-77` | `{"tier":"BASIC"}` | Another key |

After the cleaner processes the corresponding segments, Kafka can remove offsets 10 and 18, keeping only the latest record for `customer-42` at offset 25 alongside the state of other keys. Offsets are not renumbered; consumers may observe gaps between offsets.

```mermaid
flowchart TD
    A["Log before compaction"] --> B["customer-42: BASIC @10"]
    A --> C["customer-42: SILVER @18"]
    A --> D["customer-42: GOLD @25"]
    A --> E["customer-77: BASIC @31"]
    B --> F["Log cleaner by key"]
    C --> F
    D --> F
    E --> F
    F --> G["Log after compaction"]
    G --> H["customer-42: GOLD @25"]
    G --> I["customer-77: BASIC @31"]
```

Therefore, replaying a compacted topic can reconstruct the **current state** of keys still represented in the log. It cannot reconstruct the BASIC → SILVER → GOLD transitions if older versions have been removed by the cleaner.

Compaction is asynchronous. Immediately after writing a new record, older versions may still be readable until the cleaner processes the segment. Do not rely on the pre-compaction window to treat a compacted topic as an event history store.

## 3. Tombstones and Limits on Recovering Deletions

On a compacted topic, a record with a non-null key and a null value is a **tombstone**. It marks that the key's state should be deleted. The cleaner uses tombstones to remove older value versions of the same key, and later the tombstone itself can be removed from the log after a retention window.

Example:

| Offset | Key | Value | Meaning |
|---:|---|---|---|
| 25 | `customer-42` | `{"tier":"GOLD"}` | Key currently exists |
| 40 | `customer-42` | `null` | Tombstone: delete key |

After compaction runs, previous values of `customer-42` can disappear. The tombstone is kept for the configured `delete.retention.ms` so consumers have a chance to observe the deletion. After that period, a subsequent compaction pass can remove the tombstone from the log.

This leads to two different outcomes:

- Consumer reads the tombstone: it can delete the key from its projection, cache, or state store.
- Consumer starts reading after the tombstone has been cleaned up: it never sees the deletion marker. If the target system still holds an older copy, the consumer may not know the key was ever deleted.

```mermaid
flowchart TD
    A["Old value of key"] --> B["Producer writes tombstone: key + null"]
    B --> C["Compaction removes old values"]
    C --> D["Retain tombstone for delete.retention.ms"]
    D --> E{"Cleaner runs after expiry?"}
    E -->|No| F["Consumer can still read deletion marker"]
    E -->|Yes| G["Tombstone may be removed from log"]
    G --> H["Future replay no longer sees the deletion"]
```

`delete.retention.ms` is a tombstone retention window, not an exact deletion timestamp. A tombstone becomes eligible for removal when the cleaner processes the relevant segment. Consumers must complete scanning to build a snapshot within a timeframe compatible with the tombstone retention policy.

## 4. Why Might Replaying a Compacted Topic Fail to Recover Sufficient Data?

There are several reasons a replay may not see the data an application expects:

| Cause | What Remains in Kafka | Replay Consequence |
|---|---|---|
| Compaction removed old versions of the same key | Only the latest value remains in compacted regions | Change history cannot be reconstructed |
| Tombstones were cleaned up | Potentially no records remain for the deleted key | Consumer does not know the key was ever deleted |
| `retention.ms` or `retention.bytes` deleted segments | Records in old segments are gone | Log start offset advances; replay cannot read deleted portions |
| Topic uses `compact,delete` | Both compaction and retention segment deletion apply | Even the latest value can be lost when segments are deleted under retention |
| Topic or partition deleted/recreated | Old log no longer exists in the current topic | Offset reset cannot restore the old log |
| Unclean leader election or severe storage failure | Elected replica may lack acknowledged records | Some data may be missing from the current history |

Compaction is not a backup. Replication is not a historical backup either: replicas mirror the same log and undergo the same compaction/retention. When an older record is compacted away or a segment is deleted by policy, follower replicas do not preserve an independent historical copy for replay.

## 5. `earliest` Only Reads from the Existing Log Start Offset

Suppose a partition previously had offsets 0 through 999. After retention or compaction, the current log start offset is 420 and the log end offset is 1000. A new consumer group with `auto.offset.reset=earliest` will start from the earliest readable offset, around offset 420, not offset 0.

If a group committed offset 120 and that offset is no longer in the log, the consumer encounters an offset-out-of-range situation. The `auto.offset.reset` policy governs how the client repositions:

- `earliest`: move to the remaining log start offset.
- `latest`: move to the end of the log at reset time.
- `none`: raise an error so the application handles it explicitly.

Choosing `latest` can cause the application to skip the entire remaining log before the end; use it only when that is the intended behavior. Choosing `earliest` can re-read the remaining portion, but cannot recover deleted data.

You can inspect offset ranges via the Admin API:

```java
try (AdminClient admin = AdminClient.create(adminProps)) {
    Map<TopicPartition, OffsetSpec> earliestRequests = new HashMap<>();
    Map<TopicPartition, OffsetSpec> latestRequests = new HashMap<>();

    for (TopicPartition partition : partitions) {
        earliestRequests.put(partition, OffsetSpec.earliest());
        latestRequests.put(partition, OffsetSpec.latest());
    }

    Map<TopicPartition, ListOffsetsResult.ListOffsetsResultInfo> earliest =
            admin.listOffsets(earliestRequests).all().get();
    Map<TopicPartition, ListOffsetsResult.ListOffsetsResultInfo> latest =
            admin.listOffsets(latestRequests).all().get();

    for (TopicPartition partition : partitions) {
        long start = earliest.get(partition).offset();
        long end = latest.get(partition).offset();
        System.out.printf("%s start=%d end=%d%n", partition, start, end);
    }
}
```

This is an example of checking the range; `partitions` must be fetched from topic metadata and `adminProps` must have appropriate permissions. For compacted topics, the start/end range does not indicate that every offset in between still holds a record, since compaction creates gaps. Nor does it indicate which old versions were deleted.

## 6. Replaying a Compacted Topic to Build a Snapshot

A compacted topic is commonly used as a changelog for the latest state. To rebuild a projection from scratch:

1. Create a new group or reset the existing group once the group is completely stopped.
2. Start from the surviving log start offset of each partition.
3. Read all remaining records and upsert values by key.
4. When encountering a tombstone (null value), delete the key from the projection.
5. Track scan progress and mark the snapshot complete only after reading up to the appropriate log boundary on all partitions.
6. After the snapshot completes, transition to processing new records continuously.

The consumer must distinguish a true null value from the string `"null"`, JSON `null`, or an empty payload. Those payloads are not tombstones at the Kafka record level.

### Scan Duration and `delete.retention.ms`

If building the snapshot takes longer than `delete.retention.ms`, the cleaner may remove tombstones while the consumer is still scanning. A consumer starting at an old offset that has not yet reached the tombstone position may miss the deletion marker if it gets cleaned up before being read. The snapshot could then retain keys that had been deleted.

Therefore, tombstone retention must be long enough for a new consumer to scan the full log under realistic conditions. Measure bootstrap speed, topic size, partition count, consumer throughput, and recovery time; do not leave `delete.retention.ms` at default blindly.

For strict snapshot consistency requirements, design a snapshot/changelog workflow with clear boundaries, scan-time controls, and the ability to replay new changes occurring during the snapshot. Finishing a single `poll()` drain does not by itself prove the snapshot is consistent across all partitions.

## 7. Safely Resetting Offsets with Kafka Tools

Before replaying, identify the group, topic, partitions, and retained data range. For example, inspect group progress:

```bash
kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --group customer-projection \
  --describe
```

To preview moving the group to `earliest` for a compacted topic:

```bash
kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --group customer-projection \
  --topic customer-state \
  --reset-offsets \
  --to-earliest \
  --dry-run
```

Only after confirming the group is stopped and the dry-run scope is accurate, execute:

```bash
kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --group customer-projection \
  --topic customer-state \
  --reset-offsets \
  --to-earliest \
  --execute
```

Kafka versions can differ in options and partition specification syntax. Check `--help` for your exact distribution. Offset resets normally require the consumer group to have no active members; never run a reset while consumers are actively processing.

`--to-earliest` moves offsets to each partition's earliest remaining position. For compacted topics, it neither restores older versions removed by compaction nor brings back expired tombstones.

An alternative is creating a new group ID, configuring `auto.offset.reset=earliest`, and running a new consumer. This avoids modifying the existing group's offsets, but requires managing the new group and ensuring the target system accepts state reconstruction. Do not create a new group if side effects are non-idempotent or could trigger unintended duplicate notifications or payments.

## 8. Time-Based Replay Also Cannot Recover Deleted Data

`offsetsForTimes()` finds the first offset whose timestamp is greater than or equal to a target timestamp per partition. It is useful when replaying from a business point in time, yet it searches only within the surviving log.

```java
Map<TopicPartition, Long> timestamps = new HashMap<>();
long replayFrom = Instant.parse("2026-01-01T00:00:00Z").toEpochMilli();

for (TopicPartition partition : partitions) {
    timestamps.put(partition, replayFrom);
}

Map<TopicPartition, OffsetAndTimestamp> positions =
        consumer.offsetsForTimes(timestamps);

for (TopicPartition partition : partitions) {
    OffsetAndTimestamp position = positions.get(partition);
    if (position != null) {
        consumer.seek(partition, position.offset());
    }
}
```

This snippet assumes the consumer has already called `assign(partitions)` or received corresponding assignments before `seek()`. If the timestamp precedes the log start offset, the result cannot take the consumer back to deleted data. For compacted topics, intermediate records before that mark may already have been removed even if the timestamp still lies within the desired historical window.

## 9. Which Data Is Truly Unrecoverable from Kafka?

Without an independent historical copy, the following cases cannot be recovered merely by resetting offsets:

**Older versions removed by compaction.** Kafka retains only the latest state per key; old offsets no longer hold records to read.

**Tombstones cleaned up.** Both the deletion marker and old values may be gone. Replay cannot infer that a key once existed and was deleted without another audit/event log.

**Segments deleted by retention.** Once `retention.ms` or `retention.bytes` expires a segment, records in that segment no longer exist in the active log. `earliest` only starts at what remains.

**Topic deleted and recreated.** A new topic does not carry the old log. Recreating a topic with the same name does not restore prior offsets or data.

**Last replica lost or log truncated.** Unclean leader election can promote an out-of-ISR replica and lose acknowledged records missing on that replica. Without an independent copy, Kafka cannot rebuild the lost log segment.

**Data deleted manually or unrecoverable storage corruption.** Deleting log directories, disk failures, or operator errors can eliminate every remaining replica of a partition.

Aborted transactional records or records hidden from `read_committed` consumers are a different case: records may be invisible due to isolation level, which does not mean an offset reset can make them committed. Distinguish data hidden by transaction visibility from data removed by compaction/retention.

## 10. Replication Does Not Replace Backups and Archives

Replication protects availability and maintains copies of the active log across multiple brokers. It does not create an immutable historical archive. When leaders and followers both apply compaction or retention, old versions are removed on all replicas under the same policy.

To enable historical data recovery, establish a storage source independent of Kafka:

| Need | Appropriate Mechanism |
|---|---|
| Reconstruct latest state | Compacted topic, changelog, or database snapshot |
| Audit every change | Append-only event topic with suitable retention and/or immutable archive |
| Recover after accidental topic deletion | Independent backup/replication or off-cluster archive |
| Replay old events after compaction | Dedicated event store, object storage archive, or authoritative data source |
| Recover from a corrupted projection | Rebuild from complete event history or reliable snapshot plus subsequent changelog |

A Kafka Connect Sink can copy an event log to object storage or a data lake, provided format, partitioning, retention, completeness checks, and a restore procedure are configured. A sink only serves as a backup when the destination truly retains complete history and can be re-read independently.

For critical data, define RPO/RTO, snapshot frequency, archive retention, delete permissions, checksum verification, and restore drills. A backup that has never been test-restored does not prove recoverability.

## 11. Decision Workflow Before Replaying

Before resetting offsets, answer these questions:

1. Is the topic append-only or compacted? Does it use `compact,delete`?
2. What are the current log start/end offsets of each partition?
3. Is the consumer group active? Are any workers still processing records?
4. Is the goal rebuilding the latest state, re-running business logic, or recovering audit history?
5. Which keys received tombstones? Are the tombstones still in the log, or could `delete.retention.ms` have expired?
6. Are side effects idempotent? Could replay send duplicate emails, process payments, or issue duplicate commands?
7. Is there an independent snapshot/archive/event log to restore what compaction or retention removed?
8. Can post-replay results be verified via counts, event IDs, aggregate versions, or reconciliation against an authoritative source?

Safe operational workflow:

1. Stop the consumer group and confirm zero active members are processing.
2. Save current committed offsets and group state for comparison.
3. Check log start/end offsets, cleanup policy, retention, and tombstone retention.
4. Decide between replaying from the remaining log vs. restoring from archive/snapshot.
5. Run `--dry-run` or test in a separate group/environment before resetting a production group.
6. Ensure consumers handle tombstones, idempotency, and errors with the right semantics.
7. Monitor lag, replay rate, errors, DLT, and downstream capacity.
8. Reconcile results; switch traffic back only after the projection reaches the expected state.

## 12. Common Misconceptions

- **"Resetting to earliest will re-read the entire history."** `earliest` is the surviving log start offset, not necessarily 0.
- **"A compacted topic is an event store."** Compaction removes older versions of the same key; it keeps latest state rather than guaranteeing full history.
- **"Tombstones last forever."** Tombstones are kept per `delete.retention.ms` and can be removed by the cleaner.
- **"Increasing retention after data is deleted will recover it."** New settings affect only surviving data going forward; they do not recreate deleted segments.
- **"A high replication factor is a backup."** Replicas mirror the same log and undergo the same compaction and retention.
- **"Time-based replay can retrieve old events."** Timestamp lookup only finds offsets within the retained log.
- **"A new consumer group always starts at offset 0."** It starts at the earliest surviving offset if reset is configured to `earliest` and no valid offset exists.
- **"Reading a compacted topic once produces a consistent snapshot regardless of duration."** Consumers must scan within a timeframe consistent with tombstone retention and boundaries for new data.

## 13. Checklist for Protecting Replay Capability

- [ ] Distinguish append-only event topics from compacted state topics.
- [ ] Do not use a compacted topic as the sole audit source when every version is needed.
- [ ] Set `delete.retention.ms` long enough for realistic bootstrap/snapshot duration.
- [ ] Configure `retention.ms`, `retention.bytes`, and `cleanup.policy` per replay and storage requirements.
- [ ] Monitor log start offsets, consumer lag, and compaction/retention rates.
- [ ] Consumers treat tombstones as deletions; do not confuse null with empty payloads or JSON null.
- [ ] Perform replay only after stopping the group and saving current committed offsets.
- [ ] Side effects are idempotent or backed by a post-replay reconciliation process.
- [ ] Maintain an independent event archive, snapshot, or backup for data needing historical recovery.
- [ ] Periodically test restores and verify archive completeness.

Replaying a compacted topic can reconstruct the state still retained by Kafka, but cannot regenerate older versions removed by compaction, tombstones cleaned up, or segments expired past retention. Use offset resets to control read positions, use compacted topics for state, and maintain independent event history/backups when business requirements demand historical data recovery.
