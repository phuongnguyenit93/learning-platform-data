# Distinguishing Data Replication, Backups, and Deleted Data Recovery

## Multi-Layered Kafka Data Protection Design

Replication, backup, and recovery solve three different problems:

- **Replication** creates copies to maintain service availability when a broker, disk, or entire cluster fails.
- **Backup** retains an independent copy at a point in time or across a time range, allowing a return to the state before an error occurred.
- **Recovery** is the process of locating the right copy, restoring data and metadata, verifying integrity, and bringing applications back online.

A cluster with a high replication factor (RF) can still lose data due to topic deletion commands, retention, log compaction, producers writing bad data, or mistaken administrative actions. Geo-replication to a second cluster improves survival during a full cluster outage, yet copies can receive the same bad records or the same deletion operations from the source. Therefore, **a replica is not automatically a backup**.

With Apache Kafka systems, you must separately design RPO, RTO, retention, replay capabilities, and immutable backups. This lesson analyzes how to combine intra-cluster replication, MirrorMaker 2, independent backups, and runbooks for recovering deleted data.

## 1. Three Concepts and Different Goals

### 1.1 Intra-Cluster Replication

Kafka stores each partition across multiple brokers. One replica acts as leader; the remaining replicas follow the leader and are tracked in the ISR. When a broker fails, the controller can elect an in-sync replica as leader so the partition keeps serving.

```mermaid
flowchart TB
    P[Topic orders, partition 0] --> L[Leader - Broker 1]
    P --> F1[Follower - Broker 2]
    P --> F2[Follower - Broker 3]
    Producer[Producer] --> L
    L --> F1
    L --> F2
```

Intra-cluster replication primarily protects against local infrastructure failures:

- Broker process stops.
- Disk or server fails.
- A replica slows down or loses connectivity.
- A rack goes down, if replicas are placed rack-aware.

For example, RF=3 and `min.insync.replicas=2` combined with producer `acks=all` allow writes when at least two replicas remain in the ISR. This improves durability against broker failures, yet does not create an independent version history to roll back to before a deletion that is valid from Kafka's perspective.

If an administrator deletes a topic, a producer writes erroneous data, or an application sends a tombstone for a key, Kafka still executes that operation across the cluster according to configured semantics. Replication has no awareness that the operation is wrong in business terms.

### 1.2 Cross-Cluster Replication

Geo-replication copies data from a source cluster to a target cluster over the network. With Apache Kafka, MirrorMaker 2 (MM2) runs on Kafka Connect and supports:

- Copying topics and records.
- Copying selected topic configurations.
- Copying ACLs.
- Emitting checkpoints and offset mappings for consumer groups.
- Monitoring replication latency and throughput.

The target cluster can reside in a different data center or region, allowing applications to switch to the standby location if the source cluster becomes unavailable.

Cross-cluster replication is normally asynchronous. When the source suffers an outage, some recent records may not have reached the target yet. That unreplicated window forms part of the design's RPO.

### 1.3 Independent Backups

A backup is a copy restorable to an earlier time or version, managed under an independent storage policy. A sound backup design typically includes:

- A storage repository separate from the cluster and in a different failure domain.
- Versioning or point-in-time snapshots.
- Delete permissions separated from Kafka operations accounts.
- Retention longer than topic retention.
- Deletion-lock capabilities (immutability or object lock) when defending against ransomware and human error.
- Manifests, checksums, and metadata sufficient to restore.
- Periodic restore testing.

Independent backups allow recovering data that was deleted or corrupted after the mistake propagated to the standby cluster.

### 1.4 Comparison Table

| Criterion | Intra-cluster Replica | Geo-replication | Independent Backup |
|---|---|---|---|
| Primary goal | Tolerate broker/disk failures | Tolerate cluster/region outages | Return to data at an earlier point in time |
| Latency | Usually low within cluster | Depends on network and connector lag | Depends on export/snapshot schedule |
| Bad data from producer | Replicated | Typically continues replicating | Can preserve earlier version if backup completed |
| Tombstone/key deletion | Applied per log semantics | Tombstones can replicate like regular records | Can preserve pre-deletion values |
| Retention | Per topic/broker | Can sync configs and maintain separate retention | Per backup repository policy |
| Topic deletion | Replicas lost with topic | Target topic lifecycle depends on tooling/config | Can recover if backup remains |
| Point-in-time recovery | Not the goal | Not supported by default | Primary goal |
| Protection against accidental deletion | Low | Low if error is replicated | Higher when backup is independent and immutable |

