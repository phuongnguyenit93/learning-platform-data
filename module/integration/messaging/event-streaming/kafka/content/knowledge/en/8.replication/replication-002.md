# In-sync replicas and conditions for leaving or joining the ISR

Kafka stores each partition's data across multiple replicas to tolerate broker failures. Among the replicas configured for a partition, only those keeping up with the leader belong to the **In-Sync Replicas (ISR)** set. The ISR is the basis for Kafka to determine which records are sufficiently replicated, which replicas are eligible to become leader, and which replicas a write with `acks=all` must wait for before acknowledging.

Understanding the ISR lifecycle helps operators distinguish a slow replica from a lost replica, predict when producers will have writes rejected, and properly handle network, disk, or broker incidents. In event streaming systems with Apache Kafka, ISR directly connects replication, high watermark, data durability, and partition availability.

## 1. Replicas, leaders, followers, and ISR

A topic is divided into partitions. Each partition has a list of assigned replicas, commonly referred to as the partition's replication factor. During normal operation:

- **Leader replica** receives write requests from producers and serves read requests according to Kafka's mechanism.
- **Follower replica** pulls data from the leader using replication fetch requests and appends that data to its local log.
- **ISR** is the set of replicas currently considered synchronized with the leader. The leader is normally a member of the ISR; followers remain in the ISR only when keeping up with the leader per Kafka's criteria.
- **Out-of-sync replica** still belongs to the assigned replica list, but is currently not in the ISR because it has not kept up or has been removed from the ISR.

For example, topic `orders` has a replication factor of 3. Partition 0 has three replicas across three brokers:

| Role | Broker | State |
| --- | --- | --- |
| Replica 0 | broker-1 | Leader, in ISR |
| Replica 1 | broker-2 | Follower, in ISR |
| Replica 2 | broker-3 | Follower, in ISR |

When all three replicas keep up with the leader, the ISR is `[broker-1, broker-2, broker-3]`. If `broker-3` temporarily fails to keep up and is removed from the ISR, the replication factor remains 3, while the ISR has only `broker-1` and `broker-2`. The replica on `broker-3` is still assigned to the partition; it can catch up and rejoin the ISR later.

```mermaid
flowchart TB
    P[Producer] --> L[Leader replica]
    L --> F1[Follower replica 1]
    L --> F2[Follower replica 2]
    L -. replication fetch .-> F1
    L -. replication fetch .-> F2
    L --> I[ISR: leader and followers keeping up]
    F2 --> O[Out of sync: replica still assigned]
```

Replication factor and ISR are therefore two distinct concepts:

- Replication factor describes the number of replicas configured for the partition.
- ISR describes the replicas currently eligible to be considered synchronized.
- The ISR size can change depending on broker, network, disk, and system load conditions without changing the replication factor.

## 2. How do followers keep up with the leader?

Followers do not receive data copies by having the producer send directly to each broker. The producer sends records to the leader. Followers actively fetch data from the leader, append it to their local logs, and continue fetching new data.

A simplified flow:

1. The producer sends records to the partition leader.
2. The leader appends records to its log and updates its log end offset (LEO).
3. The follower sends a fetch request, receives new data, and appends it to its local log.
4. The follower continues fetching to catch up with records written while it was copying.
5. The leader tracks follower progress to determine whether the follower is still in sync.

**Log end offset (LEO)** is the end position of a replica's log, representing the next position the replica will write to. The LEOs of the leader and followers can differ while replication is in progress. When a follower has not yet received or appended some new data, its LEO is lower than the leader's LEO.

Kafka uses replication progress and time to evaluate followers. Do not look at a single offset gap snapshot and conclude a replica has been removed from the ISR: the follower may be actively fetching and catching up. Conversely, a follower may still be running yet fail to keep up with the leader long enough to remain in the ISR.

## 3. How does the high watermark relate to ISR?

**High watermark (HW)** is the boundary of data sufficiently replicated according to the current ISR state. Normal consumers only read records before the high watermark boundary and do not read past HW; this prevents consumers from reading a record that Kafka might still have to discard during leader/follower failure handling.

