# Preparing ZooKeeper-to-KRaft Upgrades for Legacy Systems

Older Kafka versions used ZooKeeper to store cluster metadata and elect the controller. KRaft replaces that mechanism with a metadata log replicated across a controller quorum. When migrating a running cluster from ZooKeeper to KRaft, record data in partitions remains on the brokers; what moves is cluster metadata and cluster control authority. This is an architectural change, not merely editing a few properties in `server.properties`.

For legacy systems, separate two activities: **upgrading Kafka software to a bridge release supporting migration**, and then **migrating metadata mode from ZooKeeper to KRaft**. Apache Kafka 4.0 removed ZooKeeper mode; Kafka 3.9 is the final bridge release for performing the migration. Kafka 3.9 documentation requires brokers to be at version 3.9.1 with `inter.broker.protocol.version=3.9` before starting migration. You cannot take a cluster in ZooKeeper mode and start it directly with Kafka 4.x.

## 1. Distinguishing Software Version Upgrades from Metadata Migration

The two activities carry different goals and risks:

| Activity | What Changes | Example |
|---|---|---|
| Software upgrade | Replaces Kafka binaries and bundled libraries, keeping current metadata mode | Upgrading a ZooKeeper cluster from an older version to Kafka 3.9.1 |
| Metadata migration | Transfers metadata authority from ZooKeeper to a KRaft controller quorum | Enabling migration mode, converting each broker to KRaft, then finalizing |
| KRaft software upgrade | Upgrades software version of a cluster already running KRaft | After migration, upgrading a 3.9 KRaft cluster to Kafka 4.x per upgrade guide |

Do not combine all three into one maintenance window. First complete the software upgrade to the bridge release and verify the ZooKeeper cluster operates stably. Only then execute metadata migration. Once migration is finalized, perform the Kafka 4.x upgrade following the KRaft upgrade procedure.

**Final bridge release: Kafka 3.9.**

Kafka 4.x no longer has ZooKeeper mode. If the cluster is on a version older than the bridge release, follow the compatible upgrade path documented for each version until reaching Kafka 3.9.1; do not skip mandatory intermediate upgrade steps.

## 2. Phases of ZooKeeper-to-KRaft Migration

Migration proceeds through multiple phases. Understanding each phase's state helps operations know where metadata is synchronized and when ZooKeeper can be retired.

| Phase | Brokers | Controllers | Metadata Behavior |
|---|---|---|---|
| Initial | All in ZooKeeper mode | ZooKeeper-based controller | ZooKeeper controls the cluster |
| Initial metadata load | Still ZooKeeper mode | KRaft controllers started | KRaft controller loads metadata from ZooKeeper |
| Hybrid | ZK-mode brokers exist | KRaft controller | KRaft controller manages ZK-mode brokers via controller RPCs |
| Dual-write | All brokers converted to KRaft | KRaft controller still in migration mode | KRaft controller continues writing compatible metadata to ZooKeeper |
| Finalized | All brokers KRaft mode | Normal KRaft quorum | Dual-write stops; ZooKeeper is no longer needed for Kafka metadata |

```mermaid
flowchart TD
    A[ZooKeeper mode cluster] --> B[Start KRaft controller quorum]
    B --> C[KRaft controller loads metadata from ZooKeeper]
    C --> D[Hybrid: KRaft controller manages ZK brokers]
    D --> E[Rolling restart each broker to KRaft]
    E --> F[Dual-write: all brokers KRaft]
    F --> G[Finalize controller migration mode]
    G --> H[Fully KRaft cluster]
    H --> I[Decommission ZooKeeper after verification]
```

During the hybrid phase, the KRaft controller sends controller RPCs such as `UpdateMetadata` and `LeaderAndIsr` to brokers still running in ZooKeeper mode. Once the last broker switches to KRaft, the controller stays in migration mode until the administrator finalizes it.

## 3. Supported Version Path

Before planning, identify the current Kafka version, Java runtime, operating system, plugins, and integrations surrounding the cluster.

Per Kafka 3.9 ZooKeeper-to-KRaft documentation:

- Brokers must be upgraded to Kafka 3.9.1 before migration.
- `inter.broker.protocol.version` must be set to `3.9` during preparation/migration.
- Kafka 3.9 is the final bridge release; Kafka 4.0 and later run KRaft only.
- Do not change metadata version/IBP while migration is in progress.
- After finalization, rolling back to ZooKeeper mode is not possible.

