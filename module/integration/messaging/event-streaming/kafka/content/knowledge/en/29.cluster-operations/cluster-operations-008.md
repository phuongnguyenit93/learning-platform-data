# Recovering Replicas Without Violating Durability Guarantees

## Restoring Replication While Keeping Data Safe

Kafka stores a partition's data across multiple brokers according to its replication factor (RF). A replica is a log copy of a partition on a broker; at any given time, one replica in the group is elected leader to handle produce/fetch requests, while the remaining replicas follow the leader by fetching data.

When a broker or disk fails, the operational goal is to bring replicas back into sync, restore ISR, and ensure new writes continue satisfying the durability policy. Replica recovery is not merely restarting a broker: you must verify which replica has the newest data, which leader is valid, whether ISR meets `min.insync.replicas`, and whether reassignments reduce safety for other partitions.

The most important rule: **never force an out-of-date replica to become leader just to bring a partition online if doing so could lose acknowledged data**. Prioritize clean leader election, rebuild replicas from valid leaders, and close an incident only once replication factor and ISR have returned to target.

## 1. Replication Model and Data Offsets

### 1.1 Leader and followers

Each partition has a list of replicas distributed across brokers:

```mermaid
flowchart TB
    P[Partition orders-0] --> L[Leader replica<br/>Broker 1]
    P --> F2[Follower replica<br/>Broker 2]
    P --> F3[Follower replica<br/>Broker 3]
    Producer[Producer] --> L
    L --> F2
    L --> F3
```

Producers write to the leader. Followers actively fetch records from the leader to catch up on the log. The leader and controller track which replicas remain synchronized enough to belong to In-Sync Replicas (ISR).

RF=3 means the partition has three configured replicas. That does not mean all three replicas are always online or always in ISR. If one broker stops, RF remains 3 while ISR may drop to 2.

### 1.2 LEO and High Watermark

Two offset markers commonly used when investigating replication:

- **Log End Offset (LEO):** the next offset a replica will write; shows how far the local log has progressed.
- **High Watermark (HW):** the boundary of data replicated sufficiently per ISR rules and readable by consumers under the appropriate isolation level.

A follower with a lower LEO than the leader is missing records. The follower must fetch the missing log tail from the leader before it can be considered synchronized.

```mermaid
flowchart LR
    subgraph B1[Broker 1 - Leader]
        L[LEO 1200<br/>HW 1180]
    end
    subgraph B2[Broker 2 - Follower]
        F2[LEO 1200]
    end
    subgraph B3[Broker 3 - Follower]
        F3[LEO 1170]
    end
    L -->|caught up| F2
    L -->|missing records| F3
```

The numbers are illustrative. A replica with a higher LEO is not automatically a valid leader candidate; you must also examine leader epoch, ISR, and partition metadata state.

### 1.3 ISR and out-of-sync replicas

ISR is the set of replicas Kafka currently considers sufficiently synchronized to participate in safe replication/leader election decisions. A slow or disconnected follower can be removed from ISR; once healthy again, it fetches missing records and is re-added only after meeting synchronization criteria.

Distinguish:

| State | Operational meaning |
|---|---|
| Assigned replica | Replica in the partition's configured RF |
| ISR replica | Replica currently in the in-sync set |
| Out-of-sync replica | Configured replica that has not caught up with ISR |
| Offline replica | Replica unavailable due to broker/disk/network or startup failure |
| Offline partition | Partition with no valid leader to serve traffic |

Do not remove a replica from assignment solely because it is temporarily out of sync. When the root cause is a fixable broker or network issue, restoring the broker and letting the follower catch up is usually far less risky than altering RF.

## 2. Durability Guarantees: RF, min ISR, and acks

### 2.1 Three settings to read together

Producer write durability depends at minimum on:

- `replication.factor`: number of replicas assigned to the partition.
- `min.insync.replicas`: minimum replicas required in ISR for the broker to accept `acks=all` produce requests.
- Producer `acks`: acknowledgement level requested by the producer.

A common configuration for critical data:

```text
replication.factor = 3
min.insync.replicas = 2
producer acks = all
```

