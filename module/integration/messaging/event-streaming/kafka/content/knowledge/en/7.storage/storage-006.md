# Time-Based and Size-Based Retention and Segment Deletion

## Lesson Objectives

Kafka stores records in the log of each partition. When a topic uses the `delete` policy, the broker retains log segments within a configured time window or size limit and deletes older segments that meet eligibility conditions. This mechanism determines how long consumers can replay data, how much disk capacity must be provisioned, and how the cluster reacts as write rates increase.

After this lesson, you will be able to:

- Distinguish time-based retention from size-based retention.
- Explain why Kafka deletes log segments instead of deleting individual records as soon as they expire.
- Understand the roles of `retention.ms`, `retention.bytes`, `segment.ms`, `segment.bytes`, and retention check intervals.
- Estimate storage capacity from write rate, retention duration, partition count, and replication factor.
- Inspect and modify topic-level retention using Kafka CLI.
- Identify risks when consumer lag exceeds data retention duration.
- Distinguish topic retention from tombstone retention and consumer group offset retention.

## 1. What Is Retention?

Retention is the policy defining how long Kafka keeps data in the log or up to what size the log may grow. With `cleanup.policy=delete`, Kafka deletes old segments once they satisfy the retention policy criteria. Producers do not need to issue delete commands after consumers finish reading; consumers also do not delete records merely by committing offsets.

For example, the `orders` topic is configured to retain data for 7 days. A consumer reading a record today does not cause that record to be deleted immediately. Another consumer can re-read the same record as long as the data remains in the log and the offset is still valid.

Retention directly impacts:

- **Replay capability:** how far back consumers can re-read historical data.
- **Recoverability:** whether applications can rebuild state after failures or consumer redeployments.
- **Disk capacity:** longer retention generally requires more storage.
- **Consumer lag:** slow consumers risk losing access to old records if data is deleted before they read up to it.
- **Operational cost:** data stored across all replicas consumes physical disk capacity.

Retention is a topic storage policy, not a mechanism confirming that all consumers have finished processing the data.

## 2. Time-Based Retention

### 2.1. `retention.ms`

`retention.ms` is a topic configuration specifying the maximum time to keep logs under the delete policy, measured in milliseconds. Brokers also have a default setting `log.retention.ms`; topics can override this value.

Example:

```properties
retention.ms=604800000
```

This value corresponds to 7 days:

\[
7 \times 24 \times 60 \times 60 \times 1000
= 604\,800\,000\text{ ms}
\]

Other common configurations:

| Value | Meaning |
|---|---|
| `retention.ms=86400000` | Retain by time for about 1 day |
| `retention.ms=604800000` | Retain by time for about 7 days |
| `retention.ms=2592000000` | Retain by time for about 30 days |
| `retention.ms=-1` | Do not enforce a time-based retention limit |

Setting `-1` does not mean data is permanently protected from all operations. A topic can still be deleted, partitions can be altered by administrative actions, storage can fail, or another policy can cause data removal.

### 2.2. Retention time is not an exact per-record deletion timestamp

Kafka does not run a separate timer for every record and delete it at the exact millisecond it expires. Records reside in log segments. The retention manager inspects closed segments and deletes segments once they become eligible.

Consequently, the time a record disappears can be later than the configured retention mark because:

- Brokers check logs only periodically.
- A segment must be closed (rolled) before becoming eligible for deletion.
- Kafka deletes by segment, not by trimming individual records inside an active segment.
- The timestamps used to evaluate segment age depend on the log's timestamp policy.

With `CreateTime`, record timestamps are supplied by producers; skewed producer clocks or misassigned timestamps can affect how segment age is evaluated. With `LogAppendTime`, the broker assigns timestamps when appending records. When strict retention SLAs are needed, examine timestamp policy, segment rolling, and cleanup check intervals together.

### 2.3. Retention check interval

Brokers use `log.retention.check.interval.ms` to define how frequently logs are checked for segments eligible for deletion. Typical values across distributions are a few minutes, though you should verify your cluster's actual configuration.