If the legacy cluster needs multiple upgrades to reach 3.9.1, complete each one per its respective upgrade guide, verify the cluster after each step, and keep IBP at the documented level. Do not change broker version, metadata version, storage layout, and security architecture in the same rollout.

## 4. Pre-Migration Compatibility Checks

Not every ZooKeeper-mode configuration or feature is automatically compatible with KRaft. Build an inventory before provisioning the controller quorum.

### Brokers and Storage

- Record `broker.id`, `log.dirs`, `listeners`, `advertised.listeners`, `inter.broker.listener.name`, `security.inter.broker.protocol`, and per-listener overrides.
- Ensure every broker has an explicit `broker.id` that is a non-negative integer and does not exceed `reserved.broker.max.id`.
- Check all log directories, filesystems, permissions, and disk space. During migration, a failure in one log directory on a multi-log-dir broker can halt the broker; fix storage issues before continuing.
- Record replication factors, `min.insync.replicas`, ISR, under-replicated partitions, and offline partitions.
- Verify the cluster has no ongoing reassignments, large recoveries, or broker restart loops.

### Metadata and Security

- Inspect topics, partitions, topic configurations, quotas, ACLs, SCRAM credentials, and dynamic configurations.
- If using `kafka.security.authorizer.AclAuthorizer`, prepare to switch to `org.apache.kafka.metadata.authorizer.StandardAuthorizer` when brokers convert to KRaft.
- Check `control.plane.listener.name`; if configured, it must be removed when converting brokers to KRaft per the migration guide.
- Review `AlterConfigPolicy`. Kafka 3.9.2 includes a compatibility fix for parameter differences in `SUBTRACT`, `DELETE`, and `APPEND` operations (KIP-1252); if the system uses a custom policy, test on the exact patch release before rollout.
- Check whether any currently used feature is unsupported in KRaft on the target version. Do not assume that the cluster starting up means every feature in use is compatible.

### Systems Depending on ZooKeeper

Determine whether ZooKeeper is used by other applications or platforms besides Kafka. Decommission ZooKeeper only after the Kafka migration is complete and you have verified no other workloads depend on that ensemble.

## 5. Data Preparation and Recovery Plan

Before migration, have configuration records and a verified recovery capability:

1. Back up ZooKeeper following ensemble operational procedures, including appropriate snapshots and transaction logs.
2. Save copies of broker/controller configs, topic configs, ACLs, quotas, listeners, TLS/SASL settings, and the broker ID list.
3. Record the current cluster ID, metadata version, broker versions, and replication state.
4. Confirm Kafka data and log directory backups can be restored per existing runbooks.
5. Create a staging environment or topology replica closely resembling production to rehearse migration and rollback.
6. Define the maintenance window, stop criteria, approvers for each phase, and recovery wait times.

Do not rely on copying a live ZooKeeper directory as your sole backup. Take consistent snapshots/backups per ZooKeeper guidance and test restoration before relying on them.

## 6. Retrieving the Current Cluster ID

The KRaft controller quorum must use the exact cluster ID of the existing ZooKeeper cluster. Do not generate a new cluster ID for migration.

You can read the cluster ID from ZooKeeper:

```bash
bin/zookeeper-shell.sh zk-1.internal:2181 get /cluster/id
```

Or inspect `meta.properties` inside a broker's data directory. Cross-check records to ensure all brokers belong to the same cluster. Record the cluster ID in the change record and pass that exact value when formatting controller storage.

## 7. Designing the KRaft Controller Quorum

KRaft controllers hold the metadata log and participate in the quorum. For production, use three or five dedicated controllers placed across appropriate failure domains. The quorum requires a majority to operate:

\[
Majority = \lfloor N/2 \rfloor + 1
\]

| Controller Voters | Required Majority | Voters Lost While Maintaining Majority |
|---:|---:|---:|
| 3 | 2 | 1 |
| 5 | 3 | 2 |

Controller `node.id` values must differ from all existing `broker.id` values. In KRaft, brokers and controllers share the node ID namespace. If existing brokers have IDs 0, 1, 2, do not reuse those IDs for new controllers.

Separate the controller role from the broker role in critical environments. Combined nodes (`broker,controller`) are simpler but prevent scaling or rolling-restarting controllers independently of brokers.

