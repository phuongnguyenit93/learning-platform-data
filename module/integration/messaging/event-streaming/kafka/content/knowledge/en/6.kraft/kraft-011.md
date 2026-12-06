# ZooKeeper in Legacy Systems and Migration Boundaries to KRaft

## Objectives

Older Kafka versions used Apache ZooKeeper to store cluster metadata and assist with controller election. KRaft replaces that mechanism with a controller quorum using Raft and Kafka's metadata log. Understanding the legacy architecture helps operators identify remaining ZooKeeper configurations, data, and dependencies; understanding migration boundaries helps plan upgrades without confusing metadata migration with business record migration.

After this lesson, you will be able to:

- Explain what ZooKeeper did in legacy Kafka mode and distinguish metadata from record data.
- Describe how brokers/controllers coordinated through ZooKeeper in the legacy architecture.
- Compare the ZooKeeper control plane with the KRaft controller quorum.
- Distinguish Kafka software upgrades, ZooKeeper-to-KRaft migration, and application data migration.
- Explain migration phases: metadata load, hybrid, dual-write, and finalize.
- Recognize why Kafka 3.9 is the final bridge release for ZooKeeper and Kafka 4.0+ requires KRaft.
- Build a checklist for preparation, verification, and risk management when migrating existing clusters.

## 1. What Role Did ZooKeeper Play in Legacy Kafka?

In Kafka's ZooKeeper-based architecture (commonly called ZK mode), ZooKeeper served as the coordination service and cluster metadata store. Kafka brokers still stored business records in partition logs on broker disks. ZooKeeper was never where producers sent records, nor was it Kafka's message data store.

ZooKeeper supported cluster control tasks such as:

- Storing cluster identification and active broker registrations.
- Assisting in electing a broker as controller via ZooKeeper-based election.
- Storing metadata for topics, partitions, replica assignments, and cluster-related state.
- Storing administrative configurations and metadata such as ACLs or dynamic broker/topic configs depending on version.
- Notifying watching components of changes via watches.

The broker elected as controller coordinated metadata changes and controlled partition states. Other brokers received updates to serve client requests and replication. ZooKeeper held coordination metadata; brokers held record data and replicas.

```mermaid
flowchart TB
    subgraph ZK[ZooKeeper ensemble]
        Z1[ZooKeeper 1]
        Z2[ZooKeeper 2]
        Z3[ZooKeeper 3]
        Z1 <--> Z2
        Z2 <--> Z3
        Z1 <--> Z3
    end
    subgraph K[Kafka brokers - ZK mode]
        B1[Broker 1\nCurrent controller]
        B2[Broker 2]
        B3[Broker 3]
        B1 <--> B2
        B2 <--> B3
        B1 <--> B3
    end
    P[Producer / Consumer] --> B1
    P --> B2
    P --> B3
    B1 <--> ZK
    B2 <--> ZK
    B3 <--> ZK
```

### 1.1. Broker Registration and Controller Election

When a broker started in ZK mode, it connected to `zookeeper.connect`, registered broker info, and joined the cluster. Traditional controller election used an ephemeral znode indicating which broker held the controller role. If the controller broker disconnected or stopped, its session expired, the znode was deleted, and remaining brokers could elect a new controller.

The active controller handled metadata change requests, updated partition states, and notified brokers. Brokers did not independently alter cluster metadata; they coordinated via the controller and ZooKeeper. This worked reliably for years, yet kept Kafka dependent on an external coordination system.

### 1.2. Metadata Is Not Record Data

Distinguish these two data groups:

| Group | Storage location in ZK mode | Examples |
|---|---|---|
| Cluster metadata | ZooKeeper and broker metadata caches | Broker registration, topic/partition assignments, controller state, ACL/config metadata |
| Application data | Partition logs on broker storage | Record key, value, headers, timestamp, and offset |

