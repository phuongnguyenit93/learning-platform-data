# Under-Replicated Partitions, Offline Partitions, and ISR Fluctuations

Kafka stores each partition across multiple brokers for fault tolerance. A partition may still accept reads and writes while having lost part of its redundant replicas; it can also enter a state with no leader, disrupting all requests to that partition. To operate a cluster safely, you must monitor replica health, ISR, and leader state rather than checking only whether broker processes are alive.

Three key signals are under-replicated partitions (URP), offline partitions, and ISR shrinks/expands. URP indicates one or more replicas have not kept up with the ISR; offline partition indicates a partition has no available leader; continuous ISR fluctuation shows unstable replicas or cluster instability. They carry different severity levels and require different recovery runbooks.

## 1. Replication in Kafka

A topic is divided into partitions. Each partition has one replica on a designated broker acting as the leader and remaining replicas acting as followers.

- **Leader replica:** receives produce requests and serves consumer fetches.
- **Follower replica:** fetches data from the leader and maintains a copy of the log.
- **Replica assignment:** list of brokers storing copies of the partition.
- **Replication factor (RF):** number of replicas assigned to each partition.
- **ISR (In-Sync Replicas):** set of replicas considered synchronized with the leader according to Kafka's criteria.
- **Leader epoch:** leader generation number used during leader coordination and to protect log consistency.

Example partition with RF=3:

~~~mermaid
flowchart LR
    P[orders-0] --> L[Broker 1: Leader]
    P --> F1[Broker 2: Follower]
    P --> F2[Broker 3: Follower]
    L -->|Fetch replication| F1
    L -->|Fetch replication| F2
~~~

When all three replicas are in the ISR, the partition has three copies eligible to participate in durability decisions according to producer configuration. If a follower falls behind or stops meeting synchronization criteria, the leader may remove that replica from the ISR.

RF is the number of assigned replicas; ISR is the subset of replicas currently in sync. These two numbers are not necessarily equal.

## 2. ISR and How Followers Catch Up with the Leader

Followers continuously fetch data from the leader. Once a follower catches up with the log and continues meeting broker health criteria, it can be added to the ISR. When a follower slows down or fails to send fetches within the allowed window, the leader can remove it from the ISR.

Kafka uses the broker setting `replica.lag.time.max.ms` to define how long a follower can go without making replication progress before being considered out of sync. This is not a message-count lag limit like the legacy mechanism removed in modern Kafka versions.

Example:

| Replica | Broker | Role | State |
|---|---|---|---|
| Replica 0 | broker-1 | Leader | ISR |
| Replica 1 | broker-2 | Follower | ISR |
| Replica 2 | broker-3 | Follower | Out of ISR |

In this example, RF=3, but the ISR contains only 2 replicas. The partition still has a leader, though its tolerance for an additional broker failure is reduced.

### ISR Does Not Mean Identical Offsets at Every Millisecond

A follower can be actively fetching data with a slight lag and still remain in the ISR. ISR is the set of replicas Kafka considers sufficiently synchronized by protocol and time criteria; it does not mean every replica's log end offset is identical at every single millisecond.

Kafka uses the high watermark to determine the portion of the log replicated sufficiently for consumers to read according to isolation semantics. With idempotent/transactional producers, there are also last stable offsets and transaction markers. Do not infer ISR membership from a single log end offset reading.

## 3. Under-Replicated Partitions (URP)

A partition is under-replicated when the number of replicas currently in the ISR is smaller than the number of replicas assigned to the partition.

~~~text
Replication factor = 3
Assigned replicas = [broker-1, broker-2, broker-3]
ISR              = [broker-1, broker-2]

URP = true
Leader is still active on broker-1
~~~

URP usually does not mean the partition has stopped serving requests. The leader can still accept requests and consumers can still read data committed up to the high watermark. However, the partition has lost a synchronized replica and has less fault-tolerance headroom.

### Impact of URP

