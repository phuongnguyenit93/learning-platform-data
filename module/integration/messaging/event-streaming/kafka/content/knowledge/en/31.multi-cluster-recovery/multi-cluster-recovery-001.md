# Distinguishing Intra-Cluster Replication from Cross-Cluster Replication

Kafka has two replication mechanisms with different scopes and goals:

- **Replication within a cluster:** replicates partitions from a leader to follower brokers in the same cluster to tolerate broker failures.
- **Replication between clusters:** transfers records from a source cluster to an independent target cluster, typically for disaster recovery (DR), regional distribution, migration, or analytics.

A replication factor of 3 does not mean data has been replicated to three independent data centers. Having two clusters also does not automatically guarantee zero-data-loss failover or that consumers will resume from the exact right position. You need to understand the replication protocol, offset mapping, replication lag, metadata, and the application switchover procedure.

## 1. Two Replication Scopes

~~~mermaid
flowchart TB
    subgraph One["A single Kafka cluster"]
        P["Producer"] --> L["Partition leader"]
        L --> F1["Follower broker A"]
        L --> F2["Follower broker B"]
        C["Consumer"] --> L
    end
    subgraph Two["Two independent Kafka clusters"]
        S["Source cluster"] -->|MirrorMaker 2| T["Target cluster"]
    end
~~~

Within the same cluster, brokers coordinate using the Kafka replication protocol and cluster metadata. Producers send records to the leader; followers fetch the log from the leader; ISR and high watermark determine what data is considered replicated/committed under the protocol.

Between two clusters, replication is typically an application or connector that reads data from the source and produces it to the target. The two clusters have separate metadata, controller quorums, broker ID spaces, consumer group states, and operational lifecycles. Cross-cluster replication is typically asynchronous, so the target can lag behind the source.

## 2. How Does Intra-Cluster Replication Work?

A topic has multiple partitions. Each partition has one leader and zero or more follower replicas. All produce requests for a partition go to the leader; followers fetch data from the leader.

For example, topic `orders` with replication factor 3:

~~~text
orders-0:
  Leader   : broker-1
  Follower : broker-2
  Follower : broker-3
  ISR      : broker-1, broker-2, broker-3
~~~

Replication factor (RF) is the configured number of replicas for each partition, including the leader. RF=3 means each partition has one leader and two followers, typically distributed across three different brokers.

### 2.1. Leader, Follower, and ISR

- **Leader:** receives produce requests and serves client requests for the partition.
- **Follower:** fetches data from the leader to maintain a copy of the log.
- **ISR (In-Sync Replicas):** the set of replicas keeping up with the leader according to Kafka's criteria.
- **High watermark (HW):** the offset boundary Kafka uses to determine which replicated records are eligible to be read by consumers.
- **Leader epoch:** helps track leadership history and handle log divergence when the leader changes.

Followers do not necessarily receive records at the exact same time as the leader. A small replication delay is normal. If a follower falls too far behind or loses connectivity, it can be removed from the ISR.

### 2.2. Producer Acknowledgement and min.insync.replicas

The producer property `acks` determines the acknowledgement level:

| Value | Meaning |
|---|---|
| acks=0 | The producer does not wait for broker acknowledgement |
| acks=1 | The leader acknowledges after appending to its local log |
| acks=all | The leader waits for the ISR acknowledgement condition under the replication protocol |

`acks=all` is commonly combined with the broker/topic config `min.insync.replicas`.

~~~properties
acks=all
enable.idempotence=true
min.insync.replicas=2
replication.factor=3
~~~

With RF=3 and min ISR=2, a producer using `acks=all` succeeds in writing only when the ISR count meets the minimum. If the ISR drops to 1, produce requests may be rejected rather than accepting a write with fewer replicas than the policy requires.

`acks=all` does not mean every record has been fsynced on every disk. Kafka leverages the page cache and background flushing; replication protects against certain types of broker failures but does not replace backups.

### 2.3. Broker Failure and Leader Election

When a leader broker stops operating, the controller selects an eligible replica from the ISR as the new leader. Client metadata is updated and producers/consumers can retry or refresh metadata.

