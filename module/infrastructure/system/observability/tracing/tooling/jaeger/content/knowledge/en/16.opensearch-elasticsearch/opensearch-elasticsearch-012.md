# Archive Storage, Backup, and Index Restoration

Jaeger v2 can use Elasticsearch or OpenSearch as its trace storage backend. When long-term retention is required for incident investigations, protection against storage failures, or recovery from accidental deletions, operations teams must design archiving, backups, and restores together. These three functions are related yet serve distinct goals: archiving organizes older data for retention or on-demand access, backups create restorable copies, and restores bring required data and configuration back into a working cluster.

An Elasticsearch/OpenSearch snapshot is not equivalent to copying a live node's data directory. Snapshots are created by the backend through a snapshot repository and its own consistency mechanisms. Repositories may reside on object storage or shared filesystems. During restoration, you must identify the right Jaeger indices, metadata such as mappings and aliases, compatible backend versions, and Jaeger query configurations reading those indices.

This lesson belongs to the **OBSERVABILITY_TRACING_TOOLING_JAEGER** module. It explains distinguishing archives from snapshot backups, designing repositories, backing up indices and metadata, restoring safely, verifying data integrity, and running backup/restore workflows on Kubernetes.

## 1. How Archive, Backup, and Restore Differ

| Concept | Goal | Data form | How it is used |
|---|---|---|---|
| Archive | Retain historical data per policy or long-term investigation needs | Old indices, snapshots, or cold storage tiers | Queried directly if supported by backend, or restored on demand |
| Backup | Create restorable copies after failures, accidental deletes, or cluster outages | Snapshots in an independent repository | Used to restore indices, data, and optionally metadata |
| Restore | Bring a copy back into a cluster or another environment | Indices restored from a snapshot | Verified, then wired into the query path |
| Retention | Define how long data is retained | Policies by index, data, or snapshot | Deletes/expires on schedule |
| Replication | Maintain data copies across nodes or clusters | Replica shards or replication mechanisms | Increases availability; does not replace backups |

Replica shards are not backups. If someone accidentally deletes an index, the deletion replicates to all replicas. If misconfiguration or corruption damages data, replication propagates that corrupted state. An independent snapshot repository provides a recovery point separated from the live serving cluster.

Archiving is also not automatically a backup. An index rolled over to a cold tier can still be deleted by admin actions or cluster failures. A snapshot can serve as an archive, provided access paths, retention, permissions, and restore procedures are defined. If old traces must be searchable directly in the Jaeger UI, clarify whether archived data stays on the query path or requires restoration first.

### 1.1. Example Trace Lifecycle

An illustrative policy:

- Hot indices hold recent traces for frequent queries.
- Warm/cold indices hold older data at lower cost if the backend supports tiering.
- Daily snapshots write to an independent repository.
- Snapshots follow a separate backup retention schedule.
- Active indices are deleted per retention once snapshots/archives satisfy policy.
- When historical investigation is needed, restore snapshots into an isolated cluster or index namespace.

Do not treat illustrative intervals as Jaeger defaults. Index retention, snapshot retention, and archive query requirements must be aligned across service owners, platform, storage, and security teams.

## 2. What Does Jaeger v2 Store in Elasticsearch/OpenSearch?

Jaeger ingests spans over OTLP and writes data via the configured storage extension. With Elasticsearch/OpenSearch, trace data is typically organized into indices following the naming strategy and schema of the Jaeger storage implementation.

Depending on Jaeger version, storage plugin, and configuration, indices can cover spans, service/operation metadata, dependency data, or other metadata types. Do not assume index names or patterns from an older release always match your current deployment. Inspect actual indices on the cluster and storage documentation for your exact Jaeger release.

Before backing up, identify:

- Index patterns holding spans.
- Indices or metadata needed for service and operation lookups.
- Dependency data if stored separately.
- Aliases and data streams if used by the deployment.
- Index templates and component templates.
- Mappings, analyzers, and settings.
- Lifecycle policies such as ILM or ISM.
- Jaeger storage/query configuration, index prefixes, and versions.
- Security roles, repository credentials, and required plugin configurations.

