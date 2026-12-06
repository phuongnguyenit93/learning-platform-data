# MirrorMaker 2 and the Kafka Connect Platform

MirrorMaker 2 (MM2) is a tool for replicating data across Kafka clusters, built on top of Kafka Connect. MM2 is commonly used for disaster recovery, migrating workloads between clusters, multi-region data distribution, and building active-passive or active-active architectures. Operating it properly requires understanding both the Kafka Connect architecture and MM2's specialized connectors: **MirrorSourceConnector**, **MirrorCheckpointConnector**, and **MirrorHeartbeatConnector**.

MM2 is not simply a topic copy command. It synchronizes records, maintains metadata for monitoring replication, creates checkpoints to help migrate consumer groups, and provides heartbeats to verify connectivity between clusters. However, topic replication does not automatically copy all consumer, transaction, or application state as-is. Failover/failback still requires planning for offset translation, duplicates, ordering, RPO/RTO, and write permissions.

## 1. Kafka Connect Is the Foundation of MirrorMaker 2

Kafka Connect is an integration runtime for moving data into and out of Kafka using connectors. A Connect cluster typically includes:

- **Worker:** the process running Kafka Connect, receiving configuration and executing connectors/tasks.
- **Connector:** manages an integration job, splits work into tasks, and supplies configuration.
- **Task:** the execution unit that reads from a source or writes to a sink.
- **Converters:** convert keys/values between the Kafka Connect data model and wire formats such as JSON or Avro.
- **Transforms (SMT):** lightweight per-record transformations in the pipeline.
- **Config/offset/status topics:** internal topics storing connector configs, source offsets, and runtime status.

~~~mermaid
flowchart TB
    A["Connect REST API"] --> W["Kafka Connect Workers"]
    W --> C["Connector"]
    C --> T1["Task 0"]
    C --> T2["Task 1"]
    T1 --> S["Source / Sink system"]
    T2 --> S
    W --> I1[("connect-configs")]
    W --> I2[("connect-offsets")]
    W --> I3[("connect-status")]
~~~

Connect can run in standalone mode or distributed mode. Distributed mode is suited for production because multiple workers join a Connect cluster, distribute tasks, and recover tasks when a worker fails.

### Connect Internal Topics

In distributed mode, workers require internal topics:

| Topic | Purpose |
|---|---|
| Config topic | Stores connector and task configurations |
| Offset topic | Stores source offsets so source connectors resume at the right position |
| Status topic | Stores connector/task and worker statuses |

The names in the diagram are examples configured via worker properties `config.storage.topic`, `offset.storage.topic`, and `status.storage.topic`; they are not mandatory fixed names. Config/offset/status topics typically use a compaction cleanup policy and require appropriate replication factors and ACLs. These topics belong to the Kafka Connect runtime. They are distinct from the topics MM2 creates to manage replication, such as checkpoint, heartbeat, and offset-sync topics. When deploying MM2, both sets of internal topics must be configured separately and protected with appropriate replication factors/ACLs.

Example distributed worker configuration:

~~~properties
bootstrap.servers=kafka-connect-1:9092,kafka-connect-2:9092
group.id=mm2-connect-workers
config.storage.topic=connect-configs
offset.storage.topic=connect-offsets
status.storage.topic=connect-status
config.storage.replication.factor=3
offset.storage.replication.factor=3
status.storage.replication.factor=3
~~~

## 2. What Components Does MirrorMaker 2 Include?

MM2 provides three main connectors:

| Connector | Role |
|---|---|
| MirrorSourceConnector | Reads records from the source cluster and writes them to the target cluster |
| MirrorCheckpointConnector | Creates checkpoints/offset mappings to help consumer groups migrate from source to target |
| MirrorHeartbeatConnector | Emits heartbeats between clusters to check the replication path and observe topology |

MM2 also uses components to manage offset sync and replication policies. Common default topic names:

- `heartbeats`
- `sourceCluster.checkpoints.internal`
- The default offset-sync topic typically looks like `mm2-offset-syncs.targetCluster.internal` and is placed on the source cluster when `offset-syncs.topic.location=source`
- Mirrored topics prefixed by default as `sourceCluster.topicName` when using `DefaultReplicationPolicy`.