If the partition still has a healthy ISR, downtime is usually shorter and the risk of data loss is lower. If the ISR has shrunk, the cluster might have no eligible replica to continue serving under the safety policy.

The unclean leader election configuration controls whether a replica outside the ISR is allowed to become leader when no ISR is available. Allowing unclean election can restore availability, but risks losing records that were acknowledged by the old leader and not present on the new replica.

### 2.4. Rack Awareness and Failure Domains

For RF=3 to provide meaningful fault tolerance, replicas must be distributed across different brokers and failure domains. If all three replicas reside on the same host, a single host failure can take down all three.

Use rack awareness so Kafka knows which rack/AZ each broker belongs to. However, rack awareness within a single cluster does not automatically turn that cluster into multi-region DR. If the entire cluster shares a network, storage control plane, or region, a region-level outage can affect all replicas.

## 3. Why Internal Replication Does Not Replace DR

Intra-cluster replication primarily protects against broker failures or certain local infrastructure failures. Replicas share cluster metadata and reflect topic write/delete operations alike.

Some incidents that intra-cluster replication cannot resolve:

- An entire region or data center loses service capability.
- An operator accidentally deletes a topic or applies wrong retention; the change is reflected on the replicas.
- A producer emits invalid data; followers still replicate those records.
- Credentials are compromised and an attacker writes/deletes data via valid APIs.
- Cluster-wide metadata/configuration errors.
- A shared storage/control plane or network suffers a widespread outage.

Backups, immutable archives, and cross-cluster replication address different failure modes. Replication to a second cluster creates a copy that is more independent in terms of infrastructure, but if deletions or bad data are replicated immediately, the target can receive those changes too. Therefore, backups or archives with appropriate retention/immutability are still needed.

## 4. What Is Cross-Cluster Replication?

Cross-cluster replication transfers records from one Kafka cluster to another Kafka cluster. The target cluster has independent brokers, controller quorum, topic metadata, and consumer groups.

Common goals:

| Goal | Description |
|---|---|
| Disaster recovery | Maintain a standby cluster in another region/datacenter |
| Regional data distribution | Provide events closer to applications across multiple regions |
| Migration | Move workloads from an old cluster to a new cluster |
| Analytics | Replicate data to a cluster dedicated to analytics |
| Consolidation/fan-out | Collect or distribute topics across multiple environments |

Cross-cluster replication is typically asynchronous. The source may have already received records while the target is still replicating. This gap is replication lag and determines RPO in a failover scenario.

## 5. Apache Kafka MirrorMaker 2

MirrorMaker 2 (MM2) is a Kafka Connect-based suite of connectors for replicating topics between Kafka clusters. MM2 consists of three main connectors:

- **MirrorSourceConnector:** reads records from the source cluster and writes them to remote topics in the target cluster; can also sync topic configs depending on configuration/version.
- **MirrorCheckpointConnector:** emits checkpoints mapping consumer group offsets from source to target.
- **MirrorHeartbeatConnector:** emits heartbeats to monitor connectivity and replication status between clusters.

~~~mermaid
flowchart LR
    subgraph S["Source cluster"]
        ST["orders / payments"]
        SO["Consumer group offsets"]
    end
    subgraph M["MirrorMaker 2 / Kafka Connect"]
        MS["MirrorSourceConnector"]
        MC["MirrorCheckpointConnector"]
        MH["MirrorHeartbeatConnector"]
    end
    subgraph T["Target cluster"]
        RT["primary.orders / primary.payments"]
        CP["Checkpoint topics"]
        HB["Heartbeat topic"]
    end
    ST --> MS --> RT
    SO --> MC --> CP
    MH --> HB
~~~

MM2 does not create a byte-for-byte copy of an entire Kafka cluster. It replicates records through the client protocol and creates the required topics/checkpoints. Separate planning is required for schemas, ACLs, quotas, Connect configs, secrets, transactions, and dependent systems.

### 5.1. Remote Topic Naming