## 2. Why Does Replication Not Replace Backups?

### 2.1 Intra-Cluster Replicas Share the Same Data Policies

Replicas of a partition maintain logs under the topic's shared retention and compaction settings. When segments expire, the log cleaner compacts data, or the topic is deleted, the operation applies at the topic/partition level rather than to a single replica.

Example:

1. Topic `orders` has RF=3.
2. A producer writes a bad record due to a bug.
3. The record replicates to followers.
4. Downstream applications process the bad record.

All three replicas retain the bad record. RF=3 does not create a "before the bug ran" copy.

### 2.2 Geo-Replication Also Copies Logical Errors

MM2 reads records from the source cluster and produces them to the target cluster. If the source emits a semantically wrong business record, it can replicate just like a normal record.

If a topic uses compaction, a tombstone is a record with a key and a `null` value. Tombstones represent key deletion; they are written to the log and can replicate to the target cluster. The log cleaner can later remove old values and eventually delete the tombstone itself after `delete.retention.ms`.

If MM2 syncs topic configs, the target can also inherit `cleanup.policy`, `retention.ms`, `retention.bytes`, and other permitted topic configs. In Kafka 4.2, `sync.topic.configs.enabled` and `sync.topic.acls.enabled` are enabled by default. Thus, the target cluster must be reviewed to ensure retention/compaction actually fits DR or archival goals. Never assume the target keeps data longer than the source.

### 2.3 Replication Has Latency

Suppose the source wrote up to offset 1,000,000 while the target has replicated only up to corresponding offset 998,500. If the source is lost completely, the unreplicated tail may not exist on the target.

Geo-replication RPO depends on:

- Record/byte replication lag.
- Rate at which the source creates records.
- Time to detect and resolve connector errors.
- Network partitions between regions.
- Target's ability to keep accepting data while the source is unstable.

Zero replication latency at one instant does not guarantee zero RPO continuously. Monitor continuously and test failover under realistic lag conditions.

### 2.4 Replication Is Not Immutable Historical Storage

A replica is an active copy of the live system. It usually shares write access, retention, and lifecycle with the source. A backup must retain multiple versions, isolate deletion permissions, and recover to a milestone prior to an incident.

## 3. Types of Data Deletion in Kafka

To recover properly, first classify the operation that removed the data.

### 3.1 Tombstones on Compacted Topics

For topics with `cleanup.policy=compact`, a record with a key and `null` value is interpreted as a tombstone:

```text
offset 100: customer-42 -> {"email":"old@example.com"}
offset 180: customer-42 -> {"email":"new@example.com"}
offset 250: customer-42 -> null
```

The tombstone at offset 250 marks key `customer-42` as deleted. Log compaction can remove prior values of the key and, after the tombstone retention period, remove the marker itself.

`delete.retention.ms` governs how long tombstones are retained; Kafka 4.2's default is one day. A consumer rebuilding state from the start of the log must catch up to the head within an adequate window to ensure it observes the delete marker. Once the cleaner removes the tombstone, re-reading the current topic alone cannot reconstruct the old value.

**To recover the pre-tombstone value**, you need a source still holding the old version: an independent backup, full archive, or system of record. Replicas or mirror clusters that received the tombstone are not reliable recovery sources for old values.

### 3.2 Retention Deleting Segments

With `cleanup.policy=delete`, Kafka deletes old log segments once `retention.ms` or `retention.bytes` is exceeded. Retention is a data lifecycle policy independent of whether consumer groups have finished reading.

Example:

```properties
cleanup.policy=delete
retention.ms=604800000
retention.bytes=-1
```

This example retains logs for a seven-day time limit with no per-partition size limit. Once a segment becomes eligible for deletion, consumers cannot seek back to data removed from the log.

If MM2 fails to read a segment before source retention deletes it, the connector cannot retrieve lost records from the source. The target can also drop records due to its own retention or synced topic configs.

### 3.3 Deleting an Entire Topic

Topic deletion is a cluster-level administrative action. It differs from emitting a tombstone for a key:

- A tombstone is a record inside a compacted topic.
- Topic deletion is an administrative action removing the topic and all its partition data.

Never assume having geo-replication guarantees recovering a deleted topic. Target topic lifecycle, topic discovery, and deletion handling depend on tools, versions, and replication configurations. Verify the behavior of your deployed topology and always maintain independent backups for critical topics.

### 3.4 Accidental Writes or Semantically Corrupted Data

Cases like producers sending wrong prices, updating wrong statuses, replaying incorrect events, or leaked credentials writing destructive data can all replicate to another cluster.

Kafka validates only protocol framing, schemas (if integrated), and configured access permissions. It does not inherently know whether an event is valid in business terms. Versioned backups and point-in-time recovery procedures let you return to the state before bad data was written.

### 3.5 Quick Classification

| Symptom | Incident Type | Recovery Source to Seek |
|---|---|---|
| A key disappears from a compacted topic | Tombstone/compaction | Backup of old values or source of truth |
| Old offsets are no longer readable | Retention or compaction | Archive/backup retaining history |
| Topic no longer exists | Topic deletion | Topic backup and metadata/config backup |
| Many bad records appear in both clusters | Producer/application corruption | Point-in-time backup prior to error timestamp |
| Source cluster lost while target holds latest data | Disaster recovery | Target cluster, offset checkpoints, and failover runbook |

## 4. Geo-Replication with MirrorMaker 2

### 4.1 Active/Passive Architecture

An active/passive model typically has one primary cluster accepting writes and one standby cluster receiving copies:

```mermaid
flowchart LR
    App[Producer applications] --> A[Primary Kafka]
    A -->|MM2 source consume| M[MirrorMaker 2]
    M -->|target produce| B[Secondary Kafka]
    B -->|standby consumers after failover| DR[DR applications]
    A -->|primary consumers| C[Primary applications]
```

During normal operation:

- Producers write to primary.
- Production consumers read from primary.
- MM2 reads records from primary and writes to secondary.
- Secondary is monitored, but standby applications do not automatically run concurrently with the same consumer group unless intentionally designed.

When primary fails, operations verify secondary holds data within RPO, fence primary to prevent dual writes, and then switch applications to secondary.

### 4.2 One-Way Flow Configuration

Minimal MM2 configuration example for flow `primary -> secondary`:

```properties
clusters = primary, secondary
primary.bootstrap.servers = primary-1:9092,primary-2:9092
secondary.bootstrap.servers = secondary-1:9092,secondary-2:9092

primary->secondary.enabled = true
primary->secondary.topics = orders, customers, payments
primary->secondary.groups = order-projection, payment-projection
```

This is an illustrative example. Production requires security configuration, replication factors for remote topics, topic filters, worker capacity, converters, ACLs, and MM2 internal topics.

By default, `DefaultReplicationPolicy` prepends the source cluster name to target topic names. For example, `orders` on primary may appear as `primary.orders` on secondary. This distinguishes data origin and avoids writing two clusters into one topic-partition in multi-directional topologies.

### 4.3 Syncing Consumer Offsets

Offsets in two clusters are not necessarily identical. MM2 uses `offset-syncs` and `checkpoints` topics to map source offsets to corresponding offsets on remote topics. In Kafka 4.2:

- `emit.checkpoints.enabled` is enabled by default.
- `emit.checkpoints.interval.seconds` defaults to 60 seconds.
- `sync.group.offsets.enabled` is disabled by default.
- When `sync.group.offsets.enabled` is enabled, MM2 periodically writes translated offsets into target `__consumer_offsets` when that group has no active consumers on the target.

Therefore, "having replicated the topic" does not mean consumers can resume at the exact same offset number. Before failover, check the latest checkpoints, offset mappings, remote topic names, and whether group offsets were synced.

Never copy raw `CURRENT-OFFSET` numbers from primary to secondary without translating offsets. Offsets are assigned independently by brokers in each cluster.

### 4.4 Replication Latency and RPO

MM2 exposes metrics by source, target, topic, and partition, including:

- `record-rate`, `record-count`.
- `byte-rate`, `byte-count`.
- `record-age-ms`.
- `replication-latency-ms`.
- `checkpoint-latency-ms`.

