# Syncing Configurations, Access Permissions, and Limits to Verify

When operating multiple Kafka clusters, copying records is only part of the problem. The target cluster also needs properly configured topics, principals with access permissions, consumer groups with sufficiently accurate offsets to resume processing, and applications that know how to switch to new bootstrap endpoints.

Apache Kafka MirrorMaker 2 (MM2) supports replicating data, topic configurations, a subset of ACLs, and offset checkpoints between clusters. However, MM2 does not merge two clusters into a single cluster and does not copy all metadata, identities, or broker configurations. Sync operations occur asynchronously, with filters and limits per resource type.

This lesson focuses on identifying exactly what gets synced, what must be managed separately, how to configure MM2, and the checks required before failover or migration. The content applies to Kafka systems using topics, partitions, offsets, producers, consumer groups, replication, and KRaft, especially when Java/Spring Kafka, Kafka Connect, or Kafka Streams applications must switch between clusters.

## 1. Distinguishing Intra-Cluster and Cross-Cluster Replication

Kafka has two distinct replication layers:

| Type | Scope | Purpose |
|---|---|---|
| Intra-cluster replication | Between brokers in the same cluster | Maintain partition replicas, tolerate broker failures, and support ISR |
| Cross-cluster replication | Between two or more Kafka clusters | Geo-replication, disaster recovery, migration, aggregation, or fan-out |

A topic's replication factor within a cluster determines the number of partition copies across brokers in that cluster. MirrorMaker 2 reads records from a source cluster and produces records to a target cluster. It does not directly copy log segments or the source cluster's replica protocol.

Because the two clusters have independent brokers, controllers, metadata logs, offsets, and policies, never assume:
- A partition's offset on the source equals the offset of the corresponding partition on the target.
- The source's replication factor automatically becomes the target's replication factor.
- ACLs, users, quotas, and broker configurations are copied in full.
- A successful write on the source means the record already exists on the target.
- Failover can be executed without checking consumer groups and applications.

### 1.1. MirrorMaker 2 Architecture

MirrorMaker 2 is built on Kafka Connect and typically uses three connectors:

- **MirrorSourceConnector:** reads records from the source and writes to the target; emits offset-sync records and can sync topic configs and topic ACLs.
- **MirrorCheckpointConnector:** creates offset-mapping checkpoints and helps migrate consumer groups to the target.
- **MirrorHeartbeatConnector:** emits heartbeats to observe connectivity and latency between clusters.

~~~mermaid
flowchart LR
    subgraph SOURCE["Source Kafka cluster"]
        ST["Topics and partitions"]
        SG["Consumer groups and offsets"]
        SA["Topic ACLs and topic configs"]
    end
    subgraph MM2["MirrorMaker 2 / Kafka Connect"]
        MS["MirrorSourceConnector"]
        MC["MirrorCheckpointConnector"]
        MH["MirrorHeartbeatConnector"]
        OS["Offset-sync mapping"]
    end
    subgraph TARGET["Target Kafka cluster"]
        TT["Remote topics and partitions"]
        TG["Checkpoints / translated offsets"]
        TA["Topic ACLs and topic configs"]
    end
    ST --> MS
    MS --> TT
    MS --> OS
    SG --> MC
    OS --> MC
    MC --> TG
    SA --> MS
    MS --> TA
    MH --> TARGET
    MH --> SOURCE
~~~

Connectors operate per directional replication flow, such as `primary` to `secondary`. If bidirectional replication is needed, both flows must be declared. A one-way flow does not automatically create the reverse flow.

### 1.2. Common Topologies

| Model | Replication Flow | Purpose |
|---|---|---|
| Active/passive | A -> B | B acts as standby cluster, only receiving data |
| Active/active | A -> B and B -> A | Both sites accept data, requiring rules to avoid conflicting writes |
| Aggregation | A -> C, B -> C | Consolidate data from multiple clusters |
| Fan-out | A -> B, A -> C | Distribute data to multiple sites |
| Forwarding | A -> B -> C | Forward across multiple regions |

In an active/passive model, specify clearly when producers and consumers switch to B. In active/active, you must have data ownership rules and conflict handling. MM2 does not merge two events with the same business key into one state.

## 2. What MM2 Syncs and Does Not Sync

This table is the starting point for any migration or disaster recovery plan.

