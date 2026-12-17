# Planning Upgrades for Query, Ingester, and Collector Based on Compatibility Requirements

Jaeger v2 can run in multiple roles from the same binary or container image: collector ingests traces, ingester reads spans from Kafka and writes to storage, and query serves the search API and UI. When roles are deployed as separate workloads, operations teams can upgrade each group according to compatibility needs without replacing the entire system at once.

Upgrade planning must start from component compatibility contracts and data state. If a release contains no compatibility-breaking changes, the upgrade order of Jaeger components does not matter. If a release introduces protocol changes between components, Jaeger documentation recommends upgrading from the end of the ingestion pipeline backward: **query first, ingester next if Kafka is used, and collector last**. This ensures receiving components run the new version before upstream sending components are upgraded. If a release modifies storage schemas, separate preparation or migration steps may be required before upgrading components.

This article explains how to build a version matrix, evaluate release notes, determine upgrade ordering, test Kafka and storage, roll out on Kubernetes, monitor post-upgrade, and prepare rollback.

## 1. Understand Each Component Role in Jaeger v2

Jaeger v2 is distributed as a single primary binary or container image. YAML configuration determines whether a process runs as all-in-one, collector, query, or ingester. When operating Jaeger v2, therefore, distinguish the **Jaeger binary/image release** from the **roles enabled in configuration**.

| Role | Responsibility | Input | Output or Dependency |
| --- | --- | --- | --- |
| Collector | Receives traces from apps, runs pipeline, forwards spans | OTLP/gRPC, OTLP/HTTP, or configured receivers | Storage exporter or Kafka exporter |
| Ingester | Reads spans from Kafka and writes to storage backend | Kafka topic and consumer group | Storage backend |
| Query | Serves API and UI to search, load, and display traces | HTTP/gRPC query requests | Storage backend |
| All-in-one | Combines collector and query in one process | OTLP and query requests | Configured storage backend |

Collector and Query are stateless components; trace state lives in the datastore. Ingester in a Kafka architecture also processes records from topics and writes to the backend. Kafka can act as a durable queue between collector and storage, absorbing brief outages or decoupling ingest rates from backend write throughput. However, Kafka does not replace long-term storage and does not eliminate the need to monitor consumer lag, retention, and replay capability.

Path with Kafka:

~~~mermaid
flowchart LR
    APP[OpenTelemetry App] -->|OTLP| C[Collector]
    C -->|Kafka exporter| K[(Kafka topic)]
    K -->|Kafka receiver| I[Ingester]
    I -->|Storage exporter| S[(Trace storage)]
    S --> Q[Query]
    Q --> UI[Jaeger UI / API]
~~~

Path without Kafka:

~~~mermaid
flowchart LR
    APP[OpenTelemetry App] -->|OTLP| C[Collector]
    C -->|Storage exporter| S[(Trace storage)]
    S --> Q[Query]
    Q --> UI[Jaeger UI / API]
~~~

During planning, confirm precisely which model is running. If Kafka is not used, there is no Ingester in the pipeline and no need to include Ingester in the upgrade schedule.

## 2. Rules for Choosing Upgrade Order

Jaeger Deployment documentation describes two cases:

- When a release has no breaking changes, the upgrade order of individual Jaeger components does not matter.
- When breaking changes exist, the safest order starts from the end of the ingestion pipeline: Query first, then Ingester if Kafka is used, and Collector last.

The reason is that components receiving data or communicating downstream need to run the new version first so they understand new protocols or formats when upstream components upgrade. For example, Query is upgraded first so it is ready to read data under new behavior; Ingester is upgraded before Collector in Kafka setups so it can process data published by the new Collector.

Recommended order:

~~~mermaid
flowchart TD
    A{Does release have breaking changes?}
    A -->|No| B[Choose order per operational plan]
    A -->|Yes| C[Upgrade Query]
    C --> D{Kafka / Ingester used?}
    D -->|Yes| E[Upgrade Ingester]
    D -->|No| F[Upgrade Collector]
    E --> F
    B --> G[Verify each role and storage]
    F --> G
    G --> H[End-to-end smoke test]
~~~

Do not apply this order mechanically to every change. Release notes may issue more specific guidance, especially when storage migrations, message format changes, API changes, Kafka protocol changes, or backward-compatibility requirements apply. Guidance specific to the target release always overrides general rules.

