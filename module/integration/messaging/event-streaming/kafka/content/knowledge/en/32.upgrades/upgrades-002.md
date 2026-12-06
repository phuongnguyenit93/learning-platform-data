# Distinguishing Software Version from `metadata.version` and Feature Levels

When upgrading Apache Kafka, three distinct concepts are easily lumped together under the word "version": the software version running on brokers/controllers/clients, the cluster's metadata version, and the feature level of individual features. They are related, but they are not the same value.

A cluster can already be running Kafka 4.4.0 binaries on all brokers while keeping `metadata.version` at 4.3. In that state, the new binaries are installed, but the cluster is not yet permitted to use the new metadata changes of 4.4. Conversely, an individual feature such as `kraft.version` or `share.version` can be upgraded independently according to its compatibility requirements.

Understanding these three layers clearly enables safe rolling upgrades, helps you know when a rollback window remains open, and prevents activating metadata changes before the entire cluster is ready.

## 1. Lesson Objectives

After this lesson, you will be able to:

- Distinguish between a Kafka software release, `metadata.version`, feature levels, and API versions.
- Explain why upgraded binaries can still keep the metadata version at an older level.
- Read `SupportedMinVersion`, `SupportedMaxVersion`, `FinalizedVersionLevel`, and `Epoch` from `kafka-features.sh describe`.
- Use `version-mapping` to view the feature levels corresponding to a Kafka release.
- Distinguish `metadata.version` from independent features such as `kraft.version`, `group.version`, `streams.version`, and `share.version`.
- Execute the procedure of upgrading software first, verifying compatibility, and only then finalizing feature levels.
- Assess rollback limits once metadata has changed.
- Recognize KRaft constraints and upgrade requirements in Kafka 4.x.

## 2. Three Version Layers to Distinguish

### 2.1. Kafka Software Version

The software version is the binary version installed and running on each component:

- Broker.
- KRaft controller.
- Kafka Connect worker.
- Kafka Streams application.
- Producer/consumer client library.
- Administrative tools and integration libraries.

Example:

~~~text
Kafka broker: 4.4.0
KRaft controller: 4.4.0
Kafka Connect worker: 4.3.0
Spring Kafka application: using Kafka client 3.x
~~~

Components do not all have to be upgraded at the same time. During a rolling upgrade, a cluster can temporarily run multiple software versions across different nodes if the source and target versions fall within the compatibility range supported by Kafka documentation.

The software version determines:

- The code and bug fixes contained in the binary.
- Which feature levels a node is capable of supporting.
- Which Kafka API versions a node can serve.
- Available configurations, libraries, and tools.
- The ability to read/write metadata and records at the levels supported by the binary.

Installing a new binary does not automatically mean the cluster has enabled every new feature of that release.

### 2.2. Metadata Version

`metadata.version` is the cluster-level feature version used in KRaft to control changes related to metadata record formats and RPCs/semantics that require coordination across nodes.

Kafka metadata includes information such as:

- Topics and partitions.
- Replica assignments and leaders.
- Broker/controller registrations.
- Resource configurations stored in cluster metadata.
- Records controlling cluster state.

Each metadata version is named after the release and an inter-version revision, for example:

~~~text
3.9-IV0
4.0-IV1
4.4-IV2
~~~

`IV0`, `IV1`, `IV2` are metadata revisions within a release line. A single release may have multiple metadata versions if metadata changes occur across developments.

Metadata version also has a numeric feature level. In Kafka 4.4 source code, `4.4-IV2` corresponds to feature level `33`:

~~~text
metadata.version = 4.4-IV2
feature level    = 33
~~~

These are two representations of the same metadata level. Operators typically see names like `4.4-IV2` in tool output; internally, feature records store the numeric level.

Metadata version:

- Is the finalized state for the cluster.
- Is used by nodes to decide which metadata capabilities are enabled.
- Is not the installed binary version.
- Is not a per-topic version.
- Is not a per-consumer-group version.
- Does not increment automatically just because brokers run a new binary.

### 2.3. Feature Level

Kafka has a versioning mechanism for individual features. Each feature has a name and a set of supported levels.

Examples:

| Feature | General Meaning |
|---|---|
| `metadata.version` | Metadata format and capabilities related to cluster metadata |
| `kraft.version` | Capabilities of the KRaft controller quorum |
| `group.version` | Capabilities/protocols for consumer groups |
| `streams.version` | Capabilities/protocols for Kafka Streams groups |
| `share.version` | Capabilities/protocols for share groups |

A feature level is the version level of that specific feature. Levels from two different features cannot be compared directly to conclude which feature is newer.

For example:

~~~text
kraft.version = 1
share.version = 2
~~~

This does not mean share groups are "newer" than KRaft because 2 is greater than 1. The two numbers belong to two independent version spaces.

