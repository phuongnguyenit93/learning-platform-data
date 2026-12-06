# Planning Partitions for Growth and Metadata Limits

Partitions are Kafka's fundamental unit of storage, replication, and work distribution. Increasing the partition count can increase throughput and consumer parallelism, but each partition also creates additional metadata, replica logs, files/indexes, recovery work, and runtime state that brokers and controllers must manage. Partition planning must therefore balance throughput, concurrency, ordering, data growth, and cluster metadata capacity.

There is no single safe maximum partition count applicable to every cluster. Practical limits depend on Kafka version, broker/controller counts, CPU, heap, disk, network, replication factor, partition size, consumer group counts, Kafka Streams/Connect workloads, and metadata change frequency. The right approach is to compute requirements from workloads, benchmark on a production-like configuration, and reserve headroom for growth and recovery.

## 1. What Problem Do Partitions Solve?

A topic is split into multiple partitions. Each partition is an ordered log with its own offset sequence and can be placed on different brokers. Producers write records to partitions; consumer groups distribute partitions across members for parallel processing.

~~~mermaid
flowchart LR
    P["Producers"] --> T["Topic: orders"]
    T --> P0["Partition 0"]
    T --> P1["Partition 1"]
    T --> P2["Partition 2"]
    T --> P3["Partition 3"]
    P0 --> C0["Consumer A"]
    P1 --> C1["Consumer B"]
    P2 --> C2["Consumer C"]
    P3 --> C3["Consumer D"]
~~~

Multiple partitions enable:

- Spreading leaders and replicas across multiple brokers.
- Concurrent reads and writes across partitions.
- Increasing the maximum number of active consumer members in a group subscribed to that topic.
- Sharding load by key and scaling out as needed.

Partitions also incur costs:

- Each replica requires logs, indexes, caches, and runtime state.
- Brokers must manage leaders/followers, fetchers, segments, and file handles.
- Controllers must store and propagate assignment/ISR metadata.
- Consumer groups must assign and rebalance more partitions.
- Kafka Streams may create corresponding tasks and state stores; Connect and internal topics also have their own partitions.

Adding partitions only helps when partitions are the current bottleneck. If the bottleneck is a target database, broker network, disk, or a hot key, adding partitions may not improve throughput.

## 2. Distinguishing Logical Partitions and Partition Replicas

A topic's partition count is the number of logical logs. The replication factor (RF) determines how many replicas each partition has across the cluster.

For example, an `orders` topic with 48 partitions and RF=3:

- Logical partition count: 48.
- Cluster-wide partition replica count: 48 × 3 = 144.
- Each partition has one leader and two followers at full RF.

Across multiple topics, calculate:

\[
P_{cluster} = \sum_{topic} P_{topic}
\]

\[
R_{cluster} = \sum_{topic}(P_{topic} \times RF_{topic})
\]

With B brokers and relatively even placement, the average local replicas per broker is approximately:

\[
R_{broker,avg} \approx \frac{R_{cluster}}{B}
\]

This is a planning average, not a guarantee of actual distribution. Rack awareness, broker capacity, partition size, and assignment can cause individual brokers to vary significantly.

Example:

| Topic | Partitions | RF | Partition replicas |
|---|---:|---:|---:|
| orders | 48 | 3 | 144 |
| payments | 24 | 3 | 72 |
| audit-events | 12 | 2 | 24 |
| **Total** | **84** | | **240** |

With 6 brokers, there are roughly 40 partition replicas per broker on average. Controller metadata manages assignments for 84 logical partitions and their replica/ISR lists; each broker simultaneously maintains local state for the replicas placed on it.

## 3. Gathering Workload Data Before Sizing Partitions

Do not start with "how many partitions should the topic have?" First collect:

