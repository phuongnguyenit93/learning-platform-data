# Offset Translation and Preconditions for Failing Over Consumers

## Objectives

In Kafka, an offset is a record's position within a partition and has meaning only within the log of the cluster holding that partition. When MirrorMaker 2 (MM2) replicates topics from a primary cluster to a disaster recovery (DR) cluster, records on the target usually receive new offsets. Therefore, consumers cannot take raw committed offsets from primary and seek to those same numbers on the target.

MM2 solves this by recording matching offset pairs, emitting checkpoints per consumer group, and providing an API to translate read positions between the two clusters. However, replication runs asynchronously and offset translation has accuracy limits. Safely switching consumers requires checking replication lag, checkpoint freshness, topic mapping, consumer group state, and the ability to handle re-read records.

After this lesson, you can:

- Explain why offsets between two clusters are not identical.
- Distinguish offset-syncs, checkpoints, and committed offsets in `__consumer_offsets`.
- Describe how `MirrorSourceConnector` and `MirrorCheckpointConnector` coordinate.
- Explain exact offset translation, approximate translation, and untranslatable cases.
- Configure automatic consumer group offset synchronization in MM2.
- Use `RemoteClusterUtils` to translate offsets during manual failover.
- Identify preconditions before failing consumers over to the DR cluster.
- Execute planned failover and handle unplanned failover.
- Monitor replication lag, checkpoint latency, and RPO/RTO.
- Avoid split-brain, data loss, and duplicate side effects during cluster switchover.

## 1. Why Is Offset Translation Needed?

### 1.1. Offsets Are Local Positions of a Partition

Offsets increase along the log of each topic-partition in a single Kafka cluster. Offset 500 on primary does not mean the same business event as offset 500 on DR.

The target can have different offsets because:

- Topics were created at different times.
- The target began receiving copies from a position different from the source's log start offset.
- Records are replicated and appended to the target log at its own pace.
- Source and target have retention or compaction causing offset ranges to diverge.
- Record batches, retries, or replication initializations occurred differently.

MM2 preserves record order within each replicated partition and maps remote partitions to corresponding source partitions, yet offsets assigned on the target are offsets of the target log.

### 1.2. A Committed Offset Is the Next Position to Read

When a consumer commits offset N, the next read starts at offset N. The last successfully processed record is typically N-1.

Example:

| Consumer group | Committed offset | Meaning |
|---|---:|---|
| orders-reader | 105 | Next record to read is at offset 105 |
| orders-reader | 106 | Record at offset 105 has been processed and progress committed |

When translating offsets, preserve the next-to-read position semantics. Do not manually add or subtract one when a translation API returns a corresponding `OffsetAndMetadata`.

### 1.3. Example of Two Clusters with Different Offsets

Suppose topic `orders.v1` on primary has partition 0. After replication, the remote topic on DR has cluster alias prefix `primary`:

| Business event | Primary offset | DR offset |
|---|---:|---:|
| Order A | 100 | 90 |
| Order B | 101 | 91 |
| Order C | 102 | 92 |
| Order D | 103 | 93 |
| Order E | 104 | 94 |

Consumers on primary committed offset 103. If consumers on DR seek directly to 103, they will skip records at DR offsets 93 and 94 corresponding to events not yet processed on primary.

Consumers need the corresponding position on DR, computed by MM2 from offset mappings and checkpoints. That is why offset translation is necessary.

## 2. Three Types of MM2 Offset Metadata

MM2 uses multiple internal topics to track replication and consumer progress. Distinguish three data types:

| Component | Default Location | Content | Role |
|---|---|---|---|
| Offset-syncs | Source cluster | Source and target offset pairs per topic-partition | Basis for translating offsets |
| Checkpoints | Target cluster | Consumer group, topic, partition, source offset, and target offset | Stores translated consumer progress |
| `__consumer_offsets` | Each cluster | Actual committed offsets of consumer groups in that cluster | Position consumers use on startup |

### 2.1. Offset-Syncs

`MirrorSourceConnector` replicates records from source to target. Once it knows a record's offset on both sides, the connector writes an offset-sync record to an internal topic.

An offset-sync mapping has the form:

| Field | Meaning |
|---|---|
| Topic | Remote topic on target |
| Partition | Corresponding partition |
| Upstream offset | Offset at source |
| Downstream offset | Corresponding offset at target |

Example mapping:

~~~text
source topic: orders.v1
target topic: primary.orders.v1
partition: 0
upstream offset: 500
downstream offset: 470
~~~

The offset-syncs topic resides on the source cluster by default. Configuring `offset-syncs.topic.location` can move it to the target. If changed, `MirrorSourceConnector` and `MirrorCheckpointConnector` need appropriate permissions on the cluster hosting that topic.

### 2.2. Checkpoints

`MirrorCheckpointConnector` reads offset-syncs and committed offsets of consumer groups on the source. The connector emits checkpoints on the target for replicated groups/topics/partitions.

A checkpoint contains:

- Consumer group ID.
- Remote topic on target.
- Partition.
- Upstream offset: committed position at source.
- Downstream offset: translated position at target.
- Metadata and timestamp.

The checkpoint topic is log-compacted to retain the latest state for each group/topic/partition combination. It is internal metadata for migration/failover, not where application consumers directly commit progress.

### 2.3. `__consumer_offsets` on Target

A checkpoint is merely a record of a translated offset. For a consumer group starting on the target to automatically pick up that position, MM2 must sync translated offsets into target `__consumer_offsets` via `sync.group.offsets.enabled`.