Monitor maximum lag per partition, not just cluster-wide averages. A critical topic can lag behind even while an overview dashboard stays green.

### 4.5 Topic Config Sync Can Affect Data Retention

In Kafka 4.2, `sync.topic.configs.enabled` is enabled by default so remote topics are periodically configured to match source topics. This can cause the target to receive the same `cleanup.policy`, `retention.ms`, `retention.bytes`, or other sync-eligible configs.

If secondary's goal is DR with longer retention than primary, you must:

1. Check MM2's property filter.
2. Decide explicitly which configs must match source and which must remain independent.
3. Configure filters/automation to preserve target retention per DR policy.
4. Re-verify after each MM2 sync and after topic config changes.

Do not simply set longer retention once and assume the target will retain it. If config sync overwrites it, archival/retention objectives can be broken.

### 4.6 MM2 Is Not a Backup

MM2 is useful for cluster failover and migration. It does not inherently provide:

- Immutable point-in-time snapshots.
- Independent multi-version storage.
- Retention beyond source/target deletion policies.
- Recovery of business state prior to erroneous producer writes.
- Protection against accidental deletions propagating to standby topologies.

Even when using MM2's exactly-once support, that pertains strictly to replication semantics within supported scope; it does not turn the target into a point-in-time backup or stop business errors from replicating.

## 5. Designing Independent Backups for Kafka

### 5.1 Logical Backups to Object Storage

A common approach uses a Kafka Connect sink connector or consumer application to export records to object storage such as S3-compatible storage, Azure Blob, or Google Cloud Storage.

Backups should store data alongside source coordinates:

```json
{
  "sourceCluster": "kafka-primary",
  "topic": "orders",
  "partition": 2,
  "offset": 845120,
  "timestamp": 1784000000000,
  "key": "order-42",
  "headers": {
    "event-type": "OrderPaid",
    "schema-version": "3"
  },
  "schemaId": 128,
  "value": {
    "orderId": "order-42",
    "status": "PAID"
  }
}
```

This is an illustrative envelope. Actual formats may be Avro, Protobuf, JSON, or binary; store schema references and metadata sufficient for decoding.

Key fields:

- Source cluster and topic.
- Partition and source offset.
- Record timestamp.
- Key, value, and headers.
- Schema ID/version or required schema content.
- Export timestamp and backup generation ID.
- Checksums/manifests to verify objects.

Offsets on the target Kafka cluster upon restore will be new offsets. Storing source coordinates enables auditing, deduplication, and tracing where restored records originated.

### 5.2 Backups Must Retain Multiple Versions

If object storage keeps only the latest file or shares deletion credentials with Kafka admins, a deletion mistake can destroy backups too.

Apply:

- Object versioning or generation-based snapshots.
- Retention independent of Kafka topics.
- Object lock/immutability when deletion protection is required.
- Backup credentials scoped strictly to necessary read/write permissions; delete permissions belong to another team.
- A separate cloud account or project for backups.
- Data encryption and independent key management.
- Replication of the backup store to another failure domain if needed.
- Verification of checksums and manifests after every backup run.

### 5.3 Raw Event Backups vs. Current State Backups

Two backup styles serve different goals:

| Style | Content | What Can Be Recovered? |
|---|---|---|
| Event archive | Events over time with source offsets and metadata | Replay history within the archive window |
| State snapshot | Latest state of each key at a point in time | Fast restoration of current state |
| Cluster DR mirror | Live topic copies on another cluster | Service failover within a specific lag/RPO |

For event sourcing or auditing, archive full event history before compaction/retention removes data.

For compacted topics acting as changelogs/state stores, a latest-state snapshot may suffice to rebuild current state, yet cannot recover every historical key version. If recovering pre-tombstone values or a historical point-in-time state is needed, you need an event archive or time-indexed backup snapshots.

### 5.4 Tiered Storage Is Not Automatically a Backup

Kafka tiered storage can offload old segments to remote storage to extend retention and lower local disk costs. However, data remains governed by topic/cluster lifecycles:

- Topic retention still determines total retention duration.
- Local retention and remote retention play distinct roles.
- Deleting a topic or changing remote storage configs can affect remote data per configuration.
- Cluster metadata and access permissions are still needed to read data back.

