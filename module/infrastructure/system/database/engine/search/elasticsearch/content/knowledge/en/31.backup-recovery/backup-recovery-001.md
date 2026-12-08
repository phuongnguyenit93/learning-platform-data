# How Is a Snapshot Different from Copying the Data Directory?

## 1. Why understand how to back up Elasticsearch properly?

Elasticsearch stores data on disk via Lucene segments, transaction logs, shard metadata, and node/cluster-level metadata. These files are updated continuously as documents are indexed, updated, deleted, refreshed, flushed, merged, or as shards are relocated.

Therefore, copying the data directory using ordinary copy commands is not equivalent to creating a valid backup. If copied while a node is running, files can change mid-copy; shards and metadata may not belong to the same consistent state. A copy that appears file-complete can still fail to start or recover.

Elasticsearch provides the **Snapshot and Restore API** to create consistent backups using a mechanism the engine understands. Snapshots can be taken while the cluster continues serving indexing and search traffic, stored in an independent repository, leverage an incremental mechanism to reuse already-snapshotted data, and restore indices or clusters as needed.

This article explains the difference between snapshots and copying the data directory, how snapshots work, how to prepare a repository, create and verify snapshots, restore safely, and build a backup/disaster recovery workflow.

This article belongs to the **Backup and Recovery** chapter of the `DATABASE_ENGINE_SEARCH_ELASTICSEARCH` module. The module teaches document indexing, full-text search, and analysis—from mappings, analyzers, Query DSL, and relevance scoring to aggregations, vector search, shard administration, query optimization, security, and Java/Spring Data Elasticsearch integration.

### Learning objectives

After this article, you can:

1. Explain why you should not directly copy `path.data` while Elasticsearch is running.
2. Distinguish a snapshot repository from a node's data directory.
3. Understand incremental, shard-level snapshots and Lucene segments.
4. Choose a suitable filesystem or remote storage repository.
5. Register, verify, and inspect a snapshot repository.
6. Create snapshots using the Snapshot API and check per-shard status.
7. Understand the scope of backed-up data, cluster state, and feature states.
8. Restore indices or clusters in a controlled manner.
9. Avoid index name conflicts, overwriting global state, and version-mismatched restores.
10. Set up schedules, retention, restore testing, and disaster recovery drills.

## 2. Snapshots and copying the data directory are two different mechanisms

A snapshot is a backup created by Elasticsearch through the Snapshot API and written to a **snapshot repository**. A repository is a dedicated storage location, which can be a shared filesystem or an object storage service supported by Elasticsearch.

The data directory (`path.data`) is where an Elasticsearch node operates. It contains shard data, Lucene index files, translogs, node metadata, and other internal files. This is the node's live data area, not a backup folder for applications to copy manually.

| Criterion | Snapshot and Restore | Copying the `path.data` directory |
|---|---|---|
| Creation method | Managed by the Snapshot API | File copying via OS or storage tools |
| Consistency | Elasticsearch coordinates snapshots at the shard level | Copying while a node runs may capture files from different points in time |
| While cluster is running | Supported | Directly copying the data path is not a supported backup procedure |
| Incremental | Reuses segments/blobs already in the repository | Depends on copy tool; does not understand Elasticsearch snapshot metadata |
| Storage | Repository independent of `path.data` | Usually copies the exact node directory |
| Restore | Restore API into a compatible cluster | No API to import an arbitrary copied directory |
| Cross-cluster migration | Can restore indices/metadata subject to version and feature conditions | Depends on node metadata, configuration, and compatibility of the entire data path |
| Retention | Delete snapshots via API; Elasticsearch manages shared files | Manual file lifecycle management and risk of accidental deletion |
| Verification | Snapshot status, repository verify, and restore drills | Difficult to prove a copy is restorable |

**Operational takeaway:** Use the Snapshot and Restore API as your Elasticsearch backup mechanism. Never treat a copy of an active `path.data` directory as a valid snapshot.

## 3. Why is copying path.data while a node runs unsafe?

A shard is not a single file. It consists of multiple Lucene segments, commit metadata, translogs, and internal structures managed by the engine.

During a copy:

- A segment may be created or replaced due to indexing/flush.
- Merges may create new segments and delete old ones.
- Translogs may be rotated or truncated.
- Shards may relocate to other nodes.
- Node metadata or cluster state may change.
- Files copied at the beginning and end of the process may reflect two different states.

For example, the copy tool starts reading segment file A, then Elasticsearch merges and deletes segment A, and later the tool copies commit metadata referencing segment B. The resulting copy can contain a file set that does not match any valid Lucene commit.

### 3.1. Does stopping a node before copying solve this?

Cleanly stopping a node eliminates the risk of files changing on that node, yet copying a data path to another cluster is still not the recommended Elasticsearch backup/restore mechanism:

- The data path is tied to node metadata and the Elasticsearch version.
- A multi-node cluster has multiple shard copies and related metadata.
- Copying one node is not equivalent to backing up the entire cluster.
- Restoring depends on configurations, node identity, plugins, and version compatibility.
- Manual procedures make managing retention, incrementals, and restorability verification difficult.