When migrating from ZooKeeper to KRaft, Kafka moves cluster metadata management to the controller quorum's metadata log. Partition logs remain on broker storage. This is not a process of copying individual business records from ZooKeeper into KRaft.

## 2. Why Did Kafka Replace ZooKeeper with KRaft?

As clusters grew, maintaining metadata in a separate system added an operational layer: teams had to install, monitor, back up, scale, and troubleshoot both Kafka and ZooKeeper. The two systems had distinct lifecycles, quorum mechanisms, and recovery workflows. Kafka metadata also had to be synchronized from ZooKeeper to controllers and brokers, adding complexity to coordination flows.

KRaft brings metadata directly inside Kafka via a controller quorum using the Raft algorithm. The controller leader writes metadata records to the metadata log and replicates them to controller followers. Once metadata commits across the quorum, controllers can recover state from the log and snapshots, and brokers receive the metadata image to handle cluster operations.

Key architectural benefits:

- Eliminates dependency on an external ZooKeeper system.
- Provides a unified consensus mechanism and metadata log for Kafka's control plane.
- Cleanly separates controller and broker roles, enabling dedicated controller deployments.
- Creates a foundation for metadata scalability and operational improvements in newer Kafka versions.
- Simplifies deployment architecture once migration is complete.

KRaft does not eliminate operational requirements. Clusters still need a controller quorum with sufficient voters, stable networking, durable storage, backups, monitoring, and metadata version upgrade workflows. The change lies in where and how Kafka manages metadata.

## 3. Comparing ZK Mode and KRaft Mode

| Aspect | Kafka with ZooKeeper | Kafka with KRaft |
|---|---|---|
| Where cluster metadata is managed | ZooKeeper ensemble | KRaft controller quorum and metadata log |
| Controller election | ZooKeeper-based broker election | Raft election among controller voters |
| Coordination components | ZooKeeper plus controller broker | Controller leader and controller followers |
| Broker registration | Brokers register with ZooKeeper | Brokers register and sync metadata with controller quorum |
| Metadata persistence | Znodes in ZooKeeper | Metadata log and snapshots in KRaft storage |
| Node configuration | `broker.id`, `zookeeper.connect` | `process.roles`, `node.id`, controller quorum settings |
| External service outside Kafka | Requires ZooKeeper | No ZooKeeper required for Kafka metadata |
| Partition data | Logs on broker storage | Still logs on broker storage |
| Cluster coordination | Externalized via ZooKeeper | Integrated inside Kafka using Raft |

```mermaid
flowchart LR
    subgraph OLD[ZK mode]
        Z[ZooKeeper ensemble]
        OC[Broker controller]
        OB[Other brokers]
        Z <--> OC
        Z <--> OB
        OC <--> OB
    end
    subgraph NEW[KRaft mode]
        QC[Controller quorum\nRaft metadata log]
        NB[Broker nodes]
        QC <--> NB
    end
    OLD -. metadata migration .-> NEW
```

One important point: ZooKeeper mode had a broker double as controller; KRaft mode can separate controllers from brokers via `process.roles=controller` and `process.roles=broker`. Development environments can use combined roles, while critical production environments should generally deploy dedicated controllers to isolate resources and failure domains.

## 4. Boundaries of Three Types of Changes

Before planning, identify precisely which task is being executed. The three activities below are related but not identical.

| Activity | What changes? | Examples |
|---|---|---|
| Kafka software upgrade | Replaces broker, controller, or client binaries/runtime with a newer version | Kafka 3.8 to 3.9 |
| ZooKeeper-to-KRaft migration | Moves cluster metadata management from ZooKeeper to KRaft quorum | ZK mode to KRaft mode in a bridge release |
| Application data migration | Copies records/topics from a source cluster or system to a target | MirrorMaker 2, Kafka Connect, export/import, or application replay |