A shorter check interval lets the broker detect expired segments sooner, but does not turn retention into instantaneous deletion. The active segment still has to roll before deletion. Do not lower the check interval excessively just to chase exact deletion timing without evaluating I/O cost and metadata load.

## 3. Size-Based Retention

### 3.1. `retention.bytes`

`retention.bytes` limits the log size **per partition** when using the `delete` policy. When a partition exceeds the limit, Kafka can delete older segments to bring the log back under the threshold.

Example:

```properties
retention.bytes=10737418240
```

This value equals roughly 10 GiB per partition. If a topic has 12 partitions and all approach the limit, one copy of the topic can occupy approximately 120 GiB, excluding indexes, overhead, and distribution skew.

Common values:

| Value | Meaning |
|---|---|
| `retention.bytes=1073741824` | About 1 GiB per partition |
| `retention.bytes=10737418240` | About 10 GiB per partition |
| `retention.bytes=-1` | Do not enforce a size-based retention limit |

Do not confuse `retention.bytes` with the total size of the entire topic or the entire cluster. It applies per partition log; total topic size depends on partition count and the actual data in each partition.

### 3.2. Log and segment sizes

A partition log is split into multiple segments. Each segment typically includes a data file and indexes supporting offset/timestamp lookups. `segment.bytes` sets the target segment size; `segment.ms` limits how long an active segment stays open before rolling.

Example:

```properties
segment.bytes=1073741824
segment.ms=604800000
```

In this example, segments have a target size of about 1 GiB and roll on a time limit of about 7 days. This is an illustrative configuration, not a default recommendation for every workload.

A segment can roll when either its size threshold or time condition is reached. The active segment receives new records; rolled segments become older segments eligible for retention/cleanup.

### 3.3. Why can `retention.bytes` be exceeded temporarily?

Kafka deletes by segment. Suppose a partition has a 10 GiB limit, a 1 GiB target segment size, and the log currently holds 10.4 GiB. The current segment may still be active; Kafka does not truncate part of a segment to immediately snap the log down to exactly 10 GiB. Once the segment rolls and cleanup runs, the broker can delete one or more old segments, reducing disk usage in steps.

Therefore, `retention.bytes` is a limit enforced per segment and cleanup cycle, not an exact byte-level hard cap at every instant. Provision headroom to allow log growth between rolls and cleanup passes.

## 4. Configuring Both `retention.ms` and `retention.bytes`

If a topic has `cleanup.policy=delete` and both settings are bounded, Kafka can delete old segments when either the time condition **or** the size condition triggers deletion. In other words, data can be removed according to whichever limit is reached first.

Example:

```properties
cleanup.policy=delete
retention.ms=604800000
retention.bytes=10737418240
```

The topic targets keeping up to about 7 days and up to about 10 GiB per partition. If a partition grows rapidly and hits the size limit before 7 days, older segments can be deleted sooner. If traffic is low, time-based retention can delete data even before the partition reaches 10 GiB.

| Scenario | Condition that may trigger deletion |
|---|---|
| Low traffic, small log, but segments exceed age | `retention.ms` |
| High traffic, partition exceeds size threshold before aging out | `retention.bytes` |
| Both conditions are met | Eligible old segments are deleted during cleanup |
| One is set to `-1` | That condition does not bound retention; the other condition still applies |

If the business requires consumers to have at least 7 days to replay, do not merely set `retention.ms=7 days` while leaving `retention.bytes` too low. The size limit could purge data before 7 days elapse. Verify both conditions alongside peak growth rates.

## 5. How Does Segment Deletion Work?

A simplified lifecycle:

```text
Producer appends record
         |
         v
Active segment receives data
         |
         v
Reached segment.bytes or segment.ms?
         |
         v
Roll to new segment
         |
         v
Retention manager checks old segments
         |
         v
Reached retention time or size?
       /       \
     No         Yes
      |          |
      v          v
   Retain    Mark/delete segment
                 |
                 v
           Reclaim disk space
```

