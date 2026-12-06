# Multi-Cluster Kafka Failover, Failback, and Recovery Drills

In the **KAFKA** module, learners build event streaming systems with Apache Kafka, understanding topics, partitions, offsets, producers, consumer groups, replication, and KRaft; implementing Java/Spring Kafka event streams, handling retries, ordering, and transactions; integrating Kafka Connect/Streams; and then monitoring, tuning, and recovering clusters. This lesson guides designing disaster recovery across multiple Kafka clusters, executing failover when the primary cluster suffers an outage, failing back once the primary site recovers, and running drills to prove achievable RPO/RTO.

A Kafka cluster with a high replication factor can still lose availability when an entire region, network zone, or control plane fails. Replication between brokers in the same cluster protects against certain broker failures; it does not replace disaster recovery across independent clusters. With multi-cluster architectures, data is typically replicated asynchronously, so the DR cluster can lag behind the source cluster. Failover plans must account for replication lag, acceptable data loss, how consumer offsets are migrated, and how the old cluster is prevented from continuing to accept writes.

## 1. Learning Objectives

After this lesson, you can:

- Distinguish broker replication within one cluster from replication across multiple clusters.
- Choose active-passive, active-active, or multi-region models based on business requirements.
- Define RPO, RTO, failure domains, and failover trigger conditions.
- Explain MirrorMaker 2 (MM2), `MirrorSourceConnector`, `MirrorCheckpointConnector`, and `MirrorHeartbeatConnector`.
- Configure a one-way replication flow between primary and DR.
- Monitor heartbeats, checkpoints, replication lag, and Kafka Connect status.
- Understand remote topic naming and consumer offset translation.
- Prepare topics, ACLs, secrets, schemas, Connect, and applications in DR.
- Execute failover with fencing to avoid split-brain.
- Switch producers, consumer groups, and downstream services to DR.
- Execute failback using a controlled reverse-synchronization plan.
- Handle duplicates, replays, ordering, and transaction boundaries during cluster switchover.
- Rehearse site failures, network partitions, lag exceeding RPO, and service restoration.
- Measure actual results and update runbooks after each drill.

## 2. Why Are Multiple Kafka Clusters Needed?

Replication factor and ISR protect data within the scope of one Kafka cluster. If a broker fails, a follower replica can be elected leader when conditions are met. However, when the entire cluster or site becomes unreachable, all replicas within that cluster may lose availability simultaneously.

A DR cluster in an independent region or fault domain helps the organization keep processing events when primary is disrupted. To make that possible, DR needs sufficiently fresh data, compatible topics and security policies, applications able to connect, and an explicit write-ownership transition procedure.

### 2.1. Failure Domains

| Failure domain | Example | Countermeasure |
|---|---|---|
| Process | Kafka broker crash | Broker restart, replica leader election |
| Host | Server or disk failure | Replicas on other brokers |
| Rack/AZ | Switch or availability zone loss | Rack-aware replica placement |
| Region/site | Power, network, or cloud region outage | DR cluster in an independent region |
| Network | Primary and DR cannot communicate | Replication monitoring, fencing, and failover decision |
| Identity/control plane | IAM, DNS, certificate, or controller dependency failure | Independent DR identities, secrets, and management paths |
| Operator error | Topic deletion, bad config, revoked credentials | Metadata/config backups, auditing, and data recovery procedures |

Multi-cluster DR primarily addresses cluster/site-level failures and certain operational errors. It does not automatically protect against valid applications writing bad data that subsequently replicates to DR. For logical errors or accidental deletions, add backups, retention, immutable archives, or dedicated data recovery workflows.

## 3. Defining RPO and RTO

RPO and RTO are two distinct objectives:

- **RPO (Recovery Point Objective):** maximum amount of data the business accepts losing, usually expressed in data time.
- **RTO (Recovery Time Objective):** maximum duration from service disruption until service is restored to the defined level.

Example:

- Target RPO: at most 60 seconds of data.
- Target RTO: restore event ingestion and processing within 15 minutes.

These are system objectives, not default guarantees of Kafka or MirrorMaker 2.

### 3.1. RPO Depends on Replication Lag

MM2 copies records asynchronously. When primary writes a record and acknowledges the producer, that record is not guaranteed to have reached DR yet.

Therefore:

- `acks=all` confirms against the source cluster's ISR.
- Producer idempotence protects producer retries within the corresponding producer session/cluster semantics.
- Transactional producers provide transactions within the cluster the producer connects to.
- None of those mechanisms automatically turns MM2 into synchronous cross-cluster replication.

If replication lag is 20 seconds when primary is lost, the final data may not yet appear on DR. Actual data loss also depends on failure timing, replication rate, in-flight records, and how the cutover point is determined.

### 3.2. RTO Encompasses Multiple Steps

RTO is not just broker startup time. It can include:

1. Detecting and confirming the incident.
2. Deciding to activate DR.
3. Fencing primary or verifying primary has been isolated.
4. Checking the DR cluster and replication state.
5. Preparing topics, ACLs, schemas, and application configs.
6. Switching producer/consumer endpoints.
7. Restoring or translating consumer offsets.
8. Validating data and downstream side effects.
9. Reopening traffic and monitoring SLOs.

