# Log truncation, leader epoch, and replica recovery

## Objectives

Kafka stores each partition as a replicated log. The leader accepts writes and followers copy the log from the leader. When a broker stops, loses connectivity, or returns after a failover, replicas may no longer share the same log tail. Kafka must determine which data boundary remains valid, discard divergent log tails, and synchronize replicas onto the current leader's branch of history.

This lesson explains log truncation, leader epochs, and the replica recovery process from broker startup until a replica catches up and can join the ISR. After this lesson, you will be able to:

- Distinguish Log End Offset (LEO), High Watermark (HW), Log Start Offset, and recovery point.
- Explain the role of leader epoch and `OffsetForLeaderEpoch` when replicas detect log divergence.
- Describe local log recovery on broker startup and replica catch-up after reconnecting to the leader.
- Analyze why uncommitted log tails can be truncated after failover.
- Diagnose replica lag, ISR shrink/expand, under-replicated partitions, and unclean leader election scenarios.
- Execute a safe replica recovery runbook without directly altering log segments in active use by a broker.

## 1. Kafka's replicated log

Replication operates at the topic-partition level. Each partition has one leader replica and follower replicas. Producers write records to the leader; followers actively fetch records from the leader and append them to their local logs in the same offset order.

```mermaid
flowchart LR
    P[Producer] -->|produce| L[Broker 1\nLeader]
    L -->|fetch replication| F1[Broker 2\nFollower]
    L -->|fetch replication| F2[Broker 3\nFollower]
    C[Consumer] -->|fetch| L
```

Example topic `orders` with partition 0 and replication factor 3:

| Broker | Role | Responsibility |
|---|---|---|
| Broker 1 | Leader | Receives produce requests, serves fetches, and coordinates replication |
| Broker 2 | Follower | Fetches records from leader, appends to local log |
| Broker 3 | Follower | Fetches records from leader, appends to local log |

Normally, replicas hold the same records at the same offsets in identical order. However, at any given instant, the leader may have appended additional records that followers have not finished fetching. Thus, local logs across replicas can have different lengths.

Kafka maintains a synchronized replica set called ISR (In-Sync Replicas). A replica must have an active session with the controller and keep up with the leader within configured bounds to be considered in sync. A replica that stops or falls too far behind may be removed from the ISR. Upon returning, it must catch up to the current log before being added back to the ISR.

## 2. Offsets to distinguish during recovery

To understand truncation, you must distinguish four offset markers. Offsets in this section follow the convention that an end offset is the next position after the last record—an exclusive boundary.

| Term | Meaning | Used for |
|---|---|---|
| Log End Offset (LEO) | Next offset a replica will append; reflects the end of the local log | Knowing how far a replica has written |
| High Watermark (HW) | Exclusive boundary of the committed portion of the log | Determining data considered committed and readable under normal semantics |
| Log Start Offset | Earliest offset still retained in the log | Reflecting retention, compaction, or truncation that removed the front of the log |
| Recovery point | Offset boundary up to which the log has been durably flushed per broker bookkeeping | Bounding the portion of the log to verify/recover after a crash |

Note: in Kafka Streams and the consumer protocol, the abbreviation LSO typically refers to *Last Stable Offset* in transaction processing. To avoid confusion, this article always writes `Log Start Offset` in full when referring to the starting offset of a log.

### 2.1. LEO and HW example

Suppose the leader has LEO equal to `120` and HW equal to `115`:

- Offsets `0` through `114` lie before HW and are committed.
- Offsets `115` through `119` have been appended on the leader but have not crossed the commit boundary.
- LEO `120` is the next offset to be appended.

If the leader fails before this tail is replicated and committed, records past HW might not exist on the replica elected as the new leader. This is why "producer sent" cannot be equated with "record guaranteed committed."

When a producer uses `acks=all`, the leader returns success only after records replicate to replicas in the ISR and satisfy `min.insync.replicas`. This improves durability, yet at least one in-sync replica must survive to preserve committed data.

### 2.2. Recovery point and log recovery

Kafka does not require `fsync` on every record before acknowledging writes. The broker tracks a recovery point to know how much of the log has been flushed. When a broker starts after a crash, it inspects the log segment beyond the recovery point, validates record batches, and recovers/truncates incomplete or corrupted trailing entries via log recovery.

This is local log file recovery. It is separate from a follower reconciling leader epochs to synchronize with the current leader. A log may be readable after startup yet still contain a tail diverging from the current leader's branch; the follower must still perform epoch reconciliation before resuming replication.

## 3. Leader epoch and log history