You can think of it as:

- LEO indicates how far a replica's log has appended.
- HW indicates the boundary of data confirmed replicated per the ISR.
- A follower can have a lower LEO than the leader while copying.
- As followers catch up and the ISR changes, Kafka's calculation of replication progress and HW continues to update.

For example, the leader has appended up to offset 120, while a follower in the ISR has only appended up to offset 115. The newest offsets not yet fully replicated will not become readable data under HW. Once the follower receives and appends the missing portion, HW can advance.

Offsets in APIs and logs are typically represented as the next position (exclusive boundary), so when comparing specific offset numbers pay attention to how each tool displays them. The key point is that HW represents the safe replication boundary according to the ISR, not simply the leader's LEO.

## 4. Conditions for a replica to leave the ISR

A follower can be removed from the ISR when it fails to keep up with the leader within the configured time window. The key broker parameter is:

```properties
replica.lag.time.max.ms=30000
```

The example value is 30 seconds; the actual value depends on deployment configuration and version. This parameter defines the maximum time a follower can fail to keep up with the leader before the leader considers it out of sync. Kafka evaluates based on replication/catch-up progress over time, not solely on a static offset gap threshold.

Several situations can prevent a follower from catching up within this window:

- The follower broker stops, restarts, or loses connectivity.
- The network between leader and follower suffers packet loss, congestion, or interruption.
- The follower's disk is slow, has I/O errors, or runs out of space, delaying appends.
- The follower broker experiences CPU pressure, garbage collection pauses, or thread scheduling delays.
- The replica fetcher cannot pull data fast enough compared to the rate producers write to the leader.
- Replication load is too high or fetch settings do not match batch sizes and broker capacity.

When the leader determines a follower has exceeded the allowed time without catching up, the follower is removed from the ISR. ISR removal is recorded via Kafka's metadata/partition management mechanism and the new state is propagated to relevant brokers.

```mermaid
flowchart TD
    A[Follower is in ISR] --> B[Leader tracks replication progress]
    B --> C{Follower catches up within limit?}
    C -->|Yes| D[Remains in ISR]
    C -->|No| E[Exceeds replica.lag.time.max.ms]
    E --> F[Remove follower from ISR]
    F --> G[ISR shrink recorded]
    G --> H[Follower remains an assigned replica]
```

### What happens after a follower leaves the ISR?

- The partition's replication factor does not automatically decrease.
- The removed replica is no longer counted as an in-sync replica for write decisions and ISR-based leader elections.
- If the follower keeps running, it still fetches data to catch up with the leader.
- Producers can continue writing if the remaining ISR still satisfies `min.insync.replicas` when using `acks=all`.
- If the ISR drops below the minimum threshold, Kafka rejects writes requiring `acks=all` to protect the configured durability level.

An ISR shrink does not mean the follower's data has been deleted. It is a synchronization state change. Once the follower catches up, Kafka can add it back to the ISR.

## 5. Conditions for a replica to rejoin the ISR

A replica removed from the ISR can rejoin once it operates normally and catches up to the leader's log. The process typically proceeds as follows:

1. The follower broker starts up or restores connectivity with the leader.
2. The replica fetcher resumes fetching data from the follower's local log position.
3. The follower appends missing records to its log.
4. The follower catches up to the leader's log boundary according to Kafka's synchronization criteria.
5. The leader proposes an ISR change; the controller confirms/updates partition state.
6. The ISR expands and brokers receive the updated metadata state.

A follower is not re-added simply because the broker started or the socket connection opened. It must catch up with the data. If the rate of new writes is consistently higher than the rate at which the follower can fetch and append, the follower may never catch up enough to rejoin.

```mermaid
flowchart TD
    A[Replica is out of sync] --> B[Broker and connection active]
    B --> C[Replica fetches data from leader]
    C --> D[Append missing data]
    D --> E{Caught up to leader log?}
    E -->|No| C
    E -->|Yes| F[Leader/controller updates ISR]
    F --> G[ISR expand]
    G --> H[Replica returns to in-sync state]
```

