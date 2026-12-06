# Active-Passive and Active-Active Models

## Objectives

A Kafka cluster can be disrupted by infrastructure failures, availability zone outages, operational mistakes, or software bugs. Replication factor protects partitions within a cluster, but does not fully protect against outages taking down an entire cluster or the failure domain containing it. To keep services running when one cluster becomes unavailable, systems can deploy multiple clusters in independent regions and replicate data between them.

Two common models are **active-passive** and **active-active**:

- Active-passive has one primary cluster receiving write traffic; the standby cluster receives replicated data and waits to be promoted during an incident.
- Active-active allows multiple clusters to serve workloads simultaneously. Each cluster can accept local traffic; data is exchanged between clusters and applications must handle routing, ordering, and conflicts.

After this lesson, you can:

- Distinguish active-passive and active-active by data flow, traffic, and failover.
- Choose a model based on RPO, RTO, latency, consistency, and cost.
- Explain how MirrorMaker 2 (MM2) replicates topics between Kafka clusters.
- Understand remote topic naming, heartbeats, checkpoints, and offset translation.
- Design failover, promotion, failback, and fencing to avoid split-brain.
- Design active-active with independent write domains and conflict handling.
- Identify data/configs not automatically replicated between clusters.
- Test replication lag, consumer offsets, data completeness, and recovery time.

## 1. What Problem Does Multi-Cluster Recovery Solve?

Intra-cluster replication creates multiple partition replicas across different brokers. This handles broker failures, yet replicas still depend on the same cluster metadata, network, storage domain, and control plane. If the entire cluster or a geographical region is lost, internal replicas may also become unreachable.

Multi-cluster recovery places another Kafka cluster in an independent failure domain. Data is replicated asynchronously or via a cross-cluster replication mechanism. When the primary cluster fails, the system can switch producers/consumers to the surviving cluster.

```mermaid
flowchart LR
    subgraph A[Primary region]
        P[(Kafka cluster A)]
        AP[Producer / Consumer apps]
        AP <--> P
    end
    subgraph B[Recovery region]
        Q[(Kafka cluster B)]
        BP[Standby apps]
        BP -.-> Q
    end
    P ==>|Async replication| Q
```

Cluster B can take over recovery responsibilities only if topics, partitions, ACLs, credentials, consumer offsets, schemas, and capacity are fully prepared. Having record copies alone is not enough for an application to start on the standby cluster.

### 1.1. Cluster Replication Is Not Broker Replication

| Scope | Mechanism | Goal |
|---|---|---|
| Within cluster | Partition replication, ISR, leader election | Tolerate broker/disk failures inside the cluster |
| Between clusters | MirrorMaker 2 or other cross-cluster solutions | Tolerate cluster/region failures and migrate workloads |
| In applications | Retries, idempotency, deduplication, conflict resolution | Protect side effects and business semantics |

Do not confuse replication factor 3 with three copies across three clusters. RF=3 still creates replicas only inside a single cluster. Cross-cluster replication requires a separate pipeline with its own lag and failure modes.

## 2. RPO and RTO for Multi-Cluster

Before selecting an architecture, define two recovery targets:

- **RPO (Recovery Point Objective):** maximum amount of data that can be lost when failing over to the standby cluster.
- **RTO (Recovery Time Objective):** maximum time to restore service to an acceptable operational level.

Example:

```text
Primary cluster: region-a
Recovery cluster: region-b
Replication: asynchronous
RPO objective: <= 30 seconds of source data
RTO objective: <= 10 minutes to restore producer and consumer service
```

These are illustrative targets. Actual RPO/RTO must be verified via replication lag and failover drills, not inferred solely from connector configs.

### 2.1. Asynchronous Replication Creates Replication Lag

MirrorMaker 2 reads records from the source cluster and produces them to the target cluster. Reading, network transfer, writing to the target, and updating checkpoints occur asynchronously. A producer write succeeding on primary does not mean the record already exists on the recovery cluster.

```mermaid
sequenceDiagram
    participant App as Producer
    participant S as Source cluster
    participant M as MirrorMaker 2
    participant T as Target cluster
    App->>S: Produce record E
    S-->>App: ACK local cluster
    Note over S,M: E waits to be read and replicated
    M->>S: Fetch E
    M->>T: Produce E
    T-->>M: ACK target write
    Note over T: E can now be read by DR consumers
```

`acks=all` on the producer confirms only against the source partition's ISR. It does not wait for MM2 to write the record to the second cluster. If primary fails before a record is replicated, the target can miss that record. Consequently, standard cross-cluster replication does not provide synchronous, zero-RPO commits.

### 2.2. Estimating RPO from Lag

A practical way to measure is monitoring time or offset differences between source and target per partition. RPO must consider:

- Records ACKed by source but not yet fetched by MM2.
- Records currently in-flight over the network.
- Records produced but not yet acknowledged at the target.
- Checkpoints/offset-syncs lagging behind data replication.
- Prolonged partition or connector task failures.

Record-count lag does not map linearly to seconds of data loss if ingestion rate varies. Measure both record/byte lag and replication latency/time lag per partition. Track worst-case or an SLO-appropriate percentile; averages can mask one badly lagging partition.

