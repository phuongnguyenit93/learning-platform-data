# Standby Replicas, Warmup, and Application Recovery Time

## Objectives

Kafka Streams can maintain local state stores for aggregations, joins, and queries. When an instance holding an active task stops or must move tasks to another instance, the application needs to restore state before resuming full processing. If the state store is large, restore time from the changelog can increase downtime.

Kafka Streams provides **standby replicas** to maintain copies of state stores on other instances and **warmup replicas** to prepare state before transferring active tasks. Both mechanisms reduce recovery time, but they incur CPU, disk, network, and broker capacity costs. You need to understand how they work, their limitations, and metrics to choose the right replica count for your application's RTO.

After this lesson, you will be able to:

- Distinguish between active tasks, standby tasks, and warmup tasks.
- Explain how state stores are restored from changelog topics.
- Configure `num.standby.replicas`, `acceptable.recovery.lag`, `max.warmup.replicas`, and `probing.rebalance.interval.ms`.
- Understand task promotion, probing rebalances, and conditions for a replica to be close enough to become active.
- Estimate recovery time and the costs of standby/warmup replicas.
- Design state stores with appropriate changelogs, replication factors, and state directories.
- Test failovers, rebalances, and restore lag.
- Monitor restore duration, standby lag, and task health.

## 1. Active Tasks and State Stores

Kafka Streams divides a topology into tasks based on input partitions. A task is the smallest unit of processing assigned to a stream thread/instance. For stateful topologies, a task can own state stores to persist aggregation results, joins, or lookup data.

Example topology counting orders by customer:

```java
KStream<String, OrderCreated> orders = builder.stream("orders.created");

orders
    .groupBy((key, event) -> event.customerId())
    .count(Materialized.as("orders-by-customer"));
```

The `orders-by-customer` state store is partitioned by task/partition. Each active task updates the portion of state corresponding to the input partitions it processes. When the application restarts or a task is reassigned to another instance, Kafka Streams must restore that state slice.

### 1.1. Changelog Topics

For state stores with logging enabled (the default for standard materialized stores), Kafka Streams writes state changes to an internal changelog topic. The changelog is the source used to recreate local state stores when a process loses local data.

```mermaid
flowchart LR
    A[Input topic partition] --> B[Active task]
    B --> C[Local state store]
    B --> D[(Changelog topic)]
    D --> E[Standby task]
    E --> F[Standby local store]
    D --> G[Restore after restart]
    G --> H[Recovered local store]
```

Changelogs are typically created and managed by Kafka Streams alongside the application ID. For key-value stores, changelogs normally use compaction to keep the latest value per key; some stores like window/session stores include retention and appropriate cleanup settings. Do not manually modify or delete internal changelog topics while the application is running.

### 1.2. When Is a State Store Recoverable?

A state store needs a reliable recovery source. With a changelog-backed store, a task can restore from valid local state and/or read the missing changelog portion. If logging is disabled for a store, Kafka Streams has no corresponding changelog to recreate state after local state is lost; standby replicas cannot be maintained from that changelog either.

```java
StoreBuilder<KeyValueStore<String, Long>> store =
    Stores.keyValueStoreBuilder(
        Stores.persistentKeyValueStore("orders-by-customer"),
        Serdes.String(),
        Serdes.Long());

builder.addStateStore(store); // Logging enabled by default
```

If intentionally disabling logging:

```java
StoreBuilder<KeyValueStore<String, Long>> localOnlyStore =
    Stores.keyValueStoreBuilder(
        Stores.persistentKeyValueStore("temporary-cache"),
        Serdes.String(),
        Serdes.Long())
    .withLoggingDisabled();
```

The `temporary-cache` store has no changelog to recover from Kafka. Only disable logging when data can be recreated from another source or state loss is acceptable. If fast failover is required, ensure critical state stores have changelogs and internal topics have appropriate replication factors.

## 2. Active Replicas, Standby Replicas, and Warmup Replicas

These three concepts serve distinct roles in the task lifecycle:

| Type | Processes input records? | Maintains state? | Purpose |
|---|---|---|---|
| Active task | Yes | Yes, for current processing | Executes the topology and produces output |
| Standby task | Does not process input like an active task | Yes, updates state from changelog | Ready to take over if active task moves or instance fails |
| Warmup task | Does not yet process input like an active task | Yes, restores/catches up state from changelog | Prepares a nearly caught-up state copy before moving the active task |