| Data | What to know | Impact |
|---|---|---|
| Peak ingress | MiB/s and events/s during peak hours | Producer and broker throughput |
| Record size | Average, p95/p99, batch size | Byte rate, compression, and network |
| Consumer rate | Events/s per worker or thread | Required workers/partitions |
| Processing latency | p95/p99 and maximum processing time | Concurrency and poll/rebalance |
| Backlog recovery | Largest backlog and target drain time | Reserve capacity |
| Key distribution | Key cardinality, skew, and ordering requirements | Hot partitions and partitioner |
| Retention | Duration/bytes to retain | Disk capacity and segment count |
| Replication | RF, `min.insync.replicas`, rack policy | Disk/network and failure tolerance |
| Growth | Growth in events/s, bytes/s, and tenant count | Headroom and expansion plan |
| Consumer groups | Group count, subscribed partitions, and rebalance frequency | Metadata/group coordination |

Measure per topic or workload class. A payment topic has different ordering and durability requirements from an analytics topic; do not use a single formula or threshold for all.

## 4. Calculating Partitions by Throughput

Benchmark to establish the safe throughput of a single partition under production-like conditions: record size, key distribution, compression, acks, RF, `min.insync.replicas`, broker count, and corresponding consumer load.

Let:

- R_peak: peak ingress byte rate of the topic.
- r_partition_safe: benchmarked safe byte-rate throughput of a single partition.

Throughput-based partition estimate:

\[
P_{throughput} =
\left\lceil \frac{R_{peak}}{r_{partition,safe}} \right\rceil
\]

For example, a topic receives 120 MiB/s at peak. Benchmarks show one partition sustains about 3 MiB/s while meeting latency and durability targets:

\[
P_{throughput} = \left\lceil \frac{120}{3} \right\rceil = 40
\]

40 is the figure derived from measured throughput. For 20% headroom to handle bursts and growth, you might pick 48 partitions after checking cluster capacity and metadata cost.

Do not use the peak burst throughput from a brief benchmark as r_partition_safe. Use sustained throughput under prolonged load with replication, consumer fetches, and tail latency within SLO.

### Using Event Rate When Record Size Is Stable

If record sizes are relatively uniform, you can calculate by events/s:

\[
P_{throughput} =
\left\lceil \frac{EventRate_{peak}}{EventsPerSecond_{partition,safe}} \right\rceil
\]

If record sizes vary widely, byte rate is usually more informative than event rate. One partition carrying 10,000 tiny events can be far lighter than 1,000 large events.

## 5. Calculating Partitions by Consumer Parallelism

Within a consumer group subscribed to a single topic, each partition is assigned to at most one member at a time. Therefore, partition count bounds the number of consumer members that can be active concurrently for that topic within the group.

Let:

- λ: peak event rate to process.
- c_worker: safe throughput of one consumer worker/thread.

Workers needed to handle the load:

\[
N_{worker} =
\left\lceil \frac{\lambda}{c_{worker}} \right\rceil
\]

For those workers to run concurrently in the group reading this topic, the partition count must be at least approximately:

\[
P_{consumer} \geq N_{worker}
\]

For example, peak 20,000 events/s; one worker stably processes 600 events/s:

\[
P_{consumer} = \left\lceil \frac{20,000}{600} \right\rceil = 34
\]

If the topic only has 12 partitions, scaling consumer members to 34 does not create 34 parallel readers for that topic. Many members will receive no partitions.

This rule applies to a single topic within one group. When consumers subscribe to multiple topics, assignments are calculated across all topics' partitions and can behave more complexly. A consumer can be assigned multiple partitions; do not assume one member always holds exactly one partition.

### Consumer Concurrency Does Not Automatically Equal Throughput

A consumer can process multiple partitions sequentially or use an asynchronous worker pool. However, asynchronous processing requires proper offset completion tracking so offsets are not committed past unfinished records. Increasing partition counts can raise concurrency, at the expense of higher rebalance, state, and file/log overhead.

## 6. Calculating Partitions for Backlog Recovery

Capacity must cover normal traffic plus draining backlogs after incidents. Let:

- B: event backlog to process.
- T: target drain time.
- λ: ongoing incoming event rate during the drain.

Total processing throughput required:

\[
\mu_{required} \geq \lambda + \frac{B}{T}
\]

If each worker safely processes c_worker events/s:

\[
N_{worker,recovery} =
\left\lceil \frac{\mu_{required}}{c_{worker}} \right\rceil
\]

The partition count required to support this concurrency is at least the number of concurrently active workers needed for the topic, if each worker needs one partition to run in parallel.

Example:

- Post-outage backlog: 1,200,000 events.
- Desired drain time: 600 seconds.
- Ongoing input rate: 20,000 events/s.
- Sustainable throughput per worker: 600 events/s.

\[
\mu_{required} = 20,000 + \frac{1,200,000}{600} = 22,000
\]

\[
N_{worker,recovery} = \left\lceil \frac{22,000}{600} \right\rceil = 37
\]

So recovery requires about 37 concurrently active workers, excluding headroom and uneven load distribution. If throughput benchmarks require 40 partitions, consumer parallelism requires 34 partitions, and recovery requires 37, then:

\[
P_{base} = \max(40, 34, 37) = 40
\]

You can select 48 after verifying headroom, RF, broker capacity, and metadata budget.

## 7. Formula for Initial Partition Count

For a topic, you can use:

\[
P_{base} = \max(P_{throughput}, P_{consumer}, P_{recovery})
\]

Then evaluate other constraints:

- Per-key ordering and long-term stability of partition mappings.
- Broker count, RF, and rack/failure-domain placement.
- Disk/network/CPU capacity and local replicas per broker.
- Metadata/controller budget.
- Consumer group count and state stores/internal topics if using Streams.
- Growth over the topic's lifecycle.

Do not multiply partition count by the replication factor when calculating logical partitions needed for consumer parallelism. RF increases replicas, disk usage, and replication traffic; it does not create additional independent partitions for consumer groups.

## 8. Key Distribution and Ordering Requirements

When producers supply a key, the partitioner typically maps the same key to the same partition to preserve log order for that key while the partition mapping remains unchanged.

Example:

~~~text
key=order-1001 -> partition 3
key=order-1002 -> partition 1
key=order-1003 -> partition 5
~~~

If a single key generates most of the traffic, the partition holding that key can become a hot partition. Increasing total partitions does not split a single key if the partitioner keeps routing that key to one partition.

Before increasing partitions:

- Measure byte/event distribution per partition, not just topic totals.
- Check for key skew and hot keys.
- Determine which entity requires ordering.
- Evaluate custom partitioners or splitting streams if one key carries excessive load.

### Increasing Partitions Can Change Key Mappings

With hash-based partitioners parameterized by partition count, increasing partitions can map existing keys to new partitions for subsequent records. Old records stay in the old partition while new records go to a different partition. Consumers have no natural global ordering across two partitions, so per-key ordering can break across the transition boundary.

If ordering is a business requirement, plan a migration: create a new topic with the target partition count, migrate producers/consumers via a controlled cutover, or design a stable partitioning strategy up front. Do not directly increase partitions solely to scale without evaluating key mappings.

## 9. Calculating Replicas and Broker Load After Choosing Partitions

Once you have P logical partitions, calculate replicas:

\[
ReplicaCount = P \times RF
\]

With 48 partitions and RF=3:

- Logical partitions: 48.
- Total partition replicas: 144.
- In a 6-broker cluster with ideal balance: average 24 local replicas per broker.

This is only a baseline. Check:

- Replica bytes per broker.
- Leader count and leader traffic.
- Follower replication throughput.
- Free disk and headroom per volume.
- Rack awareness and failure-domain separation.
- Replicas a broker must absorb if another broker fails.

A topic with many partitions and tiny data still creates metadata and log overhead. A topic with few partitions that grow huge can cause slow recovery/reassignment and disk imbalance. Balance both partition count and partition size.

## 10. Partition Count and Metadata in Kafka