Two separate mechanisms:

1. Checkpoints are emitted on the target so they can be queried/translated when needed.
2. Offset sync writes translated offsets into `__consumer_offsets` so consumer groups on the target resume automatically.

In Kafka 4.4, `emit.checkpoints.enabled` defaults to `true`, whereas `sync.group.offsets.enabled` defaults to `false`. Therefore, having a checkpoint topic does not mean target consumer groups already have updated committed offsets. [MirrorMaker Configs — Apache Kafka 4.4](https://kafka.apache.org/44/configuration/mirrormaker-configs/).

### 2.4. Heartbeats

`MirrorHeartbeatConnector` emits heartbeats indicating the replication flow and connectivity between clusters are alive. Heartbeats are useful for detecting broken links/connectors, but do not prove all partitions have replicated enough data or that checkpoints are fresh.

Do not rely on successful heartbeats as the sole condition for failover. You must also monitor record age, replication latency, partition lag, and checkpoint latency.

## 3. How Offset Translation Works

### 3.1. Two Concurrent Processes

MM2 coordinates two connectors:

1. `MirrorSourceConnector` replicates records and writes offset-sync mappings.
2. `MirrorCheckpointConnector` reads mappings, maintains a per-partition cache, and translates consumer group committed offsets to produce checkpoints.

Diagram:

~~~mermaid
flowchart LR
    A[Primary topic partition] --> B[MirrorSourceConnector]
    B --> C[DR remote topic partition]
    B --> D[Offset-syncs topic]
    E[Primary __consumer_offsets] --> F[MirrorCheckpointConnector]
    D --> F
    F --> G[DR checkpoints topic]
    F --> H[DR __consumer_offsets]
~~~

H is updated only when `sync.group.offsets.enabled` is enabled and group sync conditions are met. Checkpoints G can still be emitted while automatic committing of translated offsets is disabled.

### 3.2. Translation Can Be Exact or Approximate

MM2 does not store a mapping for every record because that would bloat the internal topic. The connector emits mappings based on the `offset.lag.max` threshold and maintains a bounded cache per partition.

If the source committed offset matches a mapping still in the cache, the target offset can be translated accurately. If it does not match, MM2 uses the target offset of the nearest preceding source mapping plus one to pick a safe position, accepting re-reading some records.

Illustrative example of mappings remaining in the cache:

| Source offset | Target offset |
|---:|---:|
| 1.000 | 940 |
| 900 | 845 |
| 800 | 750 |
| 600 | 560 |

If a consumer committed source offset 900, the mapping matches directly and translates to target offset 845.

If a consumer committed source offset 870, there is no exact mapping. MM2 uses a preceding mapping via a conservative algorithm; the consumer may start earlier than the exact equivalent position and reprocess some records.

More specifically, if the nearest preceding mapping is source offset 800 to target offset 750, source committed offset 870 may translate to target offset 751. The consumer will re-read records from 751 up to the true equivalent of source offset 870. The wider the spacing between mappings, the more records may need reprocessing.

Crucially, MM2 prioritizes avoiding skipped data. Translated offsets may cause consumers to re-read records, so business handlers must be idempotent or include deduplication.

### 3.3. Translation Cannot Be Guaranteed for Very Recent Offsets

If a consumer committed a source offset newer than the latest mapping recorded by `MirrorSourceConnector`, MM2 lacks data to translate that position. In that case, translation is unavailable; checkpoint logic may represent this with offset `-1`.

Example:

- Latest offset-sync for the source partition is 700.
- Source consumer committed offset 715.
- `MirrorSourceConnector` has not yet replicated up to that offset region.

MM2 cannot infer a reliable target offset for 715. Do not pick 715 directly on the target and do not default to `latest`. Wait for replication to catch up if the source is still alive, or select a recovery position per RPO and runbook when the source is lost.

### 3.4. Older Translations Lose Precision

The offset-sync cache is bounded. Recent mappings are kept denser, while older mappings are thinned out to control size. Consequently:

- Offsets near the tail of the log are usually translated more accurately.
- Consumers with long lag may have to reprocess more records during failover.
- Very old offsets may no longer have suitable mappings.
- If the checkpoint topic or offset-syncs topic lacks data, translation capability degrades.

Offset translation is a lossy mapping, not an arithmetic formula between two logs. [Translating offsets between clusters — Red Hat](https://docs.redhat.com/en/documentation/red_hat_streams_for_apache_kafka/3.2/html/disaster_recovery_using_mirrormaker_2/con-mm2-offset-translation-str) explains the conservative algorithm and reprocessing impact.

## 4. Configurations Affecting Offset Translation

### 4.1. Key Configurations

| Config | Kafka 4.4 Default | Effect |
|---|---:|---|
| `emit.offset-syncs.enabled` | `true` | Writes offset mappings from `MirrorSourceConnector` |
| `offset.lag.max` | 100 | Downstream offset threshold before creating a new offset-sync |
| `emit.checkpoints.enabled` | `true` | Emits checkpoints for consumer groups |
| `emit.checkpoints.interval.seconds` | 60 | Checkpoint emission interval |
| `sync.group.offsets.enabled` | `false` | Writes translated offsets into target `__consumer_offsets` |
| `sync.group.offsets.interval.seconds` | 60 | Interval for syncing group offsets to target |
| `offset-syncs.topic.location` | `source` | Location of the offset-syncs topic |
| `refresh.groups.interval.seconds` | 600 | Interval for discovering new groups |
| `groups.exclude` | `console-consumer-.*, connect-.*, __.*` | Groups excluded from replication by default |

These values are defaults in the Kafka 4.4 config reference. Some distributions or deployments may override them. Verify your runtime config and the exact MM2 version in use. [Kafka 4.4 MirrorMaker Configs](https://kafka.apache.org/44/configuration/mirrormaker-configs/).

### 4.2. Tuning `offset.lag.max`

`offset.lag.max` controls the maximum downstream offset distance since the previous sync before `MirrorSourceTask` writes a new offset-sync.

- Lower values: denser mappings, more accurate translation near the log tail, but higher offset-sync topic traffic/storage and more mapping work for Connect tasks.
- Higher values: fewer mappings and lower cost, but potentially more re-read records during failover.
- Value `0`: forces a mapping for every replicated record, maximizing accuracy at potentially high overhead on high-throughput topics.

Kafka 4.4's default is 100. Config documentation approximates potential failover duplicates as `Partition Count × offset.lag.max`; this is an estimate, not a hard upper bound, because commit timing, lag, and mapping schedules also affect it.

Do not set `offset.lag.max` to `0` cluster-wide just to optimize a single sensitive consumer group. Benchmark throughput, internal topic growth, and checkpoint latency before changing it.

### 4.3. Tuning Checkpoint and Sync Intervals

`emit.checkpoints.interval.seconds` controls checkpoint emission frequency. `sync.group.offsets.interval.seconds` controls how often translated offsets are written to target `__consumer_offsets`.

Longer intervals can:

- Reduce metadata polls/commits and connector load.
- Leave target checkpoints older relative to source consumer progress.
- Increase potentially reprocessed records or waiting time during planned failover.

Shorter intervals reduce sync delay, but cannot eliminate data replication lag. Checkpoints can translate only up to records that have already replicated and have matching offset-sync mappings.

### 4.4. Selecting Consumer Groups to Replicate

Only groups permitted by `GroupFilter` are checkpointed/synced. Check:

- `groups` and `groups.exclude`.
- Whether the group ID is excluded by regex.
- Whether the group commits offsets regularly.
- Whether topics/partitions read by the group are included in the topic replication flow.
- Whether the group is an internal group of Connect, console, or another app.

Default `groups.exclude` skips `console-consumer-.*`, `connect-.*`, and `__.*`. If testing offset sync in a lab with console consumer, configure include/exclude accordingly; do not open filters to all groups in production without review.

## 5. Replication Policy and Topic Names in DR

### 5.1. `DefaultReplicationPolicy`

By default, MM2 prepends the source cluster alias to remote topic names. Example:

| Primary | DR |
|---|---|
| `orders.v1` | `primary.orders.v1` |
| `payments.v1` | `primary.payments.v1` |
| `inventory.changed` | `primary.inventory.changed` |

Consumers failing over to DR must subscribe to the corresponding remote topic. `RemoteClusterUtils` also uses the replication policy to format topic names in its output.

MM2 maintains a one-to-one partition mapping: source partition `i` is replicated to partition `i` of the remote topic. Remote topics need the same partition count as the source to preserve mapping and per-partition record order.

### 5.2. `IdentityReplicationPolicy`

`IdentityReplicationPolicy` preserves original topic names on the target—for example, `orders.v1` stays `orders.v1`. This is convenient when applications want to avoid changing topic subscriptions on failover, provided you ensure:

- The target does not have a same-named local topic written by another workload.
- The flow topology cannot mix data from multiple sources into the same topic-partition.
- `MirrorSourceConnector`, `MirrorCheckpointConnector`, and `MirrorClient` all use the same replication policy.
- ACLs and producer/consumer permissions on the target match non-prefixed topic names.

If MirrorMaker uses `DefaultReplicationPolicy` while `RemoteClusterUtils` is configured with `IdentityReplicationPolicy`, topic mappings become inconsistent and translation may fail to locate the right remote topic.

### 5.3. Choosing a Policy for Active/Passive

In active/passive, the target receives no business writes before failover, so `IdentityReplicationPolicy` can be used to preserve topic names. After stopping MM2 and promoting DR to primary, producers continue writing to the same topic name consumers already use. This simplifies switching subscriptions, provided the target lacks conflicting local topics and ACLs are updated so applications have write permissions after cutover.

With `DefaultReplicationPolicy`, consumers on DR read topics prefixed with the source alias, while new producers after failover typically write to non-prefixed local topics. Applications must have a strategy for transitioning from remote topics to local topics; never assume the two topics form a single contiguous log or share global ordering.

`IdentityReplicationPolicy` fits when only one side is active for that topic. For active/active or multiple sources replicating into one target, `DefaultReplicationPolicy` separates streams by source and prevents multiple sources writing into the same topic-partition.

When selecting `IdentityReplicationPolicy`, configurations must be consistent across `MirrorSourceConnector`, `MirrorCheckpointConnector`, and `MirrorClient` used for offset translation.

### 5.4. Do Not Write Directly to Remote Topics While Replication Runs

While the source remains active and MM2 is replicating, remote topics are managed as copies from the source. Business producers must not write directly into remote topics. During failover, the source must be fenced and `MirrorSourceConnector` stopped before the target becomes primary. With `IdentityReplicationPolicy`, the same-named topic on DR can switch to accepting writes after cutover; with `DefaultReplicationPolicy`, the prefixed remote topic and the post-cutover local topic are two distinct topics.

## 6. Configuring MM2 for Active/Passive

The example below illustrates a one-way replication flow from `primary` to `dr`. Broker names and addresses are placeholders; production must add TLS/SASL, ACLs, Connect worker settings, internal topic replication factors, and proper sizing.

~~~properties
clusters = primary, dr

primary.bootstrap.servers = primary-broker-1:9092,primary-broker-2:9092
dr.bootstrap.servers = dr-broker-1:9092,dr-broker-2:9092

primary->dr.enabled = true
dr->primary.enabled = false

primary->dr.topics = orders.*, payments.*
primary->dr.groups = orders-consumer, payments-consumer
primary->dr.replication.policy.class = org.apache.kafka.connect.mirror.IdentityReplicationPolicy

# Source connector emits offset-sync mappings.
primary->dr.emit.offset-syncs.enabled = true
primary->dr.offset.lag.max = 100

# Checkpoint connector emits checkpoints on DR.
primary->dr.emit.checkpoints.enabled = true
primary->dr.emit.checkpoints.interval.seconds = 30

# Write translated offsets to __consumer_offsets on DR.
primary->dr.sync.group.offsets.enabled = true
primary->dr.sync.group.offsets.interval.seconds = 30

# Place offset-syncs topic on source by default.
primary->dr.offset-syncs.topic.location = source
~~~

In dedicated MirrorMaker mode, flow configs use the `source->target` prefix. If deploying individual connectors via the Kafka Connect REST API, property names and scope must follow the corresponding connector configuration. Never copy a dedicated-mode file verbatim into standalone connectors without adjusting structure.

### 6.1. Conditions for Automatic Group Offset Sync

When `sync.group.offsets.enabled` is enabled:

1. The checkpoint connector must be able to read offset-sync mappings.
2. The group must be permitted by `GroupFilter`.
3. Topics and partitions must be replicated.
4. Translation must have sufficient mappings to compute target offsets.
5. The target consumer group must have no active consumer members; MM2 writes offsets only when that group has no active consumers on the target.

That last condition prevents MM2 from overwriting progress of consumers already running in DR. Therefore, do not start consumers in DR before expected offset sync finishes if you want consumers to automatically pick up the latest checkpoint.

### 6.2. Checking Internal Topics

Verify internal topics and access permissions:

- Offset-syncs topic on the cluster selected by `offset-syncs.topic.location`.
- Checkpoints topic on target.
- Heartbeat topic.
- `__consumer_offsets` on source and target.
- Kafka Connect config/offset/status topics of MM2 workers.

Set appropriate replication factors and retention. If offset-syncs are deleted too early or the checkpoint topic lacks sufficient retention, ability to recover older offsets degrades.

## 7. Two Ways to Move Consumers to DR

### 7.1. Approach A — Automatic Sync to `__consumer_offsets`

Suitable for active/passive when you want consumers to start on DR with the same group ID:

1. Enable `emit.checkpoints.enabled`.
2. Enable `sync.group.offsets.enabled`.
3. Ensure the group is included and topics are replicated.
4. Wait for checkpoints and offset sync to run steadily.
5. On failover, stop consumers on primary and verify no active group members remain on DR.
6. Wait at least one sync cycle after the final committed offset on source, if source is still reachable.
7. Start consumers on DR with the same group ID and remote topic subscriptions.

Consumers will read offsets from target `__consumer_offsets`. With `DefaultReplicationPolicy`, subscriptions must target topics prefixed with the source alias, e.g., `primary.orders.v1`. With `IdentityReplicationPolicy` as in the active/passive example above, consumers keep using the original name `orders.v1`.

Never rely on automatic offset sync as proof that the target holds all data. Verify replication lag and log end offsets before switching.

### 7.2. Approach B — Manual Translation via `RemoteClusterUtils`

Suitable when:

- `sync.group.offsets.enabled` was not enabled.
- Group offsets must be translated during an unplanned failover.
- You want the newest checkpoint from the checkpoints topic before committing to target.

`RemoteClusterUtils.translateOffsets()` accepts:

- Properties connecting to the target cluster and configuring the replication policy.
- Source cluster alias.
- Consumer group ID on source.
- Timeout for reading the checkpoint topic.

Example:

~~~java
import java.time.Duration;
import java.util.HashMap;
import java.util.Map;
import java.util.concurrent.TimeUnit;

import org.apache.kafka.clients.CommonClientConfigs;
import org.apache.kafka.clients.admin.Admin;
import org.apache.kafka.clients.consumer.OffsetAndMetadata;
import org.apache.kafka.common.TopicPartition;
import org.apache.kafka.connect.mirror.IdentityReplicationPolicy;
import org.apache.kafka.connect.mirror.RemoteClusterUtils;

public final class DrOffsetMigration {

    private DrOffsetMigration() {
    }

    public static void translateAndCommit(
            String drBootstrapServers,
            String sourceAlias,
            String groupId) throws Exception {

        Map<String, Object> mirrorClientProps = new HashMap<>();
        mirrorClientProps.put(
                CommonClientConfigs.BOOTSTRAP_SERVERS_CONFIG,
                drBootstrapServers);
        mirrorClientProps.put(
                "replication.policy.class",
                IdentityReplicationPolicy.class.getName());

        Map<TopicPartition, OffsetAndMetadata> translated =
                RemoteClusterUtils.translateOffsets(
                        mirrorClientProps,
                        sourceAlias,
                        groupId,
                        Duration.ofSeconds(60));

        if (translated.isEmpty()) {
            throw new IllegalStateException(
                    "No translated offsets found for group " + groupId);
        }

        Map<String, Object> adminProps = Map.of(
                CommonClientConfigs.BOOTSTRAP_SERVERS_CONFIG,
                drBootstrapServers);

        try (Admin admin = Admin.create(adminProps)) {
            admin.alterConsumerGroupOffsets(groupId, translated)
                    .all()
                    .get(30, TimeUnit.SECONDS);
        }
    }
}
~~~

This is a condensed example matching the active/passive flow in the configuration section, using `IdentityReplicationPolicy` to keep topic names unchanged. In production, `adminProps` and `mirrorClientProps` must include DR cluster security settings, TLS/SASL, timeouts, and credential providers. If using `DefaultReplicationPolicy` or a custom `ReplicationPolicy`, configure that same policy instead of `IdentityReplicationPolicy`.

`RemoteClusterUtils` reads the checkpoints topic to find matching offsets. The timeout must be large enough for the checkpoint topic size and number of consumer groups. Never call this API on the per-record request path; it is a control-plane operation for migration/failover.

After `alterConsumerGroupOffsets` succeeds, start consumers in DR with the same group ID and proper topic mapping. Ensure the group has no active members while writing offsets.

Before calling `alterConsumerGroupOffsets`, verify the group has no active consumer members on DR. The Admin API alters a group's committed offsets; if consumers are running, they may concurrently commit other progress and race with the failover operation.

### 7.3. Manual Assign/Seek

Another option is fetching the translated offsets map, manually assigning partitions, and seeking to corresponding positions. This helps in custom migration workflows, though the application must manage partition assignments and subsequent progress commits itself.

If using normal subscribe/group coordinator management, let the group pick up synced committed offsets on the target instead of mixing both mechanisms. Never allow two instances of the same group to simultaneously seek manually and receive coordinator assignments without an explicit synchronization protocol.

## 8. Preconditions Before Moving Consumers

Offset translation is only one piece of failover. Before starting consumers on DR, check the following preconditions.

### 8.1. Data Replicated Closely Enough

- `MirrorSourceConnector` and related tasks are `RUNNING`.
- Replication lag is within accepted RPO.
- `record-age-ms` and `replication-latency-ms` are not spiking abnormally.
- Required topics/partitions exist on target.
- Remote topics have the exact right partition counts.
- Target log end offsets have advanced into the needed range.
- No partition replication is stuck or mistakenly filtered out.

### 8.2. Checkpoints Fresh and Translatable

- Group ID is included in the `groups` filter.
- Source consumers committed offsets per application policy.
- `MirrorCheckpointConnector` emitted checkpoints after the latest commit.
- Offset-syncs topic still retains mappings for the partitions.
- Target checkpoint topic has data and is readable.
- Translation does not return unavailable positions.
- If relying on auto sync, `sync.group.offsets.enabled` is enabled and the target group is inactive.

### 8.3. Topic Mapping Accurate

- Consumers know remote topic names on DR.
- Replication policy matches between MM2 and `MirrorClient`.
- Partition counts and partition mappings align.
- Topic filters did not omit dependent topics.
- Schemas/serializers and converters are compatible.
- Consumer principal ACLs permit `READ` on topics and groups in DR.

### 8.4. Primary Fenced or Stopped

In active/passive, ensure only one cluster accepts writes for the business stream:

- Stop producers on primary during planned failover.
- For unplanned failover, confirm primary is no longer serving or is fenced from clients.
- Block old producers from reconnecting to primary after DR becomes the new primary.
- Avoid both clusters accepting writes for a business key if the application lacks a conflict-resolution strategy.

### 8.5. Applications Ready to Connect to DR

Verify bootstrap servers, DNS, TLS certificates, SASL credentials, ACLs, schema registry, downstream databases/APIs, and network routes. Kafka failover does not automatically fail over databases, object stores, or other dependencies.

## 9. Planned Failover — Controlled Cluster Switchover

Planned failover typically minimizes the data gap because the source remains alive and producers can be stopped so MM2 replicates remaining data.

### 9.1. Procedure

~~~mermaid
sequenceDiagram
    participant P as Primary
    participant M as MirrorMaker 2
    participant D as DR cluster
    participant A as Applications

    A->>P: Stop producers
    M->>P: Finish reading source log
    M->>D: Replicate remaining records
    A->>P: Drain and stop source consumers
    M->>D: Emit final checkpoints
    A->>D: Start producers on DR
    A->>D: Start consumers with translated offsets
~~~

Operational steps:

1. Confirm the DR cluster is healthy and topics/partitions/ACLs are synced.
2. Check `record-age-ms`, `replication-latency-ms`, and `checkpoint-latency-ms`.
3. Stop all producers writing to primary.
4. Wait for `MirrorSourceConnector` to replicate the remaining data gap. Connector `byte-rate`/`record-rate` for migrated topics drops to 0 once no new data remains to copy.
5. Stop `MirrorSourceConnector` via Kafka Connect procedures after confirming replication drain is complete.
6. If failback may be needed later, record target Log End Offsets of remote topics.
7. Start producers writing to local topics on DR after primary is fenced and source replication has drained.
8. Let consumers on primary drain to zero lag if time permits. This improves offset translation accuracy.
9. Stop consumers on primary. If using automatic offset sync, wait at least one `sync.group.offsets.interval.seconds` so final checkpoints are written to `__consumer_offsets` on DR. If auto sync is disabled, use `RemoteClusterUtils` to translate the latest checkpoints and commit manually to DR.
10. Stop `MirrorCheckpointConnector` after final offset sync completes or after retrieving needed checkpoints.
11. Start consumers on DR with the same group ID and remote topic subscriptions.
12. Monitor end-to-end latency, consumer lag, duplicates, and business invariants.

Actual sequencing may adapt per application, but never start DR consumers before confirming required offsets are synced/translated. Starting the consumer group on DR too early creates active members that block MM2 from updating committed offsets automatically.

### 9.2. Why Can Planned Failover Achieve Near-Zero Data Loss?

Once primary producers stop, MM2 can finish replicating all remaining records. Once primary consumers finish processing and commit final offsets, checkpoints can reflect that exact progress. These conditions shrink or eliminate the reprocessing window caused by sparse offset mappings.

This does not mean MM2 guarantees zero downtime or zero data loss in every configuration. You must verify replication drain, checkpoint completion, source consumer commits, and downstream applications.

## 10. Unplanned Failover — Switching Clusters During a Primary Outage

When the primary is lost, you cannot wait for source producers/consumers to commit further or wait for MirrorMaker to replicate remaining records.

### 10.1. Determining Actual RPO

MM2 replicates asynchronously. A record ACKed by primary to a producer may not yet have reached DR at the time of outage.

Actual RPO depends on:

- Replication lag and record age.
- Producer rate prior to the outage.
- Connector/task health and disconnect duration.
- Cross-cluster network throughput.
- Last time data was appended on the target.

`record-age-ms` indicates record age at replication time. You can combine recent `byte-rate` and lag duration to estimate data at risk of not replicating, though that is only an estimate; it does not substitute for reconciling LEOs and business data.

### 10.2. Procedure

1. Confirm primary cannot serve and decide failover per DR policy.
2. Fence old producers/clients to prevent split-brain if primary recovers.
3. Inspect DR topics, partitions, ACLs, connector status, and latest replication metrics.
4. Stop or isolate `MirrorSourceConnector`/`MirrorCheckpointConnector` per source state and runbook.
5. Retrieve the latest checkpoints on DR.
6. Use `RemoteClusterUtils.translateOffsets()` to compute target offsets from checkpoints if fresher precision is needed than what synced to `__consumer_offsets`.
7. If translation yields no result for a partition, do not guess offsets. Choose an explicit recovery policy such as earliest retained, latest, or an operator-determined offset after business reconciliation.
8. Commit translated offsets to target groups while groups have no active members.
9. Update application bootstrap servers, topic mappings, and security configs.
10. Start consumers on DR; watch for duplicates/replays and verify business state.
11. Start producers on DR after fencing the old source.
12. Record the data gap, actual RPO, per-partition offsets, and compensating data actions.

If the source offset is newer than the latest offset-sync, MM2 cannot translate that position accurately. If final records were not replicated, the target lacks those records for consumers to read; offset translation cannot recreate lost data.

### 10.3. Choosing a Position When Offsets Cannot Be Translated

| Option | Behavior | When to Use |
|---|---|---|
| Use latest valid checkpoint | Resumes at translated position; may reprocess | Default preference when checkpoints are valid |
| Seek earliest | Re-reads from start of retained log | Need to minimize missed records; large replay acceptable |
| Seek latest | Starts from end of target log | Only when the business allows skipping old backlog |
| Manual offset | Operator picks position from LEO/checkpoint/business marker | Special investigation and tight control needed |

Do not default to `latest` just to work around a `-1` translation result. Doing so can skip records consumers have not yet processed.

## 11. RPO, RTO, and Duplicate Exposure

### 11.1. RPO

Recovery Point Objective is the maximum planned acceptable data loss. With asynchronous MM2, RPO depends not just on checkpoint interval, but also on data topic replication lag.

Example:

- Checkpoints update every 30 seconds.
- Data replication lag is currently 5 seconds.
- Primary fails abruptly.

Consumer offset checkpoints may lag by up to the sync schedule, while target data may simultaneously lack the newest unreplicated records. Evaluate both lag dimensions, not just one config interval.

### 11.2. RTO

Recovery Time Objective is the time required to restore service. RTO includes:

- Detecting and deciding failover.
- Fencing primary.
- Verifying target cluster.
- Translating/syncing offsets.
- Updating bootstrap/security configs.
- Starting consumers/producers and rebalancing.
- Warming up dependencies and validating business flows.

MM2 does not decide failover automatically. Decisions belong to operators or external automation, while MM2 supplies replication, checkpoints, and heartbeats to inform the decision.

### 11.3. Duplicates and Idempotency

Conservative offset translation can cause consumers to re-read records. Duplicates can arise from:

- Checkpoint intervals.
- Sparse offset-sync mappings.
- Source consumer lag.
- Failover while replication has not caught up.
- Consumers completing side effects before committing offsets.

Consumers should use event IDs/idempotency keys, upserts, or deduplication stores for critical side effects. Do not assume Kafka offset translation provides exactly-once business processing across two clusters.

## 12. Monitoring and Confirming Readiness

### 12.1. `MirrorSourceConnector` Metrics

| Metric | Meaning | How to Use |
|---|---|---|
| `record-rate` | Records replicated per second | Confirm stream is advancing |
| `byte-rate` | Bytes replicated per second | Track throughput and drain completion |
| `record-age-ms` | Record age at replication time | Estimate data gap and RPO |
| `replication-latency-ms` | Time from source to target ACK | Track replication delay |
| `record-count` | Total replicated records | Reconcile volume |

### 12.2. `MirrorCheckpointConnector` Metrics

Monitor `checkpoint-latency-ms` and connector/task status. Rising checkpoint latency can leave target consumer offsets lagging behind source consumer commits.

### 12.3. Kafka Cluster Metrics

Monitor:

- Log end offsets and log start offsets of remote partitions.
- Consumer lag per partition.
- `BytesInPerSec` and `ReplicationBytesInPerSec`.
- Under-replicated partitions and offline replicas on target.
- Broker request errors, quota throttling, and network failures.
- Connect task failures, `source-record-poll-rate`, and connector restarts.
- Heartbeat freshness and replication hops if using `RemoteClusterUtils`.

Kafka 4.4 monitoring docs list `BytesInPerSec`, `ReplicationBytesInPerSec`, and consumer `records-lag-max`. MM2 also exposes dedicated replication and checkpoint metrics. [Apache Kafka 4.4 Monitoring](https://kafka.apache.org/44/operations/monitoring/); [Apache Kafka 4.4 Geo-Replication](https://kafka.apache.org/44/operations/geo-replication-cross-cluster-data-mirroring/).

### 12.4. Readiness Gate Before Failover

A readiness table should include:

| Check | Acceptance Criterion |
|---|---|
| Source/target flow | Required connectors and tasks are `RUNNING` |
| Data replication lag | Within RPO |
| Checkpoint latency | Within runbook threshold |
| Offset mapping | Mappings exist for every partition/group to fail over |
| Target topics | Exist with exact partition counts and retention |
| Target ACLs | Consumer/producer principals have permissions |
| Target consumer group | No active members prior to offset sync |
| Primary fencing | No old producers remain writing to source after cutover |
| Dependencies | Schemas, databases, APIs, and networks ready in DR |

## 13. Troubleshooting

| Symptom | Common Cause | Resolution |
|---|---|---|
| No checkpoint topic | Checkpoint connector not running, `emit.checkpoints` off, or group/topic filtered | Inspect tasks, `groups` filter, and connector config |
| Checkpoints exist but `__consumer_offsets` on DR unchanged | `sync.group.offsets.enabled=false` or target group active | Enable sync and stop target members before syncing |
| Translation returns offset -1 / no result | Source commit newer than latest offset-sync mapping | Wait for replication if source alive; if source lost, apply recovery position policy |
| Consumers read wrong topic on DR | `DefaultReplicationPolicy` prefix not applied | Subscribe to remote topic or align `IdentityReplicationPolicy` |
| Translation timeout | Large checkpoint topic or `MirrorClient` lacks permissions/timeout | Increase timeout appropriately, check ACLs and checkpoint topic |
| One partition lacks translated offset | Partition not replicated or mapping missing | Check topic filter, partition mapping, and offset-syncs |
| Target consumer fails to receive new offsets | Group member active on target | Stop group members, wait for sync interval, and re-check |
| Heavy duplicates after failover | Sparse mappings, stale checkpoints, or source consumer lag | Lower `offset.lag.max` after benchmarking, shorten intervals, strengthen idempotency |
| DR topic missing recent records | Asynchronous replication had not caught up before outage | Evaluate RPO and recover data from other sources if available |
| MirrorMaker heartbeats present yet topic lag high | Heartbeats prove only partial connectivity | Monitor `record-age`, replication latency, and per-partition metrics |

## 14. Checklist Before, During, and After Failover

### Before failover

- [ ] Identified primary, DR, and exact replication flow direction.
- [ ] Topic filters include all business topics needing recovery.
- [ ] Consumer group filters include groups needing cutover.
- [ ] Offset-syncs and checkpoints topics exist with proper replication factor/retention.
- [ ] Replication policy consistent between MM2 and `RemoteClusterUtils`.
- [ ] Remote topics have matching partition counts.
- [ ] `record-age-ms`, `replication-latency-ms`, and `checkpoint-latency-ms` within thresholds.
- [ ] DR ACLs, security credentials, and dependencies ready.
- [ ] Plan exists to fence primary and prevent concurrent producer writes.

### During failover

- [ ] Planned: stop source producers and wait for replication drain.
- [ ] Planned: stop `MirrorSourceConnector` after confirming drain.
- [ ] Planned: stop source consumers after processing/committing to chosen point.
- [ ] Ensure target consumer groups are inactive while writing translated offsets.
- [ ] Use auto sync or `RemoteClusterUtils` per runbook.
- [ ] Never guess offsets when translation is unavailable.
- [ ] Update bootstrap servers and remote topic mappings.
- [ ] Enable producers on DR only after primary is fenced.

### After failover

- [ ] Consumer groups run steadily and lag trends downward.
- [ ] No partitions skipped or encountering offset-out-of-range errors.
- [ ] Duplicates safely handled at the business layer.
- [ ] Producers write only to the active cluster.
- [ ] Actual RPO/RTO documented.
- [ ] Plans exist to rebuild DR and fail back before declaring full recovery.

## 15. Hands-On Labs and Self-Check

### Lab A — Create Offset Mappings and Checkpoints

1. Build two lab Kafka clusters: `primary` and `dr`.
2. Create topic `orders.v1` with three partitions on primary.
3. Configure MM2 to replicate `orders.v1` from primary to dr.
4. Use `IdentityReplicationPolicy` per the sample active/passive config and confirm topic `orders.v1` appears on DR. If testing `DefaultReplicationPolicy`, verify topic `primary.orders.v1`.
5. Create consumer group `orders-consumer` and commit offsets on primary.
6. Enable the checkpoint connector and inspect `offset-syncs` and `checkpoints` topics.
7. Compare source committed offsets against target translated offsets per partition.

### Lab B — Automatic Offset Sync

1. Enable `emit.checkpoints.enabled` and `sync.group.offsets.enabled`.
2. Set short checkpoint/sync intervals in the lab environment.
3. Ensure the target consumer group has no active members.
4. Wait for offset sync to complete.
5. Run `kafka-consumer-groups.sh --describe` on DR to inspect committed offsets.
6. Start DR consumers with the same group ID and remote topic subscription.
7. Confirm consumers resume from translated positions.

### Lab C — Manual Translation

1. Disable `sync.group.offsets.enabled` while continuing to emit checkpoints.
2. Commit offsets on the source consumer group.
3. Run a Java program calling `RemoteClusterUtils.translateOffsets()`.
4. Print the map of topic-partitions and translated offsets.
5. Use `Admin.alterConsumerGroupOffsets()` to write the map to the target.
6. Start consumers on DR and verify resume positions.
7. Test with a low timeout and inspect error handling.

### Lab D — Planned Failover

1. Generate continuous producer traffic on primary.
2. Observe `record-age-ms` and `replication-latency-ms`.
3. Stop primary producers.
4. Wait for replication `byte-rate`/`record-rate` to drop to 0.
5. Stop `MirrorSourceConnector`.
6. Let primary consumers drain backlog and commit offsets.
7. Wait for `sync.group.offsets.interval.seconds`.
8. Stop the checkpoint connector and move consumers to DR.
9. Inspect duplicates, consumer lag, and end-to-end processing.

### Lab E — Unplanned Failover

1. Generate workload and consumer lag on primary.
2. Abruptly stop primary before MM2 replicates all data.
3. Check the final `record-age` and checkpoint latency.
4. Translate offsets from checkpoints using `RemoteClusterUtils`.
5. Identify any partitions without mappings.
6. Choose recovery positions per policy and explain the RPO.
7. Start consumers on DR and confirm no replicated records are skipped.
8. Record potentially lost record counts and reprocessed record counts.

### Self-Check Questions

1. Why does offset 500 on primary not necessarily correspond to offset 500 on DR?
2. When committed offset is N, what is the next record offset to read?
3. How do the `offset-syncs` topic and `checkpoints` topic differ?
4. What are `MirrorSourceConnector` and `MirrorCheckpointConnector` responsible for?
5. Why doesn't MM2 record a mapping for every single record?
6. When can offset translation be exact?
7. Why can approximate offset translation create duplicates while avoiding skipped data?
8. What happens if a consumer commits an offset newer than the latest offset-sync?
9. How does `offset.lag.max` affect precision and overhead?
10. How does `emit.checkpoints.enabled` differ from `sync.group.offsets.enabled`?
11. Why does an active target group prevent MM2 from writing offsets automatically?
12. How does `DefaultReplicationPolicy` affect topic names in DR?
13. When is `IdentityReplicationPolicy` needed?
14. What conditions must be met before a planned failover?
15. How does an unplanned failover impact RPO?
16. Why are successful heartbeats insufficient proof that DR is ready?
17. What does `RemoteClusterUtils.translateOffsets()` use the checkpoint topic for?
18. Why must primary be fenced before producers write to DR?
19. How should consumers be designed to handle record reprocessing?
20. Which components make up RPO and RTO in MM2 failover?

## Conclusion

Offset translation is an essential step when consumers move between Kafka clusters because each cluster maintains its own log offsets. MM2 uses offset-sync mappings and checkpoints to locate corresponding positions per topic-partition. Translation can be approximate and favors reprocessing over skipping records; offsets newer than the replicated region may be untranslatable. You can sync translated offsets automatically into DR's `__consumer_offsets` or translate manually via `RemoteClusterUtils`. Before switching consumers, confirm replication lag, checkpoint freshness, topic mapping, target group state, security, and primary fencing. Planned failover can shrink data gaps by stopping producers and draining replication; unplanned failover must accept RPO matching unreplicated data and handle duplicates via application idempotency.

## References

- [Apache Kafka 4.4 — MirrorMaker Configs](https://kafka.apache.org/44/configuration/mirrormaker-configs/)
- [Apache Kafka 4.4 — Geo-Replication](https://kafka.apache.org/44/operations/geo-replication-cross-cluster-data-mirroring/)
- [Apache Kafka 4.4 — RemoteClusterUtils Javadoc](https://kafka.apache.org/44/javadoc/org/apache/kafka/connect/mirror/RemoteClusterUtils.html)
- [Apache Kafka KIP-382 — MirrorMaker 2.0](https://cwiki.apache.org/confluence/display/KAFKA/KIP-382%3A+MirrorMaker+2.0)
- [Red Hat — Translating offsets between clusters](https://docs.redhat.com/en/documentation/red_hat_streams_for_apache_kafka/3.2/html/disaster_recovery_using_mirrormaker_2/con-mm2-offset-translation-str)
- [Red Hat — Failing over to a disaster recovery cluster](https://docs.redhat.com/en/documentation/red_hat_streams_for_apache_kafka/3.2/html/disaster_recovery_using_mirrormaker_2/con-mm2-failover-str)