By default, MM2 uses a replication policy with a cluster alias prefix. For example, if the source cluster alias is `primary`, the source topic `orders` may appear in the target under the name:

~~~text
primary.orders
~~~

The prefix helps identify which cluster a topic comes from and supports loop prevention when bidirectional replication is configured. It also means failover applications must know the target topic name; you cannot assume the target topic name is identical to the source.

You can change the replication policy, but using identity naming or omitting the prefix requires clearly understanding how to prevent loops. Do not change the replication policy arbitrarily on active-active clusters.

### 5.2. Illustrative MM2 Configuration

Example configuration file for one-way `primary` to `dr`:

~~~properties
clusters=primary,dr

primary.bootstrap.servers=primary-1.example.net:9092,primary-2.example.net:9092
dr.bootstrap.servers=dr-1.example.net:9092,dr-2.example.net:9092

primary->dr.enabled=true
primary->dr.topics=orders, payments, inventory
primary->dr.groups=orders-processor, payments-processor

primary->dr.emit.heartbeats.enabled=true
primary->dr.emit.checkpoints.enabled=true
primary->dr.sync.group.offsets.enabled=true

replication.factor=3
tasks.max=4
~~~

This is an illustrative configuration example. Syntax, defaults, and config/ACL sync capabilities vary by Kafka release and MM2 deployment mode; check the documentation for the exact version. Topic/group filters can use regex, so test patterns to avoid replicating unintended topics or missing topics.

MM2 can be run using the MirrorMaker 2 script in the Kafka distribution or by deploying the connectors in a Kafka Connect cluster. With Connect distributed mode, you must separately manage worker configs, internal topics, connector lifecycle, and security.

### 5.3. MM2 Internal Topics

MM2 creates several topics to store replication state:

- Heartbeat topics are used to observe the replication path and cluster status.
- Checkpoint topics store consumer group offset mappings.
- Offset-sync topics store the information needed to translate source offsets to target offsets.
- Connect internal topics store connector configs, offsets, and status when MM2 runs on Connect distributed workers.

These topics require appropriate replication factor, retention, ACLs, and monitoring. Do not delete them simply because their names look technical; losing checkpoint/offset-sync topics can make resumption or failover difficult.

## 6. Offsets in Two Clusters Are Not the Same

An offset is a position within a specific partition of a cluster. When MM2 writes records to the target, the target may assign different offsets than the source because:

- Records are replicated asynchronously.
- The target already had records or the topic was created earlier.
- Filtering or policies alter the set of replicated records.
- Compaction/retention differs.
- Replication was started from a specific offset rather than from the beginning.

Example:

~~~text
Source orders-0:
  event A -> offset 100
  event B -> offset 101
  event C -> offset 102

Target primary.orders-0:
  event A -> offset 45
  event B -> offset 46
  event C -> offset 47
~~~

Do not take offset 102 from the source and seek the target consumer to offset 102. That offset does not represent the same position on the target.

### 6.1. Checkpoints and Offset Translation

MM2 uses offset-sync and checkpoint topics to map consumer group positions between source and target. A checkpoint indicates how far a consumer group has processed on the source and the corresponding offset on the remote topic.

Offset translation is an approximation based on observed sync points, not a simple arithmetic transformation. During failover, use MM2's checkpoint/translation or a tested procedure to determine the starting position on the target.

Do not copy raw offset values from the source's consumer offsets topic to the target. Consumer group state and membership are independent per cluster.

### 6.2. Consumer Group Offset Sync

MM2 can sync consumer group offsets to the target when configured. Updating offsets typically depends on the group's state on the target; a group with active consumers may not be overwritten to avoid disrupting running consumers.

DR procedures typically keep consumers on the target inactive until failover. When activation is needed, verify the latest checkpoint, offset sync status, and replication lag before starting consumers.

If no suitable checkpoint exists, explicitly choose a recovery approach: read from `earliest`, `latest`, a translated offset, or replay by business key/idempotency. Do not use `auto.offset.reset` as an implicit DR strategy.

## 7. Replication Lag and RPO

Replication lag is the gap between data committed on the source and data available to read on the target. It can be measured by:

