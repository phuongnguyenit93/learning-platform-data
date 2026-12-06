# Rollback Conditions and Non-Downgradable Changes

Upgrading Kafka is not merely swapping broker binary files. An upgrade can change inter-broker protocols, cluster feature levels, KRaft metadata, record serialization formats, client behaviors, and Kafka Connect or Kafka Streams state. If a rollback is needed, the older version must be able to understand the data and metadata created by the newer version.

Therefore, distinguish three actions:

- **Binary rollback:** reverting to the previous broker/client executable version.
- **Protocol or feature downgrade:** lowering the feature level advertised by the cluster to brokers and clients.
- **Data restore/recovery:** recovering metadata or records from backup/DR when current state is no longer compatible.

These three actions are not equivalent. Reverting to an older binary does not automatically lower `metadata.version`, does not restore records deleted by retention, and does not reverse a data migration. Some changes can be downgraded within a specific version range; others require a forward fix or restoring from a compatible backup.

## 1. Rollback Is Not Always a Downgrade

| Action | What Changes? | Key Prerequisite |
|---|---|---|
| Binary rollback | Executable version of broker/client | Old binary must support current metadata, protocol, and log format |
| Protocol downgrade | Inter-broker protocol level in releases using this config | All brokers must support the target protocol level |
| Feature downgrade | Feature levels such as `metadata.version` in KRaft | Release must support downgrade and cluster must not have used irreversible features |
| Config rollback | Broker/topic/client config values | Old config remains valid and has not produced irreversible data side effects |
| Application rollback | Producer/consumer/Connect/Streams version | Schemas, state stores, and written records must remain compatible |
| Data restore | Restoring logs/metadata from backup or DR | Backup is consistent, restorable, and meets RPO/RTO |

For example, a new broker upgraded the feature level and wrote metadata in the new format. Swapping binaries back to the old version can prevent the broker from starting or reading metadata. Conversely, if binaries were upgraded while keeping the feature level at the old level, binary rollback may still be feasible if the release compatibility matrix allows it.

Never assume rollback is possible simply because old Docker images or packages were retained.

## 2. Distinguishing Binary, Protocol, and Feature Versions

Kafka has multiple version layers:

| Layer | Purpose | Example/Concept |
|---|---|---|
| Broker binary version | Running software version | Kafka broker release |
| Client version | Producer/consumer/admin client version | `kafka-clients` library |
| Inter-broker protocol | Protocol brokers use to communicate | IBP in older releases |
| Metadata feature level | Feature/metadata format enabled by cluster | `metadata.version` in KRaft |
| KRaft quorum feature | Metadata quorum capabilities/format | `kraft.version` in supporting releases |
| Record/message format | How records are encoded in the log | Message format/record batch version |
| Application/schema version | Application payload contract and state | Avro/Protobuf/JSON schema version |

These layers are related but do not necessarily advance together. A cluster can run new binaries while holding protocol/feature levels at older levels to preserve compatibility during a rolling upgrade.

### IBP in Older Releases

Previous Kafka versions used `inter.broker.protocol.version` (IBP) to control inter-broker protocol. The upgrade process typically upgraded binaries first, kept IBP at the old level during the rolling upgrade, and then advanced IBP after all brokers ran the new version.

IBP's role changed over Kafka's history and is not a universal control for all modern releases. Do not add `inter.broker.protocol.version` to new configs if your release has transitioned to feature levels or removed this property.

### `metadata.version` in KRaft

In KRaft, `metadata.version` is the cluster metadata feature level. It is not simply the binary version number and should not be edited manually in `server.properties`.

Feature levels are managed via Kafka's feature API/CLI. Upgrade/downgrade feasibility depends on broker version, features in use, and the cluster's finalized state. Always read release notes and upgrade/downgrade documentation for the exact version pair.

## 3. Identify Supported Upgrade Paths Before Starting

Not every Kafka version supports a direct upgrade from any old version. You may need to step through one or more intermediate versions, change Java runtimes, or handle ZooKeeper/KRaft separately.

Preflight must verify:

- Current Kafka version and target version.
- Mandatory intermediate versions per release notes.
- Java runtimes supported by each version.
- Current broker protocol/metadata feature levels.
- KRaft or ZooKeeper mode; if KRaft, controller quorum and role layout.
- Kafka client compatibility for producers, consumers, and `AdminClient`.
- Kafka Connect workers, connector plugins, and converters.
- Kafka Streams applications, state stores, and changelog compatibility.
- Schema Registry or schema service if present.
- OS, filesystem, container images, and security providers.
- Deprecated/removed configs or changed defaults.

Example inventory to save:

~~~text
Cluster: payments-prod
Current broker release: <current-version>
Target broker release: <target-version>
Current metadata.version: <current-feature-level>
Current KRaft/ZooKeeper mode: <mode>
Controller layout: <controller-only or combined>
Java runtime: <version>
Connect workers/plugins: <versions>
Streams applications: <versions>
Producer/consumer client libraries: <versions>
Schema compatibility policy: <policy>
~~~

Do not infer versions solely from Docker tag names or installation directory names. Inspect the actual broker runtime, package/image digests, and feature state.

## 4. Compatibility Matrix Must Cover the Entire Ecosystem

Brokers are not the only components affected:

| Component | Upgrade Risk | Must Verify |
|---|---|---|
| Producer | Changed defaults, retries, idempotence, compression, or APIs | Client compatibility, acks, serializers, and timeouts |
| Consumer | Changed rebalances, fetches, group protocol, or offset behavior | Group membership, commits, and replays |
| Kafka Connect | Worker protocol, connector plugins, converters, and offsets | Worker/connector compatibility, configs, and source offsets |
| Kafka Streams | State stores, changelogs, topologies, and processing semantics | Upgrade path, standby restore, and `application.id` |
| Schema Registry | Compatibility modes, serializers/deserializers | Schema IDs, subject naming, and backward/forward compatibility |
| Security | SASL/TLS providers, principal mapping, ACLs | Authentication and authorization post-upgrade |
| Monitoring | JMX names, metric labels, and exporters | Dashboards/alerts do not lose time series |
| Automation | CLI flags, config defaults, and Admin APIs | Scripts and IaC work with target version |

A broker upgrade can succeed while an incompatible Connect worker still halts a CDC pipeline. A Streams application rollback with incompatible state stores may require rebuilding state from changelogs or upstream sources.

## 5. Distinguishing Config Rollback from Data Rollback

Some config changes can be undone by restoring the old value. However, a configuration may already have produced side effects before being reverted.

| Change | Is Reverting Config Enough? | Reason |
|---|---|---|
| Increasing log level | Usually yes | Does not alter data |
| Changing request thread count | Usually yes | Monitor load after changing |
| Changing quotas | Usually yes | Clients may have been throttled or exceeded capacity while active |
| Decreasing `retention.ms` | Uncertain | Already deleted segments do not reappear |
| Enabling compaction | No | Older records may already be compacted |
| Increasing partition count | No | Kafka does not support reducing partition counts in-place |
| Deleting a topic | No | Recreating a topic with the same name does not restore old logs |
| Upgrading metadata feature level | Depends on feature/release | A downgrade path may no longer exist |
| ZooKeeper-to-KRaft migration | Must not assume yes | Migration/finalization may be a point of no return |
| Changing schema and producing new records | No | New records may be unreadable by old consumers |

Rollback evaluation must assess both config state and side effects already incurred.

## 6. Changes That Must Be Treated as Non-Downgradable

A change should be treated as non-downgradable if release documentation does not publish a supported return path or if data has been written in a format the old version cannot understand.

### New Metadata or Feature Levels

Once a cluster activates a new feature level, old brokers may not understand the corresponding metadata or protocol. Some feature levels can downgrade before the feature is finalized/used; others do not support downgrade. There is no universal rule across all Kafka releases.

### ZooKeeper to KRaft

Migrating metadata from ZooKeeper to KRaft changes where and how the cluster manages metadata. This is an architectural change, not a single config edit. Once migration/finalization is complete, do not plan rollback by restarting legacy ZooKeeper unless the exact release procedure explicitly states support.