A standby replica is a copy maintained continuously on another instance. A warmup replica is an additional copy created during task reassignment when state needs to be prepared at the new destination. A warmup task is not a second active consumer processing business inputs simultaneously.

### 2.1. Standby Replicas

`num.standby.replicas` specifies the number of standby replicas Kafka Streams attempts to maintain per task. Standby tasks read the corresponding changelog partition to keep local state close to the active task. When a task needs to move, a caught-up standby can be promoted to active with much less state needing restoration compared to a full restore.

Example:

```properties
application.id=orders-streams
num.standby.replicas=1
```

With `num.standby.replicas=1`, Kafka Streams tries to maintain one standby per task on a different instance. Sufficient instances and resources are needed for placement; if only one instance exists, a standby cannot be placed on an independent host. A standby is not a byte-for-byte synchronous replica: it can have some changelog lag and require catch-up time upon promotion.

### 2.2. Warmup Replicas

When a rebalance requires moving a task to another instance that does not yet have a sufficiently caught-up standby, Kafka Streams can create a warmup replica. The warmup task restores state from the changelog while the old active task continues processing. Once the warmup reaches the acceptable recovery lag, Kafka Streams triggers a probing rebalance to move the active task to the warmed-up instance.

Warmup replicas reduce the risk of moving a task to an instance that must restore full state while already responsible for processing. They are useful when tasks must migrate due to rebalances, scale-out, or assignment changes. Warmups temporarily consume extra resources, and their concurrency is bounded by `max.warmup.replicas`.

### 2.3. Not Every Restart Requires Warmup

If an instance restarts with an intact, valid local state store, Kafka Streams can reuse local state and read only the missing changelog records. If another instance holds a sufficiently close standby, the task can be promoted from the standby. If no suitable local/standby state exists, the task must restore from the changelog; warmup replicas primarily assist planned task migrations rather than replacing changelogs or core recovery mechanisms.

## 3. How Standby Replicas Are Maintained

When an active task updates a state store, Kafka Streams writes changes to the changelog topic. A standby task on another instance reads the changelog partition and applies updates to its local standby store. The standby does not read input topics to run the processor topology like an active task.

```mermaid
sequenceDiagram
    participant I as Input topic
    participant A as Active task
    participant C as Changelog partition
    participant S as Standby task
    I-->>A: Input record
    A->>A: Update active state store
    A->>C: Write state change
    C-->>S: Read changelog record
    S->>S: Update standby state store
    Note over A,S: Standby state follows active state
```

The changelog replication factor protects state data on Kafka brokers; standby replicas protect via a local state store copy on another Kafka Streams instance. These two mechanisms complement each other:

- The changelog is the durable source to restore from when a local store is lost.
- A standby is a recently updated local copy that shortens promotion time.
- Kafka topic replication factors do not automatically create standby tasks.
- Standby tasks do not replace broker replication or backups.

If a changelog topic has a replication factor of 1 and the broker holding a partition fails, restore capability can be affected even if the application has local standbys. Production deployments typically set the replication factor of internal topics to match cluster standards (for example, 3 when the cluster has enough brokers) and monitor ISR/under-replicated partitions.

## 4. Configuring Standby Replicas

Main configurations related to standby and warmup replicas:

| Property | Meaning | Common Default |
|---|---|---:|
| `num.standby.replicas` | Number of standby replicas per task | `0` |
| `acceptable.recovery.lag` | Maximum lag for a replica to be considered caught up enough for promotion | `10000` records |
| `max.warmup.replicas` | Limit on concurrent warmup replicas created during task migration | `2` |
| `probing.rebalance.interval.ms` | Maximum interval between probing rebalances checking whether warmup replicas have caught up | `600000` ms |
| `replication.factor` | Replication factor for internal topics created by Kafka Streams | `1` |
| `state.dir` | Directory storing local state stores | `/tmp/kafka-streams` on many default setups |

Default values and behaviors may vary across Kafka Streams versions. Check `StreamsConfig`/reference docs for your exact deployed dependency before finalizing production configs.

### 4.1. Java Configuration