Measure each step's duration during drills to identify which phase dominates RTO.

### 3.3. Example Target Matrix

| Workload | Target RPO | Target RTO | Recovery Style |
|---|---:|---:|---|
| Payment events | 30 seconds | 10 minutes | Priority DR, strict data verification |
| Order events | 60 seconds | 15 minutes | Active-passive |
| Audit events | 5 minutes | 60 minutes | DR plus supplemental archive |
| Telemetry | 15 minutes | 2 hours | Partial data loss acceptable |

Values must be agreed upon by business and system owners. Never apply one blanket RPO/RTO across all topics if the consequences of losing data differ.

## 4. Choosing a Multi-Cluster Topology

### 4.1. Active-Passive

Primary accepts writes and serves primary consumers. DR receives data copies, but does not normally serve the same primary write business flow.

Advantages:

- Easy to determine the authoritative cluster.
- Reduces write conflicts.
- Easier to model failover/failback.
- Fits many systems needing a single source of truth per domain.

In return, DR may sit underutilized and requires drills to ensure endpoints, capacity, credentials, and applications remain ready.

~~~mermaid
flowchart LR
    APP[Producers and consumers] --> P[(Primary Kafka)]
    P -->|Async replication| MM2[MirrorMaker 2]
    MM2 --> D[(DR Kafka)]
    D -. Standby .-> DRAPP[Standby applications]
~~~

### 4.2. Active-Active

Both clusters accept writes for different streams or data regions. Applications can serve closer to users or continue operating independently in each region.

Advantages:

- Utilizes both regions.
- Reduces latency for local workloads.
- Can increase availability when domain ownership is well partitioned.

Risks:

- Both clusters can receive events for the same entity.
- No global ordering across the two clusters.
- Duplicates or conflicts require business-layer handling.
- Replication loops and remote topic naming must be explicitly designed.
- Failover may mean shifting domain ownership rather than merely swapping bootstrap servers.

If active-active is needed, partition ownership by tenant, entity, or region. Avoid letting two independent clusters arbitrarily write to a stream requiring global ordering.

### 4.3. Hub-and-Spoke or Multiple DR Regions

A central cluster can replicate to multiple DR regions or sites with different recovery objectives. This increases resilience, yet also raises replication traffic, Connect costs, and loop-control complexity.

Each replication edge needs an owner, data direction, topic allowlist, group policy, lag alerts, and a runbook.

## 5. MirrorMaker 2 Components

MirrorMaker 2 is a Kafka Connect-based Kafka replication toolkit. It consists of cooperating connectors:

| Component | Role |
|---|---|
| `MirrorSourceConnector` | Reads topics on source cluster and writes copies to target cluster |
| `MirrorCheckpointConnector` | Emits checkpoints mapping consumer group offsets between source and target |
| `MirrorHeartbeatConnector` | Emits heartbeats to observe connectivity and latency between clusters |
| MirrorMaker process | Orchestrates connectors and replication configuration |

MM2 usually runs inside Kafka Connect workers. Workers need access to both source and target, dedicated identities, and sufficient capacity for source fetches, target produces, checkpoints, and heartbeats.

### 5.1. Source Connector Flow

`MirrorSourceConnector` reads records from source topics and publishes them to remote topics on the target. By common default, remote topics are named as `sourceAlias.topicName`, such as `primary.orders`.

This distinguishes local data from mirrored data. Consumers failing over to DR must know the remote topic name or follow a pre-designed replication policy.

### 5.2. Checkpoint Connector Flow

`MirrorCheckpointConnector` periodically emits checkpoints for consumer groups. Checkpoints describe the relationship between source offsets and corresponding offsets on mirrored topics.

Offsets in two clusters are not necessarily equal because of filtering, replication lag, skipped records, or differences in topic history. Never manually copy raw source offset numbers to the target assuming consumers will resume at the exact right position.

### 5.3. Heartbeat Connector Flow

`MirrorHeartbeatConnector` creates a heartbeat topic confirming the replication path remains alive and supplying latency measurement data. Stale heartbeats can indicate stopped Connect workers, network outages, authentication errors, or a target unable to receive records.

Successful heartbeats do not prove all business topics are replicating properly. You must also monitor source connector tasks, target topics, record lag, and checkpoints.

## 6. Configuring One-Way MirrorMaker 2

Illustrative configuration example for a flow from `primary` to `dr`:

~~~properties
clusters = primary, dr

primary.bootstrap.servers = primary-1.internal:9092,primary-2.internal:9092
dr.bootstrap.servers = dr-1.internal:9092,dr-2.internal:9092

primary->dr.enabled = true
primary->dr.topics = orders|payments|inventory
primary->dr.groups = orders-.*|payments-.*

replication.factor = 3
checkpoints.topic.replication.factor = 3
heartbeats.topic.replication.factor = 3
offset-syncs.topic.replication.factor = 3

primary->dr.emit.heartbeats.enabled = true
primary->dr.emit.checkpoints.enabled = true
primary->dr.sync.group.offsets.enabled = true
primary->dr.sync.group.offsets.interval.seconds = 60
~~~

This is an illustrative configuration; property names, defaults, and offset sync support must be verified against your deployed Kafka/MM2 version. Security settings, converters, producer/consumer properties, and Connect internal topics must be added per environment.