### 2.3. RTO Consists of Multiple Steps

\[
T_{RTO} = T_{detect} + T_{decision} + T_{fence} + T_{promote} + T_{offset} + T_{app} + T_{verify}
\]

Where:

- `T_detect`: detecting the primary cluster is no longer serving.
- `T_decision`: confirming failover and choosing the recovery cluster.
- `T_fence`: preventing the old primary from continuing to accept writes if split-brain is possible.
- `T_promote`: preparing topics/ACLs/configs and activating the standby cluster.
- `T_offset`: determining the next read position on the target.
- `T_app`: switching producers, consumers, Connect, and service dependencies.
- `T_verify`: confirming throughput, lag, and correctness meet criteria.

If a runbook only swaps DNS/bootstrap servers, it can overlook fencing, consumer offset translation, or connector/schema dependencies. Those steps often account for most of RTO.
Steps can overlap in some implementations; the formula is a decomposition model for planning. When measuring RTO, agree on start and end milestones and document which steps run in parallel.

## 3. Active-Passive Model

Active-passive has one active cluster handling main traffic. A passive cluster in another region receives topic copies and stays ready. Applications in passive may already be running without consuming/producing business traffic, or only running health checks and data verification.

```mermaid
flowchart LR
    U[Applications] --> P[(Primary Kafka)]
    P ==>|MirrorMaker 2| D[(DR Kafka)]
    U -.->|Standby, disabled| D
    F[Failover controller / runbook] -.-> D
```

### 3.1. Normal Operation Flow

1. Producers write events to the primary cluster.
2. Consumer groups process events on primary.
3. MM2 replicates selected topics to the DR cluster.
4. The checkpoint connector emits checkpoints/offset mappings for configured consumer groups.
5. The DR cluster holds replicated topics and required configs.
6. DR applications do not run business consumers concurrently with primary if that would cause duplicate side effects.

### 3.2. Advantages

- Simple operational model and write authority: one place is the source of truth.
- Easier to avoid conflicts when multiple regions might update an entity.
- Failover can be governed by a clear approval process.
- Applications in DR can be kept warm to shorten RTO.
- Suits workloads requiring per-aggregate ordering without a multi-region conflict resolution strategy.

### 3.3. Limitations

- Passive cluster resources often sit idle unless running other workloads.
- Asynchronous replication yields non-zero RPO.
- Failover requires switching producers/consumers and managing consumer offsets.
- Failback is complex if DR accepted writes while primary was down.
- Testing only clusters without testing applications may leave DR unable to meet RTO.

### 3.4. Active-Passive with MirrorMaker 2

MirrorMaker 2 runs on the Kafka Connect framework and consists of three main connectors:

| Connector | Role |
|---|---|
| `MirrorSourceConnector` | Reads topics from source and produces records to target |
| `MirrorCheckpointConnector` | Creates checkpoints/offset mappings for consumer groups |
| `MirrorHeartbeatConnector` | Emits heartbeats to observe connectivity and the replication path |

MM2 is not a broker feature toggled directly on topics. You must deploy Connect workers in standalone or distributed mode, configure cluster aliases, bootstrap servers, connector flows, and permissions for both clusters.

Example configuration for a flow from `primary` to `dr`:

```properties
clusters=primary,dr

primary.bootstrap.servers=kafka-primary-1:9092,kafka-primary-2:9092
dr.bootstrap.servers=kafka-dr-1:9092,kafka-dr-2:9092

primary->dr.enabled=true
primary->dr.topics=orders\..*,payments\..*,inventory\..*
primary->dr.groups=orders-service,inventory-service

primary->dr.emit.heartbeats.enabled=true
primary->dr.emit.checkpoints.enabled=true
primary->dr.sync.group.offsets.enabled=true

replication.factor=3
checkpoints.topic.replication.factor=3
heartbeats.topic.replication.factor=3
offset-syncs.topic.replication.factor=3
```

This is an example of MirrorMaker 2 properties; configs must be verified against your Kafka version and Connect deployment mode. In a single-broker lab, internal topic replication factors must be lowered accordingly. With TLS/SASL, declare security configs per cluster alias and grant corresponding ACLs.

### 3.5. Remote Topic Naming

With `DefaultReplicationPolicy`, MM2 typically names remote topics in the form:

```text
<source-alias>.<source-topic>
```

Example:

```text
Source topic:  orders.events
Target topic:  primary.orders.events
```

Consumers running in DR must subscribe to the right remote topic `primary.orders.events` when using the default policy. Do not assume topics on the target keep their source names. Remote topic naming identifies origin and supports loop prevention in multi-directional replication.

For active-passive, decide upfront which topic becomes the write log after promotion. Two common organizational patterns:

- Keep `DefaultReplicationPolicy`: DR reads history from `primary.orders.events`; after promotion, producers can write to local topic `orders.events`. Those two topics are separate logs. Consumers must not blindly merge them assuming global ordering; you need a sequenced cutover/merge step or an explicit topic convention.
- Use `org.apache.kafka.connect.mirror.IdentityReplicationPolicy` for a controlled one-way flow so the target keeps the exact topic name `orders.events`, making it convenient for applications to continue on the same topic name. During failback, stop the old direction, reverse replication per runbook, and verify no loops occur. Do not use this approach for bidirectional replication without dedicated loop prevention.

