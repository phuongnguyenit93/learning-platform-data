# MirrorSourceConnector, MirrorCheckpointConnector, and MirrorHeartbeatConnector

## Lesson Objectives

A Kafka cluster can tolerate broker failures through intra-cluster replication, but internal replication does not protect the system against an entire data center, region, or cluster outage. When disaster recovery, migration, or data sharing across environments is required, Kafka can use MirrorMaker 2 (MM2) to replicate data across clusters.

MirrorMaker 2 runs on Kafka Connect and uses three primary connectors:

- **MirrorSourceConnector** reads records from the source cluster and writes them to the target cluster, while managing remote topics, topic configs, ACLs, and offset-sync metadata.
- **MirrorCheckpointConnector** creates checkpoints for consumer groups, translates offsets from source topics to remote topics, and optionally syncs translated offsets into consumer groups on the target.
- **MirrorHeartbeatConnector** emits heartbeats to confirm the replication flow is still active and assist in measuring cross-cluster latency.

The three connectors solve three distinct parts of replication. MirrorSource copies data; MirrorCheckpoint helps recover consumer read positions; MirrorHeartbeat provides observability into the path between clusters. A DR system requires all three parts, along with fencing procedures, traffic cutover, and recovery testing.

After this lesson, learners can:

- Distinguish internal Kafka replication from cross-cluster geo-replication.
- Explain the roles and data flows of the three MM2 connectors.
- Understand remote topic naming, offset-sync topics, checkpoints, and heartbeat topics.
- Configure one-way and two-way replication flows.
- Choose topic/group filters and replication factors for the target.
- Understand how consumer offsets are translated and accuracy limits during failover.
- Monitor replication latency, record age, checkpoint latency, and task status.
- Secure replication flows using TLS/SASL and ACLs.
- Execute failover/failback following a runbook with fencing.
- Test connectors, lag, duplicates, and recovery capability before production.

## 1. What Problem Does Multi-Cluster Replication Solve?

Kafka's replication factor protects partitions when a broker in the same cluster fails. Replicas belong to the same cluster, sharing cluster metadata and the controller quorum. If the entire cluster or region becomes unreachable, replicas within that cluster may also become unusable.

Multi-cluster replication copies records from one Kafka cluster to another cluster. Both clusters have independent brokers, controllers, metadata, storage, and consumer groups. MM2 connects to source and target via Kafka clients, reads from the source, and produces to the target.

~~~mermaid
flowchart LR
    subgraph A["Source cluster: primary"]
        P["Producer"] --> T["orders"]
        T --> S["MirrorSourceConnector"]
        G["Consumer group"]
        CP["MirrorCheckpointConnector"]
        HB["MirrorHeartbeatConnector"]
    end
    subgraph M["MirrorMaker 2 / Kafka Connect"]
        MS["Source tasks"]
        MC["Checkpoint task"]
        MH["Heartbeat task"]
    end
    subgraph B["Target cluster: secondary"]
        RT["primary.orders"]
        CK["primary.checkpoints.internal"]
        HT["heartbeats"]
        C["Standby consumer"]
    end
    S --> MS
    MS --> RT
    CP --> MC
    MC --> CK
    HB --> MH
    MH --> HT
    RT --> C
~~~

Common use cases:

- Active/passive disaster recovery.
- Active/active between two data centers.
- Cloud migration or hybrid cloud.
- Consolidating data from multiple clusters into an analytics cluster.
- Fan-out of data from one cluster to multiple regions.
- Separating production, testing, or compliance environments.

### 1.1. Internal Replication vs. Geo-Replication

| Criterion | Intra-cluster replication | MirrorMaker 2 across clusters |
|---|---|---|
| Scope | Broker replicas of the same partition in one cluster | Records from source topic to remote topic in another cluster |
| Metadata | Shared cluster metadata | Each cluster has independent metadata |
| Offsets | Replicas share the same log offsets/partition identity | Offsets on the target can differ from the source |
| Leader | Kafka controller elects leader within cluster | Target has its own leader for the remote topic |
| Failure domain | Broker/rack/zone inside cluster | Data center/region/cluster |
| Consumer groups | Group offsets managed at the cluster | Checkpoints and offset translation assist group migration |
| Goal | Availability and durability within cluster | Geo-replication, migration, and DR |

MM2 is not a disk-replica synchronization mechanism between two clusters. It consumes records at the source and produces new records at the target. Therefore, offsets, timestamps, replication factors, topic names, and consumer offsets must be managed under MM2 semantics.

### 1.2. RPO and RTO

Two objectives must be agreed upon before designing:

- **RPO (Recovery Point Objective)**: the maximum amount of data that can be lost when failing over to the standby cluster.
- **RTO (Recovery Time Objective)**: the maximum time to restore service after an incident.

MM2 replication is an asynchronous flow. If the source cluster fails abruptly, records not yet replicated to the target may be absent on the target. RPO depends on replication lag, throughput, network, and failure timing.

RTO is not just the time to start consumers on the target. It also includes incident detection, fencing the source, verifying remote topics, restoring group offsets, switching producer/consumer traffic, and validating business correctness.

Heartbeats arriving at the target do not prove every business record has been replicated. You must monitor replication latency, record age, lag, and checkpoint state as well.

## 2. MirrorMaker 2 Architecture

MM2 is built on Kafka Connect. In dedicated mode, the process is launched with `connect-mirror-maker.sh` and configured in `connect-mirror-maker.properties`.

MM2 uses:

- A Kafka consumer to read from the source cluster.
- A Kafka producer to write to the target cluster.
- An Admin client to discover topics, partitions, configs, and ACLs.
- Kafka Connect worker/task lifecycles to distribute and recover connector tasks.
- Internal topics to store offset mappings, checkpoints, and heartbeat records.

A replication flow is directional:

~~~text
source-cluster -> target-cluster
~~~

For example, `primary->secondary` only means data flows from primary to secondary. If bidirectional flow is needed, both flows must be enabled.

### 2.1. Components and Responsibilities

