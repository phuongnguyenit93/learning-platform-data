# Rolling Upgrades Following Version-Specific Supported Paths

Upgrading production Kafka requires keeping the cluster operational while each broker or controller transitions one at a time to the new software version. A rolling upgrade minimizes disruption, but is only safe when the source version lies on a supported upgrade path, replicas remain sufficient to serve data, and the cluster passes a health gate after each restart.

A Kafka upgrade spans multiple independent layers:

- **Binary version:** the version of Kafka server, brokers, controllers, Connect workers, and client libraries.
- **Protocol compatibility:** the API requests/responses that brokers and clients can exchange during the mixed-version window.
- **Metadata/feature version:** the feature level finalized by the cluster in metadata, managed via `kafka-features.sh` in modern KRaft releases.
- **Runtime compatibility:** JDK, plugins, connectors, Spring Kafka, Kafka Streams, and integration libraries.
- **Operational state:** ISR, partition leaders, controller quorum, disk, network, consumer lag, and the transaction coordinator.

Do not collapse all these layers into a single binary-swap operation. In KRaft, upgrading software and finalizing feature versions are two distinct steps. For ZooKeeper clusters, migrating to KRaft is a separate project that must finish before upgrading to Kafka 4.x.

## 1. What Is a Rolling Upgrade?

A rolling upgrade is the process of updating nodes in a cluster in small batches. During the transition, the cluster may contain brokers running the old version alongside brokers running the new version. Both sides must support compatible communication during that window.

Example three-broker cluster:

~~~mermaid
flowchart TD
    A["Start: broker-1, broker-2, broker-3 all on old version"] --> B["Upgrade broker-1"]
    B --> C["Wait for broker-1 online and replicas caught up"]
    C --> D["Upgrade broker-2"]
    D --> E["Wait for broker-2 online and replicas caught up"]
    E --> F["Upgrade broker-3"]
    F --> G["Inspect entire cluster"]
    G --> H["Finalize metadata / feature version per upgrade guide"]
    H --> I["Post-upgrade monitoring"]
~~~

At each step, Kafka may transfer partition leadership to another replica. Producers and consumers may experience reconnects, retries, or rebalances. Clients must have appropriate retry policies and timeouts.

A rolling upgrade is not a zero-downtime guarantee for every configuration. If a topic has a replication factor of 1, partitions on the restarting broker will have no other replica to serve traffic. If `min.insync.replicas` is too high relative to remaining live replicas, producers using `acks=all` may receive write errors. If multiple brokers restart together, ISR may drop below safe thresholds.

### 1.1. Conditions for a Safe Rolling Upgrade

- Critical topics have a sufficient replication factor and replicas distributed across fault domains.
- No offline partitions exist.
- Under-replicated partitions have been resolved before maintenance.
- ISR is large enough to withstand pausing one broker.
- KRaft controller quorum is healthy and retains a majority of active controllers.
- Disk, CPU, RAM, and network have headroom for replica catch-up.
- Producers, consumers, and applications tolerate reconnects/rebalances.
- A rollback decision gate and data recovery plan are in place.
- The upgrade path has been tested in staging with production-like configs.

### 1.2. Distinguishing Rolling Restart from Rolling Upgrade

**Rolling restart** restarts each node while keeping the same binary version. Typically used after config changes requiring restart, JDK updates, or certificate updates.

**Rolling upgrade** changes the binary version and may subsequently change protocol/feature versions. It requires verifying compatibility, API removals, metadata migration, and downgrade boundaries.

A rolling upgrade may involve multiple rolling restarts, but they should not be treated as the same operation.

## 2. Identify the Upgrade Path Before Replacing Binaries

Not every Kafka version can upgrade directly to every new version. The upgrade path must be checked in the target version's Upgrading page, release notes, and compatibility matrix.

At the time Kafka 4.4.0 documentation was published, the Apache Kafka 4.4 guide documented direct server upgrades from versions 3.3.x through 4.3.0. Kafka 4.x supports KRaft only; ZooKeeper mode has been removed.

| Source Version | Path When Targeting Kafka 4.4 |
|---|---|
| Kafka 4.3.0 | Within the upgrade range documented by 4.4 |
| Kafka 3.3.x to 4.2.x | Within the upgrade range documented by 4.4; check exact release notes |
| KRaft older than 3.3.x | Upgrade through 3.9.x first, then follow the 4.x path |
| ZooKeeper mode | Use Kafka 3.9 as bridge release to migrate to KRaft; complete migration before upgrading to 4.x |
| Very old Kafka or outside supported range | Build an intermediate upgrade chain per each release's documentation; do not jump versions arbitrarily |

This table is an example targeting 4.4. When the target changes, re-verify the target release's Upgrading page. Do not treat this table as a permanent rule for future versions.