ZooKeeper-to-KRaft migration is not merely replacing `zookeeper.connect` with a controller address. It is a staged metadata ownership handover maintaining compatibility between old controllers, KRaft controllers, and brokers. Nor is it a workflow for moving record data to a brand-new Kafka cluster.

If the goal is deploying a brand-new cluster, create a fresh KRaft cluster and configure brokers/controllers per your version. You do not need to spin up ZooKeeper just to create a new Kafka cluster.

## 5. Version Boundaries: Kafka 3.x and Kafka 4.x

ZooKeeper was marked deprecated in Kafka 3.5. Kafka 3.9 is the final major release in the 3.x line supporting ZK mode and serves as the final bridge release to perform ZooKeeper-to-KRaft migration. From Kafka 4.0 onward, ZooKeeper mode has been removed; 4.x brokers run strictly in KRaft mode.

| Version | Meaning for ZooKeeper/KRaft |
|---|---|
| Kafka prior to 3.5 | ZooKeeper mode supported; KRaft evolved through stages—check readiness per version |
| Kafka 3.5 | ZooKeeper marked deprecated; early-access migration initially introduced |
| Kafka 3.6–3.8 | KRaft continued maturing; migration support evolved across releases |
| Kafka 3.9.x | Final 3.x line supporting ZK mode; bridge release to migrate metadata before 4.x |
| Kafka 4.0 onward | KRaft only; cannot directly upgrade a cluster still running in ZK mode |

Therefore, for an existing cluster currently using ZooKeeper, the overall plan is:

```mermaid
flowchart TD
    A[Kafka cluster in ZK mode] --> B[Assess source version and compatibility]
    B --> C[Upgrade to appropriate 3.9.x bridge release]
    C --> D[Perform ZooKeeper-to-KRaft migration]
    D --> E[Verify KRaft cluster and finalize migration]
    E --> F[Upgrade to Kafka 4.x per upgrade guide]
```

Specifically, the Kafka 3.9 migration guide requires brokers to be upgraded to 3.9.1 with `inter.broker.protocol.version=3.9` before starting the migration procedure documented in that guide. This requirement applies to that bridge release and migration procedure, not as a universal setting for every Kafka version. For very old clusters, inspect intermediate upgrade steps and ZooKeeper compatibility; never assume you can jump straight from any version to 3.9.x.

## 6. Phases of ZooKeeper-to-KRaft Migration

Migration is designed so KRaft controllers take over metadata while the cluster preserves compatibility with legacy brokers. Exact phase names and details depend on version, though the Kafka 3.9 migration guide describes the following primary phases.

### 6.1. Initial Phase — Cluster Still in ZK Mode

Initially, all brokers still use ZooKeeper and have a ZooKeeper-based controller. Partition data continues serving normally. Operators prepare the bridge release, configurations, and the KRaft controller quorum.

### 6.2. Initial Metadata Load — Loading Metadata into KRaft

A KRaft controller quorum is provisioned using the existing cluster's exact cluster ID. KRaft controllers connect to ZooKeeper and read metadata to populate the KRaft metadata log. During this step, ZooKeeper remains the metadata source for the legacy cluster and brokers have not yet switched to KRaft.

### 6.3. Hybrid Phase — KRaft Controller Coordinates ZK Brokers

The KRaft controller now holds metadata while some or all brokers remain in ZK mode. During the hybrid phase, the KRaft controller continues sending required controller RPCs to ZK brokers. This allows rolling-converting brokers step by step rather than changing the entire cluster simultaneously.

### 6.4. Dual-Write Phase — KRaft Brokers, Metadata Still Written to ZooKeeper

Once brokers have converted to KRaft mode, the controller continues writing metadata back to ZooKeeper during migration. This is the dual-write phase: the cluster is nearing full KRaft operation, yet ZooKeeper still participates for compatibility.

### 6.5. Finalized — KRaft Is the Sole Metadata System