### Listeners and Connectivity

Controllers require a dedicated listener, e.g. `CONTROLLER://controller-1.internal:9093`. Brokers must be able to reach the controller listener; controllers also need the inter-broker listener to send RPCs to brokers during migration. Firewalls/security groups must allow these exact paths.

### Example Controller Config in Migration Mode

This is an illustrative example of a controller in a quorum topology; replace hostnames, listener protocols, TLS/SASL, and storage settings for your environment.

```properties
process.roles=controller
node.id=3000

listeners=CONTROLLER://controller-1.internal:9093
controller.listener.names=CONTROLLER
controller.quorum.bootstrap.servers=controller-1.internal:9093,controller-2.internal:9093,controller-3.internal:9093

listener.security.protocol.map=CONTROLLER:SSL,INTERNAL:SASL_SSL
inter.broker.listener.name=INTERNAL

zookeeper.metadata.migration.enable=true
zookeeper.connect=zk-1.internal:2181,zk-2.internal:2181,zk-3.internal:2181
```

`controller.quorum.bootstrap.servers` is the list of endpoints nodes use to discover the quorum under the bridge release's dynamic quorum configuration. If using a static quorum, configure strictly according to the `controller.quorum.voters` model supported by that version; do not mix the two quorum models. Controllers also need keystores/truststores and authentication configs matching actual listeners.

### Formatting and Starting Controllers

Use the cluster ID read from ZooKeeper. The following example illustrates bootstrapping the first voter for a Kafka 3.9 dynamic quorum:

```bash
ZK_CLUSTER_ID='paste-existing-cluster-id-here'

bin/kafka-storage.sh format \
  --standalone \
  --cluster-id "$ZK_CLUSTER_ID" \
  -c config/kraft/controller.properties

bin/kafka-server-start.sh config/kraft/controller.properties
```

This is the bootstrap command for the first voter, not a command to repeatedly format the same controller or build a three-node quorum by cloning one metadata directory. For a dynamic quorum, provision subsequent controllers using the same cluster ID and `--no-initial-controllers`, start each node, and add it to the quorum with `kafka-metadata-quorum.sh add-controller` following Kafka 3.9.1 procedures. Monitor `describe --replication` to confirm the new controller catches up before completing membership. Each controller must have its own storage directory and node identity. Never reformat storage that already contains metadata.

Example formatting an additional controller node:

```bash
ZK_CLUSTER_ID='paste-existing-cluster-id-here'

bin/kafka-storage.sh format \
  --cluster-id "$ZK_CLUSTER_ID" \
  -c config/kraft/controller-2.properties \
  --no-initial-controllers
```

After starting the new controller, add it to the dynamic quorum via CLI with `--command-config` pointing to that controller's config and `--bootstrap-server` pointing to a running broker. Do not use this procedure for a static quorum; follow the selected quorum mode.

```bash
bin/kafka-metadata-quorum.sh \
  --command-config config/kraft/controller-2.properties \
  --bootstrap-server broker-1.internal:9092 \
  add-controller

bin/kafka-metadata-quorum.sh \
  --bootstrap-server broker-1.internal:9092 \
  describe --replication
```

## 8. Enabling Migration Mode on ZooKeeper Brokers

Once the KRaft controller quorum is running, add migration settings to brokers running in ZooKeeper mode. Each broker must keep `broker.id` and `zookeeper.connect`, while adding controller bootstrap endpoints, controller listener name, and the migration flag.

Example:

```properties
broker.id=0
listeners=PLAINTEXT://:9092
advertised.listeners=PLAINTEXT://broker-1.internal:9092

listener.security.protocol.map=PLAINTEXT:PLAINTEXT,CONTROLLER:PLAINTEXT

inter.broker.protocol.version=3.9
zookeeper.connect=zk-1.internal:2181,zk-2.internal:2181,zk-3.internal:2181
zookeeper.metadata.migration.enable=true

controller.quorum.bootstrap.servers=controller-1.internal:9093,controller-2.internal:9093,controller-3.internal:9093
controller.listener.names=CONTROLLER
```

With TLS/SASL, use the cluster's real protocol map and credentials; `PLAINTEXT` here is purely illustrative. Ensure `CONTROLLER` is declared in `listener.security.protocol.map` and brokers can reach all required controller endpoints.

