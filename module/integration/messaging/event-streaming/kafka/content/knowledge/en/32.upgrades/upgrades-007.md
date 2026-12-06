# Canary Rollouts, Schema Compatibility Checks, and Post-Upgrade Monitoring

A Kafka upgrade is a change that can simultaneously affect brokers, KRaft metadata, producers, consumers, schemas, Kafka Connect, and Kafka Streams. A cluster starting successfully after binary replacement does not mean the system has upgraded safely. Clients may hit protocol errors, consumers may rebalance continuously, new schemas may fail to read old data, connectors may halt tasks, and Streams applications may take a long time restoring state.

Canary rollouts limit blast radius: deploy the change to one broker, one group of clients, or a small fraction of traffic first; observe real behavior; and expand only when health gates pass. Schema compatibility checks verify read/write interoperability across schema versions while old and new producers and consumers coexist. Post-upgrade monitoring confirms the cluster has stabilized and business flows continue processing accurately.

This guide presents a phased Kafka upgrade workflow focusing on canaries, schema compatibility, rolling upgrades, KRaft feature levels, client/connector/Streams compatibility, post-upgrade monitoring, and rollback.

## 1. Scope of an Upgrade

A Kafka system has multiple components with distinct lifecycles and compatibility boundaries:

| Component | Items to Verify |
|---|---|
| Broker | Binary version, listeners, protocols, configs, and log format |
| KRaft | Controller quorum, metadata version/feature levels, snapshots, and voter membership |
| Producer | Client library, serializers, compression, authentication, and retry behavior |
| Consumer | Client library, deserializers, group protocol, offset commits, and rebalances |
| Schema Registry | Schema versions, compatibility modes, subject naming, and schema references |
| Kafka Connect | Worker version, connector plugins, converters, config/offset/status topics |
| Kafka Streams | Client/library version, topology, state stores, changelogs, and processing guarantees |
| Infrastructure | JVM, OS, container images, TLS, SASL, DNS, storage, and monitoring agents |
| Application | Event contracts, database migrations, downstream APIs, and business invariants |

Do not bundle every change into one deployment if you cannot pinpoint which component caused a failure. Separate broker upgrades, schema evolution, and application rollouts into independently observable and controllable changes whenever feasible.

## 2. Distinguish Compatibility Axes Before Choosing Upgrade Order

Compatibility is not a single concept.

**Broker protocol compatibility** determines whether new and old brokers can communicate during a rolling upgrade. Some releases provide a mechanism to hold the inter-broker protocol at an older level while binaries are upgraded.

**Metadata compatibility** determines which metadata formats brokers/controllers can read and update. With KRaft, metadata version or feature level is a separate axis from binary version.

**Client compatibility** determines whether old/new client libraries can connect, authenticate, and call APIs against current brokers.

**Schema compatibility** determines whether writers and readers can exchange records across different schema versions.

**Application compatibility** covers business logic, databases, connectors, stream state, and side effects. A valid schema can still cause failures if field semantics change.

| Compatibility Axis | Question to Answer |
|---|---|
| Broker ↔ broker | Do versions support rolling upgrade in the planned sequence? |
| Broker ↔ controller | Are KRaft roles and metadata feature levels compatible? |
| Client ↔ broker | Does the client version support the broker's protocols, auth, and APIs? |
| Writer ↔ reader | Can old/new consumers read new/old records? |
| Connector ↔ cluster | Do plugin and worker versions support current APIs/configs? |
| State ↔ application | Can state/changelogs be restored by the new binary/topology? |

Before planning, read the upgrade guides and release notes for each source and target version. Never assume you can skip a major/minor release or downgrade binaries after metadata has been upgraded.

## 3. Building an Upgrade Plan and Inventory

An upgrade plan should contain:

- Current version, target version, and supported upgrade path.
- List of brokers, controllers, combined nodes, and each node's role.
- Java/JVM versions, OS, container images, and Kafka client libraries.
- Running producers, consumers, Connect workers, connector plugins, and Streams applications.
- Critical topics, replication factors, `min.insync.replicas`, retention, and cleanup policies.
- Schema subjects, schema types, compatibility modes, and consumers still using old schemas.
- Dynamic broker/topic configs, static config files, ACLs, listeners, and certificates.
- Current KRaft metadata version/feature levels and enabled features.
- RPO/RTO, maintenance window, owners, approvers, and incident channels.
- Canary cohort, metric baseline, health gates, stop conditions, and rollback/forward plans.

Create a version matrix:

| Component | Current | Target | Upgrade Path | Owner |
|---|---|---|---|---|
| Kafka broker | Running version | Target version | Per upgrade guide | Platform |
| KRaft metadata | Current feature level | Planned feature level | After binaries are ready | Platform |
| Java client | Current version | Target version | Check client compatibility | Application |
| Schema | Current subject/version | New schema | Compatibility test | Data owner |
| Connect/plugins | Current worker/plugin | Target worker/plugin | Check plugin matrix | Integration |
| Streams | Current library/topology | Target library/topology | State restore test | Application |

Do not upgrade client libraries, schemas, brokers, and JVMs together unless necessary. Changing one layer at a time speeds up root-cause identification if an incident occurs.

## 4. Pre-Upgrade Baseline

A baseline provides reference metrics to separate pre-existing issues from upgrade-induced regressions.

### 4.1. Cluster Baseline

Record:

- Broker API responses and broker/controller membership.
- Active controller, KRaft voter quorum, and metadata replication lag.
- Offline partitions, under-replicated partitions, and ISR shrink/expand rates.
- Produce/fetch request rates and p95/p99 request latencies.
- Request errors, timeouts, network processor idle, and request handler idle.
- CPU, heap, GC pauses, disk usage, disk latency, and network throughput.
- Authentication/authorization failures.

Example broker check commands:

~~~bash
kafka-broker-api-versions.sh \
  --bootstrap-server "$BS" \
  --command-config "$ADMIN_CFG"
~~~

Check topics and ISR:

~~~bash
kafka-topics.sh \
  --bootstrap-server "$BS" \
  --command-config "$ADMIN_CFG" \
  --describe --topic orders.events
~~~

For KRaft, check the quorum with the CLI matching the running version:

~~~bash
kafka-metadata-quorum.sh \
  --bootstrap-server "$BS" \
  --command-config "$ADMIN_CFG" \
  describe --status

kafka-metadata-quorum.sh \
  --bootstrap-server "$BS" \
  --command-config "$ADMIN_CFG" \
  describe --replication
~~~

### 4.2. Application Baseline

| Group | Metrics to Record |
|---|---|
| Producer | Send rate, error/retry rate, request latency, available buffer, batch size |
| Consumer | Lag, records consumed, processing latency, commit failures, rebalance count |
| Connect | Connector/task state, source/sink record rate, retries, DLQ, and offset progress |
| Streams | Task state, rebalances, state restore, commit latency, changelog lag |
| Schema | Registration/compatibility errors, registry latency, subjects/versions |
| Business | Events accepted, events completed, duplicates, invalid events, and end-to-end latency |

The baseline must cover peak hours and key batch cycles. Capturing numbers only during low traffic can lead to false conclusions after the upgrade.

## 5. What Is a Canary Rollout?

A canary deploys a change to a small scope to verify real-world behavior before expanding. Canaries can apply to multiple layers:

- **Broker canary:** upgrade one broker first, observing the cluster and partitions served by that broker.
- **Client canary:** upgrade one producer/consumer instance or a small application group.
- **Schema canary:** register a new schema and emit test events consumed by upgraded consumers.
- **Traffic canary:** route only a small percentage of traffic through the new application version.
- **Connector/Streams canary:** upgrade one connector/task or one Streams app in a test environment/cluster first.

A canary does not mean running two uncontrolled writers on the same data. If two application versions receive traffic simultaneously, ensure event contracts and side effects remain compatible during coexistence.

~~~mermaid
flowchart TD
    A[Inventory and baseline] --> B[Compatibility gates]
    B --> C[Staging rehearsal]
    C --> D[Canary: one broker/client/small cohort]
    D --> E{Health gates pass?}
    E -->|No| F[Stop rollout and investigate]
    E -->|Yes| G[Expand cohort]
    G --> H{Metrics stable?}
    H -->|No| F
    H -->|Yes| I[Full system rollout]
    I --> J[Post-upgrade observation]
    J --> K[Close change with sufficient evidence]
~~~

## 6. Designing Cohorts and Health Gates

Divide the rollout into independently identifiable and rollbackable cohorts.

Example:

| Stage | Illustrative Scope | Criteria to Advance |
|---|---|---|
| Staging | Test cluster and applications | Functional tests, compatibility, and recovery pass |
| Canary | One broker or one application instance | No new errors; latency/lag within threshold |
| Cohort 1 | Small group of brokers/clients or 5% traffic | Metrics stable across a representative load cycle |
| Cohort 2 | ~25% traffic | No abnormal errors, rebalances, or lag increases |
| Cohort 3 | ~50% traffic | Cluster and business flows still meet SLA |
| General rollout | Remainder | Operators monitoring and rollback plan ready |