| Component | MM2 Support | What to Verify |
|---|---|---|
| Topic records | Yes | Topic filters, partition counts, replication lag, remote topic names |
| Topic configuration | Yes, subject to property filters | Some configs excluded by default; target policies may differ |
| Topic ACLs | Yes, if using a compatible authorization mechanism | Topic ACLs only; principals and other permissions must be prepared |
| Consumer group checkpoints | Yes | Checkpoints are offset mappings, not absolute offset copies |
| Writing translated offsets to target groups | Can be enabled separately | Disabled by default; written only when the group has no active consumers on target |
| Heartbeats | Yes | Used to evaluate flow connectivity and liveness |
| Broker configuration | Not a general MM2 sync function | Manage via separate IaC/config management |
| KRaft metadata quorum and metadata log | No | Each cluster has an independent quorum and metadata log |
| Users, passwords, SCRAM credentials, keytabs, or OAuth clients | No | Provision identities separately on target |
| ACLs for all resource types | No | Group, Cluster, TransactionalId, and other resources require separate management |
| Quotas and broker-level policies | Not general sync | Sync/verify via separate procedures |
| Schema Registry subjects and compatibility | Outside MM2 core | Replicate/migrate with dedicated schema tooling |
| Kafka Connect connector configs and offsets | Not full Connect deployment | Provision workers, connectors, secrets, and offsets separately |
| Kafka Streams local state | No | Recover from changelogs or rebuild per application runbook |

MM2 operates via Kafka APIs and connectors rather than copying KRaft metadata logs from one cluster to another. With KRaft, each cluster maintains an independent controller quorum and metadata. ACLs are stored in each cluster's metadata; MM2 simply uses APIs to create the ACLs supported by the sync feature.

## 3. Syncing Topics and Partitions

### 3.1. Topic Filters Determine Which Data Is Replicated

MM2 can use topic lists or regular expressions to select topics. A flow typically configures:
- `topics`: topics or regexes permitted for replication.
- `topics.exclude`: exclusion pattern; exclude takes precedence over include.
- `refresh.topics.enabled`: whether to periodically discover new topics and partitions.
- `refresh.topics.interval.seconds`: refresh interval.

By default, MM2 excludes certain internal topics, replica topics, and topics starting with double underscores. Do not remove default filters without understanding their impact on internal topics.

List your application topics, internal topics, test topics, and sensitive data topics. Do not use overly broad patterns just to make sure nothing is missed.

### 3.2. Remote Topic Names

With `DefaultReplicationPolicy`, topics on the target normally have the source cluster alias prepended. Example:

~~~text
Source cluster: primary
Source topic:   orders
Target cluster: secondary
Target topic:   primary.orders
~~~

Prefixed names identify which origin data came from and help prevent two clusters from writing to the same topic-partition in bidirectional replication.

You can change the separator or use a custom `ReplicationPolicy` if custom naming rules are needed. If changing the policy, align it across all related MM2 processes and test loop prevention before enabling bidirectional flows.

### 3.3. Partition Count and Key Mapping

MM2 preserves the partitioning of replicated topics per the replication flow design. Target topics need compatible partitions so data maps properly.

Before failover, check:
- Partition counts on source and remote topics.
- Client key serializers/deserializers.
- Whether custom partitioners share the same logic in both environments.
- Whether consumer groups have concurrency compatible with target partition counts.
- Whether anyone manually increased remote topic partitions.

Increasing partition counts on the target is not a fix for replication lag. If source and target have incompatible partition topologies, fix the design and test before switching applications.

### 3.4. Replication Factor Is Configured Separately

The replication factor of newly created topics on the target is controlled by a dedicated MM2 property, typically `replication.factor`. In Kafka 4.4, the documented default for new remote topics is 2.

Do not assume target topics inherit the source's replication factor. Choose the target replication factor according to the target cluster's broker count, fault domains, availability, and capacity.

For example, a target with three brokers across three availability zones can use replication factor 3 if storage/network capacity and policies allow. A smaller cluster may require a different value. Ensure the target has enough brokers before creating remote topics with a high replication factor.

## 4. Syncing Topic Configurations

MM2 can periodically configure remote topics to match source topics. Key properties:

| Property | Meaning | Kafka 4.4 Default |
|---|---|---|
| `sync.topic.configs.enabled` | Enable topic config sync | `true` |
| `sync.topic.configs.interval.seconds` | Config sync interval | 600 seconds |
| `config.property.filter.class` | Select topic config properties permitted to sync | `DefaultConfigPropertyFilter` |
| `config.properties.exclude` | List of configs excluded from sync | Has default list |
| `replication.factor` | Replication factor for new remote topics | 2 |

This is periodic synchronization, not an atomic transaction between two clusters. When a topic config changes at the source, the target may receive it only on the next sync cycle. Some properties are also omitted by filters.

### 4.1. Configs Excluded by Default