For some features, level 0 means "new capability not yet enabled" or a baseline state; the exact meaning depends on the feature. Never assume level 0 always means the feature is disabled. For example, `kraft.version=0` can represent a static controller quorum in a KRaft cluster.

`metadata.version` is also a feature within the feature versioning system. Therefore, one can say "metadata feature level," but `metadata.version` should not be treated as the name for every Kafka feature level.

## 3. Diagram of Relationships Between Software and Feature Levels

~~~mermaid
flowchart TB
    A["Kafka software release<br/>4.4.0"] --> B["Node capabilities<br/>SupportedMin / SupportedMax"]
    B --> C["Cluster feature state<br/>FinalizedVersionLevel"]
    C --> D["metadata.version<br/>4.4-IV2 / level 33"]
    C --> E["kraft.version<br/>e.g. level 1"]
    C --> F["group.version"]
    C --> G["streams.version"]
    C --> H["share.version"]
    I["Kafka client release"] --> J["Client API capabilities"]
    K["Broker API versions"] --> J
~~~

You can think of it as:

- Software version is the code installed on the node.
- Supported feature range is the set of levels that code is able to understand.
- Finalized feature level is the level the cluster is actually using.
- Client API versions are the set of request/response protocols that clients and brokers can negotiate.

During a rolling upgrade, newer nodes can support higher feature levels while the cluster keeps the older feature level. This is the mechanism that allows upgrading software node by node before enabling new capabilities.

## 4. Example: Kafka 4.4.0 with `metadata.version` Still at 4.3

Suppose the initial cluster is:

~~~text
Broker 1: Kafka 4.3.0
Broker 2: Kafka 4.3.0
Broker 3: Kafka 4.3.0
metadata.version: 4.3-IV0
~~~

The operations team begins a rolling upgrade to 4.4.0:

~~~text
Broker 1: Kafka 4.4.0
Broker 2: Kafka 4.3.0
Broker 3: Kafka 4.3.0
metadata.version: 4.3-IV0
~~~

After upgrading broker 2:

~~~text
Broker 1: Kafka 4.4.0
Broker 2: Kafka 4.4.0
Broker 3: Kafka 4.3.0
metadata.version: 4.3-IV0
~~~

After all brokers are running 4.4.0 and the cluster has been verified:

~~~text
Broker 1: Kafka 4.4.0
Broker 2: Kafka 4.4.0
Broker 3: Kafka 4.4.0
metadata.version: 4.3-IV0
~~~

At this point:

- Binaries have been upgraded.
- The 4.4 brokers are capable of supporting higher metadata versions.
- The cluster is still using the old metadata version.
- New metadata changes have not yet been finalized.

Once the cluster is confirmed stable and ready to use the new capabilities, the operator executes the corresponding feature upgrade.

This is an intentional state in the upgrade workflow. Do not treat seeing two different versions as an automatic error.

## 5. Distinguishing `metadata.version` from API Versions

Kafka has several different types of protocol/API versions.

### 5.1. Metadata Version

Metadata version governs metadata capabilities and related RPC/record changes coordinated at the cluster level. It is managed through feature versioning.

### 5.2. Kafka API Versions

The Kafka protocol includes many APIs, such as:

- Produce.
- Fetch.
- Metadata.
- FindCoordinator.
- JoinGroup.
- SyncGroup.
- Heartbeat.
- DescribeConfigs.
- AlterPartition.

Each API has its own version range. Clients and brokers negotiate an appropriate API version when communicating.

A broker can support many different API versions; API version is not `metadata.version`. To inspect the API versions supported by a broker/controller, use the API versions tool appropriate for the release.

In Kafka 4.4, `kafka-cluster.sh api-versions` can display the API versions supported by a broker or controller:

~~~bash
bin/kafka-cluster.sh api-versions --bootstrap-server kafka-1:9092
~~~

You can use `--bootstrap-controller` to query a controller endpoint if the tool/release supports that connection path.

### 5.3. Inter-Broker Protocol Version

In ZooKeeper-era procedures, operators often encountered configurations such as:

~~~properties
inter.broker.protocol.version=3.8
log.message.format.version=3.8
~~~

This was the historical upgrade mechanism for controlling protocol/message formats between brokers.

In KRaft, `metadata.version` replaces and expands the role of versioning cluster metadata/feature capabilities. `inter.broker.protocol.version` is no longer the feature-level control mechanism for KRaft; Kafka 4.x only supports KRaft and ZooKeeper-era configurations have been removed.

Do not copy an upgrade procedure verbatim from Kafka 2.x or ZooKeeper-mode documentation onto a modern KRaft cluster.

## 6. Reading Output from `kafka-features.sh describe`

Command to inspect feature state:

~~~bash
bin/kafka-features.sh --bootstrap-server kafka-1:9092 describe
~~~

With KRaft, you can connect directly to the controller quorum:

~~~bash
bin/kafka-features.sh --bootstrap-controller controller-1:9093 describe
~~~

Authentication configs can be passed via `--command-config`:

~~~bash
bin/kafka-features.sh --bootstrap-server kafka-1:9092 --command-config admin-client.properties describe
~~~

Output looks like:

~~~text
Feature: metadata.version
  SupportedMinVersion: ...
  SupportedMaxVersion: ...
  FinalizedVersionLevel: ...
  Epoch: ...

Feature: kraft.version
  SupportedMinVersion: ...
  SupportedMaxVersion: ...
  FinalizedVersionLevel: ...
  Epoch: ...
~~~

Meaning of the fields:

| Field | Meaning |
|---|---|
| `SupportedMinVersion` | Lowest feature level supported by the queried node |
| `SupportedMaxVersion` | Highest feature level supported by the queried node |
| `FinalizedVersionLevel` | Feature level finalized in the cluster |
| `Epoch` | Epoch of the reported feature/metadata state |

### 6.1. `SupportedMinVersion` and `SupportedMaxVersion`

These two values reflect the capability of the software running on the queried node.

During a rolling upgrade, newer nodes may have a higher `SupportedMaxVersion` than older nodes. The cluster cannot finalize a feature level until the required participating nodes support that level.

Do not inspect only one broker and conclude the entire cluster supports the target level. Verify brokers and controllers according to topology, especially while the cluster is in a mixed-version state.

### 6.2. `FinalizedVersionLevel`

This is the feature level the cluster is currently using.

Example:

~~~text
SupportedMaxVersion: 4.4-IV2
FinalizedVersionLevel: 4.3-IV0
~~~

This indicates the binary is capable of supporting the newer metadata level, but the cluster is still running on the older finalized level.

### 6.3. `Epoch`

Epoch helps identify feature/metadata update iterations. When a feature changes, the epoch can increase. Use it to correlate state across checks and controller logs; do not treat epoch as a software version.

### 6.4. Querying a Specific Node

The command accepts `--node-id` to send the request to a specific node:

~~~bash
bin/kafka-features.sh --bootstrap-server kafka-1:9092 describe --node-id 2
~~~

Check the actual node IDs and roles of each node. For dedicated controllers, use the bootstrap controller endpoint and the corresponding controller node ID.

## 7. Viewing Feature Mapping for a Kafka Release

Do not guess the feature levels of a release. Use `version-mapping` to view the mapping provided by the exact Kafka binary version.

~~~bash
bin/kafka-features.sh version-mapping --release-version 4.4
~~~

This command displays:

- Metadata version and its corresponding numeric level.
- Default level of each production feature in the selected release.

Example metadata mapping in Kafka 4.4:

~~~text
metadata.version = 4.4-IV2
metadata feature level = 33
~~~

Other features are printed according to the binary's mapping. Use the actual output of the target release instead of copying levels from an old article.

### 7.1. Why Is `version-mapping` Important?

Suppose a cluster is running Kafka 4.3 and preparing to upgrade to 4.4:

1. Upgrading binaries does not mean all features must be enabled immediately.
2. The mapping shows the default levels corresponding to release 4.4.
3. The operator compares the mapping against current feature state.
4. After confirming compatibility, the operator finalizes feature levels.

The mapping is reference information for upgrade planning. It makes no changes to the cluster.

## 8. Independent Feature Levels: Practical Examples

### 8.1. `kraft.version`

`kraft.version` controls capabilities of the KRaft controller quorum.

An important example is dynamic controller membership:

| Level | General Meaning |
|---:|---|
| 0 | Static quorum |
| 1 | Supports dynamic quorum/controller membership |

You can inspect it with:

~~~bash
bin/kafka-features.sh --bootstrap-controller controller-1:9093 describe
~~~

To upgrade the feature individually:

~~~bash
bin/kafka-features.sh --bootstrap-server kafka-1:9092 upgrade --feature kraft.version=1 --dry-run
~~~

Only after confirming configs, versions, and quorum meet requirements should you run the actual upgrade command:

~~~bash
bin/kafka-features.sh --bootstrap-server kafka-1:9092 upgrade --feature kraft.version=1
~~~

After the feature is finalized, verify again:

~~~bash
bin/kafka-features.sh --bootstrap-controller controller-1:9093 describe
~~~

`kraft.version=1` does not mean "enable KRaft mode" on a ZooKeeper cluster. It is a feature version within a KRaft cluster. A static quorum can be migrated to a dynamic quorum starting in Kafka 4.1, but this is a separate migration: after upgrading `kraft.version` to level 1, the operator must update configurations across all nodes, remove `controller.quorum.voters`, and use `controller.quorum.bootstrap.servers` per the KRaft upgrade guide. Upgrading the feature level alone does not replace these configuration steps.

