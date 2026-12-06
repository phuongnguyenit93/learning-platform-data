# Provisioning Headroom for Broker Loss or Maintenance

## Objective

A Kafka cluster must continue serving workloads when a broker stops unexpectedly or is taken offline for maintenance. Replication ensures partitions still have replicas to elect a leader, but **replication does not create extra CPU, RAM, disk, or network capacity** on surviving brokers. When a node is lost, the remaining brokers must absorb additional leader traffic, serve consumer fetches, continue replication, and potentially store extra replicas during recovery.

Capacity planning for an N-1 scenario must answer two separate questions:

1. **Service continuity:** Do the surviving brokers have enough resources to continue accepting produce/fetch traffic and handling requests while one broker is absent?
2. **Redundancy restoration:** Does the cluster have enough disk, network, and time to rebuild lost replicas and return partitions to their target replication factor?

After this lesson, you will be able to:

- Identify failure scenarios: broker process, host, rack/zone, or maintenance.
- Calculate safe capacity when one broker is unavailable.
- Estimate disk needed to restore replicas after a broker loss.
- Evaluate CPU, memory, network, and disk I/O headroom.
- Design replication factor, `min.insync.replicas`, and rack awareness.
- Distinguish data-plane fault tolerance from KRaft controller quorum tolerance.
- Plan reassignments, decommissioning, and rolling maintenance.
- Estimate re-replication time and its impact on running workloads.
- Test broker failures/maintenance and verify RTO, ISR, and throughput.

## 1. Distinguishing Broker Failure and Broker Maintenance

Both situations temporarily result in one broker not serving traffic, but preparation differs.

| Scenario | Characteristics | Operational objective |
|---|---|---|
| Broker process crash | Process stops abruptly without graceful partition/leader transfer | Cluster detects failure, elects leaders from eligible replicas, and continues serving |
| Host/power failure | Loss of entire machine, broker disks, and network | Survive lost failure domain; rebuild replicas on other nodes |
| Rack/zone failure | Multiple brokers lost simultaneously due to a shared failure domain | Replicas and controllers must span separate racks/zones |
| Planned restart | Stopping a broker for OS, JVM, or Kafka upgrades | Minimize disruption, preserve ISR and quorum, avoid concurrent maintenance |
| Broker decommission | Permanently removing a broker from the cluster | Move all replicas off the broker before unregistering |
| Disk maintenance | Replacing or removing a log directory | Move replicas off the disk/directory before removing hardware |

Do not use a single broker process crash test to claim the cluster can survive an entire rack/zone failure. Failure domains and replica placement govern actual fault tolerance.

### 1.1. What Does N-1 Mean?

N-1 capacity is the ability to sustain target workloads when one out of N brokers is unavailable. For a homogeneous cluster, the initial calculation is typically:

\[
C_{N-1} = (N-1) \times C_{safe}
\]

Where `C_safe` is the safe throughput measured on a single broker in a production-like configuration. This is an approximate screening model. In practice, consider partition leader distribution, follower replication, request routing, hot partitions, network paths, and load variance across brokers.

N-1 does not simply mean "the cluster still has N-1 processes running." The remaining brokers must have enough resources to absorb traffic shifted from the failed node while keeping headroom for replication/recovery.

### 1.2. Availability and Redundancy Are Two Different States

After one broker is lost in an RF=3 cluster, partitions may still have leaders and continue serving with two remaining replicas. However, the cluster is in a reduced-redundancy state: if a second remaining replica fails before a new replica is created and caught up, partitions can lose write availability or data depending on settings and replica state.

Therefore, "producers can still write" does not mean the cluster has fully recovered. Close an incident only once replica placement, ISR, and resource headroom return to target state.

## 2. Replication, ISR, and Write Availability During Broker Loss

Kafka stores each partition across a set of replicas. One replica is the leader; followers keeping up with the leader belong to ISR (in-sync replicas). When a broker hosting a leader fails, the controller elects a new leader from eligible replicas according to cluster metadata and policy.

### 2.1. Example: RF=3, min ISR=2

Suppose topic `orders.events` has:

```text
replication.factor = 3
min.insync.replicas = 2
producer acks = all
```

| State | ISR | Outcome with `acks=all` |
|---|---|---|
| Normal | 3 replicas | Writes succeed once all replicas in ISR acknowledge |
| One broker fails | 2 replicas | Writes can still succeed because ISR meets min ISR |
| Another replica fails or falls out of ISR | 1 replica | Writes are rejected because ISR is below min ISR |
| New replica catches up and joins ISR | 3 replicas | Redundancy is restored |

`acks=all` means the leader waits for all replicas currently in ISR to acknowledge, not merely `min.insync.replicas`. `min.insync.replicas` is the minimum threshold required to accept writes with `acks=all`. With RF=3 and min ISR=2, when ISR drops to 2, writes can continue across two replicas; if ISR drops to 1, producers receive errors such as `NotEnoughReplicas` or `NotEnoughReplicasAfterAppend`. <Link url="https://kafka.apache.org/43/configuration/broker-configs/" title="Apache Kafka broker config: min.insync.replicas"/>.