Every logical partition creates metadata the cluster must maintain, such as:

- Topic ID/name and partition index.
- Replica assignment and preferred replica order.
- Leader, leader epoch, and ISR state.
- Relevant partition/topic configurations.
- State needed by brokers and controllers to coordinate leader elections and replication.

Each broker also manages local replica state, log objects, segments/indexes, fetchers, and runtime structures for the replicas placed on it.

As partition count increases:

- Metadata snapshots and metadata propagation grow larger.
- Brokers must load and manage more partition/replica state.
- Startup, broker registration, controller failover, and metadata replay can take longer.
- Consumer group assignment/rebalance handles more partitions.
- File handles, segment/index files, and page cache metadata increase.
- Replica reassignment and recovery have more units of work.

Metadata overhead is not just the byte size of a metadata record. It is also the CPU/heap required to parse, hold state, propagate updates, process events, and coordinate changes.

### How Does Replication Factor Affect Metadata and Runtime?

RF does not multiply logical partition IDs. A partition remains one partition in metadata, but its replica assignment/ISR lists contain more brokers and more brokers must maintain local replica state. Thus, higher RF increases total replica count, disk/network replication, and local broker state.

For capacity planning, track simultaneously:

- Total cluster-wide logical partition count.
- Total partition replica count.
- Local replica count per broker.
- Metadata size and metadata change rate.
- Controller heap/CPU, metadata load/replay time, and quorum health.

## 11. KRaft Controllers and Metadata Limits

In KRaft, the controller quorum maintains the metadata log and cluster state. The active controller handles metadata mutations such as creating topics/partitions, updating replica assignments, registering brokers, and altering configs.

Partition data logs replicate across brokers on the data plane; the KRaft metadata log replicates across controllers on the control plane. These are distinct logs with separate capacity and monitoring profiles.

Large partition counts enlarge metadata state and snapshots; bursts of topic creation, partition expansion, or mass reassignment generate metadata mutation traffic. If controller CPU/heap or quorum latency is already elevated, creating thousands of partitions at once can slow metadata operations and disrupt cluster coordination.

Monitor:

- Controller quorum availability and leader changes.
- Metadata log append/commit latency.
- Controller CPU, heap, and GC.
- Metadata load/replay/snapshot durations.
- Broker metadata propagation and registration latency.
- Topic/partition/replica counts and rate of change.

Do not infer metadata capacity solely from free disk on brokers. The control plane can become a bottleneck before data disks do.

## 12. Is There a Fixed Maximum Partition Limit?

There is no single safe maximum partition count for every Kafka cluster. A small environment with low RAM, slow disks, and many consumer groups will run into trouble at a lower scale than a cluster with powerful controllers/brokers and benchmarked workloads.

Distinguish between:

- **`num.partitions`:** default partition count for topics created without specifying a count in certain auto-create flows; this is not a hard cluster-wide partition cap and does not alter existing topics.
- **Topic partitions:** configured partition count for a specific topic.
- **Cluster-wide partitions:** sum of logical partitions across all topics, including internal topics.
- **Partition replicas:** total copies distributed across brokers, equal to each topic's partition count multiplied by its RF.
- **Metadata capacity:** the ability of controllers and brokers to hold state, propagate, and process mutations; depends on version and hardware.

Do not rely on an assumed rule like "every broker always handles X partitions." Use benchmarks, failover tests, and metadata load observations on the exact Kafka version you operate.

## 13. Including Internal Topics and Derived Workloads

The partition budget is not only for business topics:

| Internal topic / workload | Impact to include |
|---|---|
| `__consumer_offsets` | Stores committed offsets and group metadata in internal partitions |
| `__transaction_state` | Stores transaction state and internal topic replicas |
| Kafka Streams repartition topics | Creates partitions to redistribute data by key |
| Kafka Streams changelog topics | Stores state store changelogs and replicas |
| Kafka Connect config/offset/status topics | Stores configurations, source offsets, and connector statuses |
| Retry/DLQ topics | Can multiply partitions across processing stages and retry tiers |