Kafka 4.4 excludes several topic configs from synchronization by default, including:

- `follower.replication.throttled.replicas`
- `leader.replication.throttled.replicas`
- `message.timestamp.difference.max.ms`
- `log.message.timestamp.before.max.ms`
- `log.message.timestamp.after.max.ms`
- `message.timestamp.type`
- `unclean.leader.election.enable`
- `min.insync.replicas`

The exact list depends on Kafka version and `DefaultConfigPropertyFilter`. Check the config documentation for your exact version before relying on a default value.

### 4.2. Why Must `min.insync.replicas` Be Decided Separately?

`min.insync.replicas` is part of a topic's durability policy. A value appropriate at the source may not fit the target if:
- The target has fewer brokers.
- The target replication factor differs.
- The target has a different topology or failure domains.
- The target is mid-migration and lacks full capacity.
- The target needs stricter or different write policies for compliance.

For example, the source uses replication factor 3 and `min.insync.replicas` 2. If the target has only two brokers yet keeps `min.insync.replicas` at 2, producers with `acks=all` may fail to write whenever one replica becomes unavailable. Lowering `min.insync.replicas` without assessing durability can cause the target to accept writes with weaker protection.

Therefore, design separately:
- Target replication factor.
- `min.insync.replicas`.
- Producer `acks` and delivery timeout.
- Unclean leader election policy.
- Storage headroom and rack/AZ placement.

Do not force the target to mirror source settings when capacities and fault domains differ.

### 4.3. Topic Configs Are Not Broker Configs

MM2 topic config sync does not copy broker properties such as listeners, `advertised.listeners`, log directories, thread counts, quotas, KRaft controller settings, or security configurations.

Cluster-level configurations must be managed via:
- Infrastructure as Code.
- Ansible, Terraform, or configuration management systems.
- GitOps and change reviews.
- Source/target configuration reconciliation procedures.
- Checklists tailored to Kafka version and environment.

Create a separate inventory for broker defaults, dynamic broker configs, listeners, quotas, default log retention, authorizer, TLS/SASL, and KRaft. After standing up the target, compare the inventory against the approved target design.

### 4.4. Config Drift and Conflicts

If a target operator or admin alters a config while MM2 is syncing, the target may be overwritten by the source on the next sync. Conversely, if sync is disabled, source configs may change without the target receiving updates.

Assign a source of truth for each config:
- Which topic configs follow the source.
- Which topic configs retain target-specific policies.
- Which broker configs are managed via IaC.
- Who has permission to change topic configs in each cluster.
- How to detect drift and resolve conflicts.

Never let two automation systems manage the same config without clear precedence.

## 5. Syncing ACLs and Access Permissions

### 5.1. What Does MM2 ACL Sync Do?

MM2 has `sync.topic.acls.enabled` to periodically configure remote topic ACLs matching corresponding source topics. In Kafka 4.4:
- `sync.topic.acls.enabled` defaults to `true`.
- `sync.topic.acls.interval.seconds` defaults to 600 seconds.

This feature focuses on ACLs attached to topics. It does not mean the full authorization models of the two clusters are identical.

For example, if a source producer has `Write` permission on topic `orders`, MM2 can copy the corresponding topic ACL for remote topic `primary.orders`. However, target consumers may also need `Read` permission on consumer groups, and transactional producers may need permissions on `TransactionalId`. Those permissions must be designed separately.

### 5.2. Important ACL Limitations

When using simple ACL-based authorization, keep in mind:

- Topic ACLs can be copied to corresponding remote topics.
- `ALLOW ALL` topic ACLs are not replicated according to Strimzi documentation.
- Copied topic ACLs do not guarantee sufficient permissions for every API operation.
- Consumer groups, transactional IDs, and other resource types may require separate ACLs.
- If the target uses different principal names than the source, copied ACLs may reference nonexistent principals or fail to represent the right workloads.
- When using OAuth 2.0 authorization, `sync.topic.acls.enabled` has no effect according to Strimzi documentation.
- When using the Strimzi User Operator, MM2 ACL sync is incompatible; set `sync.topic.acls.enabled=false` and manage users/ACLs through the operator's mechanism.

### 5.3. Principals Must Be Prepared on the Target

Suppose the source has principals `User:orders-writer` and `User:orders-reader`. If the target also uses simple ACLs with identical principal names, mapping topic ACLs may be straightforward.

If the target uses:
- Different IAM roles.
- Different OAuth subjects/client IDs.
- Different Kerberos realms.
- Different usernames or principal mappings.
- A User Operator managing ACLs.

then build an identity mapping table and grant permissions on the target through a separate process. Never blindly copy ACLs across two different identity domains.