### 2.1. When Does Order Not Matter?

If release notes confirm no compatibility-breaking changes between components and no mandatory storage migration, pick a rollout order suited to your environment: upgrade Query first to limit user-facing risk, upgrade Collector first to address OTLP changes, or roll out in canary groups. Regardless of order, keep configuration and storage compatible.

### 2.2. When Must You Upgrade Query → Ingester → Collector?

Use this order when release notes identify protocol or inter-component contract changes and provide no different custom order. When Kafka is used, Ingester sits as the consumer between Collector and storage; upgrade Ingester before Collector so it understands messages emitted by the new Collector. Upgrade Query first so the endpoint of the read path is ready for new formats or APIs.

Without Kafka, skip the Ingester step. The breaking-change order becomes Query first, Collector second, unless release notes specify otherwise.

## 3. Build a Version Matrix Before Making Changes

Do not begin by editing image tags in Deployments. First record current versions, target versions, digests, roles, configs, backends, and dependencies. A version matrix makes all co-compatible pieces visible.

### 3.1. Current-State Inventory Table

| Item | Information to Record |
| --- | --- |
| Current Jaeger release | Exact version of running binary/image |
| Target Jaeger release | Desired version and corresponding release notes |
| Image digest | Actual digest of each image or custom build |
| Roles | Query, Ingester, Collector, all-in-one |
| Configuration | ConfigMap/Secret revisions, config file checksums, and flags |
| Storage | Backend type, version, schema/index/keyspace, and retention |
| Kafka | Broker version, topics, partitions, replication, ACLs, consumer groups |
| Protocol | OTLP receivers, Kafka message contract, and query APIs to check |
| Kubernetes | Cluster version, chart version, Deployment strategy, and HPA |
| Customizations | Custom components, OCB manifest, plugins, and internal patches |

Do not rely solely on tags in YAML. Check running images on every Pod, including `imageID`/digest, to spot incomplete prior rollouts or replicas still on older versions.

### 3.2. Component Compatibility Matrix

Use a dedicated table to record current and target relationships:

| Component | Current Version | Target Version | Contracts to Verify | Order on Breaking Change |
| --- | --- | --- | --- | ---: |
| Query | Fill running release | Fill target release | Query API, storage reader, schema/index | 1 |
| Ingester (if using Kafka) | Fill running release | Fill target release | Kafka receiver, message format, consumer behavior, storage writer | 2 |
| Collector | Fill running release | Fill target release | OTLP receiver, processors/exporters, Kafka exporter or storage writer | 3 |
| Storage backend | Fill current version | Fill target version if changing | Schema, index template, mapping, API, TLS/auth | Per migration guide |
| Kafka | Fill broker version | Keep or target new version | Protocol compatibility, topic/ACL/retention/partition | Per Kafka upgrade plan |

Fill in real values; do not write `latest`, `stable`, or `same as production`. If a component is absent from your architecture, mark `N/A` and state why. Jaeger version and storage version are two independent axes; do not infer backend support solely from Jaeger's version number.

### 3.3. Record Compatibility Evidence

Every compatibility conclusion should cite evidence:

- Release notes for the target Jaeger version.
- Deployment/Upgrade guide for the same release.
- Storage backend documentation and schema migration guide.
- Kafka documentation for broker/protocol/consumer behavior.
- Source tag or builder manifest if using a custom Jaeger distribution.
- Validation and smoke test results on the intended image digest.

If evidence cannot be found for a version pair, mark `UNKNOWN` and test in staging. Do not flip `UNKNOWN` to `COMPATIBLE` simply because two versions start up.

## 4. Read Release Notes and Classify Changes

Before every upgrade, read release notes for all versions between current and target, not only the final version. A breaking change may be introduced in an intermediate release and affect upgrading to a newer version.

Change classification:

| Change Type | Examples | Planning Action |
| --- | --- | --- |
| Non-breaking | Bug fixes, performance tuning, optional metrics | Validate config and smoke test; component order flexible |
| Inter-component protocol | Message or API change across Collector, Ingester, Query | Follow release-stated order; typically Query → Ingester → Collector |
| Storage schema | Changed mappings/indices/templates or data structures | Execute prep/migration steps per guide before upgrading components |
| Configuration | Renamed fields, removed old fields, changed defaults | Update ConfigMaps and validate schema with target binary |
| Component/distribution | Added, removed, or changed dependencies in custom builds | Check component inventory and builder manifest |
| Runtime/dependency | New Go, OS, architecture, or Kubernetes requirement | Verify image platform and environment prerequisites |
| Security | Changed TLS/authentication or required permissions | Update Secrets, certificates, ACLs, and test connectivity |