- Reduced data redundancy: fewer copies in the ISR than the replication factor.
- If another broker/replica in the ISR fails, the partition can fall below min ISR.
- Producers using `acks=all` may receive errors if ISR drops below `min.insync.replicas`.
- Follower lag can increase recovery time and replication latency.
- Prolonged URP can signal broker, disk, or network issues.

Brief URP right after a broker restart or reassignment can be normal recovery behavior. Prolonged URP, URP spreading across multiple topics, or URP concentrated on a single broker needs investigation.

## 4. Offline Partitions

An offline partition is a partition with no available leader. In `kafka-topics --describe` output, the leader is typically shown as `-1`.

Example:

~~~text
Topic: payments.events
Partition: 2
Leader: -1
Replicas: 1,2,3
Isr: 2,3
~~~

The example above shows brokers assigned as replicas, yet the controller currently has no leader serving the partition. The ISR may still contain replicas, but leader election may be waiting for a broker/controller to recover or face other constraints. If the ISR is empty and unclean leader election is disabled, the partition cannot elect a replica outside the ISR while preserving durability guarantees.

Offline partitions are more severe than URP:

| State | Has Leader? | Partition Read/Write | Primary Risk |
|---|---|---|---|
| Healthy | Yes | Normal | Sufficient redundancy per ISR |
| URP | Yes | Usually still serving | Reduced redundancy |
| ISR below min ISR | Yes | `acks=all` writes may be rejected; reads can still work | Insufficient replicas for write durability policy |
| Offline partition | No | Cannot serve normally | Loss of partition availability |

Offline partitions can cause partial application failures if only some partitions are affected, or complete topic unavailability if all partitions are offline.

## 5. Under-Min-ISR vs. URP

URP compares ISR against the replication factor. Under-min-ISR compares ISR against the topic/broker `min.insync.replicas` threshold.

Example with RF=3 and `min.insync.replicas=2`:

| ISR Size | URP? | Under Min ISR? | Writing with `acks=all` |
|---:|---|---|---|
| 3 | No | No | Can succeed |
| 2 | Yes | No | Can succeed |
| 1 | Yes | Yes | Rejected |
| 0 | Yes and no available leader | Yes | Cannot write |

A partition can be URP while still satisfying min ISR. This is a degraded state where `acks=all` producers can still write successfully.

Conversely, when ISR falls below min ISR, Kafka rejects `acks=all` produce requests to uphold the durability policy. Consumers can still read committed data; producers may receive `NotEnoughReplicas` or `NotEnoughReplicasAfterAppend` depending on timing and version.

## 6. Relationship Between RF, `acks=all`, and `min.insync.replicas`

These three settings work together to determine durability guarantees:

- RF defines the number of assigned copies.
- `acks=all` requires the broker to wait for acknowledgment from replicas currently in the ISR per producer request semantics.
- `min.insync.replicas` sets the minimum ISR threshold to accept writes with `acks=all`.

Common configuration example for data requiring durability:

~~~properties
# Broker or topic-level configuration
default.replication.factor=3
min.insync.replicas=2

# Producer
acks=all
enable.idempotence=true
~~~

With RF=3 and min ISR=2, the cluster can tolerate one replica leaving the ISR while `acks=all` producers continue writing. If ISR drops to 1, producers are rejected rather than accepting writes with lower redundancy than policy allows.

`min.insync.replicas` does not force Kafka to keep the ISR full. It is a write-time check for `acks=all`. ISR can still shrink due to broker failures; producers are where policy write rejections surface.

### `acks=all` Does Not Mean Every Assigned Replica Acknowledges

`acks=all` waits for the entire ISR at the time of produce handling, not replicas already removed from the ISR. If RF=3 but ISR=2 and min ISR=2, produces can still succeed once the two replicas in the ISR acknowledge.

Therefore, monitor URP and under-min-ISR separately. Watching only producer errors can miss the phase where the cluster has already lost redundancy yet continues accepting writes.

