# Reading Release Notes and Building a Broker, Client, Connect, and Streams Matrix

Upgrading Kafka changes multiple components simultaneously: brokers, Java clients, Spring Kafka, Kafka Connect, connector plugins, Kafka Streams, serializers, and related dependencies. A cluster can start successfully after replacing binaries while applications still fail due to protocol/feature levels, removed configurations, changed defaults, incompatible state stores, or plugins that do not yet support the new runtime.

A safe process begins by reading the release notes and upgrade guides of **every version along the upgrade path**, then recording compatibility requirements in a matrix. This matrix helps determine which components are upgraded first, which components must maintain temporary compatibility, how to test, and the point at which a simple rollback is no longer possible.

## 1. Identify Scope and Current Versions

Before reading release notes, build an accurate inventory. Do not just write a single line saying "Kafka is running version K"; you need to know which version each component group is using.

| Component | Information to Collect |
|---|---|
| Broker | Kafka distribution/version, broker count, node IDs, listeners, security protocol, config overrides |
| Metadata/control plane | KRaft or ZooKeeper, controller quorum, current metadata feature level |
| Java client | `kafka-clients` version packaged in each service |
| Spring Kafka | Spring Boot, Spring Kafka, Spring Framework, and dependency management/BOM |
| Kafka Connect | Worker runtime, converters, SMTs, source/sink connectors, and plugin dependencies |
| Kafka Streams | `kafka-streams` version, `application.id`, state stores, Serdes, topology, and EOS setting |
| Schema/data | Avro/Protobuf/JSON Schema, Schema Registry compatibility mode, and schema evolution policy |
| Runtime | Java runtime, container base image, OS, TLS provider, and authentication libraries |

Record the actual running versions, not just the versions declared in build files. Transitive dependencies, stale images, or separately packaged plugins can cause the runtime to differ from expectations.

### Create an Operational Baseline

Save before upgrading:

- Broker/API versions and status of each node.
- Topics, partitions, replication factors, `min.insync.replicas`, and critical topic configs.
- Leader/ISR, under-replicated/offline partitions, and active reassignments.
- Consumer group offsets, lag, rebalance frequency, and processing rate.
- Connect connector/task status and source offsets.
- Streams application state, task count, changelog/repartition topics, and restore duration.
- Producer/consumer error rate, latency, throughput, heap/GC, disk, and network.

A baseline enables post-upgrade comparison. Without knowing the pre-change state, it is difficult to tell whether an issue is new or pre-existing.

## 2. Read Release Notes Version by Version

Do not read only the target version's release notes. Read the upgrade guides and release notes for every version on the path from current to target, including relevant patch/minor/major releases. A change may be introduced in an earlier release, deprecated in the next, and removed in the target release.

For each version, look for these content categories:

| Category | Questions to Answer |
|---|---|
| Breaking changes | Which APIs, protocols, configs, formats, or behaviors are no longer compatible? |
| Deprecations/removals | Which properties, CLI options, classes, or features are scheduled for removal or already removed? |
| Default changes | Which default values changed and how do they affect current workloads? |
| Upgrade path | Are there mandatory intermediate steps or versions that cannot be skipped? |
| Broker/client protocol | Can new brokers communicate with old clients/brokers during the rolling phase? |
| Metadata/features | Is there a new metadata version/feature level that requires separate activation? |
| Security | Have TLS, SASL, ACL, cipher, certificate, or authentication behaviors changed? |
| Performance | Have batch, compression, fetch, thread, memory, or GC behaviors changed? |
| Connect/Streams | Have connector APIs, task behaviors, state stores, Serdes, or EOS changed? |
| Operations | Have CLI, metrics, JMX, logging, startup/shutdown, or recovery behaviors changed? |

### How to Read a Release Note Systematically

1. Read the upgrade guide first to understand supported upgrade paths.
2. Read release notes in version order from oldest to newest.
3. Search for keywords such as `upgrade`, `compatibility`, `deprecated`, `removed`, `default`, `protocol`, `metadata`, `KIP`, `Connect`, and `Streams`.
4. Record each relevant change in a change ledger.
5. Map each change to the component using it.
6. Determine the action: update config, upgrade dependency, migrate data/state, change code, or verify only.
7. Save documentation links and applicable versions so reviewers can double-check.

