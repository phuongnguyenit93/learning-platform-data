# RPO, RTO, and Disaster Scenarios

Kafka replication within a single cluster protects partitions when a broker fails, but is not sufficient to protect the entire system when losing a region, losing a cluster, facing operator errors, or accidentally deleting data. To recover from a disaster, you need a second cluster in an independent failure domain, a data replication mechanism, a way to switch producers/consumers, a procedure to prevent both sites from writing simultaneously, and a periodic testing plan.

The two metrics that govern Disaster Recovery (DR) design are **RPO** and **RTO**. RPO indicates the maximum amount of data an organization accepts losing measured in time; RTO indicates how long it takes to restore the service. They are not just two numbers written in documentation: replication architecture, retention, capacity, offset translation, DNS, credentials, and failover procedures must all be designed to meet these objectives.

This lesson builds a DR model for Apache Kafka, compares active-passive and active-active, explains MirrorMaker 2, how to measure replication lag, safe failover/failback, and scenarios including broker failure, cluster/region outage, data corruption, accidental deletion, and credential compromise.

## 1. What Are RPO and RTO?

**Recovery Point Objective (RPO)** is the maximum amount of data that can be lost after an incident, usually expressed in time. If RPO is 5 minutes, after recovery the system may be missing at most about 5 minutes of the latest data compared to the pre-incident state.

**Recovery Time Objective (RTO)** is the maximum allowed time to restore the service to the committed operational level. RTO does not count only broker startup time; it also includes detecting the incident, deciding to fail over, fencing the old cluster, switching endpoints, restoring consumer positions, validating business flows, and reopening traffic.

Example:

| Objective | Value | Meaning |
|---|---:|---|
| RPO | 5 minutes | Accepts losing at most 5 minutes of the latest data in a DR event |
| RTO | 30 minutes | The service must resume processing events within 30 minutes per the agreed measurement |
| Availability target | Per SLA | Overall availability level, not synonymous with RPO/RTO |

RPO and RTO must be defined per business stream. A payment topic may need tighter RPO/RTO than an analytics topic. Do not assign a single generic target to all topics when data value, ingestion rate, and reprocessing capability differ.

## 2. Calculating RPO and RTO

### 2.1. Calculating RPO

A practical way to measure is comparing the timestamp of the latest record durably acknowledged on the primary against the latest record confirmed readable on DR:

~~~text
RPO_observed = T_primary_durable - T_DR_durable
~~~

Application timestamps can skew across hosts, arrive late, or fail to reflect append order. Therefore, combine:

- Events with unique `eventId` and synchronized business timestamps.
- Canary/sentinel records emitted periodically to each critical topic.
- Per-partition replication latency and lag.
- Mirroring offset-sync/checkpoint data.
- Reconciling event counts or business high-watermarks during failover.

Evaluate per topic-partition and use the partition with the worst lag. You need to determine how far the contiguous log has replicated; looking only at the latest record timestamp cluster-wide can hide a partition that is stuck or filtered out.

The primary baseline must be based on records for which producers received acknowledgement under the topic's durability policy. With producers using `acks=1`, the leader can reply before followers replicate; those records still risk being lost if the leader fails. Therefore, explicitly state `acks`, `min.insync.replicas`, and replication factor when publishing RPO.

Offsets in two clusters are not necessarily equal. Do not subtract `LEO_DR` from `LEO_primary` as RPO without an offset mapping between the two logs.

### 2.2. Calculating RTO

Observed RTO can be broken down into:

~~~text
RTO = T_detect + T_decision + T_fence
    + T_promote + T_cutover + T_validate
~~~

| Component | Content |
|---|---|
| Detect | Detect failure and determine scope |
| Decision | Incident commander decides to activate DR |
| Fence | Prevent the old primary from continuing to accept writes |
| Promote | Confirm DR has sufficient data and is ready to serve |
| Cutover | Switch producers, consumers, connectors, and endpoints |
| Validate | Verify end-to-end events and reopen traffic |

Measure RTO from the incident timestamp as defined in the SLA until the service actually processes events successfully, not stopping the clock when broker processes start.

## 3. RPO/RTO Determine DR Architecture

The lower the RPO, the more continuous replication must be, the lower the latency, and the more automated the failover procedure must be. The lower the RTO, the more ready the DR cluster, network, credentials, schemas, connectors, capacity, and runbooks must be before an incident.