### 6.1. Topic and Group Allowlists

Do not replicate all topics by default if the cluster holds internal topics, test data, or topics not needing DR.

Define explicit regexes for:
- Business topics requiring protection.
- Consumer groups needing migration on failover.
- MM2 and Connect internal topics.
- Topics with specific data classifications or retention.

Do not replicate internal topics like `__consumer_offsets` as business topics. MM2 uses its checkpoint mechanism to handle group offsets; do not copy internal offsets topic contents manually.

### 6.2. Target Replication Factor

Target topics need RF matching DR's broker count, racks, and durability requirements. Never set RF=3 if the target has only two brokers. Check `min.insync.replicas`, rack awareness, retention, and disk headroom in DR.

### 6.3. Security for MM2

MM2 must authenticate and be authorized on both clusters:

- Source: permissions to read required topics and group metadata.
- Target: permissions to create/write remote topics and MM2 internal topics.
- Connect workers: permissions to manage connectors and internal config/offset/status topics.
- Network: allow connections from workers to the right broker listeners.
- TLS/SASL: protected certificates, truststores, mechanisms, and secrets.

Do not use superusers for every connector when least privilege can be granted. MM2 credentials are a vital part of the DR plan and must be tested separately.

### 6.4. Running MM2

MirrorMaker 2 can be launched via the script from the Kafka distribution:

~~~bash
connect-mirror-maker.sh mm2.properties
~~~

In production, Connect worker clusters are usually deployed in a high-availability setup. Protect the Connect REST API, internal topics, worker configs, and plugin paths. A single worker process can become a single point of failure for the replication pipeline.

## 7. Remote Topic Naming and Replication Loops

Remote topic naming identifies data's source cluster. Example:

~~~text
Source cluster: primary
Source topic: orders
Target cluster: dr
Remote topic: primary.orders
~~~

During failover, DR applications can read `primary.orders`. If you wish to keep the topic name `orders`, design the replication policy and cutover explicitly; never alter policies ad hoc during an incident.

### 7.1. `DefaultReplicationPolicy`

The default policy normally prepends the source alias to remote topic names. This distinguishes local topics from remote topics while helping identify replication paths.

### 7.2. `IdentityReplicationPolicy`

`IdentityReplicationPolicy` preserves original topic names. It can be useful when applications require unchanged topic names, yet increases the risk of confusing data origins and creating loops in bidirectional configurations.

Use it only when you have explicitly designed:
- Which cluster owns the topic.
- Which replication directions are permitted.
- How to prevent records from replicating backward.
- How to handle identically named topics existing on both clusters.
- How cutover and cutback work.

Do not enable bidirectional replication for the same set of topics merely to make two clusters "look identical."

## 8. Preparing DR Beyond Topic Data

Replicating records does not automatically make the whole application ready in DR. Related components must be prepared:

| Component | Work Required in DR |
|---|---|
| Topics | Create with proper partition counts, RF, retention, cleanup, and configs |
| ACLs | Provision principals and matching permissions |
| Users/credentials | Create or sync identities via secure workflows |
| TLS | Certificates, trust chains, DNS, and hostnames |
| Schema Registry | Replicate or provision schemas and compatibility policies |
| Kafka Connect | Workers, connector configs, plugins, and secrets |
| Kafka Streams | Application configs, `application.id`, internal topics, and state restoration |
| Consumer groups | Checkpoints and offset translation |
| Quotas | Client/user quotas suited to DR capacity |
| Monitoring | Dashboards, alerts, log pipelines, and tracing |
| Applications | DR bootstrap servers, endpoint configs, secrets, and deployments |
| Downstream DBs/APIs | Capacity, credentials, idempotency, and recovery plans |

Some MM2 versions/configurations can sync a subset of topic configs or ACLs. Do not assume all metadata, identities, secrets, schemas, and supporting services are replicated. Check version feature support, enable explicitly, and test independently.

### 8.1. Schema Registry

If events use Avro, Protobuf, or JSON Schema, DR consumers need access to compatible schemas. Depending on the product, Schema Registry may have its own replication mode or require schema export/import and subject configuration.

Check:
- Subject naming strategy.
- Schema ID mapping.
- Compatibility policy.
- Authentication/authorization.
- URLs configured in DR producers/consumers.
- Ability to read historical records after failover.

Never assume schema IDs on the target registry always match source without a mechanism guaranteeing mapping.

### 8.2. Kafka Streams

Kafka Streams local state stores are not recovered solely by mirroring input topics. Changelog and repartition topics can be replicated if included in scope, yet applications need matching `application.id`, internal topics, and state restoration.

When running the same `application.id` on the DR cluster, ensure two clusters are not concurrently processing the same ownership unintentionally. Check source topic names, internal topic names, standby tasks, and external side effects before opening traffic.

### 8.3. Kafka Connect

Connector configs, task state, secret providers, and plugins do not appear on DR just because Kafka data was mirrored. Provision worker clusters and connector configs via configuration management. Ensure sources/sinks do not inadvertently run in parallel in both regions and write duplicates to databases or external systems.

## 9. Monitoring Replication Lag

Replication lag directly impacts RPO. Monitor multiple signals rather than a single metric.