```java
Properties props = new Properties();
props.put(StreamsConfig.APPLICATION_ID_CONFIG, "orders-streams");
props.put(StreamsConfig.BOOTSTRAP_SERVERS_CONFIG, "kafka-1:9092,kafka-2:9092");

props.put(StreamsConfig.NUM_STANDBY_REPLICAS_CONFIG, 1);
props.put(StreamsConfig.ACCEPTABLE_RECOVERY_LAG_CONFIG, 10_000L);
props.put(StreamsConfig.MAX_WARMUP_REPLICAS_CONFIG, 2);
props.put(StreamsConfig.PROBING_REBALANCE_INTERVAL_MS_CONFIG, 60_000L);
props.put(StreamsConfig.REPLICATION_FACTOR_CONFIG, 3);
props.put(StreamsConfig.STATE_DIR_CONFIG, "/var/lib/orders-streams");

KafkaStreams streams = new KafkaStreams(topology, props);
streams.start();
```

This is an illustrative configuration; the cluster must have enough brokers to create internal topics with replication factor 3. `acceptable.recovery.lag` is a threshold measured in changelog record lag, not bytes or milliseconds. Choosing a low threshold requires the replica to stay closer to caught up, potentially lengthening warmup; a higher threshold allows earlier promotion, though the task may need to catch up more records after receiving active assignment.

### 4.2. Properties Configuration

```properties
application.id=orders-streams
bootstrap.servers=kafka-1:9092,kafka-2:9092,kafka-3:9092

num.standby.replicas=1
acceptable.recovery.lag=10000
max.warmup.replicas=2
probing.rebalance.interval.ms=60000
replication.factor=3
state.dir=/var/lib/orders-streams
```

All instances of the same logical Kafka Streams application must use the same `application.id` and compatible topology/Serde configurations. `state.dir` is a local path; each process on the same host needs its own directory or non-conflicting state directory layout. Never share a single state directory across multiple running processes.

## 5. `acceptable.recovery.lag` and Promotion Conditions

Standby/warmup replicas do not necessarily have to match the active task's offset at every moment. Kafka Streams uses `acceptable.recovery.lag` to determine whether a replica is close enough to the changelog partition's end offset.

Example:

| Replica | Changelog Lag | `acceptable.recovery.lag` Threshold | Considered Caught Up? |
|---|---:|---:|---|
| Standby A | 0 | 1,000 | Yes |
| Standby B | 800 | 1,000 | Yes |
| Warmup C | 4,500 | 1,000 | Not yet |

This is an arithmetic example, not cluster measurements. Once a replica meets the threshold, it becomes eligible for assignment/promotion under Kafka Streams' rebalancing mechanism. This does not mean the task is instantaneously ready in all situations: rebalancing, task initialization, opening local stores, and remaining catch-up can still take time.

### 5.1. Choosing the Threshold Based on State Update Rate

The threshold must balance warmup waiting time against remaining catch-up after promotion:

- Small threshold: replica must stay closer to the active changelog; reduces remaining work after promotion, but warmup may take longer.
- Large threshold: replica qualifies as caught up sooner; faster promotion, but the task may have to process more missing changelog records.
- Zero threshold: requires the replica to reach the observed end offset; under continuous streams, this can be hard to achieve if state is constantly changing.

Measure changelog generation rate, restore throughput, and rebalance duration in a production-like environment. Do not pick thresholds based solely on default numbers.

### 5.2. Lag Is Not State Size

Recovery lag is the count of changelog records behind, not directly the byte count or restore duration. A single record could be tiny or hold a large value. Two tasks with the same lag of 1,000 records can have vastly different restore times.

When evaluating readiness, combine record lag with:

- Restore records/second and bytes/second where metrics are available.
- State store size on disk.
- Compaction and actual number of records needing replay.
- CPU, disk I/O, network, and broker throughput.
- Time from task assignment until the state store is ready.

## 6. Probing Rebalance and Warmup Lifecycle

Warmup replicas typically appear when an assignment needs to migrate a task, yet no sufficiently caught-up standby exists on the target instance. Rather than immediately dropping the old active task and starting a full restore on the new instance, Kafka Streams can keep the old active task running while assigning a warmup task to the target instance.