| Target | Commonly Considered Architecture | Trade-off |
|---|---|---|
| RPO of several hours, RTO of many hours | Backup/restore, cold standby cluster | Lower cost, slower recovery |
| RPO of a few minutes, RTO of tens of minutes | Warm standby + asynchronous mirroring | May lose unreplicated data |
| Very low RPO, RTO of a few minutes | Hot standby, continuous replication, automated cutover | High cost and complexity |
| Near-zero RPO | Synchronous mechanism with acks across failure domains or custom application design | High latency, requires handling consistency and partial failures |

Apache Kafka's internal replication between brokers in one cluster and MirrorMaker 2 between two clusters are two different mechanisms. MirrorMaker 2 typically operates asynchronously; it does not inherently guarantee zero data loss if the primary is abruptly lost before records are replicated.

Do not claim zero RPO simply because replication factor 3 is configured or MirrorMaker 2 is running. Replication factor protects replicas within the same cluster; multi-cluster RPO must be measured at the target cluster.

To approach zero RPO, applications can acknowledge events only after data is durably written across multiple failure domains. However, dual-writing to two Kafka clusters is not an atomic transaction: one cluster may commit while the other times out. This design requires idempotency, reconciliation, fencing, and rules for handling partial success; it cannot be called zero RPO simply because the producer sends twice.

## 4. Failure Domains and Two-Cluster Architecture

Two DR clusters only provide value when they do not depend on a single shared failure domain. If both clusters share a region, network backbone, identity provider, KMS, or storage control plane, a regional outage can take down both.

~~~mermaid
flowchart LR
    subgraph RegionA[Region A - Primary]
        P[Producers] --> K1[Kafka Cluster A]
        K1 --> C1[Consumers A]
        K1 --> MM[MirrorMaker 2]
    end
    MM -->|Async replication| K2[Kafka Cluster B]
    subgraph RegionB[Region B - DR]
        K2 --> C2[Standby Consumers]
        K2 --> S[Schema / Connect / Streams dependencies]
    end
    DNS[Traffic routing / service endpoint] -. failover .-> P
~~~

Components that must be accounted for in DR:

- Kafka brokers and KRaft controller quorum in an independent region.
- MirrorMaker 2 or supported replication mechanism.
- Compatible topics, partition counts, replication factors, cleanup policies, and retention.
- Schema Registry or schema service along with schema subjects/compatibility.
- ACLs, principals, certificates, secrets, and KMS key policies.
- Producer/consumer configurations and endpoint discovery.
- Kafka Connect connector configs, offsets, status, and external systems.
- Kafka Streams application IDs, changelog/repartition topics, and state recovery.
- Monitoring, alerting, DNS/service discovery, CI/CD, and runbooks.

Do not copy the primary's raw log directory or metadata directory to DR as a way to create a second cluster. Independent clusters have separate cluster identities and storage; data is transferred via replication or appropriate backup/restore procedures.

## 5. Choosing Active-Passive or Active-Active

### 5.1. Active-Passive

The primary receives writes and serves production. The DR cluster receives topic copies, maintains necessary consumer offsets/checkpoints, and waits to be promoted.

Advantages:

- Easy to designate one location as the main write source.
- Reduces event conflicts and simplifies per-key ordering.
- Failover can be controlled via a clear procedure.
- Suits systems requiring low RPO while accepting DR standby.

Trade-offs:

- DR capacity may sit idle during normal operations.
- Must test promotion, consumer offsets, and dependencies before an incident happens.
- RPO depends on replication lag at the time the primary is lost.

### 5.2. Active-Active

Both regions accept writes. Applications need event routing rules, data ownership, conflict handling, and replication loop prevention.

Advantages:

- Can serve users close to multiple regions.
- Capable of continuing to receive events in the surviving region.
- Utilizes infrastructure in both locations.

Trade-offs:

- The same entity can be updated simultaneously in both places.
- Global ordering is not guaranteed across clusters.
- Replication loops and duplicate events must be handled.
- Conflict resolution usually has to live in the business layer.
- Failback is more complex because both sides may have received new data.

Active-active does not automatically create a global Kafka log. Kafka guarantees ordering within one partition of one cluster; it does not provide total ordering across two independent clusters.