Before changing `controller.quorum.voters` or `controller.quorum.bootstrap.servers`, follow the corresponding KRaft controller membership procedure. Do not change quorum configs simply because you see the level increased.

### 8.2. `share.version`

Kafka 4.4 includes share group DLQ functionality, which is activated when `share.version` is upgraded to level 2.

Example:

~~~bash
bin/kafka-features.sh --bootstrap-server kafka-1:9092 upgrade --feature share.version=2 --dry-run
~~~

After checking feature dependencies and cluster prerequisites, the operator performs the actual upgrade.

Remember: broker software may already be 4.4, yet share group DLQ will not work if the required feature level has not been finalized.

### 8.3. `group.version` and `streams.version`

Features like `group.version` and `streams.version` control capabilities/protocols related to consumer groups and Kafka Streams groups.

They can change group protocol compatibility. For example, a new protocol version may change how the coordinator handles groups, rebalances, or assignments.

Do not increase group feature levels just to "match version numbers" with the broker. First check:

- Do all brokers support the target level?
- Do client libraries and applications support that protocol?
- Does the feature have dependencies on `metadata.version` or other features?
- Are there behavior changes that limit rollback?

Use `feature-dependencies` to inspect specific dependencies instead of guessing.

## 9. `metadata.version` Can Increase Multiple Times in One Release

Do not assume each software release has only one metadata version.

Kafka 4.4 has multiple metadata revisions used to gate different changes:

~~~text
4.4-IV1: supports CIDR notation in ACL host patterns
4.4-IV2: supports unregistering a controller from cluster metadata
~~~

These two examples show that a single software release can have multiple metadata versions. Each revision is a separate feature gate milestone; do not deduce that a release always has all of IV0, IV1, IV2. Revisions are added when metadata/RPC changes require versioning. Thus:

- `4.4.0` is the software release.
- `4.4-IV2` is the metadata version.
- `33` is the numeric feature level of that metadata version.

Some feature changes require a specific metadata version. For example, in Kafka 4.4, unregistering a controller requires `metadata.version=4.4-IV2`. This illustrates how a metadata version can be a prerequisite for a new API/capability.

## 10. Safe Upgrade Procedure

An upgrade procedure has two major phases: upgrading software across nodes, then finalizing cluster feature levels.

~~~mermaid
flowchart TD
    A["Inventory software, roles, clients, feature state"] --> B["Read upgrade guide for source and target"]
    B --> C["Check prerequisites, backup, health"]
    C --> D["Rolling upgrade broker/controller binaries"]
    D --> E["Verify all nodes support target levels"]
    E --> F["Test cluster behavior and application compatibility"]
    F --> G["version-mapping + dry-run"]
    G --> H["Finalize release/feature levels"]
    H --> I["describe and verify features/APIs"]
    I --> J["Monitor, update runbooks and client rollout"]
~~~

### Step 1: Cluster Inventory

Record:

- Software version of each broker.
- Software version of each controller.
- Node roles: broker, controller, or combined.
- Kafka client versions.
- Connect worker and connector plugin versions.
- Kafka Streams application versions.
- Current `metadata.version`.
- Current feature levels.
- Static/dynamic KRaft quorum.
- Storage directory format/tool version if planning to reuse data directories on rollback.

Use:

~~~bash
bin/kafka-features.sh --bootstrap-server kafka-1:9092 describe
~~~

Save the output before making changes.

### Step 2: Verify Upgrade Path

Read the upgrade guide for the exact source and target versions. Check:

- Is the source version supported for a direct upgrade?
- Is upgrading through an intermediate release required?
- Must ZooKeeper be migrated to KRaft first?
- What is the minimum client version?
- Are any APIs/configs removed?
- Are there metadata changes?
- Does any feature finalize automatically when running a release upgrade?
- Are there separate migration requirements for Streams, Connect, or plugins?

Kafka 4.4 example:

- Supports KRaft only; ZooKeeper mode has been removed.
- Direct server upgrade is documented from Kafka 3.3.x through 4.3.0.
- KRaft clusters older than 3.3.x are recommended to go through Kafka 3.9.x.
- ZooKeeper clusters must migrate to KRaft before upgrading to 4.4.

Never apply one upgrade path universally to all versions.

### Step 3: Check Applications and Clients

Broker upgrades and client upgrades are related but independent tasks.

Check:

- Java client version.
- Spring Kafka version.
- Kafka Streams APIs used.
- Connect plugin compatibility.
- Custom serializers/deserializers.
- Interceptors, partitioners, and callbacks.
- Deprecated/removed APIs or configs.
- Whether applications use new protocol features.