Do not assume a new feature is automatically enabled when upgrading binaries. Many changes require enabling a feature level, updating configs, or explicitly changing the application.

## 3. Classify Impact and Risk Level

Each change in the release notes should be classified by impact:

| Level | Meaning | How to Handle |
|---|---|---|
| Informational | No impact on current config/code | Note and proceed |
| Configuration | Property renamed, default changed, or deprecated | Compare effective config and test new value |
| Runtime behavior | Changes to retry, timeout, rebalance, batching, or ordering | Integration/load test |
| API/dependency | API changed, library/plugin needs upgrade | Compile, compatibility test, and packaging test |
| Data/state | Metadata, state store, schema, or internal format changed | Backup, migration test, and confirm downgrade boundary |
| Security | TLS/SASL/ACL/certificate behavior changed | Security test and permission check |
| Operational | CLI, metrics, startup, recovery, or rolling procedure changed | Rehearse runbook and observability |

Assign high priority to changes that can cause data loss, protocol incompatibility, unrecoverable state, or unsupported rollback.

## 4. Compatibility Matrix Template

The matrix should connect current version, target version, dependencies, compatibility conditions, testing, and rollout. Do not write a generic "Kafka compatible" without specifying which broker/client/runtime versions are compatible.

| Component | Current | Target | Conditions to Verify | Mandatory Tests | Rollout |
|---|---|---|---|---|---|
| Broker | K | K+1 | Supported upgrade path, mixed-version window, protocol/metadata feature level | Produce/consume, replication, failover | Rolling |
| Java client | K-1 | K+1 | Client protocol/API, retry/defaults, Java runtime | Integration and load tests | Per service |
| Spring Kafka | S | S+1 | Spring Boot/Framework BOM and `kafka-clients` transitive version | Listener, transaction, error handler | Per service |
| Connect worker | K | K+1 | Worker compatibility, internal topics, REST/config behavior | Worker rebalance and task restart | Rolling workers |
| Connector plugin | P | P+1 | Connect API, converters, SMTs, and classpath dependencies | Source/sink end-to-end | Per connector |
| Kafka Streams | K | K+1 | Upgrade compatibility, state stores, Serdes, EOS, and topology | Restore, rebalance, state correctness | Per upgrade guide |

K, K+1, S, and P are illustrative placeholders only and do not represent compatibility guarantees between specific versions.

### Additional Columns to Include in the Change Ledger

| Column | Content |
|---|---|
| Release/source | Version and release note/upgrade guide section |
| Component owner | Responsible team |
| Change | Brief description of the change |
| Current usage | Config/API currently in use |
| Required action | Config change, code change, dependency change, data change, or none required |
| Validation evidence | Test, dashboard, or log proving verification |
| Rollback note | Last condition under which downgrade is still possible |
| Decision | Accepted, deferred, blocked, or not applicable |

## 5. Rolling Upgrade for Kafka Brokers

A rolling upgrade replaces binaries one broker at a time while the cluster continues serving traffic. This reduces downtime, but is only safe when versions and protocols during the mixed-version window are supported by Kafka.

### Prerequisites Before Starting

- Official upgrade path confirmed from current version to target version.
- No offline partitions or prolonged under-replicated partitions.
- Stable ISR, and replication factor/`min.insync.replicas` meet durability objectives.
- No active reassignment, preferred leader election, or other ongoing migration.
- Sufficient disk/network/CPU headroom to tolerate a broker restart.
- Producer/consumer retries and timeouts sufficient to handle brief leader movement.
- Backups of configs, ACLs, topic configs, secrets, and metadata/cluster identity per organizational procedure.
- Restore/rollback tested in staging.

Do not start a rolling upgrade when the cluster is degraded. If another broker fails while the first broker restarts, available replicas may drop below the safety threshold.

### General Sequence