Pick one naming/promotion strategy and test it end-to-end. Never let producers write to a local topic while consumers read only a remote topic (or vice versa) without a history transition plan.

Do not arbitrarily change `replication.policy.class` across clusters once data already exists. Topic naming policy is part of the operational contract; switching policies can spawn differently named topics or cause apps to read the wrong stream.

## 4. Active-Passive Failover

Failover is moving workloads from primary to DR after confirming primary is no longer a valid write target.

### 4.1. Trigger Conditions

Do not fail over automatically just because of a few request timeouts. There could be a network issue between applications and primary while primary remains healthy; if DR is promoted simultaneously, both clusters could accept writes.

Failover criteria to evaluate:

- Broker/controller availability and cluster health.
- Reachability from multiple independent vantage points.
- Replication lag of critical topics.
- State of source/target MM2 connectors.
- Ability to fence primary or confirm primary has stopped accepting writes.
- Impact on downstream databases/payment/external systems.
- Failover approval authority and incident commander.

### 4.2. Failover Runbook

1. Confirm the incident and the scope affecting the primary cluster.
2. Inspect the latest replication lag of topics needing recovery.
3. Fence primary: halt producer routing, revoke/disable write credentials, or isolate networks per runbook to prevent old primary from continuing to accept writes.
4. Determine the data boundary DR has received; save checkpoints/offset mappings and replication status.
5. Verify topics, partition counts, replication factors, ACLs, quotas, and retention on DR.
6. Switch producers to the DR cluster and target the right topics per the chosen naming/promotion strategy; confirm history and new records reside in the expected consumer streams.
7. Determine consumer group offsets on DR; translate/reset offsets from checkpoints rather than copying source offset numbers directly.
8. Start consumers and Connect/Streams workloads in dependency order.
9. Verify outputs, duplicates, missing events, consumer lag, and downstream side effects.
10. Record service recovery time and observed RPO.

Fencing is a critical step. If you cannot prove the old primary stopped writing, never assume DR is the sole primary.

### 4.3. Consumer Offsets When Switching Clusters

An offset is a position inside one specific partition log of one cluster. Offset 10,000 on primary does not necessarily point to the same record on target because MM2 may replicate with lag, skip records per policy, or create differently named remote topics.

MM2 uses `offset-syncs` and `checkpoints` topics to map source offsets to target offsets. `MirrorCheckpointConnector` emits checkpoints for monitored consumer groups; `sync.group.offsets.enabled` can sync group offsets to the target under configured conditions. This syncing does not mean active consumer groups on the target always immediately hold accurate offsets. With group offset sync, the target group must be in an appropriate state (typically having no active consumers using that group) for MM2 to update offsets; check exact Kafka version behavior and do not start DR consumers ahead of the offset sync step if your runbook relies on it.

During failover:

- Use MM2's checkpoint/offset translation or a version-tested procedure.
- Verify the group is synced and no competing consumers are running on the target.
- If resetting manually, verify the target topic, target partition, and translated offset.
- Choose a starting point per RPO/duplicate policy: re-reading can create duplicates; skipping records can drop side effects.
- Ensure consumers are idempotent by event ID.

Never take a source committed offset and reuse that raw value as the target offset. Never reset a production group without a dry-run, offset backup, and approval.

### 4.4. Failback to Primary

Failback is not simply pointing bootstrap servers back to primary once primary restarts. While DR was active, DR may have received new events that primary lacks.

A failback procedure requires:

1. Recover primary and verify cluster/topic/ACL/capacity health.
2. Confirm which cluster is the source of truth after failover.
3. Set up replication from DR to primary per the chosen naming/replication policy.
4. Sync data generated while DR was active.
5. Verify completeness, partition mapping, consumer checkpoints, and downstream state.
6. Stop writes on DR or transition under a controlled policy.
7. Fence the DR write path before reopening primary if returning to active-passive.
8. Translate consumer offsets to destination topics/clusters.
9. Switch producers/consumers sequentially and monitor duplicates/lag.
10. Mark failback complete only once primary accepts writes and DR returns to standby.

Do not run bidirectional replication and dual writers arbitrarily. Verify remote topic naming, loop prevention, and the authoritative data source so you neither create loops nor overwrite business logic.

With `DefaultReplicationPolicy`, if DR was promoted and producers wrote to local topic `orders.events`, mirroring back to primary normally lands in `dr.orders.events`; MM2 does not automatically merge those records back into primary's old `orders.events`. If applications require a single canonical log after failback, you need a sequenced merge/replay step or must have chosen a name-preserving strategy like `IdentityReplicationPolicy` for controlled one-way replication from the start. Identity policy lacks remote-prefix loop prevention; you must stop the prior replication direction before reversing and test the workflow in a separate environment.

## 5. Active-Active Model

Active-active allows multiple clusters to serve traffic concurrently. Each region can handle requests from nearby clients, lowering latency and continuing operation if another region loses connectivity. In return, the system must handle data written concurrently in multiple places.