With this setup, a partition can continue accepting writes if one of the three replicas fails, provided at least two replicas remain in ISR. If ISR drops to one, `acks=all` producers are rejected rather than continuing writes below the policy's durability floor.

### 2.2 acks=all does not mean always waiting for full RF

`acks=all` instructs the leader to wait for acknowledgements from replicas currently in ISR. Once a replica is removed from ISR, producers do not wait for that replica. `min.insync.replicas` acts as the minimum floor protecting writes when ISR shrinks too far.

Example RF=3, min ISR=2:

| State | ISR | Outcome with acks=all |
|---|---:|---|
| Normal | 3 | Writes succeed, waits for ISR |
| One follower failed | 2 | Writes succeed, still meets threshold |
| Two replicas failed or dropped | 1 | Produces rejected because ISR is below threshold |

Producers may receive `NotEnoughReplicasException` if ISR is below threshold before appending; if ISR drops while the request is in flight, they may receive `NotEnoughReplicasAfterAppendException`. This is a durability safeguard, not a reason to automatically lower `min.insync.replicas`.

### 2.3 High Watermark and acknowledged data

With `acks=all`, producers receive success only after records are replicated per ISR semantics and the min ISR condition is met. HW marks the boundary of data replicated across ISR. Consumers at `read_uncommitted` still cannot read past HW; `read_committed` additionally enforces transaction boundaries.

Do not confuse a producer ACK with every configured RF replica having written the record. If one replica is already out of sync, `acks=all` waits only for the current ISR.

### 2.4 Unclean leader election

`unclean.leader.election.enable=false` prevents Kafka from electing an out-of-ISR replica as leader when no ISR replicas are available. This is the data-safety-first choice for most critical workloads.

Enabling unclean election can bring a partition online faster by choosing an out-of-ISR replica, but that replica may lack previously acknowledged records. Once elected leader, the partition log can roll back and previously ACKed data becomes lost to applications.

Consider unclean election only when the organization explicitly accepts data-loss risk to restore availability. It is not a routine replica recovery step.

## 3. Assessing State Before Taking Action

### 3.1 Gathering partition state

Use `kafka-topics.sh` to view leader, replicas, and ISR:

```bash
kafka-topics.sh --bootstrap-server kafka-1:9092 \
  --describe --topic orders
```

Example output:

```text
Topic: orders  Partition: 0  Leader: 1
Replicas: 1,2,3  Isr: 1,2
```

Here, broker 3 is still a configured replica but is not currently in ISR. The partition still has a leader and two synchronized replicas.

For many topics, you can omit `--topic` to list cluster partitions; limit scope on large clusters to avoid excessive output.

### 3.2 Checking brokers and controller

Before altering replica assignments, check:

- Whether brokers are running, registered with the right `node.id`, and part of the cluster.
- Whether the controller/KRaft metadata quorum is healthy.
- Whether broker log directories are online and have free space.
- Whether network links between followers and leaders suffer packet loss, timeouts, or low throughput.
- Whether CPU, disk I/O, page cache, or request queues are saturated.
- Whether brokers are restart-looping or encountering permission/mount errors.

In KRaft, the metadata quorum and data replication are two distinct layers. The controller quorum manages cluster metadata and partition state; controllers are not copies of topic data logs. A healthy KRaft quorum does not guarantee every partition's ISR is healthy, and full ISR does not replace controller quorum health.

You can check metadata quorum status using the tool for your deployed Kafka version:

```bash
kafka-metadata-quorum.sh --bootstrap-server kafka-1:9092 describe --status
```

### 3.3 Recording a baseline before fixing

Record for affected partitions:

- Topic, partition, leader, replica assignment, and ISR.
- Effective RF and `min.insync.replicas`.
- `unclean.leader.election.enable`.
- Log end / high watermark if provided by monitoring tools.
- Under-replicated/offline partitions and consumer lag.
- Failing brokers/disks/networks and incident start time.

Do not start reassignments or delete logs without knowing which replica holds the newest valid data.

## 4. Scenario A: Temporary Follower Broker Failure

### 4.1 Prioritize recovering the existing broker

If a follower broker stops due to a process crash, network issue, or maintenance:

1. Identify and fix the reason the broker stopped.
2. Ensure log directories still hold data and are mounted properly.
3. Restart the broker with the exact identity and cluster configuration.
4. Monitor replica fetchers as the follower fetches missing logs from the leader.
5. Verify ISR expands back and under-replicated partitions drop.

If disks are intact, letting the broker restart with existing logs normally allows incremental catch-up replication. Do not delete log directories to "clean up" errors; doing so turns incremental recovery into a full replica bootstrap and may destroy forensic data.

### 4.2 Follower catch-up

Once back online, the follower must:

- Connect to the leader.
- Read metadata and the right leader epoch.
- Fetch missing records.
- Persist log batches to disk.
- Catch up to the sync boundary to be re-added to ISR.

Catch-up time depends on replication lag, disk/network throughput, partition count, incoming produce rate, and replication throttling. A broker may be online while many partitions remain under-replicated.

### 4.3 Never force a follower into ISR

There is no safe "manually add replica to ISR" operation. ISR is state managed by Kafka based on replication progress. Fix the root cause preventing the follower from catching up; never edit internal metadata or force ISR state using external tools.

## 5. Scenario B: Permanent Broker or Disk Loss

### 5.1 Assessing data-loss scope

If a broker is unrecoverable or a disk lost data:

1. Identify which partitions had replicas on that broker.
2. Check whether each partition still has a valid leader and how many replicas remain in ISR.
3. Confirm remaining replicas hold all acknowledged data.
4. Assess healthy brokers, rack placement, and free disk space.
5. Plan broker replacement or moving replicas to healthy brokers.

If a partition drops to a single ISR replica while min ISR=2, `acks=all` producers will be rejected. This is data-protection behavior; prioritize recovering an additional replica to meet the threshold.

### 5.2 Replacing disks and recovering the broker

When replacing a disk:

- Preserve broker identity and cluster identity per operational procedures.
- Confirm `log.dirs` points to properly mounted filesystems with matching ownership/permissions.
- Test capacity and I/O before bringing the broker back.
- Let replicas rebuild from valid leaders or use verified restore workflows.

Never manually copy segment files from another broker into a log directory to replace a replica. Never delete `meta.properties`, reformat KRaft storage on a node holding data to preserve, or initialize a new cluster ID for a broker joining an existing cluster.

If bootstrapping a brand-new broker, follow the environment's node ID provisioning, storage formatting, and cluster-join procedure; verify identity/cluster ID before startup. This is a node-replacement procedure, not a log-deletion shortcut for under-replication.

### 5.3 No ISR replicas available

If every replica in ISR goes offline:

- The partition goes offline because no clean valid leader exists.
- Do not automatically enable unclean election.
- Attempt to recover at least one replica from original disks, snapshots/backups, or a provably complete copy.
- Compare leader epochs, log ends, and ACK timestamps before selecting a recovery source.
- If forced to pick an out-of-ISR replica, explicitly document potential record loss and follow organizational risk sign-off.

When no valid copy remains, no Kafka command can recreate lost bytes. Rely on backups, upstream event sources, or business reconciliation workflows.

## 6. Reassignment: Moving or Rebuilding Replicas Safely

### 6.1 When is reassignment needed?

Use partition reassignment when:

- A broker fails permanently and its replicas must move to another broker.
- Balancing load across brokers.
- Evacuating replicas off a disk/broker scheduled for maintenance.
- Adjusting RF per durability plans.
- Restoring rack-aware replica distribution.

If a broker is only temporarily down with intact disks, recovering that broker first is usually better. Premature reassignment creates extra data copies, increases network/disk load, and can slow overall cluster recovery.

### 6.2 Planning placement

Suppose partition `orders-0` currently has replicas on brokers 1, 2, 3; broker 3 is permanently lost and broker 4 is the replacement target:

```json
{
  "version": 1,
  "partitions": [
    {
      "topic": "orders",
      "partition": 0,
      "replicas": [1, 2, 4]
    }
  ]
}
```

Before executing, verify:

- Target brokers are online with sufficient disk space.
- No two replicas of the same partition reside on the same broker.
- Replicas are distributed across racks/zones if the cluster uses rack awareness.
- Target brokers are not overloaded by concurrent reassignments.
- Current ISR and min ISR allow writes to continue during the move.
- The reassignment does not remove another healthy replica from other partitions.