Index snapshots typically carry the data and essential index metadata like mappings/settings/aliases of snapshotted indices. However, do not rely on index snapshots alone to replace cluster configuration management. Templates, lifecycle policies, security configs, plugins, and Jaeger configs should be backed up/managed separately or included deliberately in cluster state snapshots.

### 2.1. Identifying Actual Indices

List indices via the cat indices API:

~~~bash
curl -u "$ES_USER:$ES_PASSWORD" \
  "https://es.example.internal:9200/_cat/indices?v&s=index"
~~~

With OpenSearch, the API is similar:

~~~bash
curl -u "$OS_USER:$OS_PASSWORD" \
  "https://opensearch.example.internal:9200/_cat/indices?v&s=index"
~~~

In production, use secure authentication and TLS verification. Never expose passwords in shell history or store them in scripts. Commands using environment variables are illustrative; prefer secret managers or platform credential providers.

To locate Jaeger indices, filter by the actual prefix used by your deployment. Cross-check against Jaeger configuration and index aliases/templates. Never delete or snapshot using broad wildcards before confirming the pattern does not sweep in other applications' indices.

### 2.2. Inspecting Mappings and Aliases

Inspect mappings:

~~~http
GET /<jaeger-index-pattern>/_mapping
~~~

Inspect aliases:

~~~http
GET /_cat/aliases?v
~~~

Inspect settings:

~~~http
GET /<jaeger-index-pattern>/_settings
~~~

These calls verify index structure and alias relationships. Upon restore, mappings and aliases must match the Jaeger storage implementation. Never craft mappings from an old template; schemas can evolve between releases.

## 3. Designing a Snapshot Repository

Snapshots are the native backup mechanism of Elasticsearch/OpenSearch. A snapshot repository is where the backend stores snapshot metadata and segments. The backend manages consistency and incremental behavior; operators must never manually modify or delete files inside the repository.

Common repository types depending on product and plugins:

- Filesystem repository on a shared path mounted across all participating nodes.
- S3 or compatible object storage when plugins and access permissions are configured.
- Other repository providers supported by your backend and deployment version.

### 3.1. Filesystem Repository

For filesystem repositories, the path must be whitelisted in node config and point to shared storage. Every node participating in snapshot/restore must access the repository at the same path.

Node configuration example:

~~~yaml
path:
  repo:
    - /mnt/es-snapshots
~~~

After updating node config following cluster procedures, register the repository:

~~~http
PUT /_snapshot/jaeger-backup
{
  "type": "fs",
  "settings": {
    "location": "/mnt/es-snapshots/jaeger",
    "compress": true
  }
}
~~~

The repository path must sit inside an allowed `path.repo`. On Kubernetes, mount a shared PVC or shared filesystem across nodes as supported by the backend; never use a single pod's local filesystem as a shared repository across nodes.

### 3.2. S3/Object Storage Repository

Object storage repositories require the corresponding plugin installed on nodes, credentials supplied via the backend's secure mechanism, and least-privilege bucket permissions.

Items to confirm:

- Repository plugin matches exact product and version.
- Plugin is installed on every node participating in snapshot/restore.
- Bucket, region, endpoint, and encryption settings are accurate.
- Service account/role holds only required permissions.
- TLS and certificate validation are enabled.
- Repository uses bucket versioning or immutability if required.
- Object storage lifecycle rules do not delete segments still referenced by snapshot metadata.

Repository registration syntax may differ between Elasticsearch and OpenSearch as well as across plugins/providers. Never copy S3 config from one product to the other without checking documentation for the exact version.

### 3.3. Verifying the Repository

After registration:

~~~http
GET /_snapshot/jaeger-backup
POST /_snapshot/jaeger-backup/_verify
~~~

The verify API checks whether nodes can access the repository. If verification fails, inspect filesystem permissions, mounts, bucket policies, plugins, DNS, TLS, and credentials before scheduling backups.

Never treat a registered repository as proof that backups can be restored. Create test snapshots, verify completion status, and perform periodic restore drills.

## 4. Creating Snapshots for Jaeger Data

Snapshots can target specific indices or verified patterns. A snapshot should include all indices needed for consistent Jaeger queries.

Snapshot creation example:

~~~http
PUT /_snapshot/jaeger-backup/jaeger-2026-12-08?wait_for_completion=true
{
  "indices": "jaeger-span-*,jaeger-service-*",
  "ignore_unavailable": false,
  "include_global_state": false
}
~~~

Index names here are illustrative. Substitute actual deployment patterns after checking the index list. If Jaeger stores dependencies or metadata in separate indices, decide whether to include them in the same snapshot or back them up separately. Do not set `ignore_unavailable=true` if it could silently mask a missing critical index during backup.

The **include_global_state** property controls whether cluster state is included per backend support. Setting it `false` avoids accidentally overwriting cluster state on an active cluster; however, templates, persistent settings, and lifecycle policies must then be managed separately. If snapshotting global state, understand restore impacts and restore cluster state only under a controlled plan.

### 4.1. Inspecting Snapshots

Inspect a snapshot:

~~~http
GET /_snapshot/jaeger-backup/jaeger-2026-12-08
~~~

List all snapshots:

~~~http
GET /_snapshot/jaeger-backup/_all
~~~

Check status and shards:

~~~http
GET /_snapshot/jaeger-backup/jaeger-2026-12-08/_status
~~~

A completed snapshot should report success with no unexpected shard failures. Cross-check the snapshotted index list against your backup inventory. If a snapshot omits metadata or dependency indices needed by Jaeger, mark it incomplete for full Jaeger recovery.

### 4.2. Incremental Snapshots and Repository Integrity

Elasticsearch/OpenSearch snapshots generally reuse existing segments in the repository and write only new or changed data needed. Do not mistake incremental snapshots for permission to delete older files to reclaim space. Multiple snapshots share underlying repository data.

Delete old snapshots strictly via snapshot management APIs. Never delete segment files, metadata, or repository directories manually via filesystem/object-storage consoles. Direct file deletion can corrupt remaining snapshots.

### 4.3. Snapshotting During Active Ingestion

Native snapshots are designed to capture consistent backend copies while the cluster continues serving. However, a multi-index snapshot is not necessarily a single business-level transaction across all indices. If an application requires strict point-in-time synchronization across data types, evaluate snapshot timing, pause writes, or accept slight skew per requirements.

For Jaeger, a single trace may span multiple indices depending on storage structure. For accurate forensic recovery, snapshot related indices in the same run and record timestamps, cluster UUID, Jaeger version, and index inventory.

## 5. Archive: Retaining Older Data and Access Patterns

Archiving can be implemented in several ways depending on whether older data needs frequent queries or only on-demand restoration.

### 5.1. Keeping Older Indices on Lower-Cost Tiers

If your backend supports data tiers or index lifecycles, older indices can move to warm/cold tiers, lower replicas, or optimize storage within product capabilities. Jaeger Query can still access them while indices remain open and the backend supports that tier.

Check:

- Whether the tier supports Jaeger query workloads.
- How much query latency increases.
- Whether snapshot/restore is required prior to tier transitions.
- Whether index aliases and lifecycle policies remain valid.
- Whether query resources suffice when multiple users search old traces.

Do not assume Elasticsearch and OpenSearch share identical tier features, licenses, or configurations. Check versioned documentation and features enabled in your cluster.

### 5.2. Snapshot Archives

You can capture monthly or per-release snapshots, then delete hot-cluster indices per retention. Snapshots stay in the repository for on-demand restoration.

Advantages include lower hot-cluster operating costs and longer retention than primary indices. The trade-off is traces are not directly queryable in the Jaeger UI until restored to a cluster readable by the Query service.

Snapshot archives require accompanying metadata: data time range, index patterns, Jaeger version, backend version, schema/mappings, snapshot ID, and restore runbook. Without knowing which snapshot covers which time window, recovery slows down.

### 5.3. Searchable Snapshots or Searchable Archives

Some products/backends offer querying snapshots or cold-tier data without full restoration to hot storage. Availability depends on edition, plugins, backend version, and cluster configuration. Do not assume every OpenSearch or Elasticsearch deployment supports identical features.

If choosing searchable archives, evaluate query cost, latency, concurrency, caching, licensing, and behavior when the repository is unavailable. Test real trace lookups in Jaeger Query before treating it as a complete archive access path.

### 5.4. Archives Need Dedicated Retention