| Component | Reads From | Writes To | Responsibility |
|---|---|---|---|
| MirrorSourceConnector | Source topics | Remote topics on target; offset-sync metadata | Replicate records and topic metadata |
| MirrorCheckpointConnector | Source consumer group offsets and offset-sync metadata | Checkpoint topic on target; optionally target `__consumer_offsets` | Support migrating consumer groups |
| MirrorHeartbeatConnector | Replication flow configuration/aliases | Heartbeat topic on target | Verify connectivity and the replication path |

All three connectors can be configured within the same MM2 flow. If heartbeat or checkpoint is disabled, record replication can still run, but observability and consumer recovery capability will be reduced.

### 2.2. Dedicated Mode and Kafka Connect Workers

Kafka supports running MM2 as a dedicated cluster or running its connectors inside an appropriate Kafka Connect deployment. Configurations and property names may differ across deployment modes.

The examples in this lesson use dedicated mode:

~~~bash
bin/connect-mirror-maker.sh connect-mirror-maker.properties
~~~

Do not mix dedicated MirrorMaker configuration files with connector JSON REST API payloads without checking the deployment mode. Examples in this lesson follow the dedicated-mode `connect-mirror-maker.properties` syntax.

### 2.3. Replication Flows Are Directional

~~~mermaid
flowchart LR
    A["Cluster A"] --> B["Cluster B"]
    B --> A
~~~

The two arrows are two independent replication flows. Enabling `A->B` does not automatically enable `B->A`. In active/passive, only one direction is enabled so the target serves as standby. In active/active, both must be enabled alongside a clear strategy for where data is written.

## 3. MirrorSourceConnector: Replicating Topics and Records

`MirrorSourceConnector` is the core component for replicating business data. It creates source tasks that read source topics/partitions and write records into remote topics on the target.

Key responsibilities:

- Discover new topics and new partitions.
- Select topics via include/exclude filters.
- Create remote topics on the target when needed.
- Consume source records and produce them to the target.
- Preserve partition mapping compatible with the source topic.
- Sync topic configs and ACLs if enabled and permitted.
- Emit offset-sync records mapping source offsets to target offsets.

### 3.1. Remote Topic Naming

By default, `DefaultReplicationPolicy` prepends the source cluster alias to the topic name on the target:

~~~text
Source cluster: primary
Source topic:   orders
Target cluster: secondary
Remote topic:   primary.orders
~~~

The prefix helps distinguish records arriving from different clusters and reduces the risk of two flows writing to the same topic-partition.

Example:

| Source cluster | Source topic | Target topic |
|---|---|---|
| primary | orders | primary.orders |
| primary | payments | primary.payments |
| secondary | orders | secondary.orders |

In active/active, two clusters can both have an `orders` topic and replicate reciprocally while remote topics still identify the origin.

### 3.2. ReplicationPolicy

`ReplicationPolicy` determines remote topic names and how MM2 recognizes source topics, remote topics, and internal topics.

Common policies:

- `DefaultReplicationPolicy`: prepends the source alias to the remote topic name; suitable for multi-cluster replication and collision avoidance.
- `IdentityReplicationPolicy`: keeps the original topic name; only use when the architecture explicitly manages naming rules and loop prevention.
- Custom policy: implemented when custom naming conventions are required.

Do not change policies arbitrarily after replicating data. Changing from prefix naming to identity naming can cause applications to read the wrong topic, create duplicates, or lose the ability to identify upstream topics.

### 3.3. Partition Mapping

MM2 preserves source topic partition mapping in the remote topic so records from the same source partition continue landing in the corresponding partition on the target. However:

- Record offsets on the target do not necessarily equal source offsets.
- The target topic needs a compatible partition count.
- Partition count changes on the source must be detected and handled according to the refresh interval.
- Do not manually create a remote topic of the same name with a partition count conflicting with MM2's intent.

Kafka partition ordering is preserved within how source tasks read and target producers write per partition. Do not assume global ordering across partitions.

### 3.4. Topic Configuration and ACL Sync

`MirrorSourceConnector` can sync topic configs and ACLs:

| Config | Meaning |
|---|---|
| `sync.topic.configs.enabled` | Sync topic configs from source to remote topic |
| `sync.topic.configs.interval.seconds` | Config sync interval |
| `sync.topic.acls.enabled` | Sync topic ACLs |
| `sync.topic.acls.interval.seconds` | ACL sync interval |
| `config.properties.exclude` | Exclude specific topic configs that should not be copied |
| `topics` | Topic include filter |
| `topics.exclude` | Topic exclude filter; exclude takes precedence |

Some configs are excluded by default because they carry cluster-specific semantics on the target, such as `min.insync.replicas` and throttling properties. Check the config filter before assuming the target topic shares every config with the source.

The target requires sufficient brokers and an appropriate replication factor. The default replication factor for remote topics in Kafka 4.4 is 2; production should configure it based on broker count, zones, and target durability requirements.

### 3.5. Topic Filters

Example replicating only business topics:

~~~properties
primary->secondary.topics=orders.*,payments.*
primary->secondary.topics.exclude=orders.internal,orders.debug
~~~

Exclude takes precedence over include. Regexes must be tested against actual topic names; an overly broad pattern can replicate internal topics or out-of-scope data.

Default filters exclude certain internal topics, replica topics, and topics starting with `__`. Do not replace default filters without understanding MM2 internal topics.

## 4. Offset-Sync Topic: Mapping Offsets Between Two Clusters

Because MM2 consumes records from the source and produces new records to the target, offsets on the two sides can differ. `MirrorCheckpointConnector` cannot simply copy source offset numbers to the target.

`MirrorSourceConnector` emits offset-sync records describing the relationship:

~~~text
source topic-partition + source offset
                |
                v
target remote topic-partition + target offset
~~~

The offset-sync topic stores mappings between source offsets and target offsets. Under Kafka 4.4 defaults, the offset-sync topic resides on the source cluster; its location can be changed via `offset-syncs.topic.location`.

### 4.1. Why Is Offset Mapping Necessary?

Example:

| Record | Source offset | Target offset |
|---|---:|---:|
| Event A | 100 | 80 |
| Event B | 101 | 81 |
| Event C | 102 | 82 |