Kafka 4.0 removed many legacy APIs; documentation requires appropriate minimum broker/client versions before upgrading to 4.0. Do not inspect only the broker binary and conclude applications are compatible.

### Step 4: Operational Preparation

Before a rolling upgrade:

- Confirm the cluster is healthy.
- Confirm there are no offline partitions.
- Check ISR and controller quorum.
- Check disk, network, and replication lag.
- Confirm backup/restore plan and cluster ID.
- Save broker/controller configs.
- Save current feature state.
- Verify ACL permissions for required Admin APIs.
- Prepare log monitoring and alerts.

Do not upgrade the metadata version while the cluster is missing replicas or the controller quorum is unstable.

### Step 5: Rolling Software Upgrade

For brokers, upgrade one node at a time per the upgrade guide. Never stop all brokers simultaneously.

For dedicated KRaft controllers, upgrade in an order and cadence that ensures the quorum maintains a working majority. Do not restart a majority of voters simultaneously. In combined mode, broker and controller share the same node, so controllers cannot be rolled/scaled independently of brokers.

During this phase, keep feature levels at the old level until all required nodes run binaries supporting the target.

### Step 6: Verify Feature Support

After the rolling upgrade:

~~~bash
bin/kafka-features.sh --bootstrap-server kafka-1:9092 describe
~~~

Check that nodes, controllers, and brokers report `SupportedMaxVersion` high enough for the target feature level.

Also check:

- Broker registration.
- Controller quorum.
- Partition leadership.
- ISR.
- Produce/Fetch.
- Consumer group stability.
- Connect task state.
- Streams thread/task state.
- Application error rate and latency.

### Step 7: Inspect Mapping and Dry-Run

View the mapping:

~~~bash
bin/kafka-features.sh version-mapping --release-version 4.4
~~~

Dry-run the release upgrade:

~~~bash
bin/kafka-features.sh --bootstrap-server kafka-1:9092 upgrade --release-version 4.4 --dry-run
~~~

Dry-run validates the operation without executing the feature update. Read the output and resolve any dependency/compatibility errors before running for real.

Carefully review the list of features that will change. A release-based upgrade updates multiple production feature levels according to the mapping, not just `metadata.version`. If the mapping upgrades `kraft.version` from 0 to 1, also plan the static-to-dynamic quorum migration and update controller configurations across all nodes per the KRaft guide; do not treat a release upgrade as changing just one number.

### Step 8: Finalize Feature Levels

Once the cluster is verified, run the release upgrade command per the target version's guide:

~~~bash
bin/kafka-features.sh --bootstrap-server kafka-1:9092 upgrade --release-version 4.4
~~~

This command updates production feature levels according to the release mapping. It does not install binaries, restart brokers, or replace the software rolling upgrade.

If you only want to upgrade a specific feature, use `--feature feature-name=level` after verifying dependencies and compatibility.

### Step 9: Post-Finalization Verification

Re-run:

~~~bash
bin/kafka-features.sh --bootstrap-server kafka-1:9092 describe
~~~

Verify:

- `FinalizedVersionLevel`.
- Finalized metadata version.
- Independent features.
- `Epoch`.
- Supported API versions.
- Application behavior.

Do not merely look for the upgrade command returning success. Confirm the feature state in the cluster and test business flows.

### Step 10: Post-Upgrade Monitoring

Monitor over a window suited to traffic:

- Broker/controller logs.
- Request error rate.
- Produce/Fetch latency.
- Under-replicated/offline partitions.
- Consumer lag and rebalances.
- Streams/Connect task errors.
- Disk/network/CPU.
- Authentication/authorization errors.
- Business SLIs/SLOs.

If new features were enabled, specifically test the behavior of those features.

## 11. Essential Feature Management Commands

### 11.1. Describe

View current feature state:

~~~bash
bin/kafka-features.sh --bootstrap-server kafka-1:9092 describe
~~~

### 11.2. Version Mapping

View feature levels corresponding to a release:

~~~bash
bin/kafka-features.sh version-mapping --release-version 4.4
~~~

### 11.3. Feature Dependencies

Check dependencies of a feature level:

~~~bash
bin/kafka-features.sh feature-dependencies --feature share.version=2
~~~

If multiple features need checking, pass multiple `--feature` arguments per the tool's syntax.

### 11.4. Upgrade a Single Feature

~~~bash
bin/kafka-features.sh --bootstrap-server kafka-1:9092 upgrade --feature kraft.version=1 --dry-run
~~~

After verification:

~~~bash
bin/kafka-features.sh --bootstrap-server kafka-1:9092 upgrade --feature kraft.version=1
~~~

### 11.5. Upgrade by Release

~~~bash
bin/kafka-features.sh --bootstrap-server kafka-1:9092 upgrade --release-version 4.4 --dry-run
~~~