The exact names and locations of internal topics may vary by MM2 configuration and Kafka release; `offset-syncs.topic.location` can change which cluster stores the offset-sync topic. Before operating in production, check the actual topics created in both source and target clusters.

~~~mermaid
flowchart LR
    subgraph SRC["Source cluster"]
        S1["orders"]
        S2["payments"]
        S3["Consumer groups"]
    end
    subgraph MM["MirrorMaker 2 / Connect"]
        MS["MirrorSource"]
        MC["MirrorCheckpoint"]
        MH["MirrorHeartbeat"]
    end
    subgraph DST["Target cluster"]
        D1["source.orders"]
        D2["source.payments"]
        D3["Checkpoint / heartbeat topics"]
    end
    S1 --> MS
    S2 --> MS
    MS --> D1
    MS --> D2
    S3 --> MC
    MC --> D3
    MH <--> SRC
    MH <--> DST
~~~

MirrorSource is responsible for data replication. The checkpoint connector tracks group offsets and writes checkpoints. The heartbeat connector produces signals confirming that connectivity between clusters is active.

## 3. Replication Flow Between Source and Target

A basic replication flow:

1. `MirrorSourceConnector` connects to the source cluster and subscribes to selected topics.
2. Tasks read records from the source per partition.
3. Records pass through converters/SMTs if configured.
4. The connector's producer writes records to the corresponding target topic.
5. MM2 creates offset-sync metadata linking source and target offsets.
6. `MirrorCheckpointConnector` reads consumer group offsets and creates checkpoints on the target.
7. `MirrorHeartbeatConnector` emits heartbeats indicating source/target remain connected.

MM2 usually runs in asynchronous replication mode. Source producers can continue writing while the target catches up. Therefore, the target can lag behind the source and some recent records may not yet be mirrored if an outage occurs.

### Topic Naming and ReplicationPolicy

`DefaultReplicationPolicy` usually prepends the source alias to the topic name:

~~~text
Source cluster: orders
Target cluster: dc1.orders
~~~

The prefix helps distinguish which cluster mirrored data originated from and helps prevent replication loops. Some environments use `IdentityReplicationPolicy` to keep topic names identical, though this requires careful design to avoid loops and topic collisions across clusters.

Do not arbitrarily change the replication policy once replication is running without a migration plan. Topic names, ACLs, consumer subscriptions, and routing logic may depend on the current policy.

## 4. Configuring MM2 with connect-mirror-maker.properties

MM2 can be configured with a properties file and launched via `connect-mirror-maker.sh`. One-way example from `primary` to `dr`:

~~~properties
clusters=primary,dr

primary.bootstrap.servers=kafka-primary-1:9092,kafka-primary-2:9092
dr.bootstrap.servers=kafka-dr-1:9092,kafka-dr-2:9092

primary->dr.enabled=true
primary->dr.topics=orders,payments,inventory
primary->dr.groups=order-service,payment-service

primary->dr.emit.heartbeats.enabled=true
primary->dr.emit.checkpoints.enabled=true
primary->dr.sync.group.offsets.enabled=true

replication.factor=3
tasks.max=8
refresh.topics.enabled=true
refresh.groups.enabled=true
refresh.topics.interval.seconds=60
refresh.groups.interval.seconds=60
~~~

This is an illustrative configuration showing common options. Supported properties and defaults may differ across Kafka versions. Check the sample configuration file of your exact distribution and verify connector configs after deployment. Do not place real credentials into committed properties files.

Running MM2:

~~~bash
bin/connect-mirror-maker.sh \
  config/connect-mirror-maker.properties
~~~

MM2 starts the Connect runtime along with the configured connectors. For production, run it under a process manager/container/orchestrator with health checks, restart policies, resource limits, and log collection.

## 5. Securing Connections to Both Clusters

Source and target can use different security protocols. Each cluster alias can declare its own Kafka client configuration:

~~~properties
primary.security.protocol=SASL_SSL
primary.sasl.mechanism=SCRAM-SHA-512
primary.sasl.jaas.config=org.apache.kafka.common.security.scram.ScramLoginModule required username="mm2-primary" password="__PRIMARY_SECRET__";
primary.ssl.truststore.location=/etc/mm2/primary-truststore.p12
primary.ssl.truststore.type=PKCS12