The consumer group on the source committed offset 102. If the target consumer starts at offset 102, it will skip records because target offsets have only reached 82.

Offset-sync mappings translate read positions from the source log to the target remote topic.

### 4.2. emit.offset-syncs.enabled

`emit.offset-syncs.enabled` controls writing offset-sync metadata. Its default value is `true`.

Do not disable this setting if you are using:

- `emit.checkpoints.enabled=true`, or
- `sync.group.offsets.enabled=true`.

If offset-sync records are not produced, `MirrorCheckpointConnector` cannot accurately translate group offsets.

### 4.3. offset.lag.max

`offset.lag.max` controls the downstream offset delta threshold since the last sync before `MirrorSourceTask` generates a new offset-sync record.

In Kafka 4.4, the default value is 100:

- Lower values create more frequent mappings and more accurate checkpoints.
- Higher values reduce offset-sync metadata volume, but can increase the number of records reprocessed during failover.
- A value of 0 forces an offset-sync for every replicated record, improving precision at the cost of higher overhead.

Rough estimate in Kafka documentation:

~~~text
Approximate duplicate records
    ~ partition count * offset.lag.max
~~~

This is only an estimate. Actual duplicates also depend on checkpoint timing, consumer lag, replication timing, and per-partition state.

## 5. MirrorCheckpointConnector: Checkpoints and Consumer Offset Recovery

`MirrorCheckpointConnector` monitors consumer groups on the source cluster and emits checkpoint records to the target cluster. Checkpoints indicate how far a group has read on the source and the corresponding position in the remote topic.

It helps move consumer workloads to the target without manually guessing offsets.

### 5.1. Checkpoint Records

A checkpoint is associated with:

- Consumer group ID.
- Source topic and partition.
- Source consumer offset.
- Target remote topic and partition.
- Target offset translated via offset-sync mapping.

Checkpoints are written to an internal checkpoints topic on the target cluster. The topic name is governed by `ReplicationPolicy`; it typically looks like:

~~~text
primary.checkpoints.internal
~~~

This is MM2 internal metadata, not a business topic for applications to consume directly.

### 5.2. emit.checkpoints.enabled

`emit.checkpoints.enabled` enables/disables checkpoint emission. In Kafka 4.4, the default is `true`.

`emit.checkpoints.interval.seconds` controls checkpoint emission frequency; the default is 60 seconds. Shorter intervals update checkpoints more frequently, at the cost of higher metadata activity and connector workload.

Checkpoint interval is not an absolute RPO guarantee. If source consumers have processed many records without committing, checkpoints can only reflect committed offsets. If source replication has not caught up, offset mappings may lack sufficient data.

### 5.3. Group Filters

`groups` selects consumer groups to replicate. `groups.exclude` excludes groups that do not need checkpoints.

Default excludes typically include:

- `console-consumer-.*`
- `connect-.*`
- `__.*`

Test groups created with `kafka-console-consumer.sh` may be excluded. When testing, check the filter or specify an explicit application group ID.

Do not blindly replicate every group. Select only application groups requiring cross-region migration; internal, monitoring, or Connect worker groups should generally not be synced.

### 5.4. sync.group.offsets.enabled

Emitting checkpoints and writing translated offsets into target `__consumer_offsets` are two separate operations.

| Setting | Effect |
|---|---|
| `emit.checkpoints.enabled` | Writes checkpoint metadata to the target |
| `sync.group.offsets.enabled` | Writes translated offsets into consumer groups on the target |
| `sync.group.offsets.interval.seconds` | Interval for syncing group offsets |

In Kafka 4.4, `sync.group.offsets.enabled` defaults to `false`. When enabled, MM2 writes translated offsets into target `__consumer_offsets` only if the group has no active consumers on the target cluster.

This condition prevents MM2 from overwriting the offsets of a group actively running on the target.

Do not start standby consumers with the same group ID on the target before understanding offset sync behavior. If the group is already active, MM2 will not sync offsets into `__consumer_offsets` under this setting.

### 5.5. MirrorClient and RemoteClusterUtils

Kafka provides `RemoteClusterUtils` and `MirrorClient` to query and translate remote consumer offsets based on checkpoint metadata. The Javadoc recommends using `RemoteClusterUtils` when possible as a utility wrapper around `MirrorClient`.

Illustrative Java example:

~~~java
import java.time.Duration;
import java.util.HashMap;
import java.util.Map;

import org.apache.kafka.clients.consumer.OffsetAndMetadata;
import org.apache.kafka.common.TopicPartition;
import org.apache.kafka.connect.mirror.RemoteClusterUtils;

public class ReadRemoteOffsets {

    public static void main(String[] args) throws Exception {
        Map<String, Object> props = new HashMap<>();
        props.put(
            "bootstrap.servers",
            "secondary-broker-1:9092"
        );
        // Add security settings appropriate for the target cluster.

        Map<TopicPartition, OffsetAndMetadata> offsets =
            RemoteClusterUtils.translateOffsets(
                props,
                "primary",
                "orders-service",
                Duration.ofSeconds(10)
            );

        offsets.forEach((partition, offset) ->
            System.out.printf(
                "%s -> %d%n",
                partition,
                offset.offset()
            )
        );
    }
}
~~~

This is an illustrative API example dependent on the Kafka client version; you must add a compatible Kafka mirror package dependency and target cluster security settings. `RemoteClusterUtils` uses internal clients to read checkpoint metadata. If recent checkpoints or offset-sync metadata are missing, results may not reflect the exact last processed position.

## 6. MirrorHeartbeatConnector: Heartbeats and Observability

`MirrorHeartbeatConnector` emits heartbeat records to verify the replication flow remains active and help monitor latency between source and target.

Heartbeats are not business events. They help answer:

- Is MM2 still connected and signaling the target?
- Is the replication flow moving records across clusters?
- Is the replication path disrupted or abnormally delayed?
- In multi-cluster topologies, which hops can data traverse?

### 6.1. Heartbeat Topic

Heartbeat records are emitted to a heartbeat topic determined by `ReplicationPolicy`. With `DefaultReplicationPolicy`, the heartbeat topic has a distinct name identifying the cluster alias and remote flow.