Once all brokers run in KRaft mode and verification checks pass, operators take the controllers out of migration mode. After finalization, Kafka stops writing metadata to ZooKeeper. Per the migration guide, reverting back to ZooKeeper mode is not possible after this step.

```mermaid
flowchart LR
    A[1. ZK mode\nBrokers + ZK controller] --> B[2. Initial metadata load\nKRaft quorum reads metadata from ZK]
    B --> C[3. Hybrid\nKRaft controller + ZK brokers]
    C --> D[4. Dual-write\nKRaft brokers, controller still writes ZK]
    D --> E[5. Finalized\nKRaft metadata only]
```

These phases explain why migration is not a single restart. KRaft controllers enter first to take over metadata; brokers convert via rolling restarts; and finally controllers leave migration mode.

## 7. Preparing Migration: Inventory and Prerequisites

Migration modifies the cluster's control plane. Before executing in production, rehearse the procedure in a staging environment with matching structure, versions, and configurations. Establish a change window, owners, halt criteria, and verification gates for each phase.

### 7.1. Version and Feature Inventory

- Document Kafka, ZooKeeper, Java runtime, client, Kafka Connect, Kafka Streams, and admin tool versions.
- Determine the official upgrade path from the source version to the bridge release. Older clusters may require one or more intermediate upgrades.
- Check whether features in use are supported in KRaft on the target version.
- Audit custom authorizers, ACLs, delegation tokens, quotas, dynamic configurations, listeners, and security mechanisms.
- Check whether connectors/plugins or third-party tools directly depend on ZooKeeper.
- Confirm brokers have healthy log directories; resolve storage issues before migrating.

The Kafka 3.9 migration guide requires brokers at software version 3.9.1 and inter-broker protocol version 3.9 before starting the documented workflow. Do not alter the metadata version or inter-broker protocol version while migration is in progress, as doing so can corrupt the transition state.

### 7.2. Backups and Recovery Readiness

- Back up broker, controller, ZooKeeper, ACL, and dynamic configurations.
- Back up ZooKeeper following procedures suited to your version and topology; test restoring/reading the backup.
- Ensure partition data on brokers has healthy replicas and ISR meeting fault tolerance policies.
- Record the cluster ID, broker IDs, topic/partition assignments, replication factors, ACLs, and critical configurations.
- Record baseline metrics: offline partitions, under-replicated partitions, request latency, controller state, disk usage, and consumer lag.
- Designate who holds authority to approve finalization; never finalize merely because brokers started cleanly.

A ZooKeeper backup does not replace broker partition data backups. Conversely, backing up broker log directories does not replace saving ZooKeeper metadata and configurations. The two datasets serve different roles.

### 7.3. Checking IDs and Cluster Identity

KRaft uses a single shared `node.id` namespace across brokers and controllers. During migration, node IDs for new controllers must differ from all existing `broker.id` values. When an old broker converts to KRaft, keep that broker's ID as its `node.id` so metadata recognizes it as the same node.

The new controller quorum must use the exact cluster ID of the existing ZooKeeper cluster. Never generate a new cluster ID for migration controllers, because KRaft metadata must belong to the same cluster identity as existing broker data.

## 8. Key Configurations During Migration

The following examples illustrate primary properties per the Kafka 3.9.1 migration guide. These are not complete production configs. Listeners, security protocols, TLS/SASL, advertised addresses, storage paths, controller quorum sizes, and environment-specific settings must be reviewed prior to use.

### 8.1. KRaft Controller in Migration Mode

A KRaft controller requires role, node ID, controller listener, quorum bootstrap, plus ZooKeeper connection info and the migration flag:

```properties
process.roles=controller
node.id=3000
controller.quorum.bootstrap.servers=controller-1:9093,controller-2:9093,controller-3:9093
controller.listener.names=CONTROLLER
listeners=CONTROLLER://:9093

# Migration mode: KRaft controller still syncs with ZooKeeper
zookeeper.metadata.migration.enable=true
zookeeper.connect=zk-1:2181,zk-2:2181,zk-3:2181

# Broker listener used for controller RPCs to brokers
inter.broker.listener.name=PLAINTEXT
```