### 2.1. Why Is a Bridge Release Needed?

A bridge release can support both old and new metadata formats, allowing the cluster to finish a migration step before removing the old mechanism altogether.

For ZooKeeper-to-KRaft migration, Kafka 3.9 is the final bridge release designated by current KRaft documentation. Migration changes the cluster's metadata storage system; it differs from a binary upgrade. Do not upgrade binaries and switch metadata modes in the same large change unless required by documentation.

### 2.2. ZooKeeper Must Be Migrated Before Kafka 4.x

Kafka 4.0 and later no longer support ZooKeeper mode. A cluster still using `zookeeper.connect` cannot simply swap binaries to Kafka 4.x and start up.

General path:

~~~mermaid
flowchart TD
    A["Kafka ZooKeeper mode"] --> B["Upgrade to bridge release Kafka 3.9"]
    B --> C["Execute ZooKeeper to KRaft migration per 3.9 guide"]
    C --> D["Verify controller quorum and brokers in KRaft"]
    D --> E["Finalize migration and confirm no ZooKeeper dependency"]
    E --> F["Execute Kafka 4.x rolling upgrade"]
    F --> G["Test and finalize feature versions"]
~~~

Migration stages may include KRaft controller metadata loading, hybrid phase, dual-write, and finalization. Property names, restart ordering, and completion criteria depend on the exact bridge release. Use Kafka 3.9 migration documentation; do not apply an old runbook to a different cluster version.

Once migration is finalized, you cannot simply revert to ZooKeeper mode. Rehearse migration and prepare backup/DR before starting.

### 2.3. Never Skip Intermediate Release Notes

If stepping through multiple versions, read the release notes for every version in the chain. A change may be deprecated in release A and deleted in release B. Reading only the target version's release notes can cause teams to miss prerequisite transitions.

Focus on:
- Renamed or deleted broker configurations.
- Deprecated or removed Java APIs.
- Dropped protocol/API versions.
- Metadata/feature version changes.
- Group coordinator, transaction protocol, or Streams rebalance changes.
- JDK and logging framework changes.
- Storage, KRaft quorum, or connector/plugin compatibility changes.

## 3. Binary Version, Protocol, and Metadata Version

### 3.1. Binary Version

Binary version is the version of the Kafka package the process is running. During a rolling upgrade, individual nodes move to the new binary while other nodes continue running the old binary.

Example:
- Broker-1: 4.4.0
- Broker-2: 4.3.0
- Broker-3: 4.3.0

This is a transitional state. Do not leave the cluster running mixed versions longer than permitted by the upgrade guide.

### 3.2. Protocol Compatibility

Kafka clients and brokers communicate via a request/response protocol. During a rolling upgrade, new brokers must interoperate with old brokers and existing clients using mutually supported API versions.

When a new version drops old API versions, overly old clients may fail to connect. Therefore, the compatibility matrix must be checked for:
- Java producer/consumer/`AdminClient`.
- Spring Kafka and Spring Boot.
- Kafka Connect workers and connector plugins.
- Kafka Streams applications.
- MirrorMaker 2.
- Non-Apache Kafka clients such as `librdkafka` or commercial connectors.

### 3.3. Metadata Version and Feature Version

In KRaft, `metadata.version` controls the metadata format and feature level the cluster uses. `kraft.version` controls KRaft quorum capabilities such as static or dynamic controller membership.

Feature versions are stored in cluster metadata. New brokers/controllers may support higher feature levels even though the cluster has not yet activated those levels.

Use `kafka-features.sh` to inspect:

~~~bash
bin/kafka-features.sh \
  --bootstrap-server kafka-1.example.com:9092 \
  describe
~~~

This command shows features, supported ranges, and finalized levels. For controller endpoints, `--bootstrap-controller` may be used per version documentation.

### 3.4. Finalizing Feature Versions Is a Separate Step

After all nodes run the new binary and the cluster is verified stable, the upgrade guide may call for finalizing feature levels with a command such as:

~~~bash
bin/kafka-features.sh \
  --bootstrap-server kafka-1.example.com:9092 \
  upgrade \
  --release-version 4.4
~~~

The release version name must match the target version and its official guide. Never run this command immediately after replacing the first binary.

`--release-version` upgrades applicable feature versions supported by the cluster. This is not a binary installation command. Once metadata version is upgraded, certain metadata changes may make downgrade unsupported.

### 3.5. Do Not Edit Metadata Version Manually

Do not directly edit the metadata log or try to change the metadata version by altering internal files. Use official tools and proper procedures.

For legacy ZooKeeper clusters, `inter.broker.protocol.version` may appear in upgrade procedures. With modern KRaft, metadata/feature versions are managed through `kafka-features.sh`. Do not copy configurations from an old ZooKeeper release to a modern KRaft cluster.