```mermaid
flowchart LR
    subgraph A[Region A]
        UA[Local applications A] --> KA[(Kafka A)]
    end
    subgraph B[Region B]
        UB[Local applications B] --> KB[(Kafka B)]
    end
    KA ==>|A to B replication| KB
    KB ==>|B to A replication| KA
    KA --> CA[Consumers / projections]
    KB --> CB[Consumers / projections]
```

### 5.1. Two Independent Write Domains

Safe active-active designs normally assign a write domain per record/entity. For example:

- Region A owns orders created in A.
- Region B owns orders created in B.
- Each region writes to its own local topic.
- MM2 replicates topics to the other region.
- Consumers merge the two streams or maintain projections by event ID/aggregate ID.

With default remote naming, for instance:

```text
Kafka A local topic: orders.events
Kafka B receives:   region-a.orders.events

Kafka B local topic: orders.events
Kafka A receives:   region-b.orders.events
```

Applications in each region can read local and remote topics to build a shared read model. The two local topics are two independent write streams; never assume they form a global log with shared offsets or ordering.

### 5.2. Advantages

- Applications can write to the cluster closest to clients, lowering round-trip latency.
- One region can continue accepting traffic when the other suffers an outage.
- Increases geographical workload distribution.
- Enables local reads/writes by tenant or ownership domain.

### 5.3. Limitations

- No total ordering between the two clusters.
- The same entity can be updated concurrently in both regions.
- Asynchronous replication delivers data at differing times.
- Consumers can observe events in different orders across regions.
- Conflict resolution, deduplication, and business ownership become application responsibilities.
- Higher operational, network, storage, and observability costs.

### 5.4. Active-Active Is Not a Multi-Master Database Transaction

Kafka does not automatically resolve conflicts when two regions simultaneously produce events mutating the same order/customer. Kafka partition ordering applies only within a single partition log. Two clusters have independent partitions, offsets, and leaders.

If Region A writes `OrderStatus=PAID` while Region B concurrently writes `OrderStatus=CANCELLED`, MM2 simply copies both events. It does not know which business rule wins. Applications need one of these approaches:

- Single-writer per aggregate: each aggregate has a home region.
- Version/sequence checks: accept only valid transitions by version.
- Conflict-free data models/CRDTs if the domain permits.
- Explicit conflict events and reconciliation workflows.
- Deterministic resolution policy; if using timestamps, account for clock skew.

Do not use "last message reaching consumer" as a conflict policy because replication/network delay can invert arrival order relative to occurrence order.

## 6. Bidirectional MirrorMaker 2

MM2 can configure two-way replication between cluster aliases. With `DefaultReplicationPolicy`, remote topics are prefixed with the source cluster alias and are generally not mirrored back as local topics, helping prevent basic replication loops.

Bidirectional flow example:

```properties
clusters=region-a,region-b

region-a.bootstrap.servers=kafka-a-1:9092,kafka-a-2:9092
region-b.bootstrap.servers=kafka-b-1:9092,kafka-b-2:9092

region-a->region-b.enabled=true
region-a->region-b.topics=orders\..*,payments\..*
region-a->region-b.groups=orders-.*
region-a->region-b.emit.heartbeats.enabled=true
region-a->region-b.emit.checkpoints.enabled=true

region-b->region-a.enabled=true
region-b->region-a.topics=orders\..*,payments\..*
region-b->region-a.groups=orders-.*
region-b->region-a.emit.heartbeats.enabled=true
region-b->region-a.emit.checkpoints.enabled=true

replication.factor=3
```

This example only illustrates two flows; you must configure Connect workers, connector deployment, security, topic filters, group filters, and internal topic replication factors for both directions. Avoid accidentally capturing remote topic patterns in source filters. Check connector status and topic naming before enabling producers/consumers in both regions.

In active-active, consumer groups should be named by region or write/read domain when they track independent progress, such as `orders-reader-region-a` and `orders-reader-region-b`. Avoid enabling two-way offset syncing for the same group ID running independently on both clusters; differing read progress can overwrite or cause confusion around checkpoints. Enable group offset sync only for failover/standby scenarios with clearly defined source and target groups.

### 6.1. Loop Prevention and Replication Policy

The default replication policy attaches the source alias to remote topic names. This distinguishes local topics from remote topics and helps prevent remote topics from looping back as local data.

Do not switch to identity replication policy (preserving topic names) in a bidirectional topology without an explicit loop prevention strategy. Identically named topics on two clusters can hold independent events; mirroring back and forth without origin detection can cause repeated replication or ambiguous ownership.

### 6.2. Topic Filters and Group Filters

Replicate only necessary topics. Avoid replicating internal topics such as `__consumer_offsets`, transaction state, or Connect/Streams internal topics via broad filters. MM2 manages its own internal topics for heartbeats, checkpoints, and offset sync.

Choose specific group filters for consumer groups needing offset checkpoints. Do not assume every group on the source is synced automatically. Document group owners, topic subscriptions, and offset migration strategies.

### 6.3. Topic Config and ACL Sync

