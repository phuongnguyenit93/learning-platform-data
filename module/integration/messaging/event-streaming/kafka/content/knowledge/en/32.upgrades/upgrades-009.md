# Building Evidence to Verify Data, Performance, and Recoverability

## Proving a Kafka System Is Safe Before, During, and After Upgrade

A Kafka upgrade is considered successful only when evidence shows data remains accurate, the system meets performance SLOs, and recovery paths remain functional. A broker starting up or dashboards turning green is not enough to conclude success.

Three categories of evidence must be collected:

- **Data integrity:** no records lost beyond accepted RPO, no duplicates beyond expected semantics, keys/values/headers/schemas remain readable, and per-key/partition ordering is preserved.
- **Performance:** throughput, latency, error rates, consumer lag, broker resources, and downstream systems remain within agreed thresholds.
- **Recoverability:** replicas/ISR, controller quorum, consumer groups, Kafka Connect, Kafka Streams, backups, and DR can recover according to runbooks.

A pre-upgrade baseline is required for post-upgrade comparison. Without a baseline, operations cannot distinguish changes caused by the new Kafka version from normal load fluctuations.

## 1. Identify Scope and Upgrade Prerequisites

### 1.1 Specify Source and Target Clearly

Before testing, build a table of versions and components:

| Component | Current Version | Target Version | Required Evidence |
|---|---|---|---|
| Kafka brokers | Running version | Planned version | Release notes, upgrade guide |
| KRaft metadata/features | Current feature level | Planned feature level | `kafka-features describe` output |
| Java producer/consumer | Client library | Client library | Compatibility matrix, integration tests |
| Spring Kafka | Framework/dependency | Framework/dependency | Release notes and Kafka client version |
| Kafka Connect | Worker version | Worker version | Worker configs, plugin compatibility |
| Connect plugins | Connector/version | Connector/version | Connector vendor documentation |
| Kafka Streams | Library version | Library version | Streams upgrade guide, state compatibility |
| MirrorMaker 2 | Worker/client version | Worker/client version | Replication tests and offset checkpoints |
| Schema Registry | Version | Version | Schema compatibility and serializer tests |
| Monitoring/exporters | Agent/exporter | Agent/exporter | MBean/metric name mapping |

Do not infer compatibility just because two versions establish a TCP connection. Verify API protocols, Java runtime, serializers/deserializers, connector plugins, custom partitioners, custom authorizers, and integration libraries.

### 1.2 Verify Supported Upgrade Path

Read the upgrade guide for the exact target version and determine:

- Whether the source version falls within the directly supported upgrade range.
- Whether stepping through an intermediate version is required.
- Whether there are metadata version, feature version, or protocol changes.
- Whether upgrading clients, Connect, Streams, or Java before brokers is required.
- Whether deprecated/removed configs must be replaced.
- Whether downgrade restrictions apply after finalizing features or writing new metadata.

Examples from Kafka 4.2 documentation:

- Kafka 4.2 supports KRaft only; ZooKeeper clusters must migrate to KRaft before upgrading to 4.2.
- The server upgrade guide to 4.2.0 lists a source range of 3.3.x through 4.1.x.
- For Kafka 4.2, after rolling-upgrading brokers and verifying behavior/performance, feature finalization is executed using the feature upgrade command for release version 4.2.
- Kafka 4.2.1 fixes a rolling upgrade bug that could trigger `UnsupportedVersionException` with transactional producers, and fixes an offline migration bug for the Streams Rebalance Protocol.
- Kafka 4.2.2 adds fixes related to exactly-once state restoration and end-to-end latency metrics.

These are examples from 4.2 documentation at the time of writing, not a universal procedure for every upgrade. Always check the Upgrade page of the exact patch release before executing.

For KRaft clusters upgrading to Kafka 4.2, the finalization command per the release guide takes the form:

```bash
kafka-features.sh --bootstrap-server kafka-1:9092 upgrade --release-version 4.2
```

Run this command after all brokers are upgraded and evidence gates for cluster, data, and performance have passed. Never run it as an early experiment during the rolling phase.

### 1.3 Assess Changes That Could Impact Data

List workloads actively using:

- Producer idempotence, transactions, and `acks=all`.
- Consumer group protocol, static membership, and cooperative rebalancing.
- Kafka Streams state stores, changelogs, repartition topics, and EOS.
- Share Groups or Streams Rebalance Protocol if enabled.
- Log compaction, retention, tiered storage, and remote logs.
- ACLs, SASL/TLS, custom principal builders/authorizers.
- Kafka Connect source/sink offsets, SMTs, and converters.
- MirrorMaker 2, offset checkpoints, and topic config sync.

For each feature, define test cases and an owner responsible for sign-off. Do not test only simple producers/consumers if production actually relies on transactions, Streams, Connect, or compacted topics.

## 2. Capture Pre-Upgrade Baseline

### 2.1 Snapshot Cluster State

Collect state during normal load and peak hours:

| Group | Data to Save |
|---|---|
| Versions | Broker versions, client versions, build/revision if available |
| KRaft | Controller leader, voter set, quorum status, metadata/feature levels |
| Topology | Brokers, controllers, racks, listeners, partition assignments |
| Replication | RF, ISR, under-replicated, under-min-ISR, offline partitions |
| Topics | Partition counts, cleanup policies, retention, critical configs |
| Consumers | Group IDs, members, assignments, committed offsets, per-partition lag |
| Connect | Connector/task status, source/sink offsets, errors/retries |
| Streams | Application IDs, state restoration, task assignments, changelog lag |
| Security | Listeners, TLS/SASL, ACLs, and active principals |

Basic inspection commands:

```bash
# View brokers and API versions supported by each broker
kafka-broker-api-versions.sh --bootstrap-server kafka-1:9092

# View finalized feature/metadata versions
kafka-features.sh --bootstrap-server kafka-1:9092 describe

# View KRaft metadata quorum status
kafka-metadata-quorum.sh --bootstrap-server kafka-1:9092 describe --status

# View topic leader, replicas, and ISR
kafka-topics.sh --bootstrap-server kafka-1:9092 --describe --topic orders

# View consumer group lag and offsets
kafka-consumer-groups.sh --bootstrap-server kafka-1:9092 \
  --describe --group order-projection
```

Save exact raw outputs, timestamps, cluster identity, and queried endpoints. If the environment uses TLS/SASL, pass security config files using that version's CLI flag; never put passwords or tokens directly into command history.

### 2.2 Record Baseline Metrics

Collect metrics over identical time windows, tags, and workloads:

**Brokers and Replication**

- `UnderReplicatedPartitions`.
- `UnderMinIsrPartitionCount`.
- `OfflinePartitionsCount`.
- `IsrShrinksPerSec` and `IsrExpandsPerSec`.
- Produce/fetch request rates and latencies.
- Request queue time, request handler idle, and network processor idle.
- Bytes in/out, replication bytes in/out.
- Disk utilization, disk latency, CPU, heap, and GC pauses.

**Producer**

- Record send rate and byte rate.
- Request/ack latency p50/p95/p99.
- Retry rate, error rate, and timeouts.
- Available buffer bytes, waiting threads, and buffer exhaustion.

**Consumer**

- Records/bytes consumed rate.
- Total and per-partition consumer lag.
- Time between polls, processing time, and commit latency.
- Rebalance rate, failed fetches, and commit errors.

**Connect and Streams**

- Connector/task state and task restart count.
- Source/sink record rate, errors/retries, and offset commits.
- Streams task assignment, rebalances, state restore duration.
- Changelog/repartition lag and RocksDB state-store health.

Metric/MBean names can change across versions or exporters. Save raw metric names, tags, and exporter mappings for accurate post-upgrade comparison.

### 2.3 Standardize Test Load

The baseline should record:

- Producer rate in records/sec and bytes/sec.
- Average and p95 record size, plus key distribution.
- Number of topics, partitions, replication factors, and consumer groups.
- Transaction ratio, compression, TLS, and authentication.
- Read/write ratio, consumer count, and connector/task counts.
- Downstream latency, database write rate, and API quotas.
- Warm-up duration and steady-state measurement window.

Do not compare an off-peak pre-upgrade measurement against a peak-hour post-upgrade measurement. Ideally, rerun the exact same benchmark scenario, sample data, and resource limits.

## 3. Data Integrity Evidence