A single release can include multiple change types. Log each change and map it to affected components or dependencies. If storage schemas change, do not assume Query/Ingester/Collector ordering resolves migration automatically.

## 5. Check Query Compatibility with Storage

Query reads traces from the storage backend and serves the API/UI. When upgrading Query, check:

- Whether the storage backend version falls within the target Jaeger release's supported range.
- Whether Query's storage extension uses the correct logical backend and endpoint.
- Whether schema/index mappings are already compatible with the new Query.
- Whether Query API or response fields changed in ways affecting dashboards, clients, or automation.
- Whether Query requires new index templates, aliases, migrations, or backend permissions.
- If read replicas exist, whether replication lag and consistency affect newly written traces.

Do not point the new Query at production storage before completing required schema migration steps. If release notes require index prep or migration first, execute it in an approved change window with backups and a recovery plan.

After upgrading a Query canary:

1. Check startup logs and readiness.
2. Look up old traces written prior to the upgrade.
3. Look up newly ingested traces.
4. Open span details and inspect attributes/events.
5. Run queries by service, operation, time range, and Trace ID.
6. Monitor latency, API errors, and storage read errors.

If the new Query returns unusual results, determine whether it is an intended behavioral change, an index issue, or a compatibility bug before upgrading the next component.

## 6. Check Ingester and Kafka Compatibility

Ingester exists only in the Collector → Kafka → Ingester → storage pattern. It reads spans from Kafka topics and writes to the backend. Without Kafka, skip the Ingester upgrade step entirely.

Before upgrading Ingester, record:

- Kafka broker version and protocol compatibility.
- Topic names, partition counts, replication factor, and retention.
- Consumer group IDs and active consumer counts.
- Authentication, TLS, ACLs, and topic read permissions.
- Message format or encoding emitted by Collector's exporter.
- Storage schemas, write permissions, and connectivity from Ingester.
- Consumer lag, throughput, and replay capability.

### 6.1. Upgrade Ingester Before Collector on Breaking Changes

When release notes indicate protocol or message contract changes, upgrade Ingester before Collector. During transition, the old Collector continues emitting messages under the old contract; the new Ingester must continue reading them per the release's compatibility policy. Once the new Ingester is stable, upgrade Collector to start emitting under the new contract.

Do not assume every new Ingester can read every old message. Confirm the compatibility window in release notes or test mixed versions in staging.

### 6.2. Monitor Consumer Lag and Replay

During rollout, monitor:

- Consumer lag by topic/partition.
- Counts of messages read and written successfully.
- Retries, deserialization errors, and storage write failures.
- Rebalances and time for the consumer group to stabilize.
- Messages remaining within retention and risk of expiring before processing.

If Ingester stops for too long, Kafka retention may expire before all messages are processed. If topic partition counts change, evaluate impact on consumer assignment and ordering. Do not change topic format, partitioning, broker version, and Jaeger version simultaneously without a dedicated test plan.

### 6.3. Verify Kafka Permissions

Collector needs produce permissions on span topics. Ingester needs consume permissions on the topics and corresponding consumer group. Do not grant broad produce rights to unnecessary principals; if any arbitrary client can write to the topic, it can inject arbitrary spans into storage through Ingester. Protect Kafka ACLs, TLS, and credentials as part of your data boundary.

## 7. Check Collector Compatibility

Collector receives OTLP, runs receivers/processors, and exports data to Kafka or storage. Before upgrading Collector, check:

- Whether SDK/application exporters remain compatible with the new OTLP receiver and TLS/auth.
- Whether receiver protocols or ports changed.
- Whether used processors or exporters remain in the target Jaeger distribution.
- Whether YAML config has renamed or removed fields.
- Whether Kafka exporter emits the message contract supported by the new Ingester.
- Whether batch, queue, retry, and memory limiter defaults changed in ways affecting throughput.
- Whether sampling and propagation preserve desired behavior.