### 9.1. Signals to Monitor

- Heartbeat record age or heartbeat latency.
- Source connector task state and errors.
- Target topic record arrival rate.
- Source/target offset mappings and checkpoint freshness.
- Consumer group checkpoint lag.
- Connect worker CPU, heap, task restarts, and rebalances.
- Source fetch throughput and target produce throughput.
- Network throughput, packet loss, and authentication failures.
- Under-replicated/offline partitions on both source and target.

Exact metric names depend on Kafka/MM2 version, JMX exporter, and monitoring stack. Use metrics from your deployed connectors and dashboards.

### 9.2. Heartbeats Do Not Replace Per-Topic Lag

Heartbeats can reach the target while a specific topic is excluded, failing ACL checks, or experiencing a stopped source connector task. Therefore check:
- Topic is inside the allowlist.
- `MirrorSourceConnector` task is `RUNNING`.
- Latest records for the topic are arriving at the target.
- Offset-syncs/checkpoints are updating.
- Target topic is not under-replicated.

### 9.3. Alerting on RPO

Configure alerts aligned with business objectives:

- Warning when lag reaches a fraction of the RPO budget.
- Critical when lag exceeds RPO or heartbeats go stale past threshold.
- Alert when tasks are `FAILED`/`PAUSED` or source record progress stalls.
- Alert when target disk headroom is insufficient.
- Alert when offset checkpoints stop updating.

For instance, if RPO is 60 seconds, you might set warning at 30 seconds and critical at 60 seconds, though real thresholds must account for scrape intervals, clock skew, and lag calculation methods. Do not wait for an outage to measure replication delay.

### 9.4. Quick Checks via CLI and Connect REST

Inspect remote topic on DR:

~~~bash
kafka-topics.sh --bootstrap-server dr-1.internal:9092 --describe --topic primary.orders
~~~

Inspect consumer group on target:

~~~bash
kafka-consumer-groups.sh --bootstrap-server dr-1.internal:9092 --describe --group orders-service
~~~

Check connector/task state via Connect REST API:

~~~bash
curl -s http://connect-dr.internal:8083/connectors
curl -s http://connect-dr.internal:8083/connectors/<connector-name>/status
~~~

These commands are examples; substitute aliases, topics, groups, endpoints, and authentication for your environment. REST endpoints must be protected with TLS/authentication and accessible only from management networks. A successful describe command does not replace checking record arrivals, checkpoint freshness, and business event IDs.

## 10. Planning Failover

Failover shifts workloads from primary to DR when primary can no longer meet service requirements or faces data-loss risks exceeding thresholds.

### 10.1. Failover Triggers

Can be triggered when:
- Primary cluster or region is unavailable longer than permitted.
- Offline partitions or controller failures cause severe impact.
- Network/identity outage prevents clients from connecting.
- Projected RTO will exceed the threshold.
- A security incident forces isolating primary.
- Business continuity owner decides on a site switch.

Do not automatically fail over for a single broker restart or a few request timeouts. Distinguish recoverable local errors from site-level outages.

### 10.2. Decision Authority

The runbook must specify:
- Who detects and opens an incident.
- Who confirms primary is no longer authoritative.
- Who has authority to declare a disaster.
- Who executes fencing.
- Who switches producers/consumers.
- Who validates data and opens traffic.
- Who authorizes failback.

Without clear decision-makers, multiple teams may act simultaneously and cause split-brain.

### 10.3. Pre-Failover State

Record:
- Failure timestamp and decision timestamp.
- Last reliable replication lag.
- Heartbeat and checkpoint freshness.
- Source/target topic assignments.
- Consumer group offsets/checkpoints.
- Producer acknowledgement policies.
- In-flight records if determinable.
- Downstream database checkpoints and idempotency state.

During unplanned outages, some details may be unavailable. Record what is known, what is estimated, and the accepted actual RPO.

## 11. Fencing Primary and Avoiding Split-Brain

Before DR accepts writes, prevent the old primary from continuing to write or verify it is isolated. If primary only lost contact with operators while still serving some clients, both clusters can accept events for the same business stream.

Fencing can include:
- Shutting down producer deployments on primary.
- Revoking/disabling producer credentials or write ACLs.
- Blocking network paths to client listeners.
- Isolating primary via firewalls, routing, or cloud control plane.
- Stopping connectors/source tasks capable of emitting data.
- Using orchestration locks/leases or control-plane ownership tokens.
- Recording evidence that primary has been fenced.

Do not rely solely on changing DNS or bootstrap servers in configs. Clients may keep existing connections, DNS caches, or retry to primary. Fencing requires controls across applications, networks, and identities.

### 11.1. Split-Brain

Split-brain occurs when two clusters are treated as authoritative for the same stream and accept concurrent writes. Then:
- The same entity can acquire two diverging event sequences.
- Offsets cannot be compared directly.
- Cross-cluster ordering has no global guarantee.
- Bidirectional replication can create loops or duplicates.
- Downstream databases may receive side effects twice.

There must be one source of truth per domain in each phase. If active-active is required, ownership must be cleanly partitioned and conflict resolution designed in the business layer.

## 12. Active-Passive Failover Procedure

Sample sequence:

~~~mermaid
flowchart TD
    A[Declare disaster] --> B[Capture lag and last known state]
    B --> C[Fence primary]
    C --> D[Verify DR cluster health]
    D --> E[Check mirrored topics and checkpoints]
    E --> F[Prepare ACL, schema, secrets and app config]
    F --> G[Translate or apply consumer offsets]
    G --> H[Switch producer and consumer traffic]
    H --> I[Validate event flow and downstream effects]
    I --> J[Monitor RPO/RTO and service SLO]
~~~

### 12.1. Step 1: Declare Disaster

The incident commander confirms the trigger, scope, and acceptable RPO. Record the RTO start timestamp.

### 12.2. Step 2: Fence Primary

Isolate primary from producers and connectors capable of continuing writes. If primary is unreachable, use network/control-plane evidence to confirm status. Never open writes on DR before understanding whether primary might return.

### 12.3. Step 3: Inspect DR

Verify:
- Brokers and controller quorum are healthy.
- Remote topics exist with proper partitions/replicas.
- No offline partitions or abnormal ISR.
- Connect/MM2 is not generating uncontrolled errors.
- Schemas, ACLs, and secrets are ready.
- Target disk/network still has headroom.

### 12.4. Step 4: Choose Cutover Point

Use replication lag, heartbeats, checkpoints, and business event IDs to estimate the latest data present in DR. Never use raw source offsets as target offsets.

If a stricter RPO is needed than current lag permits, you may accept longer downtime waiting for replication catch-up or primary recovery. That is a business trade-off between availability and data loss.

### 12.5. Step 5: Consumer Offsets

`MirrorCheckpointConnector` emits checkpoints mapping source offsets to remote topics. If `sync.group.offsets.enabled` is enabled, MM2 can sync group offsets according to your deployed version's mechanism and conditions; verify target consumer groups are not active and test beforehand.

Before starting consumers on DR:
- Inspect the latest checkpoints.
- Verify target topic names.
- Determine corresponding target offsets.
- Verify group IDs and subscriptions.
- Avoid running the same group on both source and DR.
- Never reset offsets using source offset numbers without translating.

If checkpoints are missing or stale, choose replay from a safe earlier position and rely on `eventId`/idempotency to handle duplicates. For sensitive workflows, owners must approve the starting point.

### 12.6. Step 6: Switch Producers

Update bootstrap servers or service discovery to DR. Verify producers use the right local/remote topics, serializers, schema registry, security principals, and transaction settings.

Producer retries after timeouts can re-emit records where the application does not know whether the prior attempt succeeded on source. Use `eventId`/idempotency keys at the business layer so downstream detects duplicates.

### 12.7. Step 7: Open Consumers and Downstream

Start consumers after offsets and topic mappings are verified. Inspect database/API side effects, retry topics, DLTs, consumer lag, and per-key event ordering. Roll out traffic via canary if possible before switching everything.

## 13. Consumer Offset Translation and Replay

An offset is a position within one partition of a specific topic. When records are mirrored to a remote topic, target offsets do not necessarily equal source offsets.

### 13.1. Checkpoints

Checkpoints link source offsets to target offsets for a consumer group and partition. This data helps consumers resume near previously processed positions.

Checkpoints may not reflect every business side-effect state precisely. For instance, a consumer may have committed offsets after calling a database whose transaction was not persisted as intended, or side effects succeeded while the offset commit failed.

### 13.2. Controlled Offset Resets

Never run offset resets blindly using source offset numbers. When using `kafka-consumer-groups.sh`:
- Stop the consumer group on DR.
- Identify target topics/partitions.
- Determine target offsets from checkpoints/translation or replay policy.
- Dry-run if supported by the CLI.
- Back up current offsets.
- Execute with approval.
- Verify via `eventId` and business checkpoints.

Offset resets can duplicate or skip data. Avoid doing them for the first time during an outage without a rehearsed runbook.

### 13.3. Replay and Idempotency

If reliable checkpoints cannot be established, replaying from an earlier point generally reduces data-loss risk while increasing duplicates. Consumers need idempotent handling:
- Unique `eventId` per logical event.
- Inbox/deduplication table or idempotency keys.
- Database unique constraints where appropriate.
- Side effects safe to retry.
- Auditing replay requests and operators.

Replays cannot automatically undo side effects already committed downstream. Business reconciliation is required for payments, inventory, or notifications.

## 14. Transactions and Exactly-Once Boundaries

Kafka transactions are scoped within one Kafka cluster. MM2 replication does not recreate one distributed transaction spanning source cluster, target cluster, and databases.

Distinguish:
- Producer transaction commit on primary.
- Records read by `MirrorSourceConnector` and published to DR.
- Target records appearing in remote topics.
- DR consumer processing records.
- Database or external system writing side effects.

These steps do not form a single cross-cluster transaction. There can be a window where records committed on primary do not yet exist on DR. On failover, the target may contain only part of a recent transaction sequence depending on replication behavior and consumer isolation settings.

Test `read_committed`, aborted transaction behavior, and transaction IDs during cluster migration on your MM2/Kafka version. Never claim end-to-end exactly-once simply because source producers enable `enable.idempotence` or `transactional.id`.

## 15. Failback When Primary Recovers

Failback shifts workloads back to primary or designates the old primary as the new standby. It is not merely changing bootstrap servers back to old addresses.