1. Confirm the entire cluster is healthy and save the baseline.
2. Select a broker according to the rollout plan.
3. Move leaders off that broker if needed and wait for ISR to stabilize.
4. Stop the broker via graceful shutdown.
5. Install the new binary/runtime and apply reviewed configs.
6. Start the broker; check registration, logs, listeners, and metadata catch-up.
7. Confirm the broker rejoins ISR, there are no offline partitions, and latency returns to normal.
8. Proceed to the next broker only after the current broker's health gate PASSES.
9. Repeat for remaining brokers, following controller/broker ordering per the architecture and upgrade guide.
10. After the entire cluster has upgraded binaries, check for mixed-version residue, metrics, consumer groups, and replication.

For KRaft with dedicated controller nodes, the controller quorum has its own rolling procedure. For combined broker/controller nodes, restart ordering and limits depend on topology. Do not apply a single generic restart order to all deployments.

## 6. Inter-Broker Protocol and Metadata Version

Upgrading binaries and enabling new protocol/metadata features are two separate decisions.

In older Kafka releases, `inter.broker.protocol.version` (IBP) was used to control protocol compatibility during rolling upgrades. With KRaft, the metadata feature level, typically represented by `metadata.version`, controls the metadata format/features the cluster uses. Mechanisms and control properties have evolved across Kafka generations; some versions no longer use the same legacy configuration approach.

Operational rules:

- Read the upgrade guide for the exact version to identify the applicable compatibility mechanism.
- Keep protocol/metadata features at the legacy compatible level during the rolling phase if required by documentation.
- Do not set IBP or `metadata.version` by guessing from the binary version number.
- Upgrade the feature level only after all brokers/controllers are on the required version and compatibility conditions are verified.
- Record the before/after feature levels and clearly identify when rollback is no longer possible.

Upgrading the metadata feature level can change the metadata format and prevent older binaries from reading metadata or restarting the cluster. This is typically a critical rollback boundary. Do not run the finalization step simply because all brokers are running the new binary; check compatibility and obtain separate approval.

## 7. KRaft and ZooKeeper Are Different Upgrade Contexts

If the current cluster uses ZooKeeper, determine whether the target Kafka still supports ZooKeeper or requires migrating to KRaft. Switching metadata mode from ZooKeeper to KRaft is a separate migration with its own procedure, prerequisites, and checks; it should not be bundled into a routine binary upgrade without a supported plan.

For KRaft, explicitly record:

- Current cluster ID and node IDs.
- Broker/controller role of each node.
- Controller quorum membership and availability.
- Metadata feature level.
- Metadata log/snapshot health.
- Storage configuration dedicated to the metadata log.

Do not generate a new cluster ID when simply upgrading an existing cluster. Do not delete the metadata log or reinitialize the controller quorum to fix an upgrade error without an official recovery procedure.

If migrating from ZooKeeper to KRaft is required:

1. Identify the version supporting the migration path.
2. Read the dedicated migration guide and prerequisites for brokers, controllers, configs, and metadata.
3. Rehearse on a staging replica with a topology close to production.
4. Plan quorum, rollback, and backup strictly according to the guide.
5. Execute as a separate change with checkpoints and approvals.

## 8. Building a Compatibility Matrix for Java Clients

The Kafka Java client can be upgraded independently of brokers within the supported protocol/API range, but do not assume every new client feature works with older brokers. A newer client may fall back for certain operations or reject features that require newer broker capabilities.

For each service, record:

- Actual `kafka-clients` version.
- Java runtime and build tool.
- Producer/consumer/`AdminClient` APIs in use.
- Serializer/deserializer and Schema Registry client.
- Security mechanism, TLS provider, and truststore.
- Consumer group protocol/partition assignor.
- Producer idempotence, transactions, retries, and max in-flight requests.
- Timeouts, fetch/batch sizes, and compression.

### Verify Client Behavior

Compiling successfully is not enough. Verify:

- Producers send records with acks, idempotence, retries, and transactions as before.
- Consumers join/rebalance, commit offsets, and handle revoke/assign callbacks.
- Deserializers handle old/new schemas and boundary payloads.
- `AdminClient` successfully calls all APIs in use.
- TLS/SASL authentication and ACLs remain valid.
- Clients do not excessively shift throughput/latency due to changed defaults.