Tiered storage aids long-term retention and reading old segments, but does not replace independent, immutable backups with dedicated restore procedures.

### 5.5 Filesystem Snapshots Require Consistency

Copying `log.dirs` directories directly from running brokers should not be treated as a safe Kafka backup method. Kafka manages log segments, indexes, checkpoints, metadata, and cluster state; inconsistent snapshots across brokers or disks may be unrecoverable.

If using storage snapshots or infrastructure-level backup tools:

- Use a Kafka-supported procedure from the vendor.
- Define how to quiesce/stop brokers and guarantee snapshot consistency.
- Record cluster ID, node identities, broker mappings, and storage configs.
- Maintain a workflow to restore into an isolated environment for verification.
- Never format or overwrite original storage before verifying the backup.

## 6. Backing Up Both Data and Metadata

A backup containing only record files is insufficient to restore a production Kafka system. Identify accompanying components.

| Component | What to Store? | Why It Matters |
|---|---|---|
| Topics | Name, partition count, RF, cleanup policy, retention, configs | Recreate exact structure and semantics |
| Records | Key, value, headers, timestamp, source partition/offset | Restore data |
| Schema Registry | Schemas, subjects, versions, compatibility settings, schema ID mappings | Deserialize and verify compatibility |
| ACLs | Principals, resources, operations, hosts/patterns | Restore access permissions |
| Consumer groups | Group IDs, checkpoint/offset mappings, and resume policies | Resume processing in a controlled way |
| Kafka Connect | Connector configs, plugins/versions, source/sink offsets, and secret references | Restore integration pipelines |
| Kafka Streams | `application.id`, input/output topics, changelog/repartition topics, state rebuild procedures | Rebuild stream processing state |
| Brokers/cluster | Cluster ID, node ID mappings, listeners, racks, storage, and config-as-code | Initialize/recover environment |
| Security | TLS/SASL configs, certificates, key references, secret manager policies | Allow applications to connect securely |

Do not blindly export and restore internal topics like `__consumer_offsets`, `__transaction_state`, or Connect/Streams internal topics as though they were business topics. Use APIs, tools, and restore procedures appropriate for each metadata type. Consumer group offsets and transaction state require specialized handling; they cannot simply be produced like business records.

Keeping cluster configuration as code (Git/IaC) enables reproducible recreation of topics, ACLs, connectors, and broker configs. Secrets must not be stored in plaintext inside backup manifests; store references to secret managers and re-provisioning workflows instead.

## 7. Recovering Deleted or Corrupted Data

### 7.1 Initial Response Principles

When deleted or corrupted data is discovered:

1. Classify the operation: tombstone, retention, topic deletion, or erroneous producer writes.
2. Record the detection timestamp and potentially impacted time window.
3. Preserve backups, archives, audit logs, and related metadata.
4. Stop further propagation per runbook: halt faulty writers, isolate credentials, or pause replication flows if necessary and impact is understood.
5. Never delete/overwrite the target cluster or backups during investigation.
6. Choose a recovery point before the incident began.

If you stop only replication while the faulty producer keeps writing, the source continues corrupting data. If replication continues while the source emits bad data, the target receives more bad data. Address both the error source and the propagation path.

### 7.2 Recovering Keys Deleted by Tombstones

Suppose a compacted topic has:

```text
offset 100: account-9 -> {"balance": 500}
offset 200: account-9 -> {"balance": 700}
offset 300: account-9 -> null
```

Once a tombstone removes old values from the log, you cannot seek back to offset 100 to re-read if compaction already purged that record's segment. You must:

- Locate an event archive or snapshot prior to offset 300.
- Restore old values from backup into a separate recovery topic.
- Verify business state against databases/sources of truth.
- If the live topic must be updated, emit a recovery event with an explicit event ID and reason per business workflow.

Never remove a tombstone from a compacted topic by manually editing log segments. Restore state using a new record with a valid key and value, or rebuild the topic from backup.

### 7.3 Recovering Data Expired by Retention

If `retention.ms` or `retention.bytes` deleted segments:

- Check object archives/tiered storage and lifecycle policies.
- Check whether backups hold the needed offset/time range.
- Identify the missing data range per partition.
- Import data into a new topic or isolated recovery environment.
- Verify timestamps, keys, headers, schemas, and source coordinates.