Restart brokers one by one following a rolling procedure. Never restart all brokers simultaneously. After each broker:

- Verify the broker re-registers and serves requests normally.
- Check partition leaders, ISR, and under-replicated partitions.
- Monitor controller/broker logs for ZooKeeper or KRaft connection errors.
- Do not proceed to the next broker until the cluster stabilizes.

When the last ZooKeeper broker restarts with the migration configuration, metadata migration begins automatically. Monitor controller logs to confirm the message:

```text
Completed migration of metadata from Zookeeper to KRaft
```

Do not rely solely on process health or open controller ports to conclude metadata has loaded. Verify the migration log message and cluster state.

During migration, Apache Kafka recommends enabling `TRACE` for the migration package on KRaft controllers and `DEBUG` on related controller/broker packages to aid investigation:

```properties
log4j.logger.org.apache.kafka.metadata.migration=TRACE
```

Keep verbose logging only during the migration window and revert to normal operational log levels after verifying completion to avoid unnecessary log volume.

## 9. Converting Each Broker to KRaft Mode

After the KRaft controller finishes metadata migration, brokers are still running in ZooKeeper mode. The KRaft controller continues sending required controller RPCs to these brokers during the hybrid phase.

Convert each broker via rolling restart:

1. Keep the existing broker ID and set it as `node.id`.
2. Add `process.roles=broker`.
3. Remove `broker.id` and use `node.id`.
4. Remove `zookeeper.connect` and `zookeeper.metadata.migration.enable` from the broker config.
5. Keep `controller.quorum.bootstrap.servers` and `controller.listener.names`.
6. Keep corresponding listener/client/inter-broker configs; remove `control.plane.listener.name` if previously configured.
7. If using `kafka.security.authorizer.AclAuthorizer`, switch to `org.apache.kafka.metadata.authorizer.StandardAuthorizer` and verify ACLs/principals.
8. Do not set `inter.broker.protocol.version` for KRaft brokers in the final config; KRaft uses the `metadata.version` feature level.

Example broker config after conversion:

```properties
process.roles=broker
node.id=0

listeners=PLAINTEXT://:9092
advertised.listeners=PLAINTEXT://broker-1.internal:9092
listener.security.protocol.map=PLAINTEXT:PLAINTEXT,CONTROLLER:PLAINTEXT

controller.quorum.bootstrap.servers=controller-1.internal:9093,controller-2.internal:9093,controller-3.internal:9093
controller.listener.names=CONTROLLER

# No longer has broker.id, zookeeper.connect, or migration flag.
# Do not configure inter.broker.protocol.version for KRaft brokers.
```

This is an illustrative config; retain other production properties such as `log.dirs`, replication, authorizer, TLS/SASL, quotas, and inter-broker listener settings. Do not change a broker's node ID, as it must preserve its identity in the cluster.

After each broker restart, verify the broker registers in KRaft, partition leaders/ISR recover, and client traffic returns to normal. Move to the next broker only after the previous one stabilizes. Repeat until all brokers run in KRaft mode.

## 10. Finalizing Migration on Controllers

Once all brokers are in KRaft mode, the cluster may still be in the dual-write phase. The KRaft controller continues migration compatibility with ZooKeeper until the administrator finalizes it.

Before finalizing:

- Confirm every broker is running in KRaft mode and no ZooKeeper-mode brokers remain.
- Confirm the controller quorum has a leader, majority, and stable metadata replication.
- Check topics/partitions, ACLs, quotas, dynamic configs, and client traffic.
- Check producers/consumers, Kafka Connect, Kafka Streams, MirrorMaker, and dependent integrations.
- Keep the ZooKeeper ensemble and backups during the planned soak/validation period.

To finalize, on each controller:

1. Remove `zookeeper.metadata.migration.enable`.
2. Remove `zookeeper.connect` and any unused ZooKeeper-only configs.
3. Restart controllers one at a time—only one voter at a time—and wait for quorum stability before moving to the next node.
4. Check logs to confirm controllers have exited migration mode and the quorum remains healthy.

After finalization, ZooKeeper is no longer needed for Kafka metadata. However, decommission the ensemble only after verifying no other applications use it. **After finalization, the cluster cannot roll back to ZooKeeper mode.** Some operations teams keep ZooKeeper running for one to two weeks in the dual-write phase to observe KRaft before finalizing; the duration should be based on your system's risk and operational plan.

