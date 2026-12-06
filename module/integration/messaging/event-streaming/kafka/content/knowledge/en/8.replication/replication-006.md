# Leader election on broker failure and outage duration

In Kafka, each partition has one replica serving as **leader** and can have multiple **followers** on other brokers. Producers send data to the leader; followers replicate data from the leader. When the broker hosting a partition's leader fails, Kafka must detect that the broker is no longer active, choose an eligible replica as the new leader, update metadata, and let clients reconnect.

This process is called **leader election**. It allows a partition to keep serving when a suitable replica remains, though it does not mean every broker failure recovers instantaneously or that data can never be lost. Outage duration depends on failure detection, ISR conditions, the controller, metadata updates, networking, and client retry policies.

## 1. Leader, followers, ISR, and high watermark

A partition with a replication factor (RF) of 3 normally has three replicas on different brokers. One replica is the leader; the other two are followers. The leader handles Produce and normal read requests according to partition metadata. Followers actively fetch data from the leader to keep up with the log.

**ISR (In-Sync Replicas)** is the set of replicas currently considered synchronized with the leader per Kafka's replication criteria. The ISR normally includes the leader and followers keeping up with progress. If a follower fails to fetch or make progress within the allowed window, the leader/controller can remove it from the ISR; once the follower catches up again, it can be added back.

| Concept | Meaning |
|---|---|
| Leader replica | Replica currently accepting writes and serving the leader role for the partition |
| Follower replica | Replica copying the log from the leader |
| ISR | Replicas currently in sync per Kafka criteria |
| LEO (Log End Offset) | Next offset after the last record the replica has written to its log |
| High watermark (HW) | Boundary of records confirmed replicated per partition semantics; consumers only read up to the committed portion under HW |
| Leader epoch | Leader generation number, incremented when leadership changes to track leadership history and handle log divergence |

For example, partition `orders-2` has its leader on broker 1 and followers on broker 2 and broker 3. When all three replicas are in the ISR, records are written on the leader and replication progresses. The high watermark advances only when corresponding replication conditions are met. This ensures a replica elected from the ISR holds all previously committed data.

```mermaid
flowchart TD
    P["Producer"] --> L["Broker 1: Leader orders-2"]
    L --> F2["Broker 2: Follower"]
    L --> F3["Broker 3: Follower"]
    L -.-> HW["ISR and high watermark"]
    F2 -.-> HW
    F3 -.-> HW
```

Crucially, **RF does not equal the number of always-available replicas**. A partition with RF=3 may have only one replica in its ISR after two followers lag or fail. To understand failover capability, monitor actual ISR rather than just declared RF.

## 2. What happens when the broker hosting the leader fails?

Suppose broker 1 hosts the leader of partition `orders-2`, while broker 2 and broker 3 are followers. Broker 1 loses power or gets isolated from the cluster.

The recovery process can be described in these steps:

1. **Detect that the broker is no longer active.** The controller recognizes the broker lost connectivity or stopped responding to heartbeats/sessions.
2. **Mark the broker unavailable.** Cluster metadata is updated so replicas on the failed broker are no longer treated as active serving leaders.
3. **Select a new leader.** The controller elects an eligible replica from the partition's ISR.
4. **Increment leader epoch and update metadata.** The partition gets a new leader; brokers and clients need to receive the updated metadata.
5. **Clients refresh metadata and retry.** Producers/consumers hit errors against the old leader, fetch updated metadata, and connect to the new leader broker.
6. **Replication recovers.** When the failed broker returns, it synchronizes its log with the current leader; its replica returns to the ISR only after meeting synchronization criteria.

```mermaid
sequenceDiagram
    participant B1 as Broker 1 (old leader)
    participant C as Active Controller
    participant B2 as Broker 2 (follower)
    participant P as Producer / Consumer

    B1-xC: Lost heartbeat / connection
    C->>C: Detect broker unavailable
    C->>B2: Elect ISR replica as new leader
    B2-->>C: New leader state / epoch
    C-->>P: New metadata published
    P->>B2: Refresh metadata and retry request
    B2-->>P: Produce / Fetch resumes
    Note over B1,B2: Broker 1 returns and syncs as follower
```

Partition leader election is coordinated by the controller. This is distinct from electing the cluster's **active controller**. The active controller manages metadata and coordinates state transitions; a partition leader is the replica serving a specific partition. In KRaft, the controller quorum uses Raft to elect the controller leader, and that controller leader executes metadata changes and partition leadership transitions.