Without backups or an upstream source still retaining the data, Kafka cannot recreate records deleted by retention. Old consumer group offsets will not bring data back either.

### 7.4 Recovering a Deleted Topic

General procedure:

1. Create a new recovery topic with the right partition count and configs from the manifest.
2. Read the backup in source partition/offset order.
3. Produce records into the recovery topic; brokers will assign new offsets.
4. Verify record counts, checksums, schemas, and business invariants.
5. Restore ACLs, connector configs, and consumer configs.
6. Pick a new consumer group or calculate appropriate resume offsets.
7. Switch applications to the recovery topic once verified.

Use a temporary name like `orders.restore-2026-11-20` during validation to avoid overwriting live topics or causing split-brain. Switch application names/routes only after restoration is approved.

### 7.5 Recovering Bad Data Written by Producers

If producers wrote a batch of bad events:

- Stop or fix the faulty producer.
- Identify the first impacted offset/time range.
- Select a point-in-time backup prior to the bad events.
- Restore to an isolated topic/cluster.
- Replay valid events from the source of truth if available.
- Use event IDs/idempotency keys to avoid duplicate side effects.
- Reconcile with databases and downstream systems.

Do not simply delete bad records with tombstones if the topic requires audit/event history. In event-sourced systems, the proper fix may be emitting corrective events or rebuilding projections per business rules.

## 8. Recovering Applications and Consumer Offsets

### 8.1 Offsets on the DR Cluster

In MM2, source offsets and remote offsets differ because records are re-produced on the target. `offset-syncs`/`checkpoints` map corresponding positions. However, checkpoints can lag behind the latest commits on source.

During failover:

- Stop consumers on primary if controllable.
- Identify the latest checkpoint per group/topic/partition.
- Use MM2 offset translation or appropriate tooling to pick read positions on remote topics.
- Assess records that may be reprocessed or remain unreplicated.
- Use idempotent consumers to handle duplicates safely.

Never copy committed offsets verbatim to remote topics because offset spaces differ.

### 8.2 Offsets When Restoring from Backup Archives

When importing backups into a new topic, Kafka assigns new offsets. Two operational approaches:

- **Replay from the beginning:** create a new consumer group and read all restored data, suitable for rebuilding state or projections.
- **Resume from a business milestone:** use source coordinates, timestamps, event IDs, or manifests to find corresponding positions in the new topic, then configure new offsets.

Never use source offsets directly as target offsets. If backups preserve source partitions/offsets, you can build a mapping after import or store source coordinates inside record envelopes.

### 8.3 Exactly-Once Does Not Replace Backups

Kafka transactions and idempotent producers control duplicates and consistency within supported protocol boundaries. They do not protect against:

- Producers sending semantically wrong business events.
- Users deleting topics or data.
- Retention/compaction purging history.
- Simultaneous loss of cluster and metadata.
- Backups being overwritten or deleted.

Exactly-once is a delivery/processing semantics within a specific workflow; backup is the independent capability to restore data.

## 9. Failover Procedure to a Standby Cluster

### Step 1 — Confirm the Incident and RPO

- Determine whether primary is totally lost or temporarily disconnected.
- Check MM2 flows and the latest replication lag.
- Check `record-age`/`replication-latency` per topic-partition.
- Determine actual RPO and data potentially missing on secondary.

### Step 2 — Fence the Old Source

- Stop producers from continuing to write to old primary if it might still be alive.
- Revoke or disable write paths/credentials per procedure.
- Prevent both clusters from accepting writes for the same business stream outside active-active design.
- Record the cutover timestamp and which cluster is designated the new source of truth.

### Step 3 — Inspect Secondary

- Have remote topics been created with all required partitions?
- Is replication lag within RPO?
- Do topic configs, cleanup policies, and retention match DR policy?
- Are ACLs, schemas, connectors, and network/security ready?
- Are consumer group checkpoints/translated offsets fresh enough?

### Step 4 — Switch Applications

- Update bootstrap servers and remote topic names.
- Select verified consumer groups and resume offsets.
- Start consumers first or in business dependency order.
- Enable producers after confirming only one site accepts writes.
- Monitor duplicates, lag, throughput, and downstream consistency.

### Step 5 — Verify Operations