Execute for real only after dry-run and operational checks pass.

### 11.6. Downgrade Feature

The tool includes a downgrade command to lower a feature level when versions and metadata allow. However, do not treat this as a safe rollback button for all features.

Some metadata versions contain irreversible metadata changes. Kafka may reject downgrade to protect the cluster. The tool has an `--unsafe` option in certain downgrade/disable commands, but this operation can corrupt metadata or leave the cluster unable to read old state. Never use `--unsafe` as a routine recovery plan.

### 11.7. Note on `--metadata`

In older Kafka documentation, operators commonly used:

~~~bash
bin/kafka-features.sh upgrade --metadata 3.9
~~~

In the current CLI, `--metadata` is deprecated. Use:

~~~bash
bin/kafka-features.sh --bootstrap-server kafka-1:9092 upgrade --release-version 4.4
~~~

Or upgrade a specific feature using `--feature` if that is the intentional goal.

Always check `kafka-features.sh --help` on the exact running binary; syntax can change between releases.

## 12. Rollback: The Boundary Lies at Feature/Metadata State

Software rollback and metadata downgrade are two different operations.

### 12.1. Before Finalizing New Feature Levels

If only binaries were upgraded without finalizing new metadata/feature levels, the cluster may still be within the old-and-new software compatibility window.

In this situation, binary rollback may be feasible if:

- Kafka's upgrade path permits it.
- The current metadata version is still supported by the old binary.
- No new features/APIs requiring the new binary have been used.
- Data directories and storage formats are compatible.
- Clients/apps have not written data in formats the old binary cannot understand.

Do not assume rollback is always safe just because the feature upgrade has not been run. Check the exact source/target version guide.

### 12.2. After Finalizing a New `metadata.version`

Once metadata version is upgraded, the cluster can begin writing metadata records in the new format or using new RPCs. If the target version includes metadata changes, old binaries may be unable to read or process that state.

In Kafka 4.4, `4.4-IV2` is marked as having metadata changes. The 4.4 upgrade documentation states that metadata downgrade is not supported in this release due to metadata changes. Therefore, do not assume binaries can be reverted to 4.3 after finalizing 4.4 metadata.

### 12.3. Downgrade Can Depend on Individual Versions

`MetadataVersion` has an attribute indicating whether that version introduces metadata changes. Downgrade may only be considered if metadata versions between source and target have no metadata changes per release rules.

For instance, a release whose metadata version introduces no metadata changes might permit downgrade in certain cases. That does not make every feature level reversible.

### 12.4. Features Already Used by Applications

A feature can alter behavior or protocols that clients/applications rely on.

For example, Kafka 4.4 supports static membership for Kafka Streams with the Streams Rebalance Protocol. This feature requires both brokers and clients at 4.4 or higher. If preparing to downgrade brokers below 4.4, you must remove `group.instance.id` from Streams applications using `group.protocol=streams` and restart those applications beforehand per the upgrade guide.

Therefore, a rollback checklist must verify:

- Metadata version.
- All finalized feature levels.
- Features actually used by applications.
- Client/Streams/Connect versions.
- Storage directory format.
- Metadata changes already written.
- Ability to restore from backup if downgrade is unsupported.

## 13. Kafka 4.4: Constraints to Remember

### 13.1. ZooKeeper Is No Longer Supported

Kafka 4.4 supports KRaft only. ZooKeeper clusters must migrate to KRaft before upgrading to 4.4.

KRaft clusters from 3.3.x to 4.3.0 have a direct upgrade path per 4.4 documentation. For KRaft versions older than 3.3.x, the documentation recommends going through 3.9.x before moving to 4.4.x.

### 13.2. Minimum Metadata Version

Kafka 4.4 requires software and metadata versions at 3.3.x or higher per the upgrade guide. Do not inspect broker binaries alone; check the cluster's feature state.

### 13.3. Metadata `4.4-IV2`

Some new capabilities require a specific metadata version. For example, unregistering a controller requires `4.4-IV2`.

In Kafka source code, `4.4-IV2` corresponds to feature level 33. Verify the mapping using `version-mapping` from the target binary.

### 13.4. Storage Directory Format and `kafka-storage` Tool

Kafka 4.4 introduces an important change: storage directories formatted by the `kafka-storage` tool are no longer forward-compatible in the old way. Brokers must be the same version as or newer than the version of the tool that formatted the directory, regardless of the `--release-version` value passed during formatting.

Therefore, when preparing rollback or replacing nodes:

- Record the version of `kafka-storage.sh` that formatted the data directory.
- Use a tool version matching the broker.
- Do not assume keeping an old `metadata.version` means every data directory can be opened by an older binary.
- Check target release documentation before formatting or reusing directories.

This is a software/tool compatibility and storage format constraint; it is separate from `metadata.version`.