### 3.1 Use Reconcilable Canary Events

Generate a test event set containing:

- Unique `event_id`.
- Deterministic key to verify ordering.
- Per-key sequence number.
- Timestamp and event type.
- Fixed payload or checksum.
- Header/schema version.

Example envelope:

```json
{
  "event_id": "upgrade-check-2026-000001",
  "key": "customer-42",
  "sequence": 1,
  "event_type": "UpgradeCanary",
  "payload": {
    "amount": 125000,
    "currency": "VND"
  },
  "payload_sha256": "expected-sha256-from-test-fixture"
}
```

The hash in this example represents a value computed by a test harness; do not use this placeholder string as a real checksum. Canonicalize the payload before hashing so field ordering or whitespace does not skew results.

Send canaries to a dedicated test topic or use a designated test namespace/key. Avoid injecting synthetic data into production business topics without an approved procedure.

### 3.2 Reconcile Producers and Consumers

For each test batch, record:

| Evidence | How to Verify |
|---|---|
| Expected event count | Test producer manifest |
| ACKed event count | Producer callbacks/results at configured acks |
| Consumed event count | Test consumer counters |
| Missing events | Diff expected vs. received `event_id` sets |
| Duplicates | Count `event_id` values appearing multiple times |
| Payload corruption | Compare checksums after deserialization |
| Ordering | Verify monotonically increasing sequence per key/partition |
| Schema | Deserialize and validate schema version |
| Headers/timestamps | Compare expected metadata with received records |

Never use absolute offsets as sole proof that data matches. An offset is a position within a specific log's partition; after restores, mirroring, or topic recreation, offsets may differ. Use event IDs, payload hashes, and business invariants to verify content.

### 3.3 Verify Transactions and Idempotence

If applications use transactional producers:

1. Send a multi-record transaction and commit it.
2. Send a second transaction and abort it.
3. Read with a consumer configured with `isolation.level=read_committed`.
4. Confirm all records from the committed transaction appear.
5. Confirm aborted transaction records are hidden from `read_committed` consumers.
6. Verify producer fencing, transaction timeouts, and retries.

For idempotent producers, run tests with retries/network interruptions in a test environment and verify no duplicates occur beyond designed semantics. Do not simulate network faults by randomly killing production brokers.

Example consumer test config:

```properties
enable.auto.commit=false
isolation.level=read_committed
```

If the system does not use transactions, do not impose `read_committed` as a mandatory gate. Select the isolation level matching actual application semantics.

### 3.4 Verify Compacted Topics and Retention

For compacted topics:

- Write multiple versions for the same key.
- Send a tombstone for the test key.
- Verify consumers rebuilding state arrive at the exact final state.
- Confirm deleted keys do not appear in the final state.

For topic retention:

- Check log start offset and log end offset.
- Verify recent segments remain readable.
- Do not require reading data past retention expiration.
- Compare retention configs before and after upgrade.

### 3.5 Verify Metadata and Access Permissions

Confirm:

- Topics/partitions are not missing or unexpectedly auto-created.
- RF, leaders, and ISR meet policy.
- Cleanup policy, retention, compression, and message size match configs.
- ACLs for producers, consumers, Connect, and Streams remain enforced.
- TLS certificates, SASL mechanisms, and authorization work.
- Schema Registry subjects/versions/compatibility remain accurate.

Save before and after `describe` outputs to spot unexpected changes.

## 4. Performance Evidence

### 4.1 Compare Under Identical Workloads

Run at least three stages:

1. **Baseline:** measured pre-upgrade when the cluster is stable.
2. **Canary:** measured on one upgraded broker or application cohort in a suitable environment/stage.
3. **Post-upgrade:** measured after all cluster nodes and clients are upgraded and warm-up completes.

Each measurement run must hold constant:

- Producer/consumer counts and input rate.
- Payload sizes, key distribution, and compression.
- Partition counts, RF, and ISR replica counts.
- Downstream capacity and quotas.
- Warm-up duration, sampling window, and allocated resources.

If real workloads changed, document the differences explicitly and avoid merging incompatible datasets into one conclusion.

### 4.2 Performance Metrics to Compare