## 7. Unclean Leader Election and Data Loss Risk

If every replica in the ISR is unavailable, Kafka can be configured to elect an out-of-ISR replica as leader via unclean leader election. An out-of-ISR replica may be missing some data previously acknowledged by the old leader.

~~~properties
unclean.leader.election.enable=false
~~~

When unclean election is disabled, Kafka prioritizes durability: a partition may remain offline until an ISR replica returns. When enabled, Kafka can prioritize availability by electing an out-of-ISR replica, but previously acknowledged data may be lost.

Do not enable unclean election as the default fix for offline partitions. Before changing it:

1. Identify which brokers still hold replica data.
2. Check the last known ISR and log/leader epochs.
3. Assess the topic's tolerance for data loss.
4. Consider recovering the original broker/disk first.
5. Perform an out-of-ISR election only under an approved incident procedure with full understanding of consequences.

For financial data, orders, or non-reproducible events, durability usually outweighs bringing the partition online at any cost.

## 8. ISR Shrink and ISR Expand

ISR shrink happens when a replica is removed from the ISR. ISR expand happens when a replica catches up and is added back.

A single shrink during a broker restart can be normal. However, repeated shrink/expand cycles over a short period indicate replicas oscillating near the synchronization threshold.

~~~mermaid
stateDiagram-v2
    [*] --> InSync
    InSync --> OutOfSync: Follower lag / fetch timeout
    OutOfSync --> CatchingUp: Broker or network recovers
    CatchingUp --> InSync: Replica catches up with leader
    CatchingUp --> OutOfSync: Falls behind again
~~~

### Causes of ISR Shrink

- Follower broker restarts, crashes, or misses heartbeats/fetches.
- Network packet loss, high latency, or connection resets between leader and follower.
- Slow disk, filesystem errors, or growing I/O queues.
- CPU saturation, GC pauses, or congested request handlers.
- Follower fetcher unable to keep up with leader write rate.
- Broker being throttled or running partition reassignment.
- Leader under heavy load, preventing followers from fetching fast enough.
- Broker loses connection to controller or cluster experiences metadata/control-plane instability.

### Causes of ISR Expand

- Follower broker restarts and catches up with the log.
- Network or disk has recovered.
- Reassignment/recovery completes.
- Follower fetcher clears its backlog.

ISR expand is a positive signal when following recovery. If expand-then-shrink repeats, find the root cause rather than merely increasing timeouts.

## 9. Replica Lag and `replica.lag.time.max.ms`

`replica.lag.time.max.ms` is a key broker configuration governing when a follower is removed from the ISR for failing to make fetch progress within the allowed time.

Example:

~~~properties
replica.lag.time.max.ms=30000
~~~

This value is illustrative only. Do not increase the timeout immediately upon seeing URP. Too small a timeout can eject replicas on brief jitter; too large a timeout keeps lagging replicas inside the ISR longer, delaying detection of degraded replicas.

Before changing it, measure:

- Follower fetch latency and fetch rate.
- Network RTT, packet loss, and retransmissions.
- Disk read/write latency on followers.
- CPU utilization and GC pauses.
- Replication throughput versus produce throughput.
- Broker restart/rebalance duration.

Fetch configs like `replica.fetch.max.bytes`, `replica.fetch.response.max.bytes`, and replica fetcher thread counts can affect throughput, but tune them only after locating the bottleneck. Increasing buffers cannot fix a failing disk or a lossy network.

## 10. Key Metrics for Replication Health

Kafka brokers provide JMX metrics to observe replica and partition state. Exact ObjectNames and export formats may depend on Kafka version and monitoring agent; verify on running brokers.