### 3.6. Static and Dynamic KRaft Controller Quorum

Kafka 4.1 adds the ability to migrate a KRaft controller quorum from static to dynamic configuration. This is a separate feature/configuration migration, not just a binary replacement. Feature level `kraft.version=1` enables more flexible controller membership management.

Before upgrading the feature, inspect current state:

~~~bash
bin/kafka-features.sh \
  --bootstrap-controller controller-1.example.com:9093 \
  describe
~~~

If design requires dynamic quorum and the release guide allows it, upgrade the feature individually:

~~~bash
bin/kafka-features.sh \
  --bootstrap-server kafka-1.example.com:9092 \
  upgrade \
  --feature kraft.version=1
~~~

After the feature is upgraded, update configurations on all brokers and controllers: remove `controller.quorum.voters` and declare `controller.quorum.bootstrap.servers` with controller endpoints. Example:

~~~properties
process.roles=controller
node.id=1
controller.listener.names=CONTROLLER
controller.quorum.bootstrap.servers=controller-1.example.com:9093,controller-2.example.com:9093,controller-3.example.com:9093
~~~

Execute the config rollout per the exact version's KRaft guide, keeping a majority of controller quorum nodes active. If there is no need to move to dynamic quorum, do not activate this feature merely because the new binary supports it. Before running `upgrade --release-version`, inspect the feature set the command will finalize and determine whether an accompanying quorum config migration is required.

## 4. Pre-Upgrade Preparation

### 4.1. Build an Inventory

Record:
- Current Kafka broker/controller versions.
- Kafka cluster ID and node IDs.
- KRaft mode, controller quorum type, and metadata/feature versions.
- JDK vendor/version.
- `process.roles`, listeners, log directories, and metadata log directory.
- Topics, partitions, replication factors, min ISR, and retention.
- Producer/consumer client versions.
- Spring Boot/Spring Kafka versions.
- Kafka Connect worker, connector plugin, converter, and SMT versions.
- Kafka Streams application/library versions.
- TLS/SASL mechanisms, certificates, and ACLs.
- Dynamic broker configs, quotas, and custom plugins.
- Monitoring, alerting, and automation.

An inventory identifies configs needing updates due to deprecations/removals and enables before/after upgrade comparison.

### 4.2. Check Cluster Health

Example check for under-replicated partitions:

~~~bash
bin/kafka-topics.sh \
  --bootstrap-server kafka-1.example.com:9092 \
  --describe \
  --under-replicated-partitions
~~~

Check partitions without a leader:

~~~bash
bin/kafka-topics.sh \
  --bootstrap-server kafka-1.example.com:9092 \
  --describe \
  --unavailable-partitions
~~~

Check metadata quorum:

~~~bash
bin/kafka-metadata-quorum.sh \
  --bootstrap-server kafka-1.example.com:9092 \
  describe \
  --status
~~~

Check feature versions:

~~~bash
bin/kafka-features.sh \
  --bootstrap-server kafka-1.example.com:9092 \
  describe
~~~

Syntax and tools may differ in older releases. Run binaries matching the current version when performing preflight checks.

Do not start an upgrade if:
- Offline partitions exist.
- ISR is continuously shrinking/expanding.
- Controller quorum is unstable.
- A broker has an offline log directory.
- Disks are nearly full or replica catch-up is excessively slow.
- An ongoing reassignment or major maintenance is incomplete.
- Producers/consumers are experiencing unexplained high error rates.

### 4.3. Check Durability Before Rolling Restart

For example, a topic with replication factor 3 and `min.insync.replicas=2` has producers using `acks=all`. When one broker stops, the remaining two replicas still satisfy ISR to continue writes.

With replication factor 2 and min ISR 2, when one replica stops, `acks=all` producers cannot write. That may be the intended durability policy, but operations must anticipate the impact before maintenance.

Topics with replication factor 1 lose availability whenever the broker hosting that partition stops. Rolling upgrades cannot mask that limitation.

### 4.4. Prepare Backups and Rollback

Retain:
- Copies of broker/controller configs.
- Topic configs, ACLs, quotas, and dynamic configs.
- Certificate, truststore, keystore, and secret inventory.
- JDK, Kafka packages, and checksums.
- Operator/CRD manifests if running on Kubernetes.
- Client dependency lockfiles and connector plugin inventory.
- Pre-upgrade metadata/feature versions.
- Snapshots or platform-appropriate recovery strategies.
- DR cluster and tested failover procedures.

Do not treat keeping the old binary directory as a complete rollback plan. Once metadata versions or data formats change, old binaries may be unable to read the new data.

Never copy over live log directories to create a "hot backup." Use backup/restore or replication processes designed for Kafka.

### 4.5. Staging and Rehearsal