Do not hard-code heartbeat topic names in applications. Use MM2's policy/version to determine the actual topic and inspect it with Kafka CLI.

### 6.2. Heartbeat Settings

| Config | Meaning |
|---|---|
| `emit.heartbeats.enabled` | Enable/disable heartbeat emission |
| `emit.heartbeats.interval.seconds` | Heartbeat interval |
| `heartbeats.topic.replication.factor` | Replication factor of the heartbeat topic |
| `heartbeats.replication.enabled` | Allow replicating heartbeat topics even if excluded by topic filters |

In Kafka 4.4:

- `emit.heartbeats.enabled` defaults to `true`.
- `emit.heartbeats.interval.seconds` defaults to 1 second.
- `heartbeats.topic.replication.factor` defaults to 3.
- `heartbeats.replication.enabled` defaults to `true`.

If the target cluster has only one or two brokers, you must adjust internal topic replication factors accordingly. If a replication factor exceeds the broker count, topic creation can fail.

Default internal topic replication factors in Kafka 4.4:

| Config | Topic | Default |
|---|---|---:|
| `offset-syncs.topic.replication.factor` | Offset-sync topic | 3 |
| `checkpoints.topic.replication.factor` | Checkpoint topic | 3 |
| `heartbeats.topic.replication.factor` | Heartbeat topic | 3 |
| `replication.factor` | Newly created remote business topics | 2 |

Set these values according to each cluster's broker count and durability policy. The offset-sync topic resides on the source cluster by default; checkpoint and heartbeat topics are written on the target per replication flow.

### 6.3. Heartbeats Do Not Replace Replication Metrics

Heartbeats can continue reaching the target even if a specific topic is filtered out or the task for that topic has failed. Therefore:

- Use heartbeats to verify connectivity/path.
- Use `replication-latency-ms` and `record-age-ms` to monitor data flow.
- Use task status and error logs to detect connector failures.
- Use target topic offsets/lag to confirm business data has actually arrived.

Never declare a cluster ready for failover solely because recent heartbeats are arriving.

## 7. How Do the Three Connectors Work Together?

~~~mermaid
sequenceDiagram
    participant S as Source cluster
    participant MS as MirrorSourceConnector
    participant T as Target cluster
    participant MC as MirrorCheckpointConnector
    participant MH as MirrorHeartbeatConnector
    participant C as Standby consumer

    MS->>S: Poll source topic partitions
    S-->>MS: Records + source offsets
    MS->>T: Produce remote topic records
    MS->>S: Write offset-sync mapping
    MC->>S: Read committed group offsets
    MC->>S: Read offset-sync mapping
    MC->>T: Write checkpoint records
    MH->>T: Emit heartbeat
    Note over T,C: Target stores remote topics and MM2 metadata
    C->>T: Start after failover with translated offsets
~~~

A normal cycle:

1. `MirrorSourceTask` reads records from a source partition.
2. The task produces records to the remote topic on the target.
3. The task writes an offset-sync mapping linking source and target offsets.
4. `MirrorCheckpointTask` reads consumer group committed offsets and offset-sync metadata.
5. Checkpoints are emitted to the target internal topic.
6. `MirrorHeartbeatTask` emits heartbeats to check the replication flow.
7. Monitoring compares replication latency, checkpoint latency, and heartbeat age.

Connectors run independently according to task lifecycles. Source replication can continue while a checkpoint task fails; in that case data arrives on the target, but consumer offset recovery stops updating.

## 8. One-Way Active/Passive Configuration

Active/passive is a common pattern for disaster recovery:

~~~text
Primary (active)  ----MM2---->  Secondary (standby)
Producers/Consumers             Not yet serving business traffic
~~~

Example `connect-mirror-maker.properties` file:

~~~properties
# Cluster aliases and bootstrap servers
clusters=primary,secondary
primary.bootstrap.servers=primary-1:9092,primary-2:9092
secondary.bootstrap.servers=secondary-1:9092,secondary-2:9092

# Enable one-way replication
primary->secondary.enabled=true
secondary->primary.enabled=false

# Business topics and consumer groups to mirror
primary->secondary.topics=orders.*,payments.*
primary->secondary.groups=orders-service,payments-service

# Checkpoint and heartbeat
primary->secondary.emit.checkpoints.enabled=true
primary->secondary.emit.checkpoints.interval.seconds=30
primary->secondary.sync.group.offsets.enabled=false
primary->secondary.emit.heartbeats.enabled=true
primary->secondary.emit.heartbeats.interval.seconds=1

# Offset mapping precision
primary->secondary.emit.offset-syncs.enabled=true
primary->secondary.offset.lag.max=50

# Target topic defaults
primary->secondary.replication.factor=3

# Kafka Connect worker capacity
tasks.max=6

# Read only committed transactional records from source
primary.consumer.isolation.level=read_committed
~~~

`emit.offset-syncs.enabled` is the standard config name, with a hyphen. If this setting is disabled, `MirrorCheckpointConnector` cannot translate offsets when checkpoints or group offset syncing are enabled.

`tasks.max` must be chosen based on topic-partition count, worker resources, and throughput. Adding workers/tasks can increase parallelism, but also increases connections, network load, and broker pressure.

### 8.1. Security Settings

Each cluster alias can have its own security configuration. TLS example:

~~~properties
primary.security.protocol=SSL
primary.ssl.truststore.location=/etc/kafka/secrets/primary.truststore.p12
primary.ssl.truststore.type=PKCS12
primary.ssl.keystore.location=/etc/kafka/secrets/primary.keystore.p12
primary.ssl.keystore.type=PKCS12

secondary.security.protocol=SSL
secondary.ssl.truststore.location=/etc/kafka/secrets/secondary.truststore.p12
secondary.ssl.truststore.type=PKCS12
secondary.ssl.keystore.location=/etc/kafka/secrets/secondary.keystore.p12
secondary.ssl.keystore.type=PKCS12
~~~

File paths are placeholders. With SASL/SCRAM or OAuth, configure mechanisms and JAAS/OAuth properties per each cluster's security policy. Do not commit plaintext passwords or private keys into source control; use Kafka Connect `ConfigProvider` or your platform's secret management.

