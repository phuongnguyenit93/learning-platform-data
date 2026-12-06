# Balancing Replicas, Leaders, and Disk Capacity

Kafka stores each partition as a set of replicas distributed across brokers. One replica in the set is the leader, receiving produce/fetch requests and coordinating replication; the remaining replicas keep up with the leader's log. When partitions or replicas are unevenly distributed, some brokers can handle more requests, network traffic, and disk I/O than the rest. If disk usage is also skewed, a broker can approach full capacity even when the overall cluster still has ample free space.

Balanced operations require addressing three distinct layers: **replica placement** determines which brokers hold data; **leader placement** determines which brokers serve primary traffic; **log directory placement** determines which disk/path inside a broker holds each replica. These three layers are related, but they are not a single operation. Proper balancing distributes load and headroom while preserving replication, ISR, and recoverability.

## 1. Distinguishing Replicas, Leaders, and Log Directories

A topic has multiple partitions. Each partition has a replication factor (RF), the configured number of copies. For example, RF=3 has one leader and two followers:

~~~mermaid
flowchart LR
    P["Producer / Consumer"] --> L["Broker 1: Leader replica"]
    L --> F2["Broker 2: Follower replica"]
    L --> F3["Broker 3: Follower replica"]
    L --> D1[("Log directory")]
    F2 --> D2[("Log directory")]
    F3 --> D3[("Log directory")]
~~~

| Concept | Meaning | Balancing affects |
|---|---|---|
| Replica | Copy of a partition's log on a broker | Disk, replication network, recovery |
| Leader replica | Replica currently serving writes and reads under the leader/follower model | Produce/fetch traffic, request load |
| Follower replica | Replica fetching data from the leader to keep up with the log | Network, disk writes, and replication lag |
| Log directory | Directory/volume storing a replica's segments on a broker | Capacity and I/O across disks |
| ISR | Set of replicas currently eligible and in sync with the leader | Durability and safe leader election capability |

A broker may hold many replicas while only a fraction of them are leaders. Therefore, balancing total replica counts does not guarantee balanced request load. Conversely, equal leader counts do not guarantee equal disk usage because partitions vary in size and throughput.

## 2. Three Common Types of Imbalance

### Replica imbalance

Some brokers hold too many replicas while others hold few replicas or have plenty of free capacity. This can skew disk usage, follower replication traffic, and recovery times.

### Leader imbalance

One broker holds too many partition leaders. That broker handles most produce requests and often consumer fetch requests as well, making its CPU, network, and request handlers busier than other brokers.

### Disk/log directory imbalance

A broker has multiple volumes or log directories, yet replicas are concentrated on one volume. One disk may become nearly full or show high latency while other volumes remain largely empty.

~~~mermaid
flowchart TD
    A["Collect replica, leader, disk, and traffic metrics"] --> B{"Type of imbalance?"}
    B --> C["Replica placement"]
    B --> D["Leader placement"]
    B --> E["Log directory placement"]
    C --> F["Inter-broker replica reassignment"]
    D --> G["Preferred leader election / reassignment"]
    E --> H["Replica log-dir reassignment"]
    F --> I["Verify ISR, traffic, and disk"]
    G --> I
    H --> I
~~~

Before making changes, identify the exact imbalance layer. Running preferred leader election does not move replicas to other brokers. Moving replicas does not necessarily balance leader traffic immediately. Adding a disk to a broker also does not automatically move existing replicas onto the new volume.

## 3. Gathering Current State

Start by capturing partition, replica, leader, and ISR distribution:

~~~bash
bin/kafka-topics.sh \
  --bootstrap-server kafka-1.example.com:9092 \
  --describe
~~~

Key fields in the output:

- Partition: partition index.
- Leader: broker ID currently acting as leader.
- Replicas: list of brokers holding replicas in assignment order.
- Isr: set of replicas currently in sync.

Example:

~~~text
Topic: orders  Partition: 0  Leader: 1  Replicas: 1,2,3  Isr: 1,2,3
Topic: orders  Partition: 1  Leader: 1  Replicas: 1,3,4  Isr: 1,3,4
Topic: orders  Partition: 2  Leader: 2  Replicas: 2,3,4  Isr: 2,3,4
~~~