| Common Metric | Meaning | Alert When |
|---|---|---|
| `UnderReplicatedPartitions` | Partitions on the broker with ISR smaller than replica assignment | Rising or non-zero persistently |
| `OfflinePartitionsCount` | Offline partitions observed by the controller | Greater than 0 |
| `UnderMinIsrPartitionCount` | Partitions with ISR below min ISR | Greater than 0 |
| `IsrShrinksPerSec` | Rate of ISR shrinks | Spiking or staying elevated |
| `IsrExpandsPerSec` | Rate of ISR expands | High churn alongside shrinks |
| `PartitionCount` | Partitions on the broker | Abnormally skewed distribution |
| `LeaderCount` | Leader partitions on the broker | Imbalanced or sudden shift |
| `ActiveControllerCount` | Active broker/controller indicator | Not exactly one active controller in the applicable controller/broker model |

Metrics are commonly observed via JMX ObjectNames such as:

~~~text
kafka.server:type=ReplicaManager,name=UnderReplicatedPartitions
kafka.server:type=ReplicaManager,name=IsrShrinksPerSec
kafka.server:type=ReplicaManager,name=IsrExpandsPerSec
kafka.controller:type=KafkaController,name=OfflinePartitionsCount
~~~

Metric names and scopes can change across releases. Some metrics are per-broker gauges; when aggregating cluster-wide, do not arbitrarily sum duplicate gauges or metrics reporting the same partitions across multiple brokers. Check exporter mappings and clearly define whether dashboards show `max`, `sum`, or broker-local values.

### Also Measure Underlying Causes

URP is a symptom. Pair it with:

- `RequestHandlerAvgIdlePercent` and `NetworkProcessorAvgIdlePercent`.
- `RequestQueueSize` and response queues.
- Disk latency, utilization, IOPS, and free space.
- Network throughput, retransmits, and connection errors.
- JVM GC pauses, heap pressure, and thread counts.
- Replica fetcher metrics and replication byte rate.
- Broker restarts, log directory failures, and controller events.

Do not conclude network or disk is the root cause from a standalone URP metric alone.

## 11. Severity-Based Alerting

An alert policy should distinguish availability loss from redundancy reduction:

| Severity | Example Condition | Action |
|---|---|---|
| Critical | `OfflinePartitionsCount > 0` | On-call responds immediately; identify topic/partition and leader |
| Critical | ISR below min ISR persistently; producers get `NotEnoughReplicas` | Check replica availability and write impact |
| Warning | `URP > 0` continuously across multiple scrapes | Investigate lagging broker/follower |
| Warning | ISR shrink rate spikes | Check network, disk, CPU, and restarts |
| Info | ISR expand after recovery | Monitor until URP reaches 0 |
| Warning | URP concentrated on one broker/rack | Investigate that broker or rack/network domain |

Time thresholds should reflect SLOs and scrape intervals. Offline partitions should alert almost immediately; URP may have a short grace period to avoid alert noise during planned rolling restarts or reassignments.

Alerts should include topic, partition, leader broker, replica list, ISR list, broker/rack, and start time. If the metric is only a cluster-wide gauge, dashboards must enable drill-down via topic describe or partition-labeled exporters.

## 12. Quick Checks with Kafka CLI

Describe a topic and its replica state:

~~~bash
kafka-topics.sh \
  --bootstrap-server kafka-1:9092 \
  --describe \
  --topic orders.events
~~~

Example output:

~~~text
Topic: orders.events
Partition: 0  Leader: 1  Replicas: 1,2,3  Isr: 1,2,3
Partition: 1  Leader: 2  Replicas: 2,3,1  Isr: 2,3
Partition: 2  Leader: 3  Replicas: 3,1,2  Isr: 3,1
~~~

Partitions 1 and 2 are URP because their ISR has two brokers while RF=3. They still have leaders. If leader shows `-1`, the partition is offline.

Check topic configuration:

~~~bash
kafka-configs.sh \
  --bootstrap-server kafka-1:9092 \
  --entity-type topics \
  --entity-name orders.events \
  --describe \
  --all
~~~

Verify whether `min.insync.replicas` is set at the broker default or overridden at the topic level. Do not read only `server.properties`, as topic-level configs can override defaults.