### 8.2. Consumer/Producer Client Overrides

MM2 uses its own consumer, producer, and admin clients:

~~~properties
primary.consumer.fetch.max.bytes=52428800
primary.consumer.max.partition.fetch.bytes=1048576
primary.consumer.isolation.level=read_committed

secondary.producer.compression.type=zstd
secondary.producer.acks=all
secondary.producer.enable.idempotence=true
~~~

These values are examples. Measure network latency, record sizes, compression CPU, target broker capacity, and durability requirements before tuning.

## 9. Two-Way Active/Active Configuration

Active/active enables both replication flows:

~~~properties
clusters=west,east
west.bootstrap.servers=west-1:9092,west-2:9092
east.bootstrap.servers=east-1:9092,east-2:9092

west->east.enabled=true
east->west.enabled=true

west->east.topics=orders.*,payments.*
east->west.topics=orders.*,payments.*

west->east.emit.checkpoints.enabled=true
east->west.emit.checkpoints.enabled=true

west->east.emit.heartbeats.enabled=true
east->west.emit.heartbeats.enabled=true
~~~

### 9.1. Topic Naming Prevents Collisions

With `DefaultReplicationPolicy`:

~~~text
west.orders  = records replicated from west to east
east.orders  = records replicated from east to west
orders       = local topic of the current cluster
~~~

Applications in each cluster should write to local topics and read remote topics according to business requirements. Do not let both regions write to one local topic expecting MM2 to merge records automatically.

### 9.2. Replication Loops

When both directions are configured in the same MM2 configuration, `DefaultReplicationPolicy` identifies remote topics and prevents looping already-mirrored data back. If running separate MM2 processes with differing configurations or using `IdentityReplicationPolicy`, loop/collision risks must be evaluated separately.

### 9.3. Active/Active Does Not Resolve Business Conflicts

MM2 does not provide conflict resolution for two producers writing to the same logical entity on two clusters. If the same order ID is updated concurrently in two regions:

- You need ownership rules by tenant/region or partition key.
- Or use versions/vector clocks/business timestamps and conflict resolution logic in the application.
- Use idempotency keys to guard against duplicates.
- Do not rely on MM2 arrival order to decide which event wins.

Active/active increases local traffic serving capability, but requires clear data and ownership design.

## 10. Consumer Offset Recovery During Failover

Consumer offsets cannot be copied numerically from source to target because the target remote topic has its own offset space.

### 10.1. Group Migration Workflow

A basic flow:

1. Source consumer groups commit offsets normally.
2. `MirrorCheckpointConnector` reads committed offsets.
3. Offset-sync mapping translates source offsets to target offsets.
4. `MirrorCheckpointConnector` emits checkpoint records.
5. If `sync.group.offsets.enabled` is enabled, MM2 writes translated offsets into target `__consumer_offsets` when the target group is inactive.
6. If not enabled, applications or runbooks use `MirrorClient`/`RemoteClusterUtils` to fetch translated offsets and initialize consumers on the target.

### 10.2. Checkpoint Interval and Duplicates

Suppose:

- Source group committed offset 10,000.
- Latest checkpoint reflects offset 9,950.
- Latest offset-sync mapping corresponds to target offset 8,300.

During failover, consumers may start from an older checkpoint and reprocess some records. This is expected behavior with asynchronous replication.

Design idempotent consumers:

- Record event IDs in an inbox/processed table.
- Use unique constraints on business event IDs.
- Perform business updates and write processed markers within the same DB transaction.
- Do not assume MM2 creates end-to-end exactly-once across Kafka and databases.

### 10.3. Do Not Run Active Consumers Before Offset Sync

If `sync.group.offsets.enabled=true`, the target group must have no active consumers for MM2 to write translated offsets. If the target group is already active, offset sync will not overwrite its group offsets.

Your runbook should:

- Keep standby consumers stopped until offset recovery finishes.
- Check group state on the target.
- Verify offset mappings and checkpoint timestamps.
- Only then start consumers with the chosen group ID and offset policy.

## 11. Active/Passive Failover Runbook

Failover requires a designated decision-maker and fencing. MM2 does not automatically elect a new primary and does not replace application, DNS, load balancer, or control-plane orchestration.

~~~mermaid
flowchart TD
    A["Detect primary failure"] --> B["Verify scope and decide DR"]
    B --> C["Fence primary: block writes/traffic"]
    C --> D["Check remote topics and replication lag"]
    D --> E["Restore consumer offsets from checkpoints"]
    E --> F["Switch producers/consumers to secondary"]
    F --> G["Verify business invariants and duplicates"]
    G --> H["Monitor secondary as new primary"]
~~~

### 11.1. Before an incident

- Maintain replication flows and check heartbeats.
- Set RPO/RTO per topic group.
- Ensure the target has sufficient partitions, replication factor, and storage.
- Ensure checkpoints are emitted for consumer groups needing recovery.
- Test translated offsets using a test consumer group.
- Prepare DNS/connection configurations for producers and consumers.
- Have a fencing mechanism to stop the old primary from continuing to accept writes.

### 11.2. When the primary is lost

1. Confirm the primary is genuinely unavailable or isolated.
2. Fence primary: revoke producer credentials, block network/listeners, or use an appropriate control-plane mechanism.
3. Check the latest recorded heartbeats and replication latency.
4. Inspect remote topics on secondary and identify partitions missing data.
5. Inspect checkpoint topics and source/target offset mappings.
6. Restore translated offsets to target groups or use `MirrorClient`.
7. Switch producers to secondary and use local topics per the naming policy.
8. Start consumers and verify idempotency/duplicates.
9. Monitor lag, business errors, and throughput.

Do not switch traffic merely because heartbeats are recent. If `MirrorSourceTask` is failing or lag is large, the target may lack the most recent data.

### 11.3. Actual RPO

If the source cluster is lost before the final records are mirrored, those records may be lost on the target. Actual RPO must be estimated from:

- `replication-latency-ms`.
- `record-age-ms`.
- Per-partition source-to-target lag.
- Network availability.
- `MirrorSource` task state.
- Checkpoint freshness for consumer groups.

Checkpoint freshness affects where consumers resume, whereas replication freshness affects which data is present on the target. These are two different kinds of freshness.

### 11.4. After failover

- Record that secondary is now the active cluster.
- Do not power the old primary back on without a failback plan.
- Update ownership and producer routing.
- Monitor remote topics, local topics, and replication direction.
- Record any window of potential duplicates or missing data.
- Reconcile business data against backups/databases if needed.

## 12. Failback to the Original Cluster

Failback is a controlled migration, not merely pointing DNS back to the old primary.

Reference procedure:

1. Designate the currently active cluster as the authoritative data source.
2. Confirm the old primary is recovered and fenced from producers.
3. Configure replication from the active cluster to the cluster reclaiming the primary role.
4. Choose appropriate topic naming and mappings; inspect existing remote topics.
5. Replicate and catch up data.
6. Verify partition counts, configs, ACLs, replication lag, and consumer checkpoints.
7. Stop writes on the active cluster during the maintenance window.
8. Fence the active cluster so two sites never accept writes simultaneously.
9. Restore consumer offsets on the destination cluster.
10. Switch producer/consumer traffic.
11. Keep one-way replication in the new direction until the next plan is approved.

Do not run two-way replication for the same logical data without understanding remote topic names and conflict policies. Avoid failing back while both clusters still have independent writers.

## 13. Exactly-Once and Transactions

MirrorMaker 2 supports exactly-once semantics for dedicated MirrorMaker clusters starting from Kafka 3.5.0 when configured properly. This is a conditional feature, not the default across all deployments.

With dedicated mode:

- Configure `exactly.once.source.support=enabled` on the target cluster being written to.
- For an existing MM2 cluster, the EOS upgrade path requires a `preparing` step before `enabled`.
- Enable internal REST communication between MirrorMaker nodes per Kafka guidelines.
- Source consumers should use `isolation.level=read_committed` to avoid replicating records from aborted transactions.

Example:

~~~properties
secondary.exactly.once.source.support=enabled
dedicated.mode.enable.internal.rest=true
listeners=http://localhost:8080
primary.consumer.isolation.level=read_committed
~~~

This is an illustrative configuration for dedicated mode and must be verified against your exact Kafka version, security, and Connect REST settings. If enabling internal REST in production, protect the endpoint with authentication/TLS/network policies.

Exactly-once in MM2 does not turn the entire pipeline `source Kafka -> target Kafka -> database` into a single distributed transaction. Consumers still need idempotency and appropriate transaction boundaries.

## 14. Monitoring the Three Connectors

MM2 inherits Kafka Connect metrics and emits its own metrics under metric group `kafka.connect.mirror`. MBean names may vary by metric naming mode and Kafka version.

### 14.1. MirrorSourceConnector metrics

| Metric | Meaning |
|---|---|
| `record-count` | Total number of records replicated source -> target |
| `record-rate` | Records replicated per second |
| `record-age-ms` | Age of record when replicated |
| `record-age-ms-min/max/avg` | Min/max/avg distribution of record age |
| `replication-latency-ms` | Time for a record to travel from source to target |
| `replication-latency-ms-min/max/avg` | Min/max/avg replication latency |
| `byte-rate` | Byte replication rate |
| `byte-count` | Total bytes replicated |

### 14.2. MirrorCheckpointConnector metrics

| Metric | Meaning |
|---|---|
| `checkpoint-latency-ms` | Time to replicate consumer offsets/checkpoints |
| `checkpoint-latency-ms-min/max/avg` | Min/max/avg checkpoint latency |

High checkpoint latency can leave target consumer offsets older than the source. Monitor alongside checkpoint topics, group filters, and offset-sync freshness.

### 14.3. MirrorHeartbeatConnector

The heartbeat connector should be monitored via:

- Connector/task state.
- Whether the heartbeat topic has new records.
- Age of the latest heartbeat on the target.
- Heartbeat flow per source/target alias.
- Network/authentication errors in Connect logs.

Do not only check whether the MirrorMaker process is alive; a task can be `FAILED` while the worker process remains `RUNNING`.

### 14.4. Kafka Connect Metrics and Task Status

Also monitor:

- `source-record-poll-rate`.
- Connector/task status.
- Task restart count.
- Connect worker rebalances.
- Producer send errors and retries.
- Consumer poll/fetch errors.
- Dead-letter/error handling if configured.

The Kafka Connect REST API can be used to inspect status in deployment modes exposing a REST endpoint:

~~~bash
curl http://connect-worker:8083/connectors
curl http://connect-worker:8083/connectors/<connector-name>/status
~~~

In dedicated mode, endpoints and connector naming may be managed by MM2. Use status endpoints and logs appropriate for the current deployment rather than assuming connector names always match examples.

### 14.5. Dashboards and Alerts

Dashboards should display:

- Replication latency by source/target/topic/partition.
- Record age and record rate.
- Byte rate and throughput.
- Checkpoint latency by group/topic/partition.
- Heartbeat age.
- Connector/task states and error counts.
- Target consumer lag after failover.

Suggested alerts:

- Source connector or task `FAILED`.
- Heartbeats stop updating within the allowed threshold.
- Replication latency/record age exceeds RPO budget.
- Checkpoint latency exceeds multiple checkpoint intervals.
- Target topic partitions are not being replicated.
- Connector retries/errors rise continuously.
- Consumer group offset sync does not run because the target group is active.

## 15. Tuning and Capacity Planning

### 15.1. tasks.max

MM2 uses Kafka Connect tasks to distribute work. Increasing `tasks.max` raises the maximum task limit, though the connector creates tasks only up to its partition count and parallelism limits.

Adding tasks does not automatically increase throughput if:

- Source topics have few partitions.
- The cross-region network is the bottleneck.
- Target brokers are throttling.
- Worker CPU/memory is insufficient.
- Target producers are retrying heavily.
- Source consumers are lagging.

### 15.2. Consumer and Producer Tuning

Source consumer settings:

- `fetch.max.bytes`.
- `max.partition.fetch.bytes`.
- `fetch.min.bytes`.
- `fetch.max.wait.ms`.
- `isolation.level`.

Target producer settings:

- `compression.type`.
- `batch.size`.
- `linger.ms`.
- `buffer.memory`.
- `acks`.
- `enable.idempotence`.

Tuning must preserve durability requirements and verify end-to-end replication latency. Do not lower `acks` just to make replication latency dashboards look better.

### 15.3. Network Placement

Kafka docs recommend placing MM2 processes close to the target cluster because producers are usually more sensitive to network latency and connection reliability. You can use:

~~~bash
bin/connect-mirror-maker.sh connect-mirror-maker.properties --clusters secondary
~~~

`--clusters secondary` specifies the cluster closest to the MM2 process. This lets MM2 produce locally to the target and reduces producer lag over the WAN.

### 15.4. Throttling

During initial replication or large migrations, MM2 can compete with production workloads for network/disk. You should:

- Measure source/target broker throughput.
- Control replication rate.
- Use replication throttling if necessary.
- Monitor consumer lag and producer request latency.
- Run migrations during off-peak hours if appropriate.
- Avoid replicating all topics if only a subset requires DR.

## 16. Security and Access Permissions

MM2 is a client with access to two clusters. Separate principals per cluster and grant only required permissions.

### 16.1. Source Cluster Permissions

MM2 needs permissions to:

- Describe cluster and topic metadata.
- Read replicated source topics.
- Describe/Read consumer group offsets needing checkpoints.
- Read topic configs and ACL metadata if syncing them.
- Write offset-sync metadata to the configured location.

### 16.2. Target Cluster Permissions

MM2 needs permissions to:

- Create/Write remote topics.
- Alter topic configs if config sync is enabled.
- Alter ACLs if ACL sync is enabled.
- Create/Write checkpoint and heartbeat topics.
- Write target `__consumer_offsets` if `sync.group.offsets.enabled` is enabled.

Exact permissions depend on the authorizer, ACL model, deployment mode, and enabled flow features.

### 16.3. TLS/SASL and Secret Management

- Use TLS for cross-region connections.
- Use SASL/SCRAM or OAuth per identity policy.
- Verify certificate SAN/hostname and trust chain.
- Do not store passwords/private keys in config files committed to Git.
- Use `ConfigProvider` or a secret manager.
- Rotate credentials and test prior to expiration.
- Restrict network access between MM2 workers and broker listeners.

### 16.4. Data Governance

Not every topic should be replicated to every region. Check:

- Data residency and legal constraints.
- PII/sensitive payloads.
- Retention and deletion policies.
- ACL principal mapping.
- Encryption at rest and in transit.
- Synchronized data deletion workflows across clusters.

## 17. Troubleshooting

| Symptom | Possible Cause | How to Check |
|---|---|---|
| Missing remote topic | Flow not enabled, topic filter excluded, missing ACL | Check flow config, topics/exclude, and Connect logs |
| Connector RUNNING but records not increasing | Empty source topic, unassigned task, or wrong filter | Check source offsets, task status, and `record-rate` |
| Target topic has wrong partition count | Topic pre-existed with incompatible partition count | Compare source/target topic metadata |
| Replication latency increases | Slow WAN, target throttling, task backlog | Check `record-age`, `replication-latency`, producer retries |
| Checkpoints do not appear | Group excluded or offset-syncs disabled | Check `groups`, `groups.exclude`, `emit.offset-syncs.enabled` |
| Target group offsets do not update | `sync.group.offsets.enabled=false` or group active on target | Check config and target group members |
| Wrong resume offset | Stale mapping, high `offset.lag.max`, stale checkpoint | Check offset-sync topic, checkpoint age, and duplicates |
| Heartbeats do not reach target | Heartbeat connector error, filter, or ACL | Check task status, `heartbeats.replication.enabled`, and topic |
| Replication loop | Inconsistent flow policy/config or `IdentityReplicationPolicy` | Check remote topic naming and replication flows |
| Multiple MM2 processes give different results | Inconsistent configs targeting the same cluster | Use one shared version-controlled configuration |
| SASL authentication failed | Wrong/expired credentials, mechanism, or JAAS | Check alias-specific security config |
| SSL handshake failed | Truststore, certificate SAN, or clock/cert validity | Check TLS chain and listener endpoints |
| Tasks restarting continuously | Source/target request errors or Connect worker issues | Read task traces, broker logs, and worker health |
| Initial replication too slow | Too many topics/partitions or insufficient network | Scale tasks/workers carefully, throttle, and measure throughput |

## 18. Testing Multi-Cluster Replication

Testing requires at least two independent Kafka clusters. Do not treat two brokers in the same cluster as two different clusters.

### 18.1. Preparation

1. Create `primary` and `secondary` clusters.
2. Create an `orders` topic on primary with multiple partitions.
3. Create an MM2 properties file.
4. Enable flow `primary->secondary`.
5. Enable source, checkpoint, and heartbeat connectors.
6. Start the MM2 worker.

### 18.2. Testing MirrorSourceConnector

1. Produce records with deterministic keys into `primary.orders`.
2. Wait for remote topic `primary.orders` to appear on secondary.
3. Consume records from the remote topic.
4. Compare keys/values/headers and partitions.
5. Check topic configs and ACL sync if enabled.
6. Create a new topic on primary and test discovery refresh.

### 18.3. Testing MirrorCheckpointConnector

1. Run consumer group `orders-service` on primary.
2. Enable `emit.checkpoints.enabled`.
3. Inspect `primary.checkpoints.internal`.
4. Stop consumers on secondary.
5. Enable `sync.group.offsets.enabled` in the lab or use `MirrorClient`.
6. Start the group on secondary and verify the resume position.

Do not use `console-consumer-*` groups to test default checkpoints unless `groups.exclude` has been adjusted.

### 18.4. Testing MirrorHeartbeatConnector

1. Verify the heartbeat topic on the target.
2. Observe timestamps/ages of heartbeat records.
3. Block network traffic between MM2 and target in the lab.
4. Observe heartbeat age rising and connector errors.
5. Restore network connectivity and verify heartbeats resume.