## 11. Verification After Each Phase

### Controller Quorum Status

```bash
bin/kafka-metadata-quorum.sh \
  --bootstrap-server broker-1.internal:9092 \
  describe --status

bin/kafka-metadata-quorum.sh \
  --bootstrap-server broker-1.internal:9092 \
  describe --replication
```

Check the controller leader, voter membership, high watermark, and follower lag. During migration, ensure the quorum has a majority and the metadata log is caught up.

### Broker and Partition Status

```bash
bin/kafka-topics.sh --bootstrap-server broker-1.internal:9092 \
  --describe --under-replicated-partitions

bin/kafka-topics.sh --bootstrap-server broker-1.internal:9092 \
  --describe --unavailable-partitions
```

### Application Status

- Producer errors/retries and request latency do not spike abnormally.
- Consumer group lag is stable; offset commits and rebalances work normally.
- Kafka Connect connectors/tasks are not `FAILED`.
- Kafka Streams applications/tasks and state stores are ready.
- ACLs, SCRAM, TLS/SASL, and quotas remain enforced properly.
- Admin tools, monitoring, backups, and automation use the proper KRaft/broker endpoints.

Capture a baseline prior to migration to compare after each phase. If an error occurs, stop at the current phase and resolve it before continuing.

## 12. Changes to Avoid During Migration

| Change | Why Avoid It |
|---|---|
| Changing `inter.broker.protocol.version` or metadata version mid-migration | Kafka does not support changing metadata version during migration; can break the cluster |
| Upgrading binaries to Kafka 4.x before metadata migration completes | Kafka 4.x has no ZooKeeper mode; 3.9 is the final bridge release |
| Using a new cluster ID | The controller quorum will not belong to the existing cluster metadata |
| Reusing a `broker.id` as a controller `node.id` | Brokers and controllers share the node ID namespace in KRaft |
| Changing a broker's ID when switching to KRaft | Breaks identity mapping of the existing broker |
| Reformatting log or metadata directories that contain data | Can destroy metadata/data identity and prevent the node from joining the cluster |
| Stopping ZooKeeper before finalization | Migration controller still needs ZooKeeper for dual-write |
| Restarting multiple brokers/controllers at once | Can lose ISR or controller quorum majority |
| Deleting ZooKeeper right after the last broker switches to KRaft | Controllers may still be in the dual-write phase |

## 13. Rollback Before Finalization

Rollback is only possible if migration has not yet been finalized. How to revert depends on the last completed phase; it is not just deleting `process.roles` and restarting.

- If only preparing or provisioning the KRaft controller quorum, reverting is simpler because brokers are still in ZooKeeper mode.
- If migration mode was enabled on brokers, use the exact Kafka 3.9 revert procedure for that phase. The procedure may require deprovisioning the KRaft quorum, checking controller epoch in ZooKeeper, handling `/controller` and `/migration`, and rolling-restarting brokers.
- If brokers already switched to KRaft, reverting is more complex and involves one or more rolling restarts.
- Once migration is finalized, reverting to ZooKeeper mode is impossible.

In particular, when reverting after the KRaft controller has written metadata state, the controller epoch in ZooKeeper may be lower than the KRaft controller epoch. Kafka 3.9 documentation requires checking and handling the epoch before a ZooKeeper controller is re-elected. Never run znode deletion commands from memory; choose the exact revert table for the last completed phase in official documentation and execute under a backed-up change plan.

## 14. Common Errors

| Symptom | Possible Cause | Troubleshooting Direction |
|---|---|---|
| KRaft controller fails to start | Wrong cluster ID, duplicate node ID, incorrect storage format/quorum config | Cross-check `/cluster/id`, `meta.properties`, node IDs, and controller logs |
| Controller cannot connect to brokers | Missing inter-broker listener or wrong listener security protocol map | Check `inter.broker.listener.name`, `controller.listener.names`, DNS/firewall/TLS |
| Migration does not start after rolling brokers | A broker lacks migration flag or was not restarted with updated config | Check all brokers, `zookeeper.metadata.migration.enable`, and controller logs |
| Metadata migration stalls | ZooKeeper connectivity, migration state, or compatibility issue | Check controller TRACE logs, ZK logs, and patch release notes |
| Broker fails to enter KRaft | Leftover ZooKeeper-only config, node ID changed, or controller quorum unhealthy | Diff before/after broker configs and check controller connectivity |
| ACLs fail after migration | Authorizer not switched properly or principal/ACL incompatibility | Check `StandardAuthorizer`, super users, and ACL audit |
| Controller quorum loses majority | Multiple voters stopped or network partition | Restore voters and quorum before continuing |
| Broker halts due to log directory error | One log directory among multiple `log.dirs` is corrupted | Fix storage/permissions before proceeding with migration |