| Criterion | Active-passive | Active-active |
|---|---|---|
| Primary write location | Single cluster | Multiple clusters |
| Conflicts | Fewer, easier to control | Requires business-level resolution |
| Ordering | Easy to preserve per key at primary | No global ordering |
| Failover | Promote DR and fence primary | Reroute traffic and handle two data streams |
| Operations | Simpler | More complex |
| Use cases | Core transactions, order, payment events | Global ingestion, telemetry, regional workloads |

If the business does not yet have explicit conflict resolution, active-passive is usually easier to operate and verify RPO/RTO for.

## 6. Cross-Cluster Replication with MirrorMaker 2

MirrorMaker 2 (MM2) is a Kafka Connect-based toolkit for replicating topics between Kafka clusters. It includes connectors for source, checkpoint, and heartbeat; it can replicate records, track consumer group checkpoints, and provide information for offset translation.

| Component | Role |
|---|---|
| MirrorSourceConnector | Reads source topics and writes records to the target cluster |
| MirrorCheckpointConnector | Emits checkpoints mapping consumer group offsets |
| MirrorHeartbeatConnector | Emits heartbeats to monitor connectivity/replication |
| Offset-syncs topic | Stores mappings from source offsets to target offsets |
| Checkpoints topic | Stores consumer group checkpoints |
| Heartbeat topic | Proves the replication flow is still active |

MM2 replicates records per partition and can name target topics according to the replication policy. The default replication policy typically prepends the source cluster alias to the target topic name, e.g., `primary.orders.events`. This helps distinguish the source and reduce loop risks. If using `IdentityReplicationPolicy` to keep topic names identical, routing and loop prevention must be designed very carefully.

### 6.1. Active-Passive MM2 Configuration Example

Minimal `connect-mirror-maker.properties` example for one-way `primary` to `dr`:

~~~properties
clusters = primary, dr

primary.bootstrap.servers = kafka-a1.example.internal:9093,kafka-a2.example.internal:9093
dr.bootstrap.servers = kafka-b1.example.internal:9093,kafka-b2.example.internal:9093

primary->dr.enabled = true
primary->dr.topics = orders.events,payments.events,inventory.events
primary->dr.groups = orders-service,payments-service

replication.factor = 3
checkpoints.topic.replication.factor = 3
heartbeats.topic.replication.factor = 3
offset-syncs.topic.replication.factor = 3

primary->dr.emit.heartbeats.enabled = true
primary->dr.emit.checkpoints.enabled = true
primary->dr.sync.group.offsets.enabled = true
~~~

This is an example to learn the structure, not a complete production file. You must add security properties for each cluster, connector worker settings, converters, topic filters, replication policy, task parallelism, config topics, and version-specific settings. Property names and group offset sync behavior must be verified against the exact Kafka version deployed.

When `sync.group.offsets` is enabled, MM2 can sync group offsets only under the connector's operating conditions; an active group on the target may not be overwritten. Checkpoints remain data for translating offsets, not proof that every record before that offset has been replicated. Always verify the behavior of the running version and do not use this feature as a substitute for a rehearsed offset recovery procedure.

Run MM2 with the script included in the Kafka distribution:

~~~bash
connect-mirror-maker.sh connect-mirror-maker.properties
~~~

Deploy MM2 workers in an appropriate failure domain and monitor connector/task state, replication throughput, lag, and source/target errors. MM2 does not automatically replicate all cluster configurations, ACLs, broker settings, KRaft metadata, or all application dependencies.

## 7. Offset Translation and Consumer Recovery

An offset is a position in a partition's log belonging to one cluster. When MM2 replicates records, the target cluster has its own log and target offsets may differ from source offsets because records are filtered, topics are created at different times, or replication starts from a specific offset.

Do not take the primary's consumer offset and use that exact number as the DR offset. For example, a consumer group that committed offset 12000 on the primary does not mean offset 12000 on DR represents the same record.

MM2 uses offset-syncs and checkpoints to map source/target offsets. During DR:

1. Identify the group's latest checkpoint on the target cluster.
2. Check whether the group has active members on the target cluster.
3. Convert the source offset to a target offset using the appropriate checkpoint/translation mechanism.
4. Confirm the target offset does not exceed the log end offset and lies within the retention window.
5. Account for potential duplicates or gaps at the replication boundary.
6. Start production consumers only after cutover is approved.