### 5.4. KRaft and StandardAuthorizer

In KRaft, `StandardAuthorizer` stores ACLs in the cluster's metadata log. The two clusters have independent metadata logs and controller quorums. MM2 does not copy raw KRaft metadata logs.

ACL sync is an API-level operation creating supported ACLs on the target cluster. Therefore, after syncing you must still verify principals, resource types, operations, host restrictions, and pattern types on the target.

### 5.5. Recommended Permission Management Procedure

1. Create service identities on the target.
2. Verify authentication with TLS/SASL/IAM/OAuth.
3. Grant least-privilege ACLs for remote topics.
4. Grant `Read` permission for consumer groups.
5. Grant transactional ID permissions if producers use transactions.
6. Grant permissions for Connect/Streams internal topics if workloads require them.
7. Test producers, consumers, `AdminClient`, and transactional flows.
8. Record owners, principal mappings, and credential expiration dates.
9. Verify permissions after each ACL sync.
10. Revoke unused permissions after cutover.

## 6. Syncing Consumer Groups and Offsets

An offset is a consumer group's read position within a partition. Source and target offsets do not necessarily match because:
- The target has its own log.
- Remote topics usually have different names.
- MM2 may skip certain topics.
- Replication is asynchronous.
- Records can be written to the target at different offsets than the source.

Therefore, MM2 cannot simply copy source offset numbers to the target. It creates mappings between source offsets and target offsets.

### 6.1. How Do Offset-Syncs and Checkpoints Work?

`MirrorSourceConnector` emits offset-sync records mapping source offsets to target offsets. `MirrorCheckpointConnector` reads consumer group committed offsets and produces translated checkpoints.

Checkpoints indicate where a consumer group has processed on the source and the corresponding position on the target. During failover, applications or cutover procedures can use checkpoints to resume close to the prior position.

Important properties:

| Property | Meaning | Kafka 4.4 Default |
|---|---|---|
| `emit.offset-syncs.enabled` | Write offset mappings for replicated records | `true` |
| `emit.checkpoints.enabled` | Emit consumer group checkpoints | `true` |
| `emit.checkpoints.interval.seconds` | Checkpoint interval | 60 seconds |
| `sync.group.offsets.enabled` | Write translated offsets to target groups | `false` |
| `sync.group.offsets.interval.seconds` | Interval for writing offsets to target | 60 seconds |
| `offset.lag.max` | Threshold for generating offset-sync mappings | 100 |
| `groups` / `groups.exclude` | Filter tracked consumer groups | Has default excluded groups |

### 6.2. A Checkpoint Does Not Automatically Mean Target Groups Committed Offsets

`emit.checkpoints.enabled` produces checkpoint records. Writing translated offsets directly into target `__consumer_offsets` is controlled separately by `sync.group.offsets.enabled`.

In Kafka 4.4, `sync.group.offsets.enabled` defaults to `false`. When enabled, MM2 periodically writes translated offsets to the target only when no active consumers of that group are connected to the target cluster.

This condition avoids overwriting the read position of an actively running group on the target. When preparing for cutover, you must:
1. Stop the consumer group on the target.
2. Confirm the group has no active consumers.
3. Let MM2 complete checkpoint/offset sync.
4. Verify translated offsets on the target.
5. Only then start consumers on the target.

### 6.3. `offset.lag.max` and Record Reprocessing

`offset.lag.max` controls the maximum distance between the downstream offset and the latest offset-sync mapping before MM2 creates a new mapping. The Kafka 4.4 default is 100.

Lower values:
- More accurate mappings.
- Checkpoints stay closer to consumer positions.
- Increase records in the offset-sync topic and replication overhead.

Higher values:
- Fewer mappings.
- Lower storage/network overhead.
- Can cause consumers to re-read more records after failover.

Kafka documentation offers a rough estimate: partition count multiplied by `offset.lag.max` approximates the number of records that may be reprocessed. Actual numbers may be lower or higher depending on timing and consumer lag.

For example, a topic has 24 partitions and `offset.lag.max` is 100. You can use `24 x 100 = 2,400` records as an initial estimate of reprocessing volume, not as a guarantee or hard cap.

### 6.4. Consumer Group Filters

MM2 supports `groups` and `groups.exclude` to select groups for checkpoints. Defaults typically exclude groups like `console-consumer-.*`, `connect-.*`, and internal groups starting with double underscores.

Explicitly declare:
- Which production groups need failover.
- Which groups are strictly for debugging/testing.
- Whether Kafka Connect groups need migration or are recreated separately.
- Whether Kafka Streams groups have state/changelogs requiring a separate runbook.