### Record Format and Log Data

Older releases may use separate message format version configs. Newer versions may write record batches or metadata that older brokers/clients cannot read. If the log already contains the new format, binary rollback may be unsafe.

### Partition Count

Kafka supports increasing partition counts, but does not support decreasing a topic's partition count in-place. If increased by mistake, the standard remediation is creating a new topic with the desired partition count and migrating data/consumers cleanly.

### Retention and Compaction

Once retention or compaction deletes records/segments, increasing retention or disabling compaction does not recover removed data. Separate backups/archives are needed if data must be restored.

### Schemas and Application State

A new producer may have written schemas/payloads that old consumers cannot parse. Streams state stores or changelogs may have changed with the application version. Reverting application binaries does not guarantee state remains readable.

## 7. KRaft: Controlling `metadata.version` and Quorum

In KRaft, the metadata quorum stores the cluster's metadata log. Upgrading broker binaries and upgrading metadata feature levels are two separate steps. Both broker compatibility and quorum health must be checked.

Before upgrading:

- Confirm the controller quorum has a leader and full voter majority.
- Check metadata log lag and snapshot status.
- Verify controller-only or combined node layout.
- Confirm every broker/controller supports the target feature level.
- Identify which features will be enabled post-upgrade.
- Read downgrade support for each feature level.

Check quorum status:

~~~bash
kafka-metadata-quorum.sh \
  --bootstrap-server kafka-1:9092 \
  describe \
  --status
~~~

Check feature levels:

~~~bash
kafka-features.sh \
  --bootstrap-server kafka-1:9092 \
  describe
~~~

Command names and options may vary by Kafka release/distribution. Check `--help` on the exact binary and documentation for the running version.

### Never Upgrade `metadata.version` Mid-Rolling Binary Upgrade

During a rolling upgrade, keep feature levels at a level supported by all running brokers. Upgrade feature levels only after broker/controller binaries are upgraded and cluster health stabilizes, following the sequence in the release guide.

Illustrative feature upgrade command:

~~~bash
kafka-features.sh \
  --bootstrap-server kafka-1:9092 \
  upgrade \
  --feature metadata.version=<supported-target-level>
~~~

Never copy feature level values from another cluster or an old example. Confirm the target level is supported by all brokers/controllers and matches the exact release.

### Downgrade Features Only When Supported

Some releases include a feature downgrade command:

~~~bash
kafka-features.sh \
  --bootstrap-server kafka-1:9092 \
  downgrade \
  --feature metadata.version=<supported-previous-level>
~~~

This syntax is illustrative and does not guarantee any `metadata.version` is downgradable. Before running it, check the release support matrix, feature dependencies, finalized status, and rollback conditions. If downgrade is unsupported, stay on current binaries and forward-fix or restore per the DR plan.

## 8. ZooKeeper to KRaft Is a Separate Migration

Do not bundle ZooKeeper-to-KRaft migration into a routine broker version upgrade without a dedicated plan. Migration has its own steps, version prerequisites, and metadata synchronization.

Preflight:

- Confirm the release supports the migration path from the current mode.
- Confirm the ZooKeeper ensemble is healthy and backed up per guidelines.
- Check broker/controller versions and quorum configurations.
- Check metadata sync, ACLs, topic configs, and broker registrations.
- Plan controller quorum transition and cutover.
- Explicitly identify the migration point after which reverting to ZooKeeper is no longer supported.

Never manually copy ZooKeeper data into KRaft metadata directories or vice versa. Never run two metadata authorities concurrently for the same cluster outside a supported migration procedure.

Once KRaft migration is finalized, treat KRaft as the metadata authority. If recovery is needed, use appropriate KRaft-aware backup/DR procedures; do not treat an old ZooKeeper snapshot as an equivalent rollback.

## 9. Preparing Backups and Recovery Before Upgrading

A backup must be restorable, not just a file copy that happened to be created. Identify data and metadata needing protection:

| Target | What to Save | How to Verify |
|---|---|---|
| Broker configuration | Static/dynamic configs, listeners, log dirs, racks, quotas | Export and diff |
| Topic metadata/configs | Partitions, RF, cleanup, retention, min ISR | Describe/export pre-upgrade |
| ACLs | Principals, resources, operations, hosts, patterns | Export and test restore |
| Quotas | User/client/default overrides | Describe configs |
| Consumer offsets | Groups, topics, partitions, committed offsets | Export offsets for critical workloads |
| Connect | Worker configs, connector configs, plugin versions, source offsets | Export REST configs and back up required backends |
| Streams | Application configs, state/changelog strategy | Test restore/rebuild |
| Schemas | Subjects, schema versions, compatibility modes | Export and test compatibility |
| KRaft metadata | Snapshots/backups via supported mechanisms | Restore drill in isolated environment |
| Business records | Archives, source of truth, or DR cluster | Test replay and reconciliation |

Never directly copy log or metadata directories actively used by a broker and call that a consistent backup. Use snapshots/backup workflows supported by your Kafka distribution, storage platform, or vendor.

Replication is not an independent backup. Deletions, logical corruption, or bad records can replicate to DR. Maintain backups/archives with separate retention and deletion permissions.

## 10. Pre-Upgrade Cluster Health Checks

Do not start a rolling upgrade while the cluster is degraded.

Verify:

- Offline partition count is 0.
- Under-replicated partitions are 0, or have a well-understood exception.
- ISR is stable without continuous shrinking.
- No offline brokers/log directories.
- KRaft quorum has a leader and sufficient voters.
- Disk has headroom for log growth, reassignment, and recovery.
- CPU, heap, GC, and network are not saturated.
- Consumer lag is within SLO or has a drain plan.
- Producer errors/retries/throttling are normal.
- Connect tasks and Streams apps are stable.
- Backup/restore tests have passed.

If the cluster currently has URPs, offline partitions, quorum instability, or nearly full disks, fix the root cause first. Upgrading during an incident expands blast radius and obscures causality.

## 11. Canary and Staging Before Production

An upgrade plan must be rehearsed in a production-like environment:

1. Use the same source and target versions.
2. Use the same KRaft/ZooKeeper mode and controller layout.
3. Use the same storage type, filesystem, and JVM.
4. Use similar topics/partitions/RF.
5. Use the same client, Connect plugin, and Streams application versions.
6. Run representative workloads and measure latency/throughput.
7. Test rolling restarts, controller failover, and broker recovery.
8. Test feature-level activation/downgrade paths in the lab.
9. Rehearse rollback or forward-fix.
10. Record the duration of each step and stop criteria.

Staging is only useful when topology and workload are sufficiently representative. A tiny cluster cannot fully validate production recovery times or network load.

## 12. Rolling Upgrade: Binaries First, Features Later

General workflow:

~~~mermaid
flowchart TD
    A[Inventory and supported path] --> B[Backup and restore test]
    B --> C[Pre-upgrade health gates]
    C --> D[Upgrade one controller/broker at a time]
    D --> E[Wait for quorum, ISR and traffic recovery]
    E --> F{All nodes on target binary?}
    F -->|No| D
    F -->|Yes| G[Validate clients, Connect and Streams]
    G --> H[Upgrade protocol/feature level]
    H --> I[Post-upgrade validation]
    I --> J[Close rollback window after approval]
~~~

The sequence of controller-only nodes and broker nodes must follow the exact release's upgrade guide. In KRaft, maintain quorum majority throughout rolling restarts; never stop enough voters simultaneously to lose quorum. For combined broker/controller nodes, keep enough controller voters and data brokers available.

One node at a time is the general safe rule, though exact node counts and sequence depend on topology, quorum size, and release procedures. After each node:

- Wait for the broker to re-register and serve requests.
- Check leader/ISR and URPs.
- Check the controller quorum if the node has a controller role.
- Check producer/consumer errors and latency.
- Proceed only after guardrails recover.

Never upgrade feature levels while any broker still runs an older binary that does not support that level.

## 13. Holding Old Feature Levels During the Rollback Window