Archived snapshots also consume storage and can contain sensitive data. Define dedicated retention windows, access controls, encryption, immutability, and deletion workflows. Deleting an index from the hot cluster does not remove its data from snapshot repositories.

## 6. Restoring Snapshots Safely

Restoring can create or overwrite indices. Prior to running restore, check target cluster, existing indices, aliases, templates, version compatibility, and impact on Jaeger Query.

A safe workflow typically follows:

1. Select the snapshot and confirm success status.
2. Verify the snapshot holds the required indices.
3. Verify source/target version compatibility.
4. Restore into an isolated cluster or index namespace whenever possible.
5. Verify mappings, settings, document counts, and aliases.
6. Confirm Jaeger Query reads the data.
7. Cut over traffic or aliases per plan.
8. Monitor query errors and performance post-recovery.

Never restore directly over live populated indices without understanding overwrite/collision behavior. If an index of the same name is open, the backend may reject the restore. Never hurriedly close or delete live serving indices just to clear an error.

### 6.1. Restoring Under Renamed Indices

You can rename indices during restore to inspect data without touching active indices:

~~~http
POST /_snapshot/jaeger-backup/jaeger-2026-12-08/_restore
{
  "indices": "jaeger-span-*,jaeger-service-*",
  "include_global_state": false,
  "rename_pattern": "(.+)",
  "rename_replacement": "restored_$1"
}
~~~

This example is illustrative. Adjust patterns to your index inventory and verify your backend version supports renaming. Renamed indices might not be automatically queried by Jaeger if storage config looks for original names or aliases. Use them to verify restores, compare data, or prepare a controlled cutover.

### 6.2. Verifying Indices After Restore

~~~http
GET /_cat/indices/restored_*?v
GET /restored_*/_mapping
GET /_cat/aliases?v
~~~

Verify:

- Number of restored indices.
- Mappings and settings.
- Document counts or shard stats.
- Earliest/latest span timestamps.
- Required aliases and index templates.
- Indices are not unexpectedly read-only or blocked.

Document counts may differ if a snapshot captured indices undergoing writes or processed differently. Compare against snapshot metadata and backend expectations rather than a single raw count.

### 6.3. Restoring with Original Names

To bring indices onto Jaeger's query path, restore with original names into an isolated cluster or after conflicting indices have been handled per plan. Never delete active indices just to make room without backups and owner sign-off.

If aliases are used, verify which aliases the Jaeger storage implementation queries and its index naming convention. Switch aliases only after new data is verified and a rollback plan is ready.

### 6.4. Controlled Global State Restore

Snapshots can hold global state if created with that option. Restoring global state can affect templates, persistent settings, or other cluster configurations depending on backend and version.

Do not restore global state from an older cluster into a live production cluster hosting other workloads without careful review. In many cases, restoring index data while managing templates/policies via infrastructure-as-code is safer. If global state is needed, restore into a fresh cluster or follow a dedicated migration procedure.

## 7. Version Compatibility and Jaeger Schema

Backups have value only when restorable onto a compatible backend and readable by Jaeger. Manage together:

- Jaeger version and storage extension.
- Elasticsearch or OpenSearch version.
- Index mappings and templates.
- Plugin/repository versions.
- Index naming/prefixes.
- Aliases and lifecycle policies.
- Query configuration and storage credentials.

### 7.1. Do Not Upgrade Backends Carelessly

Do not assume a snapshot created by one Elasticsearch version restores onto every other version, or that OpenSearch snapshots work directly with Elasticsearch. Despite shared origins, snapshot formats are not generally interchangeable between the two products.

Check upgrade/restore compatibility matrices for the exact product and version. Run test restores into an isolated cluster before upgrading production.

### 7.2. Jaeger Schema and Index Templates

Jaeger storage schemas can change across releases. When upgrading Jaeger, storage initialization or migrations may require updated templates/mappings. An older data snapshot does not automatically upgrade its schema to a newer Jaeger release.

Before restoring old snapshots:

1. Record the Jaeger version that wrote the data.
2. Identify the backend version and schema/index templates at snapshot time.
3. Read the migration guide for the target Jaeger version.
4. Restore into a test cluster.
5. Apply migrations or templates per documentation.
6. Run Jaeger Query and inspect older traces.
7. Cut over only after verification.