After failover, DR may have received new events missing from primary. Switching traffic back immediately can lose or reprocess those new events.

### 15.1. Selecting the Authoritative Cluster

After the outage, determine which cluster holds the accepted data history. Normally DR actively serving remains authoritative until reverse synchronization completes.

Never let the old primary accept writes again simply because brokers booted up. Fence it from producers first or keep it in standby mode.

### 15.2. Controlled Reverse Replication

A possible procedure:
1. Keep DR serving traffic.
2. Verify the old primary is stable and security/configs are restored.
3. Configure one-way replication from DR back to primary.
4. Define explicit topic and group scopes.
5. Avoid unintended replication loops through remote topics.
6. Monitor lag until primary catches up.
7. Verify data, schemas, ACLs, and application readiness.
8. Select a cutback point.

Do not enable bidirectional replication simultaneously on the same topic set without explicit loop prevention and ownership rules. Default remote topic naming helps distinguish remote topics; still verify actual data paths.

### 15.3. Cutback

Once primary has caught up:
- Announce the cutover window.
- Stop or pause producers on DR.
- Wait for in-flight records to complete or establish the cutover boundary.
- Record final checkpoints/offsets and replication lag.
- Fence DR from new producers.
- Switch producers to primary.
- Switch consumers per verified offset mappings.
- Start consumers and verify event flows.
- Monitor duplicates, missing events, ordering, and downstream state.
- Keep DR on standby and re-establish `primary -> DR` replication.

### 15.4. Do Not Delete DR Data Too Early

Retain snapshots, audits, logs, and DR topics per retention/incident policy after cutback. Observation time is needed to catch data discrepancies or missed events. Never delete remote topics simply because applications returned to primary.

## 16. Data Validation After Failover/Failback

Confirming client connectivity is not enough. Validate event integrity and downstream state.

Verification checks:
- Count records by topic and time bucket.
- Compare `eventId` across source/target within replicated scope.
- Check key distribution and partition coverage.
- Compare business timestamps/event sequences.
- Check duplicates and gaps by event sequence.
- Reconcile consumer offsets/checkpoints.
- Reconcile databases, payment ledgers, inventory, and outboxes.
- Check schema compatibility and deserialization.
- Verify retry/DLT and replays.
- Check producer/consumer error rates and latency.

Source and target offsets are not direct metrics for comparing record counts. Use event IDs, business sequences, windowed counts, or checksums calculated over equivalent datasets.

## 17. Recovery Drills

A DR plan has value only when rehearsed. An untested runbook can miss permissions, secrets, DNS, capacity, or offset translation steps.

### 17.1. Drill Types

| Type | Goal | Risk |
|---|---|---|
| Tabletop | Test roles, decisions, and communication | Low |
| Component drill | Stop MM2 tasks or throttle network in lab | Low to medium |
| Planned failover | Prepared workload switch from primary to DR | Medium |
| Site failure simulation | Simulate primary unavailability | High; requires controlled environment |
| Failback drill | Reverse sync and cutback | Medium |
| Full DR exercise | Test applications, data, and downstream end-to-end | High |

Do not induce disconnects or stop production brokers without approval, change windows, and rollback plans. Most procedures can be simulated in staging or a dedicated DR environment.

### 17.2. Scenario 1: Primary Cluster Outage

1. Generate event traffic with incrementing `eventId`.
2. Monitor MM2 replication lag.
3. Simulate primary becoming unreachable.
4. Declare disaster and record RTO start time.
5. Fence primary.
6. Verify remote topics and checkpoints.
7. Switch producers/consumers to DR.
8. Measure event gaps and duplicates.
9. Measure recovery time.
10. Compare actual RPO/RTO against targets.

### 17.3. Scenario 2: Replication Lag Exceeds RPO

1. Increase source load or throttle replication network in a test environment.
2. Monitor heartbeats and per-topic lag.
3. Verify alerts fire when lag crosses the warning threshold.
4. Decide whether to wait for catch-up or fail over with data-loss approval.
5. Record the cutover point.
6. Inspect the latest data on DR.
7. Recommend capacity/network adjustments.

### 17.4. Scenario 3: Connect Worker Failure

1. Stop one MM2 worker or task in a test environment.
2. Verify connector/task state and alerts.
3. Check for stale heartbeats.
4. Restore the worker.
5. Confirm replication resumes and lag drops.
6. Check checkpoint freshness.
7. Record RPO exposure during the task outage window.

### 17.5. Scenario 4: Network Partition and Split-Brain

1. Split the network between primary and DR while letting clients on both sides keep running in a test environment.
2. Observe whether both sides accept writes.
3. Test fencing/ownership mechanisms.
4. Determine the authoritative cluster per runbook.
5. Restore network connectivity.
6. Assess conflicts and duplicates.
7. Prove only one cluster is allowed to write for the chosen domain.

### 17.6. Scenario 5: Failback

1. Simulate primary having recovered.
2. Keep DR authoritative.
3. Enable `DR -> primary` replication per allowlist.
4. Wait for lag to drop within acceptable thresholds.
5. Pause DR producers and pick the cutover point.
6. Switch traffic back to primary.
7. Verify offsets, event IDs, and downstream systems.
8. Restore `primary -> DR` replication.
9. Confirm DR returns to standby.