If volume- or VM-level protection is required, use an appropriate storage-level solution and follow the platform's application-consistent procedure. Do not equate a volume snapshot with manually copying files inside `path.data`.

### 3.2. Do not manipulate files directly inside a snapshot repository

A repository contains manifests and blobs managed by Elasticsearch. Multiple snapshots can reference shared segments/blobs. Deleting files via the OS, renaming, or editing repository contents can corrupt multiple snapshots at once.

Only create, read, delete snapshots, and manage repositories through Elasticsearch APIs or documented tools. Do not use `rm`, `del`, `robocopy`, or manual file syncing inside a repository in use by a cluster.

## 4. Snapshots operate at the shard and Lucene segment level

Elasticsearch splits indices into primary shards and replica shards. Snapshots store shard data in the repository along with the metadata needed for recovery.

A snapshot is not an independent full copy of all files on every run. The first snapshot must store the required segments. Subsequent snapshots can reuse segments already present in the repository and only upload new or changed data.

```text
Active Index
       |
       v
Elasticsearch selects shard state/commit
       |
       v
Compare segments against repository
       |
       +---- Segment already exists ------> Reuse reference
       |
       +---- New segment -----------------> Upload blob
       |
       v
Write snapshot metadata/manifest
       |
       v
Snapshot complete
```

### 4.1. Why do incremental snapshots save space?

Lucene segments are immutable once created. When new documents are indexed, Elasticsearch generally creates new segments; merges may produce replacement segments. The repository can reuse unchanged segments from prior snapshots.

Example:

| Snapshot run | Segments to store | Result |
|---|---|---|
| `daily-001` | A, B, C | Upload A, B, C |
| `daily-002` | A, B, D | Reuse A, B; upload D |
| `daily-003` | B, D, E | Reuse B, D; upload E |

This is an illustrative model. Snapshots do not mean only newly indexed documents are uploaded. Segment merges or mapping/data changes can cause many new segments to be generated and uploaded again.

### 4.2. Deleting a snapshot does not delete all of its segments

A segment can be referenced by multiple snapshots. When deleting a snapshot via the API, Elasticsearch only cleans up blobs no longer referenced by any remaining snapshot. Consequently:

- Reclaimed space may be smaller than the displayed snapshot size.
- Never manually delete blobs to save space.
- Do not assume an older snapshot is an isolated full copy that can be copied independently.

### 4.3. Do snapshots stop indexing?

The Snapshot API is designed to back up live clusters. Indexing and search can continue during a snapshot. Elasticsearch manages shard snapshots and Lucene commits to capture valid data.

However, snapshots still consume I/O, network, CPU, and repository bandwidth. Taking too many snapshots or running them concurrently on a busy cluster can affect workloads. Schedule them, limit concurrency, and monitor snapshot duration and resource usage.

### 4.4. Consistency at the shard and application levels

Snapshots are coordinated at the shard level. Do not treat a multi-index snapshot as a simultaneous distributed transaction at a single instant across all related business entities.

If the application has invariants that must stay synchronized across multiple indices—for example, orders and a ledger reflecting the same business checkpoint—coordinate backups with an application-level quiesce/checkpoint or event replay procedure. Ensure recovery can return to a consistent business state.

## 5. What is a snapshot repository?

A snapshot repository is a storage target managed by Elasticsearch. Separating the repository from `path.data` allows snapshots to survive even if the original node or data volume fails.

Common repository types:

| Repository | Storage location | When to use |
|---|---|---|
| `fs` | Shared filesystem | Labs, on-premises, or environments with suitable shared storage |
| `s3` | Amazon S3 | Object storage on AWS |
| `azure` | Azure Blob Storage | Azure infrastructure |
| `gcs` | Google Cloud Storage | Google Cloud infrastructure |
| `hdfs` | Hadoop Distributed File System | Supported Hadoop environments |
| `source` | Elasticsearch Serverless source repository | Platform-supported use cases |

Some repository types require plugins or separate cloud credential configuration. Check cluster documentation and version before choosing a repository type.

### 5.1. Principles for choosing a repository

- The repository must reside outside the failure domain it protects against.
- Use durable storage with controlled access permissions.
- Separate backups from nodes/volumes containing `path.data`.
- Evaluate network bandwidth, latency, throughput, and storage cost.
- Set retention matching RPO/RTO and legal/compliance requirements.
- Maintain a plan to access the repository if the primary cluster is completely lost.

Storing snapshots on the exact same single disk as `path.data` does not protect against disk failure or host loss. Shared filesystems can be used for labs or on-premises if properly mounted and configured, but failure domains must still be considered.

## 6. Registering a filesystem repository

A filesystem repository (`fs`) requires an allowed path to serve as the repository. For self-managed Elasticsearch, this path must be declared in `path.repo` on eligible nodes and typically requires a node restart to take effect.

Example `elasticsearch.yml` across all nodes:

```yaml
path.repo:
  - /mnt/elasticsearch-backups
```

The directory must be mounted at the identical location on all nodes that can participate in snapshots/restores, and the user running Elasticsearch must have appropriate read/write permissions.

After updating the configuration and restarting via an appropriate rolling procedure, register the repository:

