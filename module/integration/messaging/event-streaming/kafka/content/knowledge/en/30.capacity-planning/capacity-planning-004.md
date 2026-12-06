# Choosing Broker Count, Controller Count, and Failure Domains

Planning Kafka node counts must start from workload and failure scenarios before selecting a deployment topology. **Brokers** store partition replicas and serve produce/fetch traffic; **KRaft controller voters** manage the metadata quorum and coordinate cluster state. These two node groups have different loads, resource profiles, and availability requirements, so the number of brokers does not directly dictate the number of controllers.

A cluster with adequate capacity under normal conditions can still become under-provisioned when losing a broker or an entire Availability Zone (AZ). A capacity plan must cover retention, replication factor, throughput, partition count, replica recovery headroom, and failure-domain distribution. This lesson explains how to estimate broker count, choose three or five controller voters, place brokers and controllers across racks/AZs, and validate the design before production rollout.

## 1. Distinguishing Brokers, Controllers, and Failure Domains

Kafka has two primary roles in the KRaft architecture:

| Role | Responsibilities | Primary resources |
|---|---|---|
| Broker | Stores topic-partition replicas, handles produce/fetch, serves clients and replica fetchers | Disk, network, CPU, memory, page cache |
| Controller | Manages metadata log/quorum, broker registration, topic/partition metadata, ACLs, and cluster changes | CPU, memory, metadata disk, stable low-latency network |

Brokers carry data load proportional to bytes, records, requests, and partitions. Controllers carry metadata load proportional to topic/partition counts, brokers, ACLs, configurations, and metadata change rates. Controllers do not store full topic data and do not replace brokers.

A **failure domain** is an infrastructure boundary that can fail simultaneously:

- Process/node: a single process or host fails.
- Rack: power, switch, or top-of-rack network switch for a rack fails.
- Availability Zone (AZ): an independent infrastructure zone in a cloud or data center.
- Region/site: a larger geographic region or data center.

If replicas of the same partition or controller voters reside in the same failure domain, a single shared failure can take out multiple copies or break quorum simultaneously. The design must distribute replicas and voters across the failure domains the system commits to survive.

## 2. Questions to Answer Before Counting Nodes

Do not start with "how many brokers does Kafka need?" First determine:

1. What are the average, peak, and burst ingress throughputs in bytes/s or records/s?
2. What are the average and p95/p99 payload sizes, and what is the actual compression ratio?
3. What is the time/size retention? Do topics use delete retention or compaction?
4. What replication factor and `min.insync.replicas` are required?
5. How many times are data read, and do multiple consumer groups read the same data?
6. What are current partition counts and projected partition counts over the cluster lifecycle?
7. Is the fault-tolerance target one broker, one rack, or one AZ?
8. After losing a failure domain, must the system continue accepting writes and restore full replication factor?
9. What are the SLOs for produce/fetch latency, throughput, and recovery time?
10. Are there Kafka Connect, Kafka Streams, tiered storage, cross-region replication, or additional administrative workloads?

Numbers must be measured using payloads and configurations as close to production as possible. A benchmark with small records and without TLS, replication, or compression will not reflect actual cluster capacity.

## 3. Sizing Broker Count Across Multiple Constraints

Broker count must satisfy multiple dimensions simultaneously:

| Dimension | Question | Limiting signs |
|---|---|---|
| Storage | Is there enough disk for retained data, replicas, and recovery? | High disk utilization, log directories filling up |
| Write throughput | Can brokers handle produce and replica writes fast enough? | Produce latency, request queues, disk/network saturation |
| Read throughput | Can brokers serve consumer fetches and follower fetches fast enough? | Fetch latency, network egress, page cache misses |
| CPU | Is there enough CPU for requests, compression, TLS, checksums, and background tasks? | CPU saturation, low request handler idle, GC pressure |
| Memory/page cache | Is there enough cache for hot segments/indexes? | Increased disk reads, lower page cache hits, GC/heap pressure |
| Partition capacity | Can partitions and leaders be managed and balanced cleanly? | Metadata/replica overhead, file descriptors, slow startup/recovery |
| Failure headroom | After losing a broker/rack/AZ, can survivors absorb the load and rebuild replicas? | N-1 or AZ-loss scenarios exceed capacity |

Final broker count should be the maximum across estimates for storage, throughput, CPU, partitions, and failure scenarios, then validated via benchmarking. Sizing by storage alone often under-provisions because Kafka can exhaust CPU or network before disks fill up.

There is also a placement floor: with replication factor `RF`, you need at least `RF` distinct brokers to place a partition's replicas on separate brokers. If each replica must reside in an independent AZ, you need at least `RF` independent AZs. That is only a minimum topology constraint, not sufficient capacity.