### 2.2. RF and min ISR Do Not Replace Placement

RF=3 only creates three logical copies of a partition. If all three replicas sit in the same rack or on the same shared storage failure domain, a single rack/disk failure can wipe out multiple replicas simultaneously.

To tolerate rack/zone failures:

- Assign accurate `broker.rack` values to each broker.
- Ensure replica assignments spread across independent racks/zones.
- Inspect actual replicas per partition rather than relying on configs alone.
- Ensure the controller quorum is also not concentrated in one failure domain.

Rack awareness cannot invent new racks. If a cluster only has two racks while a topic uses RF=3, three replicas cannot be placed on three independent racks. Rack counts and placement policies must match committed failure scenarios.

### 2.3. Do Not Rely on Unclean Leader Election for Availability

Unclean leader election can pick a replica outside ISR when no in-sync replica is available. While this can bring a partition back online, it risks losing records that the elected replica never received. For workloads prioritizing durability, do not enable unclean leader election just to avoid write unavailability. Explicitly define RPO/availability trade-offs and test scenarios where no ISR remains.

## 3. Defining SLOs and Failure Budgets

Capacity planning starts with SLOs and failure scenarios, not with existing broker counts.

Define:

- Throughput to sustain when a broker is lost: records/s and MiB/s.
- Maximum producer p95/p99 latency during failover.
- Maximum consumer lag and drain time after the broker returns.
- RTO: time until service returns to an acceptable processing level.
- RPO: tolerable data loss in an accepted failure scenario.
- Maximum allowed duration in a reduced-redundancy state.
- Number of concurrent failures to tolerate: one broker, one host, one rack/zone, or multiple nodes.

Example criteria:

```text
Normal workload: 300 MiB/s produce, 450 MiB/s consume
Failure scenario: loss of any single broker
Minimum failover throughput: 300 MiB/s produce, 450 MiB/s consume
Producer p99 latency: under 100 ms after failover phase
Consumer lag: no unbounded growth; drains back to baseline within 10 minutes
Durability: RF=3, min.insync.replicas=2, acks=all
Redundancy recovery: rebuild lost replicas within 2 hours
```

These are sample targets illustrating how to write SLOs, not defaults for every Kafka cluster. RTO should separate data-path failover time from the time needed to restore full replication factor.

## 4. Calculating N-1 Throughput for CPU and Request Processing

### 4.1. Measuring Safe Per-Broker Capacity

Do not take maximum benchmark throughput as production capacity. Measure in a production-like setup:

- Equivalent replication factor and `acks`.
- Similar record-size/key distribution and compression.
- Similar producers, consumers, TLS/SASL, and quotas.
- Realistic follower fetches and consumer fetches.
- Steady-state measurements with background workloads active.
- Monitoring p99 latency, CPU, request handlers, disk, and network.

From measured saturation throughput, set a target utilization to retain headroom. For example:

\[
C_{safe} = C_{measured} \times U_{target}
\]

If a broker sustains 140 MiB/s before latency breaches SLO and policy permits 70% utilization in normal operation:

\[
C_{safe} = 140 \times 0.70 = 98\text{ MiB/s}
\]

`U_target` is a capacity policy chosen by the team from benchmarks and SLOs, not a fixed Kafka limit.

### 4.2. 6-Broker Cluster Example

Suppose six brokers each have a safe capacity equivalent to 98 MiB/s/broker. When one broker fails, the five surviving brokers have a preliminary total capacity of:

\[
C_{N-1} = 5 \times 98 = 490\text{ MiB/s}
\]

If the workload requires 420 MiB/s:

\[
U_{N-1} = \frac{420}{490} \approx 85.7\%
\]

On aggregate, the cluster retains 70 MiB/s of spare capacity in the failure scenario. However, this only holds if partition leaders, replica traffic, and client requests are distributed evenly enough. If the failed broker held hot leaders, a surviving broker can saturate before cluster aggregate capacity is reached.

For mixed produce and consume workloads, do not sum bidirectional MiB/s into a single number and compare it against a producer-only benchmark. Maintain separate budgets for ingress, egress, and inter-broker replication, or benchmark at the exact production mixed ratio so `C_safe` represents the same workload. CPU, disk, and network are also concurrent constraints; hitting aggregate MiB/s does not guarantee every resource still has headroom.

### 4.3. Check Per Broker, Not Just Cluster Totals

For each broker, build a table:

| Broker | Produce leader MiB/s | Fetch egress MiB/s | Replication in/out | CPU | Disk utilization | Network utilization |
|---|---:|---:|---:|---:|---:|---:|
| B1 | Measured | Measured | Measured | Measured | Measured | Measured |
| B2 | Measured | Measured | Measured | Measured | Measured | Measured |
| B3 | Measured | Measured | Measured | Measured | Measured | Measured |
| B4 | Measured | Measured | Measured | Measured | Measured | Measured |
| B5 | Measured | Measured | Measured | Measured | Measured | Measured |
| B6 | Measured | Measured | Measured | Measured | Measured | Measured |

Simulate losing each broker one at a time in lab/staging or recalculate assignments with a workload model. The highest-loaded broker in the failure scenario is the limiting factor. Do not certify N-1 from average capacity sums alone.

### 4.4. CPU Capacity

Broker CPU is consumed by request parsing, serialization/compression, TLS, replication, index/log management, compaction, and request handlers. When a broker is lost, leader load and replication/fetch traffic redistribute; surviving nodes' CPU can increase unevenly.

Monitor:

- Per-process and per-core CPU utilization.
- Request handler idle percent.
- Network processor idle percent.
- Request queue time and local/remote processing time.
- GC pauses, allocation rate, and heap pressure.
- Compaction/replica fetcher thread activity.

Do not watch average CPU alone. One saturated core or request handler pool can spike p99 latency while overall CPU looks low.

## 5. Calculating Storage Headroom for Broker Loss

Disk planning must account for both routine retention and capacity to rebuild replicas after a failure.

### 5.1. Estimating Retained Data

For topics using delete retention, estimate retained payload size before compression:

\[
D_{logical} = R_{payload} \times T_{retention}
\]

Where:

- `R_payload`: payload write byte rate to the topic (bytes/s).
- `T_retention`: retention duration (seconds).

Cluster-wide disk estimate:

\[
D_{cluster} \approx D_{logical} \times K_{compression} \times RF \times (1 + O)
\]

Where `K_compression` is the ratio of compressed bytes to initial payload (e.g., 0.5 means 50% remaining); `RF` is replication factor; and `O` is reserve overhead for indexes, segments, batch/protocol variance, retention overshoot, and measurement margin.

This is a preliminary estimate. Replace compression ratio and overhead with per-topic on-disk measurements. Compacted topics cannot be sized simply as `ingress × retention` because storage depends on live keys, tombstones, compaction lag, and churn.

### 5.2. Disk Capacity Example

A topic has:

- Payload ingress: 12 MiB/s.
- Delete retention: 7 days.
- Measured compression ratio: 0.5.
- Replication factor: 3.
- Ignore overhead to illustrate the initial calculation.

Retained payload for one logical copy:

\[
D_{logical}=12 \times 86,400 \times 7 = 7,257,600\text{ MiB}
\]

Equivalent to about 6.91 TiB of payload. After compression, one replica requires about 3.45 TiB; RF=3 requires about 10.36 TiB cluster-wide.

With six brokers and balanced replica placement, average topic storage per broker is approximately:

\[
D_{broker} \approx \frac{10.36}{6} = 1.73\text{ TiB}
\]

When one broker is lost, the cluster loses about 1.73 TiB of that topic's replica data. To restore RF=3 across the five surviving brokers, total distributable free disk must accommodate roughly 1.73 TiB of new replica data, plus overhead and disk reserve. Actual distribution depends on assignment, rack awareness, partition sizes, and chosen target brokers.

### 5.3. N-1 Formula for Disk

In a balanced N-broker cluster with target total replica storage `D_cluster`, replica data lost when one broker fails is approximately:

\[
D_{lost} \approx \frac{D_{cluster}}{N}
\]

Preliminary condition to restore RF across N-1 brokers:

\[
\sum_{i=1}^{N-1} FreeDisk_i \geq D_{lost} + D_{reserve}
\]

Simultaneously, each target broker must individually have enough free disk to hold its assigned replicas; ample total free disk concentrated on a single broker does not allow balanced reassignment.

If a dedicated spare broker exists, replicas can move to the spare node instead of packing onto N-1 brokers. Still, the spare node must be pre-provisioned with matching disk/network and ready to join the cluster per runbook.

### 5.4. Disk Utilization and Reserves

Do not design brokers to run at 100% disk utilization. Leave space for:

- Replica reassignment and recovery.
- Retention overshoot from segment rolling/deletion delays.
- Compaction temporary files and cleaner activity.
- Log indexes, metadata, checkpoints, and internal topics.
- Traffic and retention growth during an incident.
- Disk imbalance across brokers.

A policy might set normal operational thresholds around 65–75% capacity and hold the remainder as headroom, but the specific number should reflect workload, data growth rate, detection/resolution time, and disk expansion lead time. Do not treat 75% as a hard Kafka limit.

### 5.5. Disk Throughput and IOPS

Free space does not mean disks are fast enough. After a broker loss, surviving brokers may simultaneously:

- Append incoming produce data.
- Serve consumer fetches.
- Read/write replica catch-up data.
- Run log cleaner/compaction.
- Flush metadata and indexes.