Never manually alter mappings on populated indices without understanding migration requirements and reindexing options. Wrong mapping edits can break queries or prove difficult to reverse.

### 7.3. Reindex Does Not Replace Restore

Reindexing copies documents from one index to another, renaming or normalizing fields. However, it does not automatically preserve snapshot metadata, templates, aliases, lifecycle policies, or Jaeger configs.

Use reindex when executing planned schema or index conversions after restoring data into a source index. Verify field types, analyzers, timestamps, and document counts. When migrating between Elasticsearch and OpenSearch, follow product-supported migration workflows instead of treating snapshot repositories as a universal interchange format.

## 8. Backup Repositories and Security

Snapshot repositories can hold full traces, including service metadata, exceptions, and attributes. If instrumentation captures sensitive data, snapshots carry that data too.

Requirements to enforce:

- Encrypt connections between the backend and repository.
- Encrypt objects or volumes per storage capabilities.
- Use dedicated roles/service accounts for snapshots.
- Grant least-privilege permissions for create/list/restore/delete snapshots by role.
- Separate repository deletion privileges from snapshot creation privileges if supported.
- Enable versioning or immutability for critical backups.
- Restrict repository access by network and identity.
- Never commit credentials into Git, public Helm values, or command history.
- Enable audit logging for snapshots, restores, and deletions.
- Enforce backup retention and cross-region replication where required.

A repository should never be mounted writable by unrelated users or workloads. If an attacker can wipe both the cluster and repository, backups cease to provide independent protection. Consider separate storage accounts, write-only/append policies where supported, and immutable copies.

## 9. Backup Schedules, Snapshot Retention, and RPO/RTO

Backup schedules should reflect acceptable data loss and desired recovery time.

- **RPO (Recovery Point Objective):** maximum tolerable data loss measured in time.
- **RTO (Recovery Time Objective):** target duration to restore service or query access.

For example, 6-hour snapshots yield a theoretical RPO near 6 hours if the latest snapshot succeeds; real RPO also depends on ingest rate, snapshot duration, and failure timing. Restoring 2 TB of indices can take hours; measure actual restore speed to establish RTO rather than estimating from nominal network bandwidth.

Illustrative schedule:

| Backup tier | Frequency | Illustrative retention |
|---|---|---|
| Short-term snapshot | Every 6 hours | 7 days |
| Daily snapshot | Once daily | 30 days |
| Monthly snapshot | Once monthly | Per archive policy |
| Restore drill | Monthly or per release | Record verification outcomes |

This is merely a design example. Pick frequencies balancing ingest rate, repository cost, investigation windows, and recovery capabilities. Avoid scheduling snapshots faster than completion times or letting repositories grow unboundedly.

### 9.1. Snapshot Lifecycle

Elasticsearch and OpenSearch provide snapshot lifecycle tools depending on product/version, such as Snapshot Lifecycle Management (SLM) or Snapshot Management (SM) policies. Use supported APIs/mechanisms to schedule snapshot creation and deletion.

Verify:

- Policies run on schedule.
- Prior snapshots finish before starting the next if concurrency limits exist.
- Snapshot failures trigger alerts.
- Snapshot retention does not delete the sole remaining restorable copy.
- Repositories have ample space and object lifecycles do not purge referenced segments.
- Snapshots undergo regular verification and restore drills.

Never use object storage lifecycles to delete arbitrary objects inside a snapshot repository. The backend must manage snapshot deletion so metadata and segment references stay consistent.

## 10. Backup and Restore on Kubernetes

When Jaeger and Elasticsearch/OpenSearch run in Kubernetes, backup repositories must exist independently of pod lifecycles.

### 10.1. Configuring Repository Credentials

For object storage, place credentials in Secrets or integrate workload identity/service accounts. Never put access keys into ConfigMaps or committed source manifests. If the backend supports secure settings (keystore), use secure settings and follow product rollout docs.

For filesystem repositories, mount shared storage across every participating node. Verify UID/GID permissions, consistent mount paths, and ensure volumes survive pod restarts.

### 10.2. Never Copy Data Directories Directly