A Kafka Streams topology with multiple repartition/changelog topics can push actual partition replicas far higher than input topic partitions alone. Growing consumer groups also increase group metadata and offset workload, even without creating new partitions on business topics.

Internal topics have their own partition count and replication configs. Inspect actual configurations and partition counts in the cluster; do not assume they match business topics.

## 14. Impact on Consumer Groups and Rebalances

Each partition must be assigned to a consumer member within a group. As partition counts grow:

- Assignments contain more entries.
- Rebalances may need to transmit and process more metadata.
- Consumers may maintain more fetch state and handle more partitions.
- Application state stores or offset tracking may expand.
- Low-volume partitions still carry overhead despite low throughput.

More partitions do not always cause noticeably slower rebalances in every cluster; the impact depends on group count, member count, partition assignment strategy, and framework. Measure actual rebalance times.

In Kafka Streams, task counts are derived from source/repartition topic partitions in a subtopology. Increasing partitions can increase task counts and state/changelog footprints. In Connect, actual tasks also depend on the connector and `tasks.max`; increasing topic partitions does not automatically scale task count one-to-one.

## 15. Complete Partition Plan Example

Suppose the `orders` topic has:

- Peak ingress: 120 MiB/s.
- Peak event rate: 20,000 events/s.
- Benchmarked safe throughput per partition: 3 MiB/s.
- Sustainable throughput per consumer worker: 600 events/s.
- Backlog recovery: 1,200,000 events in 10 minutes.
- Ongoing input: 20,000 events/s.
- RF=3, 6-broker cluster.

By throughput:

\[
P_{throughput} = \left\lceil \frac{120}{3} \right\rceil = 40
\]

By consumer parallelism:

\[
P_{consumer} = \left\lceil \frac{20,000}{600} \right\rceil = 34
\]

By recovery:

\[
\mu_{required} = 20,000 + \frac{1,200,000}{600} = 22,000\ events/s
\]

\[
P_{recovery} = \left\lceil \frac{22,000}{600} \right\rceil = 37
\]

Base partition count:

\[
P_{base} = \max(40,34,37) = 40
\]

Choose 48 partitions for roughly 20% headroom above throughput sizing, provided broker/metadata budgets permit.

With RF=3:

\[
ReplicaCount = 48 \times 3 = 144
\]

Across 6 brokers, that averages 24 local replicas/broker for this topic. Verify rack placement, leader traffic, disk bytes, and single-broker loss tolerance before finalizing.

### Decision Table

| Constraint | Partitions required |
|---|---:|
| Throughput | 40 |
| Consumer parallelism | 34 |
| Backlog recovery | 37 |
| Base | 40 |
| Selected with headroom | 48 |
| Replicas at RF=3 | 144 |

The figures above are illustrative. Substitute benchmarks and growth forecasts from your actual workload.

## 16. Creating Topics and Checking Partitions

Create the topic with the calculated partition count and replication factor:

~~~bash
bin/kafka-topics.sh \
  --bootstrap-server kafka-1.example.com:9092 \
  --create \
  --topic orders \
  --partitions 48 \
  --replication-factor 3
~~~

Inspect assignments:

~~~bash
bin/kafka-topics.sh \
  --bootstrap-server kafka-1.example.com:9092 \
  --describe \
  --topic orders
~~~

Increase partition count on an existing topic:

~~~bash
bin/kafka-topics.sh \
  --bootstrap-server kafka-1.example.com:9092 \
  --alter \
  --topic orders \
  --partitions 64
~~~

This alter command increases the partition count. Kafka does not support directly decreasing the partition count of an existing topic; to reduce it, you generally must create a new topic with the target partition count and migrate data/producers/consumers according to a plan.

Increasing partitions does not automatically redistribute replicas of existing partitions. New partitions are created using broker/controller assignment; to move existing replicas, run a separate reassignment.