MM2 provides options to sync topic configs and ACLs under supported versions/conditions, such as `sync.topic.configs.enabled` and `sync.topic.acls.enabled`. Verify defaults, admin permissions, and support in your deployed release.

Do not assume MM2 copies full cluster state. The following components need separate procedures:

- Broker configs, listeners, and KRaft quorum.
- User credentials, certificates, and secret values.
- Quota entities and any ACLs outside sync scope.
- Schema Registry subjects, compatibility settings, and schema IDs.
- Kafka Connect worker configs, plugin binaries, and connector secrets.
- Kafka Streams local state stores, application deployments, and downstream state.
- DNS, load balancers, service discovery, and application configuration.

## 7. Choosing Active-Passive or Active-Active

| Criterion | Active-passive | Active-active |
|---|---|---|
| Normal write target | Single cluster | Multiple clusters |
| Complexity | Lower | Higher |
| RPO with async replication | Non-zero, lag-dependent | Non-zero per direction |
| RTO | Includes promotion/failover steps | Can shift traffic faster since both regions are active |
| Ordering | Easy to keep within one write domain | No global ordering across clusters |
| Conflict resolution | Less complex with single writer | Mandatory if same entity can be written in multiple places |
| Resource utilization | Passive capacity may sit idle | Both clusters serve traffic |
| Failback | Must reverse replication and transfer ownership | Must adjust traffic/ownership; often no single primary |
| Suitable for | DR, workloads with a single source of truth | Multi-region services, local writes, domains with conflict strategies |

### 7.1. Decision Tree

```mermaid
flowchart TD
    A[Choose multi-cluster model] --> B{Must the same entity accept writes in multiple regions?}
    B -- No --> C{Can controlled failover be tolerated?}
    C -- Yes --> D[Active-passive]
    C -- No --> E[Evaluate active-active with write ownership]
    B -- Yes --> F{Are conflict resolution and event identity in place?}
    F -- No --> G[Redesign domain / single-writer per entity]
    F -- Yes --> H[Active-active]
```

If the business lacks conflict resolution, active-active does not inherently make the system more resilient; it can create two irreconcilable data histories.

## 8. Preparing the DR Cluster

The standby cluster must be provisioned and tested periodically. A brand-new cluster with empty brokers cannot immediately take over workloads.

### 8.1. Topics and Partitions

Verify:

- Topic filters include all business topics needed for DR.
- Partition counts on target match source; for straightforward offset translation, keep identical partition counts and never pre-create target topics with fewer partitions than source.
- Expected consumer concurrency aligns with partition count after promotion.
- Replication factor and `min.insync.replicas` fit target broker count.
- Retention is long enough for RPO, outage windows, and replays.
- Cleanup policy/compaction fits topic semantics.
- Max message size, compression, and required configs are synced/declared.

Do not check only that topics exist; verify partition counts, leader/replica placement, retention, and data completeness.

### 8.2. Security and Identity

Create dedicated principals/service accounts for MM2 on both source and target. Grant least privilege needed to:

- Describe/consume source topics.
- Produce to target topics.
- Create/write heartbeat, checkpoint, and offset-sync topics.
- Describe groups and perform group offset sync if enabled.
- Read metadata/ACLs or topic configs if connectors require them.

Cross-region connections need appropriate TLS and SASL. Manage certificate rotation, DNS, firewalls, and secret injection. Never commit JAAS passwords/private keys into MM2 config files in Git.

### 8.3. Capacity and Network

Calculate source network egress, target ingress, replication fan-out, and peak traffic. In bidirectional replication, each region handles both local client traffic and remote replication traffic.

Minimum estimate:

\[
B_{replication} \approx R_{source} \times K_{compression} \times (1 + O)
\]

Where `R_source` is the replicated source byte rate, `K_compression` is the measured post-compression byte ratio, and `O` is protocol/transport overhead. This is only an estimate; measure actual values using network metrics and MM2 throughput/lag.

The DR cluster needs capacity for:

- Replicated write traffic.
- Producer traffic after promotion.
- Consumer fetches and replays/backfills.
- Compaction, retention, and internal RF replication.
- Connector tasks, checkpoints, and heartbeats.
- Traffic spikes during failover.

Do not size DR strictly for steady-state replication traffic if it must absorb full production load upon promotion.

## 9. Operating MirrorMaker 2

### 9.1. Deploying on Kafka Connect

MM2 uses Kafka Connect. In distributed mode, Connect workers need dedicated internal topics for configs, offsets, and status. Workers within the same Connect cluster must share worker configs and cluster identity.

Condensed worker properties example:

```properties
bootstrap.servers=connect-kafka-1:9092,connect-kafka-2:9092
group.id=mm2-connect-cluster

config.storage.topic=mm2-connect-configs
offset.storage.topic=mm2-connect-offsets
status.storage.topic=mm2-connect-status

key.converter=org.apache.kafka.connect.converters.ByteArrayConverter
value.converter=org.apache.kafka.connect.converters.ByteArrayConverter
```

This is an illustrative worker config. You must set appropriate replication factors for internal topics and add security configs. MM2 properties/connector configs sit at a different layer from worker properties.

### 9.2. Managing Connector Status