Never use `kubectl cp` or copy live node filesystem data directories as a standard Elasticsearch/OpenSearch backup method. The backend actively manages shards, translogs, segments, and metadata; live file copies can be inconsistent.

Use the Snapshot API. If volume-level backups are needed, follow backend-supported snapshot workflows and verify consistency, freeze/quiesce, and restore ordering requirements.

### 10.3. Recovering After Cluster Loss

A recovery workflow may include:

1. Provision a compatible Elasticsearch/OpenSearch cluster.
2. Install required plugins and configure repository credentials.
3. Register the snapshot repository.
4. List snapshots and select the latest verified snapshot.
5. Restore Jaeger indices and required metadata.
6. Restore templates, aliases, lifecycle policies, and security configuration per plan.
7. Point Jaeger v2 to the recovered cluster.
8. Verify queries, traces, and service metadata.
9. Open traffic or switch endpoints.
10. Monitor query errors, latency, and ingest post-cutover.

Do not allow Jaeger to write production data into a recovering cluster before mappings, aliases, and schemas are fully verified. Keep clusters isolated during restore tests.

## 11. Verifying Backups and Restores

A `SUCCESS` snapshot status alone does not prove the entire recovery workflow works. Run scheduled restore drills.

### 11.1. Pre-Snapshot Checks

- Repository verification succeeds.
- Index inventory recorded.
- All critical indices included in snapshot scope.
- No unexpected shard failures.
- Snapshot metadata captures timestamps and cluster identity.
- Matching Jaeger/backend configs are version-controlled or safely archived.
- Repository retains free capacity.

### 11.2. Post-Restore Checks

- Indices fully restored.
- Mappings and settings match expectations.
- Aliases and templates align properly.
- Jaeger Query reads traces.
- Known TraceIds are retrievable.
- Service/operation metadata displays properly.
- Historical time ranges query accurately.
- No mapping or backend version errors occur.
- Restore duration meets target RTO.
- Backup repository retains other usable snapshots.

### 11.3. Data Reconciliation

Select several test TraceIds across different timestamps, including both recent and older traces. Compare:

- Whether traces appeared in the source cluster prior to snapshot.
- Whether traces appear after restore.
- Whether span counts and service identities make sense.
- Whether timestamps and critical attributes survived intact.
- Whether service/operation searches function properly.

Checking only document counts can miss mapping or alias issues that break Jaeger queries. Always verify end-to-end through Jaeger Query/UI rather than solely via Elasticsearch/OpenSearch APIs.

## 12. Troubleshooting Archives and Snapshots

| Symptom | Possible cause | Remediation |
|---|---|---|
| Snapshot creation fails | Unreachable repository, missing plugin, or wrong permissions | Check verify, plugins, credentials, TLS, and mounts |
| Snapshot reports failed shards | Unavailable shards or node failure | Check snapshot status, cluster health, and shard allocation |
| Snapshot runs very slowly | High ingest, slow repository, huge shards, or overloaded nodes | Check throughput, shard size, repository, and cluster load |
| Restore fails with index already exists | Index name collides with live data | Restore under a new prefix or into an isolated cluster |
| Restore succeeds yet Jaeger shows no traces | Mismatched alias, index prefix, mapping, or query config | Check Jaeger storage config, aliases, and mappings |
| Older traces missing post-restore | Snapshot omitted related indices or backups were unaligned | Cross-check index inventory and snapshot contents |
| Cross-version restore fails | Incompatible snapshot format or schema | Check compatibility matrix; use an intermediate cluster |
| Repository reports corrupt/missing blobs | Files altered/deleted outside API or storage fault | Halt writes; check repository and independent backups |
| Snapshots vanish unexpectedly | Lifecycle policy or bucket lifecycle deleted objects | Check snapshot policies and bucket lifecycle rules |
| Archives missing in UI | Indices left query path or await restoration | Restore indices into an accessible cluster/query path |
| Repository grows endlessly | Snapshot retention not using API or policy stalled | Check snapshot lifecycle and deletion status |
| Jaeger Query fails post-migration | Incompatible templates/mappings or Jaeger schema | Test restore; apply release-specific migrations |