## 15. Phased Execution Runbook with Control Gates

| Gate | Work to Complete | Criteria to Proceed |
|---|---|---|
| G0 — Inventory | Versions, broker IDs, cluster ID, features, storage, security, and dependencies | No unresolved feature blockers remain |
| G1 — Bridge release | Upgrade ZooKeeper cluster to 3.9.1, set IBP 3.9 | Cluster stable, no under-replicated/offline partitions beyond baseline |
| G2 — KRaft controllers | Provision controller quorum with same cluster ID, listeners, and migration config | Quorum has leader/majority; controller logs healthy |
| G3 — Broker migration mode | Rolling restart all ZK brokers with migration flag and controller endpoints | Controller logs report metadata migration completed |
| G4 — KRaft brokers | Convert each broker to `process.roles=broker`, keeping node ID | All brokers KRaft, partitions/ISR and client traffic stable |
| G5 — Finalize | Remove migration flag/ZK configs on controllers, rolling restart controllers | KRaft quorum operates normally, no ZooKeeper dependency |
| G6 — Decommission | Verify external non-Kafka dependencies, then decommission ZooKeeper | No workloads using ZooKeeper; backups and audit retained |

Every gate needs an owner, log/metric evidence, and a go/no-go decision. If a gate fails, hold at the current phase and resolve the issue rather than pushing forward to "meet the schedule."

## 16. Migration Preparation Checklist

- [ ] Identify current Kafka version and upgrade path to bridge release 3.9.1.
- [ ] Complete software upgrade separately, setting `inter.broker.protocol.version=3.9`.
- [ ] Do not change IBP/metadata version during metadata migration.
- [ ] Retrieve cluster ID from ZooKeeper and reuse it for the KRaft controller quorum.
- [ ] Broker IDs are non-negative integers, explicitly declared.
- [ ] Controller node IDs do not collide with any broker ID.
- [ ] Inspect log directories, disks, filesystems, and replica health.
- [ ] Review feature compatibility, ACLs/authorizers, SCRAM, quotas, and dynamic configs.
- [ ] Prepare controller quorum, controller listener, inter-broker listener, and firewall rules.
- [ ] Back up ZooKeeper/configs/data and rehearse phase-by-phase rollback.
- [ ] Enable migration mode and rolling-restart brokers one node at a time.
- [ ] Confirm log message `Completed migration of metadata from Zookeeper to KRaft`.
- [ ] Convert each broker to KRaft, preserving broker/node IDs.
- [ ] Confirm all brokers are on KRaft before finalizing controllers.
- [ ] Retain ZooKeeper until finalization and verify non-Kafka dependencies.
- [ ] Decommission ZooKeeper only after evidence of stable KRaft cluster operation.

## References

- [Apache Kafka 4.4 KRaft Operations — Kafka 3.9 as the final bridge release](https://kafka.apache.org/44/operations/kraft/)
- [Apache Kafka 3.9 ZooKeeper to KRaft Migration — migration and revert procedure](https://kafka.apache.org/39/operations/kraft/)
- [Apache Kafka 3.9 Upgrade Guide](https://kafka.apache.org/39/documentation/#upgrade)
- [Apache Kafka 3.9 Broker Configs — `zookeeper.metadata.migration.enable`](https://kafka.apache.org/39/configuration/broker-configs/)

Preparing a ZooKeeper-to-KRaft migration requires an appropriate bridge release, a controller quorum using the exact existing cluster ID, consistent broker IDs/node IDs, and separately verified phases. Upgrade to Kafka 3.9.1 with IBP 3.9 first; load metadata into KRaft controllers; convert brokers one node at a time; and only then finalize controllers and retire ZooKeeper. The most critical boundary is finalization: before it, phase-specific revert procedures exist; afterward, reverting to ZooKeeper mode is impossible.
