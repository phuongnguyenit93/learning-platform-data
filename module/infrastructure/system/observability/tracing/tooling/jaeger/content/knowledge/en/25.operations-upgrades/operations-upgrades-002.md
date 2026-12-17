# Reading Release Notes and Checking Compatibility Between Jaeger and Backends

Upgrading Jaeger is not just swapping a container tag. Jaeger v2 comprises multiple components built on the OpenTelemetry Collector, storage extensions, Query APIs, and backends such as Elasticsearch, OpenSearch, Cassandra, Kafka, Prometheus, or ClickHouse. Each component has its own version lifecycle, configuration, and compatibility requirements. A new Jaeger binary may start up cleanly yet still fail to write spans, read traces, run dependency aggregation, or query RED metrics if the backend, schema, or accompanying components are incompatible.

Release notes tell you what changed between versions, but they do not automatically produce a complete compatibility matrix for your entire system. Before upgrading, cross-check Jaeger release notes, storage documentation for the exact target version, backend versions, schemas/index templates, protocols, exporters/receivers, and deployment methods. The findings must be recorded as a verifiable matrix, backed by staging evidence and a rollback plan.

This lesson shows how to read release notes by component, identify compatibility boundaries, build a compatibility matrix per backend, check configuration and schema changes, test the upgrade in staging, roll out step by step, and verify post-upgrade operation. The goal is to make decisions based on concrete evidence rather than assuming two nearby versions must be compatible.

## Learning Objectives

After this lesson, you will be able to:

- Identify the exact Jaeger version, image digest, and packaged components.
- Read release notes to locate breaking changes, deprecations, bug fixes, and dependency updates.
- Distinguish compatibility across binary, configuration, protocol, schema, and backend layers.
- Build a Jaeger/backend matrix for Elasticsearch, OpenSearch, Cassandra, Kafka, Prometheus, and ClickHouse.
- Check changes in index templates, mappings, keyspaces, topics, metrics, and the Remote Storage API.
- Distinguish changes requiring configuration edits from changes requiring data migration.
- Inspect the OpenTelemetry Collector components included in the Jaeger distribution.
- Design staging tests for ingest, read-by-ID, search, dependencies, and SPM.
- Select appropriate rollout, canary, and rollback strategies.
- Collect evidence to confirm a successful upgrade and detect regressions.

## 1. Compatibility Consists of Multiple Separate Contracts

When saying “Jaeger is compatible with the backend,” clarify which contract is meant. A Jaeger version may connect to Elasticsearch yet still be incompatible with an old index template; or it may read traces yet fail to write due to changes in Bulk API behavior, authentication, or mappings.

There are at least six layers to verify:

| Layer | Compatibility Question | Examples |
|---|---|---|
| Binary/runtime | Does the Jaeger image run on the target platform and architecture? | Linux architecture, Go runtime, container base |
| Component/configuration | Do receivers, exporters, processors, and extensions still exist, keep their names, and keep their schemas? | OTLP receiver, Kafka exporter, Jaeger storage extension |
| Protocol/API | Do both sides understand the same protocol and message format? | OTLP Protobuf, Kafka encoding, Remote Storage gRPC |
| Storage schema | Does Jaeger read/write the right schema and index template? | Elasticsearch mappings, Cassandra keyspace, ClickHouse tables |
| Backend version | Is the database version within the supported range of the Jaeger release? | Elasticsearch/OpenSearch/Cassandra version |
| Operations/deployment | Are charts, operators, migration jobs, credentials, and networking compatible? | Helm values, Kubernetes probes, TLS/auth |

~~~mermaid
flowchart TB
    J["Jaeger release"] --> C["Collector components / config"]
    J --> Q["Query APIs / storage adapters"]
    C --> P["OTLP / Kafka / gRPC protocols"]
    Q --> P
    P --> B["Backend versions"]
    B --> S["Schema / index / topic"]
    D["Helm / Operator / manifests"] --> J
    D --> B
    S --> R["Read / Search / Aggregation"]
    R --> V["Verified compatibility"]
~~~

A successful TCP check proves only that network connectivity works. A clean startup log proves only that the process can start. Compatibility is confirmed only when the required operations actually work against representative versions and data.

### Do Not Collapse All Compatibility Types into One Column

For example, Jaeger Query might read traces from an old backend, while a new dependency job writes dependency links in a different structure. Or Jaeger Collector receives OTLP normally, while a Kafka Ingester uses a different encoding and cannot decode messages. Therefore, the compatibility matrix must track write, read, search, aggregation, and migration separately.

