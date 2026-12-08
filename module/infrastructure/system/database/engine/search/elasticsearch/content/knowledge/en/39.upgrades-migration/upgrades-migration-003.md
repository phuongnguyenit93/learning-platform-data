# Backups and Rehearsing Upgrades on Representative Data

Upgrading Elasticsearch affects data, mappings, plugins, node configurations, and how applications connect. A backup is only valuable if it can be restored; an upgrade plan is only trustworthy once rehearsed in an environment and on data sufficiently similar to production.

This lesson belongs to the **Upgrades and Migration** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. We will prepare snapshots, verify restore capability, build a rehearsal environment from representative data, run through the upgrade procedure, and define how to roll back if results fail to meet requirements.

## 1. Objectives of a Rehearsal

A rehearsal should answer four questions:

1. Can a complete snapshot be created and confirmed error-free?
2. Can data and required metadata be restored into an isolated environment?
3. Can the target version read the data, mappings, data streams, and application configurations in use?
4. Can the upgrade, post-upgrade validation, and rollback procedures complete within the allowed time window?

Do not stop at verifying that the snapshot API returns success. The rehearsal must continue through restore, querying data, checking ingest, testing applications, and measuring recovery time.

Distinguish between two goals:

- **Restore rehearsal:** take a snapshot from the source system and restore it into a test cluster. The goal is to verify the repository, snapshot, compatibility, and data completeness.
- **In-place upgrade rehearsal:** stand up a test cluster at the source version from a snapshot, then upgrade that cluster along the planned path. The goal is to test every upgrade step, plugins, node configs, and post-upgrade cluster behavior.

Restoring a snapshot directly into a newer-version cluster is useful for verifying snapshot and data compatibility. However, it does not replace rehearsing a rolling upgrade or full-cluster restart if production will use one of those strategies.

## 2. Selecting Representative Data

Rehearsal data must represent production structure and workload. Taking a handful of simple documents is rarely enough to expose upgrade issues.

A representative dataset should include:

| Component | What to Preserve in the Rehearsal Environment |
|---|---|
| Scale | Document counts, total index size, shard sizes, and data growth rate close to production |
| Mappings | `text`, `keyword`, numeric, `date`, `nested`, `object`, multi-fields, and dynamic mappings |
| Analyzers | Standard and custom analyzers, tokenizers, char filters, synonyms, and stop words in use |
| Queries | Realistic Query DSL, aggregations, sorting, pagination, scripts, and runtime fields |
| Vectors | Vector mappings, dimensions, similarity, and vector queries if used by the application |
| Data lifecycle | Index templates, component templates, aliases, data streams, ILM policies, and rollover |
| Pipelines | Ingest pipelines, processors, enrich policies, and dependent data |
| Integrations | Client versions, Spring Data Elasticsearch, connectors, Logstash, Beats, or read/write apps |
| Operations | Node counts, node roles, replica counts, shard allocation, security, and plugins |

If production data contains personal or confidential information, anonymize it or generate synthetic data. Anonymization must preserve characteristics important for testing, such as text length distribution, missing-field ratios, cardinality, value frequencies, document sizes, and time distribution. Replacing everything with an overly simplistic dataset can produce false-positive rehearsal results.

Record the origin and timestamp of the captured data, source Elasticsearch version, index count, document count, storage size, shard count, and special fixtures included. This information enables comparisons across rehearsals.

## 3. Pre-Backup Prerequisite Checks

Before creating a snapshot, collect cluster state and confirm that primary shards to be backed up are healthy.

```http
GET /_cluster/health
GET /_cat/nodes?v
GET /_cat/indices?v&expand_wildcards=all
GET /_cat/shards?v
GET _nodes/plugins
GET /_migration/deprecations
```

These APIs inspect cluster health, nodes, indices, shards, plugins, and deprecated features. The deprecation endpoint may be absent or behave differently depending on version; use the API corresponding to your source Elasticsearch version.

Before creating a snapshot, confirm:

- The cluster is `green`, or has an explicitly explained `yellow` state with no missing primary shards.
- No abnormal shard recoveries or relocations are occurring that would heavily impact backup duration.
- Repository capacity is sufficient for the new snapshot and retained snapshots.
- The repository is accessible from all required nodes.
- Target indices, data streams, and feature states to back up have been identified.
- Installed plugins have versions compatible with the target Elasticsearch version.
- Deprecation warnings, legacy APIs, old settings, and legacy clients have been recorded.
- Copies of node configurations, certificates, secure settings, and deployment metadata are stored safely.