## 18. Measuring Drill Outcomes

Record timestamps:

| Milestone | Timestamp |
|---|---|
| Incident started | T0 |
| Alert fired | T1 |
| Incident confirmed | T2 |
| Disaster declared | T3 |
| Primary fenced | T4 |
| DR started receiving traffic | T5 |
| Consumers processing stably | T6 |
| Business service meets SLO | T7 |

RTO can be measured from T0 to the milestone defining service recovery, such as T7. Do not choose an easy milestone like brokers online if the business still cannot process events.

Actual RPO must be assessed using the last confirmed event on source and the last recoverable/readable event on DR, considering both timestamps and business sequences. If impossible to pinpoint exactly, report an estimated range and cite the data sources.

### 18.1. Drill Report

Every drill should document:
- Scenario and scope.
- Target RPO/RTO.
- Actual RPO/RTO.
- Before/after replication lag.
- Fencing duration.
- Offset recovery duration.
- Duplicate/missing events.
- Downstream reconciliation results.
- Failed or missing runbook steps.
- Remediation owners and deadlines.

## 19. Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Remote topic does not appear | Topic misses regex, source task error, or missing ACL | Check allowlists, connector state, and source/target permissions |
| Stale heartbeats | MM2 task stopped, network, or auth error | Check workers, task logs, listeners, and credentials |
| Topic has data yet checkpoints do not update | Checkpoint connector error or wrong group filter | Check group regex and connector tasks |
| Consumers resume at wrong position | Raw source offset used directly or stale checkpoint | Stop group, verify translation and replay policy |
| Target topic has different name | Default remote topic naming | Check replication policy and consumer subscriptions |
| Replication loop | Bidirectional without clear ownership/policy | Disable faulty direction, analyze remote topics, and redesign |
| DR consumers fail on schema | Registry/subject not ready | Provision schemas and check ID/compatibility |
| DR consumers hit authorization denied | ACLs/principals not prepared | Check principal mappings and topic/group ACLs |
| Failover produces duplicates | Producer retries, offset replay, or in-flight records | Use `eventId`/idempotency and reconciliation |
| Missing events after cutover | Replication lag or imprecise checkpoints | Identify cutover boundary and replay safely |
| Primary and DR write concurrently | Missing fencing or ownership lock | Isolate one side and resolve conflicts before continuing |
| Failback fails to catch up | Reverse replication lacks capacity or wrong scope | Check lag, network, topic filters, and worker capacity |
| MM2 workers restart continuously | Config, plugin, secret, or internal topic error | Check Connect worker logs and configs |
| Target runs out of disk | RF/retention/replication backlog unaccounted for | Increase capacity or scope replication carefully |
| Transaction behavior differs | Cross-cluster replication does not preserve transaction boundaries | Check `read_committed` and design idempotent recovery |

## 20. Production Checklist

### Design

1. Is there an approved active-passive/active-active topology?
2. Does each domain have a clear authoritative cluster?
3. Have business owners confirmed RPO/RTO?
4. Is DR's failure domain independent of primary?
5. Are anti-split-brain and fencing rules in place?
6. Are remote topic naming and loop prevention strategies defined?

### Replication

7. Are MM2 source/checkpoint/heartbeat connectors deployed HA?
8. Are topic/group allowlists accurate?
9. Are target RF, min ISR, racks, and retention ready?
10. Does replication lag have RPO-aligned alerts?
11. Are both heartbeats and per-topic progress monitored?
12. Are Connect internal topics, worker configs, and secrets backed up/provisioned?

### Applications and Data

13. Does DR have ACLs, credentials, certificates, and schemas?
14. Can producer/consumer bootstrap configs be switched?
15. Has consumer offset translation been rehearsed?
16. Does `eventId`/idempotency handle duplicates?
17. Do downstream databases/APIs have capacity and recovery plans?
18. Are Kafka transaction and exactly-once boundaries properly understood?
19. Are Streams state stores/changelogs and Connect task state addressed?

### Operations

20. Are incident commander and disaster approver roles assigned?
21. Has primary fencing been tested?
22. Are canary checks and validation performed before opening full traffic?
23. Is there a one-way failback procedure and cutover point?
24. Are data reconciliation and audit trails in place?
25. Are drills held periodically with post-drill action items?
26. Are actual RPO/RTO verified rather than relying solely on documentation?

## 21. Hands-On Exercises

### Exercise 1: Build an active-passive lab

1. Stand up two independent Kafka clusters, `primary` and `dr`.
2. Stand up Kafka Connect workers for MM2.
3. Configure source, checkpoint, and heartbeat connectors.
4. Create topic `orders` with appropriate partitions/RF.
5. Send events with incrementing `eventId`.
6. Observe remote topics and heartbeats on DR.
7. Measure replication lag.

### Exercise 2: Migrate consumer offsets

1. Create a consumer group on primary.
2. Process and commit several records.
3. Enable the checkpoint connector.
4. Inspect checkpoints on DR.
5. Stop target consumers.
6. Perform offset sync/translation per your chosen version.
7. Start consumers on DR.
8. Check duplicates and missing events using `eventId`.

### Exercise 3: Rehearse failover