### 18.5. Testing Failover

1. Let primary replicate steadily for a period of time.
2. Record replication lag and checkpoint age.
3. Fence primary in the lab environment.
4. Switch producers/consumers to secondary.
5. Restore consumer offsets.
6. Verify duplicates, ordering, and business state.
7. Run failback via a separate procedure.

### 18.6. Failure Injection Testing

- Stop one MM2 worker.
- Stop one connector task.
- Sever the WAN connection.
- Revoke credentials on one cluster.
- Make a target broker unavailable.
- Create new topics while replication is running.
- Increase traffic to induce replication lag.
- Restart an MM2 worker after checkpoints exist.

After each test, verify task recovery, remote topic consistency, offset checkpoints, and business idempotency.

## 19. Production Checklist

- Two Kafka clusters have independent cluster IDs and metadata.
- Replication flows `source->target` are explicitly defined.
- Topic/group filters include only required workloads.
- Remote topic naming policy is kept stable.
- Source connector tasks and target topics are monitored.
- Offset-sync metadata is enabled if checkpoints are needed.
- Checkpoint interval and `offset.lag.max` fit RPO.
- Target group offset sync is enabled only with full understanding of the inactive group requirement.
- Heartbeat topic has a replication factor appropriate for the target.
- MirrorSource/Checkpoint/Heartbeat tasks all have alerts.
- TLS/SASL and ACLs are configured separately for source/target.
- Secrets are not stored in plaintext configs or Git.
- Replication lag and checkpoint age stay within the RPO budget.
- Consumers implement idempotency and duplicate handling.
- Fencing mechanism exists to prevent split-brain.
- Failover and failback runbooks have been rehearsed.
- Active/active has clear ownership and conflict resolution.
- Topic configs, ACLs, partition counts, and retention are verified.
- Capacity plan exists for initial replication and network outage recovery.

## 20. Hands-On Exercises

### Exercise 1: Mirror source topics

1. Create two independent Kafka clusters.
2. Configure `primary->secondary`.
3. Replicate only `orders.*` topics.
4. Produce records to primary.
5. Verify remote topic `primary.orders`.
6. Check record count, partition mapping, and replication latency.

### Exercise 2: Checkpoint consumer offsets

1. Run group `orders-service` on primary.
2. Enable `emit.checkpoints.enabled`.
3. Inspect `primary.checkpoints.internal`.
4. Stop consumers on secondary.
5. Enable `sync.group.offsets.enabled` in the lab or use `MirrorClient`.
6. Start the group on secondary and verify the resume position.

### Exercise 3: Heartbeat monitoring

1. Enable `emit.heartbeats.enabled`.
2. Observe the heartbeat topic on secondary.
3. Temporarily interrupt the network.
4. Measure how long until heartbeats stop updating.
5. Restore network connectivity and confirm connector recovery.

### Exercise 4: Active/passive failover

1. Replicate data from primary to secondary.
2. Monitor replication latency and checkpoint latency.
3. Fence primary in the lab.
4. Restore consumer offsets on secondary.
5. Switch traffic.
6. Measure RTO and duplicate record count.

### Exercise 5: Active/active and naming

1. Enable `A->B` and `B->A`.
2. Write local data on each cluster.
3. Observe remote topic prefixes.
4. Verify replication loop prevention.
5. Create the same entity ID in both regions and propose conflict resolution.

## 21. Self-Check Questions

1. Why does a replication factor within one cluster not replace multi-cluster replication?
2. What tasks does `MirrorSourceConnector` perform?
3. Why does `MirrorCheckpointConnector` need offset-sync metadata?
4. What does `MirrorHeartbeatConnector` verify?
5. Why do remote topics carry a source cluster alias prefix by default?
6. Are source and target offsets always identical?
7. How does `emit.offset-syncs.enabled` affect checkpoints?
8. How does `offset.lag.max` affect offset recovery accuracy?
9. How does the checkpoint topic differ from target `__consumer_offsets`?
10. Why is `sync.group.offsets.enabled` false by default?
11. When does MM2 write translated offsets into the target group?
12. Why should you not start target consumers before offset recovery completes?
13. Does a fresh heartbeat prove every business record has been replicated?
14. How does active/passive differ from active/active in replication flows?
15. Why does active/active still require conflict resolution?
16. Which metrics help measure replication lag?
17. Which components influence RPO and RTO?
18. Why must primary be fenced before switching traffic?
19. Why is failback a separate migration?
20. Does MM2 exactly-once equate to end-to-end database exactly-once?

## References

- [Apache Kafka 4.4 – Geo-Replication (Cross-Cluster Data Mirroring)](https://kafka.apache.org/44/operations/geo-replication-cross-cluster-data-mirroring/)
- [Apache Kafka 4.4 – MirrorMaker Configs](https://kafka.apache.org/44/configuration/mirrormaker-configs/)
- [Apache Kafka 4.4 – MirrorMaker API package](https://kafka.apache.org/44/javadoc/org/apache/kafka/connect/mirror/package-summary.html)
- [Apache Kafka 4.4 – MirrorClient Java API](https://kafka.apache.org/44/javadoc/org/apache/kafka/connect/mirror/MirrorClient.html)
- [Apache Kafka 4.4 – ReplicationPolicy Java API](https://kafka.apache.org/44/javadoc/org/apache/kafka/connect/mirror/ReplicationPolicy.html)
- [Apache Kafka 4.4 – DefaultReplicationPolicy Java API](https://kafka.apache.org/44/javadoc/org/apache/kafka/connect/mirror/DefaultReplicationPolicy.html)
- [Apache Kafka 4.4 – Kafka Connect Administration](https://kafka.apache.org/44/kafka-connect/user-guide/)

`MirrorSourceConnector` ensures records can travel to another cluster; `MirrorCheckpointConnector` helps consumers resume near their committed source position; `MirrorHeartbeatConnector` helps detect disrupted replication paths. For reliable multi-cluster recovery, you must monitor all three connectors, understand offset translation and duplicate windows, and perform fencing and traffic cutover according to a rehearsed runbook.