Read release notes for the Kafka client artifact as well as the surrounding framework. If using Spring Boot dependency management, inspect the dependency tree to verify the final packaged `kafka-clients` version.

## 9. Spring Kafka and Spring Boot

Spring Kafka is an integration layer built on top of the Kafka Java client. Upgrading Spring Kafka can introduce changes in listener containers, error handlers, transaction managers, retry topics, observation/metrics, and dependency versions.

A compatibility matrix for Spring applications should cover:

| Component | Checks |
|---|---|
| Spring Boot | Which Spring Framework and Spring Kafka versions Boot supports |
| Spring Framework | API/runtime baseline and Jakarta namespace if applicable |
| Spring Kafka | Kafka client version, listener/container API, error handling |
| `kafka-clients` | Protocol compatibility and producer/consumer behavior |
| Serializer | JSON/Avro/Protobuf and schema evolution |
| Security | SASL/TLS, certificates, JAAS, and ACLs |

Test at minimum:

- `@KafkaListener` concurrency and lifecycle.
- Manual/automatic ack, batch listeners, and offset commits.
- Retry, DLT, recoverer, and backoff.
- Transactional producer and transaction synchronization if used.
- Error handlers, deserialization exceptions, and poison records.
- Observation, Micrometer metrics, and tracing.

Do not upgrade Spring Boot, Spring Kafka, and Kafka brokers simultaneously in a single step where root causes cannot be isolated. If concurrent upgrades are necessary, break them into independently testable and rollbackable checkpoints.

## 10. Upgrading Kafka Connect and Connector Plugins

The Kafka Connect worker runtime, connector plugins, and converters have separate lifecycles:

- **Worker runtime:** the Kafka Connect framework and Kafka client bundled with the distribution.
- **Connector plugin:** source/sink connectors provided by vendors or built internally.
- **Converter:** JSON, ByteArray, Avro, Protobuf, or custom converters.
- **SMT:** transform classes and dependencies.
- **ConfigProvider:** mechanism for fetching secrets/configs from external systems.

### Pre-Upgrade Checks

1. Identify the Connect worker version and plugin versions running on each worker.
2. Verify connectors support the target Connect API/runtime.
3. Check dependency JARs, classloader isolation, and library conflicts.
4. Check converters/SMTs/config providers and the Schema Registry client.
5. Save connector configs, statuses, and source offsets per backup procedures.
6. Determine whether connectors can restart/rebalance without causing duplicates or missed records.

### Rolling Upgrade of Workers

For a distributed Connect cluster, upgrade workers node by node if the version compatibility window permits:

1. Confirm the worker group and all connectors/tasks are `RUNNING`.
2. Stop one worker gracefully.
3. Upgrade the runtime and compatible plugin bundle.
4. Restart the worker; confirm cluster join and REST status.
5. Check task assignment, source/sink throughput, errors, and offsets.
6. Upgrade the next worker only after tasks have stabilized.

During the rolling period, tasks may move between workers and connectors may restart. Some plugins require all workers to have the exact same plugin version; if classpaths are inconsistent, a task might run on one worker but enter `FAILED` when moved to another. Keep plugin bundles uniform before expanding the rollout.

Do not delete or recreate Connect config/offset/status topics to fix an upgrade issue. These topics hold critical runtime state; changes to partitions/replication/cleanup policies must follow Connect guidelines.

## 11. Upgrading Kafka Streams and State Compatibility

A Kafka Streams application is a Java application embedding the Kafka client and managing state stores. Upgrading requires considering both binaries and state data:

- `application.id` and consumer group identity.
- Internal repartition topics and changelog topics.
- State store schemas, Serdes, and RocksDB/native dependencies.
- Topology changes and processor behavior.
- Exactly-once processing settings.
- Standby replicas, restoration, and local state directories.
- Partition counts and task assignment.

### Upgrade Compatibility

Kafka Streams provides mechanisms supporting rolling upgrades across certain versions, including the `upgrade.from` configuration in supported releases. Valid values, conditions, and procedures depend strictly on the versions being upgraded; do not copy a value from an example for another release.