After all binaries are upgraded, there can be a phase where the cluster keeps the old feature level. This serves as a validation window before enabling new metadata/protocol capabilities.

During this window:

- Confirm all brokers/controllers run the target binary.
- Verify client, Connect, Streams, and schema compatibility.
- Run production-like traffic.
- Monitor latency, throughput, ISR, quorum, and consumer lag.
- Confirm binary rollback is supported by the release while feature levels remain old.
- Do not activate new features if the rollback option must remain open.

Once owners approve, upgrade feature levels per the release guide. Record the exact time of feature activation and who approved it; that may mark the closing of the rollback window.

## 14. Stop Conditions During Rolling Upgrade

Halt the rollout and do not upgrade the next node if any of the following occur:

| Signal | Action |
|---|---|
| KRaft quorum loses leader or lacks majority | Halt rollout; restore quorum |
| Offline partitions appear | Halt rollout; verify data availability |
| URPs rise persistently or ISR shrinks continuously | Halt; restore replica health |
| Broker fails to re-register | Hold rollout; inspect startup/logs/configs |
| Disk/log directory offline or free space below threshold | Halt; resolve storage |
| Producer errors/timeouts exceed SLO | Halt; inspect request paths and protocols |
| Consumer lag grows rapidly | Halt; check rebalances/fetches/processing |
| Connect tasks or Streams apps fail | Halt component rollout; inspect compatibility/state |
| Authentication/ACL failures | Halt; check listeners, principal mapping, and ACLs |
| p99 latency or resources breach guardrails | Halt; assess impact before continuing |

Never treat process startup alone as sufficient criteria to upgrade the next node.

## 15. Rollback Matrix

| Current State | Binary Rollback | Feature/Protocol Downgrade | Course of Action |
|---|---|---|---|
| No binaries replaced | Not needed | Not needed | Cancel change |
| Some nodes upgraded, old feature level | Possible if release supports and data/metadata compatible | Unchanged | Roll back nodes per tested procedure |
| All nodes upgraded, old feature level | Possible if supported path permits | Not needed | Binary rollback feasible in this window |
| Feature level upgraded | Must not assume | Only if release documents downgrade and feature state permits | Test downgrade in lab; if unsupported, forward-fix |
| New feature used / new metadata written | May be blocked | May be unsupported | Forward-fix or restore from compatible backup |
| ZooKeeper-to-KRaft migration finalized | Cannot assume return to old mode | Not simply applicable | KRaft recovery/DR per release |
| Retention/compaction deleted records | Binary rollback does not restore | Does not restore | Restore archive/backup or replay source |
| Partition count increased | Binary rollback does not reduce count | Unrelated | Create new topic and migrate if mandatory |
| New schema produced | Broker rollback does not alter payloads | Unrelated | Roll forward consumers or migrate/rewrite data |

This matrix is a decision framework, not a guarantee for every version pair. The release-specific downgrade matrix always takes precedence.

## 16. When to Roll Back vs. When to Forward-Fix?

### Rollback Is Appropriate When

- Errors appear immediately after binary upgrade.
- The release guide confirms binary rollback is supported.
- Feature/protocol levels have not exceeded old binary limits.
- Metadata and record formats remain compatible.
- A rehearsed procedure and clear health gates exist.

### Forward-Fix Is Appropriate When

- A new feature level is activated with no downgrade path.
- Metadata/logs were written in a format unsupported by old binaries.
- ZooKeeper-to-KRaft migration passed finalization.
- Applications emitted schemas/payloads incompatible with old code.
- Rollback would break quorum or risk metadata corruption.

A forward-fix may involve a patch release, config correction, swapping connector plugins, or fixing a client. If data was lost or corrupted, software forward-fixes alone are insufficient; data recovery is required.

## 17. Rolling Back Broker Binaries One Node at a Time

Execute only when permitted by the release guide and feature levels/data formats remain compatible.

General procedure:

1. Halt the rollout and record broker/controller state.
2. Identify which nodes were upgraded and which were not.
3. Verify cluster feature/protocol levels remain compatible with the old version.
4. Verify log/metadata formats have not exceeded limits.
5. Choose a canary node to roll back per package/container procedure.
6. Restart the node and check registration, partition leadership, ISR, and quorum.
7. Roll back the next node only after the previous node is healthy.
8. Verify producers/consumers, Connect/Streams, and metrics.
9. Record binary, config, and feature state post-rollback.

Never delete log directories, metadata directories, or reformat volumes during rollback. Never copy data directories from another broker to replace a failing node.

## 18. Rolling Back Clients and Applications

Client libraries can be upgraded independently of brokers. When rolling back producers/consumers:

- Verify client protocol/API compatibility with current brokers.
- Check whether producers emitted new compression or record formats.
- Check serializer/schema versions.
- Check whether consumers can read records written by the new version.
- Check offset commit and group protocol behavior.
- Check transaction/idempotence semantics.

For Kafka Streams:

- Check `application.id` and state directories.
- Check state store/changelog compatibility.
- Determine whether standby restoration, state rebuild, or changing `application.id` is needed.
- Never delete changelog topics just to get the old app to start.

For Kafka Connect:

- Preserve connector configs and source offsets.
- Verify plugin versions and converter compatibility.
- Never reset source offsets as a default rollback tactic.
- Check sink idempotence to avoid duplicates when tasks restart.

## 19. Schema Compatibility and Expand-Contract

Application rollbacks frequently fail because the new producer already wrote payloads the old consumer cannot parse. Use an expand-contract strategy:

1. Expand the schema in a backward/forward compatible direction per policy.
2. Upgrade consumers to read both old and new formats.
3. Upgrade producers to write the new field/format.
4. Wait out retention for old data and confirm all consumers are upgraded.
5. Only then remove the old field/format.

Schema Registry compatibility modes must be chosen according to deployment order and serializer types. Backward compatibility, forward compatibility, and full compatibility carry different semantics; never enable a mode simply because its name sounds safe.

If a new producer has already written data unreadable by old consumers, you may have to forward-fix consumers or run a controlled migration/rewrite. Reverting schema registration does not modify records already written in Kafka.

## 20. Partition Counts and Changes That Cannot Be Undone In-Place

Increasing a topic's partition count can alter key-to-partition mapping. Kafka does not support reducing partition counts in-place because logs and assignments are already created for those partitions.

With the default `hash(key)`-based partitioner, increasing partition count can route the same key to a different partition for new records. Older records remain in the old partition, splitting aggregate ordering across two partitions. If a topic requires per-key ordering, treat partition expansion as a semantic change and plan a migration rather than treating it as pure capacity scaling.

If reduction is needed:

1. Create a new topic with the target partition count.
2. Define key/partition mapping and ordering requirements.
3. Replicate or consume-transform-produce data to the new topic.
4. Pause or run controlled dual-writes to execute cutover.
5. Translate consumer offsets using dedicated mapping; never copy numeric offsets directly.
6. Point producers/consumers to the new topic.
7. Verify record counts, event IDs, ordering, and lag.
8. Delete the old topic only after owner sign-off.

Creating a new topic is a migration, not an automatic rollback. Capacity for dual data is required during cutover.

## 21. Retention, Compaction, and Delete Are Data Changes

Lowering retention can expire and delete segments. Enabling compaction can purge older versions by key. Deleting a topic removes the topic's logs. Once data is deleted, reverting configs to old values does not bring back records.

Before changing:

- Identify retention/legal holds.
- Estimate segment volume eligible for deletion.
- Verify whether compacted topics require full event history.
- Export/archive data if needed.
- Test in staging with representative data.
- Monitor log start offset and segment deletion.

Never use retention or compaction to roll back an application migration. If recovery is needed, pull data from backups/archives or the source of truth.

## 22. Metadata and Storage Formats: Do Not Modify the Filesystem Manually

Kafka maintains log segments, indexes, checkpoints, metadata logs, and snapshots in internal structures. These files depend on version, configuration, and broker identity.

Do not:

- Delete metadata logs or snapshots to force a broker to start.
- Copy metadata directories across controllers outside official procedures.
- Mix log directories from different brokers.
- Run formatters against volumes containing data.
- Edit cluster ID or node ID to work around upgrade errors.
- Run new and old binaries concurrently outside the supported matrix.

If a broker fails to start after an upgrade, leave data untouched and collect startup logs, config diffs, feature state, and quorum status. Follow release-specific recovery procedures; improper filesystem edits can turn a recoverable error into data loss.

## 23. Config Drift and Changed Defaults Across Versions

An omitted configuration property may adopt a different default after an upgrade. Therefore, config rollback is not simply copying an old file; you must understand effective values and dynamic overrides.

Record:

- `server.properties` or container configs.
- Dynamic broker configs at cluster-default and per-broker scopes.
- Topic-level overrides.
- Listener/SASL/TLS/principal mappings.
- Quotas and ACLs.
- JVM flags, GC, heap, and environment variables.
- Log directories, racks, node IDs, and controller roles.
- Connector/Streams application configs.

After upgrading, compare effective configs against baseline. Do not blindly reapply an entire legacy config file if properties were deprecated, removed, or changed semantics.

## 24. Example Pre- and Post-Upgrade Checks

### Check Broker APIs and Versions

~~~bash
kafka-broker-api-versions.sh \
  --bootstrap-server kafka-1:9092
~~~

This checks broker endpoints and advertised API versions; it does not replace inventory/package verification.

### Check Topic/Replica Health

~~~bash
kafka-topics.sh \
  --bootstrap-server kafka-1:9092 \
  --describe
~~~

### Check Consumer Lag

~~~bash
kafka-consumer-groups.sh \
  --bootstrap-server kafka-1:9092 \
  --describe \
  --all-groups
~~~

### Check KRaft Quorum and Feature Levels

~~~bash
kafka-metadata-quorum.sh \
  --bootstrap-server kafka-1:9092 \
  describe \
  --status

kafka-features.sh \
  --bootstrap-server kafka-1:9092 \
  describe
~~~

These commands follow modern Kafka CLI conventions; options and capabilities may vary across releases/distributions. Check `--help` on your exact binary.

### Check Dynamic Broker Configs

~~~bash
kafka-configs.sh \
  --bootstrap-server kafka-1:9092 \
  --entity-type brokers \
  --entity-default \
  --describe \
  --all
~~~

Save output before and after upgrades to detect config drift.

## 25. Post-Upgrade Validation

Do not close a change immediately after all broker processes run the new version. Verify:

- Every broker/controller runs the expected binary version and node role.
- KRaft quorum has a leader, voter majority, and stable metadata lag.
- Feature levels match the plan; none upgraded unexpectedly.
- Offline partitions equal 0.
- URPs equal 0 or have returned to an accepted baseline.
- ISR is stable.
- Producer success rate, retries, and p99 latency meet SLOs.
- Consumer lag, rebalances, and commit errors are stable.
- Connect connectors/tasks and source offsets are healthy.
- Streams state stores/changelogs restore successfully.
- Schema Registry and serializers/deserializers function.
- Authentication, ACLs, quotas, and principal mapping are accurate.
- JMX/Prometheus dashboards and alerts remain active.
- Backup/DR replication remains healthy.

Monitor across at least one peak workload cycle or an SLO-representative window. A few error-free minutes do not prove upgrade stability.

## 26. Rollback Decision Record

Every production upgrade should have a pre-filled decision table beforehand:

| Question | Value to Record |
|---|---|
| Source/target release | Exact versions |
| Supported path | Release guide and intermediate steps |
| Current/target feature level | Metadata/protocol features |
| Binary rollback supported? | Yes/no and conditions |
| Feature downgrade supported? | Yes/no and conditions |
| Non-reversible step | Which step closes the rollback window |
| Backup/restore | Location, owner, latest restore test |
| Stop conditions | URP, quorum, latency, lag, errors |
| Rollback owner | Decision maker and executor |
| Forward-fix owner | Handler if downgrade is unsupported |
| RPO/RTO | Acceptable data loss/recovery time |
| Approval | Approver for feature activation/finalization |