### The `num.partitions` Setting

The broker property `num.partitions` sets the default for certain topics created without an explicit partition count, especially when auto topic creation is enabled. It is not a total partition limit and does not change existing topics.

In production, create topics deliberately using AdminClient or a reviewed provisioning workflow; consider disabling `auto.create.topics.enable` to prevent topics from spawning with unsuitable default partition counts.

## 17. What Changes When Increasing Partitions?

Before altering:

1. Check key ordering and the partitioner.
2. Recalculate partition replica counts according to RF.
3. Verify broker/controller metadata headroom.
4. Identify affected consumer groups and Kafka Streams states/tasks.
5. Assess how new partitions will receive keys and traffic.
6. Prepare to monitor rebalances, lag, ISR, and disk.

After altering:

- Consumer groups may rebalance to pick up new partitions.
- Producers may start writing records to new partitions.
- Key mappings may shift depending on the partitioner.
- Brokers and controllers process metadata updates and new replica state.
- Kafka Streams may create new tasks or alter task/state distribution.
- Internal topics/repartition strategies may need separate review.

Do not expand partitions across many topics simultaneously without knowing how fast controllers and brokers process metadata changes. Batch changes, verify stability, and proceed incrementally.

## 18. Growth and Partition Budget

Build a forecast over a 12–24 month horizon or your organization's planning cycle:

| Milestone | Peak events/s | Peak MiB/s | Projected partitions | RF | Replica count |
|---|---:|---:|---:|---:|---:|
| Current | 8,000 | 45 | 24 | 3 | 72 |
| +6 months | 12,000 | 68 | 36 | 3 | 108 |
| +12 months | 20,000 | 120 | 48 | 3 | 144 |
| +24 months | 30,000 | 180 | 72 | 3 | 216 |

This is an example growth trajectory; partition counts do not have to be increased at every milestone. You can provision enough partitions up front for the planned horizon if metadata/disk budgets allow and key mapping stability is required.

A cluster-level partition budget must sum:

- Business topics.
- Internal topics.
- Retry/DLQ topics.
- Kafka Streams repartition/changelog topics.
- Kafka Connect internal topics.
- Topics for migration, replay, and testing if sharing the cluster.

Set internal alert thresholds before controllers/brokers approach benchmarked limits. These thresholds are organizational policy, not fixed Apache Kafka defaults.

## 19. Monitoring Partitions and Metadata

Track these metric groups:

| Group | Metrics to watch | Purpose |
|---|---|---|
| Partition inventory | Logical partition count, replica count, partitions per broker | Detect growth and uneven distribution |
| Leader | Leader count, leader traffic per broker | Detect leader imbalance |
| Replication | ISR size, under-replicated/offline partitions, replication lag | Protect durability |
| Storage | Replica bytes, log directory free space, segment count | Capacity and disk headroom |
| Broker runtime | Heap/GC, CPU, request queues, network processor idle, file descriptors | Spot multi-partition overhead |
| Controller | Metadata log/commit latency, heap/CPU, snapshot/replay duration, quorum health | Track metadata capacity |
| Consumer | Rebalance duration, assignment count, lag/age per partition | Assess consumer overhead |
| Streams/Connect | Task count, state restores, changelog/repartition partitions, connector tasks | Track derived partitions |

Exact metric names depend on Kafka version, JMX reporter, and exporter. Verify available metrics on your deployed release; do not assume a generic dashboard shows metadata heap or controller timings under the same names across all versions.

### Suggested Alerts

- Total logical partitions or local replica counts approaching the benchmarked partition budget.
- Sustained rise in controller heap/GC or metadata operation latency.
- Increasing broker startup/metadata load duration after each expansion.
- File descriptors or segment counts approaching OS limits.
- Rising rebalance duration and consumer lag after partition expansion.
- Under-replicated partitions appearing during heavy metadata/reassignment load.
- A single broker exceeding replica bytes or leader traffic headroom.

