# Handling Near-Full Disks and Changing Retention Safely

Kafka stores log segments on broker disks. When a filesystem nears full capacity, brokers may fail to append records, followers fall behind leaders, partitions drop out of ISR, and producers/consumers start experiencing timeouts or errors. Rushing to delete log files manually or changing retention across the entire cluster can cause data loss, prevent replica recovery, or break replay requirements.

Safe operations require answering three questions clearly:

1. Which broker and log directory is running out of space?
2. Which data is consuming space and can be freed under policy?
3. How will changing retention affect replay windows, consumer lag, state stores, and storage obligations?

This lesson builds a disk-pressure runbook and a retention-change procedure for Kafka clusters using KRaft or ZooKeeper. Commands follow the Kafka CLI; verify `--help` options for your exact running version before applying in production.

## 1. Why Disk Pressure Is Dangerous

Kafka appends records to partition logs. Each partition has a leader and potentially follower replicas on other brokers. Brokers need disk space for:

- Active segments being written and closed segments.
- Business topic replicas.
- Internal topics such as consumer offsets, transaction state, Kafka Streams changelogs/repartitions, and Connect config/status/offsets.
- Index and metadata files.
- Log compaction creating new segment files while compacting old segments.
- Replica reassignment, recovery, and catch-up.
- Reserve space for traffic bursts and operational activities.

When disks near full, consequences can cascade:

- Produce requests fail because brokers cannot write additional data.
- Followers cannot write new replicas, causing ISR shrinks and under-replicated partitions.
- Leader elections or broker restarts can worsen the situation if remaining replicas also lack space.
- The log cleaner lacks space or cannot complete compaction.
- Brokers may lose log directories or partitions on affected directories.
- KRaft controllers must store metadata logs; if a shared metadata filesystem fills up, cluster control plane operations can also be impacted.

A broker with multiple `log.dirs` can keep serving partitions on healthy directories when one directory goes offline, but partitions located on the failing directory become unavailable. Do not assume an online broker means all partitions are healthy.

## 2. Distinguishing Filesystem, Log Directory, and Partition

A broker can configure one or more log directories:

~~~properties
log.dirs=/data/kafka-1,/data/kafka-2
~~~

Each log directory can reside on a separate filesystem or volume. Host-wide disk usage does not tell you which directory is full. Cross-check three layers:

| Layer | What to know | Tools |
|---|---|---|
| Filesystem/volume | Remaining capacity, inodes, mounts, and I/O | `df`, `df -i`, `iostat`, Performance Monitor |
| Kafka log directory | Which broker, directory, and replicas consume space | `kafka-log-dirs.sh` |
| Topic/partition | Which partitions are large, and their leader/replica/ISR status | `kafka-topics.sh`, JMX, log-dir output |

KRaft can use `metadata.log.dir` to place the metadata log separately. If unconfigured, the metadata log is stored in the first log directory. Never delete or move files in this directory by guesswork; confirm the broker config and directory role before acting.

## 3. Detecting Disk Pressure Early

Do not wait until a filesystem hits 100% before acting. Configure alerts based on remaining headroom and growth rate.

Signals to monitor:

- Disk used percentage and free bytes per mount/log directory.
- Hourly/daily storage growth rate.
- Inode usage, especially when many segment/index files exist.
- Disk read/write latency, IOPS, throughput, and queue depth.
- Log directory size per broker.
- Replica size per topic/partition.
- Under-replicated partitions and ISR shrinks.
- Offline log directory count.
- Log cleaner backlog or compaction throughput.
- Produce error rate, request latency, and consumer lag.

For example, an alerting policy might warn at 70%, trigger critical at 85%, and declare emergency at 95%, though these are reference points only. Real thresholds must account for ingest rate, time required to expand volumes, size of the largest replica, and space needed for recovery/reassignment.

A filesystem with 15% free can already be critical if ingest spikes leave only minutes before exhaustion. Conversely, a slow-growing archive volume can use different thresholds.

## 4. Runbook: Identifying the Filling Broker and Directory

### 4.1. Checking filesystems on each broker