```http
PUT _snapshot/es_fs_backup
{
  "type": "fs",
  "settings": {
    "location": "/mnt/elasticsearch-backups",
    "compress": true
  }
}
```

### 6.1. Verifying the repository

Call the Verify Repository API:

```http
POST _snapshot/es_fs_backup/_verify
```

Elasticsearch verifies that nodes can access the repository. If verification fails, check:

- Whether `path.repo` is declared on all relevant nodes.
- Whether the mount path is identical across all nodes.
- Whether the filesystem is genuinely a shared filesystem.
- Whether the Elasticsearch user has read/write permissions.
- Whether SELinux, container volume mounts, or network filesystem rules block access.

### 6.2. A repository is not a directory for manual file management

Do not create a repository merely by running `mkdir` and copying data into it. Elasticsearch must initialize repository metadata and structure through the API.

Once a repository is registered and holds snapshots, do not rename, modify, move, or delete files inside it via the OS. If you need to move a repository, follow a supported repository migration workflow and ensure the cluster is not writing concurrently to two unsynchronized locations.

### 6.3. Multiple clusters accessing a repository

A repository must not be written to simultaneously by multiple clusters. Two concurrent writers can corrupt repository metadata.

If another cluster needs to read snapshots, register the repository on that cluster in read-only mode:

```http
PUT _snapshot/es_fs_backup_readonly
{
  "type": "fs",
  "settings": {
    "location": "/mnt/elasticsearch-backups",
    "readonly": true
  }
}
```

Only one cluster owns repository write access at a time. Design clear permissions and failover workflows before transferring write ownership.

## 7. Creating snapshots with the Snapshot API

Once the repository is registered and verified successfully, you can create snapshots.

Example backing up business indices:

```http
PUT _snapshot/es_fs_backup/orders-daily-2026.11.29?wait_for_completion=true
{
  "indices": "orders-*,customers-*,products",
  "ignore_unavailable": false,
  "include_global_state": true,
  "metadata": {
    "purpose": "daily-backup",
    "environment": "production",
    "created_by": "backup-runbook"
  }
}
```

Meaning:

- `indices`: list of indices or data streams to back up; wildcards are allowed.
- `ignore_unavailable`: determines how to handle specified indices that do not exist or are unavailable per API rules.
- `include_global_state`: whether to include global cluster state in the snapshot.
- `metadata`: operator-attached details for search and auditing.
- `wait_for_completion=true`: waits for the snapshot to finish before returning a response; omitting this returns early once the snapshot starts.

For large production snapshots, requests are usually run asynchronously and monitored via status rather than keeping an HTTP request open for a long duration.

### 7.1. Snapshotting all indices and data streams

To snapshot all indices/data streams that the user has permissions for and the API allows:

```http
PUT _snapshot/es_fs_backup/cluster-daily-2026.11.29
{
  "indices": "*",
  "include_global_state": true
}
```

Wildcards may include hidden indices depending on how they are specified and permissions. For system data, feature states, and data streams, verify exact snapshot scope and guidance for your Elasticsearch version. Do not assume `indices: "*"` automatically replaces all feature-state backup workflows.

### 7.2. Snapshotting only a subset of data

You can back up only critical indices or a specific dataset:

```http
PUT _snapshot/es_fs_backup/orders-only-2026.11.29
{
  "indices": "orders-*",
  "include_global_state": false
}
```

This snapshot is useful when restoring an independent group of indices. When restoring to a new cluster, dependencies such as index templates, ingest pipelines, synonym analyzers, ILM policies, and component templates may need to be deployed separately.

### 7.3. Do not use ignore_unavailable to mask errors

If a mandatory index is missing, set `ignore_unavailable: false` so the request surfaces an error. Only use `true` when wildcards or index lists may intentionally reference nonexistent names.

After taking a snapshot, inspect the list of indices actually saved rather than assuming the pattern matched as intended.

## 8. Monitoring snapshots and confirming success

Inspect a created snapshot:

```http
GET _snapshot/es_fs_backup/orders-daily-2026.11.29
```

Inspect shard status:

```http
GET _snapshot/es_fs_backup/orders-daily-2026.11.29/_status
```

The response can provide:

- `state`: snapshot status, e.g., `SUCCESS`, `PARTIAL`, or `FAILED`.
- `shards.total`: total shards snapshotted.
- `shards.successful`: shards snapshotted successfully.
- `shards.failed`: failed shards.
- `failures`: error details if any occurred.
- List of indices and shard statuses.

### 8.1. SUCCESS, PARTIAL, and FAILED

| Status | Meaning | Action |
|---|---|---|
| `SUCCESS` | Snapshot completed within requested scope | Record metadata, verify indices/feature states |
| `PARTIAL` | Some shards or portions of data were not snapshotted completely | Investigate failures; do not treat as a complete backup |
| `FAILED` | Snapshot failed | Fix repository/cluster/index issue and take a new snapshot |

Do not check only the HTTP response of the create snapshot call. A `PARTIAL` snapshot can still exist in the repository yet be missing shard data. For DR backups, mark a run successful only when status and data scope meet runbook criteria.