These percentages are examples. Choose cohort sizes based on broker count, partition placement, load, isolation capability, and fault detection time.

Health gates must have quantitative thresholds:

- Zero unscheduled offline partitions.
- ISR satisfies `min.insync.replicas` on critical topics.
- KRaft quorum maintains majority and metadata replication lag does not spike abnormally.
- Producer errors/retries and p95/p99 latencies stay within thresholds.
- Consumer lag does not grow continuously; rebalances finish within expected bounds.
- Connect tasks and Streams tasks remain in `RUNNING`/desired state.
- Schema registration and deserialization produce no new errors.
- Business canary events traverse the full producer → Kafka → consumer → downstream path.

Do not advance to the next cohort merely because a timer expired. Observe across at least one representative load cycle and verify metrics pass.

## 7. Schema Compatibility Checks

A schema is the data contract between producers and consumers. During a rollout, new producer versions and old consumers may run concurrently; previously written data may still be replayed days or months later.

Schema compatibility must be evaluated in both directions:

- New readers reading data produced by old writers.
- Old readers reading data produced by new writers.

If a topic has long retention or consumers replay history, comparing the new schema only against the latest schema may be insufficient. Compatibility must be checked against all schema versions that may still exist in the log.

### 7.1. Common Compatibility Modes

The modes below are concepts commonly used in Schema Registry, such as Confluent Schema Registry. Kafka brokers do not natively enforce all of these schema rules; identify the schema registry and serializers in use.

| Mode | Meaning | Deployment Scenario |
|---|---|---|
| `BACKWARD` | Readers with the new schema can read data written with the previous schema | Typically upgrade consumers before producers |
| `FORWARD` | Readers with the old schema can read data written with the new schema | May allow new producers before consumers |
| `FULL` | Supports both backward and forward compatibility between two versions | When old and new producers/consumers coexist |
| `BACKWARD_TRANSITIVE` | Backward compatible with all prior versions | When historical data must be read |
| `FORWARD_TRANSITIVE` | Forward compatible with all prior versions | When old readers may encounter new data |
| `FULL_TRANSITIVE` | Backward and forward compatible with all prior versions | Contracts requiring broad compatibility across many schema generations |

Mode names, defaults, and check scopes vary by product/version. Never rely on defaults; read the actual compatibility configuration for each subject.

### 7.2. Example Safe Schema Change

Avro schema v1:

~~~json
{
  "type": "record",
  "name": "OrderCreated",
  "namespace": "com.example.orders",
  "fields": [
    {"name": "orderId", "type": "string"},
    {"name": "amount", "type": "long"}
  ]
}
~~~

Schema v2 adding a field with a default:

~~~json
{
  "type": "record",
  "name": "OrderCreated",
  "namespace": "com.example.orders",
  "fields": [
    {"name": "orderId", "type": "string"},
    {"name": "amount", "type": "long"},
    {"name": "currency", "type": "string", "default": "VND"}
  ]
}
~~~

In Avro, a default for a new field allows new readers to process old records lacking that field. Always verify the exact schema type, union/default semantics, and compatibility mode with real tools before registering.

### 7.3. Schema Changes Requiring Caution

| Change | Risk |
|---|---|
| Adding a required field with no default | New readers may fail to read old records |
| Deleting a field still used by consumers | Consumers or business logic may fail |
| Changing a field type | May be incompatible or alter meaning |
| Modifying enum symbols | Old readers may encounter unknown symbols |
| Changing units/semantics, e.g. cents to dollars | Schema may validate while business data is wrong |
| Changing subject naming strategy | New schema may register under a different subject |
| Deleting a schema version | Can break readers/replays or schema references |

With Protobuf, avoid reusing deleted field numbers; use `reserved` for field numbers/names where needed. With JSON Schema, check `required`, `additionalProperties`, defaults, and validation rules. Exact rules differ by format; never apply Avro examples mechanically to every schema format.

### 7.4. Transitive Compatibility and Retention

Suppose a topic retains 90 days of data while producers deploy a new schema every week. New consumers may need to read records from many schema versions. If compatibility is checked only against `latest`, a change might be compatible with the immediately preceding version while breaking compatibility with older data.

Choose transitive modes or test against all active schema versions when:

- Consumers replay long-retention data.
- Backfills or reprocessing occur frequently.
- Multiple applications upgrade at different times.
- Events are archived outside Kafka and can be re-ingested.

## 8. Checking Schema Registry Before Rollout

Verification workflow:

1. Identify the actual schema subjects for the topic and key/value.
2. Check the naming strategy: `TopicNameStrategy`, `RecordNameStrategy`, or `TopicRecordNameStrategy` if used by the platform.
3. Read the active compatibility mode at global and subject levels.
4. Retrieve the latest schema version and all versions still requiring support.
5. Run compatibility checks in CI before merging/deploying.
6. Check schema references, serializers/deserializers, and dependencies.
7. Register the new schema via the approved process.
8. Emit canary records and read them with both old and new consumer versions.

Example calling the Schema Registry compatibility API:

~~~bash
curl -X POST \
  -H 'Content-Type: application/vnd.schemaregistry.v1+json' \
  --data-binary @compatibility-request.json \
  "$SCHEMA_REGISTRY_URL/compatibility/subjects/orders-value/versions/latest"
~~~

The `compatibility-request.json` file holds the new schema in the format required by the registry, for example:

~~~json
{
  "schemaType": "AVRO",
  "schema": "{\"type\":\"record\",\"name\":\"OrderCreated\",\"namespace\":\"com.example.orders\",\"fields\":[{\"name\":\"orderId\",\"type\":\"string\"},{\"name\":\"amount\",\"type\":\"long\"},{\"name\":\"currency\",\"type\":\"string\",\"default\":\"VND\"}]}"
}
~~~

APIs and content types must match the Schema Registry in use. When authentication is enabled on the registry, supply appropriate auth mechanisms and pull secrets from a secret manager; never write credentials into shell history or documentation.

A passing compatibility check confirms only the registry's schema rules. It does not prove consumers handle semantics properly, database migrations are compatible, or every historical schema version can deserialize cleanly. Integration tests and replay tests are still mandatory.

## 9. Deployment Order for Producers and Consumers

The order depends on compatibility mode and coexistence capability.

### `BACKWARD`

New readers can read old records. Typically deploy new consumers first, then allow producers to emit new fields/schemas:

1. New consumers deploy while still processing old records.
2. Verify the canary consumer reads old records and sample records.
3. Complete the rollout of new consumers across all instances receiving records from that topic, or isolate routing so old consumers never receive new records.
4. Only then allow producers to emit the new field/schema.
5. Monitor deserialization and business outcomes; retire old consumers once confirmed no flows require that version.

### `FORWARD`

Old readers can read new records. It may be necessary for producers to emit the new schema before new consumers roll out, but all existing consumers and semantics must be verified:

1. Confirm all old consumers can read new records.
2. Canary producer emits new-schema records.
3. Monitor old consumers and downstream systems.
4. Upgrade consumers by cohort.
5. Retire old readers after verification.

### `FULL`

Bidirectional compatibility makes coexistence between old and new versions easier, though it does not eliminate the need to test semantics, transitive compatibility, field meanings, and side effects.

Never apply one fixed rollout order to all schemas. Explicitly document which writer/reader versions exist at each stage and test every pair that may interact.

## 10. Canary for Schemas and Event Contracts

A schema canary should verify:

- New producer serializes successfully.
- Schema ID/version registers and resolves properly.
- Old consumers read new events if compatibility requires it.
- New consumers read existing old records in the log.
- Field defaults, nullability, enums, and nested records behave accurately.
- Events persist to databases or downstream systems with correct units/semantics.
- No increase in deserialization errors, DLT messages, or invalid events.

Example rollout for the `OrderCreated` event:

| Step | Producer | Consumer | Goal |
|---|---|---|---|
| 0 | v1 | v1 | Baseline |
| 1 | v1 | v2 canary | New consumer reads legacy data |
| 2 | v1 | v2 all | No old readers remain on the path receiving new records |
| 3 | v2 canary | v2 all | Verify new producer and business results |
| 4 | v2 | v2 | Expand producer after health gates pass |

If `FULL` compatibility has been verified, v1 readers can continue reading v2 records during coexistence; in that case you may keep a v1 consumer in the canary cohort for live verification. With `BACKWARD`-only, never let v1 consumers receive v2 records if old readers do not support the new schema. Dedicated canary topics/routing can be used, provided subjects/schema IDs and semantics are properly tested. If old consumers cannot run concurrently or be isolated by routing, schedule a maintenance window and controlled stop/restart plan.

## 11. Broker Canaries and Rolling Upgrades