Do not open filters to all groups if the target does not need them. A checkpoint for a group does not substitute for checking application state or external side effects outside Kafka.

## 7. Sample MirrorMaker 2 Configuration

The example below uses a dedicated MirrorMaker 2 config file to replicate from `primary` to `secondary`. Property names should be checked against the Kafka version and deployment mode in use.

~~~properties
# Cluster aliases and bootstrap endpoints
clusters=primary,secondary
primary.bootstrap.servers=primary-1:9092,primary-2:9092
secondary.bootstrap.servers=secondary-1:9092,secondary-2:9092

# One-way active/passive replication
primary->secondary.enabled=true
secondary->primary.enabled=false

# Replicate only application topics and consumer groups
primary->secondary.topics=orders,customers,inventory-events
primary->secondary.groups=orders-service,inventory-service

# Discover new topics and groups periodically
primary->secondary.refresh.topics.enabled=true
primary->secondary.refresh.topics.interval.seconds=600
primary->secondary.refresh.groups.enabled=true
primary->secondary.refresh.groups.interval.seconds=600

# Topic configs and ACLs
primary->secondary.sync.topic.configs.enabled=true
primary->secondary.sync.topic.configs.interval.seconds=600
primary->secondary.sync.topic.acls.enabled=false

# Target topic replication factor
primary->secondary.replication.factor=3

# Consumer offset checkpoints
primary->secondary.emit.offset-syncs.enabled=true
primary->secondary.emit.checkpoints.enabled=true
primary->secondary.emit.checkpoints.interval.seconds=60
primary->secondary.sync.group.offsets.enabled=false
primary->secondary.offset.lag.max=100

# Kafka Connect worker capacity
tasks.max=5
~~~

In the example, ACL sync is disabled so the target team can manage principal mapping and permissions under its own identity policy. If both clusters use simple ACLs, compatible principals, and do not use the Strimzi User Operator, `sync.topic.acls.enabled` can be enabled after reviewing ACL scope.

### 7.1. Securing Connections Between MM2 and Each Cluster

MM2 uses Kafka consumer, producer, and admin clients. Security can be configured separately per cluster alias. Illustrative example:

~~~properties
primary.security.protocol=SASL_SSL
primary.sasl.mechanism=SCRAM-SHA-512
primary.sasl.jaas.config=org.apache.kafka.common.security.scram.ScramLoginModule required username="mm2-reader" password="SOURCE_SECRET_FROM_SECRET_STORE";

secondary.security.protocol=SASL_SSL
secondary.sasl.mechanism=SCRAM-SHA-512
secondary.sasl.jaas.config=org.apache.kafka.common.security.scram.ScramLoginModule required username="mm2-writer" password="TARGET_SECRET_FROM_SECRET_STORE";
~~~

The secret strings in the example are placeholders. Production must retrieve credentials from a secret manager or `ConfigProvider`, never committing passwords to Git or logs.

MM2 needs permission to read topics and metadata on the source, as well as permission to create/write topics, read/write configs, and manage enabled resources on the target. If ACL sync or offset sync is enabled, MM2 principals also need corresponding permissions on ACLs, checkpoints, and internal topics.

Create dedicated principals for MM2 on each cluster. Do not use application admin credentials or superuser credentials for connectors unless required.

### 7.2. Starting MM2

~~~bash
bin/connect-mirror-maker.sh connect-mirror-maker.properties
~~~

MM2 can run multiple processes to distribute connector tasks. Adding processes does not automatically fix network bottlenecks or insufficient partition capacity. Benchmark throughput, task counts, source consumer lag, target producer latency, and network egress.

Kafka documentation recommends placing MM2 processes close to the target cluster so producers write over a more reliable network. If processes are far from the target, producer lag and data transfer costs can increase.

## 8. Limits to Check Before Cutover

### 8.1. Replication Is Asynchronous

Records may be committed on the source without having reached the target. Actual RPO depends on:
- Replication throughput.
- Network latency and packet loss.
- MM2 task availability.
- Source/target broker health.
- Topic partition counts.
- Producer/consumer traffic bursts.
- Target throttling and storage performance.

Do not claim RPO is 0 simply because MM2 connectors are `RUNNING`. Measure replication latency and lag at the time of cluster switchover.

### 8.2. Offsets Differ and Reprocessing Can Occur

Offset mapping does not create a cross-cluster transaction. After failover, consumers can re-read records already processed on the source but lacking an exact checkpoint on the target.