## 2. Identify Actual Versions Before Reading Release Notes

Do not start from the tag you think is running. Retrieve the version from deployed workloads and record image digests.

Information to collect:

- Jaeger version for each role: Collector, Query, Ingester, all-in-one, or Remote Storage.
- Running image tag and image digest.
- Helm chart, operator, or deployment package version.
- Versions of packaged or external OpenTelemetry Collector components.
- Backend version and build/vendor distribution.
- Storage schema/index template/keyspace version if applicable.
- Kafka topic encoding, consumer groups, and producer/receiver component versions.
- Query API, gRPC/Protobuf, and Remote Storage API versions.
- Any plugins or custom storage adapters.

Example checks in an environment with the Jaeger CLI:

~~~bash
jaeger --version
jaeger components
~~~

If running in Kubernetes, verify both the actual image and digest:

~~~bash
kubectl -n observability get pods -o wide
kubectl -n observability get deploy,statefulset -o yaml
kubectl -n observability get pods -o jsonpath='{range .items[*]}{.metadata.name}{" "}{range .status.containerStatuses[*]}{.image}{" "}{.imageID}{"\n"}{end}{end}'
~~~

Namespace and workload names in the examples should be replaced for your environment. Image tags can be overwritten or mutable; digests provide stronger evidence of the running image contents.

### Jaeger v2 and OpenTelemetry Collector Components

Jaeger v2 is built on the OpenTelemetry Collector framework. Certain receivers, exporters, processors, or extensions may come from Collector core or Contrib. The fact that a component exists in upstream Collector does not mean it is included in your running Jaeger distribution.

Before upgrading:

1. Run `jaeger components` on the target binary/image.
2. Compare the component list with your current configuration.
3. Verify which components are built into the distribution.
4. Check component names, supported signal types, and configuration structures.
5. Validate the configuration with the exact target binary.

Do not copy a configuration from full Collector Contrib into Jaeger if that component is not packaged in the Jaeger image. Likewise, do not assume a component with the same name keeps identical options across versions.

## 3. Read Release Notes Systematically

Read the release notes for the target version and all intermediate versions if upgrading across multiple minor/major releases. Do not read only the “Features” section; critical changes often appear under bug fixes, dependencies, configuration, storage, and deployment.

### Look for Key Change Categories

| Release Note Category | What to Look For | Potential Impact |
|---|---|---|
| Breaking changes | Changed APIs, config, schemas, or behavior | Requires config updates or migration |
| Deprecations | Components/fields/endpoints scheduled for removal | Requires migrating to new options |
| Storage changes | Indexes, mappings, schemas, queries, TTL | Affects existing data and readability |
| Collector changes | Renamed receivers/exporters/processors or changed semantics | Affects ingest and delivery guarantees |
| Query/UI changes | APIs, filters, auth, UI config | Affects users and integrations |
| Dependency updates | Elasticsearch client, Kafka client, OTel Collector | Affects protocol and backend compatibility |
| Security fixes | TLS, auth, CVEs, permission behavior | May require config or policy updates |
| Performance changes | Batching, queues, indexing, concurrency | Requires re-benchmarking |
| Bug fixes | Prior bugs causing trace loss or wrong results | May change observable metrics |

### Process for Reading Each Release

1. Identify the official source for the release tag.
2. Read the summary and upgrade notes.
3. Search all entries for keywords such as storage, backend, schema, migration, config, breaking, deprecated, Kafka, Elasticsearch, OpenSearch, Cassandra, ClickHouse, Prometheus, OTLP, and security.
4. Open linked issues/PRs when release notes are terse.
5. Document which changes apply to your active roles.
6. Document which changes do not apply to your current topology.
7. Link every conclusion to release notes, documentation, or test evidence.

### Distinguish “New Feature” from “Supported”

A release may add a new connector or storage adapter without that component being ready for all production workloads. Look for statuses such as stable, experimental, deprecated, or unsupported. If the documentation marks a backend as experimental, preserve that exact status in the matrix and require additional testing.

Do not infer that a feature present in the binary is automatically production-supported or has a full migration path.

## 4. Identify Authoritative Release Notes and Documentation

Prioritize sources in order:

1. Release notes/changelog for the exact Jaeger tag.
2. Upgrade/migration guide for the exact version.
3. Storage documentation for the exact version.
4. Component documentation for the exact Collector component.
5. Backend vendor compatibility/release documentation.
6. Corresponding Helm chart/operator release notes.
7. Upstream issues/PRs for under-documented behavior.