Linux:

~~~bash
df -h
df -i
iostat -xz 1
~~~

Inspect mounts for Kafka data and metadata directories. When locating large directories, scope `du` to the exact filesystem; avoid scanning overloaded storage if doing so adds significant I/O.

Windows brokers can inspect volume space with File Explorer or PowerShell:

~~~powershell
Get-Volume
Get-PSDrive -PSProvider FileSystem
~~~

### 4.2. Viewing replica usage via Kafka CLI

~~~bash
bin/kafka-log-dirs.sh \
  --bootstrap-server broker-1.example.net:9092 \
  --describe \
  --broker-list 1,2,3
~~~

This returns log directory and replica sizes per broker. Use it to pinpoint which directories and partitions consume the most space. JSON formatting and CLI flags may differ by Kafka version.

### 4.3. Checking topics, leaders, and ISR

~~~bash
bin/kafka-topics.sh \
  --bootstrap-server broker-1.example.net:9092 \
  --describe \
  --topic orders
~~~

Inspect partition leaders, replicas, and ISR. Under disk pressure, verify whether any replicas have dropped out of ISR and which brokers lead critical partitions.

### 4.4. Checking effective retention configuration

~~~bash
bin/kafka-configs.sh \
  --bootstrap-server broker-1.example.net:9092 \
  --entity-type topics \
  --entity-name orders \
  --describe
~~~

Record `cleanup.policy`, `retention.ms`, `retention.bytes`, `segment.bytes`, `segment.ms`, and other overrides. Distinguish whether a topic uses its own explicit config or inherits broker defaults.

## 5. Identifying Which Topics Consume Space

Usage on a single broker does not equal a topic's logical size. Each partition can have multiple replicas distributed across brokers. A topic with replication factor 3 creates roughly three storage copies per logical byte, excluding overhead and uneven placement.

Analyze in order:

1. List topics and partitions.
2. Collect replica sizes from each broker's log directories.
3. Aggregate storage by topic and by broker.
4. Compare against ingress rates and retention policies.
5. Identify fast-growing topics, unbounded-retention topics, or topics with skewed partitions.
6. Check internal topics and DLT/retry topics; they can consume substantial space as well.

Useful JMX metrics include log size per topic/partition, bytes in/out, replica traffic, and ISR status. Exact metric names vary by Kafka release and exporter; check the metric catalog for your version.

Do not identify space-consuming topics solely by record count. Record size, compression ratio, replication factor, partition distribution, and retention all drive disk consumption.

## 6. Action Priorities When Disks Near Full

General runbook:

~~~mermaid
flowchart TD
    A["Disk pressure alert"] --> B["Identify broker / filesystem / log dir"]
    B --> C["Check ISR, leaders, and replica sizes"]
    C --> D{"Safe capacity remaining?"}
    D -->|Yes| E["Analyze topics and retention"]
    D -->|No| F["Reduce ingress or pause non-essential producers"]
    F --> G["Expand volume / add capacity"]
    E --> H["Select topics eligible for policy cleanup"]
    H --> I["Adjust retention in a controlled way"]
    G --> J["Monitor replicas and ISR"]
    I --> J
    J --> K["Verify disk headroom and consumer replay"]
~~~

Practical priority order:

1. **Stabilize the cluster:** inspect broker health, ISR, leaders, and controller quorum.
2. **Slow growth:** throttle or pause non-essential producers as approved by service owners.
3. **Add capacity:** expand volume sizes or provision new storage if possible.
4. **Free data per policy:** shorten retention on eligible topics or delete retired topics after owner confirmation.
5. **Balance replicas:** reassign when destination brokers have ample headroom.
6. **Verify:** check capacity, ISR, request errors, consumer lag, and replay capability.

If every broker is nearly full, reassigning within the same cluster adds zero total capacity. It only shifts pressure between brokers while adding network/disk I/O.

## 7. Ways to Free or Add Capacity

### 7.1. Reducing ingress before disks fill

When ingest exceeds cleanup speed, reducing ingress buys time to expand storage:

- Throttle producers per tenant/topic if supported.
- Pause non-urgent backfill or replay streams.
- Stop producers generating duplicates or retry storms.
- Trim unnecessary payload fields upstream through a controlled contract change.

Never disable replication or lower `min.insync.replicas` just to keep writing when disks are full. That can turn a capacity issue into data loss if another broker fails.

### 7.2. Expanding existing volumes

Volume expansion is usually the least disruptive option for partition distribution if the storage platform supports online resizing. Verify:

- Whether the volume/filesystem supports online expansion.
- Whether the filesystem was grown to recognize the new capacity.
- Whether IOPS/throughput scale with size or remain capped at old quotas.
- Whether all needed brokers have sufficient capacity, not only the alerting broker.
- Whether sufficient time and headroom remain to complete expansion.

Do not mark volume expansion complete until the filesystem reports the added free space and Kafka continues writing/replicating stably.

### 7.3. Adding new log directories or volumes

Brokers can configure multiple log directories to store partition replicas across directories:

~~~properties
log.dirs=/data/kafka-a,/data/kafka-b,/data/kafka-c
~~~

Adding a new directory lets Kafka place newly created partitions or moved replicas onto the new storage per broker allocation rules. However, adding `log.dirs` does not automatically move existing partitions to the new volume.

Verify restart requirements, mount permissions, ownership, filesystems, and configuration for your Kafka version. In KRaft, keep the metadata directory separate if already isolated; never move metadata logs via manual file operations.

### 7.4. Reassigning replicas to brokers with headroom

If broker A is nearly full while broker B has space, move replicas via partition reassignment. Reassignment adds network and disk I/O, so apply throttling and monitor ISR.

Example command using a generated, reviewed, and saved reassignment file:

~~~bash
bin/kafka-reassign-partitions.sh \
  --bootstrap-server broker-1.example.net:9092 \
  --reassignment-json-file reassignment.json \
  --execute \
  --throttle 50000000
~~~

Check progress:

~~~bash
bin/kafka-reassign-partitions.sh \
  --bootstrap-server broker-1.example.net:9092 \
  --reassignment-json-file reassignment.json \
  --verify
~~~

The throttle value in the example is in bytes/second and is illustrative only. Depending on Kafka release, syntax or reassignment JSON generation may vary; verify with CLI `--help`.

Before reassignment:

- Confirm target brokers have enough space after adding new replicas.
- Preserve rack awareness and intended failure domains.
- Never move all replicas of the same partition to one broker/rack.
- Use small batches and throttling so replication traffic does not overwhelm client traffic.
- Monitor ISR and disk utilization throughout.

### 7.5. Deleting retired topics

If a topic is no longer needed, verify owner, retention obligations, consumer dependencies, and backup policies before deletion. Topic deletion removes the entire topic's data; it is not a tool for trimming a few records.

Never delete internal topics such as `__consumer_offsets`, transaction state, or Kafka Streams changelogs to free disk space. Deleting them can break consumer group state, transactions, or state restoration.

### 7.6. Never delete segments with filesystem commands

Never use `rm`, `del`, or file managers to delete segment/index files from an active Kafka log directory. Brokers manage offsets, indexes, checkpoints, replica state, and metadata for these files. Manual deletion can cause log corruption, replica failures, or inconsistent data loss.

Use retention, `DeleteRecords` in appropriate cases, topic deletion, or reassignment via Kafka APIs. `DeleteRecords` only trims the prefix of a partition up to a specified offset; it does not selectively delete an event in the middle of a log.

## 8. Understanding Retention Before Changing It

For topics using `cleanup.policy=delete`, Kafka can delete eligible segments by age or size.

Two primary settings:

- `retention.ms`: log retention duration.
- `retention.bytes`: log size limit per partition.

When both are set, whichever condition makes a segment eligible first can trigger cleanup. `retention.bytes` is a per-partition limit, not a total limit across the whole topic.

This size limit belongs to the delete cleanup mechanism. For `compact`-only topics, do not rely on `retention.bytes` to cap key count or compacted state size; manage key cardinality, tombstones, and state storage requirements separately.