In this example, broker 1 is leader for two partitions, while broker 2 leads one partition. Three lines alone are not enough to conclude the cluster is unbalanced; you need statistics across all topics, partitions, leaders, replica sizes, and traffic.

### Inspecting log directories and replica sizes

~~~bash
bin/kafka-log-dirs.sh \
  --bootstrap-server kafka-1.example.com:9092 \
  --describe \
  --broker-list 1,2,3,4
~~~

This command returns log directories, replica partitions, and log sizes per broker. Use the output to find:

- Which volumes are nearly full.
- Which replicas consume the most space.
- Which brokers hold more data than expected.
- Which log directories are offline or reporting errors.

Also check OS-level filesystem metrics: free space, inodes, disk utilization, read/write latency, and queue depth. Kafka log sizes do not include non-Kafka filesystem overhead such as application logs, temporary files, or other data sharing the same volume.

### Collecting leader and traffic metrics

Monitor at least:

- Leader partition count per broker.
- Total replica count and total replica bytes per broker.
- Produce/fetch bytes and request rates per broker/topic.
- Request handler idle, network processor idle, and request latency.
- Under-replicated partitions, ISR shrinks/expands, and offline partitions.
- Disk free bytes, I/O latency, and throughput per log directory.

Leader count is only a proxy. A leader for a very high-traffic partition can be heavier than many leaders of low-activity partitions. When per-topic/partition metrics are available, prioritize balancing by traffic and data size rather than count alone.

## 4. Building a Balance Table Before Making Changes

Create a per-broker inventory:

| Broker | Leader count | Replica count | Replica bytes | Disk used | Disk free | Produce/fetch load |
|---|---:|---:|---:|---:|---:|---|
| 1 | 120 | 360 | 4.2 TB | 78% | 22% | High |
| 2 | 95 | 340 | 3.8 TB | 70% | 30% | Medium |
| 3 | 70 | 310 | 3.1 TB | 61% | 39% | Low |
| 4 | 75 | 320 | 3.4 TB | 66% | 34% | Medium |

This is illustrative data. An actual table should break down by volume/log directory and record the snapshot timestamp.

A cluster can have nearly equal replica counts yet large discrepancies in replica bytes. Likewise, equal leader counts can yield uneven throughput due to hot keys or skewed workloads. Set balancing objectives across multiple metrics:

1. No broker exceeds the defined disk capacity threshold.
2. Replica bytes are reasonably distributed by volume capacity and performance.
3. Leader traffic is not overly concentrated on a few brokers.
4. Replicas of the same partition do not violate fault-domain/rack placement.
5. ISR remains stable throughout the change.

Do not force every number to be strictly identical. Broker disk sizes, networks, and hardware may differ; balancing must account for each broker's actual capacity.

## 5. Calculating Disk Capacity and Headroom

Estimate topic capacity before replication. The input rate in the formula should be the byte rate actually persisted to the log after compression, or adjusted from ingress rate by the compression ratio:

\[
LogicalStorage \approx IngressBytesPerSecond \times RetentionSeconds
\]

Total physical storage across the cluster for a topic can be estimated as:

\[
PhysicalStorage \approx LogicalStorage \times ReplicationFactor
\]

This is an initial estimate. Adjust for compression, compaction, `retention.bytes`, segment/index overhead, transaction metadata, internal topics, and actual distribution.

For example, a topic growing on log at an average of 20 MiB/s after compression, 3-day retention, and RF=3:

\[
LogicalStorage \approx 20 \times 86{,}400 \times 3
= 5{,}184{,}000\text{ MiB} \approx 4.94\text{ TiB}
\]

\[
PhysicalStorage \approx 4.94 \times 3 = 14.82\text{ TiB}
\]

With 6 brokers ideally balanced, each broker stores an average of about 2.47 TiB for this topic. In practice, add other topics, internal topics, and headroom; leader/follower placement and partition sizes can cause individual brokers to deviate from the average.