## 3. How does Kafka detect a failed broker?

Detection depends on metadata mode and Kafka version:

- **Kafka with ZooKeeper (legacy architecture):** brokers maintain a session with ZooKeeper. When the session expires or the broker is marked down, the controller processes the event and performs necessary leadership transitions.
- **Kafka with KRaft:** brokers send heartbeats to the controller under broker registration management. If the controller does not receive a heartbeat within the allowed session timeout, the broker may be marked fenced/unavailable and affected partition leaders are transitioned.

Do not confuse broker heartbeats with consumer group heartbeats. Consumers send heartbeats to the group coordinator to maintain group membership; broker heartbeats in KRaft manage broker status with the controller. The two streams have separate purposes and timeouts.

Factors affecting detection time:

- Configured heartbeat intervals and session timeouts for the cluster mode in use.
- `replica.lag.time.max.ms` affects how long a follower can stop progressing before being considered out of sync and removed from ISR; this is a replication progress timeout, not a broker failure detection timeout.
- Network conditions between brokers and controller, packet loss, or network partitions.
- CPU, GC pauses, or heavy load delaying heartbeats.
- Health of the active controller and controller quorum.
- Time taken by the controller to process broker failure events and propagate metadata updates.

Too short a timeout can create false positives during transient network or GC slowdowns, triggering unnecessary leader elections. Too long a timeout makes partitions wait longer when a broker genuinely dies. Choose based on your environment and validate with real failure testing; no single value fits every cluster.

Do not conflate two mechanisms: broker heartbeat/session timeout decides when the controller considers a broker inactive; `replica.lag.time.max.ms` decides when a lagging follower is removed from the ISR. A follower removed from the ISR may still be running and actively fetching to catch up.

## 4. Electing a new leader from the ISR

When a leader fails, Kafka prefers electing a replica in the ISR to ensure the new leader holds data committed up to the high watermark. The controller coordinates the leadership change, increments the leader epoch, and publishes metadata so brokers and clients learn the new leader.

Example before failure:

| Replica | Broker | State | Log end offset (illustrative) |
|---|---:|---|---:|
| Leader | 1 | ISR | 1200 |
| Follower | 2 | ISR | 1200 |
| Follower | 3 | ISR | 1198 |

Suppose the high watermark was 1198. Broker 1 fails. Broker 2 or broker 3 in the ISR can be elected as the new leader; the chosen replica must hold all committed data prior to the high watermark. Records past the high watermark might not yet be considered committed and may be truncated/aligned with the new leader's log during synchronization.

When leadership changes, the leader epoch increments. Epochs help brokers identify requests or log states belonging to old leadership, preventing a stale replica from continuing as a valid leader after being fenced. Followers catching up with the new leader may need to check epochs and align any divergent log tails.

If a failed broker only hosted follower replicas, partitions can continue serving reads and writes through their current leaders. However, the ISR may shrink and tolerance for further failures drops. Hence, losing a follower broker is primarily a durability/capacity event before it becomes an availability outage.

## 5. When no replicas remain in the ISR

A harder case arises when all replicas in the ISR become unavailable. For instance, with RF=3, both the leader broker and the in-sync follower fail; the remaining replica had already fallen out of ISR.

Kafka has two ways to handle this depending on `unclean.leader.election.enable`:

| Configuration | Behavior | Trade-off |
|---|---|---|
| `false` | Do not elect an out-of-ISR replica as leader; the partition can stay offline until an ISR replica returns | Better protection for committed data, but longer outage duration |
| `true` | Can elect an out-of-ISR replica when no ISR replica is available | Higher chance of restoring service faster, but previously acknowledged records may be lost |

**Unclean leader election** is electing a replica outside the ISR as leader. That replica may be missing records that existed on the old leader. When it becomes leader and other replicas sync to the new log, data absent on the chosen replica can be permanently lost.

Example:

- Broker 1 is leader, broker 2 is an in-sync follower, broker 3 was removed from the ISR due to lag.
- Broker 1 and broker 2 both lose connectivity.
- If unclean election is disabled, the partition waits for an ISR replica to return.
- If unclean election is enabled, broker 3 can be elected even though its log is missing some records.

For orders, payments, or ledger data, losing acknowledged records is usually worse than a temporary outage. Production clusters therefore commonly prefer `unclean.leader.election.enable=false`, paired with appropriate replication factor, rack awareness, ISR monitoring, and backup/reconciliation. Only consider unclean election when availability strictly outweighs durability and the business accepts potential data loss.