### 8.2. Monitoring running snapshots

You can view status of snapshots currently executing:

```http
GET _snapshot/_status
```

Monitor duration, completing shards, failed shards, and I/O/network load. If a snapshot takes unusually long, check repository space, network throughput, shard size, node pressure, and snapshot concurrency.

### 8.3. Snapshots do not replace restore testing

`SUCCESS` confirms the snapshot operation finished from the engine's perspective, but it does not prove the organization's recovery process works. Only a test restore verifies repository access permissions, version compatibility, mapping/plugin dependencies, and the application's ability to read restored data.

## 9. What does a snapshot contain?

A snapshot can contain index data, index metadata, and cluster/feature metadata depending on options. Distinguish index data from global state and external cluster configurations.

### 9.1. Index data and metadata

Typically an index snapshot includes:

- Lucene data of the shards.
- Relevant mappings and index settings.
- Aliases and index metadata required for restoration.
- Index/data stream metadata per the snapshot format.

Replicas are not separate backups. A snapshot stores the shard data necessary to recover the index; during restore, Elasticsearch can recreate replicas according to settings and target cluster capacity.

### 9.2. Global cluster state

When `include_global_state: true`, the snapshot can include global state, covering supported cluster-level configurations/metadata such as persistent cluster settings, index templates, component templates, ingest pipelines, ILM policies, and stored scripts.

Not every deployment setting resides in global state. In particular, node-local settings and infrastructure outside Elasticsearch must be backed up separately.

### 9.3. Feature states and system data

Elasticsearch provides feature states to back up system data of certain features, such as security or Kibana depending on the version and installed features. Use `feature_states` to choose the required scope and consult the corresponding version's documentation.

Example specifying feature states:

```http
PUT _snapshot/es_fs_backup/platform-features-2026.11.29
{
  "indices": "orders-*",
  "include_global_state": true,
  "feature_states": ["security", "kibana"]
}
```

Feature state names, licensing requirements, and restore behaviors can vary across versions. Do not guess feature state names; check cluster APIs/docs. If you do not want to back up any feature states, specify an empty or none list per the semantics of the API version in use.

### 9.4. Items that require separate backup

A snapshot is not a copy of the entire host or deployment. Maintain a separate backup inventory for:

- `elasticsearch.yml`, `jvm.options`, and node-local configurations.
- Keystore, TLS certificates, private keys, and external credentials.
- Plugin binaries and custom plugins.
- Load balancer, DNS, firewall, network, and storage configurations.
- Source code, deployment manifests, container images, and automation scripts.
- Repository secrets/credentials and external authentication systems.
- Application configurations, schema migrations, and dependencies outside Elasticsearch.

Never put raw secrets into backup files or snapshot metadata. Use a secret manager and appropriate protection procedures.

## 10. Restoring a snapshot: general workflow

Restoring is an operation that writes data into a target cluster. Before running it, clarify:

1. Are you restoring into a new cluster or a live cluster?
2. Which indices, data streams, and feature states are needed?
3. Should global state be restored?
4. Will index names collide?
5. Does the target cluster have compatible versions, plugins, analyzers, and node capacity?
6. Can the application tolerate data as of the snapshot timestamp?

### 10.1. Registering the repository on the target cluster

The target cluster must be able to access the same repository and register it accordingly. For a DR cluster that only reads snapshots:

```http
PUT _snapshot/es_fs_backup_dr
{
  "type": "fs",
  "settings": {
    "location": "/mnt/elasticsearch-backups",
    "readonly": true
  }
}
```

Ensure all relevant nodes can access the shared filesystem and the repository is not concurrently written to by another cluster.

### 10.2. Listing snapshots and inspecting contents

```http
GET _snapshot/es_fs_backup_dr/_all
```

Check snapshot name, state, timestamp, index list, and version. Choose the snapshot that meets RPO and recovery scope.

### 10.3. Restoring an index

Example restoring an orders index under a different name for inspection:

```http
POST _snapshot/es_fs_backup_dr/orders-daily-2026.11.29/_restore
{
  "indices": "orders-000123",
  "include_global_state": false,
  "rename_pattern": "orders-(.*)",
  "rename_replacement": "restore-orders-$1",
  "index_settings": {
    "index.number_of_replicas": 0
  }
}
```

`rename_pattern` and `rename_replacement` let you restore to a different name for inspection or to avoid overwriting existing indices. Setting overrides should only be used when you understand their impact; for instance, reducing replicas for a small test cluster does not mean it is suitable for production.

### 10.4. Index name conflicts

Elasticsearch does not restore an index onto an existing name. Options:

- Restore under a new name using rename.
- Close or delete the target index after confirming the backup and having a rollback plan.
- Restore into a new cluster and switch traffic after verification.

Never delete a production index solely to make the restore request run. Before replacing an index, verify aliases, data streams, write traffic, retention, and rollback capability.

## 11. Restoring global state and feature states

Restoring index data and restoring global state are two distinct decisions.

### 11.1. Restoring indices without overwriting global state

When restoring a few indices into a cluster that already holds data:

```http
POST _snapshot/es_fs_backup_dr/orders-daily-2026.11.29/_restore
{
  "indices": "orders-000123",
  "include_global_state": false
}
```

This is generally the safer choice when the goal is recovering specific indices. Current global templates, ILM policies, ingest pipelines, and cluster settings remain at the target cluster's state; if the index depends on them, verify compatibility.

### 11.2. Restoring global state

When you need to recover cluster metadata along with the snapshot, enable `include_global_state`:

```http
POST _snapshot/es_fs_backup_dr/cluster-daily-2026.11.29/_restore
{
  "indices": "*",
  "include_global_state": true
}
```

This operation can restore cluster-level metadata from the snapshot and alter current configurations. Do not run it on a live production cluster without assessing conflicts with templates, persistent settings, ingest pipelines, ILM policies, and identically named objects.

For full-cluster disaster recovery, restores are typically performed into a separately prepared target cluster and verified before switching traffic.

### 11.3. Restoring feature states

Feature states contain system data of supported Elasticsearch/Kibana features. When recovering them, choose the proper feature states according to the version and official documentation. Never blindly restore feature states into a cluster containing newer or different-environment system data.

In particular, the security feature state may contain users, roles, API keys, or security metadata depending on version. Mistakenly restoring it can alter access permissions and lock out logins using current credentials. Have a break-glass account and rollback plan ready before proceeding.

## 12. Version compatibility and dependencies during restore

A snapshot is tied to the Elasticsearch version that created it. Key rules:

- Do not restore a snapshot from a newer version into an older cluster.
- Cross-version restores must follow Elastic's compatibility matrix.
- For major version upgrades, verify upgrade paths and snapshot compatibility before proceeding.
- The target cluster needs compatible plugins/custom analyzers if indices or pipelines depend on them.
- Sufficient disk, shard capacity, and appropriate tiers are required for recovery.

### 12.1. Why shouldn't snapshots be treated as arbitrary portable files?

A snapshot repository uses a format and metadata managed by Elasticsearch. Do not unpack blobs to manually assemble a Lucene index. Use the Restore API so the engine validates and recovers the data.

### 12.2. Index dependencies

An index may restore successfully while the application still fails if any of the following are missing:

- Custom analyzers or plugins.
- Synonym sets or external configuration files.
- Ingest pipelines invoked when writes resume.
- Index templates, component templates, and ILM policies.
- Aliases, data streams, and write targets used by the application.
- Runtime fields, stored scripts, or related search configurations.

Maintain a dependency manifest alongside the backup runbook and test them during restore drills.

## 13. Post-restore verification

The Restore API may return `accepted` when the operation starts asynchronously. Do not treat that response as proof that data is ready.

### 13.1. Monitoring recovery

```http
GET _cat/recovery/orders-restore-*?v
GET _cluster/health/orders-restore-*?level=shards
GET _cat/shards/orders-restore-*?v
```

Verify:

- Restore tasks have finished.
- Primary shards are active.
- Replicas may remain unassigned if the test cluster lacks enough nodes or replica count was overridden.
- No unresolved shard failures or allocation issues remain.

### 13.2. Verifying data

Compare restored data against system criteria:

```http
GET orders-restore-*/_count
GET orders-restore-*/_mapping
GET orders-restore-*/_settings
```

Checks can include:

- Document count per index or tenant.
- Mappings and analyzers.
- Aliases and index settings.
- Representative documents fetched by ID.
- Critical business aggregations or queries.
- Latest timestamps and source checkpoints.

Counts may differ from logical application counts if soft deletes, routing, or data changes occurred after the snapshot timestamp. Compare using predefined criteria.

### 13.3. Verifying the application

Before switching traffic:

1. Run search and indexing smoke tests against the restored index.
2. Verify aliases/write aliases point to the right target.
3. Verify ingest pipelines and templates.
4. Verify authentication, authorization, and TLS.
5. Measure latency and error rates.
6. Confirm consumers/producers can resume from appropriate checkpoints.

Switch traffic only after data and dependencies are verified.

## 14. Deleting snapshots and retention

Delete a snapshot using the Snapshot Delete API:

```http
DELETE _snapshot/es_fs_backup/orders-daily-2026.11.01
```

Elasticsearch manages blobs shared across snapshots. Never manually delete repository files to enforce retention.

### 14.1. Snapshot Lifecycle Management (SLM)

SLM helps schedule snapshots and retention policies. Example daily snapshot policy:

```http
PUT _slm/policy/daily-orders-backup
{
  "schedule": "0 30 1 * * ?",
  "name": "<orders-snapshot-{now/d}>",
  "repository": "es_fs_backup",
  "config": {
    "indices": ["orders-*", "customers-*", "products"],
    "include_global_state": true
  },
  "retention": {
    "expire_after": "30d",
    "min_count": 7,
    "max_count": 45
  }
}
```

Meaning:

- `schedule`: cron schedule.
- `name`: snapshot name generated by date.
- `repository`: target repository.
- `config`: index scope and global state setting.
- `expire_after`: maximum duration to keep snapshots.
- `min_count`: minimum number of snapshots retained if the retention policy applies.
- `max_count`: upper limit on snapshots retained.