| Metric | How to Evaluate |
|---|---|
| Producer throughput | ACKed records/s and MB/s |
| Producer latency | p50/p95/p99 of send/ACK time |
| Consumer throughput | Successfully processed records/s and MB/s |
| Consumer lag | Total lag, max per-partition lag, and trend |
| End-to-end latency | From event emission to side-effect completion |
| Errors/retries | Producer errors/retries, consumer errors, Connect task failures |
| Broker requests | Produce/fetch latency and request queue time |
| Replication | Under-replicated, ISR shrink/expand, replica lag |
| Resources | CPU, heap, GC, disk latency, network throughput |
| Downstream | DB/API latency, connection pools, quotas, and error rates |

Prioritize p95/p99 and time-series trends. Averages can mask a hot partition or a tail of high-latency requests.

### 4.3 Calculating Change Magnitude

For metrics where higher is better, such as throughput:

\[
\Delta(\%)=\frac{After-Before}{Before}\times100
\]

For latency or error rate, increases are generally worse:

\[
Regression(\%)=\frac{After-Before}{Before}\times100
\]

If the baseline is 0 or very small, do not use percentages to draw conclusions; use absolute numbers and SLOs. For instance, an error rate increasing from 0 to 1 error/hour must be evaluated by error type rather than reported as an infinite percentage.

### 4.4 Example Comparison Table

The numbers below illustrate how to present evidence and are not default Kafka thresholds:

| Metric | Baseline | Post-Upgrade | SLO/Limit | Result |
|---|---:|---:|---:|---|
| Producer throughput | 80,000 rec/s | 82,000 rec/s | >= 75,000 rec/s | Pass |
| Producer p99 ACK | 18 ms | 20 ms | <= 30 ms | Pass |
| Consumer processing p99 | 45 ms | 48 ms | <= 60 ms | Pass |
| Consumer lag trend | Decreasing/stable | Decreasing/stable | Not climbing continuously | Pass |
| Under-replicated partitions | 0 | 0 | 0 after stabilization | Pass |
| Produce errors | 0 | 0 | Within error budget | Pass |

Results are meaningful only when both measurements share the same load, duration, and metric scope. If p99 rises while staying within SLO, record the delta and keep monitoring rather than automatically declaring the upgrade failed.

### 4.5 Distinguishing Synthetic Benchmarks from Application Benchmarks

`kafka-producer-perf-test.sh` and `kafka-consumer-perf-test.sh` are helpful for measuring broker/client transport and generating controlled load. They do not replace end-to-end application benchmarks because they do not simulate:

- Real serialization/deserialization.
- Business validation and database/API side effects.
- Application-level transactions, retries, and idempotency.
- Spring Kafka listener containers, thread pools, and error handlers.
- Connect converters/SMTs and connector-specific behaviors.
- Kafka Streams state stores, changelogs, and restoration.

Run both synthetic benchmarks and application-level tests. When using CLI tools, check `--help` and documentation for the exact version, as option names can be renamed or deprecated across releases.

## 5. Recoverability Evidence

### 5.1 Replicas and Leader Election

In staging or an approved rehearsal environment:

1. Write canary records with known IDs and checksums.
2. Verify leaders, replicas, and ISR prior to the test.
3. Stop one broker per the test scenario.
4. Confirm partitions elect valid leaders while ISR remains.
5. Verify producers/consumers continue meeting SLAs.
6. Restart the broker and wait for followers to catch up.
7. Confirm ISR returns to target and zero canary data is lost.

Never stop multiple brokers or controllers simultaneously unless the test scenario is explicitly designed for that failure mode. Never enable unclean leader election just to force partitions online during testing.

### 5.2 KRaft Controller Quorum

For KRaft, check separately:

- Controller leader and voter set.
- Metadata log end/high watermark if exposed by tools.
- Quorum majority and controller statuses.
- Controller failover duration during rehearsals.
- Broker registrations and partition states after a new controller is elected.

The controller quorum is the metadata layer, distinct from partition data replication. A healthy quorum does not prove all ISRs are healthy; full ISRs do not prove the controller quorum can tolerate faults.

Save before/after outputs from:

```bash
kafka-metadata-quorum.sh --bootstrap-server kafka-1:9092 describe --status
kafka-features.sh --bootstrap-server kafka-1:9092 describe
```