## 4. Estimating Broker Count by Storage

For time-based retention topics, estimate logical log size before replication:

\[
L = W \times T
\]

Where:

- `W`: actual compressed data rate written to the log, in bytes/second.
- `T`: retention duration, in seconds.
- `L`: logical log capacity of one copy over the retention window.

Approximate total physical replica storage:

\[
P = L \times RF \times G
\]

Where:

- `RF`: replication factor.
- `G`: growth/reserve factor for traffic growth, retention drift, segment/index overhead, and estimation margin.
- `P`: total replica data capacity required across the cluster.

If input throughput is measured from uncompressed payloads, multiply by the actual compression ratio before calculating storage. For instance, a compression ratio of 0.4 means compressed log bytes are roughly 40% of uncompressed payload bytes; this ratio depends on codec, batch size, and data.

### Usable Capacity Per Broker

Do not treat 100% of nominal disk space as usable log capacity. Reserve space for:

- Reassignment and post-failure replica recovery.
- New segments, indexes, checkpoints, and temporary files.
- Compaction and log cleanup.
- Unexpected traffic growth.
- Partition/replica imbalance across brokers.
- Operational response time to address filling disks without emergency data movement.

Let:

- `C`: usable log directory capacity on one broker after OS/system reserves.
- `U`: maximum target disk utilization in the planned recovery state, e.g., 0.65.
- `F`: number of brokers expected to be lost in the failure scenario.

Approximate minimum brokers by storage:

\[
N_{storage} = \left\lceil\frac{P}{C \times U}\right\rceil + F
\]

Adding `F` ensures the surviving brokers can still hold all replicas after losing `F` brokers and rebuild lost copies. This is a simplified balanced model; for AZ/rack failures, replace `F` with the brokers lost in the largest failure domain or verify surviving broker capacity directly.

If only steady-state capacity is required and operating below the target replication factor immediately after an incident is acceptable, you can compute a figure without `+F`, though a production plan should explicitly state how long degraded replication is tolerated.

### Broker Storage Calculation Example

Suppose:

| Parameter | Assumed value |
|---|---:|
| Post-compression ingress | 100 MB/s |
| Retention | 7 days |
| Replication factor | 3 |
| Growth/reserve factor | 1.2 |
| Usable log disk per broker | 12 TB |
| Target utilization | 65% |
| Failure scenario | Loss of 1 broker |

MB/TB units in this example are decimal (1 TB = 1,000 GB); if using MiB/TiB, convert consistently throughout.

Retained logical capacity:

\[
L = 100\ MB/s \times 604,800\ s = 60.48\ TB
\]

Cluster-wide replica capacity including growth factor:

\[
P = 60.48 \times 3 \times 1.2 = 217.728\ TB
\]

Usable target per broker:

\[
C \times U = 12 \times 0.65 = 7.8\ TB
\]

Brokers needed to survive losing one broker:

\[
N_{storage} = \left\lceil\frac{217.728}{7.8}\right\rceil + 1
            = 28 + 1 = 29\ brokers
\]

With 29 brokers, if one broker is lost and replicas redistribute evenly across the 28 survivors, total target capacity is `28 × 7.8 = 218.4 TB`, just enough for 217.728 TB under these assumptions. In practice, add more headroom if partition sizes vary widely, compaction causes write amplification, or retention fluctuates.

This result only covers storage and a single-broker failure. If the cluster must survive losing an entire AZ containing multiple brokers, recalculate based on surviving brokers after an AZ loss; you cannot use this 29-broker figure as an AZ-failure guarantee.

## 5. Calculating Storage for Compacted Topics

For topics with `cleanup.policy=compact`, `ingress × retention time` can overstate live state size because Kafka retains the latest version per key and removes older versions via compaction.

Estimation should be based on:

- Number of unique keys and average value/header size.
- Daily key update rate.
- Tombstone rate and `delete.retention.ms`.
- Compaction lag, segment size, and cleanup cadence.
- Uncompacted segments and temporary space during compaction.
- Replication factor and recovery headroom.

For compacted topics, measure actual log size across compaction cycles in a representative environment. Do not assume compaction immediately shrinks every key to a single small record; old data remains in uncompacted segments.

Topics using `compact,delete` need both retention time/size and compaction behavior accounted for. Tiered-storage topics must also separate local disk cache from remote object storage capacity/cost; remote data does not disappear from retention and recovery planning.

## 6. Estimating Brokers by Write Throughput

Let `W` be ingress bytes/second measured in broker log format and `RF` be the replication factor. A simple aggregate estimate:

- Leaders append about `W` bytes/second.
- Follower replicas append an additional `W × (RF - 1)` bytes/second cluster-wide.
- Total disk writes from replication are roughly `W × RF`, excluding compaction, indexes, checkpoints, and write amplification.

With `W = 100 MB/s` and `RF = 3`, aggregate disk writes are roughly 300 MB/s. Spread evenly across 29 brokers, the theoretical average is about 10.3 MB/s/broker. This average does not reflect hotspots, partition leader skew, replica placement, or peak traffic.

### Capacity by Throughput and N-1

Let `D_w` be total cluster disk-write demand in the failure scenario. In normal state, it is roughly `W × RF`; if replicas must be rebuilt within `RTO`, add replica rebuild throughput `D_recovery` (lost replica size divided by target recovery time) plus other write amplification. Let `S_w` be the safe benchmarked disk-write throughput of one broker in a realistic configuration (with TLS, replication, compression, acks, and production-like workload enabled). To tolerate losing `F` brokers, broker count must satisfy:

\[
N_{write} \geq \left\lceil\frac{D_w}{S_w}\right\rceil + F
\]

This is an aggregate estimate, not a linear guarantee. Leader distribution and follower fetches can load one broker higher than average; check maximum broker utilization in benchmarks and broker-failure simulations.

### Network Is Not Just Ingress

Each broker may simultaneously:

- Receive produce traffic from producers to partition leaders.
- Send replica data to follower brokers.
- Receive replica data from leaders when acting as a follower.
- Send fetch data to consumer groups.
- Handle metadata, admin, and coordinator traffic.
- Serve cross-cluster replication or tiered storage if configured.

Aggregate inter-broker replication bytes at the cluster level can be estimated at roughly `W × (RF - 1)` for new appends, while each broker's NIC simultaneously sends and receives. Add consumer egress and other flows, and benchmark full-duplex bandwidth, packet rate, TLS CPU, and network latency.

Do not take average ingress divided by broker count as network capacity. Brokers hosting many leaders or followers of large partitions can experience much higher network load.

## 7. Calculating Read Throughput and Consumer Count

Consumers read from leaders or followers depending on configuration/version and fetch settings. A topic read by multiple consumer groups generates multiple egress streams; retention does not multiply by group count, but network/disk reads can increase substantially.

Estimated read demand:

\[
R_{total} \approx W \times G_c \times A
\]

Where:

- `G_c`: number of independent consumer groups reading the full stream.
- `A`: replay/re-read amplification factor when consumers re-read data.

This is a simple estimate for workloads where each group reads nearly all data. If consumers filter or read only a subset of partitions, substitute actual fetched bytes.

If `S_r` is safe benchmarked read egress throughput per broker, you can additionally estimate:

\[
N_{read} \geq \left\lceil\frac{R_{total}}{S_r}\right\rceil + F
\]

`S_r` must be measured with production-like consumer group counts, TLS, compression, page-cache behavior, and fetch patterns. If consumers fetch from followers via rack-aware/follower fetching, read load distributes differently than leader-only reads.

Size brokers for network egress and disk/page-cache reads, not writes alone. Slow consumers can build large lag without necessarily spiking broker CPU; many groups reading the same topic can drive heavy network egress.

## 8. How Does Partition Count Affect Broker Count?

Partitions define Kafka's unit of parallelism. Partition count affects:

- Number of tasks/consumers that can process concurrently.
- Distribution of leaders and replicas across brokers.
- Number of log segments, indexes, file descriptors, and metadata entries.
- Leader election, reassignment, recovery, and startup times.
- Memory and CPU overhead on brokers and controllers.

There is no fixed safe partition-per-broker limit that applies to all versions and workloads. A powerful broker can handle many small partitions; a broker with large partitions, many connections, or heavy compaction can hit limits much earlier.

### Sizing Partitions by Consumer Parallelism

In a traditional consumer group, a partition is assigned to at most one consumer member at a time. If up to `C` active consumers are needed to process a topic, the topic typically needs at least `C` partitions, assuming even workload distribution and sufficient consumer capacity.

For example, if `orders.events` needs 12 active consumer workers, the topic likely needs at least 12 partitions. However, if per-partition throughput is too high or key skew is severe, 12 partitions may still lack throughput capacity. Conversely, with only 4 partitions, scaling consumer members to 12 creates no extra parallelism for that topic.

With Kafka Share Groups, multiple consumers can process records within the same partition via record locking, but partitions, brokers, and lock/in-flight capacity must still be sized according to their specific semantics. Do not mechanically apply traditional consumer group rules to share groups.

### Partitions Are Not a Free Speedup Button