Benchmarks must measure disk throughput and latency under comparable workloads. Monitor IOPS, queue depth, await/latency, utilization, and read/write bytes. If reassignment pushes disk latency past SLO, throttle reassignment speed and split into batches.

## 6. Network Headroom During Broker Loss

The network must handle client ingress, consumer egress, inter-broker replication, and metadata/control traffic. When one broker fails:

- Producer requests shift to new leaders.
- For partitions whose leaders moved, consumer fetches shift to the new leader brokers once clients refresh metadata. Consumers normally read from leaders; follower fetching only applies when rack-aware/follower fetching is configured.
- Replica fetchers transfer data to restore replicas.
- Clients may reconnect simultaneously, creating connection/request bursts.
- Cross-rack/cross-zone traffic may increase if leader/replica placement shifts.

### 6.1. Estimating Rebuild Bandwidth

To rebuild `D_rebuild` bytes of replicas within target time `T_rebuild`:

\[
B_{rebuild} = \frac{D_{rebuild}}{T_{rebuild}}
\]

For example, transferring 1.73 TiB in 2 hours:

\[
B_{rebuild} \approx \frac{1.73 \times 1024^2\text{ MiB}}{7200\text{ s}}
\approx 252\text{ MiB/s}
\]

This is the payload throughput required for rebuilding under ideal calculation. Actual networks also incur protocol overhead, replication fan-out, retries, cross-zone costs, and contention with client traffic. Measure effective replication throughput rather than treating 252 MiB/s as an exact configuration setting.

### 6.2. Do Not Exhaust the Network on Reassignment

Reassignment that runs too fast can spike consumer fetch/producer latency or saturate network processors. Reassignment that runs too slowly extends the window during which the cluster operates with reduced redundancy.

Maintain separate budgets for:

- Client produce/consume traffic.
- Steady-state inter-broker replication.
- Re-replication/reassignment bursts.
- Cross-rack/cross-zone transfers.
- Operational traffic and headroom.

Monitor per-broker network bytes in/out, NIC utilization, packet drops/retransmits, request latency, and replica lag. When throttling reassignment, pick a speed fast enough to meet RTO without breaching current workload SLOs.

## 7. Memory and Page Cache

Kafka relies heavily on the OS filesystem page cache. Brokers need RAM for JVM heap, native memory, network buffers, thread stacks, and page cache. Do not allocate all RAM to the JVM heap.

When one broker is lost, surviving brokers may serve additional read traffic and replication; page cache hit ratios may drop. If memory pressure forces the OS to reclaim page cache or swap, disk read latency rises and p99 fetch latency can degrade.

Check:

- JVM heap usage and GC pauses.
- Process RSS and native memory.
- OS available memory, page cache, and swap.
- Container memory limits relative to heap + native + page cache needs.
- Page faults and disk read latency during failover.

Do not set `-Xmx` close to the entire container memory limit. Leave ample headroom for native allocations, thread stacks, direct buffers, and OS page cache based on real benchmarks.

## 8. Partition Placement and Leader Balance

Correct replica counts can still create bottlenecks if partition placement is skewed. One broker may hold too many leaders or high-traffic partitions.

### 8.1. Replica Placement

For each partition, check:

- Which brokers hold its replicas.
- Which racks/zones those replicas span.
- Which broker holds the leader.
- Partition log size and traffic.
- ISR size and replica lag.
- Whether target brokers have disk/network/CPU headroom to receive replicas.

Do not balance partition counts alone. A broker with 200 quiet partitions can be far lighter than a broker with 50 high-throughput, long-retention partitions.

### 8.2. Leader Rebalance After Broker Return

When a broker restarts, partitions on it may initially rejoin as followers while leaders stay on other brokers. This can create leader imbalance and alter client load relative to baseline. Follow policy for preferred replica elections/leader distribution, and only rebalance leaders once ISRs are healthy.

Do not force leadership back onto a freshly restarted broker before replicas catch up. Prioritize ISR restoration and throughput stability before rebalancing leaders.

### 8.3. Rack Awareness

Set `broker.rack` on each broker to match real failure domains (rack, AZ, or zone) and verify replica assignments after topic creation/reassignment. If brokers share the wrong rack label, rack-aware assignment will not protect the intended failure domain.

With RF=3 and three independent racks, each replica can live on a distinct rack. If one rack fails, the two remaining replicas can maintain ISR=2 provided both are healthy. With only two racks, one rack can end up holding two replicas of the same partition; losing that rack costs the partition two copies at once.

## 9. KRaft Controller Quorum and Broker Capacity

Kafka KRaft has a separate metadata quorum. Broker replicas handle data partitions; controller voters manage the metadata log/quorum. Data broker fault tolerance does not automatically mean the controller quorum stays healthy.

### 9.1. Controller Voter Count

With quorum majority:

| Controller voters | Surviving majority needed | Voters that can be lost while keeping quorum |
|---:|---:|---:|
| 1 | 1 | 0 |
| 3 | 2 | 1 |
| 5 | 3 | 2 |

Kafka recommends choosing 3 or 5 controllers depending on fault tolerance and cost. Three controllers tolerate one controller failure; five tolerate two. Controllers must be spread across independent failure domains. <Link url="https://kafka.apache.org/43/operations/kraft/" title="Apache Kafka KRaft operations"/>.

### 9.2. Combined Roles and Isolated Controllers

In combined mode, a single process acts as both broker and controller. Losing a node simultaneously reduces data capacity and controller voter count. For critical deployments, separating controller roles lets you maintain brokers without directly reducing the controller quorum; size resources and failure domains for controller nodes separately.

Do not maintain multiple controllers concurrently. Before restarting a controller, check quorum state, leader, and healthy voter count. After restart, wait for the node to rejoin quorum and stabilize metadata replication before proceeding to the next node.

### 9.3. Metadata Quorum Is Not Topic Replication

The KRaft controller quorum and topic partition replication are two distinct layers. RF=3 does not mean the metadata quorum tolerates two controller failures; three controllers do not mean every topic has three replicas. Capacity plans need separate fault-tolerance tables for each.

## 10. N+1 and Redundancy Models

### 10.1. N+1 Brokers

N+1 means the workload runs on N broker capacity units and the cluster provisions one extra standby broker. When a broker fails, the extra broker or spare capacity maintains service capacity.

Two common implementations:

- **Hot spare:** a broker already joined to the cluster with resources ready to take replicas/assignments per plan; do not assume it automatically holds full replica data ahead of time.
- **Distributed headroom:** no dedicated spare node; every broker runs below maximum capacity so the remaining N-1 brokers absorb the load.

A hot spare requires disk/network to receive replicas and catch-up time. Distributed headroom requires every surviving broker to have enough capacity after one broker is lost. Both approaches can be combined.

### 10.2. Model Comparison

| Model | Pros | Cost/limitations |
|---|---|---|
| N brokers without headroom | Lower cost | Losing one broker can overload surviving nodes |
| N-1 distributed headroom | No idle spare node required | Brokers run below maximum capacity during normal operation |
| N+1 hot spare | Dedicated node to absorb replicas/traffic | Costs compute/disk and requires reassignment/failover procedures |
| Rack/zone redundancy | Survives larger failure domains | Needs enough racks/zones, network, and accurate replica placement |

### 10.3. Do Not Reserve Broker Count Alone

N+1 is only meaningful when spare capacity exists across every required resource:

- Enough CPU for leader/follower/request load.
- Enough RAM for heap, native memory, and page cache.
- Enough disk capacity and throughput.
- Enough network capacity for client and inter-broker traffic.
- Broker/partition counts within operational limits.
- Controller quorum retaining majority.
- Capacity for consumer group and Streams task rebalances.

Adding one broker while disk or network remains saturated on surviving nodes means the cluster has not achieved N+1 under SLO.

## 11. Planned Maintenance Procedure for a Broker

The goal of maintenance is to minimize time in a reduced-redundancy state and avoid taking down multiple replicas of the same partition simultaneously.

### 11.1. Pre-Checks

Before stopping a broker:

1. Identify all partition replicas and leaders currently hosted on the broker.
2. Verify ISRs are healthy and there are no persistent under-replicated or offline partitions.
3. Verify surviving brokers have CPU, disk, and network headroom.
4. Check controller quorum health and failure domains.
5. Check whether any reassignment or other maintenance is running.
6. Save the current replica assignment for rollback.
7. Confirm the scope: temporary restart vs. permanent decommission.
8. Notify application owners and monitor SLOs during the maintenance window.

Do not start if the cluster already has a failed broker, missing ISRs, nearly full disks, or a degraded controller quorum. When redundancy is already reduced, maintaining another node can cause partitions to lose write quorum or leaders.

### 11.2. Temporary Restart

For a brief restart where the broker returns with its existing storage:

1. Verify healthy replica placement and ISRs.
2. Stop the broker using the graceful/controlled shutdown procedure for your Kafka version and deployment platform.
3. Monitor leader elections, ISR, and producer/consumer latency.
4. Complete OS or JVM updates/changes.
5. Start the broker and wait for all replicas to catch up and rejoin ISR.
6. Check leader distribution and preferred replica balance per policy.
7. Proceed to the next broker only after the cluster returns to a healthy state.

Full partition reassignment is unnecessary for every brief restart if the broker returns with intact log data and the cluster has sufficient headroom. However, if the goal is freeing a host/rack or migrating data permanently, perform a planned reassignment/decommission.

### 11.3. Permanent Decommission

When permanently removing a broker from the cluster, move all of its replicas to other brokers before shutting down/unregistering:

1. List partition replicas on the broker being retired.
2. Generate a reassignment plan targeting destination brokers with sufficient disk/network.
3. Verify the plan does not place two replicas of the same partition on the same broker or violate failure-domain policy.
4. Save the current assignment for rollback.
5. Execute reassignment in small batches with appropriate throttling.
6. Verify progress; wait for new replicas to catch up and reassignment to finish.
7. Confirm no replicas remain on the old broker.
8. Shut down and unregister the broker using the version-appropriate procedure.

Kafka documentation describes `kafka-reassign-partitions.sh` with `--generate`, `--execute`, and `--verify` modes. Candidate plans generated by the tool do not evaluate every hotspot or capacity constraint; operators must review assignments before executing. <Link url="https://kafka.apache.org/43/operations/basic-kafka-operations/" title="Apache Kafka basic operations: partition reassignment"/>.

### 11.4. Moving Replicas with the Reassignment CLI

Example executing a reviewed reassignment JSON file:

```bash
bin/kafka-reassign-partitions.sh \
  --bootstrap-server kafka-1:9092 \
  --reassignment-json-file broker-1-move.json \
  --execute
```

Verify progress using the same file:

```bash
bin/kafka-reassign-partitions.sh \
  --bootstrap-server kafka-1:9092 \
  --reassignment-json-file broker-1-move.json \
  --verify
```

Save the prior assignment output returned by the CLI for rollback planning. Do not hand-craft an example JSON file and run it directly in production; extract the live assignment, review target brokers, and test in a comparable environment.

### 11.5. Throttling Reassignment

Reassignment creates network, disk read/write, and CPU load. Replication throttles can cap transfer speeds, though you must understand version-specific configs and remove throttles afterward.

Tune speed based on:

- Client produce/fetch latency.
- Replica lag and expected recovery time.
- Disk utilization/latency.
- Network utilization and cross-zone traffic.
- ISR shrink/expand and under-replicated partitions.

If the throttle is too low, the cluster stays in reduced redundancy longer. If too high, reassignment can degrade client SLOs. Choose a rate grounded in measurements with active monitoring.

## 12. Decommissioning Brokers and Log Directories on Newer Kafka Releases

Some newer Kafka releases support cordoning brokers/log directories before moving replicas and unregistering brokers. For example, Kafka 4.4 documentation describes `cordoned.log.dirs` and the decommissioning workflow. Features and syntax are version-dependent; do not apply commands from 4.4 documentation to older clusters without verification. <Link url="https://kafka.apache.org/44/operations/basic-kafka-operations/" title="Apache Kafka 4.4 broker and log directory decommission"/>.

On releases without cordon support, use the reassignment/maintenance procedures supported for that release. Always verify the broker holds zero remaining replicas before unregistering or wiping storage.

## 13. Estimating Replica Recovery Time

When a broker fails, service failover and replica rebuild can happen concurrently, but they represent two distinct milestones.

### 13.1. Rebuild Time

Estimate data transfer duration:

\[
T_{rebuild} \approx \frac{D_{rebuild}}{B_{effective}}
\]

Where:

- `D_rebuild`: total replica bytes to rebuild.
- `B_effective`: effective replication throughput after accounting for contention with client traffic and overhead.

For example, 1.73 TiB to rebuild at 150 MiB/s effective throughput:

\[
T \approx \frac{1.73 \times 1024^2}{150} \approx 12,400\text{ s} \approx 3.45\text{ hours}
\]

Actual time can be longer due to throttles, uneven partition sizes, disk contention, network contention, broker throttling, and replica fetch scheduling. Measure actual rates in lab/staging.

### 13.2. Recovery Does Not Rebuild All Partitions Simultaneously

Kafka moves replicas per partition and bounds concurrency/throughput per broker. Some partitions finish early while large partitions or busy target brokers extend the overall maintenance window. Track per-partition reassignment progress and replica lag rather than relying on total bytes alone.

### 13.3. RTO and Redundancy Recovery

Separate these milestones:

| Milestone | Meaning |
|---|---|
| Failure detected | Broker/host detected as unavailable |
| Leader available | Partitions have valid leaders |
| Service recovered | Producers/consumers meet acceptable processing SLOs |
| ISR stable | Surviving replicas are healthy and ISRs are stable |
| RF restored | Replica assignments return to target replication factor |
| Capacity restored | CPU/disk/network headroom returns to planned state |

An incident may reach "service recovered" within seconds while taking minutes or hours to reach "RF restored." Do not close an incident just because producers resume writing successfully.

## 14. Consumer and Streams Capacity During Broker Loss

Broker loss can trigger leader movement, consumer reconnects, and group rebalances. Consumer fetch load can shift onto other brokers, and consumer groups may temporarily accumulate lag.

For consumers:

- Measure fetch throughput and processing throughput per instance.
- Reserve CPU/network for consumers reading from new leader brokers.
- Inspect `max.partition.fetch.bytes`, `fetch.max.bytes`, and batch memory.
- Use bounded worker pools and backpressure to avoid memory spikes as backlogs grow.
- Do not commit offsets past unprocessed records when processing asynchronously.