If using `broker.rack`, keep replicas of the same partition on separate racks per fault-tolerance design. Reassigning to another broker in the same rack may not improve cluster fault tolerance.

### 6.3 Executing and verifying

After reviewing the reassignment file, run:

```bash
kafka-reassign-partitions.sh \
  --bootstrap-server kafka-1:9092 \
  --reassignment-json-file reassignment.json \
  --execute
```

Check progress:

```bash
kafka-reassign-partitions.sh \
  --bootstrap-server kafka-1:9092 \
  --reassignment-json-file reassignment.json \
  --verify
```

`--execute` starts moving replicas; `--verify` reports whether reassignment finished or partitions are still moving. Continue inspecting `kafka-topics --describe` to confirm new replicas have caught up and entered ISR.

Never treat a successful `--execute` return as proof that replicas are synchronized. Reassignment runs asynchronously in the background.

### 6.4 Throttling to avoid overloading the cluster

Reassignment generates heavy replication traffic. Moving too many partitions at once can contend for network, disk I/O, and CPU with produce/fetch traffic.

Use the reassignment tool's `--throttle` option at an appropriate rate, then monitor:

- Replica fetcher throughput and lag.
- Disk utilization and disk await.
- Network throughput.
- Produce/fetch request latency.
- Under-replicated partitions.
- ISR shrink/expand rates.

Too low a throttle prolongs recovery; too high a throttle can raise production latency. Adjust based on live observations and avoid large reassignments during peak hours when unnecessary.

### 6.5 Adding a replica does not put it in ISR immediately

When reassignment adds a new broker, the target replica must fetch the log from the leader. During catch-up, that replica is not yet in ISR. Only after catching up does it contribute to the partition's fault tolerance.

Do not lower `min.insync.replicas` just to let producers write while new replicas are catching up. If current ISR is below the threshold, rejecting produces is the intended behavior of the durability policy.

## 7. Leader Election During Recovery

### 7.1 Clean election

When a leader fails, the controller elects a new leader from ISR. Replicas in ISR are synchronized per cluster state, so clean election preserves committed data per Kafka's guarantees.

After a new leader is elected:

- Confirm the partition has a leader and is no longer offline.
- Confirm ISR contains enough replicas per target policy.
- Check producer errors and consumer fetch/lag.
- Watch the old follower catch up and rejoin ISR.

### 7.2 Preferred leader election

The preferred replica is the first replica in the assignment list. After a broker recovers, the preferred leader may no longer be the current leader. To rebalance leadership post-incident, trigger a preferred election only after confirming the preferred replica is back in ISR:

```bash
kafka-leader-election.sh \
  --bootstrap-server kafka-1:9092 \
  --election-type preferred \
  --topic orders --partition 0
```

Preferred election should run only after the cluster stabilizes. It is not a catch-up operation and cannot turn an out-of-ISR replica into a safe replica. Leader transfers can cause brief network traffic and latency spikes.

### 7.3 Never use unclean election to "fix" ISR

Unclean election can bring a partition online using an out-of-ISR replica, potentially discarding records acknowledged by the old leader. It neither fixes follower lag nor restores missing data.

If availability must override durability:

- Identify the exact partition and candidate replica.
- Estimate the offset range that may be lost.
- Document formal acceptance of data loss.
- Check whether downstream consumers can detect gaps or need replay/reconciliation.
- Once online, rebuild remaining replicas from the elected leader and validate business data.

Never enable unclean election cluster-wide automatically to resolve an isolated incident.

## 8. KRaft: Distinguishing Metadata Quorum and Data Replicas

KRaft uses a controller quorum to store and replicate cluster metadata. Topic partition data is still replicated across brokers via RF/ISR.

| Component | Responsibility | How to check |
|---|---|---|
| KRaft controller quorum | Metadata, broker registration, partition state, and controller leadership | Metadata quorum status/health |
| Partition leader | Handle produce/fetch requests for the partition | Topic describe |
| Follower replica | Fetch log from the partition leader | ISR, replication lag, broker metrics |
| Producer | Write per `acks` and delivery semantics | Producer retry/error metrics |