```mermaid
flowchart TD
    A[Rebalance requests task move] --> B{Caught-up standby on target instance?}
    B -- Yes --> C[Promote standby to active]
    B -- No --> D[Create warmup replica]
    D --> E[Restore state from changelog]
    E --> F{Lag <= acceptable.recovery.lag?}
    F -- Not yet --> G[Continue warmup]
    G --> E
    F -- Reached --> H[Probing rebalance]
    H --> I[Move active task to target instance]
    C --> J[Continue processing topology]
    I --> J
```

`probing.rebalance.interval.ms` sets the maximum time between rebalances used to probe whether warmup replicas are close enough to take over tasks. If this interval is too long, a warmup may already be ready while task handoff waits for the next probe. If set too small, rebalances may happen too frequently, adding overhead.

### 6.1. `max.warmup.replicas`

`max.warmup.replicas` limits the number of warmup replicas created simultaneously during reassignment. This limit prevents a single rebalance from triggering too many concurrent state restores, which would strain brokers, disks, and networks.

A higher value can shorten total migration time across many tasks if the cluster has spare capacity. A lower value bounds resource consumption, though tasks may have to warm up in multiple waves. Choose based on task count, state size, and restore capacity.

### 6.2. Rebalancing Is Not Instant Failover

Kafka Streams must detect failed instances, coordinate group membership, recompute assignments, and start tasks. Standbys reduce state restoration time; they do not eliminate failure detection, rebalancing, or initialization time. During correlated failures (multiple instances/brokers failing), standbys may lack sufficient copies or also lag behind.

## 7. Estimating Recovery Time

Application recovery time (RTO) depends on several components:

\[
T_{recovery} = T_{detect} + T_{rebalance} + T_{promote} + T_{catchup} + T_{resume}
\]

This is a decomposition model for planning; some phases may overlap. When warmup runs prior to a probing rebalance, most of `T_catchup` occurs before active task handoff. When promoting a lagging standby, catch-up may occur after promotion. When measuring RTO, standardize the start marker (e.g., last successful processing) and end marker (e.g., stable output resumed).

Where:

- `T_detect`: time to detect process/instance disconnection.
- `T_rebalance`: time for group coordination and computing new task assignments.
- `T_promote`: time to open/initialize state stores and transition the replica to active.
- `T_catchup`: time to apply missing changelog records.
- `T_resume`: time for throughput to return to steady state.

With a caught-up standby, `T_catchup` is typically much smaller than a full state restore. Without a suitable standby, the task must recover from valid local state or read more of the changelog; duration grows with state size and restore throughput.

### 7.1. Example Restore Time Calculation

Suppose a task has 12 million changelog records to restore, measured restore throughput is 80,000 records/second, and initialization/rebalance takes 8 seconds:

\[
T_{restore} \approx \frac{12,000,000}{80,000} + 8 = 158\text{ seconds}
\]

If a standby only lags by 24,000 records:

\[
T_{catchup} \approx \frac{24,000}{80,000} = 0.3\text{ seconds}
\]

These calculations are purely illustrative. Real restoration is affected by compaction, record size, RocksDB flush/compaction, disk throughput, network, CPU, rebalances, and the rate of new changelog generation. Measure from metrics and failover drills rather than treating formulas as SLO commitments.

### 7.2. RTO and RPO

Standby replicas primarily reduce RTO by keeping state nearly caught up. Local standbys are not an independent durability source: state recoverability and RPO depend on durably written changelogs, producer/transaction semantics, and replication of Kafka internal topics. If the changelog replication factor is low or brokers lose data, standbys cannot replace durable replicas on brokers.

With `processing.guarantee=exactly_once_v2`, Kafka Streams coordinates input offsets, changelogs, and output records inside Kafka transactions per topology; this ensures Kafka-to-Kafka consistency. It does not enlist external databases or APIs into the transaction.

## 8. Instance Count and Failure Domains

Setting `num.standby.replicas=1` does not automatically grant HA if only one instance runs or all instances reside on the same host. Standbys must be placed on a different instance than the active task to survive instance failures.

Example with one task:

```mermaid
flowchart TB
    subgraph HostA[Host A]
        A[Streams instance A<br/>Active task 0]
    end
    subgraph HostB[Host B]
        B[Streams instance B<br/>Standby task 0]
    end
    C[(Changelog partition)] --> A
    C --> B
```