Rejoin time depends on the amount of missing data, replication speed, incoming write rate, disk/network capacity, and broker load. For a follower that lagged for a long time, catch-up time can be much longer than the broker restart time itself.

## 6. How do ISR shrink and expand affect producers?

The producer setting `acks` determines the level of confirmation the producer waits for. With `acks=all`, the leader waits for replicas currently in the ISR to acknowledge the write per the Kafka protocol. However, `acks=all` does not mean every replica in the replication factor must always be active.

The topic/broker setting `min.insync.replicas` sets the minimum ISR count required to accept writes with `acks=all`.

Example topic configuration:

```properties
min.insync.replicas=2
```

The topic is created with replication factor 3; `min.insync.replicas=2` is the topic setting establishing the minimum ISR threshold for `acks=all` writes.

| State | ISR | Write with `acks=all` |
| --- | ---: | --- |
| All three replicas keeping up | 3 | Accepted; leader waits for replicas currently in ISR. |
| One follower leaves ISR | 2 | Still accepted because ISR meets minimum threshold. |
| Remaining follower also leaves ISR | 1 | Rejected because ISR is below `min.insync.replicas=2`. |
| Follower catches up and rejoins | 2 or 3 | Writes resume once ISR meets threshold; fault tolerance improves as ISR expands. |

If the ISR count falls below `min.insync.replicas`, the producer may receive errors such as `NotEnoughReplicas`. If the ISR changes after append but before meeting acknowledgement conditions, the producer may also encounter `NotEnoughReplicasAfterAppend`. Applications must handle send errors and retry under appropriate policies; never assume these errors guarantee a record was definitely never appended.

### Why not always set min.insync.replicas equal to the replication factor?

If the replication factor is 3 and `min.insync.replicas=3`, just one follower temporarily leaving the ISR causes `acks=all` writes to be rejected. Protection is higher, but write availability during a single-broker fault is lower.

With `min.insync.replicas=2`, the system can still write when two replicas remain in the ISR, tolerating the loss of one replica from the ISR while preserving a minimum synchronization threshold. If the ISR drops to one replica, writes are rejected. Configuration should be based on the application's durability and availability goals.

Important point: `min.insync.replicas` applies to writes with `acks=all`. If a producer uses `acks=1`, it only waits for leader acknowledgement and does not receive the same protection from the min ISR threshold.

## 7. ISR and leader election

When a leader broker fails, Kafka must elect a new leader for the partition. Replicas in the ISR are the eligible candidates during normal leader election because they are considered to have kept up with the previous leader.

If no replicas remain in the ISR to become leader, the partition may enter an unavailable state until a valid replica returns. This prioritizes avoiding the loss of acknowledged data.

The configuration `unclean.leader.election.enable` allows Kafka to consider an out-of-ISR replica when no ISR replica is available. Enabling unclean leader election can increase availability, but the chosen replica may lack records already acknowledged by the old leader, resulting in data loss. For critical data, understand the risk carefully and generally keep unclean election disabled.

ISR does not replace replication factor or rack awareness. To reduce the risk of hardware or rack failures, distribute replicas of the same partition across different brokers and racks when infrastructure supports it. When leader and followers share the same failure domain, a single domain outage can take down multiple replicas together.

## 8. ISR in KRaft clusters

In Kafka versions using ZooKeeper, ISR metadata was managed through ZooKeeper and the legacy controller. In the KRaft architecture, the controller quorum manages cluster metadata and writes metadata changes into the metadata log.

When a partition's ISR changes, brokers and the controller coordinate to update partition state. The new metadata is persisted durably in the KRaft metadata log and distributed to brokers. As a result, ISR state and leader assignments can be recovered and synchronized through the controller quorum without ZooKeeper.

Distinguish two flows:

- Replica fetch is the data flow between leader and follower used to copy records.
- ISR updates are metadata changes about which replicas are currently synchronized; the controller manages and persists this state.

KRaft does not alter the core meaning of ISR: a follower still has to catch up with the leader to qualify for joining. KRaft changes how Kafka manages and stores cluster metadata.

## 9. Observing ISR in operations