Staging should mirror production in:
- Kafka version and KRaft topology.
- Topic count, partition count, and replication factor.
- Security configuration.
- Producer/consumer client versions.
- Connector plugins and Streams applications.
- Disk type, network latency, and CPU/RAM.
- Traffic patterns and message sizes.

Rehearse all steps: upgrading clients, rolling brokers, restarting controllers, finalizing features, smoke testing, and rollback decisions. Time each step to estimate the maintenance window.

## 5. Client and Application Compatibility

### 5.1. Client/Broker Rules

The newest client library is not always fully compatible with every old broker. Read the compatibility matrix for the specific version pair.

A major milestone is Kafka 4.0:
- Protocol API versions older than 0.10.x have been removed.
- Clients 0.x, 1.x, and 2.0 are incompatible with 4.0 brokers.
- Clients 2.1 through 2.8 have partial compatibility with API limitations.
- Clients 3.x are listed as fully compatible with 4.0 brokers.
- Before upgrading clients to 4.0, brokers must be at least 2.1 per the upgrade guide.
- Before upgrading brokers to 4.0, Apache Kafka clients must be 2.1 or higher.

These are specific examples for Kafka 4.0. For other target releases, inspect the current compatibility matrix rather than generalizing numbers.

### 5.2. JDK

Kafka 4.0 dropped Java 8. Brokers and Kafka Connect require Java 17 or higher; clients and Kafka Streams have per-module requirements. Kafka 4.4 has its own JDK matrix that may differ from earlier releases.

Before upgrading the JDK:
1. Check JDKs supported by the target Kafka server.
2. Check the JDK of Spring Boot/Spring Kafka applications.
3. Check connector plugins and native libraries.
4. Check TLS providers, GC flags, and logging.
5. Run staging on the exact JDK vendor/version.

Do not upgrade Kafka, JDK, Spring Boot, and connector plugins simultaneously unless strictly necessary.

### 5.3. Spring Kafka and Spring Boot

Spring Kafka uses the Kafka Java client underneath. Check:
- Which Spring Kafka version the Spring Boot BOM manages.
- Which `kafka-clients` version that Spring Kafka version pulls in.
- Whether client APIs removed in Kafka 4.0 are still called by the application.
- Whether error handlers, retry topics, DLT, transactions, and observation changed behavior.
- Whether serializers/deserializers and custom partitioners use deprecated APIs.

Do not change `kafka-clients` independently if Spring Boot manages dependencies via a BOM. Inspect the dependency tree and follow the official Spring Boot/Spring Kafka version matrix.

### 5.4. Kafka Streams

Kafka Streams has its own upgrade guide. Check:
- Streams API version and broker compatibility.
- State store formats, changelog topics, and repartition topics.
- Application ID and topology compatibility.
- Custom processors, serializers/deserializers, and state store plugins.
- Rebalance protocols and consumer group protocols.
- Exactly-once processing and transaction coordinator behavior.
- State restoration time after rolling restarts.

Kafka Streams apps may require code changes due to removed APIs even if broker upgrades succeed. For topologies with large state, measure restore duration and ensure downstream freshness does not degrade unacceptably.

Kafka 4.4 has an important note: static membership via `group.instance.id` when using `group.protocol=streams` requires both brokers and clients running 4.4 or higher. Brokers older than 4.4 reject heartbeats and Kafka Streams clients may shut down. If needing to downgrade brokers below 4.4, remove `group.instance.id` from apps using the Streams protocol and restart the apps before downgrading.

### 5.5. Kafka Connect

A Connect worker is a Kafka client and must be compatible with brokers. Check:
- Worker version and Kafka client library.
- Connector plugin versions.
- Converters and Schema Registry client.
- SMTs and custom plugins.
- Internal topics: config, offset, and status.
- Connector task state and restart behavior.
- Secret providers and callback handlers.
- Distributed worker rebalances.

Upgrading brokers does not automatically upgrade connector plugins. Upgrading Connect workers can trigger task restarts or rebalances. Proceed one worker at a time and check connector/task states before continuing.

## 6. Rolling Upgrade Brokers One Node at a Time

The following procedure is an operational framework. Exact ordering and health gates must follow the source/target upgrade guide.

### 6.1. Before the First Node

1. Confirm a supported upgrade path.
2. Complete client compatibility remediation.
3. Verify cluster health and controller quorum.
4. Confirm backup/DR and rollback boundary.
5. Prepare reviewed binaries, JDK, and configurations.
6. Confirm log directories and metadata log directory are preserved.
7. Announce the maintenance window and owners.
8. Start with a low-risk broker per plan.

### 6.2. Upgrading One Broker

For each broker:

1. Transfer leadership or let Kafka perform a controlled shutdown per platform runbook.
2. Stop the broker in a controlled manner.
3. Install or switch to the target binary version.
4. Preserve exact configs, `node.id`, `cluster.id`, log directories, metadata log directory, and security materials.
5. Start the broker with the new JDK and binary.
6. Wait for the broker to re-register and return to serving requests.
7. Check startup logs, controller connection, and authentication.
8. Wait for replica catch-up; confirm ISR returns to normal.
9. Check Produce/Fetch latency, request errors, disk, and network.
10. Proceed to the next broker only when the health gate passes.

Never upgrade multiple brokers in the same cluster simultaneously unless permitted by documentation and design. Never leave a partition with zero in-sync replicas during the operation.

### 6.3. KRaft Controller Nodes

For a dedicated controller quorum:
- Controllers are members of the metadata quorum, not brokers serving record traffic.
- The quorum requires a majority of active controllers to continue processing metadata.
- With three controllers, only one controller can be paused while maintaining a majority.
- Upgrade controllers one at a time in the order given in the upgrade guide, waiting for the node to return and the quorum to stabilize before continuing.
- Never restart two of three controllers simultaneously.
- Check the active controller, metadata log replication, and quorum health after each step.

In combined mode (`process.roles=broker,controller`), broker and controller run in the same process, so controllers cannot be upgraded independently of brokers. Kafka recommends combined mode for small/dev environments; critical production deployments should consider separating roles for independent operation.

### 6.4. Health Gate After Each Broker

| Signal | Condition to Proceed |
|---|---|
| Broker availability | Node online and accepting requests |
| Offline partitions | No increase; target is 0 |
| Under-replicated partitions | Returned to baseline/0 before next node |
| ISR | Replicas caught up, no continuous shrinking |
| KRaft quorum | Has leader, metadata lag stable |
| Produce/Fetch | Error rate and latency within threshold |
| Consumer | Lag not spiking abnormally, rebalances complete |
| Storage | Log directories online, disk latency stable |
| JVM | GC, heap, and threads stable |
| Security | TLS/SASL/ACLs functioning |
| Connect/Streams | Workers, connector tasks, and Streams apps healthy |

If a health gate fails, halt the rollout and investigate. Never proceed merely because the broker process started.

## 7. Finalizing Feature Versions After the Entire Cluster Has Upgraded Binaries

Once all brokers/controllers are running the target binary:
1. Verify cluster health.
2. Check feature versions using `kafka-features.sh describe`.
3. Review release notes and which features will be enabled.
4. Confirm applications/clients are ready for new behavior.
5. Run the feature upgrade command for the exact target version.
6. Re-read feature versions and monitor the cluster.

Example for Kafka 4.4:

~~~bash
bin/kafka-features.sh \
  --bootstrap-server kafka-1.example.com:9092 \
  upgrade \
  --release-version 4.4
~~~

This command is the feature-level finalization step, not a binary replacement. Run it only after completing the rolling upgrade and validation per the release guide.

Do not activate an individual feature merely because it appears supported. Features like dynamic controller membership, Streams rebalance protocol, or share groups may require client upgrades, config migrations, and dedicated procedures.

## 8. Key Changes to Watch When Upgrading to Kafka 4.x and 4.4

### 8.1. Kafka 4.0 Removes ZooKeeper Mode

Kafka 4.x runs KRaft only. If the cluster uses ZooKeeper, migrate to KRaft beforehand. Properties like `zookeeper.connect` and many ZooKeeper-specific settings are no longer used in KRaft.

### 8.2. Removed APIs and Configs

Kafka 4.0 removes many previously deprecated APIs:
- `log.message.format.version` and `message.format.version`.
- Certain legacy producer partitioner classes.
- Certain legacy `AdminClient` APIs.
- Legacy classes/tools in Kafka packages.
- Previously deprecated Streams APIs.

Compile and test applications against the target Kafka client version. An application might run against new brokers yet fail to compile due to deleted Java APIs.

### 8.3. Kafka 4.4 Changes Related to OAuthBearer

If brokers use the OAuthBearer JWT validator and configure a JWKS endpoint, Kafka 4.4 requires `sasl.oauthbearer.expected.audience` and `sasl.oauthbearer.expected.issuer`. Brokers may fail startup if these values are missing.

Before rolling restarts:
- Check listeners with `OAUTHBEARER` enabled.
- Check the JWKS endpoint and issuer.
- Configure expected audience/issuer matching actual tokens.
- Test in staging with valid tokens and wrong-audience tokens.
- Do not enable `allow-unverified` to bypass configuration errors in production.

### 8.4. Storage Directories and `kafka-storage` Tool in Kafka 4.4

Kafka 4.4 changes compatibility rules for storage directories formatted by the `kafka-storage` tool. Brokers must be the same version as or newer than the tool version that formatted the directory, regardless of `--release-version`.