If there is no reliable offset mapping, choose a deliberate reset policy. `earliest` can replay many records and create duplicates; `latest` can skip records that existed before the consumer started. Do not let `auto.offset.reset` decide on behalf of your DR plan.

Checkpoints are typically emitted periodically, so consumer positions in DR can be older than the primary state. Data RPO and consumer progress RPO are two related but distinct issues: records may have arrived at DR while the group checkpoint has not yet been synced.

If you must reset manually, the offset entered into the admin command must be the translated offset of the topic/partition on the target cluster, not the primary offset. Check the target topic name under the replication policy; for instance, the topic may have the `primary.` prefix. Test the reset in staging first, back up old offsets, and run only on a stopped group.

## 8. Measuring Replication Lag and Confirming RPO

Do not just check whether MM2 connectors are in `RUNNING` state. Running connectors can still lag by many minutes or fail to replicate certain topics due to filters, ACLs, or serialization errors.

Monitor:

- Source record rate and target record rate per topic/partition.
- Replication latency/record age.
- Offset-sync/checkpoint freshness.
- Heartbeat age.
- Connector/task state and error counts.
- Target topic partition count, leader, ISR, and log end offset.
- End-to-end canary events from source to target.

JMX metric names depend on Kafka version, connector, and monitoring reporter. Use the metric reference for your exact version; dashboards should include both record/offset lag and record-age time lag.

Example alerting rules:

| Signal | Alert | Action |
|---|---|---|
| Heartbeat not reaching DR | Exceeds defined threshold | Check network, connectors, and brokers |
| Replication record age | Exceeds RPO budget | Prioritize lag resolution; evaluate whether to continue primary writes |
| Checkpoint too stale | Exceeds consumer recovery threshold | Prepare offset translation/replay |
| Insufficient target ISR | DR replicas not safe | Fix DR cluster before declaring readiness |
| Connector task FAILED | Some topics/partitions are not replicating | Inspect specific error and confirm affected data scope |

Example: the RPO target is 5 minutes, yet the newest record age in DR is already 4 minutes 30 seconds. The system has only 30 seconds of RPO budget left; this should be a critical alert rather than waiting until lag crosses 5 minutes to act.

## 9. What Needs to Be Prepared in the DR Cluster

Before an incident happens, the target cluster must be provisioned and verified:

- Brokers/controllers have enough capacity to accept production traffic.
- Topics have appropriate partition count, replication factor, cleanup policy, and retention.
- Required internal application topics are created and properly protected.
- ACLs, service principals, SCRAM/OAuth credentials, certificates, and truststores are ready.
- Schema Registry/schema subjects and compatibility modes are synced.
- If payloads contain schema IDs in wire format, schemas and ID mappings must be resolvable in DR; replicating Kafka records alone is insufficient.
- Consumer group offsets/checkpoints can be translated to target offsets.
- Kafka Connect connector plugins, configs, secrets, and external endpoints are ready.
- Kafka Streams state/changelog/repartition topics can be recovered.
- Monitoring, alerts, dashboards, and incident channels operate independently of the primary region.
- DNS/service endpoints and network policies allow cutover.

Do not assume MM2 will copy all the components above. In particular, schema registry, ACLs, quotas, broker configs, connector secrets, and KRaft metadata need separate plans.

## 10. Scenario 1: Single Broker Failure

If one broker in the primary cluster fails while the cluster still retains controller quorum and ISR replicas:

1. Check the broker failure and partition leader elections.
2. Confirm there are no offline partitions or unexpected ISR losses.
3. Wait for replicas to catch up or replace the broker per the cluster operations runbook.
4. Check producer errors/retries, consumer lag, and under-replicated partitions.
5. Confirm MM2 is still replicating to DR.

This is normally not a reason to fail over to DR. Multi-cluster failover has a larger blast radius and can complicate data being processed normally by the primary.

If a broker failure causes partitions to go offline due to replication factor 1 or all replicas sharing a failure domain, assess incident severity and recover the cluster per the runbook. DR is promoted only when the primary truly cannot recover within RTO or upon an incident commander's decision.

## 11. Scenario 2: Loss of Entire Primary Cluster or Region

This is the classic active-passive DR situation.

### Failover procedure