You can inspect the leader, replica list, and ISR with:

```bash
kafka-topics.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --topic orders
```

Illustrative output:

```text
Topic: orders  Partition: 0  Leader: 1  Replicas: 1,2,3  Isr: 1,2
Topic: orders  Partition: 1  Leader: 2  Replicas: 2,3,1  Isr: 2,3,1
```

Partition 0 has replication factor 3, yet only two replicas are in the ISR. Partition 1 has all three replicas in the ISR. This output helps identify under-replicated partitions and which broker is currently the leader.

Commonly useful metrics:

| Metric | Meaning |
| --- | --- |
| `UnderReplicatedPartitions` | Number of partitions whose ISR is smaller than the replication factor. |
| `UnderMinIsrPartitionCount` | Number of partitions whose ISR is lower than `min.insync.replicas`. |
| `IsrShrinksPerSec` | Rate at which ISR shrinks. |
| `IsrExpandsPerSec` | Rate at which ISR expands. |
| Replica fetcher metrics | Information on fetches, bytes/records replicated, and replication lag. |
| Broker disk/network/CPU metrics | Helps pinpoint why a follower is failing to keep up. |

Metric names and export formats may vary across Kafka versions or monitoring systems. Cross-check against the JMX metrics of your running version.

Signs that warrant investigation:

- Continuous ISR shrinks: a follower repeatedly fails to keep up, potentially due to network, disk, or broker overload.
- Frequent ISR expand followed immediately by shrink: a follower is oscillating around the catch-up threshold; address the bottleneck rather than just increasing timeouts.
- Rising under-replicated partitions: data redundancy is degrading.
- Under-min-ISR partitions greater than 0: producers using `acks=all` may have writes rejected due to min ISR.
- Prolonged replica fetch lag: the follower lacks replication capacity relative to write throughput or is experiencing I/O errors.

## 10. Investigating when a replica repeatedly leaves the ISR

Follow a structured order to avoid changing configurations for the wrong root cause:

1. Identify the topic, partition, leader broker, follower broker, and timestamp of the ISR shrink.
2. Read both leader and follower logs around that timestamp; look for network errors, replica fetch issues, disk I/O errors, timeouts, broker restarts, or GC pauses.
3. Compare the partition write rate against the replica fetch rate. If the leader receives data faster than the follower can copy, the follower may fall behind.
4. Check disk latency, free disk space, network throughput, CPU, and replication thread counts.
5. Inspect `replica.lag.time.max.ms`, fetch sizes, and request/message limits. Do not raise timeouts merely to mask a chronically bottlenecked follower.
6. Verify the follower catches up after the root cause is resolved; monitor ISR expands and under-replicated partitions.
7. Check producer errors, consumer lag, and data readability once the ISR stabilizes.

If a follower leaves the ISR due to brief broker pauses, increasing `replica.lag.time.max.ms` can reduce unnecessary shrink/expand churn. However, a large timeout also means Kafka takes longer to remove a genuinely failed replica from the ISR. Adjust it only after measuring interruption duration and understanding the impact on failure detection.

If a follower is always slow due to disk or network limits, increasing timeouts will not increase replication throughput. Fix the bottleneck, check fetcher configuration, and evaluate hardware capacity. When a replica must catch up on a large backlog, monitor disk and network so recovery does not overload the cluster.

## 11. Data durability configuration example with Spring Kafka

On the producer side, you can configure `acks=all` and idempotence to require ISR acknowledgement and reduce duplicate records caused by producer retries:

```yaml
spring:
  kafka:
    producer:
      acks: all
      properties:
        "enable.idempotence": true
        "delivery.timeout.ms": 120000
```

On the topic side, set `min.insync.replicas` according to durability requirements. For example, with replication factor 3 and min ISR 2:

```bash
kafka-configs.sh \
  --bootstrap-server localhost:9092 \
  --entity-type topics \
  --entity-name orders \
  --alter \
  --add-config min.insync.replicas=2
```

This is an operational example on a test topic; when applying to production, evaluate replication factor, rack placement, leader election policy, and tolerance for write errors when ISR drops. Topic configurations can be managed through IaC or your organization's provisioning workflow.