For example, a topic with 12 partitions and `retention.bytes=10737418240` (10 GiB) can hold up to roughly 120 GiB of logical log before replication under the size limit, if every partition reaches that cap. Actual usage also depends on retention time, segments, compression, and data skew.

Values of `-1` generally signify unlimited for the respective setting. Do not set `retention.ms=-1` or `retention.bytes=-1` on large topics without a clear capacity plan.

### 8.1. Example delete retention configuration

~~~properties
cleanup.policy=delete
retention.ms=604800000
retention.bytes=10737418240
segment.bytes=1073741824
segment.ms=3600000
~~~

This example retains up to 7 days or 10 GiB per partition under cleanup conditions, targeting 1 GiB or 1-hour segments. It is illustrative; `segment.ms` and `segment.bytes` govern log rolling, not individual record retention.

### 8.2. Retention does not delete records immediately upon config change

Kafka cleans up by segment, not by arbitrarily deleting individual records. An active segment typically must roll before it becomes eligible for deletion. Brokers run retention checks periodically, so disk usage does not necessarily drop immediately after reducing `retention.ms`.

Influencing factors:

- `segment.bytes` and `segment.ms`.
- `log.retention.check.interval.ms`.
- Whether segments are closed or still active.
- Topic cleanup policy.
- Log cleaner and I/O conditions.
- Replicas on other brokers.
- Snapshots, backups, and downstream copies.

Never promise an exact moment when disk space will be freed based solely on a new retention value.

## 9. Retention for Compacted Topics Differs from Delete Topics

`cleanup.policy` can be `delete`, `compact`, or `compact,delete`.

| Policy | Behavior |
|---|---|
| `delete` | Deletes segments based on time/size retention |
| `compact` | Retains the latest value per key via log compaction |
| `compact,delete` | Combines compaction and retention-based segment deletion |

For `compact`-only topics, do not assume `retention.ms` deletes old data as in delete policy. Compaction retains the latest state per key and can still hold a large volume of keys.

Tombstones (records with a key and null value) signify deleted keys. `delete.retention.ms` governs how long tombstones are retained so consumers can observe deletions; it is not general record retention.

With `compact,delete`, both compaction and delete cleanup apply. Changing policy can remove history that consumers or state rebuilds depend on. Verify topic and consumer semantics before adjusting.

## 10. Safely Changing Retention at Topic Level

Prefer changing retention per topic rather than lowering cluster-wide broker defaults.

### 10.1. Save current configuration

~~~bash
bin/kafka-configs.sh \
  --bootstrap-server broker-1.example.net:9092 \
  --entity-type topics \
  --entity-name orders \
  --describe
~~~

Record current settings and distinguish explicit topic configs from broker defaults. Confirm whether the topic uses `compact` or `delete` and whether any replay requirements are active.

### 10.2. Assess impact before shortening retention

Before reducing from 14 days to 3 days, check:

- Could any consumer group be offline longer than 3 days?
- Do any consumers need to reset offsets to replay?
- Does Kafka Streams need input history to rebuild state?
- Do DLT/retry or investigation workflows require longer data history?
- Are there legal, audit, or business retention requirements?
- Does an independent archive/sink hold the required data?
- Is disk pressure caused by this topic or another topic?

If consumer lag already exceeds the new retention, records the consumer needs may be deleted before processing. Consumers may then hit offset-out-of-range errors and require offset resets/recovery per policy.

### 10.3. Updating topic retention

Example changing retention time:

~~~bash
bin/kafka-configs.sh \
  --bootstrap-server broker-1.example.net:9092 \
  --entity-type topics \
  --entity-name orders \
  --alter \
  --add-config retention.ms=259200000
~~~

Example changing both time and size limits:

~~~bash
bin/kafka-configs.sh \
  --bootstrap-server broker-1.example.net:9092 \
  --entity-type topics \
  --entity-name orders \
  --alter \
  --add-config retention.ms=259200000,retention.bytes=10737418240
~~~