1. **Declare incident:** confirm cluster/region loss and activate DR under proper authority.
2. **Assess replication point:** check heartbeats, replication lag, checkpoints, and the latest records in DR.
3. **Fence primary:** prevent producers, consumers, and operators from writing/reading on the old primary path; isolate networks/credentials or use prepared fencing mechanisms.
4. **Promote DR:** verify target topics, partitions, ISR, ACLs, schemas, and dependencies are healthy.
5. **Translate offsets:** determine target offsets for each consumer group; document the reset plan.
6. **Cut over producers:** update bootstrap endpoints/secrets/configs so producers write only to DR.
7. **Start consumers:** start consumers in dependency order, beginning with the most critical groups.
8. **Validate:** verify canary events, business invariants, duplicates/gaps, and downstream side effects.
9. **Scale:** increase consumer/broker capacity for production load.
10. **Communicate:** record actual RPO/RTO and communicate service status.

### Non-negotiable conditions

- Do not promote DR without knowing whether the primary is still accepting writes.
- Do not allow producers to send simultaneously to both old primary and DR in an active-passive model.
- Do not start consumers before an offset strategy is decided.
- Do not declare RPO met based solely on heartbeats; inspect record/offset evidence.
- Do not forget databases, schema services, Connect sinks, and downstream services.

## 12. Fencing and Split-Brain Prevention

Fencing consists of measures to prevent the old cluster from continuing to accept writes after DR is promoted. If the old primary only lost connectivity from operators while remaining reachable by some producers, both clusters could accept events concurrently and create split-brain at the business layer.

Fencing layers that can be combined:

- Network isolation: block producers and consumers from reaching the old primary.
- Credential fencing: revoke or disable old principals; use separate credentials for DR.
- Endpoint fencing: update service discovery/DNS, though never treat DNS as the sole safeguard.
- Application fencing: producers check an active-cluster lease/epoch before writing.
- Operational fencing: the incident commander explicitly declares which cluster is writable and locks out-of-process promotion permissions.

An advanced design may use an epoch/leader token issued by an independent coordination system. Producers can write only while the epoch remains valid; stale epochs are rejected after failover. A Kafka cluster by itself does not provide a global writer lease across multiple independent clusters.

Fencing must be verified in practice. DNS cutovers can be cached; running producer processes can retain bootstrap metadata; old credentials may not yet be revoked. Verify that no write traffic reaches the primary before opening DR to production.

After promoting DR, stop or disable the old `primary -> DR` MM2 direction per the runbook to prevent old connectors from continuing to run unexpectedly. Only enable the `DR -> primary` direction during failback once loop prevention and a clear source of truth are planned.

## 13. Scenario 3: Accidental Topic or Record Deletion

MirrorMaker 2 replicates data changes from source to target. If an operator deletes a topic or a producer emits erroneous tombstone/delete events, those changes can replicate to DR. Therefore, a DR mirror does not replace backups.

Procedure:

1. Stop the deletion operation or the faulty producer.
2. Identify affected topics/partitions, timestamps, scope, and data types.
3. Check whether data still exists in retention, backups, object storage, or immutable archives.
4. Pause relevant replication if defined in the runbook and safe to do so; avoid propagating further destructive actions.
5. Restore into a new topic or isolated cluster for inspection.
6. Verify record counts, schemas, keys, offsets, and business invariants.
7. Plan replay/migration to the serving topic.
8. Reopen producers/consumers only after confirming the authoritative data source.

Do not recover by creating a topic with the same name and assuming old offsets will continue. A new topic has its own log/offsets; consumer offsets, ordering, and idempotency must be handled explicitly.

## 14. Scenario 4: Data Corruption or Semantically Wrong Events

Replication copies bytes that are valid under the Kafka protocol without knowing whether events are semantically valid. If a producer emits wrong events, malformed payloads, or data encrypted with the wrong key, DR can receive the same bad data.

Measures:

- Schema validation and compatibility checks before production.
- Unique event IDs and idempotency keys to detect duplicates/replays.
- Business validation and invariant checks in consumers.
- Quarantine topics or DLTs with separate ACLs/retention.
- Immutable backups or archives isolated from application write permissions.
- Ability to replay from an authoritative source after fixing logic.
- Auditing producer deployments and schema changes.

If corruption has already been replicated, failing over to DR does not fix the data. You must identify the last known good point and recover from backup/immutable archive or regenerate events from the source of truth.

## 15. Scenario 5: Credential Compromise or Ransomware