Before a rolling upgrade:

1. Read the Kafka Streams upgrade guide for the exact version path.
2. Verify version compatibility and required upgrade configurations.
3. Confirm state stores/changelogs can be read by the new binary.
4. Verify Serdes are compatible with older records in changelog/repartition topics.
5. Measure state restore duration and required network/disk capacity.
6. Check whether topology optimization and EOS behavior have changed.

If rolling compatibility is not documented as supported, use a controlled stop-the-world procedure: stop all old instances, confirm no active tasks remain, deploy the new binary as planned, then restart and monitor restoration. Do not let two incompatible versions process the same `application.id` concurrently.

### State Stores and Serdes

A new binary may start up and still fail during restoration if a Serde changes format or code cannot read legacy changelog records. When changing schemas:

- Maintain backward/forward compatibility matching actual restoration directions.
- Test old state data, tombstones, and null handling.
- Test full restoration from the changelog, not just new records.
- Ensure changelog retention meets recovery objectives.
- Do not delete internal topics to force Streams to recreate state unless state loss is explicitly accepted.

Changing `application.id` is not a normal version upgrade approach. It creates a different identity/group/internal topic namespace and can cause the application to reprocess data according to the reset policy.

## 12. Example Matrix for an Upgrade

Suppose an organization upgrades from release K to K+1. This is a structural example; actual compatibility values must be filled in from the official upgrade guide for the exact releases.

| Component | Current State | Target State | Gate Before Rollout |
|---|---|---|---|
| Broker | K, KRaft | K+1, KRaft | Mixed-version support, controller ordering, metadata feature level |
| Java services | Client K-1 | Client K+1 | Broker protocol, Java runtime, retry/defaults, security |
| Spring services | Boot S / Spring Kafka T | Boot S+1 / Spring Kafka T+1 | BOM, transitive client, listener/transaction tests |
| Connect workers | Runtime K | Runtime K+1 | Worker compatibility, internal topics, plugin parity |
| Source/sink plugins | Plugin P | Plugin P+1 | Connect API, converters, SMTs, source offsets |
| Streams apps | Streams K | Streams K+1 | Upgrade guide, state/Serde compatibility, restore |

### Sample Change Ledger

| Release Note | Component | Impact | Action | Evidence |
|---|---|---|---|---|
| Default producer config changed | Java producer | May alter batching/latency | Compare effective config, benchmark | Producer load test |
| Deprecated broker property removed | Broker | Broker rejects legacy config | Replace property before rollout | Startup/config validation |
| Connect plugin API change | Connect | Old plugin may fail to load | Upgrade plugin and test classpath | Connector task `RUNNING` |
| Streams state compatibility note | Streams | May require `upgrade.from` or stop/restart | Rehearse restore | State correctness test |

Every row should link to the specific release note, owner, and decision. Avoid vague notes like "read release notes" without specifying which changes affect the system.

## 13. Overall Upgrade Sequence

A commonly used sequence, to be adjusted per the upgrade guide:

1. **Inventory and baseline:** record versions, configs, metrics, topics/groups, and state.
2. **Read release notes:** complete the change ledger and compatibility matrix.
3. **Staging:** upgrade the entire stack in a production-like environment and test rollback.
4. **Broker binaries:** rolling upgrade in the supported order, keeping compatibility levels if required by documentation.
5. **Broker validation:** verify ISR, controller, protocol, latency, disk, and client traffic.
6. **Connect workers/plugins:** upgrade runtime/plugins within the compatibility window; verify tasks/offsets.
7. **Java clients/Spring services:** upgrade dependencies per service; test producer/consumer/API.
8. **Streams applications:** upgrade according to state compatibility and rolling/stop-restart procedures.
9. **Finalize feature level:** upgrade metadata/protocol features only when prerequisites and rollback gates are met.
10. **Enable new features:** turn on new features per workload rather than all at once merely because binaries support them.
11. **Baseline comparison:** confirm SLOs and business correctness have not degraded.