A leader epoch is a generation of leadership for a partition. Every time a partition enters a new leadership generation, the leader epoch increments. Kafka stores a mapping between each epoch and its starting offset in the log history so replicas can compare their local log branches against the leader.

Example:

| Leader epoch | Leader | Starting offset of epoch |
|---:|---|---:|
| 4 | Broker 1 | 0 |
| 5 | Broker 1 | 100 |
| 6 | Broker 2 | 120 |

Epoch answers "under which leadership generation was this record written?". Offset answers "at which position does the record sit?". Two replicas with the same LEO can still hold different contents if they diverged onto two different log branches after a failover. Comparing LEO alone is therefore insufficient to confirm two replicas share the same history.

Kafka records the leader epoch in record batch metadata and maintains epoch-offset mappings in the leader epoch cache/checkpoint. This metadata is used during replica catch-up and log divergence resolution.

## 4. How does log divergence occur?

Suppose partition `orders-0` has two replicas:

1. Broker 1 is leader at epoch 7 and appends records up to offset `109`.
2. Broker 2 has only fetched up to offset `99`; the tail `100..109` has not replicated to broker 2.
3. Broker 1 stops before that tail is committed.
4. Broker 2 is elected as the new leader at epoch 8. The valid log on broker 2 ends at end offset `100`.
5. Broker 2 continues accepting writes and appends new records starting at offset `100` under epoch 8.
6. Broker 1 restarts. It may still contain the old epoch 7 tail at offsets `100..109`.

At this point, both brokers hold the same partition, yet their logs from offset `100` onward differ:

```text
Broker 1 (old log):     ... 97 98 99 | 100 101 102 ... 109
                                      epoch 7

Broker 2 (new leader):  ... 97 98 99 | 100 101 102 ...
                                      epoch 8
```

If broker 1 kept its stale tail and resumed serving as a follower without fixing its log, the two replicas would no longer share a single replicated log. Kafka must locate the common ancestor point and discard the tail that does not belong to the current leader's branch.

## 5. `OffsetForLeaderEpoch` and log truncation

`OffsetForLeaderEpoch` is a Kafka protocol API that lets a replica query the leader for the end offset corresponding to a given leader epoch. This is the basis for locating where the replica's log still matches the current leader's history.

In the example above, broker 1 asks broker 2 about epoch 7. The new leader returns the end offset of epoch 7 as `100`. Broker 1 learns that its local log from offset `100` onward no longer belongs to the branch retained by the current leader.

General process:

```mermaid
sequenceDiagram
    participant Old as Broker 1 (old replica)
    participant Leader as Broker 2 (leader epoch 8)
    Old->>Leader: OffsetForLeaderEpoch(epoch 7)
    Leader-->>Old: End offset of epoch 7 = 100
    Note over Old: Truncate log from offset 100
    Old->>Leader: Fetch from offset 100
    Leader-->>Old: Records of epoch 8
    Note over Old: Append current log branch and catch up
```

Specific steps:

1. The follower detects a leadership generation change or needs to validate its local log.
2. The follower sends its known epoch in an `OffsetForLeaderEpoch` request.
3. The leader replies with the end offset it knows for the requested epoch.
4. The follower compares that end offset against its local log.
5. If the local log extends past the common point, the follower truncates the divergent tail.
6. The follower fetches again from the leader starting at the valid offset and appends records from the current log branch.
7. Once the follower catches up and satisfies ISR conditions, it can rejoin the ISR.

In the example, end offset `100` is exclusive: the last record of epoch 7 is offset `99`; truncation begins at offset `100`. Do not confuse end offset with the offset of the last record.

### 5.1. Why truncate the tail instead of patching records?

Kafka stores append-only logs ordered by offset. When a replica already has different contents from the leader at the same offset range, the broker cannot simply patch a few bytes or splice two branches into a consistent history. The replica removes the divergent tail from the first mismatching point and then re-fetches records from the leader.

Truncation is an internal Kafka operation on replica logs. Applications and operators should never manually edit segment files, rename segments, or delete index files to "sync" a broker. Doing so can corrupt offset indexes, time indexes, leader epoch checkpoints, and log recovery state.

### 5.2. When leader epochs mismatch

The Kafka protocol uses `current_leader_epoch` to fence requests built on stale metadata. If a client sends an epoch older than what the broker currently knows, the broker may return `FENCED_LEADER_EPOCH`; if the epoch presented by the client is higher than what the broker knows, it may return `UNKNOWN_LEADER_EPOCH`. Clients and replicas must refresh state and retry per standard procedures.

Do not treat these two error codes automatically as signs of data corruption. They usually indicate a request using a mismatched leadership generation. Inspect broker logs, leader state, and fetch progress to check whether replicas are converging.