### 5.3 Consumer Groups and Offset Recovery

Restart consumer members or rolling-restart the application:

- Verify group rejoin and complete partition assignment.
- Check rebalance count and rebalance duration.
- Compare committed offsets, current positions, and lag.
- Confirm no producer-ACKed `event_id` was skipped.
- Verify duplicates align with the application's at-least-once or exactly-once contract.
- Confirm commits happen only after side effects per design.

Do not require raw offset numbers to stay identical across clusters or after restores. What must be proven is accurate processing position and business results.

### 5.4 Kafka Connect

For each critical connector:

- Save redacted connector configs.
- Record connector and per-task statuses.
- Record source offsets or sink progress pre-test.
- Restart workers/tasks in staging.
- Confirm tasks return to `RUNNING` without creating duplicates/gaps beyond semantics.
- Inspect DLQs, retries, converters, SMTs, and external system side effects.

A connector showing `RUNNING` does not guarantee data landed accurately in the external system. Reconcile record counts or business keys in the target database/object store.

### 5.5 Kafka Streams

For each Streams application:

- Record `application.id`, topology, input/output topics, and internal topics.
- Record task states, changelog lag, and state restoration duration.
- Inspect state stores after restarts/rebalances.
- Test joins, windows, aggregations, and suppressions in use.
- With EOS, verify outputs and committed offsets reside in proper transactions.
- Check RocksDB local state and restoration from changelogs.

When upgrading Kafka Streams from 3.4 or older to 4.2, the upgrade guide requires two rolling bounces: the first sets `upgrade.from` to the source version, and the second removes that property. This handles serialization changes for foreign-key joins and internal repartition topics. Never apply a single generic rolling restart across all Streams upgrade paths.

### 5.6 Backups and DR

To prove true recoverability, execute at least one drill:

- Restore a topic/event archive into an isolated cluster or topic.
- Verify schemas, record counts, checksums, and business invariants.
- Verify consumer offset mapping if switching clusters.
- Test MirrorMaker 2 failover/failback if using geo-replication.
- Measure actual RPO and RTO.

A backup that has never been successfully restored is an assumption, not recovery evidence.

## 6. Evidence Collection Workflow During an Upgrade

### Phase A — Pre-Change

1. Lock source/target versions and compatibility matrix.
2. Save broker configs, KRaft feature levels, topic configs, ACLs, and client inventory.
3. Verify backup/DR and confirm restore paths.
4. Capture baseline metrics, consumer lag, and replication health.
5. Run canary data tests and save ID/hash manifests.
6. Run same-workload benchmarks for a performance baseline.
7. Document the rollback boundary: which step still allows downgrade, and which step finalizes metadata/features.

### Phase B — During Rolling Upgrade

1. Upgrade one broker at a time in the order and procedure of the release guide.
2. After each broker, verify broker online, API versions, controller/quorum health, and partition leadership.
3. Confirm ISR does not degrade beyond accepted thresholds.
4. Run canary produce/consume and verify transactions if used.
5. Compare request latency, errors/retries, throughput, and consumer lag.
6. Proceed to the next broker only after the current broker's evidence gate passes.

### Phase C — After All Brokers Are Upgraded

1. Confirm all brokers run the exact target binary/version.
2. Confirm controller quorum and broker registrations are stable.
3. Confirm partition leaders, ISR, and zero offline/under-replicated partitions.
4. Run data integrity tests, transaction tests, and client integration tests.
5. Run post-upgrade benchmarks under baseline-identical conditions.
6. Execute planned recovery drills.
7. Review all evidence and decide whether to finalize feature/metadata versions.

### Phase D — Post-Finalization

1. Run `kafka-features describe` and save new feature/metadata levels.
2. Re-verify APIs, producers, consumers, Connect, Streams, and security.
3. Repeat canary tests and verify data.
4. Monitor performance across at least one representative load cycle.
5. Verify backups, DR, offset checkpoints, and runbooks.
6. Close the change only when all acceptance criteria have documented evidence.

## 7. Evidence Gates and Acceptance Criteria

Never apply one threshold across all clusters. Derive thresholds from each system's SLOs, RPO/RTO, error budget, and baseline.