Documentation labeled “latest” may describe a newer version than the one you are upgrading to. When recording the compatibility matrix, store the URL and the exact documentation version consulted, not just a generic URL.

### Separate Official Facts from Assumptions

Each conclusion should be tagged with a status:

- **Confirmed:** explicitly stated in official documentation or verified in staging tests.
- **Conditional:** compatible when enabling a specific option or executing a specific migration.
- **Unverified:** insufficient evidence; requires testing or vendor confirmation.
- **Unsupported:** documentation confirms non-support or the component was removed.
- **Experimental:** implementation exists, but support status is limited.

Do not fill in “compatible” merely because the backend version is newer or a connection succeeds.

## 5. Build a Compatibility Matrix

A good matrix shows current version, target version, constraints, and evidence. Do not use a single cell to represent all operations.

Template:

| Component | Current Version | Target Version | Conditions | Status | Evidence |
|---|---|---|---|---|---|
| Jaeger | 2.x.y | 2.x.z | Release notes/config migration | Confirmed/Conditional | URL + test |
| Elasticsearch | 8.x.y | 8.x.z | Jaeger support matrix, index mapping | Unverified | Docs + staging |
| OpenSearch | 2.x.y | 2.x.z | Adapter and index template | Confirmed | Docs |
| Cassandra | 4.x.y | 4.x.z | CQL schema, TTL, driver | Conditional | Schema test |
| Kafka | 3.x.y | 3.x.z | Protocol, encoding, client | Confirmed | Producer/consumer test |
| Prometheus | 2.x.y | 3.x.z | PromQL API, SPM metric names | Unverified | Query test |
| Helm chart | x.y.z | x.y.z | Values schema and image refs | Conditional | Chart notes |

Version numbers in the table are illustrative placeholders, not claims that those version pairs are supported. Fill in real environment versions and verification sources before approving the plan.

### Operation Matrix by Backend

In addition to the version matrix, record the status of each operation:

| Backend | Write | Read by ID | Search | Dependencies | SPM Metrics | Migration |
|---|---|---|---|---|---|---|
| Elasticsearch | Test bulk/write mode | Test trace lookup | Test service/tag/time | Test dependency links | Direct query or metrics backend | Index/template/alias |
| OpenSearch | Test bulk/write mode | Test trace lookup | Test service/tag/time | Test dependency links | Direct query or metrics backend | Index/template/alias |
| Cassandra | Test CQL writes | Test trace lookup | Test index/tag search | Dependency job | Separate metrics backend | Schema/keyspace |
| Kafka | Producer acknowledgement | Not Query storage | Not Query search | Not where Query reads graph | Not default SPM metrics backend | Topic/encoding/offset |
| ClickHouse | Test insert path | Test Query adapter | Test supported filters | Check specific feature | Check release | Table/materialized views |
| Prometheus | Metrics ingest | Does not read traces | PromQL queries | Does not store raw dependency graph | Test RED metrics | Metric names/labels |

Kafka is listed separately because it serves as a buffer/message broker in the pipeline, not a backend that Jaeger Query searches for traces. Prometheus is also listed separately because it typically serves SPM metrics rather than raw trace storage.

## 6. Checking Elasticsearch and OpenSearch

Elasticsearch and OpenSearch share similar APIs but are separate products and release streams. Do not treat matching version numbers or shared Bulk API support as proof of full compatibility.

Items to verify:

- Which backend versions the Jaeger storage adapter supports in the target release.
- Packaged Elasticsearch/OpenSearch client and protocol/API compatibility.
- Index templates and mappings created or required by Jaeger.
- Index prefix, alias, shard, and replica settings.
- Bulk API behavior, item-level failures, and maximum content length.
- Authentication, TLS, certificate validation, and service account permissions.
- Refresh interval and translog durability.
- Rollover, ILM/ISM, retention, and index cleanup.
- Query behavior across service, operation, tags, duration, and time range.
- Dependency links and SPM metrics backend.

### Index Templates and Mappings

A new Jaeger release may add fields, modify mappings, or change index templates. Upgrading Jaeger while keeping an old template may cause write mapping rejections or prevent Query from searching by new fields.

Procedure:

1. Export current templates/mappings.
2. Record the list of indices, aliases, and data streams.
3. Compare against templates required by the target release.
4. Check field type and analyzer changes.
5. Determine whether migration requires reindexing or applies only to new indices.
6. Test writing new traces and reading old traces in staging.
7. Confirm rollover/aliases still point to the right indices.