## 6. Replica recovery procedure after broker startup

Replica recovery has two layers: recovering the local log on the broker and resynchronizing with the partition leader.

### 6.1. Local log recovery at startup

When a broker starts:

1. The broker reads metadata and required checkpoints in the log directories.
2. The broker opens local partition logs and checks segments/indexes.
3. The log portion past the recovery point is checked to handle incomplete record batches or invalid data caused by a crash.
4. The broker restores a usable log state and joins the cluster.

If the broker shut down gracefully, Kafka can sync logs and transfer partition leadership to other replicas before stopping. This reduces recovery time and avoids part of the log recovery work compared to a hard crash.

### 6.2. Resynchronizing with the leader

After startup, a broker does not automatically become leader. For partitions where the broker is a follower:

1. The broker receives current metadata and identifies each partition's leader.
2. The replica fetcher connects to the leader and checks the log generation/offset to sync.
3. If necessary, the replica uses `OffsetForLeaderEpoch` to find the common point and truncate any divergent tail.
4. The replica fetches missing records from the leader and appends them to its local log.
5. Once the replica runs stably, catches up with the leader, and meets synchronization criteria, it can be added back to the ISR.

Kafka does not assume a crashed broker always preserved all unflushed data. A replica must fully resynchronize with the leader before being trusted as an in-sync member. This protects consistency even if the broker lost part of its local data due to a crash or disk error.

### 6.3. From lagging follower to ISR

A returning replica can remain in a lagging state for some time. During this period:

- It is not considered an ISR member simply because the broker process is online.
- The leader continues serving writes based on the current ISR.
- The replica fetcher pulls missing records from the leader.
- Once the follower catches up and satisfies session/replication conditions, the controller/leader updates the ISR.

Therefore, a broker status of `RUNNING` does not mean every partition replica on that broker has fully recovered. Inspect ISR and replication lag per partition.

## 7. Truncation, commits, and data loss risk

The most important distinction when analyzing log truncation is separating committed records from uncommitted tails.

### 7.1. Committed records

Kafka uses ISR to track replication progress. With proper configuration, a record is considered committed only when all replicas currently in the ISR have received it and `min.insync.replicas` is satisfied. As long as at least one in-sync replica survives, committed records can be preserved across failover.

Producers typically use:

```properties
acks=all
enable.idempotence=true
```

And topics are created with a replication factor and settings such as:

```bash
bin/kafka-topics.sh --bootstrap-server localhost:9092 \
  --create --topic orders --partitions 6 --replication-factor 3 \
  --config min.insync.replicas=2 \
  --config unclean.leader.election.enable=false
```

This is a durability design example for a cluster with at least three brokers. `replication.factor` is a topic-creation parameter, not a producer setting or a topic config you can alter like `min.insync.replicas`. `min.insync.replicas` and `unclean.leader.election.enable` can be configured at the topic or broker level within supported scopes. When ISR drops below 2, producers using `acks=all` will not be allowed to write successfully until the ISR recovers.

### 7.2. Uncommitted tails

Records appended on the leader that were not yet replicated across the full ISR can be discarded after failover if the newly elected leader lacks that tail. Producers may encounter timeouts or connection drops during this window; if applications retry, use an idempotent producer and handle ambiguous send outcomes appropriately.

Do not describe truncation as "Kafka arbitrarily deleting committed data." Normal truncation discards log segments that do not belong to the current leader's branch; durability of committed records depends on replication/ISR and producer/topic configuration.

### 7.3. Unclean leader election

If no ISR replica remains available, Kafka defaults to waiting for an in-sync replica to return rather than electing an out-of-sync replica as leader. This may render the partition temporarily unavailable, but it reduces data loss risk.

`unclean.leader.election.enable=true` allows electing a non-ISR replica as leader as a last resort. This is an availability vs. consistency trade-off: the partition may resume sooner, but the elected replica's log may lack committed records.

Kafka 4.0 introduced Eligible Leader Replicas (ELR), enabled by default on new clusters starting in Kafka 4.1. ELR lets the controller track certain out-of-ISR replicas that remain safe under min ISR rules. During leader election, Kafka prioritizes ISR first, then unfenced ELR replicas, and only then considers the last known leader per version rules. ELR does not mean every out-of-sync replica is safe to elect; check feature state and documentation for your exact version.

## 8. Diagnosing replica lag and log recovery

### 8.1. Viewing leader, replicas, and ISR

```bash
bin/kafka-topics.sh \
  --bootstrap-server localhost:9092 \
  --describe --topic orders
```

Example output:

```text
Topic: orders  Partition: 0  Leader: 1  Replicas: 1,2,3  Isr: 1,2
```

In this example, broker 3 is an assigned replica not yet in the ISR. Inspect broker 3 logs and replication lag to find the cause. Do not look only at the leader; compare both `Replicas` and `Isr`.

### 8.2. Checking disk usage and replica offsets per log directory

```bash
bin/kafka-log-dirs.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --broker-list 1,2,3 \
  --topic-list orders
```

This command returns log directory and replica details, including log sizes and lag where supported by the version. Use it to spot replicas missing logs, failed log directories, or abnormal sizes. Size alone does not prove log contents match the leader; combine with ISR status and broker logs.

### 8.3. Checking consumer groups

```bash
bin/kafka-consumer-groups.sh \
  --bootstrap-server localhost:9092 \
  --describe --group order-processor
```

This command separates consumer lag from replica lag. Consumer lag is the difference between what consumers have committed/read and the log end offset; replica lag is how far behind a follower is relative to the leader. Both types of lag can occur simultaneously, yet they require different remedies.

### 8.4. Checking broker logs and metrics

Search logs for keywords or events such as:

- `LeaderAndIsr`, leader elections, and ISR changes.
- `ReplicaFetcher`, fetch sessions, and follower-to-leader connection errors.
- `OffsetForLeaderEpoch`, leader epochs, and log truncation.
- `Log recovery`, recovery points, and segment/index corruption.
- `FENCED_LEADER_EPOCH`, `UNKNOWN_LEADER_EPOCH`, `NOT_LEADER_OR_FOLLOWER`.

Monitor key metrics:

| Metric | Operational meaning |
|---|---|
| `UnderReplicatedPartitions` | Number of partitions with insufficiently synchronized replicas |
| `UnderMinIsrPartitionCount` | Number of partitions with ISR below `min.insync.replicas` |
| `IsrShrinksPerSec` | Rate at which replicas are removed from ISR |
| `IsrExpandsPerSec` | Rate at which replicas are added back to ISR |
| `kafka.server:type=ReplicaFetcherManager,name=MaxLag,clientId=Replica` | Maximum message lag between follower and leader |

If ISR shrinks/expands continuously, check network, disk I/O, CPU, GC pauses, and fetch times. If lag does not drop, verify the follower connects to the right leader, has sufficient disk space, and is not throttled too aggressively.

### 8.5. Inspecting segments offline

For deep investigation, `kafka-dump-log.sh` can inspect segments to view record batches, offsets, and leader epochs:

```bash
bin/kafka-dump-log.sh \
  --files /path/to/replica/orders-0/00000000000000000000.log \
  --deep-iteration
```

Segment paths depend on `log.dirs` and partition directory layout. Only inspect copied segments or follow approved operational procedures; never modify, move, or delete segments currently in use by a broker. Use this tool for investigation, not as a manual recovery method.

## 9. Replica recovery runbook

When a broker returns after an incident, follow this sequence:

1. **Verify the broker is online:** check service status, network, disks, and startup logs; confirm the broker registered with the cluster.
2. **Check partition state:** run `kafka-topics.sh --describe` to inspect leader, replica assignment, and ISR.
3. **Check log recovery:** read broker logs to confirm segments/indexes recovered without remaining I/O or corruption errors.
4. **Watch the replica fetcher:** verify the follower connects to the right leader and lag is decreasing.
5. **Verify epoch reconciliation:** look for `OffsetForLeaderEpoch` or truncation notices if the replica had a divergent tail.
6. **Wait for ISR recovery:** consider the replica recovered only once it reappears in the ISR and stabilizes.
7. **Check durability:** confirm ISR meets `min.insync.replicas` and `acks=all` producers no longer fail due to insufficient ISR.
8. **Check consumers:** review consumer lag and downstream apps; do not mistake consumer backlog for replica lag.
9. **Document root cause:** network, disk, broker crash, throttling, or replication configuration; address the root cause to prevent recurrence.

Do not delete log directories to force a follower to resync without a clear plan. In cases of disk failure or unrecoverable logs, evaluate rebuilding the replica from the leader following procedures for your running version and topology. Ensure source leaders/replicas still hold valid data before decommissioning old storage.

## 10. Graceful shutdown and recovery after hard crash

During broker maintenance, prefer graceful shutdown via your service manager or orchestrator:

- The broker has a chance to sync logs, reducing the portion requiring verification upon restart.
- Partitions led by that broker can transfer leadership to other replicas before the broker stops.
- Partition unavailability windows are usually shorter than after a hard kill.