If the controller quorum loses majority, metadata operations and cluster coordination can be impacted. If the controller quorum is healthy yet a broker holding replicas fails, data replication can still be under-replicated. Diagnose the right layer before acting.

Do not include controller-only nodes in topic replica broker lists. Controller quorum and broker data plane serve different roles even when using combined broker/controller nodes.

## 9. Monitoring Replication Health

### 9.1 Broker and partition metrics

Common metrics to detect issues and confirm recovery:

| Metric | Meaning |
|---|---|
| `UnderReplicatedPartitions` | Partitions with replicas missing from ISR |
| `UnderMinIsrPartitionCount` | Partitions with ISR below `min.insync.replicas` |
| `OfflinePartitionsCount` | Partitions with no available leader |
| `IsrShrinksPerSec` | Rate of ISR contraction |
| `IsrExpandsPerSec` | Rate of ISR expansion |
| `FailedProduceRequestsPerSec` | Failed produce requests |
| `ReplicationBytesInPerSec` | Inbound replication traffic to broker |
| `ReplicationBytesOutPerSec` | Outbound replication traffic from broker |
| `RequestQueueTimeMs` | Time requests wait in broker queues |

Metric names and MBeans can differ by version and exporter. Check the monitoring docs for your running Kafka version.

### 9.2 Signs of successful recovery

- Offline partitions return to 0.
- Under-replicated partitions drop to 0 or an explained baseline.
- Under-min-ISR partitions return to 0.
- Recovered partitions reach target RF in ISR.
- ISR shrinks stop spiking abnormally.
- Replica lag drops and follower LEO catches up to leader.
- Produce errors caused by insufficient replicas cease.
- Consumer lag and end-to-end latency return to baseline.

Do not look solely at `UnderReplicatedPartitions=0`: an RF=3 partition reduced to ISR=2 is still under-replicated. When full RF is the goal, inspect individual partitions to confirm ISR holds all three replicas.

## 10. Replica Recovery Runbook

### Step 1 — Isolate

- Identify failing brokers, disks, racks, or networks.
- Identify affected topics/partitions.
- Check controller quorum and broker registrations.
- Freeze unrelated topology changes during investigation.

### Step 2 — Assess durability

- Retrieve partition leaders, replicas, and ISR.
- Check effective RF and `min.insync.replicas`.
- Verify producer `acks` and unclean election policy.
- Identify partitions below min ISR or offline.
- Preserve log directories and metadata needed for investigation.

### Step 3 — Choose the lowest-risk option

- Temporary broker failure, intact disk: fix the broker and let followers catch up.
- Failed disk with healthy ISR remaining: replace disk/node and rebuild replicas from valid leaders.
- Permanently lost broker: plan reassignment to healthy brokers with rack/capacity review.
- No ISR replicas remaining: halt operations that could overwrite data; inspect disks/backups/upstream sources before deciding on lossy recovery.

### Step 4 — Execute and monitor

- Perform restarts or reassignments as planned.
- Throttle replication if needed to protect production traffic.
- Monitor fetcher lag, disk/network, ISR shrink/expand, and request latency.
- Do not change `min.insync.replicas` or enable unclean election just to clear alerts.

### Step 5 — Verify

- Re-run topic describe.
- Confirm new/recovered replicas joined ISR.
- Confirm RF and ISR meet targets.
- Confirm `acks=all` produces work per policy.
- Check consumer lag, downstream data, and broker logs.
- Only after stabilization, consider preferred leader election or closing maintenance.

## 11. Scenario Example: RF=3, min ISR=2

Cluster has three brokers:

```text
orders-0:
  Replicas = [1, 2, 3]
  Leader   = 1
  ISR      = [1, 2, 3]
```

Broker 3 disconnects:

```text
orders-0:
  Replicas = [1, 2, 3]
  Leader   = 1
  ISR      = [1, 2]
```

`acks=all` producers can still write because ISR=2 and min ISR=2. When broker 3 returns, the follower fetches missing records. After catching up:

```text
orders-0:
  Replicas = [1, 2, 3]
  Leader   = 1
  ISR      = [1, 2, 3]
```

If broker 2 also fails before broker 3 catches up:

```text
orders-0:
  Replicas = [1, 2, 3]
  Leader   = 1
  ISR      = [1]
```

`acks=all` producers are rejected because ISR is below 2. This protects the durability policy. Prioritize restoring broker 2 or 3 and returning another replica to ISR. Never lower min ISR to 1 as a knee-jerk operational reflex.

## 12. Mistakes to Avoid

| Mistake | Risk | Correct practice |
|---|---|---|
| Enabling unclean leader election to bring partitions online quickly | Loses ACKed records | Recover an ISR replica or restore data from a valid source |
| Lowering min ISR during an incident | Producers write below durability policy | Keep threshold; restore replicas to meet threshold |
| Deleting broker log directories because of replica lag | Destroys local data and prolongs bootstrap | Preserve logs; diagnose disk/network first |
| Reassigning too many partitions at once | Saturates disk/network, harms production | Split into batches and throttle to capacity |
| Treating `--execute` as reassignment completion | Replicas may still be catching up | Use `--verify` and check ISR |
| Assuming a newly added replica is immediately in ISR | Misjudges durability | Wait for follower catch-up and Kafka adding it to ISR |
| Manually copying segment files between brokers | Log/metadata inconsistency | Use replication/reassignment or supported restore workflows |
| Confusing KRaft quorum with ISR | Diagnoses wrong layer | Check metadata quorum and data replicas separately |
| Watching only `UnderReplicatedPartitions` | Misses under-min-ISR or offline partitions | Track `UnderMinIsr` and `OfflinePartitions` alongside topic describe |
| Running preferred election before replicas sync | Fails goal or adds disruption | Run only after preferred replicas are in ISR |

## 13. Production Checklist

- RF matches fault-tolerance requirements and spreads replicas across brokers/racks.
- `min.insync.replicas` does not exceed RF and aligns with producer `acks`.
- Critical producers use `acks=all` and appropriate idempotence.
- `unclean.leader.election.enable` matches durability policy.
- Dashboards monitor `UnderReplicated`, `UnderMinIsr`, `OfflinePartitions`, and ISR shrinks/expands.
- Procedures exist for broker restarts, disk replacement, and replica reassignment.
- Reassignment plans are reviewed for capacity, rack placement, and concurrency.
- Throttling and stop/rollback plans exist when reassignment impacts production.
- Never delete log directories or format storage without verifying data preservation.
- KRaft controller quorum is monitored independently from data replication.
- Backup/upstream replay/reconciliation plans exist for total ISR loss.
- Post-recovery verification confirms RF, ISR, produce ACKs, consumer lag, and end-to-end behavior.

## Conclusion

Safe replica recovery starts with understanding RF, ISR, LEO, HW, and the `min.insync.replicas` threshold. With `acks=all` producers, Kafka accepts writes only when ISR meets the threshold; when ISR drops below min ISR, produce errors act as a data-safety mechanism. Restore brokers/followers, let replicas catch up or run controlled reassignments, and confirm ISR returns to target.

Clean leader election and keeping `unclean.leader.election.enable=false` prevent stale replicas from becoming leader. Reassignments must be planned around capacity, racks, throttling, and impact on other partitions. In KRaft, always diagnose the metadata quorum separately from topic replication. Never delete logs, format storage, or relax durability policies just to clear alerts; close an incident only after replicas, ISR, and producer/consumer behavior are all verified.

## References

- Apache Kafka 4.2 Design — Replication: https://kafka.apache.org/42/design/design/
- Apache Kafka 4.2 Broker Configs: https://kafka.apache.org/42/configuration/broker-configs/
- Apache Kafka 4.2 Topic Configs: https://kafka.apache.org/42/configuration/topic-configs/
- Apache Kafka 4.2 Operations — Basic Kafka Operations: https://kafka.apache.org/42/operations/basic-kafka-operations/
- Apache Kafka 4.2 Monitoring: https://kafka.apache.org/42/operations/monitoring/
- Apache Kafka 4.2 KRaft: https://kafka.apache.org/42/operations/kraft/