Do not delete old indices to “clean up” after an upgrade. If reindexing is required, plan capacity, duration, read/write aliases, and rollback separately.

### Write Mode and Delivery

Jaeger Elasticsearch/OpenSearch storage may use sync or async write modes depending on version/configuration. Release notes may change defaults, batching, or error handling. Check:

- Sync/async semantics.
- Bulk requests and item-level responses.
- Poison-pill handling.
- Exporter queue and retries.
- Backend translog durability.
- Search visibility after refresh.

Do not check only that Jaeger starts and writes a single span. Test bulk failures, mapping rejections, and backend restarts to verify acknowledgement and retry still meet requirements.

### Do Not Replace Elasticsearch with OpenSearch Just by Changing the Endpoint

Even though the APIs are similar, index templates, mappings, plugins, security configurations, and version support can differ. If switching engines, treat it as a separate backend migration rather than a routine Jaeger upgrade step.

## 7. Checking Cassandra

Cassandra compatibility depends on backend version, CQL behavior, driver, schema, and topology.

Items to check:

- Cassandra version and protocol version.
- Packaged Jaeger Cassandra adapter/driver.
- Keyspace and table schemas.
- Replication strategy and replication factor.
- Datacenter name and consistency level.
- Trace TTL, dependencies TTL, and compaction window.
- Authentication, TLS, and network policy.
- Secondary indices for service, operation, and tags.
- Schema migration and rollback approach.

### Schema Migration

A Jaeger release may alter tables, columns, or indices. Inspect the schema setup tool/job for the exact Jaeger release and compare with the current schema. Do not run schema-creation commands from the new version on production without reading migration notes and testing on a data copy.

The plan must answer:

- Is the migration backward-compatible with the old binary?
- Must writes pause during migration?
- Are new tables or data backfills required?
- Can old and new Query run concurrently?
- Can the rollback binary read the new schema?
- Is a keyspace backup or snapshot required before migration?

### TTL and Compaction

Changing TTL can cause old traces to expire earlier or persist longer than expected. Changing compaction strategies/windows affects I/O and storage load. Verify actual values in the live schema rather than looking only at Jaeger YAML; the schema may have been created earlier and does not automatically update with new config.

## 8. Checking Kafka

Kafka sits on the ingest path when Collector publishes traces and Ingester consumes them. Compatibility means more than the broker accepting connections.

Check:

- Broker version and supported protocol range.
- Kafka exporter/receiver component versions.
- Topic names, partition counts, replication factor, and retention.
- Producer and consumer encodings.
- Message size limits and compression.
- SASL/TLS mechanisms and ACLs.
- Consumer group ID, offset reset policy, and rebalance behavior.
- Delivery guarantees and retry semantics.
- Consumer lag after rollout.

### Encoding and Protocol

If Collector writes OTLP Protobuf, Ingester must read the same encoding. An upgrade may change component versions or config structure. Check both producer and consumer from the exact target distribution, not just the broker.

### Offsets and Mixed-Version Rollout

When upgrading Collector before Ingester or vice versa, verify message format and receiver/consumer compatibility during the mixed-version phase. Do not assume every Jaeger release can concurrently read the same topic without changes.

Before rollout:

1. Record topic configs and consumer group offsets.
2. Record partition counts and retention.
3. Verify producer/consumer encodings.
4. Test old producer → new consumer.
5. Test new producer → old consumer if planning to run mixed versions.
6. Confirm offsets do not reset unexpectedly.
7. Monitor lag and record replay.

If documentation does not confirm mixed-version support, test only in staging and use a rollout with a safe rollback path.

## 9. Checking Prometheus and SPM

Jaeger Service Performance Monitoring can source RED metrics from the SpanMetrics Connector and a Prometheus-compatible backend, or use Elasticsearch/OpenSearch direct metrics querying depending on supported configuration.

When upgrading Jaeger or Collector, check:

- SpanMetrics Connector version and component config.
- Metric names, suffixes, and units.
- Dimensions/labels such as service, operation, span kind, and status code.
- Histogram bucket layout.
- Prometheus scrape endpoints and target labels.
- Query PromQL/API compatibility.
- Jaeger normalization options.
- Query `storage.metrics` references and UI Monitor config.

A metric name or label change can leave the Monitor tab empty even while trace search still works. Before upgrading, save several representative PromQL queries and their results; after upgrading, re-run the same queries to compare.