For Kafka Streams:

- Account for task migration and state restore load.
- Provision disk headroom for local state stores and changelog restores.
- Use standby replicas if RTO requires them and enough instances exist.
- Monitor restore lag, standby lag, rebalance latency, and processing throughput.
- Do not assume a spare broker equates to a spare Streams instance.

## 15. Monitoring During Failure and Maintenance

Dashboards should capture baselines beforehand and separately display failure, maintenance, reassignment, and recovery phases.

| Group | Indicators | Alerts |
|---|---|---|
| Availability | Offline partitions, unavailable leaders, broker up/down | Leaderless partitions or unplanned broker loss |
| Replication | Under-replicated partitions, ISR shrink/expand, replica lag | ISR below min ISR or replica lag not shrinking |
| Producer | Throughput, p95/p99 latency, error rate, throttling | Throughput drop or rising `NotEnoughReplicas` |
| Consumer | Fetch rate, per-partition lag, processing rate, rebalances | Continuously rising lag or a partition failing to drain |
| CPU | Process/core utilization, request handler idle, GC | Saturated cores/request pools |
| Memory | Heap, RSS, page cache, swap | Swap activity or rising memory pressure |
| Disk | Free bytes, utilization, IOPS, latency, queue depth | Low disk reserve or high I/O wait |
| Network | Bytes in/out, NIC utilization, drops/retransmits | Network near saturation or stalled replication |
| KRaft | Quorum voters, leader, high watermark/lag, controller health | Loss of majority or unstable metadata quorum |
| Reassignment | Partitions in progress, remaining bytes, replication rate | Stalled reassignment or maintenance window overrun |

Exact metric names vary by Kafka version and exporter. Verify live cluster JMX/metrics; do not hard-code dashboards against unverified metric names.

### 15.1. Pre-Incident Alerts to Have in Place

- Broker free disk lower than the replica volume it must absorb on node loss.
- N-1 CPU/network headroom below target.
- Partitions sitting at `ISR == min.insync.replicas` for extended periods.
- Replica placement failing rack/zone distribution policy.
- Controller voters concentrated in a single failure domain.
- A broker holding significantly higher leader bytes/partition counts.
- Persistent under-replicated partitions after rolling maintenance.
- Reassignment throughput below the rate required to meet recovery RTO.

## 16. Practice Lab: Testing N-1 and Maintenance Windows

The lab requires at least a three-broker cluster with RF=3, a multi-partition test topic, an `acks=all` producer, and a lag-monitored consumer group. If testing rack awareness, configure multiple rack labels and matching topology.

### 16.1. Establish Baseline

1. Create a test topic with RF=3, min ISR=2.
2. Send traffic with record-size/key distributions matching the target workload.
3. Run consumers continuously.
4. Record producer throughput/latency, consumer lag, broker CPU/disk/network, ISR, and leader distribution.
5. Verify every partition has full replicas and healthy ISRs.

### 16.2. Simulate Broker Loss

1. Pick a broker and record the partitions/leaders/replicas hosted on it.
2. Stop the broker in the lab to simulate the chosen failure mode.
3. Record time to detect the broker loss and leader election duration.
4. Observe producer errors, p99 latency, consumer lag, and ISR.
5. Confirm the workload still meets service continuity criteria.
6. Restart the broker and wait for replicas to catch up and rejoin ISR.
7. Verify leader distribution and resource usage stabilize.

Do not stop a second broker before the cluster recovers RF/ISR from the first test.

### 16.3. Simulate Decommission

1. Generate a reassignment plan moving replicas off the test broker.
2. Check disk headroom and rack placement on destination brokers.
3. Execute in small batches.
4. Monitor replica lag, disk/network, and client SLOs.
5. Verify reassignment finishes and the old broker holds zero replicas.
6. Shut down/unregister according to your lab version/runbook.

### 16.4. Results Table

| Metric | Baseline | Broker down | Recovery complete |
|---|---:|---:|---:|
| Produce MiB/s | Record value | Record value | Record value |
| Produce p99 latency | Record value | Record value | Record value |
| Max consumer lag | Record value | Record value | Record value |
| Offline partitions | Record value | Record value | Record value |
| Under-replicated partitions | Record value | Record value | Record value |
| Free disk on surviving brokers | Record value | Record value | Record value |
| Network peak | Record value | Record value | Record value |
| Service recovery time | N/A | Record value | N/A |
| RF restoration time | N/A | Recovering | Record value |

Record Kafka version, broker hardware, RF, min ISR, workload, and broker shutdown method. Do not enter hypothetical values in lab reports.