| Gate | Mandatory Evidence | Sample Passing Criteria |
|---|---|---|
| Compatibility | Version matrix, release notes, client/plugin inventory | All critical components within supported range |
| Cluster health | Broker/API versions, KRaft quorum, partition describe | Brokers online, quorum has majority, zero offline partitions |
| Durability | RF, ISR, min ISR, canary ACKs | ISR meets policy and canaries confirmed |
| Data integrity | Event IDs, counts, checksums, schemas, ordering | Zero missing/corrupt events beyond approved RPO and semantics |
| Transactions | Commit/abort tests, `read_committed` results | Transaction behavior matches baseline/contract |
| Performance | Before/after p95/p99, throughput, lag, resources | Meets SLOs with no regressions exceeding approved bounds |
| Connect/Streams | Task state, offsets, state restore, output checks | Pipelines and state recover accurately |
| Recovery | Broker/controller drills, restore/DR rehearsals | Actual RPO/RTO within objectives |
| Finalization | Feature/metadata describe, sign-off | Downgrade boundary understood and explicit decision recorded |

### 7.1 When Must Rollout Stop?

Stop at the current broker/phase and investigate when:

- A broker fails to rejoin the cluster or the controller quorum loses majority.
- Offline partitions appear or ISR falls below durability policy.
- Producer errors spike abnormally or transactional producers encounter `UnsupportedVersionException`.
- Consumer lag rises continuously with no ability to drain.
- Canary events are missing, checksums fail, ordering breaks, or aborted transactions leak.
- p99 breaches SLO, request queues back up, or broker resources saturate.
- Connect tasks enter a restart loop or Streams state restoration fails.
- Feature/metadata versions or rollback boundaries are unclear.

Never proceed to the next node just because the upgraded node opened its port and accepted connections.

## 8. Downgrade, Rollback, and Recovery Boundaries

### 8.1 Distinguish Binary Rollback from Metadata Downgrade

In some rolling upgrades, you can revert to older binaries while the cluster retains compatible protocol/feature/metadata levels. However, once incompatible feature or metadata versions are finalized, downgrade may no longer be supported.

Therefore, before running finalization:

- Save current feature/metadata levels.
- Read downgrade notes in the release guide.
- Verify whether new data/metadata has been written.
- Have a tested backup/restore plan.
- Record an explicit go/no-go decision.

Never treat retaining old binary files as proof that rollback is safe.

### 8.2 Kafka Streams Requires Separate Evaluation

Streams uses serialization for repartition topics, state store formats, and RocksDB formats. A newer Streams version may write formats unreadable by an older version. In-flight downgrades may require setting `upgrade.from`, draining new-format data, or deleting local state stores to rebuild from changelogs per version instructions.

Never delete state directories or internal topics by guesswork. Follow the exact version's downgrade guide only after confirming data can be reconstructed.

### 8.3 When Downgrade Is Impossible

Prepare forward-fix or restore paths:

- Preserve the cluster and log data for investigation.
- Recover services from a DR cluster if needed.
- Restore backups into an isolated environment.
- Reconcile records processed during the upgrade window.
- Switch traffic only after verifying event IDs, checksums, and business state.

## 9. Evidence Pack to Retain

A minimal evidence pack should contain:

| Artifact | Contents |
|---|---|
| `upgrade-plan.md` | Source/target versions, scope, sequence, owners, and rollback boundary |
| `compatibility-matrix.csv` | Broker, client, Connect, Streams, plugin, and Java versions |
| `cluster-before/` | Broker API versions, feature levels, quorum, topics/ISR, group lag |
| `metrics-before/` | Baseline dashboard exports and raw time series |
| `canary-manifest.json` | Event IDs, expected counts, key sequences, and checksums |
| `test-results/` | Producer/consumer, transaction, schema, and integration tests |
| `cluster-after/` | `describe`/API/quorum command outputs after each phase |
| `metrics-after/` | Throughput, p95/p99, lag, errors, resources, and replication |
| `recovery-drill.md` | Scenarios, timings, RPO/RTO, and restore results |
| `decision-record.md` | Acceptance, exceptions, approvers, and finalization timestamp |

Record timestamps with timezones, cluster IDs, release/build IDs, commands executed, and exit codes. When saving dashboard screenshots, include queries/metrics/tags and time ranges so others can reproduce results.