Do not assume a compatible Prometheus version is sufficient. Verify both the time-series schema produced by SpanMetrics Connector and the metrics Jaeger Query actually queries.

## 10. ClickHouse, Badger, Memory, and Custom Storage

### ClickHouse

If release documentation marks ClickHouse as experimental, preserve that status in the compatibility matrix. Check backend version, table schemas, materialized views, insert behavior, query adapter, and migration. Do not assume that because ClickHouse has strong SQL aggregation capabilities, every Jaeger Query operation is supported.

### Badger

Badger is embedded local storage. Compatibility checks must cover the filesystem, volume permissions, local store schema, and the ability of the new process to read data written by the old process. Due to single-node limitations, distributed backend scale-out procedures do not apply.

### Memory

Memory storage has no persistent data to migrate. Upgrades/restarts drop traces in RAM. This is normal backend behavior, not a regression, if the environment uses memory storage only.

### Custom Remote Storage

With Remote Storage API v2, verify the protobuf/gRPC contract and implemented backend services:

- `TraceService` for writing traces.
- `TraceReader` for reading traces.
- `DependencyReader` for reading the dependency graph.

Check for changes in protos, generated stubs, TLS/auth, timeouts, and error mapping. If a new Jaeger release adds fields/services or changes semantics, the custom backend must be built and tested accordingly. Do not check only TCP ports or gRPC health; run read/write/dependency tests with the exact target Jaeger client.

## 11. Validating Configuration Before Upgrade

Jaeger v2 uses Collector YAML configuration. A renamed field, moved component, or changed default can render old configs invalid or alter runtime behavior.

Procedure:

1. Back up config files and all referenced Secrets/ConfigMaps.
2. Validate config using the target binary/image.
3. Inspect the component list.
4. Compare effective config, not only source YAML files.
5. Check for deprecated or unrecognized fields.
6. Check environment variables and expansion.
7. Verify extensions are enabled under `service.extensions`.
8. Verify receivers/exporters/processors are wired into the right pipelines.
9. Verify storage backend names in exporters and Query references.
10. Verify TLS, auth, bind addresses, and ports after changes.

Example:

~~~bash
jaeger components
jaeger validate --config ./jaeger.yaml
~~~

Commands must run against the exact Jaeger image/binary of the target version. A config validating against the current binary does not prove it is valid for the new binary.

### Checking Changed Defaults

A release can change defaults without failing config validation. Examples:

- Write mode.
- Sampling behavior.
- Queue size and retry.
- Minimum TLS version.
- Metrics dimensions.
- Retention/TTL defaults.
- UI feature flags.
- Health/management endpoint bind addresses.

If config omits explicit values, behavior can change across versions. For defaults critical to durability, security, and data retention, declare values explicitly after verifying target release semantics.

## 12. Planning Data and Schema Migration

Not every upgrade requires migrating raw traces. However, schemas or index templates may change and require preparation.

Migration classification:

| Change Type | Example | Handling Approach |
|---|---|---|
| Config-only | Field renamed or block moved | Update config, validate, and roll out |
| Additive schema | New field/index added | Verify old data compatibility and template |
| Breaking schema | Changed mapping or table structure | Migration job, reindex, or backfill |
| Protocol change | Changed encoding or gRPC proto | Check mixed-version and upgrade in order |
| Retention change | Changed TTL/ILM | Recalculate data expiry and storage capacity |
| Backend replacement | Elasticsearch to OpenSearch | Separate data migration/copy and cutover |
| Experimental backend | ClickHouse schema change | Staging migration, backup, and support verification |

### Backup Before Migration

Depending on the backend, backups may include:

- Elasticsearch/OpenSearch snapshots.
- Cassandra snapshots or keyspace backups.
- ClickHouse backups/table snapshots using backend mechanisms.
- Kafka topic retention/replication and offset inventory.
- ConfigMaps, Secret references, and image digests.
- Helm values/operator custom resources.

A backup is valuable only if a restore has been tested. Check the snapshot repository, permissions, encryption, and expected restore duration. A “green” snapshot that has never been restored is not complete recovery evidence.

### Rollback and Forward-Only Schemas

Some schema migrations cannot be rolled back simply by reverting the image tag. If the old binary cannot read the new schema, rollback must use snapshot/restore or a dual-compatibility strategy. Before running a migration, determine whether it is backward-compatible, forward-compatible, or irreversible.

If a schema change cannot be safely rolled back, separate the migration into an independently approved change with a tested restore plan.

## 13. Testing Staging Against Real Operations