Never wait until an incident occurs to search release notes or identify who holds decision authority.

## 27. Hands-On Lab Exercise

Create a Kafka lab environment with a broker/controller topology similar to production:

1. Record broker versions, client versions, `metadata.version`, and quorum status.
2. Export topic configs, ACLs, quotas, consumer offsets, and application configs.
3. Run a producer/consumer workload and capture baseline.
4. Upgrade binaries via rolling procedure while keeping old feature levels.
5. After each node, verify quorum, ISR, URPs, and latency.
6. Verify client/Connect/Streams compatibility.
7. Practice binary rollback within the release-supported window.
8. Upgrade the metadata feature level in the lab per the release guide.
9. Verify whether downgrade is supported for that level; never assume command success implies data compatibility.
10. Practice application rollback with old/new schemas.
11. Create a new topic to simulate migration when partition counts cannot decrease.
12. Practice restoring from backup/archive in an isolated cluster.
13. Record timings, errors, and stop/rollback conditions.

Never test metadata level downgrades, data directory reformatting, or ZooKeeper/KRaft migration in production just to learn the procedure.

## 28. Production Checklist

### Pre-Upgrade

- Identify supported upgrade path and intermediate versions.
- Read release notes, deprecations, and downgrade matrix.
- Inventory binaries, clients, Java, Connect, Streams, Schema Registry, and plugins.
- Record `metadata.version`/IBP, KRaft quorum, and controller layout.
- Export configs, ACLs, quotas, topic metadata, and critical offsets.
- Test backup/restore or DR recovery.
- Verify offline partitions equal 0 and ISR is stable.
- Check disk, CPU, network, heap, GC, and consumer lag.
- Rehearse canary/staging.
- Record stop conditions, rollback owner, and forward-fix owner.

### During Upgrade

- Follow the exact release controller/broker sequence.
- Upgrade one node at a time and wait for health recovery.
- Maintain KRaft quorum majority.
- Keep feature/protocol levels compatible during the rolling phase.
- Monitor producers/consumers/Connect/Streams.
- Halt rollout immediately if any stop condition occurs.
- Do not activate new features before binary rollout completes and is approved.

### Post-Upgrade

- Verify all nodes and feature levels.
- Check partitions/ISR, quorum, lag, and error rates.
- Check schemas, connectors, Streams state, and security.
- Check metrics, alerts, and backup/DR.
- Monitor peak workload.
- Record timestamp when rollback window closed.
- Update runbooks and inventories.

## 29. Common Misconceptions

- **Binary rollback is enough:** protocols, metadata, record formats, and application data may have changed.
- **New binaries are always backward compatible with old binaries:** only the release support matrix determines this.
- **`metadata.version` equals broker version:** it is a cluster feature level, not the release name.
- **Any feature level can be downgraded:** some features disallow downgrade or impose strict conditions.
- **ZooKeeper snapshots serve as KRaft rollback:** after migration/finalization, recovery must follow KRaft-aware procedures.
- **Broker started means upgrade succeeded:** you must check quorum, ISR, traffic, clients, and applications.
- **Reverting retention restores records:** already deleted segments do not reappear.
- **Disabling compaction restores history:** compacted old records are not recovered automatically.
- **Partition count can be reduced via config:** requires creating a new topic and migrating.
- **Schema rollback just reverts registry:** already produced records retain the new version's payload/schema.
- **MirrorMaker is a backup:** replication propagates logical deletions and corruption as well.
- **You can edit the metadata directory to restart brokers:** wrong filesystem operations can destroy metadata or logs.
- **Rollback and restore are the same thing:** rollback switches versions; restore recovers data/metadata state.

A safe upgrade plan must pre-determine binary, protocol/feature, and data compatibility. Holding old feature levels during the rolling phase creates a verification window, though it does not guarantee every release permits rollback. Once feature levels, metadata formats, KRaft migration, partition layouts, or data pass a point of no return, forward-fixing or restoring from a compatible backup is required. Close the change only after quorum, ISR, clients, Connect/Streams, schemas, security, and real workloads all satisfy guardrails.