A hard crash or power loss denies the broker the chance to complete these steps. Upon restart, the broker must perform log recovery and replica catch-up. In both cases, monitor ISR after the broker returns; graceful shutdown does not guarantee every partition immediately returns to a balanced state.

When stopping multiple brokers, never stop more simultaneously than the cluster can tolerate. With replication factor 3 and min ISR 2, stopping two brokers hosting replicas of the same partition can leave the partition without enough ISR to accept writes or even without an available leader.

## 11. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| LEO is the number of committed records | LEO is the local end offset; HW is the commit boundary |
| Two replicas with the same LEO have identical logs | You must check leader epoch and log branch; equal length does not prove identical history |
| Restarting a broker immediately restores it to the ISR | The replica must run log recovery, fetch missing records, and catch up with the leader before joining ISR |
| Truncation always loses committed records | Normal truncation discards divergent/uncommitted tails; durability of committed data depends on ISR and configuration |
| Followers just download missing offsets by LEO | If branches diverged, the follower must find the common point via leader epoch and truncate before fetching |
| Consumer lag and replica lag are the same | Consumer lag measures processing progress; replica lag measures inter-broker replication progress |
| You can delete log segments so a follower resyncs automatically | Never modify active logs; rely on Kafka's built-in replication and recovery |
| `unclean.leader.election.enable=true` increases durability | It prioritizes availability and can cause data loss by electing an out-of-sync replica |

## 12. Hands-on labs and self-check

### Lab A — Observing follower recovery

Perform on a lab cluster with at least three brokers and a topic with replication factor 3:

1. Create topic `replica-lab` with one partition and replication factor 3.
2. Send several records and check `Leader`, `Replicas`, and `Isr` using `kafka-topics.sh --describe`.
3. Record `kafka-log-dirs.sh --describe` output across brokers.
4. Gracefully stop the broker hosting a follower replica using your lab's container/service manager.
5. Watch the replica leave the ISR and confirm the leader and remaining ISR keep operating.
6. Restart the broker; monitor broker logs and the replica fetcher.
7. Wait for the replica to reappear in the ISR; confirm lag reaches 0 or synchronized status.
8. Compare recovery time against an instructor-guided hard crash in an isolated lab environment.

Never perform hard crash tests on shared clusters or environments holding important data.

### Lab B — Analyzing log divergence

1. Draw a timeline of leader epoch 7 and epoch 8 for a partition with an unreplicated tail.
2. Note the LEO and HW of the old leader, follower, and new leader at each step.
3. Determine the end offset of epoch 7 on the new leader.
4. Determine the starting truncation offset on the old follower.
5. Explain why the follower must re-fetch from the new leader after truncating.

### Self-check questions

1. How do LEO and HW differ? Why can the tail past HW be truncated?
2. At which stage of broker startup is the recovery point used?
3. Why can two replicas with the same LEO contain different logs?
4. How does `OffsetForLeaderEpoch` help a follower find the common point?
5. In the example where epoch 7 ends at end offset 100, from which offset must the old follower truncate?
6. What conditions are required for a follower to be added back to the ISR?
7. How do `acks=all` and `min.insync.replicas` coordinate to protect data?
8. When can unclean leader election cause data loss?
9. How does consumer lag differ from replica lag?
10. Why should you not delete log directories to fix replica lag?

## Conclusion

Replica recovery is more than restarting a broker. Kafka first recovers the local log, then followers reconcile leader epochs with the current leader, truncate any divergent tail, fetch missing records, and rejoin the ISR only upon catching up. LEO, HW, recovery point, and leader epochs clarify which data was written, which is committed, and what must be resynchronized. Combining `acks=all`, `min.insync.replicas`, healthy ISRs, and carefully evaluated unclean election policies balances durability with availability.

## References

- [Apache Kafka 4.1 — Design: Replication, ISR and durability](https://kafka.apache.org/41/design/design/#replication)
- [Apache Kafka 4.1 — Basic Kafka Operations: Graceful shutdown and replica management](https://kafka.apache.org/41/operations/basic-kafka-operations/)
- [Apache Kafka 4.1 — Monitoring: ISR and replica lag metrics](https://kafka.apache.org/41/operations/monitoring/)
- [Apache Kafka 4.1 — Broker configuration: unclean.leader.election.enable](https://kafka.apache.org/41/configuration/broker-configs/)
- [Apache Kafka 4.1 — Eligible Leader Replicas](https://kafka.apache.org/41/operations/eligible-leader-replicas/)
- [Apache Kafka Protocol — OffsetForLeaderEpoch API](https://kafka.apache.org/43/design/protocol/#The_Messages_OffsetForLeaderEpoch)