Idempotence and ISR solve two different problems:

- ISR and `acks=all` determine how many replicas must acknowledge a write.
- Producer idempotence helps the broker recognize retries from the same producer to prevent duplicate writes within protocol scope.
- Neither replaces business-level idempotency in consumers when handling side effects outside Kafka.

If a producer receives `NotEnoughReplicas`, the application should log the error, retry with appropriate backoff, and not silently drop the event. If ISR conditions have not recovered, rapid continuous retries only add load; combine bounded retries, cluster state observation, and final error handling per business policy.

## 12. Hands-on lab: observing ISR shrink and expand

Perform this on a test Kafka cluster with at least three brokers. Create a topic `replication-lab` with one partition, replication factor 3, and `min.insync.replicas=2`.

### Setup

```bash
kafka-topics.sh \
  --bootstrap-server localhost:9092 \
  --create \
  --topic replication-lab \
  --partitions 1 \
  --replication-factor 3 \
  --config min.insync.replicas=2
```

Record the initial leader, replicas, and ISR:

```bash
kafka-topics.sh \
  --bootstrap-server localhost:9092 \
  --describe \
  --topic replication-lab
```

### Testing a follower leaving the ISR

1. Send a continuous stream of records to the topic.
2. Observe the ISR and the `IsrShrinksPerSec` metric.
3. In the lab environment, pause/stop a follower broker (do not stop the leader) or isolate its replication connection in a controlled manner.
4. Wait past the `replica.lag.time.max.ms` threshold, then describe the topic again.
5. Confirm that the replication factor is still 3, while the ISR has shrunk to two replicas.
6. Continue writing with an `acks=all` producer; because ISR still equals min ISR 2, writes can continue.

### Testing ISR dropping below min ISR

1. While the ISR has two replicas, make the remaining follower fall behind in the lab environment.
2. Confirm that the ISR shrinks to one.
3. Send records with `acks=all`; observe `NotEnoughReplicas` or related ISR errors.
4. Restore the followers and watch the fetch/catch-up process.
5. Confirm the ISR expands back once followers catch up.

Never stop brokers or isolate networks on a production cluster. If testing by stopping processes, ensure the brokers are restarted upon completion and the cluster returns to stability.

### Result log table

| Stage | Leader | Replicas | ISR | Producer `acks=all` | Notes |
| --- | --- | --- | --- | --- | --- |
| Initial | — | 3 | 3 | Succeeds | All replicas keeping up |
| One follower stopped | — | 3 | 2 | Succeeds if min ISR = 2 | ISR shrink |
| Two followers out of sync | — | 3 | 1 | Rejected with min ISR = 2 | Below threshold |
| Followers catch up | — | 3 | 2 or 3 | Succeeds when reaching min ISR | ISR expand |

## 13. Key takeaways

- ISR is the set of replicas currently keeping up with the leader; replication factor is the number of replicas configured for the partition.
- A follower leaves the ISR when it fails to catch up with the leader within the allowed window, typically governed by `replica.lag.time.max.ms`.
- A follower rejoins the ISR after fetching and appending enough data to catch up with the leader; merely starting the broker is not enough.
- ISR shrink reduces redundancy and can cause producer writes to be rejected if ISR drops below `min.insync.replicas` when using `acks=all`.
- `acks=all` waits for replicas in the current ISR, not necessarily every replica assigned in the replication factor.
- High watermark reflects the boundary of data replicated according to the ISR; normal consumers do not read past this boundary.
- In KRaft, the controller quorum manages and stores ISR changes in the metadata log; replica fetch remains the data replication stream between brokers.
- Monitor ISR shrink/expand, under-replicated partitions, under-min-ISR, and replica fetch metrics to detect out-of-sync followers early.

ISR is the mechanism that helps Kafka balance data durability and continued service availability when some replicas fail. By understanding the conditions for leaving and joining the ISR, operators can accurately explain why a partition still accepts writes when losing one follower, why producers get rejected when ISR drops low, and how to recover replicas to restore the cluster to a safe state.