dr.security.protocol=SASL_SSL
dr.sasl.mechanism=SCRAM-SHA-512
dr.sasl.jaas.config=org.apache.kafka.common.security.scram.ScramLoginModule required username="mm2-dr" password="__DR_SECRET__";
dr.ssl.truststore.location=/etc/mm2/dr-truststore.p12
dr.ssl.truststore.type=PKCS12
~~~

These properties demonstrate separating client configs by alias. Configure passwords/store secrets using a secret manager or an appropriate Connect `ConfigProvider`. Avoid keeping secrets in source control, command history, or REST responses.

### Required Permissions

MM2 requires different permissions on source and target:

- Source: describe cluster/topics, read topics, read consumer group offsets and required metadata.
- Target: create/describe/write topics, create and write internal/checkpoint/heartbeat/offset-sync topics depending on active connectors.
- Connect internal topics: read/write permissions for worker config, offset, and status topics.

Exact permissions depend on Kafka version, replication policy, and connector configuration. Grant least privilege scoped to the list of mirrored topics/groups; avoid long-term superuser privileges just to bypass ACL errors.

## 6. Checkpoints, Offset-Syncs, and Consumer Group Offset Translation

One of the most easily misunderstood aspects of MM2 is consumer offsets. Source and target have separate logs and partition assignments, so offsets can differ. Consequently, committed group offsets on the source cannot simply be copied verbatim to the target.

MM2 uses two metadata layers:

- **Offset-sync:** links a source offset to the corresponding offset written on the target.
- **Checkpoint:** records consumer group progress at the source and the translated offset on the target to support failover.

Checkpoints are typically written to a topic named `sourceCluster.checkpoints.internal` on the target. The offset-sync topic resides on the source by default and is named `mm2-offset-syncs.targetCluster.internal`; `offset-syncs.topic.location` can change its location. Having a checkpoint does not mean the target consumer group has automatically committed new offsets immediately.

`sync.group.offsets.enabled` can instruct MM2 to sync translated offsets to the consumer group on the target when conditions permit. Syncing usually requires the target group to have no active members; if applications already have running consumers on the target, the connector may refrain from overwriting that group's offsets. Exact behavior depends on the connector, group state, target group existence, policy, and version. Always test before failover.

### Offset Translation Is a Mapping, Not Number Copying

Example:

| Source partition | Source committed offset | Corresponding target offset |
|---|---:|---:|
| orders-0 | 10.500 | 10.430 |
| orders-1 | 8.200 | 8.190 |

These numbers are illustrative. Target offsets can differ because replication started at a different time, records were filtered/transformed, control records exist, and logs are written differently. During failover, MM2 uses checkpoints/offset-syncs to estimate or translate an appropriate consumer position; do not assume the mapping always points to the exact same business event in all circumstances.

If a group is active on the source, MM2 may not update target offsets as expected while the group remains active. DR procedures should stop/close source consumers, wait for the latest checkpoint, verify target offsets, and then start target consumers per the runbook.

## 7. Active-Passive and Active-Active

### Active-Passive

One cluster handles production; the other cluster receives mirrored data and stands ready to take over if the source fails.

~~~mermaid
flowchart LR
    P["Primary cluster"] --> M["MM2 replication"]
    M --> D["DR cluster"]
    C["Applications"] --> P
    D -. "Failover after confirmation" .-> A["Applications switch to DR"]
~~~

Advantages:

- Easy to tell which cluster is the primary write source.
- Reduces conflicts during failover.
- Reconciliation and failback procedures are simpler than active-active.

Limitations:

- The target can have replication lag.
- RPO depends on mirroring speed and the timing of failure.
- Applications need endpoints/configs switched to the target.
- Write permissions and consumer offsets at DR must be tested.

### Active-Active

Two or more clusters accept write traffic concurrently. Each cluster can mirror data to the others.

Advantages include serving users close to multiple regions and increasing regional independence. However, you must address:

- Topic naming and loop prevention.
- Conflicts when the same business key is written in multiple clusters.
- Duplicate events and idempotency.
- Ordering across regions.
- Consumer groups and offset ownership.
- Rules for selecting the authoritative source during failback.

MM2 is not a conflict-free replicated database. It does not merge two distinct events written concurrently for the same entity into one consistent business state. Applications must implement conflict resolution, versioning, or write-ownership partitioning per entity/region.

## 8. Loop Prevention and Replication Policy

In multi-cluster topologies, a record can be mirrored away and loop back to its original cluster if connectors fail to distinguish origin. `DefaultReplicationPolicy` uses alias prefixes to help MM2 identify already-mirrored topics and avoid loops in supported topologies.

`IdentityReplicationPolicy` preserves original topic names, so source/target flows must be configured very carefully. In multi-directional setups, explicitly design:

- Which cluster is the authoritative source for each topic.
- Which connectors are allowed to mirror which topics.
- Which prefix/policy is used.
- Which ACLs permit source reads and target writes.
- How to prevent a mirrored topic from returning to its cluster of origin.

Do not enable bidirectional replication for all topics simply by reversing aliases without checking loop prevention, topic naming, and consumer subscriptions.

## 9. RPO, RTO, and Replication Lag

Disaster recovery requires two targets:

- **RPO (Recovery Point Objective):** maximum acceptable data loss in time or business transactions.
- **RTO (Recovery Time Objective):** maximum acceptable time to restore service.

RPO does not equal replication factor. RF protects replicas within one cluster; MM2 replication lag determines how much data the target has received from the source prior to an incident.

An estimation model:

\[
RPO_{time} \approx ReplicationLag_{time} + DetectionDelay
\]

This is only an estimate. You must cross-check offset lag, record timestamps, checkpoint freshness, and business event reconciliation. If the source stops abruptly before the connector replicates the final batch, records that have not reached the target can be lost in failover.

RTO includes:

- Detecting and confirming the incident.
- Deciding to fail over and fencing the source if it can still accept writes.
- Switching applications to the target.
- Verifying topics/ACLs/configs and consumer offsets.
- Starting producers/consumers and confirming business flows.

Set replication lag SLOs according to topic criticality—for example, payments require tighter age/lag thresholds than analytics. Do not rely solely on offset counts because partitions vary in throughput and record size.

## 10. Failover from Primary to DR

Failover must avoid split-brain at the application layer: two clusters accepting writes for the same business domain without ownership rules can create duplicates or conflicts.

Reference procedure:

1. Confirm the primary is truly unavailable or fenced so it can no longer accept writes.
2. Check replication lag and checkpoint freshness on DR.
3. Confirm required topics are mirrored and ISR/leaders on DR are stable.
4. Check ACLs, schemas, topic configs, retention, and downstream dependencies at DR.
5. Stop corresponding consumer groups on the primary if still running.
6. Verify checkpoints/translated offsets and decide the starting position on the target.
7. Switch application bootstrap servers/secrets/configs to DR.
8. Start consumers/producers in dependency order.
9. Run smoke tests, reconcile event IDs/business transactions, and confirm end-to-end flows.
10. Monitor duplicates, missing events, lag, and business SLOs.

Do not merely swap DNS/bootstrap servers and consider failover complete. Consumer offsets, ACLs, topic configs, schema registry, and dependencies outside Kafka all need preparation.

### Offset Cutover

Offset translation relies on the latest checkpoint. If checkpoints are stale, target consumers may re-read some records already processed on the source (duplicates) or start past unprocessed records if mapping/commit timing is uncontrolled. Design idempotent consumers and reconcile by event ID.

For critical workloads, you can choose to start from a safer earlier offset to avoid skipping records, accepting duplicates and deduplicating in the application. The decision depends on business semantics and RPO/RTO.

## 11. Failback from DR to Primary

Failback is another write-ownership transition, not just reversing connectors:

1. Primary is recovered; check cluster health and topic configurations.
2. Confirm the authoritative cluster during the DR period.
3. Configure replication from DR back to primary for data generated while DR was active.
4. Confirm topic naming/policy does not create loops and mappings are verified.
5. Wait for replication lag to drop within an acceptable threshold.
6. Freeze or fence producers at DR according to the cutover plan.
7. Stop DR consumers and create a final checkpoint/reconciliation.
8. Translate group offsets back to primary if supported by the model and connector.
9. Switch applications back to primary and verify end-to-end.
10. Restore replication direction according to the new operational state.