Controllers must be formatted with the cluster ID read from the existing cluster. The controller quorum needs a voter count and failure domains matching fault tolerance requirements. This example uses dynamic quorum bootstrap addresses per the bridge version's configuration; do not apply these exact properties unchanged to Kafka 3.8 or 4.x.

### 8.2. ZK Broker Placed in Migration Mode

The broker keeps `broker.id`, keeps connecting to ZooKeeper, and adds settings to communicate with the KRaft controller quorum:

```properties
broker.id=0
listeners=PLAINTEXT://:9092
advertised.listeners=PLAINTEXT://broker-1:9092
listener.security.protocol.map=PLAINTEXT:PLAINTEXT,CONTROLLER:PLAINTEXT

inter.broker.protocol.version=3.9
zookeeper.metadata.migration.enable=true
zookeeper.connect=zk-1:2181,zk-2:2181,zk-3:2181

controller.quorum.bootstrap.servers=controller-1:9093,controller-2:9093,controller-3:9093
controller.listener.names=CONTROLLER
```

Brokers are rolling-restarted per procedure to enter migration mode. Once the final broker starts with the required settings, metadata migration can begin automatically. Controller logs report completion of metadata migration; cross-check against the version guide and cluster metrics rather than relying on a single log line.

### 8.3. Broker After Converting to KRaft

Once metadata migration completes and you reach the broker conversion step, configure each broker as a KRaft broker:

```properties
process.roles=broker
node.id=0
listeners=PLAINTEXT://:9092
advertised.listeners=PLAINTEXT://broker-1:9092
listener.security.protocol.map=PLAINTEXT:PLAINTEXT,CONTROLLER:PLAINTEXT

controller.quorum.bootstrap.servers=controller-1:9093,controller-2:9093,controller-3:9093
controller.listener.names=CONTROLLER
```

In this example, `node.id=0` preserves the broker's previous ID (`broker.id=0`). A broker converted to KRaft no longer has `zookeeper.connect` or the `zookeeper.metadata.migration.enable` flag. Under KRaft, metadata version is managed via feature levels; do not continue setting `inter.broker.protocol.version` as done in ZK mode during migration.

If the legacy cluster used `kafka.security.authorizer.AclAuthorizer`, the migration guide requires switching to `org.apache.kafka.metadata.authorizer.StandardAuthorizer` when converting brokers to KRaft. Review ACLs, principal mapping, and security configurations separately to ensure access controls remain intact.

## 9. Operational Migration Workflow

Follow the exact sequence in the migration guide for your bridge version. The general workflow consists of:

1. **Complete preflight:** upgrade brokers to the required bridge version, set the protocol version per guide, and check feature compatibility, storage, backups, and logging.
2. **Provision the controller quorum:** create the KRaft controller quorum with the exact cluster ID, node IDs distinct from broker IDs, migration mode enabled, and ZooKeeper connectivity.
3. **Put brokers into migration mode:** add controller quorum bootstrap/listener settings and the migration flag; rolling-restart brokers per guide.
4. **Wait for metadata load:** monitor controller logs, quorum state, metadata, and migration errors until controllers confirm metadata loading completed.
5. **Convert each broker to KRaft:** replace `broker.id` with `node.id` keeping the same value, add `process.roles=broker`, retain controller quorum settings, remove ZooKeeper and migration flags from the broker; rolling-restart one broker at a time.
6. **Verify the entire cluster:** confirm all brokers register with the controller quorum, partitions/replicas are stable, clients work, and ACLs and integrations behave properly.
7. **Finalize controller migration:** remove `zookeeper.metadata.migration.enable` and `zookeeper.connect` from controllers; restart controllers one by one per the migration guide.
8. **Deprovision ZooKeeper:** do this only after migration is finalized, all checks pass, and you have confirmed ZooKeeper serves no other systems.