## 6. `acks`, `min.insync.replicas`, and replication factor

Leader election is safe only when the replication policy is properly designed before a broker fails. Three configurations must be evaluated together:

- **Replication factor (RF):** number of replicas allocated per partition. RF=3 typically allows a cluster to survive one broker failure while keeping two copies, provided replicas sit on independent brokers/racks.
- **`min.insync.replicas`:** minimum number of replicas required in the ISR for the broker to accept Produce requests with `acks=all`.
- **Producer `acks`:** confirmation level the producer requires before considering a send successful.

Example configuring a topic with RF=3, `min.insync.replicas=2`, and producer `acks=all`:

```java
// Producer configuration
props.put(ProducerConfig.ACKS_CONFIG, "all");
props.put(ProducerConfig.ENABLE_IDEMPOTENCE_CONFIG, "true");
```

```java
// Topic configuration when creating via Admin API
Map<String, String> configs = Map.of(
        TopicConfig.MIN_IN_SYNC_REPLICAS_CONFIG, "2",
        TopicConfig.UNCLEAN_LEADER_ELECTION_ENABLE_CONFIG, "false");

NewTopic orders = new NewTopic("orders", 12, (short) 3)
        .configs(configs);
```

With three replicas and `min.insync.replicas=2`, if one follower dies and two replicas remain in the ISR, `acks=all` producers can continue writing as long as both replicas satisfy confirmation rules. If only one replica remains in the ISR, the broker rejects writes with errors such as `NOT_ENOUGH_REPLICAS` rather than confirming a record below the minimum policy. If the ISR shrinks mid-flight, producers may also receive errors indicating insufficient replicas after append.

Comparing options:

| Producer setting | Confirmation behavior | Risks/limitations |
|---|---|---|
| `acks=0` | Does not wait for broker acknowledgement | Producer cannot be sure whether records were written |
| `acks=1` | Waits for leader append | If the leader fails before followers copy, unreplicated records can be lost on new leader election |
| `acks=all` | Waits for replicas currently in the ISR per replication conditions | Requires ISR to meet `min.insync.replicas`; requests may fail when replicas are missing |

`acks=all` does not mean waiting for every replica ever configured in RF if some replicas have been removed from the ISR. `min.insync.replicas` enforces the minimum ISR size for writes. To achieve desired durability, combine both and monitor the ISR.

Replication factor should also match broker and rack counts. RF=3 on three brokers in the same rack does not protect well against a rack-wide failure. Use rack awareness so Kafka spreads replicas across different racks when the cluster is configured with rack metadata.

## 7. Controlled shutdown and preferred leader election

### Controlled shutdown

When broker maintenance is needed, perform a controlled shutdown so Kafka has a chance to transfer leadership to other brokers before the process stops. This reduces the number of partitions undergoing sudden failover and avoids triggering numerous simultaneous leader errors.

A typical maintenance workflow:

1. Check ISR and replica health on the broker about to stop.
2. Confirm the cluster has enough remaining brokers and racks to preserve replication factor and `min.insync.replicas`.
3. Use graceful/controlled shutdown appropriate for your cluster operations and Kafka version.
4. Wait until leadership transfers off and no partitions remain led by the stopping broker.
5. Perform maintenance, restart the broker, and wait for replicas to catch up into the ISR.
6. Verify under-replicated partitions and leader distribution before moving on to maintain another broker.

Do not stop multiple brokers simultaneously if doing so breaks replication quorum for partitions. Avoid force-killing processes when normal shutdown is possible; automatic leader election still remains essential for power outages or process crashes.

### Preferred leader election

The first replica in a partition's replica assignment list is typically the **preferred replica**. After failover, leadership may shift to another follower. Once the original broker returns and its replica catches up, Kafka can move leadership back to the preferred replica via automatic leader rebalancing or a manual preferred election.

Preferred leader election aims to balance leadership per replica assignment; it is not the initial response to a broker failure. Moving leadership back to the preferred replica should consider load, ISR, and timing to avoid unnecessary churn.

Example command requesting preferred election for one partition:

```bash
kafka-leader-election.sh \
  --bootstrap-server broker-1:9092 \
  --election-type preferred \
  --topic orders \
  --partition 2
```

Exact syntax and options may vary across Kafka versions. Before running it, inspect replica assignment, ISR, and broker health; preferred election cannot make a partition healthy if the target replica is not ready.

## 8. What components make up outage duration?

There is no single fixed number for leader election outage duration. It can be approximated as:

\[
T_{outage} \approx T_{detect} + T_{elect} + T_{metadata} + T_{client}
\]

Where:

| Component | Determining factors |
|---|---|
| `T_detect` | Heartbeat/session timeout, network delay, GC pauses, and controller load |
| `T_elect` | Number of partitions needing leader changes, ISR availability, and controller processing time |
| `T_metadata` | Metadata updates published and propagated to brokers/clients |
| `T_client` | Client error detection, metadata refresh, backoff, retry, and reconnect |

This is an analytical model rather than an exact additive formula. Some steps happen in parallel; different clients may recover at different times. Producers can keep sending to healthy partitions while a single partition is electing a new leader.

Factors that commonly lengthen outages:

- Broker failure detection timeouts set too high, or ambiguous network partitions.
- Overloaded active controller or KRaft controller quorum lacking majority.
- No available ISR replicas with unclean election disabled.
- Slow metadata propagation or clients connecting to misconfigured `advertised.listeners`.
- Poorly tuned producer retry/backoff/timeout settings; applications using an overall timeout shorter than failover duration.
- Many partitions losing their leader at once, forcing the controller and clients to process bulk changes concurrently.

Distinguish two states:

- **Partition unavailable:** no valid leader exists, so Produce/Fetch cannot proceed normally.
- **Partition available yet degraded:** a new leader is active, yet ISR is smaller than RF, lowering tolerance for another failure and potentially rejecting writes if ISR falls below `min.insync.replicas`.

A broker may be restored while partitions are still not fully healthy because followers need time to catch up. Therefore, measuring leader election duration and measuring full ISR recovery time are two different metrics.

## 9. Client handling of leader errors and retries

Kafka producer and consumer clients include metadata refresh and retry mechanisms for many transient errors. When an old broker is no longer the leader, clients may receive errors such as:

- `NOT_LEADER_OR_FOLLOWER`: request sent to a broker that no longer holds the appropriate leader/follower role.
- `LEADER_NOT_AVAILABLE`: partition temporarily has no published leader.
- `NOT_ENOUGH_REPLICAS`: ISR does not meet the minimum threshold for Produce.
- `NOT_ENOUGH_REPLICAS_AFTER_APPEND`: replication condition is no longer satisfied after append occurred.
- `REQUEST_TIMED_OUT`: request did not complete within the client's wait time.

Kafka clients can automatically refresh metadata and retry errors classified as retriable. Applications should configure timeouts long enough for expected failover and avoid stacked infinite retries across multiple layers.

Java producer example:

```java
props.put(ProducerConfig.ACKS_CONFIG, "all");
props.put(ProducerConfig.ENABLE_IDEMPOTENCE_CONFIG, "true");
props.put(ProducerConfig.RETRIES_CONFIG, Integer.MAX_VALUE);
props.put(ProducerConfig.REQUEST_TIMEOUT_MS_CONFIG, 30_000);
props.put(ProducerConfig.DELIVERY_TIMEOUT_MS_CONFIG, 120_000);
props.put(ProducerConfig.RETRY_BACKOFF_MS_CONFIG, 200);
```

These values only illustrate setting a retry wait window. `delivery.timeout.ms` bounds total time the producer tries to deliver a record, including batching and retries; if failover lasts longer, sending can still fail. Choose values based on SLA and client version. When idempotence is enabled, keep retry and in-flight settings compatible with ordering requirements; modern Kafka clients automatically enforce certain configuration constraints when idempotence is on.

For consumers, when leadership changes, the client can refresh metadata and resume fetching from committed offsets or current position per consumer semantics. Partition leader election does not automatically trigger a consumer group rebalance; rebalances occur primarily when group membership or assignments change. If an application processes a record before committing its offset, the record may be reprocessed after a failure; keep side effects idempotent.

## 10. Monitoring leader election and replication health

Common metrics for detecting failover and replication degradation:

| Metric | Meaning |
|---|---|
| `OfflinePartitionsCount` | Number of partitions currently lacking an available leader |
| `UnderReplicatedPartitions` | Number of partitions with replicas behind in replication |
| `UnderMinIsrPartitionCount` | Number of partitions with ISR below `min.insync.replicas` (when exposed by version/exporter) |
| `IsrShrinksPerSec` | Rate at which replicas are removed from ISR |
| `IsrExpandsPerSec` | Rate at which replicas are added back to ISR |
| `LeaderElectionRateAndTimeMs` | Frequency and duration of leader elections |
| `UncleanLeaderElectionsPerSec` | Count of unclean elections; trigger critical alerts if this increases |