Increasing partitions improves potential parallelism but also increases:

- Metadata and controller workload.
- Replica logs, segments, indexes, and file handles.
- Reassignment and recovery work.
- Number of batches/connections/leader distributions producers must manage.
- Consumer assignment overhead and state stores/tasks when using Kafka Streams.

Choose partition counts based on required throughput, consumer parallelism, ordering/key cardinality, and operational budget. Do not create tens of thousands of partitions merely "just in case" without benchmarks and an operational plan.

## 9. Sizing Broker Count by Failure Headroom

Capacity must be verified in both states:

1. Healthy cluster with all brokers operating.
2. Cluster missing one broker or one failure domain while the workload must still meet committed SLOs.

If each broker has safe capacity `S`, total demand is `D`, the cluster must survive losing `F` brokers, and load is evenly distributed, the simple condition is:

\[
N \geq \left\lceil\frac{D}{S}\right\rceil + F
\]

For example, if demand requires 8 brokers at safe utilization and the cluster must survive losing one broker while keeping full capacity, a minimum of 9 brokers is required under a linear model. If three brokers in one AZ can be lost together, add the number of brokers lost in that AZ, not just 1.

This is a capacity condition and does not by itself guarantee partition leader/replica availability. Replica assignment, rack awareness, ISR, `min.insync.replicas`, and controller quorum must be designed separately.

### Normal Utilization Must Sit Below the Post-Failure Limit

If a cluster has \(N\) brokers and loses one, demand previously spread across \(N\) nodes shifts onto \(N-1\) nodes. Average utilization increases by:

\[
\text{Failover multiplier} = \frac{N}{N-1}
\]

For example, with 6 brokers, losing one increases average load on each remaining broker by about 20% compared to normal (`6/5 = 1.2`). Therefore, if maximum safe utilization during failover is 70%, normal utilization should not exceed roughly `70% × 5/6 = 58.3%` assuming uniform distribution.

In reality, partition leaders and key skew are uneven. Always check the highest-loaded broker, not just average utilization.

## 10. Choosing Three or Five Controller Voters?

KRaft uses a Raft quorum to replicate the metadata log. Voter counts should be odd numbers to maximize tolerated node failures while maintaining a majority.

With `V` voters:

\[
\text{Majority} = \left\lfloor\frac{V}{2}\right\rfloor + 1
\]

\[
\text{Tolerated voter failures} = \left\lfloor\frac{V-1}{2}\right\rfloor
\]

| Controller voters | Majority required | Voters that can be lost while keeping quorum |
|---:|---:|---:|
| 1 | 1 | 0 |
| 3 | 2 | 1 |
| 5 | 3 | 2 |
| 7 | 4 | 3 |

### Three Controller Voters

Three voters is the standard production choice:

- Tolerates one voter/node failure while keeping majority.
- Places one voter in each AZ in a three-AZ deployment.
- Lower infrastructure and metadata replication cost than five voters.
- Suitable for most clusters with typical metadata workloads.

If one voter is lost in a three-voter cluster, the two remaining voters still form a majority. If two voters are lost, the quorum cannot commit new metadata.

One voter is only suitable for development/testing or non-HA environments; losing the single node means losing metadata quorum.

### Five Controller Voters

Five voters increase node failure tolerance to two voters and may fit higher-availability requirements or complex failure domains. Trade-offs include:

- Additional nodes, network, and operational cost.
- Metadata replication must maintain additional followers.
- Quorum requires three voters to commit.
- Does not increase produce/fetch throughput because controllers do not serve partition data.

Do not scale to five voters simply because the cluster has many brokers. Base the decision on failure requirements, metadata workload, latency, and failure-domain topology.

### Why Not Choose Very Many Controllers?

Adding voters does not make quorum infinitely "stronger." Majority size grows, more followers require replication, and metadata commits become more sensitive to network/quorum latency. In practice, three or five voters are normally used; going beyond five requires explicit justification and benchmarking on the target release and architecture.

## 11. Controller Count Does Not Scale Directly with Broker Count

A cluster with 6 brokers or 60 brokers can still use 3 controller voters if metadata workload and failure requirements match. Controller count is not broker count divided by a fixed ratio.

Controller sizing should evaluate:

- Number of topics and partitions.
- Number of brokers and broker registration/fencing rate.
- Number of ACLs, quotas, and dynamic configurations.
- Frequency of topic creation/deletion, partition expansion, reassignments, and config changes.
- Metadata log and snapshot sizes.
- Startup/recovery time and metadata replay speed.
- CPU, heap/GC, and network latency among voters.