Staging should match production in major/minor backend version, schema, index templates, auth/TLS, network policies, and topology as closely as possible. Use synthetic or anonymized data.

### Minimum Test Suite

| Test Group | Scenario | Expected Verification |
|---|---|---|
| Startup | Start all Jaeger roles with target image | No component/config errors |
| Ingest | Send OTLP gRPC and HTTP | Receiver/exporter record success |
| Write failure | Temporarily make backend unavailable | Retry/error/backpressure follow policy |
| Read by ID | Query a known Trace ID | Complete spans and parent-child |
| Search | Service, operation, tag, duration, time | Accurate results and acceptable latency |
| Dependencies | Read aggregated graph | Job/backend/query compatible |
| SPM | Request/error/duration metrics | Monitor shows data and correct labels |
| Kafka | Produce, consume, rebalance, and replay | Encoding/offsets/lag behave properly |
| Auth/TLS | Invalid token, invalid cert, valid user | Access blocked/allowed properly |
| Retention | Old and new traces | TTL/ILM unchanged unexpectedly |
| Recovery | Restart Jaeger/backend | Data durable and Query works |

### Before-and-After Comparison

Save a standard query suite before upgrading:

- Trace ID lookup.
- Search by service and operation.
- Search by tag.
- Trace with errors.
- Trace with many spans.
- Trace with cross-service parent-child.
- Dependency graph.
- Monitor RED metrics.

After upgrading, re-run the same queries with the same time range and filters. Compare trace counts, span counts, query latency, error rates, and metric results. Any discrepancy must be explained rather than automatically treated as a regression or success.

## 14. Upgrading by Role and Topology

Jaeger can be deployed all-in-one or split into Collector, Ingester, Query, and Remote Storage. The upgrade method depends on topology and release-specific guidance.

Before rollout, list roles and dependencies:

| Role | Input/Output | What to Verify |
|---|---|---|
| Collector | OTLP → storage or Kafka | Receiver/exporter/config compatibility |
| Ingester | Kafka → trace storage | Encoding, offset, storage write semantics |
| Query | HTTP/gRPC → trace/metrics storage | Read compatibility, API/UI/auth |
| Dependency job | Trace storage → dependency data | Schema, date window, and output format |
| Remote Storage | gRPC clients ↔ custom backend | Protobuf/API contract |
| All-in-one | Ingest + query + storage | All components share image/config |

### Mixed-Version Window

When upgrading role by role, old and new versions may coexist for a period. Do this only if release notes/documentation permit mixed-version interaction.

Check specifically:

- New Collector → old Ingester.
- Old Collector → new Ingester.
- New Query → current storage schema.
- Old Query → post-migration schema if rollback is needed.
- New dependency job → old dependency store.
- New Remote Storage client → old server or vice versa.

Do not assume protobuf/gRPC is always backward-compatible at the application level. Adding fields may remain wire-compatible, but changing semantics, service names, or required behavior can still break integration.

### Sequential Rollout

Follow the order prescribed in the release upgrade guide for that exact version. If documentation does not specify one, examine dependencies between roles and pick an order proven in staging. Do not apply a single generic order across every Jaeger release and backend.

With Kafka, watch mixed-version producer/consumer compatibility and offsets. With schema migrations, decide whether migration happens before or after rollout. With Query, verify that the new backend and index template still allow reading old data during the rollout window.

## 15. Canary and Progressive Rollout

A canary tests the new image against a slice of traffic or trace group before replacing all workloads.

A strategy may include:

1. Deploy a canary Collector with the target image and new config.
2. Route a slice of synthetic or selected traffic.
3. Write to a test backend or separate namespace/index if isolation is required.
4. Compare accepted/refused spans, exporter errors, and latency.
5. Deploy a canary Query pointing to staging/read-only production storage per policy.
6. Run standard verification queries.
7. Scale out replica groups incrementally once thresholds pass.
8. Keep the old version and rollback path ready during the observation window.

A canary should not write concurrently into production storage if schema migration has not been verified. If two versions create incompatible mappings on the same index, the canary can corrupt the shared index. Separate the index/backend or prove write compatibility first.

### Stop-Rollout Criteria

Define thresholds before starting:

- Startup/config errors increase.
- OTLP refused spans or storage exporter errors increase.
- Kafka consumer lag rises continuously.
- Query error rate or latency exceeds thresholds.
- Trace ID/Span ID counts miss compared to the manifest.
- Dependencies/SPM disappear.
- Index mapping rejections or Cassandra write timeouts increase.
- Authentication/TLS failures appear.
- CPU, memory, disk, or queue saturation exceeds limits.