- Record delay time from source to target.
- Offset lag per partition.
- Number of unreplicated records/bytes.
- Heartbeat and checkpoint latency.
- Time from source produce to target consume.

~~~mermaid
flowchart LR
    A["Source committed offset 500"] --> B["MM2 is replicating"]
    B --> C["Target replicated offset 470"]
    C --> D["Lag of about 30 records"]
~~~

For example, the source has records up to offset 500, but the target only has corresponding data up to offset 470. If the source fails abruptly, newer records may not yet exist on the target.

**RPO (Recovery Point Objective)** is the maximum amount of data an organization accepts losing during recovery. With asynchronous replication, RPO depends on replication lag at the time of the incident. You cannot claim RPO=0 just because MM2 is running.

**RTO (Recovery Time Objective)** is the target time to restore service operation. RTO depends on detecting the incident, verifying the target is sufficiently up to date, switching bootstrap endpoints/configs, activating consumers, handling duplicates, and verifying downstream systems.

Define RPO/RTO per workload and measure them with DR drills, not solely from connector configuration.

## 8. Keeping Source and Target Topics and Configurations Compatible

MM2 can replicate records, but does not automatically synchronize all metadata and the application ecosystem.

| Component | How does MM2 handle it? | What needs to be prepared |
|---|---|---|
| Record/key/value/header | Replicated according to connector and policy | Check serialization, ordering, and filtering |
| Partition | Remote topic typically needs a matching partition count | Create/verify partition count and mapping |
| Topic config | Can sync some configs if enabled and supported by version | Check cleanup, retention, min ISR, max message size |
| Consumer group offsets | Supported by checkpoint/offset sync | Test offset translation and inactive group handling |
| ACL | Sync feature available depending on version/config | Review principals, authorizer, and target permissions |
| Schema Registry | Does not automatically sync external schema registry | Replicate/export schemas and check subject naming |
| Kafka Connect config | Does not automatically replicate connector deployments | Deploy worker/connector configs separately |
| Quotas and user credentials | Not synced by default | Provision IAM/SASL/TLS/quotas at the target |
| Transactions | Does not recreate a cross-cluster transaction | Design idempotency and recovery semantics |
| KRaft metadata | Does not replicate controller metadata log | Manage clusters as independent systems |

The target needs sufficient topics, partitions, and capacity. Do not rely on auto topic creation because it can create topics with unsuitable partition counts or configs.

### 8.1. Schema Registry and Serialization

If events use Avro, Protobuf, or JSON Schema, records in Kafka may contain a schema ID. Replicating bytes to the target does not guarantee the schema ID on the target points to the same schema.

You need schema replication/export/import or an appropriate registry strategy, and must verify the subject naming strategy and compatibility policy. If target consumers cannot resolve the schema ID, replicated records still cannot be deserialized.

### 8.2. Security and Identity

Certificates, SASL credentials, ACL principals, and trust chains from the source do not automatically exist on the target. You need to prepare:

- TLS listeners and truststores/keystores.
- SASL mechanisms and credentials.
- Principal mapping.
- ACLs for MM2 workers and DR applications.
- Network/firewall rules between Connect workers and both clusters.
- Secret management and rotation.

Do not use source credentials on the target by default. The DR environment needs separately managed identities and access permissions.

## 9. Ordering, Duplicates, and Processing Semantics

Within a cluster, Kafka preserves record order per partition. Cross-cluster replication can preserve record order within each source partition if topic/partition mapping is appropriate and the connector handles it properly; there is no total order across partitions.

To preserve ordering during failover:

- Maintain compatible partition counts and mapping.
- Use the same key/partitioning contract.
- Do not run two active consumers simultaneously processing the same logical workload without coordination.
- Test behavior when replication reconnects and retries.

MM2 or replication connectors may retry after network errors. Consumers must be idempotent because failover/replay can produce duplicates at the business processing level. Use event IDs, idempotency keys, unique constraints, or an appropriate deduplication store.