If metadata load rises sharply, examine controller CPU/memory, commit/election latency, metadata logs, and startup times. Adding brokers does not directly resolve a controller bottleneck; adding controller voters also will not improve metadata latency if the root cause is slow disk/network or an overloaded controller process.

## 12. Dedicated Controllers vs. Combined Broker/Controller Nodes?

KRaft supports running dedicated or combined roles:

| Model | Role config | Pros | Cons |
|---|---|---|---|
| Dedicated broker | `process.roles=broker` | Separates data plane from control plane | Requires separate nodes for controllers |
| Dedicated controller | `process.roles=controller` | Controllers do not contend with broker data disk/network | Adds infrastructure and operational footprint |
| Combined node | `process.roles=broker,controller` | Fewer nodes, simpler for dev/test or small clusters | Broker load can impact quorum; roles cannot scale independently |

### Production Should Separate Roles for High Availability

Dedicated controllers provide these benefits:

- Broker CPU/disk/network spikes are less likely to affect controller quorum.
- Brokers can scale with data throughput without changing voter count.
- Broker maintenance can proceed without directly impacting controller processes.
- Controller voters can be placed cleanly across separate AZs/failure domains.

Combined mode remains supported and can fit labs, development, or small constrained deployments. For large or critical production clusters, dedicated controllers generally provide better failure and resource isolation.

Moving from combined to dedicated should not be treated as merely changing `process.roles` and restarting. It is a cluster topology change requiring a migration/upgrade procedure matched to your Kafka version, quorum type, and existing metadata storage.

## 13. Controller Hardware Sizing

Controllers do not store partition data, so their disks are much smaller than broker disks, but that does not mean they can run on weak machines or ephemeral storage.

Prioritize:

- Sufficient CPU for metadata requests, Raft, snapshots, and recovery.
- Sufficient memory/heap to hold the metadata image and avoid long GC pauses.
- Durable, low-latency SSDs for metadata logs and snapshots.
- Stable, low-latency networking among controller voters and brokers.
- Synchronized clocks and process monitoring.
- Ensuring metadata directories are not on ephemeral storage where losing a node destroys recoverable state.

Do not co-locate heavy application workloads, batch jobs, or monitoring stacks on controller hosts where CPU/disk/network jitter can occur. Specific vCPU/RAM sizing depends on partition/broker counts and metadata churn; benchmark and soak-test at target scale instead of using one fixed spec for every cluster.

## 14. Placing Controller Voters Across Three Availability Zones

With three voters and three AZs, the straightforward layout is one voter per AZ:

```text
AZ-a                 AZ-b                 AZ-c
Controller 100       Controller 101       Controller 102
     voter                voter                voter
```

If one AZ fails, two voters remain in the other two AZs, maintaining a 2/3 majority. If two AZs fail, only one voter remains and quorum cannot commit metadata.

Never place two of three voters in the same AZ if the goal is surviving any single-AZ outage. If two voters share an AZ, losing that AZ breaks majority even though the remaining AZ is healthy.

### Five Voters Across Three AZs

A possible layout is 2-2-1:

```text
AZ-a: 2 voters
AZ-b: 2 voters
AZ-c: 1 voter
```

Losing any single AZ in this layout leaves at least three voters and preserves a 3/5 majority. However, losing two AZs can leave only one or two voters, which is short of majority. Five voters increase node-level fault tolerance, which does not automatically mean surviving two AZ outages; that depends on voter distribution and the number of independent AZs.

## 15. Placing Broker Replicas Across Racks/AZs

Brokers should be distributed across failure domains and configured with rack identity via `broker.rack` when using rack-aware replica assignment.

Example with three AZs and replication factor 3:

```text
Topic: orders.events, partition 0, RF=3

AZ-a / rack-a: broker 1 -> replica 0 (leader)
AZ-b / rack-b: broker 5 -> replica 1
AZ-c / rack-c: broker 9 -> replica 2
```

An AZ outage makes one replica unavailable, while the two replicas in the other two AZs can keep the partition available if ISR and controller/broker health allow.

### `broker.rack` and Replica Placement

Example broker configuration:

```properties
# broker 1
broker.rack=az-a

# broker 5
broker.rack=az-b

# broker 9
broker.rack=az-c
```

In production, choose `broker.rack` to match the failure domain you want to protect. If the primary goal is surviving an AZ outage, give all brokers in the same AZ the same value so Kafka treats each AZ as a rack failure domain. If you must protect against both AZ failures and physical rack failures inside an AZ, a single rack string cannot express two levels of failure domain; plan assignments intentionally and verify partitions after creation/reassignment.

If the replication factor exceeds the number of racks, some racks will hold multiple replicas of the same partition. Evaluate the failure model carefully and avoid claiming tolerance for a rack outage that would actually lose too many ISRs.