### Checking Brokers and Log Directories

Combine topic describe with broker logs, broker health endpoints/metrics, and disk status. Determine:

- Are brokers hosting replicas online?
- Are any log directories failing or offline?
- Are replica fetchers running?
- Did a broker just restart or undergo a rolling update?
- Are leader/followers placed in the same rack or failure domain?

## 13. Distinguishing Data-Plane Replication and KRaft Metadata Quorum

In KRaft, the controller quorum uses Raft to replicate cluster metadata. This is separate from ISR replication of data partitions.

| Data Partition Replication | KRaft Metadata Quorum |
|---|---|
| Replicates topic partition record logs | Replicates cluster metadata log |
| Leader is the partition leader | Leader is the active controller in the quorum |
| Followers tracked via ISR | Voters/observers tracked via Raft quorum |
| URP reflects data replicas missing from ISR | Quorum lag/leader state reflects metadata replication |
| Offline partition leaves one data partition leaderless | Quorum loss can block the cluster from committing metadata changes |

A cluster can have data partition URPs while the metadata quorum remains healthy. Conversely, metadata quorum problems can disrupt leader/partition management and cluster configuration even while some data partitions continue serving.

Do not use metadata quorum describe commands in place of topic describe when investigating URPs. Monitor both planes.

## 14. URP Causes by Failure Domain

### Broker or JVM

- Process crashes, OOM, or repeated restarts.
- Prolonged GC pauses delaying fetch requests.
- CPU throttling or thread pool saturation.
- File descriptor or connection limits.

### Disk and Filesystem

- High disk latency slowing follower appends.
- Full disk, offline log directory, or filesystem errors.
- IOPS contention with other workloads.
- Rebuilds/recovery generating heavy I/O.

### Network

- Packet loss, retransmissions, or latency increases.
- Network interface saturation.
- Firewall/connection timeouts or routing errors.
- Insufficient cross-rack bandwidth.

### Cluster Workload

- Sudden produce throughput spikes.
- Certain partitions having hot leaders.
- Reassignment running concurrently with peak traffic.
- Replication throttling set too low or unbalanced.
- Brokers hosting too many replicas/partitions for their capacity.

Classify by scope: one partition, one broker, one rack, or the entire cluster. If multiple partitions with followers on the same broker shrink together, the root cause likely lies on that broker rather than individual topics.

## 15. Recovery from URP

The goal is to return replicas to the ISR without further reducing durability.

Procedure:

1. Identify URP partitions and the brokers holding replicas missing from the ISR.
2. Check broker processes, log directories, disks, and network.
3. Determine whether follower lag is caused by throughput or an inactive broker.
4. Recover the failing broker or dependency.
5. Watch follower fetches and ISR expansion.
6. Verify ISR via topic describe and metrics.
7. Wait for URP to return to 0 and check producer error rates.
8. Verify no other partitions start becoming URP due to recovery load.

Do not restart all brokers simultaneously when only one follower is slow. Do not delete log directories or replica data to force a follower to start fresh unless you have an exact recovery plan; wrong actions can destroy the best remaining copy.

### If Followers Catch Up Slowly

- Reduce load or move batch workloads causing I/O contention.
- Verify network throughput and packet loss.
- Check replica fetcher errors.
- Adjust replication throttling if a reassignment is active.
- Evaluate capacity or partition placement.
- Adjust `replica.lag.time.max.ms` only after measuring root causes and evaluating trade-offs.

## 16. Recovery from Offline Partitions

Offline partitions must be treated as both availability and durability incidents.

1. Identify the offline partition, assigned replicas, last ISR, and leader epoch from available logs/metadata.
2. Check which broker holds a replica from the last ISR.
3. Prioritize bringing back the broker/disk holding an ISR replica.
4. Check controller/quorum and broker registration if brokers have started but partitions still lack leaders.
5. Inspect controller logs and broker logs for election failures or log directory errors.
6. Once brokers recover, verify the leader is elected from the ISR and the partition is online.
7. If no ISR replica remains recoverable, stop and evaluate backups/out-of-ISR replicas alongside data-loss tolerance.