If thresholds are breached, halt rollout expansion and transition to the defined rollback/mitigation procedure.

## 16. Rollback Plan

Rollback must cover the Jaeger binary, config, schema, and backend. Simply reverting the image tag may not suffice.

A rollback plan must document:

- Prior image digest for each role.
- Prior ConfigMap/Secret versions.
- Prior Helm values/operator resources.
- Storage schema/index template state.
- Kafka topic/consumer group offsets.
- Dependency data and SPM metrics state.
- Backup/snapshot restore path.
- DNS/Service routing or canary traffic switch.
- Approvers and rollback triggers.

### Difficult Rollback Scenarios

- Schema migration dropped fields required by the old binary.
- New index template wrote documents that old Query cannot read properly.
- Cassandra schema changed in a backward-incompatible way.
- Kafka consumer group offsets were reset or committed past unstored records.
- Backend version was upgraded and does not support in-place downgrade.
- Custom Remote Storage API changed its contract.

If backend downgrade is unsupported, rolling back Jaeger may require keeping the new backend with a compatible adapter/client, or restoring snapshots into a new cluster. Verify this before upgrading.

### Rollback Must Not Lose New Traces

During rollback, preserve Kafka retention and do not delete queues/topics. If switching Collector/Ingester back, verify consumer offsets and duplicate behavior. If data was already written to the new backend, ensure old Query can read it or follow an appropriate migrate/restore plan.

## 17. Post-Upgrade Monitoring

After rollout completes, maintain an observation window long enough to cover peak traffic, batch aggregations, and key retention/rollover events.

Monitor:

- Jaeger startup warnings and deprecated component warnings.
- OTLP accepted/refused spans.
- Storage write latency, errors, and retries.
- Kafka producer errors, consumer lag, and rebalances.
- Elasticsearch/OpenSearch bulk failures, shard health, refresh, and disk.
- Cassandra timeouts, compaction backlog, and dropped mutations.
- Query API latency/error rate.
- Search results and trace completeness.
- Dependency graph freshness.
- SPM metrics availability and label cardinality.
- CPU, memory, goroutines, queue size, and restart count.
- TLS/authentication failures and unauthorized access.

### Periodic Smoke Tests

After rollout, automatically send a synthetic trace with a known Trace ID and verify:

1. Collector receives the trace.
2. The trace is stored in the backend.
3. Query finds the Trace ID.
4. The trace has complete spans.
5. Search by service/operation works.
6. Dependencies/SPM still show data if enabled.
7. No exporter errors or storage rejections occur.

Smoke tests must use a dedicated service/tenant and non-sensitive data. Clean up test data per retention policy rather than resetting production indices.

## 18. Compatibility Matrix Template for Change Reviews

Use the template below in upgrade tickets. Fill in actual values and documentation links before deployment:

~~~text
Change ID:
Current Jaeger version:
Target Jaeger version:
Current image digest:
Target image digest:
Deployment package / chart:
Upgrade guide reviewed:

Component inventory:
- Collector:
- Query:
- Ingester:
- Remote Storage:
- Dependency jobs:
- OTel Collector components:

Backend inventory:
- Elasticsearch / OpenSearch:
- Cassandra:
- Kafka:
- Prometheus:
- ClickHouse:
- Custom storage:

Compatibility checks:
- Binary/runtime:
- Config/component:
- Protocol/API:
- Backend version:
- Schema/index/template:
- Authentication/TLS:
- Retention/rollover:
- Query/search:
- Dependencies/SPM:
- Mixed-version window:

Migration:
- Required schema changes:
- Required config changes:
- Backup/snapshot:
- Restore test:
- Rollback compatibility:

Staging evidence:
- Startup:
- Ingest:
- Read by Trace ID:
- Search:
- Dependencies:
- SPM:
- Kafka:
- Failure/recovery:
- Performance:

Decision: Confirmed / Conditional / Unverified / Unsupported
Approver:
Rollback trigger:
~~~

Do not approve a change while critical fields remain Unverified without explicit risk acceptance or a verification plan.

## 19. Lab Exercise: Reading Release Notes and Checking Compatibility

Objective: build a compatibility matrix for a Jaeger upgrade in a staging environment.

### Phase A — Inventory

1. Record the Jaeger version, image digest, and roles.
2. Record backend versions, schema/index state, and topic configuration.
3. Record chart/operator version.
4. Record custom components and Remote Storage API version.
5. Save current configs, Secret references, and effective ports.