These commands alter topic configs. Check shell quoting/escaping and Kafka version syntax before running. Never put credentials or passwords in command history.

### 10.4. Configuration rollback

If the topic previously had an explicit override, restore the exact value recorded before the change. If the topic previously inherited the broker default, remove the added override with:

~~~bash
bin/kafka-configs.sh \
  --bootstrap-server broker-1.example.net:9092 \
  --entity-type topics \
  --entity-name orders \
  --alter \
  --delete-config retention.ms,retention.bytes
~~~

After rollback, re-run `--describe` to confirm the topic inherits the expected broker default. Do not use `--delete-config` if the topic originally had an explicit value that must be kept; restore the old value instead.

### 10.5. Post-change verification

~~~bash
bin/kafka-configs.sh \
  --bootstrap-server broker-1.example.net:9092 \
  --entity-type topics \
  --entity-name orders \
  --describe
~~~

Then monitor:

- Disk usage per broker/log directory.
- Topic/partition sizes.
- Log segment cleanup and log cleaner activity.
- Consumer lag and offset-out-of-range errors.
- Under-replicated partitions/ISR.
- Produce/fetch latency and error rates.
- State restoration or replay jobs if applicable.

If disk usage does not drop immediately, check segment rolling and the retention check interval before repeatedly lowering retention further.

## 11. Changing Broad Broker Default Retention

Brokers have defaults such as:

~~~properties
log.retention.ms=604800000
log.retention.bytes=-1
log.retention.check.interval.ms=300000
log.segment.bytes=1073741824
~~~

These defaults apply to topics that do not override the respective property. Changing a broker default can affect many topics simultaneously; inventory topics before making changes.

Procedure:

1. List topics and effective configs.
2. Identify topics with explicit overrides.
3. Calculate storage and replay impacts for topics inheriting defaults.
4. Test the change on a representative topic or staging environment.
5. If a broker-wide change is truly needed, use the cluster's config management/rolling procedure.
6. Verify effective configs and monitor disk/consumers/ISR after rollout.

Do not change broker defaults as an emergency measure without knowing which topics inherit defaults. Critical topics could unexpectedly lose their replay window.

## 12. Estimating Capacity Before Increasing Retention

Initial estimate for a topic using delete retention:

~~~text
Logical storage ≈
  post-compression ingress bytes/second
  × retention seconds
~~~

Cluster capacity with replication:

~~~text
Cluster storage ≈
  sum of logical storage across topics
  × average replication factor
  + internal topics
  + index/segment overhead
  + compaction/recovery headroom
~~~

Example:

- Post-compression ingress: 5 MB/s.
- Retention: 7 days = 604,800 seconds.
- Replication factor: 3.

~~~text
5 MB/s × 604,800 s = 3,024,000 MB ≈ 3.0 TB logical
3.0 TB × 3 ≈ 9.1 TB across cluster
~~~

This is a raw payload estimate excluding overhead, internal topics, replica skew, segments, compaction, and headroom. Per-broker usage can deviate if partition assignments or traffic are uneven.

When increasing retention, calculate added storage per broker rather than only cluster-wide. The cluster must retain room for replica catch-up, reassignment, and broker failures throughout the new retention window.

## 13. Near-Full Disk Scenarios: Which Action to Choose?

| Scenario | Appropriate action | Avoid |
|---|---|---|
| One broker full, others have ample headroom | Identify large replicas and run throttled reassignment | Moving too many replicas simultaneously |
| All brokers full | Reduce ingress, expand volumes/capacity, review approved retention | Reassigning in circles within the same cluster |
| One topic log growing abnormally | Check producer rate, record size, compression, and topic retention | Lowering retention cluster-wide |
| Consumer lag exceeds replay window | Address lag, scale consumer capacity, or expand storage | Lowering retention and causing consumers to lose unread data |
| Compacted topic consuming lots of space | Check key cardinality, update churn, cleaner backlog, and tombstones | Switching to `delete` without checking semantics |
| Disk full due to retry/DLT | Diagnose failure root cause and secondary topic policy | Deleting DLT before verifying investigation data |
| Log directory offline | Check storage, mounts, permissions, and replica health | Deleting or editing log files manually |
| Disk full on KRaft metadata volume | Restore metadata filesystem capacity and protect quorum | Deleting metadata logs or snapshots by guesswork |