If Host A fails, the task can move to B after the group detects the failure and rebalances. If A and B reside on the same VM/host, a host failure can wipe out both active and standby copies.

### 8.1. Basic Sizing Guidelines

With `N` active tasks and `S` standby replicas per task, the total logical task instances to place is approximately `N × (1 + S)`. This represents placement demand, not an exact instance count formula: one instance can host multiple tasks, while required instance count depends on assignment, concurrency, CPU/RAM/disk, and failure domains.

Some guidelines:

- To maintain one independent standby, at least two instances capable of hosting tasks are required.
- To tolerate multiple instance failures, more standbys and enough surviving instances to host them are needed.
- Spread instances across hosts/racks/zones if tolerating those failure domains is required.
- Provision headroom in CPU, RAM, disk, and network so remaining instances can run active tasks after failover.
- Do not set standby counts higher than the cluster's capacity to store and serve changelogs.

### 8.2. Standbys Have Costs

Standby replicas do not run the processor topology on inputs, but they still consume resources:

- Brokers must store changelogs and serve additional consumer reads.
- Instances must hold local state stores and continuously apply updates.
- Network traffic increases from standbys reading changelogs.
- Disk usage scales with the number of state replicas.
- CPU usage increases from deserializing and applying changelogs.
- Rebalances/restores can create temporary load spikes.

Going from 0 to 1 standby is typically a major jump in resilience; going from 1 to 2 can significantly raise costs. Measure state sizes and failure scenarios before increasing counts.

## 9. State Stores, Changelogs, and Replication Factor

Standbys are only useful when state can be recovered. Inspect state store and internal topic configurations:

| Component | Role | Checks |
|---|---|---|
| Persistent state store | Stores local state | Disk capacity, state directory, permissions |
| Changelog topic | State recovery source | Replication factor, ISR, retention/compaction |
| Standby task | State copy on another instance | Lag, assignment, disk, and restore health |
| Input topic | Business record source | Retention, partition count, and replication |
| Repartition topic | Supports repartitioning in topology | Replication and throughput if created by topology |

`replication.factor` in Kafka Streams configures the replication factor for Streams-created internal topics such as repartition/changelog topics. If the cluster lacks enough brokers for the requested replication factor, internal topic creation can fail. In production, set a value matching broker count and cluster policy—for example, `3` when at least three eligible brokers exist.

Do not confuse changelog replication factor with `num.standby.replicas`: one is log replication on brokers, while the other is task state replication across Streams instances.

### 9.1. Compaction and Restoration

Key-value store changelogs are typically compacted to retain the latest update per key. Thus, restoration does not necessarily read the entire history of changes since the application started; it reads remaining data per topic semantics and can leverage local state/checkpoints.

Do not manually set short retention on changelogs without understanding store semantics. Window/session stores may require time-based retention; tombstones and compaction also play a role in deleting keys from state. Altering cleanup policies or deleting changelogs can cause incorrect state restoration or make recovery impossible.

### 9.2. Global Stores

`GlobalKTable`/global state stores are replicated to every Kafka Streams instance by their own design. They are not managed like standby replicas of a normal partitioned task. Global stores incur the cost of replicating the entire state on every instance; do not use `num.standby.replicas` expecting to control global store replica counts.

## 10. Local State Directories and Container Deployments

`state.dir` defines where Kafka Streams stores local state. In container/Kubernetes environments, decide whether state directories live on ephemeral disks or persistent volumes.

| Option | Advantages | Limitations |
|---|---|---|
| Ephemeral local disk | Simple; new instances can restore from changelog | Restarts on another node usually require restoring more state |
| Persistent volume | Can reuse local state after suitable restarts/reschedules | Requires handling attach/mount, locking, and locality; does not replace standbys in another failure domain |
| Local SSD/NVMe | Fast restoration and state access | Data can be lost on node failure; needs changelog/standby |

Do not mount the same state directory across multiple Kafka Streams processes with the same `application.id` without proper isolation. Each instance needs a local state path with correct access permissions and locking. Persistent volumes can speed up restarts, but if a volume fails to attach in time and local state is unavailable, tasks still need to restore.

In Kubernetes, anti-affinity/topology spread can help place pods across different nodes/zones. Verify actual standby assignments and failure domains; scheduler rules alone do not guarantee Kafka Streams places standbys across racks/zones if the assignment strategy lacks support or necessary metadata.