Using the Connect REST API, inspect connectors and tasks:

```bash
curl http://connect-1:8083/connectors

curl http://connect-1:8083/connectors/primary-to-dr-source/status

curl http://connect-1:8083/connectors/primary-to-dr-checkpoint/status
```

Exact connector names depend on how MM2 is deployed. Monitor connector state, task state, restart counts, error traces, and throughput. A `RUNNING` connector does not mean lag is 0 or all topics are replicated.

### 9.3. Checking Heartbeats and Checkpoints

The heartbeat topic indicates the replication path remains alive and helps surface connectivity issues. The checkpoint topic provides offset mappings for tracked consumer groups. Monitor:

- Heartbeat arrival time on target.
- Per-partition source/target offset lag.
- Checkpoint age and number of checkpointed groups.
- Source connector/task failures.
- Target produce errors, quota throttling, and authorization failures.
- Topics/partitions not yet created or having insufficient replication factor.

## 10. Multi-Cluster Monitoring

Dashboards should provide views per source-target pair and per topic/partition.

| Metric | Meaning | Alert When |
|---|---|---|
| Replication throughput | Bytes/records mirrored per second | Sustained lag below source ingress |
| Replication lag | Offset/record difference | Exceeds RPO budget |
| Replication latency | Time from source append to target append | P95/P99 exceeds SLO |
| Heartbeat age | Time since latest heartbeat | No heartbeat received within threshold |
| Checkpoint age | Age of consumer group checkpoints | Offset translation insufficiently fresh |
| Connector/task state | MM2 task status | `FAILED`/`PAUSED`/restarting repeatedly |
| Target topic health | Partitions, ISR, RF, and disk | Topic missing partitions/replicas |
| Target consumer readiness | Consumer group offsets and lag | Group cannot resume from expected point |
| Network egress/ingress | Cross-cluster load | Network saturation or packet loss |
| DLQ/error topic | Failed records in custom pipelines | Error count rises or payloads remain unprocessed |

Metric names vary by Kafka/Connect version and exporter. Verify JMX metrics of your running MM2/Connect deployment and tag cluster aliases, connectors, tasks, topics, and partitions.

### 10.1. Alert on RPO, Not Only Connector State

A connector can be `RUNNING` while replication lag keeps climbing because source traffic exceeds target/network capacity. Alerts should trigger on lag and heartbeat age, not merely `RUNNING` state.

Example policy:

- Warning when replication lag exceeds 10 seconds over 3 consecutive windows.
- Critical when lag exceeds the 30-second RPO or heartbeats are missing beyond threshold.
- Critical when a critical topic lacks partitions or target ISR drops below min ISR.
- Warning when checkpoint age exceeds the allowed threshold ahead of a failover drill.

These thresholds are examples; use actual workload RPO/RTO.

## 11. Split-Brain and Fencing

Split-brain happens when both clusters are treated as primary and accept writes for the same logical dataset without an ownership/conflict policy. A single partition log cannot automatically merge two independent histories into one global order.

### 11.1. Split-Brain Scenario

1. Applications lose network connectivity to primary while primary remains alive.
2. Operators promote DR believing primary is dead.
3. Some producers keep writing to primary; others write to DR.
4. MM2 replication is lagging or disconnected during that time.
5. When the network heals, two histories hold diverging events and the same aggregates may conflict.

### 11.2. Fencing Mechanisms

To keep active-passive single-writer, you need a mechanism blocking the old primary from accepting writes before DR is promoted:

- Revoke/disable producer credentials or write ACLs on primary.
- Isolate network routes to primary.
- Shut down producer services or workload schedulers.
- Use external orchestration/leases with epochs or fencing tokens so only one cluster has write rights.
- Confirm across multiple independent channels before promoting.

A DNS switch is not fencing: clients holding existing connections or alternate routes can continue writing to primary.

In active-active, fencing an entire cluster is not always necessary when one region fails, but per-entity/tenant ownership or conflict resolution must exist so two uncontrolled writers never modify the same data.

## 12. Exactly-Once and Idempotency Across Multiple Clusters

Kafka producer idempotence and transactions protect specific semantics within one cluster. MirrorMaker 2 is an independent replication pipeline; it does not create an atomic transaction spanning source cluster, target cluster, and downstream databases.

Therefore:

- A record can be re-replicated after restarts/retries per connector semantics.
- Consumers can reprocess records during failover/offset resets.
- Consumer group offsets on two clusters can diverge.
- Database/HTTP side effects lie outside cross-cluster Kafka transactions.

Design stable event IDs and idempotent consumers. When using an inbox table, put a unique constraint on `(consumer_name, event_id)` and update business state in the same DB transaction. Record origin cluster, source topic/partition/offset, and replay/failover metadata for auditing.

Do not use source offsets as event IDs because offsets are unique only within one partition log of one cluster. A stable business event ID is better suited for deduplication across failover and replication.

## 13. Schemas, Connect, and Application Dependencies

Multi-cluster recovery must prepare dependencies outside Kafka record logs:

### 13.1. Schema Registry