Applications need idempotency:
- Events carry stable business event IDs.
- Databases enforce unique constraints or deduplication keys.
- Consumers handle retries safely.
- External side effects have duplicate-write prevention.
- Record reconciliation procedures run after failover.

Exactly-once within one Kafka cluster does not automatically become end-to-end exactly-once across two clusters.

### 8.3. MM2 Exactly-Once Is Conditional

Kafka 4.4 supports exactly-once semantics for dedicated MirrorMaker clusters starting from Kafka 3.5.0 with additional configuration and conditions, including enabling exactly-once source support, internal REST communication between MM2 nodes, and appropriate source consumer settings.

To exclude records from aborted transactions, consumers reading from the source need `isolation.level=read_committed`. Check upgrade/configuration guides for dedicated MM2 mode.

This feature does not mean downstream applications and databases are covered by a cross-cluster transaction. You must still design idempotency, offset handoff, and side-effect recovery.

### 8.4. Config Sync Has Filters and Intervals

Topic config sync operates on intervals, filters, and exclude lists. Values like `min.insync.replicas` may need tuning for target capacity. Do not treat config sync as an unconditional replica of all topic configs.

### 8.5. ACL Sync Covers Only Part of Permissions

Topic ACL sync does not create the entire identity and authorization model. You must check group, transactional ID, cluster-level permissions, principal mapping, and user provisioning.

If the target uses OAuth 2.0 authorization or the Strimzi User Operator, check corresponding limitations and manage ACLs via the target system.

### 8.6. Schemas and Application State Live Outside MM2 Core

If payloads use Avro, Protobuf, or JSON Schema, the target needs Schema Registry and compatible subjects. Replicating topic records does not automatically create schema subjects in the target Registry.

Kafka Streams has state stores and changelog/repartition topics. You must decide:
- Whether to replicate required topics or rebuild state on the target.
- Whether `application.id` and internal topic naming are compatible.
- Whether state restoration finishes before receiving traffic.
- Whether Interactive Queries and external dependencies are migrated.

Kafka Connect also requires separate connector configs, secrets, offsets, and plugin availability. Do not merely copy data topics and assume Connect/Streams applications are ready.

### 8.7. Active-Active Does Not Resolve Conflicts

If both clusters accept writes for a logical stream, MM2 does not resolve conflicts per business key. You need:
- Rules defining which cluster/region owns each key or partition.
- Remote topic naming to distinguish origin.
- Loop prevention using consistent replication policies/configs.
- Avoiding two producers writing the same logical entity in both places without a conflict strategy.
- Application-layer event IDs, timestamps, versions, and conflict resolution.

## 9. Failover Procedure from Primary to Secondary

A failover procedure should have clear health gates.

### 9.1. Before an Incident

1. Define the list of topics and groups to replicate.
2. Configure source/target bootstrap endpoints, TLS/SASL, and ACLs for MM2.
3. Verify remote topics are created with the right names and partition counts.
4. Compare critical topic configs against target policy.
5. Verify topic ACLs and target principal mappings.
6. Monitor replication latency and checkpoint latency.
7. Test producers/consumers on the target in staging.
8. Rehearse failover/failback and record RPO/RTO.

### 9.2. When Deciding to Fail Over

1. Determine whether the primary is still accepting writes.
2. If controllable, stop or fence producers on primary to avoid split-brain.
3. Assess replication lag and the latest records that arrived on target.
4. Inspect remote topics, partitions, and target ISR.
5. Check critical topic configs such as retention, cleanup policy, replication factor, and `min.insync.replicas`.
6. Verify ACLs, identities, secrets, and network access on target.
7. Stop target consumers if running.
8. Wait for checkpoint/translated offset sync to finish per procedure.
9. Inspect group offsets and decide starting offsets.
10. Update producer and consumer bootstrap endpoints/secrets.
11. Start applications on target in groups.
12. Monitor duplicate processing, consumer lag, produce errors, and business reconciliation.

If the primary is completely lost, the final records may not finish syncing. Document the data-loss window and reconcile with business sources if RPO is non-zero.

### 9.3. Failback

Failback is not simply turning on the reverse flow and changing bootstrap servers. You need to:
1. Identify which cluster is currently the source of truth.
2. Check whether new data was written only on the target or concurrently.
3. Sync required data and configurations back to the recovered cluster.
4. Verify reverse offset mappings.
5. Stop consumers/producers in order.
6. Transfer ownership and endpoints in a controlled manner.
7. Confirm two clusters are not writing the same logical stream outside design.
8. Rehearse failback separately before treating it as production-ready.

## 10. Multi-Cluster Sync Monitoring

MM2 exposes metrics from Kafka Connect and dedicated metrics in the `kafka.connect.mirror` group. Monitor by source, target, topic, and partition.