Do not assume cross-cluster replication preserves the exactly-once semantics of source transactions. Transaction boundaries and producer sequences do not form a single transaction across two clusters. If the application requires atomic business effects, you must design outbox/inbox patterns, idempotent sinks, or transactions in the destination system.

## 10. Active-Passive and Active-Active

### 10.1. Active-Passive DR

This is a simpler model and usually easier to control:

- The source cluster receives production traffic.
- The target cluster receives copies and is continuously monitored.
- Consumers on the target are normally stopped or do not process business outputs.
- When the source suffers a disaster, promote the target according to the runbook.

The advantage is avoiding two clusters processing the same logical stream concurrently. The disadvantage is that the target can lag and requires time for application switchover.

### 10.2. Active-Active

Both clusters receive traffic and can replicate topics to each other. This model fits applications that need to serve locally across multiple regions, but is much more complex.

You must solve:

- Conflict resolution when two regions write to the same entity/key.
- Duplicates and loop prevention.
- Global ordering or per-entity ordering.
- Idempotency and per-region ownership.
- Replication lag and partition mapping.
- Split-brain when a network partition makes both sides think the other is dead.

MM2's default replication policy uses a cluster alias prefix to identify remote topics and help prevent replication loops. Do not replace it with an identity policy unless you have an explicit loop prevention design.

Active-active requires business rules such as single-writer per key, region ownership, version/vector metadata, or conflict resolution at the application layer. Kafka does not automatically resolve conflicts between two events for the same aggregate.

## 11. Migration Between Two Clusters

Cross-cluster replication is also useful when migrating clusters without prolonged system downtime.

A migration procedure may include:

1. Prepare the target cluster, topics, partitions, retention, ACLs, and schemas.
2. Start MM2 source-to-target and verify records/headers.
3. Wait for the target to catch up, monitoring lag per partition.
4. Choose a cutover point; control producer writes to prevent both clusters from receiving the same stream uncoordinated.
5. Switch producer bootstrap servers to the target.
6. Switch consumers after offset translation/checkpoints are verified.
7. Verify business outputs, duplicates, and lag.
8. Keep the source in a read-only/standby state during the defined rollback window.
9. Terminate replication after confirming no dependencies remain.

Do not just change bootstrap servers for consumers. Consumer groups on the target are separate groups; you must determine the starting offset and appropriate commit state.

## 12. Runbook for Failing Over to the DR Cluster

A safe failover requires a coordinator and clear criteria. Active-passive example:

### Phase A: Confirm the source is no longer serving

- Verify the incident genuinely affects the source cluster.
- Check controller/broker health, network, and source recovery feasibility.
- Avoid deciding to failover based solely on a short-lived alert.
- Determine whether producers/source writes can be stopped.

### Phase B: Verify the target is sufficiently up to date

- Check heartbeats and MM2 connector status.
- Check replication lag by topic/partition.
- Identify the latest consumer group checkpoints.
- Compare target end offsets with checkpoints/offset-syncs.
- Record the actual RPO and the potential window of lost records.

### Phase C: Promote the target

- Prevent the source and target from processing the same logical workload concurrently outside the plan.
- Ensure topics, schemas, ACLs, quotas, and secrets on the target are ready.
- Configure applications to use target bootstrap servers and remote topic names.
- Translate consumer group offsets from checkpoints or apply the approved recovery policy.
- Start consumers in dependency order.
- Verify idempotency, duplicates, outputs, and business invariants.

### Phase D: Stabilize the service

- Monitor producer errors/latency.
- Monitor consumer lag and processing throughput.
- Check transactions, outbox/inbox, and downstream databases.
- Verify alerts, dashboards, and backups in the DR region.
- Record the service recovery timestamp to measure RTO.

Do not declare failover complete simply because clients can connect to the target. You must verify that business processing has resumed properly without missing or duplicating transactions outside policy.

## 13. Failback to the Primary Cluster

Failback is not simply changing bootstrap servers back to the old source. While DR was active, the target may have received new records that the source does not have.

The procedure requires:

1. Recover the source cluster as an independent cluster.
2. Determine which cluster is the source of truth after the incident.
3. Set up replication from the DR target back to the source.
4. Check loop prevention and remote topic naming.
5. Sync required topics/configs/schemas/ACLs.
6. Wait for replication lag to drop to an acceptable level.
7. Choose a cutover window and control producer writes.
8. Translate consumer offsets or initialize groups from checkpoints.
9. Switch applications back to the source and verify business processing.
10. Keep the DR cluster as standby or reverse replication according to the new design.

Do not run bidirectional replication ad hoc to "merge" two logs. If both sides received independent writes, resolve conflicts and duplicates at the business layer before failback.

## 14. Monitoring Multi-Cluster Replication

Monitor both connectors and both clusters:

| Group | Signal | Meaning |
|---|---|---|
| Connector health | Task RUNNING/FAILED, restart count | Whether the connector is operating |
| Replication lag | Record/byte lag, record age | How far behind the target is |
| Throughput | Source read and target write rate | Whether it keeps up with ingress |
| Heartbeat | Heartbeat topic and heartbeat latency | Whether the replication path is still open |
| Checkpoint | Checkpoint latency and checkpoint age | Whether offset translation is fresh enough |
| Source cluster | Under-replicated partitions, disk, request latency | Whether the source is healthy |
| Target cluster | Disk, ISR, topic size, produce errors | Whether the target can receive and store records |
| Connect worker | CPU, heap, GC, network, task errors | Whether workers are a bottleneck |
| Consumer | Lag, offset out of range, processing errors | Whether failover can resume at the right position |

JMX metric names and export methods depend on the Kafka/MM2 version. Build dashboards for the deployed release and set alerts according to each workload's RPO/RTO, not only on task status.

A connector in RUNNING state whose target continues lagging steadily may fail to meet RPO. Measure record age/lag and compare against business thresholds.

## 15. Capacity and Network for Cross-Cluster Replication

The target needs sufficient capacity for all replicated records and for DR consumers after failover.

Rough estimate:

~~~text
Required target ingress ≈
  source ingress after compression
  + overhead/traffic of selected topics
~~~

Also account for:

- Number of topics and partitions.
- Replication factor on the target.
- Retention on the target.
- Compression codec and record size.
- Number of clusters/regions and network RTT.
- MM2 worker throughput, task count, and CPU.
- Consumer egress when DR is promoted.
- Catch-up bandwidth after the target lags behind.

If the target is sized only for normal replication without headroom to serve production consumers, failover can shift the bottleneck from the source to the target.

Cross-region replication also incurs network costs and latency. Deciding whether to place workers near the source or target requires evaluating the bidirectional link; benchmark under realistic traffic.

## 16. Securing the Replication Path

MM2 is a Kafka client connecting to both source and target. It needs permissions to read source topics, write target topics, and manage checkpoint/heartbeat topics. Secure both ends:

- TLS/SASL for source and target.
- Least-privilege ACLs for source topics, target topics, and MM2 internal topics.
- Dedicated secrets for Connect workers.
- Network policies allowing only necessary endpoints.
- Auditing connector configs and the REST API.
- Certificate/credential rotation without interrupting replication.
- Volume and backup encryption for workers/target if sensitive data is present.

Do not grant cluster-wide admin permissions to MM2 if it only needs to replicate a specific set of topics and groups. If ACL/config sync is enabled, review exactly which resources are modified on the target.

## 17. Common Errors

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Target lacks expected topic | MM2 filter or connector task error | Check topic patterns, connector status, and permissions |
| Target topic has a prefix | Default replication policy adds cluster alias | Update DR application's bootstrap/topic mapping |
| Target consumer reads at wrong position | Using source offset as target offset | Use checkpoint/offset translation |
| Replication lag grows continuously | Insufficient worker/network/target throughput | Compare source read, target write, CPU, network, and disk |
| Connector RUNNING but target makes no progress | Filter, ACL, or target produce errors | Check task logs and target topic offsets |
| Checkpoints do not update | Group ineligible for sync or checkpoint connector error | Check group activity and checkpoint topic |
| Schema deserialization fails in DR | Schema ID/subject does not exist in target registry | Sync schemas and subject naming |
| ACL deny at target | Source principal/ACL does not exist in target cluster | Provision separate identities and ACLs |
| Bidirectional setup creates duplicate topics or loops | Wrong replication policy/remote topic handling | Use a loop-safe policy and test topology |
| Failover creates duplicates | Replication retry/replay and imprecise consumer offsets | Idempotent processing, deduplication, and checkpoints |
| Failback overwrites data | Both clusters received independent writes | Choose source of truth and resolve conflicts before cutover |
| DR cluster disk full | Inappropriate target retention/RF/capacity | Separate capacity planning and retention policy |