## 16. Combining Replication Factor and `min.insync.replicas`

Common setup for workloads requiring high durability:

```bash
# Create topic with replication factor 3
kafka-topics.sh --bootstrap-server kafka-1:9092 \
  --create --topic orders.events --partitions 24 --replication-factor 3

# Topic-level durability policy
kafka-configs.sh --bootstrap-server kafka-1:9092 \
  --entity-type topics --entity-name orders.events \
  --alter --add-config min.insync.replicas=2
```

Producer:

```properties
acks=all
enable.idempotence=true
```

With RF=3 and min ISR=2:

- Normally all three replicas are in ISR.
- Losing one broker/AZ makes one replica unavailable; the remaining two replicas still satisfy min ISR.
- If another replica fails or falls out of ISR leaving only one, `acks=all` producers cannot continue writing under the min ISR policy.
- When a replica catches up and rejoins ISR, write capability resumes.

This is an availability/durability trade-off. Do not set `min.insync.replicas=1` merely to avoid produce errors during replica loss if durability requires at least two acknowledged copies.

`acks=all` waits for all replicas currently in ISR; it does not wait for replicas that have already been removed from ISR. `min.insync.replicas` sets the minimum ISR size required to accept writes.

## 17. Sizing Broker Count to Survive an AZ Outage

An AZ-level failure scenario is more severe than losing a single broker because an AZ contains multiple brokers. Suppose:

- There are `A` AZs.
- Brokers are distributed relatively evenly.
- Losing the largest AZ removes `F_AZ` brokers.
- Each broker has usable target capacity `C × U`.

Storage condition after an AZ loss:

\[
P \leq (N - F_{AZ}) \times C \times U
\]

With three evenly balanced AZs, `F_AZ` is roughly `ceil(N/3)`. Find the smallest integer `N` satisfying:

\[
N - \left\lceil\frac{N}{3}\right\rceil
\geq \left\lceil\frac{P}{C \times U}\right\rceil
\]

### Continuing the Storage Example

In the earlier example, at least 28 surviving brokers were needed to hold the data and restore RF at 65% target utilization. To tolerate losing any one of three balanced AZs and retain full capacity afterward:

- 42 brokers split into 14 brokers/AZ.
- Losing one AZ leaves 28 brokers.
- 28 brokers × 7.8 TB usable target = 218.4 TB.
- Required capacity is 217.728 TB.

Under this simplified model, about 42 brokers are needed to keep sufficient capacity after an AZ outage and rebuild replicas. Add more headroom if partition sizes are skewed, one AZ holds hot leaders, or recovery must finish quickly.

This demonstrates that "enough disk when the cluster is healthy" and "enough disk after an AZ outage" are very different criteria. If full automatic RF restoration during an AZ outage is not required, you can choose a different policy, but document the tolerated degraded-replication window and recovery plan.

## 18. Three-AZ Production Topology Example

An illustrative topology for a critical cluster:

| Component | AZ-a | AZ-b | AZ-c | Total |
|---|---:|---:|---:|---:|
| Brokers | 14 | 14 | 14 | 42 |
| Controller voters | 1 | 1 | 1 | 3 |
| Replicas per partition (RF=3) | 1 | 1 | 1 | 3 |

In this topology:

- Three controller voters can tolerate losing one AZ and still retain majority.
- Each RF=3 partition places one replica in each AZ.
- Broker capacity is sized so 28 brokers remain after losing one AZ.
- `min.insync.replicas=2` allows writes with two replicas remaining in ISR if other conditions are normal.
- Post-incident reassignment/re-replication should be throttled and monitored so it does not overload the two surviving AZs.

This is an arithmetic example, not a universal sizing recommendation. Smaller workloads may need fewer brokers; high throughput or uneven AZ capacity may require more. Benchmark and inspect actual placement.

## 19. Smaller Cluster Example: 9 Brokers and 3 Controllers

A smaller cluster can be arranged as:

| Component | AZ-a | AZ-b | AZ-c | Total |
|---|---:|---:|---:|---:|
| Brokers | 3 | 3 | 3 | 9 |
| Dedicated controller voters | 1 | 1 | 1 | 3 |

With RF=3, each partition can have one replica per AZ. The cluster tolerates one broker or one AZ outage for quorum and replica availability if placement is configured properly. However, 9 brokers only have sufficient capacity if throughput, storage, and consumer egress fit within the safe capacity of 8 surviving brokers after a broker failure or 6 brokers after an AZ failure.