Snapshots can run while the cluster continues receiving writes. However, do not assume writes occurring after snapshot start are included in that snapshot. When final data synchronization is needed for cutover, plan a write freeze, pause ingest streams, or use an appropriate sync mechanism.

## 4. Configuring a Snapshot Repository

Elasticsearch does not save snapshots to arbitrary local paths on the machine running commands. You must first register a supported snapshot repository.

The example below uses a filesystem repository in a lab environment:

```json
PUT /_snapshot/upgrade-lab
{
  "type": "fs",
  "settings": {
    "location": "/mnt/es-snapshots/upgrade-lab",
    "compress": true
  }
}
```

For an `fs` repository, the path must reside within `path.repo` configured on the relevant Elasticsearch nodes. The directory must be mounted or shared so nodes access the same repository. Changing `path.repo` typically requires updating node configuration and restarting nodes according to the running version's procedure.

In production, you can use object storage or storage platforms supported by Elasticsearch, such as S3, Azure, or Google Cloud Storage. These repositories may require corresponding plugins and credential configuration via secure settings or the platform's secret manager. Never hardcode access keys, passwords, or tokens in Markdown files, test scripts, or source repositories.

After registering the repository, ask Elasticsearch to verify access:

```http
POST /_snapshot/upgrade-lab/_verify
```

The verify API checks that nodes can access the repository. If it fails, inspect read/write permissions, mounts, `path.repo`, plugins, and authentication settings. Do not continue the rehearsal until the repository is verified.

Do not modify files inside the snapshot directory directly. Elasticsearch manages repository metadata and internal blobs; manually copying, renaming, or deleting files can corrupt the repository. Manage snapshots via the Snapshot API or Snapshot Lifecycle Management (SLM).

## 5. Creating a Pre-Upgrade Snapshot

Explicitly choose the indices and data streams to back up. For a full backup, decide whether to include global state and feature states in the snapshot.

Example creating a synchronous snapshot for convenient verification in a lab:

```json
PUT /_snapshot/upgrade-lab/pre-upgrade-2026-11-29?wait_for_completion=true
{
  "indices": "products-*,orders-*,logs-*",
  "ignore_unavailable": false,
  "include_global_state": true
}
```

Notable parameters:

- `indices`: list of indices or data streams to include in the snapshot. Avoid broad wildcards without verifying exactly what will be selected.
- `ignore_unavailable: false`: causes the operation to fail if a requested index does not exist or is unavailable, preventing incomplete backups due to typos.
- `include_global_state: true`: includes global cluster state in the snapshot. Global state can contain cluster settings, templates, ingest pipelines, and related metadata.
- `wait_for_completion=true`: waits for the API to finish before returning. For large snapshots, run asynchronously and poll status rather than keeping a single request open too long.

If the system uses data streams, confirm all protected data streams are included in the snapshot. For security, transforms, machine learning, or other feature states, determine the required feature states based on the running version's documentation. Do not assume `include_global_state` covers all specialized system data.

After creation, inspect snapshot metadata:

```http
GET /_snapshot/upgrade-lab/pre-upgrade-2026-11-29
GET /_snapshot/upgrade-lab/pre-upgrade-2026-11-29/_status
```

Consider a snapshot satisfactory only when its state is `SUCCESS`, failed shards equal 0, and the index/data stream list matches the plan. If the snapshot state is `PARTIAL` or shards failed, investigate the root cause and take a clean snapshot before proceeding.

Snapshots are incremental: subsequent snapshots can reuse segments already present in the repository. Therefore, you cannot estimate storage size merely by summing the index sizes of each snapshot. Manage retention via SLM or delete snapshots via API while preserving enough snapshots for your recovery policy.

A successful snapshot alone does not prove recoverability. Restoring in an isolated environment is a mandatory test.

## 6. Restoring a Snapshot into the Rehearsal Environment

The lab environment must be isolated from production. Never let real applications write to test indices, never share production endpoints, and never let two clusters write to the same repository.

When the lab cluster needs to read a repository created by the source cluster, register the repository in read-only mode where appropriate:

```json
PUT /_snapshot/upgrade-lab
{
  "type": "fs",
  "settings": {
    "location": "/mnt/es-snapshots/upgrade-lab",
    "readonly": true
  }
}
```

Replace the example path with the actual repository location accessible to the lab cluster. For object storage repositories, use the proper repository type and lab credentials. If multiple clusters access one repository, only one cluster may have write access; other clusters should access it in read-only mode per Elasticsearch guidelines.