| Metric | Meaning | How to Use |
|---|---|---|
| `record-rate` | Records replicated per second | Compare against source ingress |
| `record-count` | Total replicated records | Verify progress |
| `byte-rate` | Byte replication rate | Compare against network capacity |
| `record-age-ms` | Record age at replication time | Observe delayed data |
| `replication-latency-ms` | Source-to-target latency | Track approximate RPO |
| `checkpoint-latency-ms` | Latency replicating consumer offset checkpoints | Assess offset readiness |
| `source-record-poll-rate` | Rate polling records from source | Check source connector |
| Connector/task state | RUNNING, FAILED, PAUSED | Detect failed tasks |

Beyond MM2 metrics, monitor:
- Source/target broker availability.
- Under-replicated and offline partitions on target.
- Target disk usage, ISR, and produce latency.
- Consumer group lag and rebalances.
- Topic config drift.
- ACL authorization failures.
- Heartbeat topic and heartbeat age.
- Schema Registry availability.
- Connect worker REST, task restarts, and internal topics.
- Cross-region network throughput, packet loss, and cost.

A `RUNNING` connector does not prove data is keeping up. Check `record-rate`, `replication-latency-ms`, and `record-age-ms` per topic-partition.

## 11. Troubleshooting

### 11.1. Topic Does Not Appear on Target

Check:
1. Is the `source->target` flow enabled?
2. Does the topic match the `topics` filter?
3. Is the topic excluded by `topics.exclude`?
4. Is `refresh.topics.enabled` enabled?
5. Does the MM2 admin client have Describe/Create permissions?
6. Did connector tasks error while creating the remote topic?
7. Does the target have quotas or policies blocking topic creation?

### 11.2. Topic Has Data but Config Differs from Source

Check:
- `sync.topic.configs.enabled`.
- `sync.topic.configs.interval.seconds`.
- `config.property.filter.class`.
- `config.properties.exclude`.
- Whether the target has its own policy or an operator overwriting it.
- Whether excluded configs like `min.insync.replicas` are managed by IaC.

### 11.3. Consumer Is Denied Reading Target Topic

Check:
- Actual principal after authentication.
- ACL on the remote topic.
- Corresponding group ACL.
- Principal mapping and realm/issuer/client ID.
- Target authorizer and operator policies.
- If using OAuth 2.0 or User Operator, whether MM2 ACL sync applies.

### 11.4. Consumer Resumes Too Far Back or Reads Many Duplicates

Check:
- Is the checkpoint connector `RUNNING`?
- Is `emit.offset-syncs.enabled` enabled?
- Is `emit.checkpoints.enabled` enabled?
- Was `sync.group.offsets.enabled` configured at the right time?
- Were target consumers still active when MM2 wrote translated offsets?
- `offset.lag.max` and checkpoint interval.
- Whether the group is affected by `groups`/`groups.exclude`.
- Whether topic partitions and remote topic naming match.

### 11.5. Replication Lag Increases

Check:
- Source consumer throughput and lag.
- Target producer request latency/errors.
- MM2 task count and worker CPU/memory.
- Network bandwidth, latency, and packet loss.
- Target broker disk/ISR/quotas.
- Message size, compression, and burst traffic.
- Connector retries and task restarts.

Do not just increase `tasks.max` if the bottleneck is network or target brokers. Scaling MM2 must align with source, target, and link capacity.

### 11.6. ACL Sync Fails or Yields Incorrect Permissions

Check:
- Does MM2 have `DescribeAcls`/`CreateAcls` on the respective clusters?
- Do source and target use the same authorization model?
- Do principals exist and map properly on the target?
- Does a User Operator manage ACLs?
- Is OAuth 2.0 authorization used?
- Are there group/transactional ID ACLs that must be created separately?
- Is `ALLOW ALL` excluded from replication?

## 12. Production Checklist