## 17. Troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| Producer receives `NotEnoughReplicas` | ISR is below min ISR | Restore broker/replica, inspect disk/network and ISR; do not arbitrarily lower min ISR |
| Offline partition after broker loss | No eligible replica left to elect leader | Check replica logs/ISR and recovery runbook; weigh RPO before any unclean election |
| Surviving broker has high CPU after failover | Leader traffic and requests shifted onto it | Check leader skew, request handlers, and partition placement |
| Consumer lag spikes | Fetches shifted brokers, rebalances, or processing bottlenecks | Track per-partition lag, fetch latency, and downstream pools |
| Reassignment runs very slowly | Low throttle, busy network/disk, or weak target broker | Measure effective replication rate; tune batching/throttle and target placement |
| Target broker disk nearly full | Capacity plan lacked replica rebuild reserve | Pause next batch, add disk/brokers, or change target placement |
| ISR does not recover after broker restart | Replica lag, faulty log directory, or unstable network | Check broker logs, replica fetchers, and disk health |
| Broker returns but leaders stay unbalanced | Leaders remain on other replicas or preferred election has not run | Inspect leader distribution; rebalance carefully after ISRs stabilize |
| Loss of KRaft quorum during broker maintenance | Combined role or concentrated controller voters | Check voter placement/majority; halt further maintenance |
| Reassignment spikes client p99 latency | Rebuild traffic contends for network/disk/request capacity | Throttle/batch, reduce speed, and watch SLOs |
| Single rack failure loses multiple replicas | Incorrect rack awareness or placement | Check `broker.rack` and assignments; redesign failure domains |

## 18. Production Checklist

- [ ] Failure scenarios defined: process, host, rack/zone, and maintenance.
- [ ] N-1 throughput/latency/lag SLOs documented.
- [ ] Broker capacity measured with production-like RF, acks, compression, and workload.
- [ ] N-1 CPU/request/network capacity sufficient for target workload.
- [ ] Disk headroom sufficient for replica rebuilds and safety reserves.
- [ ] Disk IOPS/latency adequate when appends, fetches, compaction, and reassignment run concurrently.
- [ ] Producers use appropriate `acks`/idempotence; min ISR is not below durability policy.
- [ ] RF and ISR verified per partition.
- [ ] Replica placement distributed across racks/zones matching failure targets.
- [ ] Controller quorum retains majority after one controller/node failure.
- [ ] Combined-role failures account for both data plane and control plane.
- [ ] Reassignment plan prepared, old assignments saved, and verified before decommission.
- [ ] Reassignment throttles budgeted and actively monitored.
- [ ] Maintenance runs only when the cluster is healthy; one node at a time by failure domain.
- [ ] Next maintenance step waits until ISR/RF has recovered.
- [ ] Dashboards cover brokers, replicas, consumers, disk, network, and KRaft quorum.
- [ ] Tested broker loss, broker restart, applicable rack failures, and decommissioning.
- [ ] Reports separate service recovery time from full redundancy restoration time.

## 19. Self-Check Questions

1. How does N-1 capacity differ from simply having N-1 brokers alive in the cluster?
2. Why can producers continue writing after one broker fails under RF=3 and min ISR=2?
3. How do `acks=all` and `min.insync.replicas` interact?
4. Why does "service recovered" not imply RF has been restored?
5. How do you estimate lost replica disk when one broker in a balanced cluster fails?
6. Why does large total free disk across the cluster not guarantee reassignment will succeed?
7. How do you estimate network throughput needed to rebuild replicas within a maintenance window?
8. Why must capacity be measured per broker rather than only cluster-wide?
9. How do `broker.rack` and rack-aware assignment protect failure domains?
10. How many voter failures can 3-voter and 5-voter controller quorums tolerate?
11. Why do combined broker/controller roles complicate maintenance?
12. What is the difference between a temporary restart and a permanent decommission?
13. What are the main steps when using partition reassignment to move replicas?
14. Why must reassignment be throttled while monitoring client SLOs?
15. When is it safe to proceed to maintaining the next broker?

## References

- [Apache Kafka — Basic Operations](https://kafka.apache.org/43/operations/basic-kafka-operations/): graceful shutdown, partition reassignment, leader balance, and broker operations.
- [Apache Kafka — KRaft Operations](https://kafka.apache.org/43/operations/kraft/): controller quorum, voter majority, and failure tolerance.
- [Apache Kafka — Broker Configs](https://kafka.apache.org/43/configuration/broker-configs/): `min.insync.replicas`, `broker.rack`, and broker resource settings.
- [Apache Kafka — Topic Configs](https://kafka.apache.org/43/configuration/topic-configs/): replication-related and retention settings at topic scope.
- [Apache Kafka 4.4 — Basic Operations](https://kafka.apache.org/44/operations/basic-kafka-operations/): broker and log directory cordon and decommission on supported releases.

> Capacity planning for broker loss must evaluate both service continuity and redundancy restoration. RF/ISR keeps partitions available; N-1 CPU, disk, network headroom, and replica placement determine whether the cluster continues meeting SLOs and restores full copies before the next incident occurs.