Verify cron syntax, date math, and retention limits for your cluster version. SLM does not replace snapshot result checks; configure alerts when snapshots fail or retention does not run.

### 14.2. Checking SLM

```http
GET _slm/status
GET _slm/policy
GET _slm/stats
```

To manually run a policy once:

```http
POST _slm/policy/daily-orders-backup/_execute
```

This triggers a snapshot immediately; call it only when testing or running manually, not in periodic monitoring.

### 14.3. Retention must align with RPO/RTO

Do not set retention solely by disk space. Determine:

- How long backups must be kept for compliance/auditing.
- How many recovery points are needed before an error is detected.
- Rate of data change and incremental snapshot storage size.
- Time needed for investigation and rollback decisions.
- Ability to restore older snapshots per version compatibility.

If data is accidentally deleted and the error is only discovered after 45 days, a 30-day retention will be insufficient to recover.

## 15. Designing backups around RPO and RTO

Backups should tie directly to recovery objectives:

- **RPO (Recovery Point Objective):** maximum acceptable data loss, measured as the time from the last recoverable data point to the incident.
- **RTO (Recovery Time Objective):** maximum acceptable time to bring the service back online.

Examples:

| Workload | Target RPO | Target RTO | Suggested strategy |
|---|---:|---:|---|
| Product catalog | 24 hours | 4 hours | Daily snapshots, periodic restore tests |
| Orders | 15 minutes | 1 hour | More frequent snapshots combined with event log/CDC |
| Analytics logs | 24 hours | 8 hours | Daily snapshots, retention per analytics needs |

These are target examples, not performance guarantees. Actual RPO/RTO depends on data volume, repository throughput, shard count, node capacity, and traffic cutover procedures.

### 15.1. Snapshots alone do not guarantee zero data loss

A snapshot is a point-in-time recovery point. Changes after the snapshot timestamp may not be in that backup.

If required RPO is shorter than the snapshot interval, combine:

- An event log or message broker with retention.
- Change Data Capture (CDC) from the source system.
- Appropriate replication or DR mechanisms.
- An event replay procedure after restore.

Replica shards only help availability when a node/shard copy fails. Replicas are not independent backups because accidental deletes or bad updates propagate to both primary and replicas.

### 15.2. The 3-2-1 rule and failure domains

A backup design can apply these principles:

- Maintain multiple data copies in independent storage locations.
- Use at least two distinct failure domains/storage types when appropriate.
- Keep one copy in a different region or account to protect against wide-area outages.

A snapshot repository on the same host or single disk as the cluster does not protect against losing that host/disk. Consider object storage, cross-region copies, or a separate backup account depending on platform capabilities.

### 15.3. Protecting the repository

- Restrict repository write permissions to the designated backup cluster.
- Use least-privilege IAM/roles for object storage.
- Separate credentials from configuration files or source code.
- Enable encryption at rest and TLS as required.
- Use bucket policies, versioning, or object lock when supported by the platform and workflow.
- Monitor capacity, request failures, latency, and access permissions.
- Verify repository accessibility from the DR environment.

Do not enable immutability/object lock without understanding interactions with snapshot deletion and retention. Retention configuration must be compatible with the storage's object protection policy.

## 16. Snapshot Lifecycle Management and backup schedules

An SLM policy must be verified like a production component:

1. Repository exists and verifies successfully.
2. Snapshot scope covers the right indices/data streams and feature states.
3. Schedule runs in the intended timezone and timing.
4. Snapshot names do not collide.
5. Retention preserves enough recovery points.
6. Policy has permissions to execute snapshots and retention.
7. Alerts detect when the latest snapshot is too old or fails.

### 16.1. Viewing recent snapshots

```http
GET _snapshot/es_fs_backup/_all
```

From the response, check:

- Timestamp of the latest snapshot.
- Whether the snapshot state is `SUCCESS`.
- Whether the index list covers the full scope.
- Whether shard failures equal 0.
- Whether the snapshot version fits the restore plan.

### 16.2. SLM stats and history

SLM stats provide run counts, successes/failures, and retention metrics. Use them to build alerts for:

- No successful snapshot within the expected window.
- Latest snapshot too old relative to RPO.
- Rising snapshot failure rate.
- Retention execution failures.
- Unusual repository capacity growth.

Do not alert only when a snapshot request returns an error. An SLM schedule may fail to run because the policy was stopped, the cluster is in an unsuitable state, or the scheduler did not execute as expected.

## 17. Disaster recovery runbook

When the primary cluster becomes unavailable, the goal is to identify an appropriate recovery point, bring up the target cluster, restore data, and switch traffic after verification.

```text
Primary cluster incident
        |
        v
Assess scope and RPO/RTO
        |
        v
Select valid repository and snapshot
        |
        v
Prepare compatible target cluster
        |
        v
Register repository read-only
        |
        v
Restore required indices/feature states
        |
        v
Monitor shard recovery
        |
        v
Verify data and dependencies
        |
        v
Replay events if needed
        |
        v
Switch traffic in a controlled manner
        |
        v
Monitor and document incident
```

### 17.1. Execution steps