If operator or service credentials are leaked, an attacker can delete topics, alter ACLs, publish forged data, or disrupt replication. If primary and DR share credentials/admin privileges, an attacker can destroy both locations.

Designs to reduce blast radius:

- Separate principals for MM2 source and target; permissions strictly scoped to reading source/writing target.
- Application principals have no cluster admin or topic deletion permissions.
- DR admin credentials stored in an independent secret manager.
- Backups/immutable archives deny write/delete permissions to application principals.
- ACL changes are audited and alerted.
- KMS keys and certificates have separate permissions, avoiding unnecessary shared secrets.
- Separate administrative network paths from the data plane.

When compromise is suspected:

1. Trigger a security incident and identify affected principals/credentials.
2. Fence compromised credentials and sessions.
3. Assess ACLs, topic configs, deletions, producer events, and replication changes.
4. Preserve audit logs and evidence.
5. Isolate DR/backups from compromised principals.
6. Select the last verified clean recovery point.
7. Rotate credentials, validate the cluster, and only then allow traffic.

Do not promote a mirror if you have not verified that target data has not been tainted by replicated destructive changes from the attacker.

## 16. Scenario 6: MM2 or Replication Network Disruption

If the primary remains operational while MM2 stops, the primary continues receiving records while DR falls behind. You should not automatically fail over to DR because doing so could violate RPO.

Sequence:

1. Inspect Connect workers, connector/task states, and logs.
2. Check network, DNS, TLS/SASL, source/target ACLs, and quotas.
3. Check source/target topic existence, partition mappings, and storage.
4. Recover connectors/tasks and observe replication lag decreasing.
5. Verify checkpoints and offset-syncs resume updating.
6. Emit canary events and confirm delivery to DR.
7. Close the incident only when lag is back within the RPO budget.

If lag exceeds RPO for a prolonged period, record the RPO breach and decide whether to throttle/pause producers, reduce write scope, or accept the risk per business policy. Do not automatically stop all production producers unless policy requires it.

## 17. Failback: Returning to Primary After Recovery

Failback is usually harder than failover. Once DR is promoted, DR may have received new events that the old primary lacks. You cannot simply power the primary back on and flip DNS back.

Active-passive procedure:

1. Keep DR as the primary writer after service is restored.
2. Recover the old primary as an independent cluster, preventing producers from writing to it.
3. Check metadata, versions, broker capacity, topic configs, ACLs, schemas, and dependencies.
4. Configure replication of new data from DR back to the recovered primary.
5. Ensure there are no replication loops; configure appropriate connectors/filters/policies.
6. Wait for data and checkpoints to catch up, checking for duplicates/gaps.
7. Rehearse consumer offset translation and verify target offsets.
8. Schedule a maintenance window and fence writers on DR at the cutover point.
9. Switch producers to the synced primary.
10. Start consumers, verify end-to-end events, and only then mark the primary as operating normally.
11. Restore the `primary -> DR` replication direction and re-verify.

Do not delete DR data or reverse replication direction before clearly identifying the source of truth. If returning to the old primary is unnecessary, you can keep DR as the long-term new primary and provision another standby cluster elsewhere.

## 18. Consumer Offsets, Duplicates, and Exactly-Once

Kafka's exactly-once semantics are scoped within a single cluster and the transactions/partitions managed by Kafka. MirrorMaker 2 does not create an atomic transaction across two clusters. During failover, duplicates or a range of records requiring replay can occur because replication and checkpoints are not synchronized at the exact same instant.

Design consumers to tolerate replay:

- Use stable event IDs across replication.
- Record idempotency keys in a database/outbox or deduplication store.
- Commit offsets only after business side effects are confirmed.
- Be able to replay a specified offset range.
- Monitor duplicate rates and business invariants.
- For transactional consumers/producers, redefine `transactional.id` and producer identities on DR; never share active identities across two clusters.

Do not promise end-to-end cross-cluster exactly-once merely by setting `enable.idempotence=true` or `processing.guarantee=exactly_once_v2`. These are mechanisms with specific scopes, not a distributed transaction between two Kafka clusters.

## 19. Kafka Connect and Kafka Streams in DR

### Kafka Connect

Connectors require:

- Compatible plugins/JARs at matching versions.
- Connector configs, secrets, and external endpoints.
- Config, offset, and status backing topics per the deployment design.
- Procedures preventing two connectors from writing duplicate side effects during failover.
- Source offsets/positions compatible with systems outside Kafka.