Do not enable unclean leader election or delete replica data just to make another leader appear. If forced to elect an out-of-ISR replica, get incident owner approval, document at-risk data, and prepare reconciliation from business sources.

## 17. Partition Reassignment and Throttling

Reassignment moves replicas from one broker to another. It is commonly used to:

- Replace failed brokers.
- Balance partition/leader counts.
- Balance disk usage.
- Change rack placement.
- Increase or decrease replication factor per plan.

Basic workflow using `kafka-reassign-partitions`:

~~~bash
# Check reassignment status
kafka-reassign-partitions.sh \
  --bootstrap-server kafka-1:9092 \
  --reassignment-json-file reassignment.json \
  --verify
~~~

While reassignment runs, monitor replication throughput and URP. Throttling can prevent saturating broker network/disk, but throttling too low prolongs URP; leaving it unthrottled can impact production traffic.

Execute reassignment:

~~~bash
kafka-reassign-partitions.sh \
  --bootstrap-server kafka-1:9092 \
  --reassignment-json-file reassignment.json \
  --execute
~~~

This is syntax illustration only; the reassignment JSON must be generated and reviewed per plan. Do not construct JSON manually from abbreviated output. After verification completes, check RF, replica placement, ISR, and leader balance.

### Rack Awareness

If `broker.rack` is configured properly, Kafka can distribute replicas across different racks/failure domains. RF=3 across three brokers in the same rack offers no protection when that rack loses power or network.

Verify rack placement during topic creation and reassignment. Changing `broker.rack` affects future assignments/reassignments; it does not automatically move existing replicas.

## 18. Impact on Producers and Consumers

### Producers

Producers with `acks=all` can encounter `NotEnoughReplicas` or `NotEnoughReplicasAfterAppend` when ISR falls below `min.insync.replicas` or changes mid-request. Producers must retry per policy and distinguish transient errors from configuration/durability errors.

Do not switch `acks` from `all` to `1` just to silence errors without approved durability changes. `acks=1` can acknowledge after the leader writes locally, before followers replicate; a leader crash can lose acknowledged records.

### Consumers

URP does not necessarily halt consumers immediately. Consumers typically read from the leader and data is served up to the high watermark/isolation level. Offline partitions prevent consumers from fetching those partitions until a leader is elected.

Consumer lag can grow while leaders are unavailable or brokers are overloaded. Upon recovery, lag may drain slowly if processing throughput is insufficient or reassignment consumes resources.

### Transactions

Transactional producers and `read_committed` consumers add transaction boundaries and the last stable offset. URP/leader elections can affect transaction commit ability and consumer progress. When investigating, check producer transaction errors, coordinator health, and partition replication; do not blame every transaction error on ISR.

## 19. Example Dashboard and Alert Logic

A replication health dashboard should include:

| Panel | Observation Dimensions |
|---|---|
| URP count | Cluster, broker, topic |
| Offline partition count | Cluster and topic |
| Under-min-ISR count | Cluster and topic |
| ISR shrink/expand rate | Over time and by broker |
| Replica fetch latency/bytes | Leader/follower brokers |
| Broker disk latency/free space | By log directory |
| Network throughput/errors | By interface/rack |
| Producer `NotEnoughReplicas` | By client/topic |
| Consumer lag | By group/topic/partition |
| Reassignment progress | By partition/broker |

Descriptive example alert logic:

~~~text
CRITICAL: offline_partition_count > 0
WARNING: under_replicated_partitions > 0 for 5m
CRITICAL: under_min_isr_partition_count > 0 for 1m
WARNING: isr_shrinks_per_sec elevated for 3m
WARNING: producer_not_enough_replicas rate > baseline
~~~