If records use Avro/Protobuf/JSON Schema with Schema Registry, the target cluster needs a corresponding registry and compatible schemas. Schema IDs inside payloads might not share the same mapping in another registry. Use schema replication/export/import or appropriate registry linking; never assume copying topics copies schemas.

### 13.2. Kafka Connect

Connector configs, plugin binaries, offset/status topics, and secret providers are not automatically replicated by MM2 like business topics. Deploy Connect workers in DR, install matching plugin versions, provision internal topics, and restore connector configs/credentials per runbook.

### 13.3. Kafka Streams

Streams local state stores reside on disk at application instances. Changelog topics can be mirrored like other topics if included and configured appropriately, yet local state stores and task assignments do not transfer intact automatically. After failover, Streams apps may need to restore state from changelogs on target; include restoration time in RTO.

### 13.4. Security, Quotas, and Topic Policies

Prepare ACLs/principals, quotas, topic configs, retention, TLS certificates, SASL credentials, secret references, and network policies for DR. If the target cluster has differing policies, producers/consumers may start up only to hit authorization failures, throttling, or record size errors.

## 14. Rehearsable Failover/Failback Runbook

### 14.1. Before an incident

- Provision the DR cluster in an independent failure domain.
- Configure MM2 source/target and security.
- Replicate needed topics/groups; verify remote topic naming.
- Prepare application configs and deployment artifacts in DR.
- Prepare consumer offset translation and idempotency.
- Verify schemas, Connect, Streams, ACLs, quotas, and downstream dependencies.
- Build dashboards for replication lag, heartbeats, checkpoints, and connector state.
- Regularly rehearse failover/failback and record actual RPO/RTO.

### 14.2. During failover

1. Open an incident and identify primary/DR clusters.
2. Confirm replication state and data boundary.
3. Fence primary or prove primary cannot accept writes.
4. Promote DR per change record/runbook.
5. Check topics, partitions, ISR, ACLs, and quotas.
6. Switch producer endpoints/configs to DR.
7. Translate/reset consumer offsets per checkpoints.
8. Start consumers/Streams/Connect in dependency order.
9. Verify event completeness, duplicates, ordering, and downstream state.
10. Monitor SLOs and announce service recovery.

### 14.3. After the incident and failback

1. Keep DR as source of truth until deciding to switch back.
2. Recover primary without immediately opening producer traffic.
3. Replicate new events from DR to primary.
4. Reconcile conflicts/data gaps if any.
5. Verify offset mappings and consumer readiness.
6. Fence DR write path before opening primary if returning to active-passive.
7. Switch clients cleanly and verify outputs.
8. Verify MM2 direction, lag, and target standby state.
9. Re-measure RPO/RTO and update the runbook.

## 15. Lab: Simulating Active-Passive with MirrorMaker 2

The lab needs two independent Kafka clusters, each with at least one broker for learning environments, plus a Connect worker capable of reaching both clusters. For production-like labs, use appropriate replication factors and enable security.

### 15.1. Prepare topics

Create topic `orders.events` on primary with appropriate partition count and config. Grant MM2 permissions to consume source and produce target. Start MM2 with flow `primary->dr` and enable heartbeats/checkpoints.

### 15.2. Verify replication

1. Produce events with unique `eventId` into primary.
2. Inspect remote topic `primary.orders.events` on DR.
3. Compare record counts/offsets and replication lag.
4. Check the heartbeat topic and checkpoint topic.
5. Create a test consumer group and inspect checkpoint/offset sync.

### 15.3. Rehearse failover

1. Stop producers on primary.
2. Record source/target lag and final checkpoints.
3. Simulate a primary outage or fence the primary write path.
4. Start consumers on DR on the remote topic.
5. Translate/reset offsets per checkpoints and verify event IDs.
6. Produce new events on DR after promotion.
7. Measure observed RTO and RPO.

### 15.4. Rehearse failback

1. Recover primary.
2. Configure flow DR to primary.
3. Replicate events generated on DR during failover.
4. Verify no remote topic loops occur.
5. Translate offsets and move workloads back to primary per runbook.

Do not run two active producers concurrently for the same logical entity in an active-passive lab without fencing/ownership policies.

## 16. Lab: Active-Active Model with Separate Write Domains

1. Create clusters A and B with matching local topic topology `orders.events`.
2. Configure bidirectional MM2 with default remote topic naming.
3. Producers in A write only events belonging to ownership domain A to their local topic.
4. Producers in B write only events belonging to ownership domain B to their local topic.
5. Each cluster reads its local topic and the other region's remote topic.
6. Use `eventId`, `aggregateId`, `originRegion`, and `aggregateVersion` to deduplicate/validate.
7. Try updating the same aggregate from both regions to observe conflicts.
8. Implement policies rejecting stale versions or emitting conflict events.
9. Simulate a network partition and verify applications keep operating under ownership policies.

Example event envelope:

```json
{
  "eventId": "evt-01JABC",
  "originRegion": "region-a",
  "aggregateId": "order-1001",
  "aggregateVersion": 17,
  "eventType": "OrderPaid",
  "occurredAt": "2026-11-20T10:15:30Z",
  "payload": {
    "paymentId": "pay-9001"
  }
}
```