## 20. Benchmarking and Validating Practical Limits

Benchmarks should closely mirror production:

1. Use realistic record sizes and key distributions.
2. Enable production-like replication factor, acks, and compression.
3. Run expected consumer groups/members and fetch workloads.
4. Scale partitions in steps rather than testing only one final configuration.
5. Track throughput, p95/p99 latency, ISR, disk, network, heap/GC, and controllers.
6. Test rolling restarts, broker failures, leader elections, and consumer rebalances.
7. Measure metadata load/replay times and recovery duration.

Do not benchmark produce throughput alone. A cluster may write fast yet suffer slow startups, lengthy rebalances, or controller overload during large metadata mutations.

### Test Matrix

| Test | What to verify |
|---|---|
| 2x partition increase | Whether throughput scales and how metadata cost changes |
| Increasing RF | Disk/network/ISR impact and recovery time |
| Adding consumer groups/members | Rebalance behavior and coordinator overhead |
| Creating many topics/partitions | Controller metadata load and broker startup |
| Broker rolling restart | Metadata propagation, leader recovery, and consumer impact |
| Broker failure | Replica placement, ISR, and recovery capability |
| Kafka Streams repartitioning | Task count, state restore, and changelog footprint |

## 21. Troubleshooting

| Symptom | Possible cause | Investigation steps |
|---|---|---|
| Adding partitions does not increase throughput | Broker or downstream is the bottleneck; key skew | Check per-partition rates, broker CPU/network/disk, and sink latency |
| Many idle consumers | Consumers outnumber assignable partitions | Check group assignment and subscriptions |
| One partition always has high lag | Hot key or traffic skew | Measure input bytes/events per partition and key distribution |
| Slow broker startup | Many local replicas, log/segments, or large metadata load | Inspect startup logs, disk, file handles, heap, and metadata load |
| Controller slows down during topic creation | Burst of metadata operations or controller resource pressure | Monitor quorum/metadata latency and split into smaller batches |
| Long rebalances after partition expansion | Large assignments, many groups, or framework state migration | Measure rebalance duration, group size, and task restores |
| Disk grows faster than expected | Unaccounted RF, retention, compression ratio, or internal topics | Reconcile logical partitions, replica bytes, and log dirs |
| Per-key ordering breaks after partition increase | Keys mapped to different partitions after count change | Review partitioner and migration/cutover strategy |

## 22. Production Checklist

- [ ] Peak events/s, bytes/s, record size, and growth forecast documented per topic.
- [ ] Safe per-partition throughput benchmarked with production-like RF/acks/compression.
- [ ] Partition count sized for throughput, consumer parallelism, and backlog recovery.
- [ ] Ordering requirements, key skew, and partition-increase impact evaluated.
- [ ] Logical partition count and partition replica count calculated separately.
- [ ] Average local replicas and headroom verified per broker/rack.
- [ ] Internal topics, retry/DLQ, Streams repartition/changelog, and Connect topics included.
- [ ] Metadata load, controller quorum, heap/CPU, startup/replay, and metadata change rate assessed.
- [ ] Disk, segment/index, file descriptor, and page cache overhead verified.
- [ ] Internal partition budget grounded in benchmarks rather than generic rules of thumb.
- [ ] Topics created intentionally with defined partition counts; auto topic creation controlled.
- [ ] Migration plan documented if partition count ever needs reduction.
- [ ] Partitions increased in batches while monitoring rebalances, ISR, latency, and SLOs.
- [ ] Failover, rolling restart, and recovery benchmarked before finalizing capacity.

Partition counts must satisfy throughput, consumer parallelism, and recovery objectives, yet every partition also adds replicas, runtime state, and metadata for brokers and controllers to manage. Calculate from actual workloads, include internal topics and replication factors, verify key ordering, and validate with benchmarks and failover tests on your exact Kafka version. A solid partition plan handles current load and leaves room for growth without pushing cluster metadata and operations past capacity.