Restore index data into the lab cluster:

```json
POST /_snapshot/upgrade-lab/pre-upgrade-2026-11-29/_restore
{
  "indices": "products-*,orders-*,logs-*",
  "ignore_unavailable": false,
  "include_global_state": false
}
```

In this example, we restore only indices and do not apply global state onto the lab cluster. This is a safe choice when the lab has its own node configuration. If you also need to rehearse cluster metadata, use a disposable cluster and test restoring global state there; that operation can overwrite existing settings, templates, and metadata.

If restoring into a cluster with colliding index names, handle conflicts properly via the Restore API. You can close or delete target indices where appropriate, or rename indices in the request using `rename_pattern` and `rename_replacement`. Never delete an index just to make restore succeed without confirming which environment owns that index.

After restore, monitor cluster health and shard state:

```http
GET /_cluster/health
GET /_cat/indices?v&expand_wildcards=all
GET /_cat/shards?v
```

Wait for primary shards to become active and verify replicas are allocated according to lab configuration. A lab cluster smaller than production may leave replicas unassigned; document this difference explicitly so it is not mistaken for data loss.

## 7. Verifying Data After Restore

Do not stop at seeing indices appear in `_cat/indices`. Verify document counts, structure, and query behavior.

Start with document counts:

```http
GET /products-*/_count
GET /orders-*/_count
GET /logs-*/_count
```

Compare results with counts recorded before the snapshot. If indices were changing during the snapshot, account for the capture window and subsequent writes.

Next, check mappings and settings of critical indices:

```http
GET /products-*/_mapping
GET /products-*/_settings
GET /_alias
GET /_index_template
GET /_component_template
GET /_ingest/pipeline
GET /_ilm/policy
```

Some metadata depends on global state or feature states. If not restored during the index data restore, verify and restore them using your lab's separate procedure.

Create a smoke test query suite covering key application flows:

- `match` and `match_phrase` on text fields.
- `term` and filters on `keyword` fields.
- `range` on dates and numbers.
- Aggregations used for reporting.
- Sorting and pagination.
- `nested` queries, scripts, or runtime fields if used.
- Vector search if indices contain vector fields.
- Aliases and data streams referenced by applications.
- Ingest pipelines when indexing a test document.

Example verification query on a product index:

```json
POST /products-*/_search
{
  "size": 5,
  "query": {
    "bool": {
      "filter": [
        { "term": { "status": "active" } },
        {
          "range": {
            "updated_at": {
              "gte": "2025-01-01T00:00:00Z"
            }
          }
        }
      ]
    }
  },
  "sort": [
    { "updated_at": "desc" },
    { "product_id": "asc" }
  ]
}
```

Replace the example fields with the application's actual mappings and conditions; `product_id` must be a field with doc values, typically mapped as `keyword`. The goal is to rerun critical queries recorded in the source environment and compare ID sets, total counts, ordering, or aggregation structures against business requirements.

Do not compare absolute `_score` values between two versions as the sole pass/fail criterion. Changes to Lucene, analyzers, shard statistics, or scoring algorithms can shift scores. Evaluate relevance using a defined evaluation query set, ensuring key documents appear and ordering meets product commitments.

## 8. Building an Environment for Upgrade Rehearsal

To rehearse an in-place upgrade, build a lab cluster at the source version. Restore the snapshot into this cluster, apply configurations and plugins closely matching production, and then execute the planned upgrade path.

Components that should match or have explicitly documented differences:

- Source and target Elasticsearch versions.
- Node counts, node roles, and discovery configuration.
- Plugins and plugin versions.
- JVM, OS, container image, and heap settings.
- TLS, authentication, authorization, and secure settings.
- Index templates, component templates, ingest pipelines, ILM, and aliases.
- Application versions, Java clients, and Spring Data Elasticsearch.
- Search and ingest load during the rehearsal.

Matching production node counts or hardware is not strictly required if lab cost is prohibitive. However, when scaling down, record the impact on shard recovery time, shard distribution, heap, disk, and throughput. Compatibility findings remain valuable, but upgrade durations in a small lab cannot be used directly as production downtime commitments.

Before starting, confirm the upgrade path from the current version to the target version. Some major version transitions require passing through an intermediate version. Rolling upgrade rules, node compatibility limits, and index creation version requirements change per release. Follow the official upgrade matrix for both source and target versions; do not assume you can jump straight to any version.