Therefore:
- Do not run `kafka-storage.sh format` on log directories containing existing data as a routine rolling-upgrade step.
- Do not use `kafka-storage.sh` from a new binary to format a directory intended to run on an older broker.
- Preserve existing cluster ID, node ID, and metadata/log directories.
- Format storage only for new nodes or new clusters following the version's provisioning guide.
- Verify tool version and broker version before adding nodes to a cluster.

This is especially critical when using automation that automatically formats volumes on Pod startup.

### 8.5. Other Kafka 4.4 Changes

| Change | Action Needed |
|---|---|
| `broker.id` deprecated | Prefer `node.id` in KRaft configs and automation |
| `kafka-broker-api-versions.sh` deprecated | Use `kafka-cluster.sh api-versions` |
| Streams static membership with `group.protocol=streams` requires 4.4+ brokers/clients | Check `group.instance.id` and align versions |
| Unregistering controller requires metadata version `4.4-IV2` | Use only when managing membership and feature level is understood |
| Connect internal topic auto-creation has new configs | Verify how worker internal topics are provisioned |

There is no need to turn on every new feature during the same upgrade wave. Reach a stable binary state first, then create separate changes for features you intend to adopt.

## 9. Upgrading in Kubernetes or Using an Operator

When Kafka runs via an operator, the workflow adds Kubernetes, operator, and CRD version compatibility layers.

Before changing the Kafka version:
- Check whether the operator supports the source and target Kafka versions.
- Check CRD schemas and the operator upgrade path.
- Read documentation on rolling updates and controller/broker roles.
- Confirm `PodDisruptionBudget`, anti-affinity, and topology spread.
- Check PVCs, storage classes, and volume mounts.
- Check whether modifying the Kafka CR triggers automatic image replacement.
- Check whether changes trigger rolling restarts or require migration.

A general sequence:
1. Upgrade the operator/CRDs before or after per the exact compatibility matrix.
2. Wait for operator reconciliation to stabilize.
3. Change the Kafka version in the CR or operator-managed config.
4. Monitor each broker/controller Pod.
5. Check ISR and KRaft quorum after each node.
6. Finalize feature versions only after the cluster runs the target binary and the operator supports that step.
7. Check operator status and Kafka metrics.

Do not manually edit operator-managed StatefulSets/Pods without explicit instructions. The operator may reconcile and overwrite edits. Never delete PVCs to force nodes to reinitialize during an upgrade.

## 10. Upgrading on a Managed Kafka Service

With managed services, the provider may perform broker rolling upgrades during maintenance windows or require customers to choose versions. Users still must prepare applications.

Verify:
- Supported target and source versions.
- Whether the provider supports direct upgrade or requires an intermediate version.
- Maintenance window and estimated duration.
- Broker connection resets, leader movement, and client retries.
- Restricted APIs/configs or differences from Apache Kafka.
- Quotas, partition counts, and storage capacity.
- Client compatibility, Connect/Streams compatibility.
- SLA, support escalation, and rollback policies.
- Whether downgrade is possible or requires restoring to a new cluster.

Do not assume a managed service allows running `kafka-features.sh` or accessing controllers. Use the provider's tools and procedures.

## 11. Rollback and the Point of No Return

Binary rollback is only safe when:
- The old version remains compatible with the current metadata version.
- No metadata changes unreadable by the old binary have occurred.
- No new features exclusive to the target version were activated.
- Storage directories were not formatted incompatibly by a newer tool.
- Clients/apps do not rely on new behavior.
- The release guide confirms the downgrade path is supported.

Once a metadata version containing metadata changes is finalized, downgrade may no longer be supported. Kafka 4.0 and 4.3 note that metadata downgrade is unsupported in releases with metadata changes. For 4.4, check the exact release notes and metadata version before deciding.

### 11.1. When to Stop and Roll Back?

Consider binary rollback if:
- New brokers repeatedly crash or fail to join the cluster.
- Controller quorum becomes unstable.
- ISR shrinks and fails to recover.
- Request errors/latency exceed thresholds and cannot be fixed within the maintenance window.
- Clients are incompatible or connectors/Streams stop functioning.
- Data or transaction regressions occur.

Before rolling back, check the metadata version and feature levels. Never downgrade binaries if the release guide forbids it.

### 11.2. When Downgrade Is Impossible

If metadata or storage changed incompatibly, recovery options may include:
- Forward-fixing via a patch release.
- Restoring from a valid backup.
- Failing over traffic to a DR cluster.
- Standing up a new cluster on the appropriate version and migrating data via replication.
- Accepting controlled downtime within the defined RTO.

Never delete log directories or reformat volumes to force old brokers to run. Doing so can cause data loss.