Do not allow primary and DR to write concurrently to the same logical business stream during cutover without conflict resolution. Record the source of truth for each time window for reconciliation.

## 12. Exactly-Once and Delivery Semantics Limits

MM2 replication should generally be treated as asynchronous and should not by default be assumed to provide cross-cluster end-to-end exactly-once. During retries, worker crashes, or failover, records may be mirrored again or consumers may re-read depending on checkpoint/offset state.

Layers to distinguish:

- Producer-to-source Kafka durability.
- MM2 source-to-target replication.
- Consumer processing and side effects at the target.
- Business deduplication/reconciliation.

Kafka idempotent producers and transactions have their own guarantees scoped within one cluster/session according to configuration. They do not automatically turn multi-cluster replication and external side effects into one atomic transaction across two clusters.

For payments/orders/ledgers:

- Use unique event IDs.
- Consumers process idempotently using unique constraints or an inbox table.
- Check aggregate version/sequence.
- Reconcile source/target by business ID.
- Audit failover timestamps and authoritative cluster history.

## 13. Deploying and Managing via Connect REST API

In distributed Connect mode, the REST API lets you manage connectors:

~~~bash
curl -s http://connect-1:8083/connectors
~~~

Check status:

~~~bash
curl -s http://connect-1:8083/connectors/orders-mirror-source/status
~~~

View configuration:

~~~bash
curl -s http://connect-1:8083/connectors/orders-mirror-source/config
~~~

Create a connector via REST configuration:

~~~bash
curl -X POST \
  -H "Content-Type: application/json" \
  --data @mirror-source.json \
  http://connect-1:8083/connectors
~~~

Connector names and REST endpoints depend on deployment. Protect the Connect REST API with network policies and proper authentication/authorization; do not expose administrative endpoints publicly.

MM2 can manage connectors automatically when run with `connect-mirror-maker`. If deploying individual connectors manually on a Connect cluster, you must consistently manage config/offset/status topics and the lifecycle of each connector.

## 14. Monitoring MirrorMaker 2

Monitor both the Connect runtime and replication semantics:

| Group | Signals to Observe | Meaning |
|---|---|---|
| Connect worker | Worker availability, rebalances, task states | Whether the runtime is operating |
| MirrorSource | Record read/write rate, replication latency, errors | Whether data is being mirrored |
| MirrorCheckpoint | Checkpoint age, group discovery, checkpoint write errors | Whether offset mappings are fresh enough |
| MirrorHeartbeat | Heartbeat age and source-target connectivity | Whether the replication path is still open |
| Target topics | Partition count, ISR, log end offset, record age | Whether the target receives and stores data stably |
| Consumer groups | Source/target committed offsets, translated offset, lag | Whether cutover can start safely |
| Business | Missing/duplicate events, end-to-end freshness, reconciliation | Whether business data is complete |

MM2 exposes metrics via Kafka Connect/JMX; metric names and MBeans depend on Kafka version. Check your deployment's metric catalog instead of assuming names are identical across releases.

Example metrics defined by a monitoring layer:

~~~text
mm2_replication_records_total{source,target,topic}
mm2_replication_bytes_total{source,target,topic}
mm2_replication_latency_seconds{source,target,topic}
mm2_checkpoint_age_seconds{source,target,group}
mm2_heartbeat_age_seconds{source,target}
mm2_connector_task_state{connector,task}
mm2_target_oldest_record_age_seconds{source,target,topic}
~~~

Do not use arbitrary high-cardinality event IDs or group IDs as metric labels. Groups/topics can be bounded via an allowlist or tier; per-event details belong in controlled traces/logs.

### Suggested Alerts

- `MirrorSource` task `FAILED` or connector not `RUNNING`.
- Replication latency/oldest target record age exceeds RPO objective.
- Heartbeat overdue or no new heartbeats arriving.
- Checkpoint age exceeds allowed threshold prior to failover.
- Target under-replicated/offline partitions.
- Continuous Connect worker rebalances or repeated task restarts.
- Source/target event reconciliation detects missing/duplicate events.