Check deprecations before upgrading, update compatible plugins, and plan client upgrades. Indices created in very old versions may require reindexing into new indices before upgrading. Identify those indices early rather than waiting until the target cluster refuses to open them.

## 9. Running Through the Upgrade Procedure

A rehearsal script needs start times, step owners, continue gates, and stop criteria. For example:

| Phase | Actions | Pass Criteria |
|---|---|---|
| Preparation | Check health, snapshots, plugins, deprecations, and clients | Restorable snapshot exists; no unresolved blockers |
| Lab setup | Provision source-version cluster and restore data | Indices, shards, and data can be verified |
| Upgrade | Execute planned rolling upgrade or full restart | Nodes reach target version; cluster converges |
| Data verification | Compare counts, mappings, settings, aliases, and data streams | No missing indices or critical structures |
| Application verification | Run queries, ingest, and business workflows | No critical compatibility errors |
| Performance measurement | Run representative workload | Latency and throughput within thresholds |
| Rollback drill | Rehearse defined recovery procedure | Service recovered within target RTO |

If using rolling upgrades, upgrade nodes strictly in the order and compatibility boundaries supported by the version's documentation. Before each node, check shard allocation and cluster state. After each node or group, confirm the node joined the cluster, shards recovered, and no new errors appeared in logs. Do not proceed to the next node while the cluster is in an unsafe state.

If using a full-cluster restart, document the shutdown and startup order, how quorum is preserved, and what to do if a node fails to return. Do not apply rolling upgrade instructions to an upgrade path whose documentation requires a full restart or an intermediate step.

During the rehearsal, record:

- Start and end timestamps for each phase.
- Ingest pause duration and application unavailability window.
- Node startup time, shard recovery duration, and time to return to `green`.
- CPU, heap, garbage collection, disk, and network metrics.
- Search latency, indexing throughput, rejected requests, and client errors.
- Deprecation logs, plugin errors, mapping errors, and query errors.
- Any manual steps discovered outside the runbook.

## 10. Testing Applications and Clients

Elasticsearch server is not the only component needing an upgrade. Java clients, Spring Data Elasticsearch, Spring Boot, connectors, and integration libraries may have their own compatibility requirements.

In the lab, run applications using the client version planned after the upgrade. Test these flows:

1. Connecting, authenticating, and verifying access permissions.
2. Reading indices, aliases, and data streams.
3. Creating and updating documents.
4. Executing repository queries, custom queries, and aggregations.
5. Sending bulk requests and handling per-item errors.
6. Sending documents through ingest pipelines.
7. Handling timeouts, retries, circuit breakers, and server errors.
8. Closing clients and rebuilding connection pools when endpoints change.

If the application uses Spring Data Elasticsearch, verify that Spring Boot and Spring Data manage a Java client version compatible with target Elasticsearch. Do not bump a single library manually while bypassing Spring Boot's BOM or dependency management. Use integration tests against a container running the target version to validate mappings and repositories on a real server.

Pay special attention to less frequent but critical features: bulk indexing, scroll or `search_after`, PIT, vector queries, security roles, alias rollovers, and script-generated queries. A smoke test with a single simple query will not cover these paths.

## 11. Rollback Plan

Elasticsearch upgrades have no simple node downgrade operation. Do not assume you can reinstall old binaries onto an upgraded cluster and keep using the new data path.

A rollback plan typically relies on a pre-upgrade snapshot and rebuilding a cluster on the old version compatible with that snapshot. Basic steps:

1. Preserve the pre-upgrade snapshot and confirm the repository remains accessible.
2. Retain configs, certificates, secure settings, plugins, and deployment definitions from the source version.
3. If the upgrade fails, isolate the target cluster to prevent uncontrolled writes.
4. Provision a new cluster at the source version in a recovery environment.
5. Restore the pre-upgrade snapshot and verify data.
6. Point applications back to the recovered cluster after verifying connectivity and permissions.
7. Ensure writes occurring after the snapshot timestamp are handled per the agreed strategy.

There is a critical point regarding post-cutover writes: the pre-upgrade snapshot does not contain changes made after it was taken. If applications already wrote to the target cluster, reverting to the source cluster can lose those new writes. The plan must explicitly define write freezes, dual-write, replay from an event source, or another sync mechanism. If no sync mechanism exists, state the potential data loss window and obtain business-owner sign-off before cutover.

Do not use a snapshot created by a newer Elasticsearch version to restore into an older version. Restore capability depends on the snapshot's creation version and the target version; snapshots generally restore only to the same version or newer within supported compatibility limits. Therefore, the pre-upgrade snapshot is the critical recovery point for the source cluster.