Do not automatically start source connectors on both primary and DR if the source system does not support active-active or lacks a deduplication mechanism. For sink connectors, avoid having two clusters write to the same destination without an idempotent sink.

Kafka Connect's config/offset/status backing topics are tied to the worker cluster and must not be considered DR-ready merely because MM2 is replicating business topics. Prepare worker clusters, connector configs, secrets, and source offsets via a separate procedure; never start the same source connector in two places if there is a risk of duplicate reads or repeated side effects.

### Kafka Streams

Kafka Streams can rebuild state by re-reading input and changelog/repartition topics. In DR:

- Replicate input topics and required changelog/repartition topics per design.
- Check `application.id`, state directories, and topology versions.
- Determine whether state stores can be rebuilt or need separate snapshots.
- Do not let two clusters run the same logical application and write side effects to one database without fencing/idempotency.
- Measure state restore time to include it in RTO.

Local state stores are not automatically copied by MirrorMaker 2. Changelog topics are an important recovery source, but do not replace all backup requirements of a stateful application.

## 20. Protecting the DR Cluster and Backups

The DR cluster needs production-grade security:

- TLS/SASL and least-privilege ACLs.
- MM2 principals read only required source topics and write only required target resources.
- Target credentials separated from primary admin credentials.
- Independent audit logs and alerts.
- Verified disk encryption, backups, and retention.
- DR endpoints kept private if public access is unnecessary.
- Schemas, KMS, and secrets replicated/accessible in the DR region.

Backup differs from replication:

| Replication | Backup |
|---|---|
| Maintains near real-time data | Maintains point-in-time copies |
| Serves fast failover | Serves historical recovery |
| Can replicate deletions/corruption | Can retain clean copies from before the incident |
| Often shares schema and topic lifecycle | Can be immutable/offline with long retention |
| RPO depends on replication lag | RPO depends on backup/archive schedule |

Good DR design usually requires both replication and backups/immutable archives, especially against accidental deletion, ransomware, and logical corruption.

## 21. DR Drills and Periodic Testing

Actual RPO/RTO cannot be known from architecture diagrams alone. You must conduct timed drills with data verification.

Drill exercises:

1. Shut down a broker and confirm it is an intra-cluster incident without triggering a false failover.
2. Perform a controlled stop of an MM2 connector, measuring lag growth and catch-up time.
3. Simulate network loss between primary and DR.
4. Promote DR in staging, testing offset translation and duplicates.
5. Fence the primary and prove no write traffic remains.
6. Fail back according to the defined procedure.
7. Restore a deleted topic from backup/immutable archive.
8. Run a credential compromise tabletop exercise.
9. Start Kafka Connect/Streams on DR and measure state recovery.

Each drill must record:

- Target RPO and observed RPO.
- Target RTO and observed RTO.
- Replication lag at the time of failover.
- Count of duplicate, missing, or replayed events.
- Consumer offset mapping accuracy.
- Business validation results.
- Slow manual steps and automation actions.
- Owners and deadlines for discovered gaps.

## 22. Example RPO and RTO Budget Calculation

Suppose a system sets:

- Target RPO: 5 minutes.
- Target RTO: 30 minutes.
- Heartbeat interval: 1 minute.
- Replication lag alert: 2 minutes.

During a drill, the newest record on DR lags 90 seconds behind primary when the incident starts. Processing times:

| Phase | Duration |
|---|---:|
| Detect | 2 minutes |
| Decision | 3 minutes |
| Fence primary | 4 minutes |
| Promote and verify DR | 5 minutes |
| Offset translation and client cutover | 6 minutes |
| Business validation | 4 minutes |
| **Total RTO** | **24 minutes** |

Drill results:

- Observed RPO: 90 seconds, meeting the 5-minute target.
- Observed RTO: 24 minutes, meeting the 30-minute target.
- RTO has 6 minutes of headroom remaining; keep it for real-world variance.

These numbers illustrate the calculation method, not default Kafka or MirrorMaker 2 performance. Each organization must measure on its own topology, load, and procedures.

## 23. Lab: Building Active-Passive DR and Rehearsing Failover

### Step 1: Prepare two clusters

Create primary and DR in two independent environments. Each cluster has a KRaft quorum, sufficiently provisioned brokers, secure listeners, and an `orders.events` topic. Do not share storage directories or cluster identities.