### Phase B — Release Notes

1. Choose the Jaeger target release.
2. Read release notes for every intermediate version that must be traversed.
3. Identify breaking changes, deprecations, and storage changes.
4. Cross-check the Collector component list.
5. Cross-check backend compatibility documentation.
6. Mark items as Confirmed, Conditional, Unverified, and Unsupported.
7. Identify required schema/config migrations.

### Phase C — Staging

1. Restore a snapshot or provision a test backend at the corresponding version.
2. Run schema migrations if required by the release.
3. Validate configuration with the Jaeger target binary.
4. Start each role according to your topology.
5. Send synthetic traces.
6. Test read-by-ID and search.
7. Test dependency aggregation and SPM if used.
8. Test storage outage/retry and Kafka lag if applicable.
9. Compare results against baseline.

### Phase D — Rollout and Rollback Rehearsal

1. Select a canary role/replica.
2. Apply the upgrade order from the release documentation.
3. Monitor stop-rollout thresholds.
4. Test rollback in staging.
5. Confirm the old binary can read the post-migration schema.
6. If downgrade is unsupported, test snapshot restore into a separate cluster.
7. Finalize the compatibility matrix and change review.

Expected outcome: clear evidence for each compatibility layer, documented migration conditions, and a tested rollback plan.

## 20. Pre-Approval Upgrade Checklist

- [ ] Actual versions and digests verified for all Jaeger roles.
- [ ] Release notes and upgrade guides read for the target and all intermediate versions.
- [ ] Breaking changes and deprecations reviewed.
- [ ] Component list checked for the target Jaeger v2 distribution.
- [ ] Configuration validated using the target binary.
- [ ] Elasticsearch/OpenSearch/Cassandra/Kafka/Prometheus/ClickHouse versions verified.
- [ ] Trace storage, Kafka buffer, and SPM metrics backend distinguished.
- [ ] Schemas, index templates, keyspaces, topics, and metric names checked.
- [ ] Migrations and backward/forward compatibility determined.
- [ ] Authentication, TLS, and permissions checked.
- [ ] Chart/operator compatibility checked.
- [ ] Ingest, read-by-ID, search, dependencies, and SPM tested.
- [ ] Failure/recovery and delivery semantics tested.
- [ ] Query/write latency benchmarked with a representative workload.
- [ ] Backups taken and restores tested.
- [ ] Mixed-version rollout verified if required.
- [ ] Canary criteria and rollback triggers defined.
- [ ] Owners assigned for monitoring and approval.
- [ ] Compatibility matrix and evidence saved in the change record.

## Conclusion

Reading release notes is the starting point of an upgrade, not final proof of compatibility. Jaeger v2 has distinct contracts across its binary, Collector components, config, protocols, storage adapters, backend versions, schemas, and deployment packages. Build a compatibility matrix per operation—write, read, search, and aggregation; verify indices/schemas/topics/metrics/APIs in staging; and only then proceed with canary and rollout according to the exact version's upgrade guide. A safe plan requires restore-tested backups, stop thresholds, rollback accounting for both schema and data, and post-upgrade smoke tests by Trace ID.

## References

- [Jaeger — Releases and Changelog](https://github.com/jaegertracing/jaeger/releases)
- [Jaeger v2.23 — Upgrade and Deployment](https://www.jaegertracing.io/docs/2.23/deployment/)
- [Jaeger v2.23 — Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Jaeger v2.23 — Storage Backends](https://www.jaegertracing.io/docs/2.23/storage/)
- [Jaeger v2.23 — Architecture and APIs](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2.23 — Kafka Buffer](https://www.jaegertracing.io/docs/2.23/storage/kafka/)
- [Jaeger v2.23 — Data Durability and Delivery Guarantees](https://www.jaegertracing.io/docs/2.23/deployment/delivery-guarantees/)
- [OpenTelemetry Collector — Components](https://opentelemetry.io/docs/collector/components/)
- [Elasticsearch — Breaking Changes](https://www.elastic.co/guide/en/elasticsearch/reference/current/breaking-changes.html)
- [OpenSearch — Release Notes](https://opensearch.org/docs/latest/version-history/)
- [Apache Cassandra — Release Notes](https://cassandra.apache.org/doc/latest/cassandra/release_notes/)
- [Apache Kafka — Upgrade Guide](https://kafka.apache.org/documentation/#upgrade)
- [Prometheus — Release Notes](https://prometheus.io/docs/prometheus/latest/release/)