These steps describe the concept. Kafka also enforces rules regarding the final segment, log start offset, transactions, and compaction. Therefore, do not assume every record is deleted immediately once its timestamp crosses the threshold.

### 5.1. Segment roll

Segment rolling closes the current segment and opens a new one. Influencing factors include:

- `segment.bytes`: segment size threshold.
- `segment.ms`: maximum time before rolling a segment.
- `segment.jitter.ms`: random jitter that can be applied to prevent many logs from rolling simultaneously.
- Index limits and internal log conditions.

If a topic has very low traffic and a long `segment.ms`, a segment can stay open for a long time before closing. That can delay retention-based deletion later than expected. Tuning segment rolling can make cleanup timelier, at the cost of more files and metadata.

### 5.2. File deletion and space reclamation

When a segment becomes eligible, Kafka removes the segment from the log and deletes files via the broker's filesystem mechanism. Certain configurations can delay physical file deletion briefly to avoid disrupting in-flight file reads. Thus, OS-reported free space may not increase at the exact moment a segment is removed from the log.

Monitor both Kafka log sizes and filesystem usage. If the two diverge briefly, check segment deletion delay, open file handles, filesystem state, and cleanup processes before concluding retention is broken.

## 6. `cleanup.policy`: delete and compact

Time/size retention is generally understood alongside `cleanup.policy`.

### 6.1. `cleanup.policy=delete`

With `delete`, Kafka deletes old segments based on `retention.ms` and/or `retention.bytes`. This model fits event streams needing history retained for a window of time, such as `orders`, `payments`, or `application-events`.

Consumers can replay records still within retention. Once segments are deleted, a consumer whose offset points to removed data can no longer read those records. Applications must handle out-of-range offsets per appropriate policy, such as halting to investigate or using `auto.offset.reset` if business logic permits jumping to an available position.

### 6.2. `cleanup.policy=compact`

With `compact`, Kafka retains the latest value per key via compaction. This fits topics representing the current state of each entity, such as device configurations or account profiles.

Compaction does not mean only a single record per key exists immediately. The cleaner runs in the background; active segments and uncompacted segments can still contain multiple versions of the same key. A consumer reading from the beginning may see multiple versions before compaction completes.

### 6.3. `cleanup.policy=compact,delete`

Compaction can be combined with time/size retention. In this case, compaction preserves the latest state per key within the retained data range, while the delete policy can remove segments eligible by retention. Clearly define replay and state-rebuild requirements before combining both policies.

### 6.4. `delete.retention.ms` is not `retention.ms`

In compacted topics, a record with a key and a `null` value is called a **tombstone**, typically representing deletion of that key. `delete.retention.ms` specifies how long tombstones are kept so consumers have a chance to observe the deletion before the tombstone itself is removed during compaction.

The two settings serve different purposes:

| Configuration | Meaning |
|---|---|
| `retention.ms` | Maximum log retention time under delete retention policy |
| `retention.bytes` | Maximum log size under delete retention policy, per partition |
| `delete.retention.ms` | Tombstone retention time in a compacted topic |

Do not use `delete.retention.ms` as a substitute for event stream history retention. Conversely, do not assume `retention.ms` guarantees tombstones stay long enough for every consumer bootstrap.

## 7. Estimating Required Storage Capacity

### 7.1. Basic estimation formula

If you know the post-compression average write rate, retention time, and replication factor, you can estimate log capacity:

\[
S \approx R \times T \times RF
\]

Where:

- `S`: approximate physical storage for logs across all replicas.
- `R`: topic storage rate per second (bytes/s), post-compression if measured as stored on disk.
- `T`: retention duration (seconds).
- `RF`: replication factor.

If write rate is measured pre-compression, estimate the compression ratio to convert to disk storage rate. Also add indexes, segment overhead, metadata, data undergoing replication, and reserve headroom for rebalances/recovery.

### 7.2. Calculation example

Suppose:

- A topic receives an average of 4 MB/s of compressed data.
- Retention is 3 days.
- Replication factor is 3.
- Ignore indexes and overhead for an initial rough calculation.

Retention duration:

\[
T = 3 \times 24 \times 60 \times 60 = 259\,200\text{ seconds}
\]

Capacity of one copy:

\[
S_{logical} = 4 \times 259\,200 = 1\,036\,800\text{ MB}
\]

Roughly 1.04 TB in decimal units. With RF=3:

\[
S_{physical} \approx 1.04 \times 3 = 3.12\text{ TB}
\]

This is the capacity for all replicas of the topic, not per broker. Kafka distributes partition replicas across brokers; actual per-broker usage depends on assignment, per-partition load, and skew across brokers.

### 7.3. Calculating by partition and `retention.bytes` limit

If a topic has `P` partitions and `retention.bytes=B`, the approximate maximum size for one copy of the topic under this threshold is:

\[
S_{logical} \approx P \times B
\]

Approximate total size across all replicas:

\[
S_{physical} \approx P \times B \times RF
\]

Example with 12 partitions, `retention.bytes=10 GiB`, and RF=3:

\[
12 \times 10 \times 3 = 360\text{ GiB}
\]

This is an estimate when every partition approaches the limit. Add headroom because segment deletion is not exact to the byte, and brokers need spare space for replica catch-up or recovery after failures.

### 7.4. Choosing retention based on replay requirements

Do not pick retention solely based on currently available disk space. Start with business questions:

- What is the maximum downtime a consumer can experience before needing to replay?
- Is it necessary to rebuild projections or materialized views from scratch?
- Is incident investigation needed days or weeks later?
- Is there another long-term storage tier such as a data lake/object storage?
- If consumer lag spikes suddenly, how much time remains before old records are deleted?

Once the required duration is determined, calculate capacity using peak write rates, not only averages. If write rates double during peak windows, required storage grows proportionally within the same retention period.

## 8. Consumer Lag and Risk of Data Loss Before Reading

Consumer groups store committed offsets separately from log records. Kafka does not retain records indefinitely simply because a consumer group has not read them yet. If retention deletes segments containing offsets a consumer needs, the consumer may encounter `OffsetOutOfRangeException` or be reset according to `auto.offset.reset` depending on configuration and error handling.

Example:

```text
Partition 0:
  Log start offset = 500
  Consumer committed offset = 420
  Log end offset = 900

Consumer wants to read from 420, but available data starts at 500.
Records 420..499 are no longer in the log.
```

This can occur when a consumer stops longer than retention or when `retention.bytes` purges data early due to high write rates. Therefore, retention should be designed longer than maximum expected consumer outage durations, with buffer for abnormal write bursts.

Monitor metrics:

- Consumer lag by partition and consumer group.
- Log start offset and log end offset.
- Estimated time for consumers to catch up to producers.
- Data write rate and disk usage.
- Count of out-of-range offsets or offset resets.

Lag alerts should factor in remaining retention. High lag does not automatically mean data loss if processing speed is fast enough to catch up; however, if consumers cannot catch up before segments are deleted, intervene early.

## 9. Inspecting and Changing Retention with Kafka CLI

### 9.1. Viewing topic configuration

```bash
kafka-configs.sh \
  --bootstrap-server localhost:9092 \
  --entity-type topics \
  --entity-name orders \
  --describe
```

This command displays topic-level overrides. If a setting does not appear, the topic may be inheriting the broker default; inspect broker configurations or use a version-appropriate Admin API to distinguish effective values and config sources.

### 9.2. Setting time-based retention

Retain data for 7 days:

```bash
kafka-configs.sh \
  --bootstrap-server localhost:9092 \
  --entity-type topics \
  --entity-name orders \
  --alter \
  --add-config retention.ms=604800000
```

### 9.3. Setting size-based retention

Limit to roughly 10 GiB per partition:

```bash
kafka-configs.sh \
  --bootstrap-server localhost:9092 \
  --entity-type topics \
  --entity-name orders \
  --alter \
  --add-config retention.bytes=10737418240
```

### 9.4. Setting both conditions

```bash
kafka-configs.sh \
  --bootstrap-server localhost:9092 \
  --entity-type topics \
  --entity-name orders \
  --alter \
  --add-config retention.ms=604800000,retention.bytes=10737418240
```