Do not conclude 9 brokers are sufficient just because RF=3 and there are three AZs. If storage/throughput formulas call for 15 or 24 brokers, increase broker count or adjust workload/retention/throughput requirements.

## 20. Static and Dynamic KRaft Quorum Across Kafka Versions

KRaft has evolved in how controller quorums are bootstrapped and managed across Kafka versions. Clusters using static quorum configure `controller.quorum.voters`; versions supporting dynamic quorum use bootstrap server lists and different membership management mechanisms. Do not mix settings from the two models.

Illustrative node roles in dedicated mode:

```properties
# Broker node
process.roles=broker
node.id=1
controller.listener.names=CONTROLLER
```

```properties
# Controller node
process.roles=controller
node.id=100
controller.listener.names=CONTROLLER
```

Endpoint/bootstrap lists and quorum settings must match your exact Kafka version and chosen quorum mode. Before deployment, consult the KRaft documentation for your exact release to verify required properties, controller listeners, security protocol maps, metadata directories, and bootstrap/membership procedures. Do not copy a `controller.quorum.voters` config from an older cluster to a dynamic quorum cluster without verification.

## 21. Controllers and Brokers Need Different Failure Policies

When a broker is lost:

- Partition leaders can be elected from ISR if eligible replicas remain.
- Consumers/producers may experience leader changes and retries.
- Lost replicas must be rebuilt to restore RF.
- Surviving brokers must have capacity for traffic and re-replication.

When a controller voter is lost:

- If majority remains, quorum can continue committing metadata.
- If majority is lost, metadata changes cannot be committed; administrative operations and certain cluster states are affected.
- Existing data-plane operations may continue to some extent without controller quorum majority, but the cluster is not healthy; subsequent broker failures or metadata changes become difficult to handle.

Do not infer controller quorum fault tolerance from broker count. Both groups require separate health checks and runbooks.

## 22. Metrics for Validating Capacity and Failure Domains

### Broker Metrics

- Disk utilization/free space per log directory.
- Bytes in/out and network throughput per broker.
- Produce/fetch request rates and p95/p99 latency.
- Request handler and network processor idle percentages.
- CPU, heap/GC, page cache, and file descriptors.
- Under-replicated/offline partitions, ISR shrink/expand.
- Replica fetcher lag and reassignment throughput.
- Leader/partition counts per broker.

### Controller Metrics

- Current leader/epoch and voter/observer counts.
- Metadata quorum high watermark and follower lag.
- Commit/election latency and leader change rate.
- Controller CPU, heap/GC, disk latency, and network.
- Metadata log/snapshot size and startup/recovery times.
- Broker registration, heartbeat timeouts, and fencing.

### Failure-Domain Metrics

- Broker/voter counts by rack/AZ.
- Replicas per partition by failure domain.
- Surviving controller voters after removing one rack/AZ from the model.
- Remaining disk/network capacity after failure scenarios.
- Partitions with leaders and ISR counts after simulated outages.

Dashboards should allow drill-down by broker, topic-partition, and AZ. Cluster averages can hide an AZ with hot brokers or a partition whose replicas are concentrated in the wrong failure domain.

## 23. Capacity Planning Workflow from Requirements to Node Count

A practical workflow:

1. Collect average, peak factor, burst ingress/egress, payload distribution, retention, and compression ratio.
2. Classify topics: delete retention, compacted, compact+delete, transactional, or tiered.
3. Choose RF, `min.insync.replicas`, and durability semantics.
4. Calculate replica storage and growth factor.
5. Calculate broker count for steady state and failure scenarios (broker/rack/AZ).
6. Benchmark per-broker write/read throughput with production-like configuration.
7. Calculate broker count by CPU/network/disk throughput and consumer egress.
8. Determine partition count by throughput, ordering, and consumer parallelism.
9. Choose controller voter count (usually 3 or 5) based on failure requirements.
10. Place controller voters and broker replicas across racks/AZs.
11. Verify leader distribution, disk distribution, and rack-aware assignment.
12. Simulate broker and rack/AZ losses and measure recovery times.
13. Add headroom for growth, maintenance, reassignment, and peak traffic.
14. Document assumptions, formulas, benchmark results, and cluster scale-out triggers.

Update the capacity plan whenever traffic, retention, replication factor, consumer group counts, or partition counts change significantly.

## 24. Common Mistakes