Throughout the process, never arbitrarily change the metadata version or inter-broker protocol version. Never skip verification steps to save time. In production, keep ZooKeeper and necessary backups intact until finalization is formally approved per the operational runbook.

## 10. Post-Migration Verification

Migration is operationally complete only when the control plane, broker data plane, and clients all operate stably.

| Item | What to confirm |
|---|---|
| Controller quorum | Valid leader elected, all voters participating, and metadata log replicating/committing |
| Broker registration | Every broker registers in the KRaft cluster with its exact node ID |
| Cluster identity | Cluster ID matches the source cluster |
| Topic metadata | Topics, partition counts, replica assignments, and key configs preserved accurately |
| Partition health | Zero offline partitions; under-replicated partitions back to expected baseline |
| Producers/consumers | Client bootstrap, produce, consume, offset commits, and transactions working |
| Security | ACLs, authentication, authorization, and principal mapping verified |
| Connect/Streams | Connectors, state stores, changelogs, repartition topics, and internal topics healthy |
| Monitoring | Alerts, metrics, and dashboards updated for KRaft controllers/brokers |
| ZooKeeper dependency | No Kafka brokers or controllers still rely on ZooKeeper after finalization |

You can use KRaft admin tools such as `kafka-metadata-quorum.sh` to inspect quorum status/replication and topic/group CLIs to verify application state. Command syntax varies by version; use the exact CLI bundled with your bridge or target release.

Examples of verification checks to run:

```bash
# Inspect metadata quorum (choose bootstrap flag supported by your version)
bin/kafka-metadata-quorum.sh --bootstrap-server broker-1:9092 describe --status

# Inspect brokers and partitions of a representative topic
bin/kafka-topics.sh --bootstrap-server broker-1:9092 --describe --topic orders

# Inspect consumer groups and lag
bin/kafka-consumer-groups.sh --bootstrap-server broker-1:9092 --describe --group billing-service
```

These commands are post-migration verification examples, not migration execution commands. Check option names for your running Kafka version before putting them into automation.

## 11. Rollback and the Point of No Return

During phases prior to finalization, the migration guide provides procedures to revert to ZK mode depending on the last completed step. This is a conditional procedure: you must know the exact stage reached, handle controller epochs and migration state in ZooKeeper, restore broker configs, and restart in exact order. Do not treat rollback as simply re-enabling `zookeeper.connect`.

Once migration is finalized, Kafka does not support reverting to ZooKeeper mode. If a severe issue is discovered after finalization, remediation must rely on backups, metadata/data recovery capabilities, and disaster recovery plans; pre-finalization revert procedures cannot be used.

| State | Ability to revert to ZK mode |
|---|---|
| Preparing only, migration not enabled | Have not left ZK mode; cancel preparation per plan |
| Controller quorum provisioned | Can deprovision the quorum per guide |
| Entered migration mode or converted part of brokers | Revert procedure may exist, but must properly handle controller epochs and migration state |
| Converted all brokers, not yet finalized | Revert only via the exact matching section of the migration guide; assess risks carefully |
| Finalized | Reverting to ZooKeeper mode is not supported |

Therefore, finalization is the decisive boundary. Only finalize after verifying metadata, partitions, replicas, security, clients, and integrated systems over a sufficient observation window to surface issues.

## 12. Common Pitfalls and Prevention