Never put SASL passwords, private keys, tokens, connector secrets, or personal data into the evidence pack. Redact sensitive values while keeping config names, principal aliases, and check results intact.

## 10. Example Acceptance Report

Illustrative report structure; replace with measured numbers:

```text
Change: KAFKA-UPGRADE-2026-014
Cluster: kafka-prod-a
Source: 4.1.x
Target: 4.2.x
Window: 2026-11-20T01:00:00Z - 2026-11-20T03:00:00Z

DATA
- Canary expected: 1,000,000 event IDs
- Canary received: 1,000,000
- Missing IDs: 0
- Duplicate IDs: 0 (under the test's idempotency contract)
- Payload checksum mismatches: 0
- Transaction commit/abort test: PASS
- Schema and ordering checks: PASS

PERFORMANCE
- Producer throughput: baseline vs post-upgrade
- Producer ACK p99: baseline vs post-upgrade
- Consumer processing p99: baseline vs post-upgrade
- Consumer lag: stable or draining
- Broker request latency/resource: within agreed SLO

RECOVERY
- Broker restart/leader election drill: PASS
- ISR returned to target: PASS
- Consumer group restart and offset continuity: PASS
- Backup/DR restore test: PASS
- Measured RPO/RTO: within agreed objectives

FINALIZATION
- Feature/metadata level before:
- Feature/metadata level after:
- Downgrade boundary reviewed: YES
- Go/no-go decision:
- Approver and timestamp:
```

Never mark `PASS` without backing logs, metrics, test outputs, or owner sign-off. The report must allow reviewers to trace every conclusion back to raw artifacts.

## 11. Operational Checklist

- [ ] Read the upgrade guide for exact source/target versions.
- [ ] Checked compatibility for brokers, clients, Java, Connect, Streams, and plugins.
- [ ] Confirmed KRaft/ZooKeeper migration prerequisites if applicable.
- [ ] Saved feature/metadata versions and controller quorum baseline.
- [ ] Saved topic, partition, RF, ISR, ACL, and consumer group baselines.
- [ ] Created canary events with IDs, sequences, and checksums.
- [ ] Saved throughput, p95/p99, lag, retries/errors, and resource baselines.
- [ ] Verified backups and restore capability prior to rollout.
- [ ] Enforced evidence gates after each broker/phase.
- [ ] Verified data integrity and transaction semantics.
- [ ] Benchmarked identical workloads before and after.
- [ ] Executed broker restart, controller failover, and consumer recovery drills in suitable environments.
- [ ] Verified Connect tasks, Streams state, and offset recovery.
- [ ] Defined downgrade boundary before feature/metadata finalization.
- [ ] Saved evidence pack, exceptions, and go/no-go decision.

## Conclusion

A Kafka upgrade must be proven through three categories of evidence: data remains intact, performance meets SLOs, and the system can recover within RPO/RTO. Pre-upgrade baselines establish the reference; canary events, checksums, transaction tests, and business invariants prove data; throughput, p95/p99, lag, and resource metrics prove performance; and broker/controller/consumer/Connect/Streams/backup drills prove recoverability.

Execute checks gate by gate, retain traceable outputs and metrics, and only then finalize feature or metadata versions. Especially for KRaft and Kafka Streams, downgrade boundaries can depend on metadata and serialization state. Never declare success just because brokers started; close the change only when data, performance, and recoverability evidence all meet agreed criteria.

## References

- Apache Kafka 4.2 Upgrade Guide: https://kafka.apache.org/42/getting-started/upgrade/
- Apache Kafka 4.2 KRaft Operations: https://kafka.apache.org/42/operations/kraft/
- Apache Kafka 4.2 Compatibility: https://kafka.apache.org/42/getting-started/compatibility/
- Apache Kafka 4.2 Monitoring: https://kafka.apache.org/42/operations/monitoring/
- Apache Kafka 4.2 Kafka Streams Upgrade Guide: https://kafka.apache.org/42/streams/upgrade-guide/
- Apache Kafka 4.2 Kafka Streams Broker Compatibility: https://kafka.apache.org/42/streams/upgrade-guide/#streams-api-broker-compatibility