## 14. Operational Scenarios

### 14.1. New Binaries but Old Feature Level

**Symptom**

- All brokers run Kafka 4.4.0.
- `SupportedMaxVersion` has increased.
- `FinalizedVersionLevel` of `metadata.version` is still `4.3-IV0`.

**Explanation**

The cluster completed the software rolling upgrade, but the operator has not yet finalized the new feature level.

**Resolution**

- Inspect all brokers/controllers.
- Verify application compatibility.
- Run `version-mapping`.
- Run `dry-run`.
- Finalize when the cluster is ready.

Do not automatically finalize just to make the two numbers match.

### 14.2. One Broker Supports the New Level, Another Does Not

**Symptom**

- Newer broker has high `SupportedMaxVersion`.
- Remaining broker has lower `SupportedMaxVersion`.
- Cluster cannot upgrade the feature to the target level yet.

**Resolution**

- Identify which node has not been upgraded.
- Check node role and software version.
- Complete the rolling upgrade.
- Re-check feature support across nodes.

### 14.3. Feature Upgrade Rejected

**Possible Causes**

- A node does not support the target level.
- Feature dependencies are not satisfied.
- Metadata version is insufficient.
- Feature is in a state that disallows updates.
- Controller cannot validate the update.
- Client ACL or Admin API connection lacks permissions.

**Resolution**

1. Read the specific error from the CLI.
2. Run `describe`.
3. Run `version-mapping`.
4. Run `feature-dependencies`.
5. Verify software versions on relevant nodes.
6. Retry only after prerequisites are resolved.

Do not force downgrade/disable using `--unsafe` just to bypass errors.

### 14.4. Metadata Upgraded but Want to Revert to Old Binaries

**Symptom**

- Software upgrade finished.
- Feature levels finalized.
- Error discovered and rollback desired.

**Resolution**

- Identify the current metadata version and target version of the old binary.
- Check metadata change flags and the upgrade guide.
- Check other finalized feature levels.
- Check whether applications have used new protocols/features.
- Downgrade only if the release explicitly supports it.
- If metadata changes are irreversible, use the prepared recovery/restore plan.

Do not swap old binaries into the cluster and hope they will automatically read the new metadata.

## 15. Lab: Observing Software Version and Feature Levels

### Objective

Practice reading feature state, checking mappings, and simulating the two-phase upgrade workflow on a lab cluster.

### Step 1: Prepare a KRaft Cluster

Use a lab cluster with brokers/controllers compatible with the Kafka version being studied. Record node IDs, roles, and software versions.

Do not perform downgrade labs on a production cluster.

### Step 2: View Current Feature State

~~~bash
bin/kafka-features.sh --bootstrap-server localhost:9092 describe
~~~

Record:

- `metadata.version`.
- `kraft.version`.
- `group.version`.
- `streams.version`.
- `share.version`.
- `SupportedMinVersion`.
- `SupportedMaxVersion`.
- `FinalizedVersionLevel`.
- `Epoch`.

### Step 3: View Release Mapping

~~~bash
bin/kafka-features.sh version-mapping --release-version 4.4
~~~

Compare the mapping with current feature state. Note which features will change if a release upgrade is finalized.

### Step 4: Check Dependencies

Example:

~~~bash
bin/kafka-features.sh feature-dependencies --feature share.version=2
~~~

Record dependencies reported by the tool. If a feature has no dependencies, record that as well.

### Step 5: Check API Versions

~~~bash
bin/kafka-cluster.sh api-versions --bootstrap-server localhost:9092
~~~

Compare API capabilities with metadata/feature state. Confirm they answer two different questions.

### Step 6: Run Dry-Run

~~~bash
bin/kafka-features.sh --bootstrap-server localhost:9092 upgrade --release-version 4.4 --dry-run
~~~

Read the output and identify which features the command will change. Do not run the live command if the lab cluster has not been prepared according to the upgrade path.

### Step 7: Perform Rolling Upgrade in Lab

If the lab has multiple nodes and appropriate source/target versions:

- Upgrade one broker at a time.
- Upgrade controllers per quorum procedure.
- Keep old feature levels during rolling.
- Check cluster health after each node.
- Confirm all nodes support target levels.

### Step 8: Finalize Feature Levels

After the cluster stabilizes, run the release upgrade command in the lab:

~~~bash
bin/kafka-features.sh --bootstrap-server localhost:9092 upgrade --release-version 4.4
~~~

### Step 9: Verify

~~~bash
bin/kafka-features.sh --bootstrap-server localhost:9092 describe
~~~

Compare before and after:

- Software versions.
- `SupportedMaxVersion`.
- `FinalizedVersionLevel`.
- `Epoch`.
- API versions.

### Step 10: Write Conclusions

Answer:

1. Why can software version be higher than `metadata.version`?
2. How does `SupportedMaxVersion` differ from `FinalizedVersionLevel`?
3. Which numeric level corresponds to metadata version `4.4-IV2`?
4. What capability does `kraft.version=1` represent?
5. Why can you not infer `share.version=2` is newer than `kraft.version=1`?
6. When should `version-mapping` be run?
7. Why might metadata downgrade be blocked?
8. Can binaries be rolled back after finalizing new metadata? What conditions must be checked?

## 16. Common Mistakes

| Mistake | Consequence | Correct Understanding |
|---|---|---|
| Treating software version and `metadata.version` as the same | Assuming binary upgrade automatically enables new features | Software and cluster feature state are two phases |
| Seeing broker 4.4 and assuming metadata is already 4.4 | Skipping the finalize step | Check `FinalizedVersionLevel` |
| Assuming all feature levels share one numeric scale | Comparing `share.version=2` with `kraft.version=1` | Each feature has its own version space |
| Treating `metadata.version` as Kafka API version | Choosing the wrong compatibility check tool | Use `api-versions` for protocol APIs |
| Using `inter.broker.protocol.version` for KRaft | Configuring per legacy procedures | KRaft manages cluster features via `metadata.version` |
| Running `upgrade --release-version` before rolling upgrade | Finalizing features when nodes do not yet support them | Upgrade binaries, verify, then finalize |
| Checking only one broker | Missing nodes with lower `SupportedMaxVersion` | Inspect all brokers/controllers |
| Using `--unsafe` as normal rollback | Can destroy metadata | Use only when consequences are understood and recovery plan exists |
| Assuming every metadata version is downgradable | Cluster may fail to read new metadata | Check metadata change flags and release guide |
| Ignoring storage tool version | Old brokers may fail to open directory | Check `kafka-storage` format compatibility |
| Not checking clients/applications | New APIs or protocols break apps | Build compatibility matrix for clients, Streams, Connect |
| Assuming `kraft.version=0` means not running KRaft | Misdiagnosing quorum | Level 0 can represent a static quorum |
| Ignoring feature dependencies | Upgrade rejected or produces unwanted state | Use `feature-dependencies` |
| Not saving feature state before upgrade | Difficult to compare and recover | Save `describe` output before/after |

## 17. Production Checklist

- [ ] Record software version of every broker and controller.
- [ ] Record client, Connect, Streams, and plugin versions.
- [ ] Confirm the cluster is running KRaft.
- [ ] Confirm source release is within the supported upgrade path.
- [ ] Save `kafka-features.sh describe` output before upgrading.
- [ ] Identify current `metadata.version`.
- [ ] Identify each current feature level.
- [ ] Check `SupportedMinVersion`/`SupportedMaxVersion` across nodes.
- [ ] Read release notes and migration guides.
- [ ] Check deprecated or removed APIs/configs.
- [ ] Check storage directory format and `kafka-storage` tool version.
- [ ] Verify backup/restore and recovery plan.
- [ ] Rolling upgrade one broker at a time.
- [ ] Rolling upgrade controllers per quorum safety.
- [ ] Verify ISR, controller, request, and application health.
- [ ] Run `version-mapping` for target release.
- [ ] Run `feature-dependencies` for features to enable.
- [ ] Run `dry-run` before finalizing.
- [ ] Finalize metadata/feature levels once all nodes support them.
- [ ] Check `describe` after finalization.
- [ ] Verify API versions and applications.
- [ ] Document rollback boundary before enabling new features.
- [ ] Do not use unsafe downgrade without a tested recovery plan.

## 18. References

- [Apache Kafka 4.4 – Upgrading](https://kafka.apache.org/44/getting-started/upgrade/)
- [Apache Kafka 4.4 – KRaft](https://kafka.apache.org/44/operations/kraft/)
- [Apache Kafka 4.2 – ZooKeeper to KRaft migration concepts](https://kafka.apache.org/42/getting-started/zk2kraft/)
- [Apache Kafka – FeatureCommand source](https://github.com/apache/kafka/blob/trunk/tools/src/main/java/org/apache/kafka/tools/FeatureCommand.java)
- [Apache Kafka – MetadataVersion source](https://github.com/apache/kafka/blob/trunk/server-common/src/main/java/org/apache/kafka/server/common/MetadataVersion.java)
- [KIP-778 – KRaft to KRaft Upgrades](https://cwiki.apache.org/confluence/display/KAFKA/KIP-778%3A+KRaft+to+KRaft+Upgrades)

Software version tells you which binary is running. Metadata version tells you which metadata capability level the cluster uses. Feature level tells you the level of each individual feature. In an upgrade procedure, upgrade software first, verify capabilities across all nodes, and only then finalize feature levels according to the mapping and guide of the target release.