Do not delete the old cluster or source snapshot immediately after cutover. Keep them for a defined observation window until metrics stabilize and service owners sign off on the result.

## 12. What Snapshots Do Not Replace

Snapshots protect Elasticsearch data and optionally some metadata. They are not a backup of the entire deployment environment.

Back up or manage separately:

- Node configuration files such as `elasticsearch.yml`, JVM options, and service/container definitions.
- Elasticsearch keystore and secure settings.
- TLS certificates, private keys, CAs, and external auth configs.
- Plugin binaries and plugin versions.
- Deployment scripts, IaC, orchestration, firewalls, and network policies.
- Repository credentials and object storage access permissions.
- Application configs, secrets, client certificates, and endpoints.
- Dashboards, saved objects, or Kibana resources via a version-appropriate backup procedure.
- External source-of-truth data and event replay systems.

Do not store secrets directly in snapshot runbooks or training documents. Store them in a secret manager and verify access during the rehearsal.

## 13. Measuring Results and Setting Acceptance Criteria

Before the rehearsal, service owners must define acceptance thresholds. Do not write only "cluster runs" as the success criterion.

A results table may include:

| Metric | Source Value | Lab Result | Criterion |
|---|---|---|---|
| Total documents per index | Recorded pre-snapshot | Measured post-restore | Differences explained |
| Key mappings and settings | Saved baseline | Compared post-upgrade | No mandatory config lost |
| Restore duration | N/A | Measured in lab | Meets target RTO |
| Upgrade duration | N/A | Measured in lab | Fits maintenance window |
| Cluster convergence time | N/A | Measured in lab | Within operational threshold |
| Search latency | Workload baseline | Measured post-upgrade | Does not exceed agreed threshold |
| Indexing throughput | Workload baseline | Measured post-upgrade | Meets expected load |
| Application errors | Baseline | Measured post-upgrade | Zero critical errors |
| Rollback result | Defined procedure | Actual duration | Recovered within RTO |

RPO is the maximum acceptable data loss measured in time; RTO is the maximum acceptable time to restore service. Periodic snapshots can create a data loss window equal to the interval between the snapshot and the incident, plus unsynchronized writes. Choose a snapshot frequency and replay workflow matching your RPO.

If the lab is smaller than production, note which measurements can be extrapolated and which require retesting on production-like resources. Shard recovery time depends heavily on shard size, bandwidth, node count, and storage speed.

## 14. Rehearsal Checklist

Use the following checklist to confirm key steps:

- [ ] Source version, target version, and supported upgrade path identified.
- [ ] Deprecations, plugins, and client compatibility checked.
- [ ] Indices, data streams, mappings, templates, pipelines, and ILM recorded.
- [ ] Snapshot repository registered and verified successfully.
- [ ] Snapshot status is `SUCCESS` with zero failed shards.
- [ ] Required global state and feature states identified.
- [ ] Snapshot restored into an isolated lab cluster.
- [ ] Counts, mappings, settings, aliases, and smoke test queries verified.
- [ ] Lab cluster topology and config are sufficiently representative.
- [ ] Rolling upgrade or full restart procedure rehearsed.
- [ ] Applications and clients ran integration tests against the target version.
- [ ] Search latency, indexing throughput, and recovery times measured.
- [ ] Rollback plan and post-cutover writes rehearsed.
- [ ] Node configs, keystore, certificates, and plugins backed up separately.
- [ ] Service owner reviewed results and confirmed acceptance criteria.

## 15. Recommended Practice Workflow

A repeatable workflow for every upgrade:

1. Collect the source cluster baseline and select representative data.
2. Check the repository, permissions, and snapshot configuration.
3. Create a clearly named, timestamped snapshot.
4. Confirm snapshot status, shards, and metadata.
5. Restore the snapshot into an isolated lab environment.
6. Run queries, aggregations, ingest, and data structure checks.
7. Build a lab cluster at the source version and rehearse the exact upgrade path.
8. Run integration tests with the client planned for the target version.
9. Measure timings, performance, errors, and RPO/RTO compliance.
10. Rehearse rollback from the source snapshot and handling of post-cutover writes.
11. Update the runbook based on actual issues encountered and store results as a baseline for next time.

An upgrade is ready only when data is restorable, applications work on the target version, performance meets acceptance thresholds, and the operations team has practiced recovery. A successful snapshot is the starting point of the process; restoring and rehearsing are what prove the service is protected.