| Mistake | Consequence | How to avoid |
|---|---|---|
| Sizing broker count by disk space only | CPU/network or partition overhead hits limits before disk | Calculate storage, write/read throughput, CPU, and partitions together |
| Assuming 100% disk usage in capacity models | No room for recovery/reassignment and segment growth | Set target utilization and explicit reserves |
| Planning only for single-broker loss in a 3-AZ cluster | An AZ outage removes multiple brokers at once | Size for surviving brokers after losing the largest AZ |
| Putting three controller voters in one AZ | Losing that AZ loses quorum | Place voters in three independent failure domains |
| Adding controllers to increase produce throughput | Does not address broker data-plane bottlenecks | Scale brokers and partition placement for throughput |
| Counting observers as voters | Miscalculates majority/failure tolerance | Count only voters in quorum majority |
| Running combined roles on large clusters without evaluation | Broker load can destabilize the controller | Use dedicated controllers when isolation/high availability is required |
| Increasing partitions indefinitely | Metadata, file, recovery, and rebalance overhead rise | Size partitions by parallelism/throughput and verify limits |
| RF=3 with replicas on the same rack | One rack outage can lose multiple replicas | Use rack awareness and verify assignments |
| Setting `min.insync.replicas=1` just to avoid write errors | Reduces durability when other replicas leave ISR | Choose min ISR by data requirements and failure model |
| Benchmarking without TLS/replication | Overly optimistic throughput estimates | Benchmark with production security, acks, RF, compression, and payloads |
| Checking only average utilization | Hot brokers/AZs stay hidden | Monitor maximum broker load and partition skew |

## 25. Production Design Checklist

**Broker capacity:**

- [ ] Average, peak, and burst ingress/egress figures collected.
- [ ] Retention, compression ratio, RF, and growth factor clearly calculated.
- [ ] Disk capacity includes headroom for failures and re-replication.
- [ ] Throughput benchmarks include TLS, compression, replication, and production `acks`.
- [ ] CPU, network, disk, page cache, and partition count are all evaluated.
- [ ] Capacity verified after losing a broker and target failure domain.

**Controller quorum:**

- [ ] 3 or 5 voters chosen based on failure requirements.
- [ ] Majority computed from voters, excluding observers.
- [ ] Voters distributed across independent racks/AZs.
- [ ] Dedicated controllers considered for critical production clusters.
- [ ] Metadata storage is durable, with adequate disk/network/CPU and monitoring.
- [ ] Static/dynamic quorum config matches the Kafka release.

**Failure domain and replication:**

- [ ] `broker.rack` reflects actual failure domains.
- [ ] Replicas of each partition distributed per RF/rack policy.
- [ ] RF and `min.insync.replicas` align with durability requirements.
- [ ] Producer `acks`/idempotence match policy.
- [ ] Broker, rack, and AZ loss scenarios simulated.
- [ ] Reassignment/re-replication and throttling runbooks prepared.

**Operations:**

- [ ] Utilization baselines and scale-out triggers defined.
- [ ] Alerts configured for disk, network, CPU, ISR, offline partitions, and controller quorum.
- [ ] Broker/controller expansion plan avoids arbitrary quorum changes.
- [ ] Assumptions and benchmarks saved to recalculate capacity as workloads change.

## 26. Key Takeaways

Broker count is determined by storage, write/read throughput, CPU, network, partition overhead, and failure headroom. Calculate replica storage from `retention × compressed ingress × replication factor`, add growth/reserves, and then verify whether surviving brokers after a broker/rack/AZ loss have enough capacity to continue serving and rebuild replicas. Benchmarks must mirror production workloads rather than applying a fixed partitions-per-broker or MB/s-per-broker rule of thumb across all clusters.

Controller count is a separate decision. KRaft typically uses three voters to tolerate one voter failure or five voters to tolerate two voter failures; majority counts only voters, not observers. Place voters in independent failure domains: three voters across three AZs survive one AZ outage. Five voters across three AZs can survive one AZ outage if distributed appropriately, but do not automatically survive two AZ outages.

For critical production deployments, dedicated brokers and dedicated controllers isolate the data plane from the control plane. Use `broker.rack`, replica assignment, and `min.insync.replicas` to turn failure-domain goals into concrete placement. A capacity plan is only complete once broker/AZ losses are simulated, recovery is measured, ISR/quorum behavior is verified, and the failure scenarios the system truly tolerates are explicitly documented.

## References

- [Apache Kafka – KRaft](https://kafka.apache.org/documentation/#kraft)
- [Apache Kafka – Broker Configs](https://kafka.apache.org/documentation/#brokerconfigs)
- [Apache Kafka – Replication](https://kafka.apache.org/documentation/#replication)
- [Apache Kafka – Operations](https://kafka.apache.org/documentation/#operations)
- [Apache Kafka – Monitoring](https://kafka.apache.org/documentation/#monitoring)
- [Apache Kafka – Rack-aware replica assignment](https://kafka.apache.org/documentation/#brokerconfigs_rack.awareness)