## 18. Lab: Simulating Intra-Cluster and Cross-Cluster Replication

Use two independent test clusters. Never simulate failover by shutting down production brokers.

1. Create a source cluster with at least three brokers; create a topic with RF=3.
2. Stop one broker and observe leader election, ISR, and produce behavior.
3. Restart the broker and observe replica catch-up.
4. Create an independent target cluster with its own cluster ID.
5. Configure MM2 to replicate a test topic from source to target.
6. Produce events with key, header, and timestamp; verify records in the remote topic.
7. Observe the heartbeat, offset-sync, and checkpoint topics.
8. Create a consumer group on the source, commit offsets, and inspect checkpoints on the target.
9. Pause replication in the test environment, produce more records, and measure lag after resuming.
10. Stop the source per the lab scenario; use checkpoints to start the consumer on the target.
11. Check for duplicates, missing events, per-partition ordering, and downstream state.
12. Test failback with reverse replication in a separate lab and document how remote topics/loops are handled.

Results table:

| Scenario | In-cluster ISR | Cross-cluster lag | Consumer offset | Result |
|---|---|---|---|---|
| Stop one broker | | | | |
| Follower catch-up | | | | |
| Normal MM2 operation | | | | |
| Source-target network loss | | | | |
| Replication catch-up | | | | |
| Consumer failover | | | | |
| Failback | | | | |

Measure failure detection time, target catch-up time, actual RPO, and actual RTO. Do not record only connector status.

## 19. Multi-Cluster Design Checklist

- [ ] Distinguished RF/ISR within a single cluster from replication to an independent cluster.
- [ ] Broker replicas distributed across appropriate racks/AZs.
- [ ] Producer `acks` and `min.insync.replicas` match the durability target.
- [ ] DR cluster exists in an independent failure domain.
- [ ] Active-passive or active-active chosen with source of truth explicitly documented.
- [ ] MM2 topic/group filters cover the exact data that needs replication.
- [ ] Remote topic naming and replication policy defined.
- [ ] Offset-sync/checkpoint/heartbeat topics protected and monitored.
- [ ] Offset translation procedure exists for consumer failover.
- [ ] Raw source offsets are not copied directly to the target.
- [ ] Partition count, key mapping, and ordering tested.
- [ ] Schema Registry, ACLs, credentials, quotas, and topic configs prepared separately.
- [ ] Transaction and exactly-once boundaries evaluated at the application level.
- [ ] Idempotency/deduplication implemented for replay and failover.
- [ ] Target has sufficient disk, network, and CPU to receive replication and serve production traffic.
- [ ] RPO/RTO measured via replication lag and DR drills.
- [ ] Runbooks exist for failover, failback, and source-of-truth selection.
- [ ] Independent backups/archives exist to protect against accidental deletion or replicated bad data.
- [ ] Practiced broker loss, region loss, lag, failover, and failback.

Replication within a cluster keeps partitions available when brokers fail via leaders, followers, and ISR. Replication between clusters creates copies in a more independent system and supports DR, migration, or data distribution, typically via MirrorMaker 2. The two mechanisms do not replace each other: intra-cluster replication does not protect against cluster/region-level outages or accidental deletions; cross-cluster replication is asynchronous, so it has lag, target offsets differ from source offsets, and it does not automatically synchronize all metadata or transaction semantics. For reliable DR, you must manage topics/schemas/security, checkpoints and offset translation, measure RPO/RTO, design idempotency, and regularly rehearse failover/failback.