1. **Declare incident:** identify affected cluster, region, indices, and applications.
2. **Choose recovery point:** locate the latest `SUCCESS` snapshot matching scope and meeting RPO.
3. **Prepare DR cluster:** use a compatible version, install required plugins, configure node roles, disks, networking, and security.
4. **Connect repository:** register as read-only and verify access permissions.
5. **Restore:** restore indices/data streams/feature states per plan; avoid unintended global state overwrites.
6. **Verify:** check shards, documents, mappings, aliases, templates, and application smoke tests.
7. **Catch up data:** replay events/CDC from checkpoint if required by RPO.
8. **Switch traffic:** update endpoints, DNS, or load balancers per change plan.
9. **Monitor:** inspect latency, error rate, indexing backlog, and cluster health.
10. **Close incident:** record recovery point, restore duration, missing data, and lessons learned.

### 17.2. Never let two clusters write to the same repository

When failing over from primary to DR, manage repository write access as a controlled failover step. If the old cluster is still running, ensure it stops writing snapshots when the DR cluster becomes the writer. One repository must never have multiple concurrent writers.

### 17.3. Failback to the primary cluster

Failback is also a migration, not just switching DNS back to the old cluster:

- Identify new data generated on DR.
- Sync or replay data back to the primary cluster per the chosen strategy.
- Confirm versions, mappings, aliases, and policies are compatible.
- Pick a cutover window and control write traffic.
- Keep a DR snapshot/backup before making changes.
- Switch traffic and observe after cutover.

Never restart the old cluster and let both clusters accept writes simultaneously without synchronization and conflict resolution mechanisms.

## 18. Restore drill: proving backups are usable

A backup is only valuable once the organization has tested restoring it successfully. Restore drills must run periodically in an isolated environment.

### 18.1. Test scenario

1. Pick a snapshot from the production backup schedule.
2. Create a test cluster or isolated namespace with a compatible version.
3. Register the repository read-only.
4. Restore a critical index under a new name.
5. Verify shard recovery and cluster health.
6. Compare counts, mappings, settings, aliases, and a representative set of documents.
7. Run business queries, aggregations, and application smoke tests.
8. Measure elapsed time from restore start until ready to serve.
9. Record errors, durations, and actual storage used.
10. Delete test resources per procedure and retain the drill report.

### 18.2. Measuring actual RPO and RTO

- Actual RPO: the time interval between the simulated incident timestamp and the chosen recovery point, along with replayable data.
- Actual RTO: time to provision the cluster, restore, recover shards, validate, and cut over.

Compare measurements against targets. If restoring 2 TB takes 6 hours while committed RTO is 1 hour, adjust architecture, capacity, repository throughput, or operational procedures.

### 18.3. Testing different failure modes

Do not test restoring only a single index. Test:

- Loss of an index or mass accidental document deletion.
- Loss of a node or an availability zone.
- Loss of an entire cluster/region.
- Expired repository credentials or temporarily unreachable storage.
- Partial snapshots or missing feature states.
- Restoring into a newer cluster version.
- Recovering the Security feature state.

Never run destructive drills on production. Use a test cluster and representative snapshots; protect the original backup repository from test cleanup operations.

## 19. Security and backup permission management

A snapshot repository can contain business data, personal data, security metadata, and index contents. Protect the repository like production data.

- Use least-privilege permissions for Elasticsearch accounts and cloud storage.
- Separate roles for creating snapshots, reading snapshots, and deleting snapshots where the operating model allows.
- Restrict who can restore global state or the security feature state.
- Protect repository credentials in a secure keystore/secret manager.
- Enable TLS in transit and encryption at rest.
- Audit create, restore, delete, and repository modification actions.
- Use storage policies protecting against accidental deletion or ransomware where appropriate.
- Verify DR cluster permissions before an incident occurs.

Never put access keys, passwords, tokens, or private keys into snapshot metadata, shell history, shared scripts, or incident tickets.

## 20. Common errors and troubleshooting

| Symptom | Possible cause | Resolution |
|---|---|---|
| Repository registration fails | Wrong type, path, or plugin | Verify repository type and plugin configuration |
| Filesystem repository verify fails | Missing `path.repo` on nodes or wrong mount/permissions | Verify config, mount path, and Elasticsearch user permissions |
| Snapshot reports `PARTIAL` | Some shards could not be snapshotted | Inspect `failures`, check primary shards, and create a new snapshot after fixing |
| Snapshot runs very slowly | Slow repository/network, large shards, or busy cluster | Check I/O, throughput, concurrency, and resource pressure |
| Snapshots not found on DR cluster | Different repository path/credentials or cluster cannot access the same storage | Register the exact repository, verify permissions and location |
| Restore reports index already exists | Target index name collision | Restore with rename or handle the target index per change plan |
| Global state restore causes conflicts | Snapshot has metadata differing from current cluster | Restore into an isolated cluster or disable global state when only indices are needed |
| Restore fails due to version | Target cluster is older or version path is unsupported | Choose a compatible cluster version; do not downgrade snapshots |
| Index restores but application fails | Missing plugins, analyzers, pipelines, aliases, or templates | Deploy dependencies and run smoke tests |
| Replicas unassigned after restore | Target cluster lacks nodes or replica setting is too high | Check allocation and capacity; adjust to match target |
| Repository full | Retention not running or rapid snapshot growth | Check SLM, disk space, and retention policies; do not delete blobs manually |
| Snapshot deletion frees little space | Blobs are still referenced by other snapshots | Expected incremental/shared blob behavior; review overall retention |
| Restoring security state changes credentials | Security feature state was restored | Use break-glass account and security recovery procedure |
| Copied `path.data` fails to start | Inconsistent files/metadata or node/version mismatch | Use Snapshot and Restore API and DR procedures |