## 11. Rebalancing and Cooperative Task Movement

Kafka Streams must alter assignments when instances join/leave the group, stream thread counts change, or topology/partition metadata changes. Rebalances can close/open tasks and trigger state restoration.

Influencing factors:

- Process disconnect detection time (`session.timeout.ms`, heartbeats, and group protocol).
- Number of tasks/partitions and topology complexity.
- Available standby assignments and recovery lag.
- Warmup replica count and probing interval.
- Restoration/catch-up duration.
- Broker and instance load when many tasks restore concurrently.

Cooperative rebalancing reduces unnecessary full-assignment pauses by transferring partitions/tasks incrementally in supported mechanisms. Nevertheless, migrating tasks may still need to suspend/close and catch up state; do not expect zero pauses or zero latency spikes.

During rolling deployments, avoid restarting all instances simultaneously. Rolling one-at-a-time with adequate spare capacity and standby replicas helps preserve processing capability while each instance upgrades.

## 12. Failover Workflow When an Active Instance Fails

Suppose instance A runs the active task for partition 0 and instance B maintains the corresponding standby task:

1. Instance A stops or disconnects.
2. The Kafka Streams group detects the membership change.
3. The group rebalances and identifies that instance B holds a suitable standby.
4. The standby task is promoted to active under the new assignment.
5. The task completes required initialization/catch-up.
6. Input processing resumes on B.
7. A new or recovered instance can receive a standby/warmup task under assignment.

Outage duration still depends on failure detection and rebalancing. If the standby lagged behind, B must catch up the missing changelog records. If the standby also failed or no suitable copy exists, the task must restore from the changelog.

### 12.1. Two Instances Failing Simultaneously

If active and standby reside in the same failed failure domain (e.g., same node/zone), the standby's benefit is lost. The task must restore from the changelog on brokers and wait for another instance to accept assignment. Therefore, design placement around the failure domains your application must survive.

### 12.2. Broker/Changelog Failures

If Streams instances remain healthy while a changelog partition becomes unavailable due to broker failures, standbys may stop catching up. If replication factor and ISR are insufficient, the recovery source itself can be impacted. Local standbys are not an independent backup isolated from simultaneous instance and broker failures.

## 13. Rolling Deployments and Warmup

When deploying a new version, tasks may move between old and new instances. If state stores are large, warmup replicas allow new instances to restore state before taking over active tasks, reducing downtime during migration.

Recommended deployment workflow:

1. Verify the new version is compatible with existing state stores/schemas and internal topics.
2. Ensure enough old instances remain running while new instances warm up.
3. Configure `max.warmup.replicas` to bound concurrent restoration load.
4. Monitor warmup lag and probing rebalances.
5. Wait for new tasks to reach `acceptable.recovery.lag` before expecting promotion.
6. Verify active tasks have migrated and output/lag have stabilized.
7. Proceed with rolling the next instance.

Do not change store names, Serdes, or stateful topology incompatibly during a rolling deployment without a migration strategy. Kafka Streams may require resetting/rebuilding state or following version-specific upgrade procedures.

## 14. Monitoring Standbys, Warmup, and State Restoration

Do not watch only the `RUNNING` process status. You must know which tasks are active/standby/warmup, standby lag, and restoration rates.

| Metric/Observation | Meaning | Signals to Investigate |
|---|---|---|
| `standby-records-lag` | Records the standby is behind the changelog end offset | Steadily growing or failing to drop under normal load |
| `standby-records-lag-max` | Maximum lag across standby tasks | One task falling far behind others |
| `restore-records-rate` / `restore-records-total` | Restoration rate and total restored records | Unusually low restore rate |
| `restore-latency-avg` / `restore-latency-max` | Restoration latency | Sharp spike during restarts/rolling deploys |
| `rebalance-total` / `rebalance-latency-avg` | Rebalance count and duration | Repeated or prolonged rebalances |
| Active/standby task count | Task counts by state | Fewer standbys than configured target |
| Changelog under-replicated partitions | Health of state recovery source | Low ISR or offline partitions |
| Local state size/disk usage | Size of state replicas | Disk nearing full, rising I/O wait |