- Send/read controlled test events.
- Verify ordering per key/partition.
- Check databases and downstream side effects.
- Monitor consumer lag and replication metrics.
- Record actual RPO/RTO against targets.

## 10. Failback and Avoiding Split-Brain

Failback returns the system to the original cluster after that cluster recovers. Never merely point bootstrap servers back to old primary.

During failover, secondary may have received new data. Old primary may lack those records or contain a diverging branch of history. Explicitly decide:

1. Which cluster is the authoritative data source post-failover.
2. How new records on secondary are replicated/reconciled back to old primary.
3. Whether old primary must be rebuilt from secondary.
4. How to avoid replication loops and duplicate events in active-active.
5. When producers/consumers are allowed to switch back.

For active-passive, a common procedure pauses writes on secondary during a cutover window, replicates/reconciles data generated during DR, verifies offsets/records, and then switches applications. For active-active, replication policies, origin metadata, conflict resolution, and idempotency must be pre-designed; enabling bidirectional flows alone cannot solve it.

## 11. Recommended Layered Data Protection Architecture

Critical systems usually require all three layers:

```mermaid
flowchart TB
    APP[Applications] --> A[Primary Kafka cluster]
    A -->|Intra-cluster RF/ISR| A
    A -->|Geo-replication MM2| B[Secondary Kafka cluster]
    A -->|Archive/export| O[Independent object storage]
    B -->|DR failover| DR[Standby applications]
    O -->|Point-in-time restore| R[Isolated recovery cluster/topic]
```

Each layer has a distinct purpose:

- RF/ISR tolerates broker failures inside primary.
- MM2 shifts workloads to secondary if primary is lost.
- Object storage backups keep independent history to recover deleted/corrupted data.
- A recovery cluster validates restored data before returning to production.

Never store backups in the same cluster, under the same delete credentials, or within the same retention lifecycle as the protected data.

## 12. Defining RPO and RTO

### 12.1 RPO

RPO (Recovery Point Objective) is the maximum acceptable data loss during an incident.

With geo-replication, RPO depends on replication lag at failure time. With scheduled backups, RPO depends on the interval between backups and backup completion times.

Example:

- Target MM2 replication latency under 5 seconds.
- Backup archive completes every 15 minutes.
- An incident strikes between two backup runs.

Cluster failover RPO can be smaller than backup-restore RPO, yet you must measure actual lag rather than substituting interval configs for observed metrics.

### 12.2 RTO

RTO (Recovery Time Objective) is the maximum allowed duration to restore service to an agreed operational level.

RTO can include:

\[
T_{RTO}=T_{detect}+T_{decision}+T_{fence}+T_{promote}+T_{application}
\]

If restoring from object storage is needed, add time to create topics, import records, verify, and switch applications. Restoring hundreds of GBs/TBs can take much longer than switching to an already-replicated standby cluster.

### 12.3 Recovery Targets to Test

| Scenario | RPO to Measure | RTO to Measure |
|---|---|---|
| Single broker failure | ACKed data loss per RF/ISR policy | Leader election and replica catch-up time |
| Primary cluster outage | Latest MM2 replication lag | Fencing and application cutover time |
| Accidental key deletion | Backup point prior to tombstone/compaction | State restore and reconciliation time |
| Topic deletion | Latest data + metadata backup | Topic creation, import, and rerouting time |
| Producer writes bad data | Point-in-time before bad events | Scoping and rebuild time |

## 13. Testing Backups and Recovery

A backup is trustworthy only after a successful restore in a test environment.

### 13.1 Periodic Testing

1. Create a sample topic with keys, values, headers, timestamps, and schemas.
2. Write a set of records carrying source coordinates.
3. Run geo-replication and measure replication lag.
4. Export the same data to object storage.
5. Send tombstones or simulate retention/deletion in a test environment.
6. Restore data from backup into a new topic.
7. Verify checksums, record counts, key states, and schemas.
8. Start a new consumer group and verify side effects/idempotency.
9. Execute failover/failback per runbook.
10. Record actual timings and update RPO/RTO.

### 13.2 Integrity Verification

Verify:

- Record counts by topic/partition and time window.
- Source offset ranges and known gaps.
- File/partition or manifest checksums.
- Schema IDs/versions and deserialization capability.
- Key distribution and compacted topic state.
- ACLs and access permissions post-restore.
- Consumer offset mappings and reprocessed record counts.
- Business invariants, such as total amount or order counts.

Matching record counts alone are insufficient to prove identical data. Use checksums or business checks over a sufficiently large sample.

## 14. Common Design Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Treating RF=3 as backup | Accidental deletions or bad data exist on all replicas | Add independent backups and restore tests |
| Treating MM2 as immutable backup | Logical errors/tombstones replicate to target | Maintain versioned/immutable object archives |
| Ignoring replication lag | Actual RPO exceeds target | Monitor per-partition `record-age` and replication latency |
| Assuming primary offset equals secondary offset | Consumers resume at wrong positions | Use MM2 checkpoints/offset translation |
| Ignoring `sync.topic.configs.enabled` | Target may inherit source retention/compaction | Review config filters and DR retention |
| Enabling bidirectional flows without conflict policies | Loops, duplicates, or state overwrites | Design namespaces/origins and conflict resolution |
| Sharing backup delete credentials | Admin errors can delete backups too | Separate IAM, accounts, and delete permissions |
| Backing up compacted topics with current state only | Cannot recover old versions | Archive events before compaction |
| Treating tiered storage as backup | Topic lifecycle can still remove remote data | Add independent backups |
| Copying `log.dirs` arbitrarily on running brokers | Inconsistent snapshots | Use supported snapshot tools and test restores |
| Restoring directly over production topics | Causes split-brain or duplicates | Restore into isolated topics/clusters first |
| Never testing failback | Primary and secondary diverge after DR | Maintain reconciliation runbooks and rehearsals |

## 15. Production Checklist

- Appropriate RF/ISR exists to tolerate broker failures in each cluster.
- Geo-replication exists to a cluster in another failure domain.
- MM2 flows, topic filters, group filters, and ACL/config sync managed as code.
- Replication latency and checkpoint latency have dashboards/alerts.
- Offset translation tested with real consumer groups.
- Target retention/compaction reviewed so inappropriate policies are not accidentally inherited.
- Independent backups reside outside the cluster with proper versioning/immutability.
- Backups preserve keys, values, headers, timestamps, schemas, and source coordinates.
- Metadata such as topic configs, ACLs, schemas, connectors, and secret references backed up separately.
- Backup retention exceeds maximum recovery window.
- Procedures exist to restore into an isolated environment.
- Verification covers checksums, record counts, and business invariants.
- Runbooks exist for failover, source fencing, cutover, and failback.
- RPO/RTO measured via drills, not merely written in documentation.
- Explicit owner designated to decide the authoritative data source post-DR.

## Conclusion

Replication keeps services running when brokers or clusters fail. Backups keep an independent copy of data to revert to a state prior to deletions or bad writes. Recovery connects both by identifying the right milestone, restoring metadata, verifying integrity, and safely bringing applications back online.

In Kafka, RF/ISR does not protect against logical deletions. Geo-replication with MirrorMaker 2 can copy topics, configs, ACLs, and offset checkpoints, yet still incurs replication lag and may inherit retention/compaction from the source. Tombstones, retention, and topic deletion carry distinct semantics; to recover history purged by compaction or retention, independent backups/archives are required.

Production designs should combine intra-cluster replication, geo-replication, immutable backups, and restore drills. Only after testing failover, failback, and recovery of deleted data can an organization know its real RPO/RTO and trust its DR plan.

## References

- Apache Kafka 4.2 — Geo-Replication (MirrorMaker 2): https://kafka.apache.org/42/operations/geo-replication-cross-cluster-data-mirroring/
- Apache Kafka 4.2 — MirrorMaker Configs: https://kafka.apache.org/42/configuration/mirrormaker-configs/
- Apache Kafka 4.2 — Design: Replication and Log Compaction: https://kafka.apache.org/42/design/design/
- Apache Kafka 4.2 — Topic Configs: https://kafka.apache.org/42/configuration/topic-configs/
- Apache Kafka 4.2 — Basic Kafka Operations: https://kafka.apache.org/42/operations/basic-kafka-operations/
- Apache Kafka 4.2 — Monitoring: https://kafka.apache.org/42/operations/monitoring/