### Reserving operational headroom

Never plan for disks to run near 100%. Kafka needs free space to:

- Ingest new data while retention has not yet deleted old segments.
- Reassign replicas and hold both source and target copies during copying.
- Recover from broker failures or rolling maintenance.
- Absorb traffic bursts and retention changes.
- Keep the OS and other processes operating stably.

A 20–30% headroom figure can serve as a starting point in some environments, though it is not a universal threshold. Choose based on data growth rate, detection/response time, reassignment speed, volume size, and single-broker loss scenarios.

For each broker or volume, calculate:

\[
RequiredFreeSpace \geq GrowthDuringResponseWindow + ReassignmentReserve
\]

If a broker may need to absorb additional replicas when another broker fails, capacity planning must model degraded cluster states, not just steady state.

## 6. Replica Placement and Rack Awareness

Replica placement determines which brokers store copies of each partition. The goal is not only evenly spreading replica counts, but also separating failure domains.

With three racks, an RF=3 partition should be spread across three racks when infrastructure and configuration support it:

~~~text
orders-0:
  leader   -> broker-1 / rack-a
  follower -> broker-4 / rack-b
  follower -> broker-7 / rack-c
~~~

Broker rack configuration:

~~~properties
broker.rack=rack-a
~~~

Every broker must declare the rack matching its physical location/availability zone. Kafka can use rack awareness during replica assignment to avoid placing replicas of the same partition in the same rack when sufficient brokers and conditions exist.

Verify:

- Each broker has an accurate and consistent `broker.rack`.
- Rack count and brokers per rack are sufficient for the replication factor.
- Reassignment JSON does not accidentally place two replicas of the same partition in the same failure domain.
- New brokers declare the right rack before being included in assignments.

Rack awareness does not replace replication factor, ISR, or backups. If an entire rack fails, partitions still need enough synchronized replicas in other racks to keep operating.

## 7. Moving Replicas Between Brokers via Reassignment

Replica reassignment changes the list of brokers storing replicas for a partition. This is the right operation when:

- Adding a new broker and redistributing data.
- Preparing to decommission an old broker.
- One broker is nearly full while others have remaining capacity.
- Fixing replica placement or rack distribution.

For example, partition `orders-0` currently has replicas `1,2,3` and needs to move to `2,3,4`:

~~~json
{
  "version": 1,
  "partitions": [
    {
      "topic": "orders",
      "partition": 0,
      "replicas": [2, 3, 4]
    }
  ]
}
~~~

Save the JSON into a reviewed reassignment file, then execute:

~~~bash
bin/kafka-reassign-partitions.sh \
  --bootstrap-server kafka-1.example.com:9092 \
  --reassignment-json-file reassignment.json \
  --execute
~~~

Check progress:

~~~bash
bin/kafka-reassign-partitions.sh \
  --bootstrap-server kafka-1.example.com:9092 \
  --reassignment-json-file reassignment.json \
  --verify
~~~

Kafka creates the replica on the destination broker, copies data, and brings the new replica into the appropriate state before finalizing the assignment change. During copying, both source and destination brokers incur extra disk/network I/O. Never delete old replica data manually to force reassignment completion.

### Generating a suggested assignment

Given a list of topics to move and target brokers, you can use `--generate`:

~~~bash
bin/kafka-reassign-partitions.sh \
  --bootstrap-server kafka-1.example.com:9092 \
  --topics-to-move-json-file topics-to-move.json \
  --broker-list "1,2,3,4,5,6" \
  --generate
~~~

The output of `--generate` is a proposed assignment, not an applied command. Review the JSON to check replica counts, rack distribution, broker capacity, and leader placement before running `--execute`.

### Throttling reassignment

Replica copying can contend for network and disk with production traffic. When running large reassignments, set an appropriate throttle as supported by your Kafka version:

~~~bash
bin/kafka-reassign-partitions.sh \
  --bootstrap-server kafka-1.example.com:9092 \
  --reassignment-json-file reassignment.json \
  --execute \
  --throttle 10485760