The order among Connect/Streams/clients may vary depending on release-specific requirements. What matters is that every stage has a compatibility gate and a clear rollback status.

## 14. Pre-Production Testing

Staging should match production in Kafka mode (KRaft/ZooKeeper), security, replication factor, plugins, and workload profile.

### Broker Tests

- Produce/consume with production-like acks and replication.
- Broker restart and leader election.
- Follower catch-up, ISR shrink/expand, and broker failure.
- Controller rolling restart if using a dedicated quorum.
- Topic creation/config alteration and `AdminClient` APIs.
- TLS/SASL/ACL and certificate rotation if changed.

### Client/Spring Tests

- Producer retries, idempotence, transactions, and timeouts.
- Consumer rebalance, commit, pause/resume, and shutdown.
- Deserialization failures, retry/DLT, and duplicate handling.
- Schema compatibility with old/new records.
- Load tests matching peak traffic and bursts.

### Connect Tests

- Worker restart/rebalance.
- Connector/task restart and task migration between workers.
- Source offset resume and sink delivery semantics.
- Converter/SMT/plugin classpath.
- REST API and secret/config providers.

### Streams Tests

- State restoration from changelog.
- Repartitioning and task migration.
- Serdes for old state and new records.
- EOS/transaction behavior.
- Rolling upgrade if supported; otherwise, stop/restart drill.

## 15. Rollout Gates and Post-Step Observation

Set measurable gates instead of deciding based on "service is up":

| Gate | Suggested Criteria |
|---|---|
| Broker health | No offline partitions; ISR stable per policy |
| Produce/consume | Error rate and p95/p99 latency within threshold |
| Replication | No prolonged under-replicated partitions |
| Consumer | Lag/record age and rebalance duration do not spike abnormally |
| Connect | All required connectors/tasks `RUNNING`; source offsets advancing |
| Streams | Tasks `RUNNING`, restore complete, state correctness passes |
| Security | Authentication/authorization and TLS handshakes succeed |
| Business | No event loss/duplication beyond accepted semantics; end-to-end SLO met |

Monitor long enough to observe the system's peak/batch cycles. A few minutes of smoke testing is not sufficient to prove stable throughput or retention behavior.

## 16. Rollback and the Point of No Return

Rollback is not just reinstalling old binaries. Downgrade capability depends on:

- Whether broker protocol/metadata feature levels have been upgraded.
- Whether cluster metadata or log formats have changed.
- Whether connector configs/source offsets were written by the new version in a different format.
- Whether Streams state stores/changelogs are compatible with old binaries.
- Whether applications have written new records/schemas that old consumers cannot read.
- Whether irreversible security/config/API changes were made.

Before upgrading:

1. Explicitly document the last version to which downgrade is possible.
2. Explicitly document which action removes downgrade capability (for example, finalizing metadata feature level or writing state/data in a new format).
3. Prepare old images/binaries/configs and dependency artifacts.
4. Have a backup/restore plan and test it in practice.
5. Define rollout abort criteria.

Once past the rollback boundary, options may include forward-fix, restoring cluster/data from backup, or standing up a new cluster and replicating/recovering data. Never promise binary rollback if the upgrade guide does not support it.

### Decision Examples

| Scenario | Action |
|---|---|
| A new broker fails to start, feature level unchanged | Stop rollout, restore broker via supported downgrade path |
| New client increases retries/latency | Roll back service/client artifact; keep brokers if protocol is compatible |
| New Connect plugin `FAILED` | Restore compatible plugin/runtime; verify source offsets before resuming |
| Streams restore fails due to Serde | Stop rollout, preserve state/changelog, fix compatibility; do not delete state |
| Metadata feature finalized and old binary unsupported | Do not downgrade arbitrarily; use forward-fix or approved recovery plan |

## 17. Inspection Tools and Operational Commands

Check advertised broker API versions:

~~~bash
bin/kafka-broker-api-versions.sh \
  --bootstrap-server kafka-1.example.com:9092
~~~

Check topics, leaders, replicas, and ISR:

~~~bash
bin/kafka-topics.sh \
  --bootstrap-server kafka-1.example.com:9092 \
  --describe