| Symptom | Common cause | Remediation / checks |
|---|---|---|
| KRaft controller fails to load metadata | Wrong cluster ID, unstable controller quorum, wrong ZooKeeper/listener config | Verify cluster ID, node IDs, quorum bootstrap, controller logs, and ZooKeeper connection |
| Controller node ID collides with broker ID | Did not inventory IDs before provisioning controllers | Ensure controller IDs differ from all existing broker IDs; KRaft shares one node ID namespace |
| Broker cannot connect to controller | Missing controller listener in protocol map or wrong advertised/bootstrap address | Check listeners, DNS, firewalls, TLS/SASL, and controller quorum addresses |
| Migration stalls mid-phase | Unsupported feature, log directory errors, or inconsistent migration state | Inspect migration logs, feature compatibility, and fix storage before continuing |
| Offline partitions or ISR shrink | Incorrect broker restart order, replication not caught up, or broker storage/network failure | Check partition state, replica logs, broker health, and recover one node at a time |
| ACLs stop working after converting brokers | Authorizer or principal mapping still using ZK-mode settings | Review `StandardAuthorizer`, ACLs, listeners, and authentication |
| Attempting direct upgrade from ZK cluster to Kafka 4.x | Skipped bridge release and migration | Halt upgrade plan; follow official upgrade path through Kafka 3.9 migration |
| Unable to roll back after incident | Migration already finalized | Execute disaster recovery plan; do not try to re-enable ZooKeeper config |

## 13. Pre-Finalization Approval Checklist

- [ ] Verified bridge release and upgrade path suitable for source version.
- [ ] Confirmed all features in use are supported in KRaft.
- [ ] Backed up and tested recovery of ZooKeeper metadata and broker data.
- [ ] Controller quorum uses exact cluster ID and node IDs distinct from broker IDs.
- [ ] All brokers converted to KRaft, preserving IDs, and registered successfully.
- [ ] Controller quorum healthy with normal metadata log replication/commit.
- [ ] Topics, partitions, replicas, ISR, and consumer offsets verified.
- [ ] Producers, consumers, transactions, Connect, Streams, and critical clients smoke-tested.
- [ ] ACLs, authentication, authorization, quotas, and dynamic configs verified.
- [ ] Monitoring, alerts, and operational runbooks updated.
- [ ] Formal sign-off obtained for finalization and disaster recovery plan.

## 14. Self-Check Questions

1. What kind of data did ZooKeeper store in legacy Kafka? Why is ZooKeeper said not to store business records?
2. How was the controller broker elected in ZK mode?
3. What component replaces ZooKeeper in KRaft, and how is metadata stored?
4. Why does metadata migration not equal copying partition data?
5. Distinguish Kafka software upgrade, ZooKeeper-to-KRaft migration, and data migration.
6. How do Kafka 3.9 and Kafka 4.0 differ regarding ZooKeeper support?
7. Why must new controllers use the same cluster ID while avoiding existing broker IDs for their node IDs?
8. How do the hybrid phase and dual-write phase differ in broker state?
9. Why should metadata version or inter-broker protocol version not be changed mid-migration?
10. What makes finalization the point of no return for rolling back to ZooKeeper?

## References

- [Apache Kafka 3.9 — KRaft and ZooKeeper to KRaft Migration](https://kafka.apache.org/39/operations/kraft/): terminology, migration phases, prerequisites, controller quorum, broker migration, finalization, and revert.
- [Apache Kafka 3.9.0 Release Announcement](https://kafka.apache.org/blog/2024/11/06/apache-kafka-3.9.0-release-announcement/): Kafka 3.9 is the final major release with ZooKeeper mode and the bridge release before Kafka 4.0.
- [Apache Kafka 4.0 — Upgrading](https://kafka.apache.org/40/getting-started/upgrade/): Kafka 4.0 supports only KRaft and requires ZK clusters to migrate prior to upgrading.
- [Apache Kafka 4.4 — KRaft vs ZooKeeper](https://kafka.apache.org/44/getting-started/zk2kraft/): differences in configuration, metrics, and behavior between the two modes.

> Migration procedures depend on the source Kafka version, bridge release, and target version. Configurations in this lesson illustrate technical boundaries only; always consult the official migration guide for your exact versions before operating on a live cluster.