This is an illustrative schema. `aggregateVersion` must be generated by domain logic capable of detecting concurrent updates; never use raw timestamps alone as a global order when clocks across regions are uncontrolled.

## 17. Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Connector RUNNING yet target lacks records | Wrong topic filter, task lag, ACL, or target produce error | Check source/target topic filters, task logs, and offset lag |
| Replication lag grows steadily | Source rate exceeds network/target capacity | Scale capacity carefully, check throttling and partition distribution |
| Target topic has unexpected prefix | `DefaultReplicationPolicy` uses source alias | Verify remote topic naming and update consumer subscriptions |
| Consumers re-read many records after failover | Delayed offset sync/checkpoint or untranslated offsets | Check checkpoint age, event IDs, and idempotency |
| Consumers miss records after failover | Used source offset directly or reset too far ahead | Stop consumers, verify target offsets, and recover from checkpoints/backups |
| Both regions write same aggregate | Missing ownership/fencing or conflict policy | Adopt single-writer per aggregate or explicit conflict resolution |
| Records mirrored back and forth endlessly | Replication policy/filters fail to block loops or faulty custom policy | Use an appropriate policy, separate local/remote namespaces, and test bidirectionally |
| Heartbeats stop while connector RUNNING | Heartbeat connector/task error or network partition | Check heartbeat task and connectivity independently |
| DR app fails to start | Missing ACLs, secrets, schemas, connector plugins, or configs | Check dependency checklist beyond business topics |
| Failback causes diverging data | Failed to reverse-replicate/reconcile before opening primary | Stop traffic switchover, choose source of truth, and reconcile histories |
| MM2 does not sync consumer offsets | Wrong group filter/config or group active on target | Check checkpoint connector, sync settings, and group lifecycle |
| Schema ID fails to resolve in DR | Schema Registry out of sync | Replicate/import schemas and check compatibility |

## 18. Production Checklist

- [ ] RPO/RTO defined and measured for critical workloads/topics.
- [ ] Active-passive or active-active selected based on write ownership and conflict policies.
- [ ] Clusters placed in independent failure domains.
- [ ] MM2/replication flows have explicit topic filters and group filters.
- [ ] Remote topic naming and replication policy documented as a contract.
- [ ] Dashboards/alerts cover replication lag, heartbeat age, and checkpoint age.
- [ ] Consumer offsets translated/reset from checkpoints, never copied verbatim from source offsets.
- [ ] Event IDs are stable and consumers are idempotent across redelivery/failover.
- [ ] Active-passive includes fencing to prevent split-brain.
- [ ] Active-active has per-entity/tenant ownership or conflict resolution.
- [ ] Target cluster has sufficient partitions, RF, ISR, retention, and capacity post-promotion.
- [ ] ACLs, principals, quotas, TLS/SASL, and secret references prepared.
- [ ] Schema Registry, Connect plugins/configs, and Streams state recovery factored into DR.
- [ ] Failover and failback runbooks have owners, approvals, and verification steps.
- [ ] Rehearsed primary loss, network partition, lag exceeding RPO, and failback.
- [ ] Recorded actual RPO/RTO and updated runbooks after each drill.

## 19. Self-Check Questions

1. Why does a replication factor within one cluster not protect against a full cluster failure?
2. How do RPO and RTO differ?
3. Why does `acks=all` not guarantee a record has reached the DR cluster?
4. What are the advantages and limitations of active-passive?
5. What roles do MirrorSource, MirrorCheckpoint, and MirrorHeartbeat connectors play?
6. How does `DefaultReplicationPolicy` name remote topics?
7. Why must you not use source committed offsets directly on the target?
8. What situation does fencing prevent in active-passive failover?
9. Why is failback complicated once DR has accepted writes?
10. Why does active-active require write ownership or conflict resolution?
11. Why do two clusters lack global ordering even though each partition is ordered?
12. How does MM2 bidirectional replication prevent loops and distinguish remote topics?
13. Which cluster states are not automatically replicated by MM2?
14. Why must Schema Registry be synced and Connect/Streams prepared separately?
15. Which metrics help detect that RPO is at risk?

## References

- [Apache Kafka — MirrorMaker 2](https://kafka.apache.org/documentation/#georeplication): architecture, connectors, topic replication, heartbeats, and checkpoints.
- [Apache Kafka — MirrorMaker 2 Configuration](https://kafka.apache.org/documentation/#georeplication_config): cluster aliases, topic/group filters, replication policies, and offset sync settings.
- [Apache Kafka — Kafka Connect](https://kafka.apache.org/documentation/#connect): worker deployment, connector lifecycles, and REST API.
- [Apache Kafka — Consumer Configs](https://kafka.apache.org/documentation/#consumerconfigs): group IDs, offset resets, and isolation levels.
- [Apache Kafka — Security](https://kafka.apache.org/documentation/#security): TLS, SASL, and ACLs for cross-cluster connections.

> Active-passive prioritizes a single write authority and controlled failover; active-active enables multiple regions to serve traffic but requires write ownership, idempotency, and conflict resolution. MirrorMaker 2 replicates records asynchronously, so RPO, offset translation, fencing, and failback must be tested as one complete procedure.