Metric names, groups, tags, and availability vary across Kafka Streams versions. Verify actual JMX/metrics on your running version and avoid building dashboards against unverified metric names.

### 14.1. Recommended Alerts

- Standby lag exceeds threshold for an extended period.
- Insufficient standby tasks after a rebalance.
- Warmup task persists too long or restore rate is near zero.
- Continuous probing rebalances without tasks being promoted.
- Restore latency exceeds recovery SLO.
- Changelog topic has under-replicated/offline partitions.
- State directory or disk nearly full.
- Rebalance count spikes or instances repeatedly leave the group.

## 15. Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| No standby tasks despite `num.standby.replicas=1` | Insufficient instances, task lacks changelog, unsuitable assignment/capacity | Check instance count, state store logging, task assignment, and logs |
| Standby lag growing continuously | Slow broker/network, insufficient standby CPU/disk, high changelog write rate | Measure restore/read throughput, add capacity, or reduce state update load |
| Warmup not promoted | Lag has not met threshold, long probing interval, rebalance errors | Check `acceptable.recovery.lag`, probing metrics, and group logs |
| Prolonged rebalances | Many tasks restoring, group instability, or large state | Inspect membership, restore throughput, and warmup limits |
| Restarts always restore full state | Local state lost/invalid, ephemeral `state.dir`, incompatible changelog/local state | Check volumes, permissions, application ID, and restore logs |
| Changelog topic fails to create | Replication factor exceeds eligible brokers or ACL/quota errors | Check `replication.factor`, broker count, ACLs, and broker logs |
| Standby stops catching up on broker failure | Changelog partition unavailable or insufficient ISR | Restore brokers/ISR and verify replication factor |
| Disk doubles after enabling standbys | Each standby keeps a local state copy | Provision disk for replica counts and task placement |
| Rolling deploy causes long downtime | Old instances stopped before warmup completed | Roll more slowly, keep spare capacity, and watch lag before promotion |
| Task promoted but throughput is low | Remaining catch-up, cache/store warmup, or slow downstream | Measure task processing, restoration, and output latency after promotion |

When investigating, record application ID, instance ID, task ID, input partition, changelog partition, active/standby state, lag, and rebalance timestamps. Compare instances to identify whether the bottleneck is broker, network, disk, or processor.

## 16. Hands-On: Measuring Recovery Time with Standby Replicas

The lab requires a Kafka cluster with at least three brokers and two Kafka Streams instances running the same `application.id`. Use a persistent key-value store or aggregation to generate enough state to observe restoration.

### 16.1. Create a Stateful Topology

```java
StreamsBuilder builder = new StreamsBuilder();

KStream<String, OrderCreated> orders = builder.stream(
        "orders.created",
        Consumed.with(Serdes.String(), orderSerde));

orders
    .groupBy((key, event) -> event.customerId(),
        Grouped.with(Serdes.String(), orderSerde))
    .count(Materialized.as("orders-by-customer"))
    .toStream()
    .to("orders.counts", Produced.with(Serdes.String(), Serdes.Long()));
```

Send many events across numerous customer keys to build state. Verify the changelog topic is created for the store with the desired replication factor.

### 16.2. Run Two Instances

Shared configuration:

```properties
application.id=orders-state-lab
bootstrap.servers=localhost:9092
num.standby.replicas=1
acceptable.recovery.lag=1000
max.warmup.replicas=2
probing.rebalance.interval.ms=30000
replication.factor=3
```

Run two processes on two different hosts/containers. Use the same application ID, but separate `state.dir` paths per process. Confirm one task is active and one standby is maintained on the other instance.

### 16.3. Measure Failover

1. Continuously send events so the changelog keeps growing.
2. Record standby lag and processing throughput.
3. Abruptly stop the instance holding the active task.
4. Measure the time from stopping until the remaining instance resumes steady processing.
5. Verify the task is promoted and no out-of-policy duplicate side effects occur.
6. Restart the stopped instance and observe the new standby/warmup assignment.

Repeat with `num.standby.replicas=0` to compare full changelog restoration time against standby promotion. Do not change two variables at once if you want to isolate the impact of standbys.

### 16.4. Test Warmup Replicas