## 21. Backup and restore checklist

**Repository**

- Is the repository outside the cluster's failure domain?
- Can all required nodes access the repository?
- Does repository verify succeed?
- Does only one cluster have write access to the repository at a time?
- Are credentials stored securely and accessible during DR?

**Snapshot**

- Does the snapshot scope match required indices/data streams/feature states?
- Is global state enabled/disabled per the goal?
- Does the snapshot have state `SUCCESS` with zero shard failures?
- Does snapshot metadata include environment, purpose, and backup run ID?
- Are alerts configured if the snapshot is too old or fails?

**Restore**

- Is the target cluster on a compatible version?
- Are plugins, analyzers, templates, pipelines, and aliases ready?
- Are index name conflicts controlled?
- Are global state and feature states restored intentionally?
- Have shard recovery and application smoke tests PASSED?

**Disaster recovery**

- Are RPO/RTO defined and measured in practice?
- Is there a repository in another failure domain?
- Is event replay/CDC in place if the snapshot interval exceeds RPO?
- Are restore drills conducted periodically?
- Have runbooks, owners, and access permissions been verified?

## 22. Hands-on exercises and self-check questions

### Exercise 1 — Comparing snapshots with copying the data path

Diagram a node's `path.data` alongside a snapshot repository. Explain which files change during indexing/merging and why direct copying can produce an inconsistent backup. Explain the difference between a shared filesystem repository and the data path.

### Exercise 2 — Creating a filesystem repository

1. Configure `path.repo` on a lab cluster.
2. Restart nodes following the appropriate procedure.
3. Register an `fs` repository.
4. Call the Verify Repository API.
5. Record the error if one node cannot access the mount path.

### Exercise 3 — Snapshotting and inspecting status

Create an index with sample data, take a snapshot with `wait_for_completion=true`, then inspect snapshot metadata and shard status. Test a nonexistent index case to compare `ignore_unavailable`.

### Exercise 4 — Restoring with rename

Restore an index under a new name. Verify count, mapping, settings, and queries. Attempt restoring to an existing name to observe the conflict, then use rename.

### Exercise 5 — SLM retention

Create a daily snapshot policy with retention. Check the policy, stats, and execution run. Set up an alert when no successful snapshot occurs within the RPO window.

### Exercise 6 — Restore drill

Use a read-only repository on a test cluster, restore a critical index, run smoke tests, and measure elapsed time. Calculate actual RPO/RTO and compare against targets.

### Questions

1. Why is copying `path.data` while Elasticsearch is running unsafe?
2. How does a snapshot repository differ from `path.data`?
3. How do incremental snapshots reuse segments?
4. Why must blobs inside a repository never be deleted via the OS?
5. Do snapshots stop indexing and search?
6. Does a shard-level snapshot equal a consistent cross-index transaction?
7. When is `include_global_state` needed?
8. How do feature states differ from global state?
9. Why should a `PARTIAL` snapshot not be treated as a complete backup?
10. Why does restore require compatible versions?
11. Why shouldn't global state be arbitrarily restored into a live production cluster?
12. Do replica shards replace snapshots?
13. How are RPO and RTO measured?
14. Why must restore drills be run periodically?

## 23. Official references

- [Snapshot and restore](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore): overview of snapshot repositories and restore.
- [Register a snapshot repository](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/register-snapshot-repository): registering repositories.
- [Create a snapshot](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-snapshot-create): creating snapshots via API.
- [Get snapshot information](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-snapshot-get): reading snapshot metadata.
- [Snapshot status API](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-snapshot-status): checking shard status.
- [Restore a snapshot](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-snapshot-restore): restoring indices and cluster state.
- [Snapshot Lifecycle Management](https://www.elastic.co/docs/manage-data/lifecycle/snapshot-restore): scheduling snapshots and retention.
- [Snapshot repository cleanup](https://www.elastic.co/docs/api/doc/elasticsearch/operation/operation-snapshot-cleanup-repository): checking/cleaning repositories with supported APIs.
- [Snapshot and restore troubleshooting](https://www.elastic.co/docs/troubleshoot/elasticsearch/snapshot-restore): resolving repository, snapshot, and restore failures.

**Remember:** Snapshots are an Elasticsearch-managed backup mechanism stored in an independent repository and supporting shard/segment-level incrementals. Directly copying `path.data` while a node runs does not guarantee consistency and does not replace the Snapshot API. Always verify repositories, inspect per-shard status, manage global state/feature states intentionally, restore onto compatible clusters, and drill recovery regularly to prove RPO/RTO.