These are pseudo-rules, not directly runnable PromQL. Metric names and labels depend on JMX exporter/Prometheus recording rules. When writing actual rules, verify exported metrics and avoid double-counting broker-local gauges.

## 20. Lab Exercise: Creating and Recovering URP

Set up a three-broker lab cluster and a topic with RF=3:

1. Create topic `orders.events` with three partitions and replication factor 3.
2. Use `kafka-topics --describe` to verify leader, replicas, and ISR include all three brokers.
3. Stop one follower broker in the lab environment.
4. Observe ISR shrink and URP increase in JMX/dashboards.
5. Verify an `acks=all` producer with `min.insync.replicas=2` can still write when ISR has two replicas.
6. Stop another broker so ISR drops to one; observe producers failing with `NotEnoughReplicas` when min ISR is two.
7. Start the follower broker and observe ISR expand after catching up.
8. Monitor disk/network/replica fetch metrics during catch-up.
9. Create a controlled offline partition scenario and observe `leader=-1`.
10. Recover the broker from the last ISR; verify a leader is elected and the partition comes online.
11. Run a reassignment in the lab, observing throttling and URP during copying.
12. Compare data partition state with KRaft metadata quorum state.

Perform broker shutdowns and fault injection only on a lab cluster. Never stop brokers or alter unclean leader election on production to reproduce this exercise.

## 21. Operational Checklist

- Monitor URP, offline partitions, and under-min-ISR separately.
- Monitor ISR shrink/expand rate and URP duration.
- Set RF aligned with failure domains and rack awareness.
- Choose `min.insync.replicas` per durability requirements.
- Use `acks=all` when ISR-based broker acknowledgment is required.
- Keep `unclean.leader.election.enable=false` when prioritizing durability and change only via incident decision.
- Monitor replica fetch, disk, network, CPU, GC, and broker restarts.
- Check topic-level overrides of `min.insync.replicas`.
- Maintain runbooks for follower recovery and offline partition recovery.
- Never delete replica data or enable unclean election arbitrarily.
- Monitor reassignments/throttling and verify after completion.
- Distinguish data partition ISR from KRaft metadata quorum.
- Alert on producer `NotEnoughReplicas` and consumer lag alongside replication metrics.
- Test recovery in a lab and record actual catch-up times.

## 22. Common Misconceptions

- **URP means the partition is offline:** URP can still have a leader; an offline partition has no available leader.
- **ISR always equals replication factor:** ISR can be smaller than RF when followers are removed from the in-sync set.
- **`acks=all` waits for all assigned replicas:** it waits for replicas currently in the ISR per request semantics.
- **`min.insync.replicas` prevents ISR from ever shrinking:** it sets the write-acceptance threshold for `acks=all`, not a block against ejecting followers.
- **URP always makes producers fail:** if ISR still meets min ISR, `acks=all` producers can continue writing.
- **Under-min-ISR is the same as offline:** a partition can still have a leader yet lack enough ISR replicas to accept policy-compliant writes.
- **Increasing `replica.lag.time.max.ms` is always better:** larger timeouts can delay detecting lagging followers.
- **ISR expand proves the cluster is stable:** continue observing shrinks/expands, lag, and broker resources after recovery.
- **Unclean election is a safe fix for offline partitions:** electing an out-of-ISR replica can lose acknowledged data.
- **KRaft quorum and partition ISR are the same thing:** they replicate two different types of logs.
- **Low consumer lag means healthy replication:** consumer progress does not replace replica health.
- **Only monitoring broker processes is enough:** a live broker can still suffer disk/network/replication bottlenecks.

Under-replicated partitions show that Kafka has lost part of its redundancy while possibly still serving via the leader. Offline partitions show that no leader is available and the partition is disrupted. ISR shrink/expand helps detect replica instability before an outage escalates. Good operations combine these metrics with min ISR, producer errors, disk/network health, and recovery runbooks—prioritizing returning ISR replicas rather than electing out-of-ISR replicas before evaluating data-loss risk.