After making changes, re-run `--describe` to verify. Configurations can apply dynamically, though when segments actually get deleted still depends on segment rolling and retention checks. Lowering retention can cause old data to be deleted sooner; assess replay impact before applying in production.

### 9.5. Deleting overrides to revert to broker defaults

If you want a topic to fall back to inheriting broker defaults, remove overrides using `--delete-config` on supported Kafka versions:

```bash
kafka-configs.sh \
  --bootstrap-server localhost:9092 \
  --entity-type topics \
  --entity-name orders \
  --alter \
  --delete-config retention.ms,retention.bytes
```

Deleting an override does not turn retention off. The topic will use the active broker/configuration defaults. Read back the configuration and confirm effective values.

## 10. Common Configuration Mistakes and Misconceptions

| Misconception | Accurate understanding |
|---|---|
| Once a consumer reads a record, it is deleted | Kafka retention is independent of consumer offset commits |
| `retention.ms` deletes individual records at exact expiration times | Kafka deletes eligible log segments on cleanup cycles |
| `retention.bytes` is the total size of the topic | The limit applies per partition |
| A 7-day retention guarantees data is always available for 7 days | `retention.bytes` can delete earlier if the size limit is hit first |
| An active segment can be deleted immediately | The active segment generally must roll before becoming eligible for deletion |
| RF=3 means only provisioning disk for one copy | Physical storage must account for all three replicas |
| `delete.retention.ms` is the same as `retention.ms` | One governs tombstones, while the other controls time-based log retention |
| Consumer group offset retention determines record retention | Offset metadata and record data have separate retention policies |
| `retention.ms=-1` protects data forever | It only removes the time limit; the topic remains subject to other actions and risks |

A common operational mistake is setting a long `retention.ms` while setting `retention.bytes` too low. When traffic rises, Kafka deletes old segments due to the size limit and consumers lose the ability to replay back to the desired time window. Check both configurations together.

## 11. Retention Design Checklist

Before deploying a topic, confirm:

- `cleanup.policy` includes `delete` if time/size retention is desired.
- `retention.ms` covers expected replay windows and consumer outages.
- `retention.bytes` is large enough for peak write rates per partition.
- Segment rolling (`segment.ms`, `segment.bytes`) matches data rate and cleanup requirements.
- `log.retention.check.interval.ms` is properly understood as a check interval, not an exact deletion SLA.
- Capacity calculations include replication factor, compression, indexes, and headroom.
- Consumer lag has alerts firing before log start offset overtakes offsets needed by consumers.
- Compacted topics have tombstone policies aligned with consumer bootstrap durations.
- Operations teams understand that lowering retention can purge old data sooner.
- A separate long-term store exists if business needs data longer than Kafka retention.

## 12. Self-Check Questions

1. What two limits do `retention.ms` and `retention.bytes` control?
2. Why is `retention.bytes` calculated per partition rather than across the entire topic?
3. If both limits are configured, which condition can cause a segment to be deleted first?
4. Why does Kafka delete segments instead of deleting individual records at exact expiration times?
5. How do `segment.ms` and `segment.bytes` affect when segments roll?
6. Why can an active segment delay data deletion beyond configured retention?
7. How does `cleanup.policy=delete` differ from `compact` in storage objective?
8. What role does `delete.retention.ms` play for tombstones?
9. How can a consumer group lose needed data when lag exceeds retention?
10. When estimating disk capacity, why must you multiply by replication factor and add headroom?

## Conclusion

With `cleanup.policy=delete`, Kafka retains logs up to the `retention.ms` time limit and/or `retention.bytes` size limit per partition. Brokers delete eligible older segments after segments roll and retention cleanup checks run; thus deletion timing is not exact to the individual record. Designing retention should start from replay requirements, consumer lag, and write rates, then compute capacity with partitions, compression, replication factor, and headroom. Understanding these limits helps avoid data loss before consumers can process records and keeps cluster disk usage planned.