Broker upgrades must follow the source/target upgrade guide. Releases can alter requirements for Java runtime, inter-broker protocol, log message format, and KRaft metadata.

General procedure:

1. Confirm the cluster is healthy with no other active maintenance or reassignments.
2. Choose a canary broker with low blast radius; inspect partition leaders/replicas and rack placement.
3. Confirm ISR replicas on other brokers satisfy min ISR while the canary broker stops.
4. Save current configurations, package/image digests, and feature-level state.
5. Upgrade one broker per the release guide.
6. Start the broker; check registration, listeners, logs, and metrics.
7. Wait for replicas to catch up, ISR to stabilize, and request latency to return to baseline.
8. Monitor across a representative load cycle.
9. Proceed to the next broker only after the canary passes health gates.
10. Repeat through remaining brokers/controllers in the exact order specified by the release guide.

For topics with replication factor 1, partitions on a stopped broker will lose availability. For nodes combining broker and controller roles, restarts also affect the KRaft quorum; evaluate voter majority before acting.

Never restart multiple brokers simultaneously merely to save time. Never run reassignments or preferred leader elections concurrently with a rolling upgrade without assessing load and blast radius.

## 12. Inter-Broker Protocol and Log Message Format

Some Kafka upgrade paths allow upgrading binaries first while temporarily keeping the inter-broker protocol at the old level. This lets new brokers communicate with old brokers during the rolling upgrade. After all brokers run the new version and stabilize, operators advance the protocol/features per instructions.

Log message format may also have a separate transition step. Do not assume a new binary version immediately writes every record in a new format.

Principles:

- Check the release guide to see whether an inter-broker protocol version must be set.
- Preserve protocol compatibility during the mixed-version phase if required by the upgrade guide.
- Never guess protocol/format values.
- Advance protocol/format only after all brokers meet prerequisites.
- Verify whether old consumers/clients can read the new record format.
- Never downgrade protocols or binaries after enabling incompatible features unless the release guide explicitly permits it.

Properties and mechanisms have evolved across Kafka releases. In modern versions, feature levels may replace or expand legacy configs; use only parameters documented for your exact version.

## 13. KRaft Metadata Version and Feature Levels

In KRaft, the metadata log stores cluster state and is replicated by the controller quorum. Binary version and metadata version/feature levels are two separate concepts.

Some upgrade paths allow upgrading binaries while keeping the older metadata feature level to maintain compatibility. Once all required nodes are upgraded and the cluster stabilizes, operators can upgrade the metadata feature level per the release guide.

Operational rules:

- Record the controller voter set, active controller, and metadata replication before upgrading.
- Maintain voter majority throughout the process.
- Process controllers/brokers in the order mandated for the source/target versions; do not apply one generic order to every release or combined node.
- Upgrade metadata feature levels only once all relevant nodes meet version requirements.
- Know which feature levels can downgrade and which are irreversible.
- Have a metadata backup/restore plan per KRaft documentation; never manually copy live metadata directories.
- Never run storage format or manually edit metadata files as a rollback method.

Upgrading the metadata feature level can be the point of no return to old binaries. Treat this step as the upgrade's commit point, requiring separate approval and execution only after a sufficient observation window.

## 14. Upgrading Kafka Client Libraries

Client libraries can often be upgraded independently of brokers if the version matrix allows. Canary each application:

1. Upgrade one producer or consumer instance.
2. Keep schemas and business logic unchanged if possible.
3. Verify TLS/SASL, DNS, bootstrap, and API compatibility.
4. Monitor send/consume rates, request latencies, retries, and errors.
5. For consumers, monitor rebalances, commits, poll intervals, and lag.
6. Expand by cohort.
7. Once stable, introduce schema or other application logic changes separately.

Inspect configurations that can alter behavior:

- Producer idempotence, acks, retries, delivery timeouts, and max in-flight requests.
- Compression type, batch size, linger, and request size.
- Consumer group protocol, session/heartbeat/poll timeouts, and partition assignment.
- Deserializers, Schema Registry client, and authentication.
- Transactional ID and transaction timeouts.

Never copy configs from an old client version to a new version without reading release notes. Defaults or behaviors may change between releases.

## 15. Upgrading Kafka Connect and Connector Plugins

Kafka Connect comprises worker versions, converters, SMTs, and connector plugins; they can have separate compatibility matrices.

Workflow:

1. Inventory connector names, types, plugin versions, task counts, and external systems.
2. Save connector configs and current offset states following security procedures.
3. Verify plugins support the target worker version and Java runtime.
4. Test against sample topics and test external systems.
5. Upgrade workers following the Connect deployment's rolling procedure.
6. Canary a low-risk connector, or a single task if supported by the connector.
7. Check task states, source/sink record rates, retries, DLQs, and external side effects.
8. Expand group by group across connectors.

Source connectors may replay records if source offsets or task states are reset. Sink connectors may write duplicates if external sinks are not idempotent. Verify behavior after restarts rather than checking `RUNNING` status alone.

Do not change plugins, converters, schemas, and connector configs simultaneously without tests proving compatibility.

## 16. Upgrading Kafka Streams

A newer Kafka Streams version can alter topology behavior, state stores, serialization, or processing guarantees.

Before upgrading:

- Check compatibility between the Streams library and brokers/clients.
- Verify `application.id`, internal topic naming, and partition counts.
- Save topology and state store configurations.
- Verify changelog/repartition topic retention and replication.
- Test state restoration from changelogs in a production-equivalent environment.
- Check rolling deployment, standby replicas, and rebalance behavior.

During canary:

- Monitor state restore duration and changelog lag.
- Monitor task migration, rebalances, and commit latency.
- Check RocksDB/state store errors, disk usage, and local state rebuilds.
- Cross-check output topics and business invariants.
- Check for duplicate or missing outputs after restarts.

If topology changes are incompatible with existing state, use a versioned `application.id` or an explicit migration/rebuild plan. Never delete changelog/repartition topics to fix state restore errors without understanding the consequences.

## 17. Monitoring During and After Upgrade

Observe across three layers: cluster, client/integration, and business.

### 17.1. Brokers and KRaft

| Metric/Signal | What to Detect |
|---|---|
| Offline partitions | Partitions with no leader |
| Under-replicated partitions | Replicas lagging behind |
| ISR shrink/expand | Replicas repeatedly leaving/rejoining ISR |
| Active controller changes | Abnormal controller elections |
| Metadata quorum lag | Controller voters failing to keep up with metadata |
| Request latency p95/p99 | Slow broker processing |
| Request errors/timeouts | Clients unable to complete requests |
| Request handler/network idle | Thread pool or network processor saturation |
| GC pauses/heap | JVM pressure or increased allocation |
| Disk latency/free space | Slow I/O or risk of filling disks |

### 17.2. Producers and Consumers

Producer:

- Record send rate and byte rate.
- Request latency p95/p99.
- Errors, retries, timeouts, and delivery failures.
- Buffer available bytes and waiting threads.
- Batch size, compression ratio, and serialization errors.

Consumer:

- Lag by group/topic/partition.
- Records consumed and processing latency.
- Rebalance count/duration.
- Commit failures and offset resets.
- Deserialization errors, skipped records, and DLT rate.
- Poll interval and per-batch processing time.

### 17.3. Connect, Streams, and Schemas

| Component | Monitoring |
|---|---|
| Connect | Connector/task state, source/sink throughput, retries, DLQ, offset progress |
| Streams | Task state, restore lag, rebalances, commit latency, state store errors |
| Schema Registry | Compatibility failures, registration rate, 4xx/5xx, request latency |
| Application | Invalid events, duplicates, business failures, and end-to-end latency |

Do not rely on a single overview dashboard. Drill down to the specific broker, topic, partition, consumer group, connector, or schema subject showing anomalies.

## 18. Monitoring via Baseline and Canary Events

Compare post-upgrade metrics against the baseline under the same load profile, rather than checking a single instantaneous number.

Example:

| Metric | Baseline | Post-Canary | Action |
|---|---:|---:|---|
| Producer p99 latency | 35 ms | 42 ms | Monitor if increase stays within acceptable bounds |
| Produce error rate | 0.02% | 0.03% | Inspect error types and trend |
| Consumer lag | 8,000 | 8,500 | Acceptable if lag stabilizes and throughput is normal |
| Rebalances/min | 0.1 | 2.5 | Halt rollout, investigate group churn |
| Deserialization failures | 0 | 12 | Halt schema/client rollout, identify failing schema/record |

Numbers are illustrative only, not default thresholds. Every system must set SLOs and alert thresholds based on its workload.

Canary events should carry a unique `eventId`, version, timestamp, and tracing marker. Send them through the real serializer, topic, partition key, and consumer path. Verify records are deserialized, processed, and written downstream once according to application semantics.

## 19. Stop Conditions and Rollback

Halt the rollout if any of the following occur:

- Offline partitions appear or ISR drops below min ISR unexpectedly.
- KRaft quorum loses majority or metadata replication lag grows continuously.
- A broker enters a crash loop or fails to re-register.
- Producer timeouts/errors/retries exceed thresholds.
- Consumers rebalance continuously, lag grows rapidly, or commits fail.
- Schema compatibility checks fail or deserialization errors appear.
- Connect tasks enter `FAILED` or external side effects write duplicates.
- Streams state restoration fails to complete or outputs are incorrect.
- The business canary fails.

Rollback must be chosen based on the type of change:

| Component | Rollback Feasibility |
|---|---|
| Application client | Usually possible to redeploy the old binary if brokers/schemas remain compatible |
| Schema | Never delete schema versions already used in written data; prefer deploying compatible schema/consumer fixes |
| Connector plugin | Can revert plugin/worker to old version if configs/state are compatible |
| Broker binary | Downgrade only if the upgrade guide permits and compatibility/metadata boundaries were not crossed |
| Inter-broker protocol | May hold or revert to an older level within release-supported limits |
| KRaft metadata feature level | May not be downgradable after the feature is upgraded |
| Data format/retention | Cannot recover records written/deleted under a new format or policy |

Do not assume binary downgrade is the default rollback. Once metadata feature levels are upgraded, some changes may be incompatible with older binaries. In that case, execute a forward fix or restore via official procedures.

## 20. Rollback / Forward Recovery Workflow

1. Stop the rollout and freeze cohort expansion.
2. Record versions and states of all brokers/clients/schemas.
3. Identify the failing layer from metrics/logs and canary events.
4. Fence or isolate components causing side effects if needed.
5. If client/app failed, redeploy the last stable version verified as compatible.
6. If schema failed, stop producers emitting the new schema; keep registered schema versions and deploy compatible readers/writers.
7. If broker failed, roll back binaries only if permitted by the upgrade guide; never manually edit metadata or storage formats.
8. If past a metadata feature boundary, execute a forward fix or recovery per the release runbook.
9. Verify cluster health, consumer offsets, data integrity, and business flows.
10. Document root cause, RPO/RTO impact, and retry criteria.

Always keep old packages/images, config snapshots, schema versions, connector configs, and baseline evidence throughout the change window. Never store plaintext secrets inside rollback artifacts.

## 21. Post-Upgrade Completion Monitoring

After full-system rollout, maintain an observation window long enough to cover:

- At least one peak load cycle.
- Batch jobs, scheduled producers, and consumers.
- Retention/compaction or log cleaner cycles if affected by the change.
- Consumer restarts/rebalances and replay tests.
- Connector polling/flush cycles.
- Streams state recovery or standby promotions.
- Backup/restore or DR replication if affected by the upgrade.

During the observation window:

1. Compare metrics against baseline.
2. Check error logs and new warnings.
3. Confirm zero offline/under-replicated partitions.
4. Confirm KRaft quorum and metadata replication stability.
5. Verify schema subjects, compatibility modes, and consumer deserialization.
6. Check producer/consumer throughput, lag, and business completion.
7. Check Connect/Streams tasks and downstream side effects.
8. Confirm alerts still fire and were not left unexpectedly muted.
9. Save final version inventory and close the change.

Do not close the change as soon as all pods/processes show `RUNNING`. Close only after the observation window completes and business owners confirm.

## 22. Lab: Schema and Client Upgrade Canary

Goal: deploy schema v2 adding an optional field, canary a new consumer, canary a new producer, and monitor metrics before expanding.

### Step 1: Record Baseline

Record producer send rate/errors, consumer lag, deserialization errors, end-to-end latency, and business completion. Save the current schema subject and compatibility mode.

### Step 2: Create Schema v2

Add a `currency` field with an appropriate default. Run the compatibility API/CI test. If the test fails, do not register the schema and determine which consumer/record is incompatible.

### Step 3: Upgrade Canary Consumer

Deploy one new consumer instance without changing producers yet. Verify the new consumer reads old records, deserializes cleanly, and writes downstream accurately.

### Step 4: Complete Consumer Rollout

For `BACKWARD`-only, upgrade all consumers that can receive records from that topic to the new version before producers emit schema v2. If using `FULL` and old readers have been verified to read new records, you may keep one old consumer in the canary cohort for observation.

### Step 5: Upgrade Canary Producer

Allow one producer instance to emit schema v2. Confirm consumers process cleanly, deserialization errors/DLT do not rise, and business outcomes are accurate.