If using a custom distribution, confirm the component builder pins corresponding dependency versions. A component existing in OpenTelemetry Collector Contrib is not automatically present in the Jaeger image. Inspect the target image's component inventory and run validation if the binary provides a validate command.

After upgrading a Collector canary, send sample traces from a staging app and inspect receiver accepted, processor output, exporter success, Kafka publish, or storage write. Monitor rejected spans, export failures, queues, and ingest-to-query visibility delay.

## 8. Storage Schema Migration Is a Separate Workstream

Stateless Jaeger components do not mean storage needs no upgrade. Data and schemas live in the backend; a release may require creating new index templates, mappings, tables, or structures before new components use them.

Storage migration procedure:

1. Check release notes for storage breaking changes.
2. Identify backend, current schema/index version, and target.
3. Read migration guides specific to Elasticsearch, OpenSearch, Cassandra, or your active backend.
4. Determine whether migration is destructive, one-way, or requires downtime.
5. Take backups/snapshots and test restoring into an isolated environment.
6. Run migration/pre-upgrade jobs in exact order and tool version.
7. Verify new schemas/indices exist, permissions work, and legacy data remains readable.
8. Upgrade Query/Ingester/Collector in compatible order.
9. Monitor write/read errors and query both legacy and new traces.

Do not run migration commands merely because a command name appeared in another version's guide. Verify tool images, flags, and backend permissions before execution. If a migration is irreversible, rollback may require snapshot restore or a forward fix instead of merely reverting image tags.

## 9. Kubernetes Rollout Plan

### 9.1. Prepare Resources and Configuration

For each role Deployment, record:

- Image tag and digest.
- ConfigMap revision/checksum.
- Secret references and certificate expirations.
- Replicas, resource requests/limits, and HPA.
- Service selectors, ports, readiness/liveness, and termination grace period.
- PodDisruptionBudget, topology spread, and NetworkPolicy.
- Storage endpoints, Kafka topics/groups, and credentials.

Use verified image digests rather than relying solely on mutable tags. Even if collector, ingester, and query share one Jaeger v2 image, record the digest per Deployment to detect uneven rollouts.

### 9.2. Rollout Order with Breaking Changes

When release notes require safe ordering and Kafka is used:

~~~text
1. Complete storage prerequisites/migrations if required by the release.
2. Upgrade Query Deployment.
3. Verify Query reads both old and new data.
4. Upgrade Ingester Deployment.
5. Check Kafka consumers, lag, and storage writes.
6. Upgrade Collector Deployment.
7. Check OTLP ingest, Kafka publish, and end-to-end traces.
~~~

When Kafka is not used:

~~~text
1. Complete storage prerequisites/migrations if required by the release.
2. Upgrade Query Deployment.
3. Verify queries.
4. Upgrade Collector Deployment.
5. Check OTLP ingest and end-to-end traces.
~~~

If release notes confirm no breaking changes, you may adjust order to fit operational needs. Still, keeping per-step checks helps pinpoint failing components quickly and limits rollback blast radius.

### 9.3. Per-Deployment Rollout Example

Example commands to watch rollouts:

~~~bash
kubectl rollout status deployment/jaeger-query -n observability
kubectl rollout status deployment/jaeger-ingester -n observability
kubectl rollout status deployment/jaeger-collector -n observability
~~~

After updating image/config for each Deployment, check new Pods and `imageID`:

~~~bash
kubectl get pods -n observability \
  -o wide

kubectl get pods -n observability \
  -o jsonpath='{range .items[*]}{.metadata.name}{" "}{range .status.containerStatuses[*]}{.imageID}{"\n"}{end}{end}'
~~~

Deployment and namespace names are examples; substitute real names. If managed via Helm or GitOps, apply changes in the declarative source of truth and let the tool sync. Avoid patching live objects directly only to have controllers overwrite them.

## 10. Canary and Mixed-Version Testing

Canaries detect compatibility issues before upgrading all replicas. However, run mixed versions only when release notes or testing confirm versions can interoperate during transition.

A canary plan:

1. Upgrade one Query replica or canary Query deployment and route a subset of queries to it.
2. Test API/UI, Trace ID lookups, and legacy data.
3. Scale Query once results stabilize.
4. If using Kafka, upgrade one Ingester canary or consumer group in a way that avoids two consumer groups writing duplicate data unexpectedly.
5. Monitor consumer lag, message decoding, storage writes, and duplicate behavior.
6. Upgrade a Collector canary, route a slice of OTLP traffic, and verify the exporter contract.
7. Verify full traces, span counts, service dependencies, and visibility timing.
8. Scale each role once canaries meet criteria.

Do not let two versions write concurrently to storage if schema or index behavior is incompatible. Do not spin up an extra consumer group for canarying if that causes the same topic to be written twice into storage; understand consumer groups and partition assignment first.

## 11. Acceptance Criteria After Each Upgrade Step

Each role requires individual and end-to-end criteria:

| Role | Post-Upgrade Checks | Pass Criteria |
| --- | --- | --- |
| Query | Startup, health, API/UI, legacy trace lookup | No storage/schema errors; accurate results |
| Ingester | Kafka connection, consumer group, decode, storage write | Consumers stable, lag falling or nominal, no decode/write errors |
| Collector | OTLP receiver, processors, exporter | Spans accepted and exported; rejections/failures within thresholds |
| Storage | Schema, read/write, index visibility | Legacy data readable, new data writable and queryable |
| End-to-end | Send app request, look up Trace ID | Complete trace and spans appear within expected delay |

A smoke test should generate an identifiable request, record the Trace ID, send it via OTLP, confirm collector/ingester writes, and retrieve it via Query. With Kafka, confirm messages were consumed and storage writes succeeded before marking ingest healthy.

## 12. Monitoring During and After Rollout

Monitor per role instead of looking only at Deployment status:

| Group | Metrics or Logs | Signals Requiring Action |
| --- | --- | --- |
| Query | API 5xx, latency, timeouts, storage read errors | Queries failing or slowing post-upgrade |
| Ingester | Kafka consumer lag, rebalances, decode errors, write failures | Lag rising persistently or messages unprocessed |
| Collector | OTLP accepted/rejected, exporter errors, queue, memory | Spans rejected or export queues growing |
| Storage | Read/write latency, index/partition errors, disk, connections | Schema/API mismatch or backend saturation |
| Kubernetes | Restarts, OOMKilled, readiness, CPU throttling | Unstable Pods or resource exhaustion |
| End-to-end | Ingest-to-query delay, trace completeness | Traces delayed or missing spans |

Exact metric names depend on the Jaeger release and Collector components. Inspect the running binary's metrics endpoint and verify metric/label names before writing alerts. Do not assume a Collector Contrib metric exists in the Jaeger distribution.

Keep an observation window long enough to cover peak traffic and allow consumer backlogs to drain. Do not end rollout as soon as Pods turn Ready; confirm trace data flows through the entire pipeline.

## 13. Rollback and Rollback Limits

Rollback must be designed before upgrading. Record old image digests, ConfigMap/Secret revisions, chart versions, storage schema versions, and executed migration steps.

Component rollback can revert Deployments to old images/configs if schemas and protocols remain compatible. However, if a backward-incompatible storage migration was applied, swapping images alone will not let the old version read new data.

Cases to distinguish:

- **No storage migration:** binary/config rollback is possible per plan if release notes confirm backward compatibility.
- **Additive, backward-compatible migration:** rollback may be permitted, but verify through testing.
- **Breaking or destructive migration:** may require snapshot restore or a forward fix; do not blindly roll back by reverting tags.
- **Kafka topic/messages already contain new format:** older Ingester may not decode new messages; maintain compatibility windows or plan drain/replay per release notes.

Stop-rollout triggers must be defined upfront, such as Query 5xx exceeding SLO, rising Ingester decode errors, non-draining consumer lag, sustained Collector export failures, or sample traces failing to appear in Query. When triggered, freeze state, gather logs/metrics, and execute rollback/forward-fix per the approved runbook.

## 14. Example Version Matrix and Upgrade Plan

The table below is a template for real versions, not a statement that any pair is compatible:

| Item | Current | Target | Evidence / Action |
| --- | --- | --- | --- |
| Jaeger release | 2.x.a | 2.x.b | Release notes between versions; identify breaking changes |
| Query image | Digest A | Digest B | Query API and storage reader compatibility |
| Ingester image | Digest A | Digest B | Applies only if using Kafka; verify message contract |
| Collector image | Digest A | Digest B | OTLP, processors, exporter, and Kafka contract |
| Kafka broker | Version K | Keep K or target K2 | Kafka compatibility and broker upgrade plan |
| Storage backend | Version S | Keep S or target S2 | Supported versions, schema/index migration |
| Config revision | Hash C1 | Hash C2 | Validate with target binary |
| Kubernetes chart | Chart H1 | Chart H2 | Chart release notes independent of Jaeger image |
| Rollout order | — | Query → Ingester → Collector | When breaking changes require; omit Ingester if no Kafka |
| Rollback | Old digest/config | Tested | Verify storage migration and Kafka message compatibility |

Example plan for a release with changes between Collector and Ingester:

| Phase | Component Changed | Gate Before Proceeding |
| --- | --- | --- |
| 0 | Storage prerequisite | Backup/restore verified; schema migration passes |
| 1 | Query | Legacy trace queries succeed, API/UI stable |
| 2 | Ingester | Consumers decode old messages, storage writes succeed |
| 3 | Collector | OTLP accepts spans, emits messages compatible with new Ingester |
| 4 | End-to-end | New traces found, no unexpected missing spans |
| 5 | Closeout | Lag stable, errors low, rollback window closed per procedure |

If a release has no breaking changes, order can be adapted operationally. Still, staged gates help pinpoint failing components quickly and narrow rollback scope.

## 15. Pre-Upgrade Checklist

### Before Change

- [ ] Exact Jaeger release, image digests, and active roles verified.
- [ ] Release notes read for every version from current to target.
- [ ] Breaking changes categorized across Query, Ingester, Collector, and storage.
- [ ] Presence or absence of Kafka/Ingester confirmed.
- [ ] Kafka topics, partitions, consumer groups, ACLs, and retention recorded if used.
- [ ] Storage backend version, schema/index state, and migration prerequisites recorded.
- [ ] Component inventory and configuration checked against the target Jaeger release.
- [ ] Backups/snapshots taken and restore tested.
- [ ] Version matrix, stop criteria, and rollback plan documented.
- [ ] Configuration and upgrade tested in staging.

### During Rollout

- [ ] If required by breaking changes, Query upgraded first.
- [ ] If using Kafka, Ingester upgraded after Query and before Collector.
- [ ] Collector upgraded once receiving components are compatible.
- [ ] Do not alter Kafka, storage schemas, and Jaeger concurrently without a dedicated test plan.
- [ ] Monitor rollout status, Pod `imageID`, restarts, and readiness.
- [ ] Monitor Query errors, Kafka lag, Collector export failures, and storage latency.
- [ ] Send sample traces and verify end-to-end after each phase.

### Post-Rollout

- [ ] Query reads both legacy and new traces.
- [ ] Ingester processes Kafka topics stably with normal lag.
- [ ] Collector ingests OTLP and exports cleanly.
- [ ] No sustained schema, decode, or protocol errors.
- [ ] Dashboards, service dependencies, and sampling behavior verified.
- [ ] Version matrix and release records updated.
- [ ] Credentials, certificates, and configs reviewed per release.
- [ ] Rollback window closed after stability criteria are met.

## 16. Versioned References

- [Jaeger Deployment — 2.23](https://www.jaegertracing.io/docs/2.23/deployment/) — deployment roles, scaling, and component upgrade ordering on breaking changes.
- [Jaeger Architecture — 2.23](https://www.jaegertracing.io/docs/2.23/architecture/) — roles of collector, query, ingester, and the Kafka path.
- [Jaeger Configuration — 2.23](https://www.jaegertracing.io/docs/2.23/deployment/configuration/) — YAML configuration, pipelines, and extensions.
- [Jaeger Storage — 2.23](https://www.jaegertracing.io/docs/2.23/storage/) — backends and storage requirements.
- [Jaeger Downloads](https://www.jaegertracing.io/download/) — release binaries and container images.
- Release notes and migration notes for your target Jaeger release, Kafka broker, and deployed storage backend — used to identify specific breaking changes and migration steps.

A strong upgrade plan proves that every component pair and storage tier interoperates during the transition, not merely that the new image starts. By classifying breaking changes, preparing storage, following the Query → Ingester → Collector sequence when required, and verifying traces from OTLP to Query, operations teams can upgrade Jaeger v2 in observable, recoverable stages.