~~~

This example caps reassignment replication at roughly 10 MiB/s using the corresponding CLI mechanism. Check `--help` and documentation for your exact Kafka release, as options, scope, and throttle application behavior can vary. Start with a low rate, observe ISR, request latency, and disk/network, and raise gradually if the cluster has headroom.

Do not throttle so low that reassignment drags on for days while a source broker is filling up. Do not throttle so high that replication traffic degrades producers/consumers and ISR.

## 8. Balancing Leaders with Preferred Leader Election

When replica placement is sound yet leaders remain concentrated on a subset of brokers, you can move leaders back to their preferred replicas. The replica list in an assignment is ordered; the first replica is the preferred replica.

For example, if a partition has replicas `[1,2,3]`, broker 1 is the preferred replica. If broker 2 is currently leader while broker 1 is in the ISR, preferred leader election can move leadership back to broker 1.

~~~bash
bin/kafka-leader-election.sh \
  --bootstrap-server kafka-1.example.com:9092 \
  --election-type preferred \
  --all-topic-partitions
~~~

You can scope to specific topics/partitions using the CLI's corresponding options:

~~~bash
bin/kafka-leader-election.sh \
  --bootstrap-server kafka-1.example.com:9092 \
  --election-type preferred \
  --topic orders \
  --partition 0
~~~

Preferred leader election does not copy data and does not alter replica assignments. It only transfers leadership to the preferred replica if that replica is eligible. If the preferred replica is not in the ISR, election may not proceed for that partition.

### Automatic preferred leader balancing

Brokers have configurations related to preferred replica election, typically including:

~~~properties
auto.leader.rebalance.enable=true
leader.imbalance.per.broker.percentage=10
leader.imbalance.check.interval.seconds=300
~~~

Automatic balancing can help return leaders to preferred replicas after a broker recovers. However, if the original preferred replica assignment is unbalanced by traffic or broker capacity, auto-rebalance does not solve the root cause. Design a sound assignment first.

### Do not confuse preferred election with unclean election

Preferred election only selects an eligible preferred replica. Unclean leader election can select an out-of-ISR replica when no ISR replicas are available; this risks losing data written on the old leader that was not replicated to the chosen replica.

Never use unclean election as a leader-balancing tool. Consider it only in disaster recovery procedures where data-loss risk is explicitly accepted and operationally approved.

## 9. Balancing Log Directories Within a Broker

A broker can configure multiple log paths:

~~~properties
log.dirs=/data/kafka-1,/data/kafka-2,/data/kafka-3
~~~

Each partition replica is stored in one log directory on the broker. If one volume nears capacity, you can move replicas to another log directory on the same broker via replica log-dir reassignment without changing broker placement.

Example reassignment JSON specifying target log directories per replica:

~~~json
{
  "version": 1,
  "partitions": [
    {
      "topic": "orders",
      "partition": 0,
      "replicas": [1, 2, 3],
      "log_dirs": ["/data/kafka-2", "any", "any"]
    }
  ]
}
~~~

In this example, the replica on broker 1 is targeted to `/data/kafka-2`; the other replicas keep broker-selected directories. The `log_dirs` list corresponds positionally to the `replicas` list. Verify syntax, support, and valid paths for your Kafka version and OS.

Execute using `kafka-reassign-partitions` with the JSON file just like a standard reassignment; monitor progress using `--verify` and `kafka-log-dirs`. Some versions provide a dedicated throttle for `replica alter log dirs`; verify the option before use.

Never manually delete partition directories to free disk space. Doing so can make replicas offline or lose data. Use the reassignment API so Kafka manages copying and metadata updates.

## 10. Adding Brokers, Removing Brokers, and Rebalancing

### When adding a broker

A new broker does not automatically inherit existing replicas. It can join the cluster and receive new partitions or replicas under new assignments, but redistributing existing data typically requires reassignment or a balancing tool such as Cruise Control.

Procedure:

1. Install the broker, configure a unique ID, listeners, storage, rack, and security.
2. Confirm the broker has registered and is operating stably.
3. Verify disk/network/capacity before assigning replicas.
4. Generate a reassignment plan for the topics to redistribute.
5. Review RF, rack placement, leader distribution, and bytes.
6. Execute in throttled batches.
7. Verify ISR, disk, and traffic after each batch.

### When removing a broker

Do not stop or delete a broker from infrastructure before moving off the replicas you need to keep. The broker may be acting as leader or the sole remaining ISR replica for a partition.

General procedure:

1. List all replicas and leaders on the broker to be removed.
2. Select destination brokers with sufficient capacity and matching rack policies.
3. Reassign all needed replicas to destination brokers.
4. Wait for reassignment to finish and confirm sufficient ISR.
5. Confirm the broker holds no managed replicas and zero leaders.
6. Follow the decommission procedure for your Kafka release and KRaft architecture.

If the cluster lacks capacity to hold the data after removing a broker, expand brokers/disks or reduce data per approved retention policy before decommissioning.

## 11. Balancing by Storage Size, Not Just Replica Count

Two partitions can differ in size by orders of magnitude. For example, broker A holds 100 replicas of 10 GB each, while broker B holds 80 replicas of 100 GB each. Broker B holds fewer replicas yet stores far more data.

For planning, use weighted metrics:

- Replica bytes on disk.
- Leader ingress/egress bytes or request rates.
- Follower replication bytes.
- Disk throughput and latency.
- Broker CPU, network, and request handler utilization.
- Volume capacity and data growth rate.

For brokers with heterogeneous hardware, apply capacity weights instead of equal counts. A broker with smaller disks or weaker networking should not receive as many replica bytes as a larger broker.

### Partition hotness and key skew

If one partition experiences high traffic due to skewed key distribution, moving its replica to another broker shifts the load to the new broker without eliminating the hot partition. Inspect producer key distribution, partitioners, consumer assignments, and the feasibility of increasing partitions/repartitioning. Increasing partitions can affect key ordering and stateful consumers; do not treat it as an instant fix without evaluation.

## 12. KRaft Metadata Quorum Is Not a Data Replica

In KRaft, the controller quorum stores the cluster metadata log and elects the controller leader. It is a separate control plane from topic partition replica logs.

| Component | Role | Related balancing |
|---|---|---|
| Broker data replicas | Store partition data and serve produce/fetch | Replica reassignment, leader election, log-dir movement |
| KRaft controller quorum | Store metadata and coordinate metadata changes | Controller membership, quorum availability, and controller placement |

Moving topic replicas does not move the controller quorum. Likewise, balancing controllers does not automatically redistribute partition data. In KRaft clusters, monitor controller quorum health separately; do not decommission a broker without understanding the node's controller/broker roles and quorum requirements for your deployed version.

## 13. Impact of Reassignment on ISR and Durability

Reassignment generates replication traffic. During copying:

- Target replicas must catch up with data from the leader.
- Source and destination brokers consume disk and network bandwidth.
- ISR can fluctuate if replicas slow down or brokers are heavily loaded.
- Producer/consumer request latency can increase.

Maintain replication factor and verify `min.insync.replicas`. For example, RF=3, `min.insync.replicas=2`, and producer `acks=all` require at least two replicas in ISR to accept writes under that policy. If ISR drops below the threshold, producers may receive `NotEnoughReplicas` or `NotEnoughReplicasAfterAppend` rather than continuing writes with lower durability.

Do not lower `min.insync.replicas` or enable unclean election just so reassignment finishes more easily. If replicas lag, diagnose disk/network/broker bottlenecks before altering durability policies.

## 14. Monitoring Progress and Post-Change Verification

During reassignment:

- Monitor `kafka-reassign-partitions --verify` to see which partitions remain pending.
- Monitor under-replicated partitions and ISR shrinks/expands.
- Monitor network throughput and disk utilization on source/destination brokers.
- Monitor produce/fetch latency and error rates.
- Monitor usage per log directory.

After completion:

1. Run `kafka-topics --describe` to confirm replica assignments and ISR.
2. Run `kafka-log-dirs --describe` to confirm log sizes and locations.
3. Summarize leader counts/traffic per broker.
4. Check free disk space and headroom per volume.
5. Check consumer lag, producer latency, and business SLOs.
6. Confirm no active reassignments or `replica alter log dir` operations remain.

Do not rely solely on a successful `--execute` message. `--execute` starts the operation; `--verify` tells you whether reassignment has completed.

## 15. Recommended Order of Operations

If a cluster suffers from replica skew, leader skew, and disk skew simultaneously, address them in a controlled order:

1. **Stabilize the cluster:** resolve offline partitions, failed brokers, missing ISR, or critically full disks first.
2. **Resolve capacity:** add brokers/disks or free space per approved retention policies.
3. **Balance replicas:** reassign in batches, preserving rack placement and replication factor.
4. **Balance log directories:** move replicas off hot/full volumes if needed.
5. **Balance leaders:** run preferred leader election after replica placement stabilizes.
6. **Re-evaluate:** compare disk bytes, leader traffic, ISR, latency, and SLOs against baseline.

Do not perform all changes at once. Running wide-scale reassignment and leader election simultaneously makes it difficult to pinpoint which action caused a traffic spike or ISR churn.

## 16. Troubleshooting

| Symptom | Possible cause | Investigation approach |
|---|---|---|
| Broker nearly full despite free cluster disk | Skewed replica bytes or volume imbalance | Use `kafka-log-dirs`, inventory replica bytes, and reassign |
| Leader count balanced but latency skewed | Partition hotness or uneven traffic | Inspect produce/fetch bytes and request rates per partition |
| Reassignment is slow | Low throttle, weak network/disk, replica lag, or busy brokers | Check `--verify`, replication traffic, disk latency, and ISR |
| Under-replicated partitions rising | Followers failing to keep up with leaders | Check network, disk, CPU, and throttle |
| Preferred election does not move leader | Preferred replica not in ISR or election ineligible | Check ISR and replica ordering |
| Disk full after adding a volume | Existing replicas do not move to new volumes automatically | Use log-dir reassignment and verify paths |
| Losing one rack makes many partitions unavailable | Replica placement not spread across failure domains | Check `broker.rack` and assignments |
| Decommissioning a broker causes offline partitions | Replica move incomplete or insufficient destination brokers | Restore broker if possible, inspect ISR and reassignment |
| Producers encounter `NotEnoughReplicas` | ISR below `min.insync.replicas` | Restore followers/replication; do not arbitrarily lower durability policy |

## 17. Production Checklist

- [ ] Maintain an inventory of replicas, leaders, ISR, replica bytes, and log directories per broker.
- [ ] Monitor free disk, I/O latency, and growth rate per volume.
- [ ] Size capacity for retention, replication factor, compression, compaction, and headroom.
- [ ] Verify `broker.rack` and failure-domain placement.
- [ ] Distinguish replica reassignment, preferred leader election, and log-dir reassignment.
- [ ] Review assignment JSON before `--execute`; preserve replication factor and rack separation.
- [ ] Run reassignment in batches throttled to actual capacity.
- [ ] Monitor ISR, under-replicated partitions, request latency, network, and disk during copying.
- [ ] Never delete log directories or replica files manually.
- [ ] Never use unclean leader election as a balancing tool.
- [ ] Balance leaders only after replica placement stabilizes.
- [ ] Verify assignments, ISR, leader distribution, and log directories after changes.
- [ ] Plan broker decommissioning only after replicas are moved and verified.
- [ ] Monitor KRaft controller quorum separately from data replicas.
- [ ] Test broker/rack loss scenarios and ensure the cluster retains sufficient recovery capacity.

Balancing a Kafka cluster requires considering replica bytes, leader traffic, and individual log directory usage together. Replica reassignment changes which brokers store data; preferred leader election changes which brokers serve partitions; log-dir reassignment moves data between volumes on the same broker. Execute step by step with throttling, and verify ISR, headroom, and SLOs after each batch to improve distribution without sacrificing durability.