| Item | Question to Confirm |
|---|---|
| Replication flow | Are source/target directions explicitly defined? |
| Topic filters | Are topic include/exclude rules accurate? |
| Topic naming | Are remote topic prefixes and replication policy consistent? |
| Partitions | Are target partition counts and key mappings appropriate? |
| Replication factor | Does target RF have enough brokers and fault domains? |
| Topic configs | Have sync enabled, interval, and property filters been reviewed? |
| `min.insync.replicas` | Is it set according to target durability/capacity? |
| Broker configs | Does an IaC/config inventory exist to build the target? |
| ACLs | Is topic ACL sync suitable for the authorization model? |
| Principals | Are users, SCRAM, Kerberos, OAuth/IAM, and mappings ready? |
| Group ACLs | Have consumer group permissions been granted separately? |
| Transactional ACLs | Do producer transactions have permissions on target? |
| Offset mapping | Are offset-sync and checkpoint connectors operating? |
| Group offset writes | Does the target group have active consumers during sync? |
| Schemas | Have Schema Registry/subjects/compatibility been synced? |
| Connect/Streams | Is there a plan for connector configs, secrets, offsets, and state recovery? |
| Security | Does MM2 use dedicated credentials and TLS/SASL for both clusters? |
| Monitoring | Are there alerts on replication latency, record age, and checkpoint latency? |
| RPO/RTO | Have they been measured via failover drills? |
| Failback | Is there a reverse replication and anti-split-brain procedure? |
| Reconciliation | Are record counts, business keys, and duplicates checked after cutover? |

## 13. Common Anti-Patterns

- **Assuming MM2 copies the entire cluster:** MM2 syncs certain resource types via APIs; it does not copy KRaft metadata logs or all broker configs.
- **Assuming topic config sync is comprehensive:** property filters and exclude lists may omit critical configs.
- **Keeping `min.insync.replicas` unchanged without evaluating the target:** producers may fail to write or durability may drop unexpectedly.
- **Enabling ACL sync without verifying identities:** ACLs may point to principals that do not exist on the target.
- **Syncing only topic ACLs:** consumer groups and transactional IDs may still lack permissions.
- **Treating checkpoints as absolute offsets:** source and target offsets differ; checkpoints are mappings and can carry margins of error.
- **Enabling `sync.group.offsets` while target has active consumers:** can conflict with offsets of running groups.
- **Ignoring topic/group filters:** accidentally replicating internal topics or omitting production groups.
- **Running active-active without ownership:** two sites writing one logical stream can create conflicts.
- **Placing MM2 far from the target:** increases producer latency and cross-region costs.
- **Skipping Schema Registry and Connect checks:** records reach the target yet applications still fail to run.
- **Never rehearsing failback:** the system can fail over but has no safe path back.

## 14. Pre-Deployment Sync Design Procedure

1. List clusters, aliases, regions, and replication flows.
2. Select topics/groups to replicate; specify internal topics to exclude.
3. Finalize naming policy and data ownership.
4. Compare partition counts, replication factors, and target capacity.
5. Build a topic config matrix: sync, exclude, or target-specific.
6. Choose ACL strategy: MM2 topic ACL sync or separate management.
7. Map principals, users, credentials, and resource ACLs on target.
8. Enable offset-syncs/checkpoints and choose `offset.lag.max` based on RPO/reprocessing budget.
9. Sync schemas, Connect configs, Streams state, and secrets outside MM2.
10. Enable TLS/SASL and grant least-privilege permissions to MM2.
11. Run a POC, measure replication latency, and verify configs/ACLs/offsets.
12. Rehearse failover/failback, record RPO/RTO, and update runbooks.
13. Monitor drift and review periodically after policy changes.

## 15. Conclusion

MirrorMaker 2 enables Kafka to replicate records, topic configurations, topic ACLs, and consumer group checkpoints between clusters. However, each sync type has its own scope, filters, and intervals. Topic config sync does not copy all broker configs; ACL sync mainly applies to topic ACLs and depends on the authorization model; checkpoints are offset mappings rather than verbatim offset number copies.

To migrate clusters safely, design target replication factors and durability policies independently, manage principals/ACLs according to the target identity domain, verify schemas and Connect/Streams state, and measure replication latency and checkpoint latency. Consumers must be stopped at the right moment when translated offsets are written to the target, and applications need idempotency to handle potentially replayed records.

Do not evaluate DR solely by connector status. Rehearse failover and failback with producers, consumer groups, ACLs, schemas, Connect, Streams, and business data. Only after the full workflow has been measured and verified is the target cluster ready to replace the source cluster.

## References

- Apache Kafka 4.4 — Geo-Replication (Cross-Cluster Data Mirroring): https://kafka.apache.org/44/operations/geo-replication-cross-cluster-data-mirroring/
- Apache Kafka 4.4 — MirrorMaker Configs: https://kafka.apache.org/44/configuration/mirrormaker-configs/
- Apache Kafka 4.4 — Authorization and ACLs: https://kafka.apache.org/44/security/authorization-and-acls/
- Apache Kafka 4.4 — Security Model: https://kafka.apache.org/44/security/security-model/
- Strimzi 0.50.1 — Deploying and Managing, Synchronizing ACL rules: https://strimzi.io/docs/operators/0.50.1/full/deploying.html