### 11.3. Rollback Decision Gate

| Point in Time | Rollback Feasibility |
|---|---|
| Before stopping the first node | Return to initial state |
| During rolling binaries, metadata not upgraded | A return path may exist if compatibility allows |
| All new binaries, features not finalized | Rollback path may exist; verify per release |
| After finalizing metadata/feature versions | May not be downgradable |
| After using new features or changing storage format | Must explicitly check compatibility; never assume downgrade |

This table is a decision framework and does not replace the downgrade guide of a specific release.

## 12. Post-Upgrade Testing

### 12.1. Brokers and Replication

- All brokers/controllers online.
- KRaft quorum has a leader and stable metadata replication.
- Zero offline partitions.
- Under-replicated partitions returned to baseline.
- Stable ISR.
- Reasonable leader distribution.
- Disk log directories and metadata directories online.

### 12.2. Producers and Consumers

- Producers send records with real key and value serializers.
- Producer acks, idempotence, and retry behavior are correct.
- Consumers read the right topics/partitions and commit offsets.
- Consumer group rebalances complete.
- Consumer lag does not rise abnormally.
- Retry topics and dead-letter topics function.
- Transactional producer commits/aborts behave as expected.
- Ordering within partitions is preserved per key/partitioning strategy.

### 12.3. Connect and Streams

- Connect worker REST API healthy.
- Connector/task states `RUNNING`.
- Converters, SMTs, and plugins load successfully.
- Internal topics have correct replication factors and ACLs.
- Streams apps restore state successfully.
- Changelog/repartition topics operate properly.
- Rebalance and processing guarantees show no unexpected changes.

### 12.4. Security and Observability

- TLS handshakes and hostname verification succeed.
- SASL mechanisms and credentials work.
- ACLs for topics, groups, and transactional IDs are accurate.
- Quotas and audit logs remain effective.
- Metrics/JMX exporters are compatible.
- Alerts for broker down, ISR shrink, offline partitions, and consumer lag function.
- Log formats and logging configs are not lost after upgrade.

## 13. Monitoring During and After Maintenance

Track dashboards along each broker's timeline:
- Broker up/down and startup duration.
- Controller leader/quorum status.
- Offline and under-replicated partitions.
- ISR shrink/expand.
- Produce/Fetch request latency and error rate.
- Request handler idle, network processor, and connection count.
- Disk latency, free space, and log directory failures.
- JVM heap, GC pauses, thread count, and CPU.
- Consumer lag, rebalance count, and commit failures.
- Transaction coordinator errors.
- Connect task failures and Streams restore/rebalance.
- Authentication/authorization failures.

Compare against the pre-upgrade baseline. A cluster can be online while still suffering degraded throughput, p99 latency, or consumer freshness.

Keep monitoring long enough to observe:
- Peak traffic.
- Retention/compaction cycles.
- Consumer replays.
- Transaction timeouts.
- Scheduled connector tasks.
- Backups and batch jobs.

Do not end maintenance simply because health checks right after restart are green.

## 14. Example Runbook: Upgrading Kafka 3.9 KRaft to 4.4

This example illustrates a cluster already on KRaft, within the version range supported by Kafka 4.4 docs, with compatibility already checked. It does not replace the exact upgrade guide for your running release.

### Phase A — Preflight

1. Confirm current broker and metadata versions.
2. Check controller quorum and partition health.
3. Confirm client/Connect/Streams versions meet requirements.
4. Check JDK and deprecated configs.
5. Check OAuth expected issuer/audience if using JWKS.
6. Check `node.id`, storage directories, and formatting automation.
7. Confirm backup/DR and rollback decision gate.
8. Run staging upgrade and workload smoke tests.

### Phase B — Rolling Binaries

1. Upgrade one broker per deployment procedure.
2. Wait for broker online, replica catch-up, and normal ISR.
3. Check produce/fetch, request latency, and logs.
4. Proceed to the next broker.
5. Upgrade dedicated controllers one node at a time per documentation order, maintaining quorum majority.
6. For combined nodes, treat each node as both broker and controller and maintain quorum/ISR throughout rollout.
7. Stop rollout if any health gate fails.

### Phase C — Validation and Feature Finalization

1. Confirm all nodes run 4.4 binaries.
2. Run `kafka-features.sh describe`.
3. Test producer/consumer/transactions.
4. Check Connect and Streams.
5. Check security and metrics.
6. Run feature upgrade per release guide.
7. Re-read feature versions and monitor post-maintenance.

### Phase D — Closure

- Save version inventory and validation results.
- Update runbooks and rollback boundary.
- Note deprecated configs/APIs to remediate in future releases.
- Monitor latency, throughput, consumer lag, and error rate.
- Close maintenance only when all owners confirm.

## 15. Common Anti-Patterns