1. Send continuous traffic to primary.
2. Wait for MM2 lag to stabilize.
3. Simulate primary outage.
4. Fence primary.
5. Switch producers/consumers to DR.
6. Verify schemas, ACLs, and downstream.
7. Measure actual RTO and RPO.
8. Write a report documenting variances against targets.

### Exercise 4: Rehearse failback

1. Keep DR accepting traffic.
2. Recover primary.
3. Configure reverse replication from DR to primary.
4. Monitor checkpoints and lag.
5. Pause DR producers at cutover.
6. Switch traffic back to primary.
7. Restore `primary -> DR` replication.
8. Confirm primary is authoritative and DR is standby.

### Exercise 5: Simulate split-brain

1. Create a network partition between both clusters.
2. Let both sides accept writes in a test environment.
3. Observe duplicates and conflicts.
4. Apply fencing/ownership policies.
5. Select the authoritative cluster.
6. Reconcile events by `eventId`.
7. Document how to prevent recurrence.

### Exercise 6: Measure RPO/RTO

1. Generate events with timestamps and sequences.
2. Record source acknowledgements.
3. Track when records appear on DR.
4. Trigger failover.
5. Identify the last recoverable event.
6. Calculate RPO and RTO.
7. Tune alerts and capacity based on findings.

## 22. Self-Check Questions

1. How does replication factor within one cluster differ from multi-cluster replication?
2. How do RPO and RTO differ?
3. Why does `acks=all` not prove a record exists on DR?
4. What trade-offs exist between active-passive and active-active?
5. What tasks does `MirrorSourceConnector` perform?
6. What is `MirrorCheckpointConnector` used for?
7. What does `MirrorHeartbeatConnector` help detect?
8. Why do remote topics usually include the source alias in their names?
9. Which risks require caution with `IdentityReplicationPolicy`?
10. Why should you not replicate every topic blindly?
11. Does MM2 automatically prepare all ACLs, secrets, and Schema Registry?
12. Do source and target consumer offsets necessarily match?
13. Why are checkpoints and offset translation needed?
14. What risk does fencing primary prevent?
15. How does split-brain cause ordering and duplicate issues?
16. Why are Kafka transactions not cross-cluster transactions?
17. When should you replay from an earlier offset?
18. How does failback differ from failover?
19. Why must reverse replication run before cutback?
20. What must be measured in a DR drill to prove RPO/RTO?

## Conclusion

Kafka DR requires an independent cluster, a monitored replication pipeline, applications capable of switching endpoints, and an executable runbook. MirrorMaker 2 provides topic replication, offset checkpoints, and heartbeats across clusters, yet data is copied asynchronously. Therefore, RPO depends on actual lag and failover cannot assume all records were replicated.

Failover requires clear decision-making, fencing primary, verifying remote topics, schemas, ACLs, secrets, consumer checkpoints, and downstream state before opening traffic on DR. Source offsets must never be copied directly to the target; use checkpoints/translation or replay policies with idempotency. Nor do Kafka transactions become cross-cluster transactions merely because records are mirrored.

Failback is another controlled transition: designate the authoritative cluster, reverse-replicate, wait for catch-up, pick a cutover point, fence DR, switch traffic, and verify data. Periodic drills measure real RPO/RTO and uncover gaps in identity, networks, offsets, schemas, and downstream systems, turning a DR plan into demonstrable resilience.

## Key Terms to Remember

| Term | Meaning |
|---|---|
| Disaster Recovery (DR) | Capability to restore service and data after a major cluster/site outage. |
| Failover | Moving workloads from a failing cluster/site to a standby cluster/site. |
| Failback | Moving workloads back to the original cluster or chosen primary site after recovery. |
| RPO | Maximum acceptable data loss upon recovery. |
| RTO | Maximum acceptable duration to restore service. |
| Active-passive | One cluster accepts primary writes; the other holds copies awaiting failover. |
| Active-active | Multiple clusters accept writes under ownership/conflict policies. |
| MirrorMaker 2 | Kafka Connect toolkit to replicate topics, checkpoints, and heartbeats across clusters. |
| `MirrorSourceConnector` | Connector reading source topics and writing remote topics on target. |
| `MirrorCheckpointConnector` | Connector emitting checkpoints mapping consumer offsets between source and target. |
| `MirrorHeartbeatConnector` | Connector emitting heartbeats to observe the replication path. |
| Remote topic | Mirrored topic on the target cluster, typically carrying the source alias in its name. |
| Offset translation | Mapping a source consumer position to the corresponding offset on a remote topic. |
| Replication lag | Delay between records on source and records readable on target. |
| Fencing | Isolating an old cluster or identity to stop it from accepting further writes. |
| Split-brain | Both clusters treated as authoritative and accepting writes for the same domain. |
| Checkpoint | Metadata linking source offsets with offsets on remote topics. |
| Idempotency | Ability to process repeatedly without creating duplicate side effects. |
| Reconciliation | Comparing and resolving data/state discrepancies across systems. |
| Cutover point | Timestamp or data position chosen as the boundary for switching clusters. |
| Tabletop exercise | Rehearsing procedures and decisions without major technical changes. |
| Data validation | Verifying records, event IDs, sequences, and downstream state after recovery. |