Metric group names and exposure vary by Kafka version and exporter. Verify actual JMX metrics in your cluster before configuring alerts.

Common diagnostic commands:

```bash
# Inspect topic leader, replicas, and ISR
kafka-topics.sh --bootstrap-server broker-1:9092 \
  --describe --topic orders

# Inspect controller quorum status in KRaft
kafka-metadata-quorum.sh --bootstrap-server broker-1:9092 describe --status
```

When investigating a partition, correlate leader, replicas, ISR, offline partitions, broker logs, and controller logs along the same timeline. If the ISR shrinks repeatedly, check disk latency, inter-broker network, GC pauses, replication fetch lag, and partition distribution before merely increasing timeouts.

## 11. Runbook when a leader broker fails

When a broker-down or offline-partition alert fires, follow this sequence:

1. **Determine scope:** which broker failed, which partitions lost leaders, and how many `OfflinePartitionsCount` and `UnderReplicatedPartitions` exist.
2. **Check the controller:** identify the active controller and KRaft controller quorum state; if quorum is lost, stabilize the control plane first.
3. **Check ISR:** for each affected partition, identify which ISR replicas remain active.
4. **Verify election policy:** check `unclean.leader.election.enable`; do not enable unclean election arbitrarily to bring partitions online.
5. **Track new leaders:** confirm leaders, epochs, and metadata updated and clients can refresh metadata.
6. **Check producers/consumers:** monitor retriable errors, timeouts, retry rates, consumer lag, and duplicate side-effect processing.
7. **Recover the broker:** fix hardware/network/process issues, start the broker, and wait for replicas to catch up into the ISR.
8. **Confirm cluster health:** verify ISR recovery, under-replicated/offline partitions back to desired levels, and balanced leader distribution.
9. **Reconcile data:** if unclean election or weak acknowledgement occurred, reconcile business data against authoritative sources to spot lost records or state drift.

Do not delete log directories or alter replica assignments during investigation without clearly understanding the consequences. Deleting logs can destroy the last remaining copy of a partition's data and turn a recoverable outage into permanent data loss.

## 12. Common misconceptions

- **"RF=3 means three replicas are always available."** RF is the number of allocated replicas; actual ISR can be smaller.
- **"When a leader fails, any follower can safely take over as leader."** Kafka prefers ISR; out-of-ISR replicas may lack committed records.
- **"`acks=all` always waits for every replica declared in RF."** It waits for replicas in the ISR per configured rules; `min.insync.replicas` sets the minimum threshold.
- **"Leader election and controller election are the same thing."** The controller leader coordinates metadata; a partition leader serves a partition.
- **"Once a broker returns, partitions immediately have full replication."** Replicas must catch up before rejoining the ISR.
- **"Unclean election only slightly reduces durability."** It can lose acknowledged records and cause log truncation on other replicas.
- **"Consumer groups always rebalance when a partition leader changes."** A leader change does not automatically change consumer group assignments.
- **"Election time equals application outage duration."** Client metadata refresh, retries, timeouts, and reprocessing also affect observed recovery time.

## 13. Design and operations checklist

- [ ] RF is large enough and replicas are distributed across independent brokers/racks.
- [ ] `min.insync.replicas` and producer `acks=all` align with target durability.
- [ ] `unclean.leader.election.enable` is set per durability/availability priority with clear change approval ownership.
- [ ] ISR shrink/expand, offline partitions, under-replicated partitions, and unclean elections are monitored.
- [ ] Heartbeat/session timeouts fit network latency, GC, and controller load.
- [ ] `replica.lag.time.max.ms` matches actual replication latency and write throughput.
- [ ] KRaft controller quorum is monitored independently from the broker data plane.
- [ ] Producer timeouts/retries cover expected failover duration; consumers process idempotently and commit offsets at the right point.
- [ ] Procedures exist for controlled shutdown, rolling maintenance, and preferred leader election.
- [ ] Runbooks exist for broker recovery, ISR/metadata checks, and data reconciliation.
- [ ] Broker crashes, network partitions, and rack losses have been drilled in test environments.

Leader election enables Kafka to continue serving partitions after broker failures whenever eligible replicas remain. Safe recovery relies on ISR, high watermark, leader epoch, replication factor, `acks`, `min.insync.replicas`, and the controller. To minimize outage duration without losing data, design replication properly upfront, monitor ISR health, and rehearse both broker and controller failure scenarios.