### Step 6: Expand Cohort and Observe

Expand producers in waves after each health gate. Retire old clients once no dependencies remain. Retain historical schema versions and monitor across the observation window. Obtain business owner sign-off and close the change.

## 23. Lab: Broker Rolling Upgrade in Staging

1. Provision a staging cluster with a production-like topology.
2. Run a representative producer/consumer workload and capture baseline.
3. Verify the version upgrade path, Java runtime, protocol, and KRaft feature levels.
4. Select a canary broker; check replica ISR and controller voter majority.
5. Upgrade the first broker's binary per the release guide.
6. Check broker registration, topic leaders, ISR, request latency, and client errors.
7. Wait for metrics to stabilize across a representative load cycle.
8. Proceed broker by broker in the approved order.
9. Upgrade inter-broker protocol/metadata feature levels only at the step required by the release guide.
10. Run producer/consumer/Connect/Streams regression and DR validation.
11. Record timings, errors, metrics, and the rollback boundary.

Do not use this lab to test downgrade after metadata feature upgrades unless you have a disposable environment and the official procedure for that exact version.

## 24. Upgrade Checklist Template

~~~text
CHANGE ID:
CLUSTER / ENVIRONMENT:
SOURCE VERSION:
TARGET VERSION:
UPGRADE PATH:
REQUESTER / APPROVER / OPERATOR:
APPLICATION OWNERS:

INVENTORY:
- Broker/controller roles:
- Java/JVM:
- Producer/consumer clients:
- Schema subjects/modes:
- Connect workers/plugins:
- Streams applications:
- KRaft metadata feature level:

PRE-CHECK:
- Cluster health:
- ISR / offline partitions:
- KRaft quorum:
- Disk / CPU / GC / network:
- Producer / consumer baseline:
- Connect / Streams baseline:
- Schema compatibility:
- Backup / restore readiness:

CANARY:
- Canary resource:
- Cohort size:
- Observation duration:
- Health gates:
- Stop conditions:

EXECUTION:
1.
2.
3.

ROLLBACK / FORWARD RECOVERY:
- Binary boundary:
- Protocol/metadata boundary:
- Client rollback:
- Schema rollback/forward fix:

POST-CHECK:
- Broker / KRaft:
- Partition / ISR:
- Producer / consumer:
- Schema / deserialization:
- Connect / Streams:
- Business canary:
- Observation window:

RESULT:
VERIFIER:
COMPLETED AT:
FOLLOW-UP:
~~~

## 25. Key Takeaways

| Topic | Principle |
|---|---|
| Upgrade path | Follow the exact release guide for source and target versions |
| Canary | Test small scope with metrics and health gates before expanding |
| Schema | Verify old/new readers and writers along with historical data |
| `BACKWARD`/`FORWARD`/`FULL` | Choose based on rollout order and coexistence capability |
| Transitive | Consider when topics retain data long-term or require replay |
| Broker | Roll node by node, waiting for ISR and quorum to stabilize |
| KRaft | Binary version and metadata feature level are two separate axes |
| Client | Upgrade by cohort; monitor retries, lag, and rebalances |
| Connect/Streams | Check plugins, offsets, state restoration, and side effects |
| Rollback | Know the non-downgradable point; prepare forward recovery |
| Post-upgrade | Monitor cluster, integrations, and business flows across an observation window |

Canaries, schema compatibility, and post-upgrade monitoring must act as control gates in a single unified workflow. An upgrade is complete only when brokers/KRaft are stable, clients and connectors are compatible, consumers read old/new data per contract, and business flows meet SLOs across the observation window.

## 26. References

- Apache Kafka – [Upgrade Guide](https://kafka.apache.org/documentation/#upgrade)
- Apache Kafka – [KRaft](https://kafka.apache.org/documentation/#kraft)
- Apache Kafka – [Broker Configs](https://kafka.apache.org/documentation/#brokerconfigs)
- Apache Kafka – [Producer Configs](https://kafka.apache.org/documentation/#producerconfigs)
- Apache Kafka – [Consumer Configs](https://kafka.apache.org/documentation/#consumerconfigs)
- Apache Kafka – [Kafka Connect](https://kafka.apache.org/documentation/#connect)
- Confluent – [Schema Evolution and Compatibility](https://docs.confluent.io/platform/current/schema-registry/fundamentals/schema-evolution.html)
- Confluent – [Schema Registry API](https://docs.confluent.io/platform/current/schema-registry/develop/api.html)