## 14. After Freeing Disk Space: Verifying Cluster Recovery

Do not close the runbook as soon as `df` shows free space. Verify Kafka operates normally:

- All required log directories are online.
- Controller quorum is stable if using KRaft.
- Under-replicated partitions return to 0 or expected levels.
- ISR is no longer shrinking.
- Partition leaders are reasonably distributed.
- Produce and fetch request latencies return to normal.
- Consumer lag is decreasing or has a remediation plan.
- No unexpected `OffsetOutOfRange` errors occur.
- The log cleaner keeps up with the workload.
- Free disk bytes stabilize rather than rapidly shrinking again.
- Replica reassignments are complete or safely stopped.
- Backup/retention policies and owners are recorded.

If retention was shortened, update runbooks and notify owners of affected consumers/replay jobs. Record before/after configs, change timestamps, and actual space freed.

## 15. Lab Exercise: Simulating Disk Pressure and Changing Retention

Use a test cluster, never production.

1. Create a test topic with several partitions and a replication factor matching broker count.
2. Produce data at a steady rate for a period of time.
3. Record topic size and disk usage per broker.
4. Set a short retention time and small segments in the lab to observe cleanup faster.
5. Increase retention time, continue producing, and measure disk growth rate.
6. Lower retention back down and watch segment rolling/cleanup.
7. Intentionally lag a consumer to observe how retention affects replay.
8. Inspect topic describe, effective config, ISR, and consumer offsets.
9. Test reassigning one partition in the test environment and observe network/disk impact.
10. Record the delay from changing config until disk usage actually drops.

Results table:

| Run | Retention | Segment | Ingress | Disk before | Disk after | Cleanup delay | Consumer lag |
|---|---|---|---:|---:|---:|---:|---:|
| A | 1 hour | 64 MiB | | | | | |
| B | 6 hours | 64 MiB | | | | | |
| C | 1 hour | 16 MiB | | | | | |

Keep record size, compression, partition count, replication factor, and producer rate identical so runs are comparable. Small segments help observe cleanup in a lab, but are not automatically appropriate for production due to extra file and metadata overhead.

## 16. Operational Checklist

- [ ] Alerts configured for free bytes, disk usage, and inodes per log directory.
- [ ] Storage growth rate and time-to-full monitored.
- [ ] `log.dirs` and `metadata.log.dir` paths known for every broker.
- [ ] Inventory maintained for topics, partitions, replica sizes, and retention configs.
- [ ] ISR/leader/controller health checked before making changes.
- [ ] Ingress reduction plan ready when needed.
- [ ] Volume expansion and adding log directories follow tested procedures.
- [ ] Reassignments are reviewed, batched, throttled, and verified.
- [ ] Never delete log segments/indexes manually.
- [ ] Never delete internal topics to free disk space.
- [ ] Understand `retention.ms` and `retention.bytes` apply per partition.
- [ ] Understand retention cleanup depends on segment rolling and retention check intervals.
- [ ] Distinguish `delete`, `compact`, and `compact,delete`.
- [ ] Check consumer lag, replay, Streams state, and DLTs before lowering retention.
- [ ] Change topic retention before considering broker-wide defaults.
- [ ] Calculate capacity per broker and keep recovery headroom.
- [ ] Verify disk, ISR, latency, consumer lag, and log cleaner after changes.
- [ ] Record before/after configs, owner, rationale, and outcome.

Handling disk pressure safely starts with identifying the exact filesystem, log directory, replicas, and topics driving growth. Prioritize stabilizing the cluster, reducing ingress, and adding capacity; clean up via retention or reassignment only after understanding impacts on ISR, consumer lag, and replay. Retention is a segment-level log policy, not an immediate record-deletion command. Apply changes per topic, verify effective configs, and monitor until disk, replication, and consumers stabilize.