### Step 2: Generate test data

Have producers send events with `eventId`, `occurredAt`, and a business sequence. Keep a log of acknowledged events on primary for reconciliation.

### Step 3: Configure MM2

Run MM2 `primary -> DR`. Monitor heartbeats, source/target record rates, checkpoints, and replication lag. Confirm canary events appear on DR.

### Step 4: Run consumers on primary

Have a consumer group read the primary topic and commit offsets. Enable checkpoints/offset sync. Verify the target has corresponding checkpoints and note the latency.

### Step 5: Simulate an outage

Stop producer traffic to primary and simulate primary unavailability. Never allow both primary and DR to accept writes simultaneously. Record the last replicated record.

### Step 6: Promote DR

Fence primary, translate consumer offsets to target offsets using appropriate checkpoints, update producer endpoints, and start consumers on DR. Send new canary events and verify end-to-end.

### Step 7: Measure RPO/RTO

Compare the last sequence/event ID on primary and DR before the outage; measure the time from incident start until DR successfully processes new events. Record duplicates, missing events, and replays.

### Step 8: Fail back

Keep DR as writer while recovering primary. Replicate `DR -> primary`, wait for catch-up, fence DR at cutover, switch endpoints, and verify consumer offsets.

### Step 9: Write a drill report

Document actual RPO/RTO, lag, offset translation errors, unready dependencies, and needed improvements.

## 24. DR Design and Operations Checklist

### Design

- Per-business-stream RPO/RTO defined.
- Primary and DR reside in independent failure domains.
- Clear decision between active-passive or active-active.
- Replication scope covers required topics and partitions.
- Topic configs, schemas, ACLs, credentials, and dependencies prepared in DR.
- Consumer offset translation has a strategy and testing.
- Fencing exists to prevent split-brain.
- Backups/immutable archives exist alongside replication.
- Capacity exists for DR to take production load.

### During normal operations

- MM2/replication connectors/tasks are healthy.
- Replication lag is within the RPO budget.
- Heartbeats and checkpoints are updating.
- Target ISR and disk capacity meet requirements.
- Alerts exist for lag, task failure, target unavailability, or stale checkpoints.
- Backup restores are tested periodically.

### During failover

- Incident declared by proper authority.
- RPO at incident time estimated.
- Primary fenced before DR accepts writes.
- Offsets translated rather than copying raw offset numbers.
- Producers/consumers/Connect/Streams switched to DR.
- Canary events and business invariants verified.
- Actual RPO/RTO recorded.

### During failback

- DR continues as source of truth while primary recovers.
- Reverse replication and loop prevention configured.
- Offsets and data have caught up.
- Cutover point and fencing clearly defined.
- Consumer, connector, and stream states verified.
- Standard replication direction re-established after cutover.

## 25. Key Takeaways

| Concept | Key Point |
|---|---|
| RPO | Maximum acceptable data loss |
| RTO | Maximum acceptable time to restore service |
| Active-passive | One primary writer, DR standby |
| Active-active | Multiple writers, requires conflict resolution |
| MirrorMaker 2 | Replicates records and checkpoints across Kafka clusters |
| Offset translation | Maps log positions, does not copy raw offsets |
| Fencing | Prevents old primary from continuing to write after failover |
| Failback | Reverse data sync and controlled writer switch |
| Backup | Protects against logical deletions/corruption that mirrors may replicate |
| DR drill | Measures actual RPO/RTO and exposes gaps |

RPO/RTO are meaningful only when measured and rehearsed. MirrorMaker 2 helps maintain a near real-time copy, but does not replace fencing, offset translation, backups, or failover/failback procedures. Choose an architecture matching your data value, know the source of truth at all times, and verify both clusters and business flows before declaring DR ready.

## 26. References

- Apache Kafka – [MirrorMaker 2](https://kafka.apache.org/42/documentation/#georeplication)
- Apache Kafka – [MirrorMaker 2 Configuration](https://kafka.apache.org/42/documentation/#georeplication)
- Apache Kafka – [Kafka Connect](https://kafka.apache.org/42/documentation/#connect)
- Apache Kafka – [Consumer Configs](https://kafka.apache.org/42/configuration/consumer-configs/)
- Apache Kafka – [Operations and Monitoring](https://kafka.apache.org/42/operations/monitoring/)