1. Build substantial state and run multiple tasks across instances.
2. Scale out an additional instance or trigger a scenario where assignment needs to migrate tasks.
3. Observe warmup tasks and restore lag.
4. Set a shorter `probing.rebalance.interval.ms` in the lab environment to observe probes.
5. Confirm tasks only switch active after meeting the recovery lag policy.
6. Increase/decrease `max.warmup.replicas` and compare completion time against CPU/network/disk usage.

Do not use overly low probing intervals in production without measuring rebalance overhead.

### 16.5. Results Table

| Scenario | Standby lag before failure | Detection time | Rebalance/promotion time | Total RTO |
|---|---:|---:|---:|---:|
| No standby | Record measurement | Record measurement | Record measurement | Record measurement |
| One nearly caught-up standby | Record measurement | Record measurement | Record measurement | Record measurement |
| High standby lag | Record measurement | Record measurement | Record measurement | Record measurement |
| Warmup during scale-out | Record measurement | Process failure N/A | Record measurement | Record task handoff time |

Do not fill lab results with fabricated numbers. Record actual measurements, configurations, state sizes, and the Kafka Streams version so results are reproducible.

## 17. Production Checklist

- [ ] Critical stateful stores have changelog logging enabled.
- [ ] `num.standby.replicas` fits RTO and capacity.
- [ ] Standbys are distributed on instances/failure domains independent of active tasks.
- [ ] Surviving instances are sufficient to take over active and standby tasks when one instance fails.
- [ ] Internal topic `replication.factor` matches broker count and durability policy.
- [ ] `acceptable.recovery.lag` is chosen based on measured restoration and changelog rates.
- [ ] `max.warmup.replicas` does not induce excessive concurrent restoration load.
- [ ] `probing.rebalance.interval.ms` balances task handoff speed and rebalance overhead.
- [ ] `state.dir` has sufficient capacity, permissions, and per-process isolation.
- [ ] Local disk/persistent volume has a strategy for node loss.
- [ ] Changelog topic compaction/retention are not altered arbitrarily.
- [ ] Standby lag, warmup progress, restore latency, rebalances, and disk are monitored.
- [ ] Active instance failures, standby lag, broker failures, and rolling deployments have been tested.
- [ ] RTO has been measured via failover drills with capacity headroom.
- [ ] A plan exists to rebuild state if changelogs/local state become unavailable.

## 18. Self-Check Questions

1. How do active tasks differ from standby tasks in permission to process input records?
2. What purpose do changelog topics serve for state stores?
3. Why do standby replicas not replace the changelog topic replication factor?
4. What placement conditions does `num.standby.replicas=1` require for true HA?
5. How do warmup replicas differ from standby replicas in creation timing and purpose?
6. In what unit is `acceptable.recovery.lag` measured, and how does it affect promotion?
7. What two problems do `probing.rebalance.interval.ms` and `max.warmup.replicas` solve?
8. Why does zero standby lag still not guarantee instantaneous failover?
9. Why can a store with changelog logging disabled not recover from a changelog?
10. What components make up RTO when an active instance fails?
11. Why should standbys be placed in a different failure domain?
12. Which metrics help detect when a warmup task is failing to catch up?
13. When do persistent volumes enable fast restarts and when is restoration still needed?
14. How do you test the real-world benefit of standby replicas?

## References

- [Apache Kafka Streams — Configuring a Streams Application](https://kafka.apache.org/documentation/streams/developer-guide/config-streams.html): configuring `num.standby.replicas`, warmup, recovery lag, state directory, and internal topics.
- [Apache Kafka Streams — Fault Tolerance](https://kafka.apache.org/documentation/streams/architecture.html#streams_architecture_fault_tolerance): state store changelogs, standby replicas, and task recovery.
- [Apache Kafka Streams — State Stores](https://kafka.apache.org/documentation/streams/developer-guide/processor-api.html#state-stores): persistent state stores, logging, and local state.
- [Apache Kafka Streams — Monitoring](https://kafka.apache.org/documentation/streams/monitoring.html): task, restore, rebalance, and client metrics.
- [Apache Kafka — Topic Configurations](https://kafka.apache.org/documentation/#topicconfigs): `cleanup.policy`, compaction, and retention.

> Standby replicas keep state nearly caught up on another instance; warmup replicas prepare state prior to moving tasks. Changelogs remain the durable recovery source, while real recovery times must be measured through failover drills using production state sizes and failure domains.