~~~

Check consumer group lag:

~~~bash
bin/kafka-consumer-groups.sh \
  --bootstrap-server kafka-1.example.com:9092 \
  --describe \
  --all-groups
~~~

Check Connect:

~~~bash
curl -s http://connect-1:8083/connectors
curl -s http://connect-1:8083/connectors/orders-sink/status
~~~

These commands are examples; add appropriate security client configs and scope topics/groups to avoid excessive output. Metadata feature-level management tools vary across Kafka releases; use the exact CLI and upgrade guide for the version rather than running unverified feature-level commands.

### Metrics to Compare

- Broker request latency, request queue, network processor idle, and request handler idle.
- Produce/fetch rate, errors, retries, and throttling.
- Under-replicated/offline partitions, ISR shrink/expand.
- Consumer lag, record age, rebalances, and commit latency.
- Connect worker/connector/task state, source offset progress, and sink errors.
- Streams process latency, task state, restore rate, and RocksDB/state metrics.
- Heap, GC pause, CPU, disk latency/free space, and network throughput.
- Business success rate, duplicate/missing events, and end-to-end latency.

Compare identical time windows, workloads, and aggregations. Do not conclude performance improved just because CPU dropped if throughput or business completion also dropped.

## 18. Common Upgrade Pitfalls

- **Reading only target release notes:** missing changes introduced in intermediate versions.
- **Upgrading everything at once:** difficult to tell whether brokers, clients, plugins, or state stores caused a failure.
- **Confusing binary version with feature level:** enabling new metadata/protocol levels too early and losing rollback capability.
- **Assuming new clients are always compatible:** new features may require new broker capabilities.
- **Not checking transitive dependencies:** Spring Boot or plugins may pull in a different `kafka-clients` version than expected.
- **Inconsistent plugins across Connect workers:** tasks restart on another worker and fail due to missing classes.
- **Not testing Streams restore:** the application starts but fails to read legacy state/changelogs.
- **Changing `application.id` to bypass upgrade errors:** creates a new group/internal topics and may replay all data.
- **Deleting internal topics:** loses offsets/configs/state needed for recovery.
- **Rolling back without checking metadata/data formats:** old binaries cannot read state written by the new version.
- **No baseline:** unable to detect increased latency, lag, or duplicates after rollout.

## 19. Production Checklist

- [ ] Complete inventory of brokers, KRaft/ZooKeeper, Java clients, Spring Kafka, Connect, plugins, and Streams.
- [ ] Identify supported version path and read release notes for every traversed version.
- [ ] Record change ledger for breaking changes, deprecations, defaults, security, and feature levels.
- [ ] Complete compatibility matrix with owners, test evidence, and rollback notes.
- [ ] Baseline topics/partitions/ISR, consumer groups, Connect tasks, Streams state, and SLOs.
- [ ] Verify broker mixed-version support and rolling upgrade procedure.
- [ ] Determine IBP/`metadata.version`/feature-level gates accurately per Kafka release.
- [ ] Separate ZooKeeper-to-KRaft migration from binary upgrades unless a supported combined procedure exists.
- [ ] Inspect Java runtime, `kafka-clients`, and Spring dependency trees.
- [ ] Test producer, consumer, `AdminClient`, transactions, retries, and security.
- [ ] Check Connect worker topics, plugin parity, converters/SMTs, and source offsets.
- [ ] Check Streams state stores, Serdes, changelogs, EOS, and upgrade compatibility.
- [ ] Rehearse in staging with load, broker failure, rebalance, and state restore.
- [ ] Roll out component by component with health gates after each step.
- [ ] Document rollback boundary before finalizing feature levels or writing new formats.
- [ ] Compare metrics and business SLOs after upgrade.
- [ ] Update runbooks, version inventory, and approved decisions.

Reading release notes is how you find changes; the compatibility matrix turns those changes into verifiable engineering decisions. Upgrade brokers, clients, Connect, and Streams in separate stages, preserve protocol/metadata compatibility during the rolling window per the upgrade guide, test state and plugins, and only finalize new features once the rollback boundary is understood and accepted.