- **Skipping unsupported versions:** cluster may fail to read new metadata or protocols.
- **Upgrading a ZooKeeper cluster straight to Kafka 4.x:** Kafka 4.x no longer has ZooKeeper mode.
- **Combining KRaft migration and software upgrade simultaneously:** difficult to isolate metadata migration issues from binary issues.
- **Upgrading multiple brokers simultaneously:** drops ISR and availability unexpectedly.
- **Ignoring the controller quorum:** brokers may be online while the cluster cannot commit metadata.
- **Finalizing feature versions before validation:** can close off the downgrade path.
- **Assuming keeping old binaries is enough for rollback:** metadata/storage may be incompatible.
- **Reformatting log directories during rolling upgrade:** can cause data loss or wrong cluster identity.
- **Using a new `kafka-storage.sh` to format volumes for old brokers:** violates Kafka 4.4 storage tool compatibility rules.
- **Skipping client compatibility:** broker upgrade finishes while Spring Kafka, Connect, or Streams clients fail.
- **Not testing transactions:** standard producers may work while transactional flows fail.
- **Checking only broker processes:** misses ISR, latency, consumer lag, or Connect task failures.
- **Changing JDK, Kafka, Spring Boot, and connectors together:** difficult to isolate regression root causes.
- **No health gates:** rollout continues despite the previous node not stabilizing.

## 16. Production Checklist

### Upgrade Path and Compatibility
- [ ] Source/target versions are on a supported upgrade path.
- [ ] Release notes of intermediate versions have been read.
- [ ] ZooKeeper clusters migrated to KRaft if targeting Kafka 4.x.
- [ ] Kafka clients, Spring Kafka, Connect, Streams, and plugins verified for compatibility.
- [ ] Target JDK is within the support matrix.

### Cluster Health
- [ ] No offline partitions.
- [ ] Under-replicated partitions resolved.
- [ ] ISR sufficient to tolerate rolling restarts.
- [ ] KRaft quorum stable.
- [ ] Disk/CPU/RAM/network have headroom.
- [ ] No ongoing reassignments or unresolved incidents.

### Execution
- [ ] Binaries and checksums verified.
- [ ] Config diff reviewed.
- [ ] Log directories, metadata directory, cluster ID, and node IDs preserved.
- [ ] Each broker upgraded one node at a time.
- [ ] Dedicated controllers upgraded one node at a time while preserving quorum majority.
- [ ] Health gates PASS before next node.
- [ ] Storage format tool used at the right version and for the right purpose.

### Features and Rollback
- [ ] Feature versions recorded before upgrade.
- [ ] Feature versions finalized only after validation.
- [ ] Downgrade boundary defined based on metadata changes.
- [ ] Binary rollback not assumed always feasible.
- [ ] DR/backups and forward recovery plans verified.

### Post-Upgrade
- [ ] Produce/Fetch smoke tests pass.
- [ ] Consumer groups, retries, DLT, and transactions function.
- [ ] Connect tasks and Streams state restores function.
- [ ] TLS/SASL/ACLs/quotas function.
- [ ] Metrics and alerts function.
- [ ] Latency, throughput, consumer lag, and ISR stable across peak traffic.
- [ ] Runbooks and inventory updated.

## 17. Conclusion

Rolling upgrades allow upgrading Kafka without stopping the entire cluster, but they are only safe when following a supported upgrade path, preserving sufficient replicas and controller quorum, verifying client compatibility, and stepping node by node through health gates.

With KRaft, distinguish binary version from metadata/feature version. Upgrade binaries first, validate behavior, and only then finalize feature levels per the release guide. With ZooKeeper, complete migration to KRaft on the bridge release before moving to Kafka 4.x. Never take downgrade for granted once metadata or storage has changed.

Rehearse in staging, prepare clients and applications, monitor ISR/latency/consumer lag, test Connect/Streams/transactions, and explicitly document the rollback boundary. An upgrade is complete only when data, applications, and operations are stable after maintenance.

## References

- Apache Kafka 4.4 — Upgrading: https://kafka.apache.org/44/getting-started/upgrade/
- Apache Kafka 4.4 — Compatibility: https://kafka.apache.org/44/getting-started/compatibility/
- Apache Kafka 4.4 — KRaft operations and upgrades: https://kafka.apache.org/44/operations/kraft/
- Apache Kafka 4.4 — ZooKeeper to KRaft migration overview: https://kafka.apache.org/44/getting-started/zk2kraft/
- Apache Kafka 4.4 — Kafka Streams Upgrade Guide: https://kafka.apache.org/44/streams/upgrade-guide/
- Apache Kafka 3.9 — Upgrade and ZooKeeper to KRaft migration bridge release: https://kafka.apache.org/39/getting-started/upgrade/