## 15. Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Target topic not found | Wrong topic filter, connector not RUNNING, or missing ACL | Check MirrorSource config/status, logs, and source topic selection |
| Target topic has unexpected prefix | DefaultReplicationPolicy adds source alias | Verify replication policy and consumer subscription |
| Replication lag increases | High source throughput, slow target brokers, or insufficient task capacity | Check record/byte rate, task count, network, and target ISR |
| Heartbeat not updating | Connector error, network, or ACL | Check heartbeat task, source/target connectivity, and internal topic ACLs |
| Checkpoint not advancing | Wrong group discovery/filter, group has not committed, or connector error | Check group filters, source offsets, and checkpoint task |
| Target consumer re-reads many records | Stale offset translation/checkpoint or failover timing | Reconcile event IDs, inspect offset-syncs/checkpoints, and check idempotency |
| Connect task FAILED | Converter, SMT, serialization, ACL, or network error | Read task traces/logs and check plugins/configs |
| Loop replication | Uncontrolled bidirectional flow or unsuitable identity policy | Stop faulty flow, review source aliases/policy, and topic filters |
| Target has topic but lacks config/schema | MM2 mirrors Kafka records/topic data within scope; external metadata not synced | Sync topic configs, ACLs, schema registry, and dependencies separately |

When fixing connectors, change one configuration group at a time, observe task restarts, and verify the target before expanding filters. Avoid deleting checkpoint/offset-sync topics to "reset" replication without an offset recovery plan.

## 16. DR Testing Plan

A DR test must exercise the data plane, control plane, and business applications:

1. Generate events with incrementing event IDs on the source.
2. Confirm the target receives the events and measure replication lag.
3. Create a consumer group, commit offsets, and wait for checkpoints to be written.
4. Stop source consumers per the runbook.
5. Fence source producers or simulate a source outage.
6. Translate consumer offsets to the target and start target consumers.
7. Verify duplicate/missing events by event ID.
8. Measure time from incident start until business flows resume (RTO).
9. Identify the last record present on the target before the outage (RPO).
10. Test failback in the reverse direction and reconcile data generated in DR.

Repeat tests with network partitions, Connect worker failures, target broker failures, and stale checkpoints. Record actual observed results rather than expected results.

## 17. Production Checklist

- [ ] Determined active-passive or active-active and the authoritative cluster per topic.
- [ ] Selected Kafka Connect distributed mode with adequate worker capacity.
- [ ] Configured Connect config/offset/status topics with appropriate replication and ACLs.
- [ ] Distinguished Connect internal topics from MM2 checkpoint/heartbeat/offset-sync topics.
- [ ] Configured MirrorSource, MirrorCheckpoint, and MirrorHeartbeat with accurate scopes.
- [ ] Verified topic/group filters, replication policy, and loop prevention.
- [ ] Configured separate source/target security and managed secrets safely.
- [ ] Granted least-privilege ACLs for source, target, and Connect internal topics.
- [ ] Monitored replication lag, heartbeat age, and checkpoint age.
- [ ] Tested offset translation; never copy committed offsets 1:1 numerically.
- [ ] Consumers implement idempotency, deduplication, and business reconciliation.
- [ ] Synced topic configs, ACLs, schema registry, and external Kafka dependencies separately.
- [ ] Established measurable RPO/RTO and failover/failback runbooks.
- [ ] Implemented fencing mechanisms to prevent unintended dual writes across clusters.
- [ ] Tested Connect worker/task failures, network partitions, and target outages.
- [ ] Protected the Connect REST API and monitored task states.
- [ ] Conducted periodic DR drills, recorded outcomes, and updated procedures.

MirrorMaker 2 uses Kafka Connect to replicate topics between clusters and provides heartbeats/checkpoints/offset-syncs for observability and consumer group migration. Connect workers have their own set of config/offset/status topics; they do not replace MM2's internal topics. For reliable DR, manage topic replication, offset translation, security, RPO/RTO, fencing, and idempotency as an end-to-end process, and verify it through real failover/failback drills.