If a repository shows signs of corruption, never manually delete blobs or metadata to "clean up." Stop operations that mutate the repository, collect logs, and verify independent copies. Repository repair must follow backend documentation or qualified operational support.

## 13. Hands-On Exercise: Backing Up and Restoring Jaeger Indices

Run in staging or an isolated cluster using test data.

### Step 1: Record Versions and Index Inventory

Record Jaeger version, Elasticsearch/OpenSearch version, index prefixes, index list, mappings, aliases, and lifecycle policies.

### Step 2: Create Repository

Register a filesystem or object storage repository per backend docs. Run verify and confirm all required nodes have access.

### Step 3: Create Snapshot

Select all Jaeger indices required for trace queries and metadata. Set `ignore_unavailable=false` so snapshots fail loudly if expected indices are missing. Record snapshot name and timestamp.

### Step 4: Inspect Snapshot

Inspect snapshot metadata, index list, shard status, and failure counts. Mark the backup valid only when every required index snapshotted cleanly.

### Step 5: Restore into Isolated Cluster

Stand up a compatible backend, register the same repository through supported mechanisms, and restore indices under a new prefix to avoid overwriting data.

### Step 6: Restore Required Configuration

Apply templates, aliases, lifecycle policies, security, and Jaeger storage configuration per plan. Never restore cluster-wide global state without reviewing impacts.

### Step 7: Verify with Jaeger

Configure a test Jaeger Query instance pointing at the restored cluster. Look up a TraceId captured before the snapshot, open the trace, and verify spans, services, operations, and timestamps.

### Step 8: Measure Timings and Record Findings

Record snapshot duration, repository footprint, restore duration, encountered errors, and query outcomes. Compare measured RPO/RTO against targets.

### Step 9: Verify Snapshot Lifecycle

Confirm snapshots persist per retention policy and delete older snapshots strictly through management APIs—never deleting repository files manually.

## 14. Operational Checklist

- [ ] Distinguished archive, backup, restore, retention, and replication.
- [ ] Identified actual index patterns used by Jaeger v2.
- [ ] Listed span, service, dependency, and metadata indices needing backup.
- [ ] Recorded Jaeger, Elasticsearch/OpenSearch, and plugin versions.
- [ ] Provisioned a snapshot repository independent of the source cluster.
- [ ] Repository verification passes on all required nodes.
- [ ] Credentials managed securely with least-privilege permissions.
- [ ] Snapshots do not silently skip critical indices.
- [ ] Snapshot status and shard failures checked.
- [ ] Repository files are never modified directly.
- [ ] Snapshot retention managed via backend APIs/mechanisms.
- [ ] Templates, aliases, lifecycle policies, and Jaeger configs backed up.
- [ ] Plan exists to restore into an isolated cluster or new index namespace.
- [ ] Mappings, settings, aliases, and schemas verified post-restore.
- [ ] Jaeger Query reads traces successfully after recovery.
- [ ] Restore drills scheduled and outcomes documented.
- [ ] RPO/RTO measured empirically.
- [ ] Archives have dedicated access paths and retention.
- [ ] Backups made immutable or copied independently when required.
- [ ] Runbook exists for repository corruption and rollback.

## References

- [Jaeger v2 — Architecture](https://www.jaegertracing.io/docs/2.23/architecture/)
- [Jaeger v2 — Storage Configuration](https://www.jaegertracing.io/docs/2.23/deployment/configuration/)
- [Elasticsearch — Snapshot and restore](https://www.elastic.co/guide/en/elasticsearch/reference/current/snapshot-restore.html)
- [Elasticsearch — Register a snapshot repository](https://www.elastic.co/guide/en/elasticsearch/reference/current/snapshots-register-repository.html)
- [Elasticsearch — Snapshot lifecycle management](https://www.elastic.co/guide/en/elasticsearch/reference/current/snapshot-lifecycle-management.html)
- [OpenSearch — Snapshot and restore](https://opensearch.org/docs/latest/tuning-your-cluster/availability-and-recovery/snapshots/)
- [OpenSearch — Snapshot management](https://opensearch.org/docs/latest/tuning-your-cluster/availability-and-recovery/snapshot-restore/)
- [OpenSearch — Index State Management](https://opensearch.org/docs/latest/im-plugin/ism/index/)
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/)
