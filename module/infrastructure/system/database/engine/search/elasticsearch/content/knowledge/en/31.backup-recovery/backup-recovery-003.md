# Creating snapshots, selecting indices, and monitoring status

A snapshot is the backup mechanism provided by Elasticsearch to store index data and selected metadata in a snapshot repository. A complete snapshot can be used to restore indices after accidental deletion, data corruption, or infrastructure failure. Backup quality depends on three things: selecting the right data to protect, creating the snapshot successfully, and verifying that the snapshot can be used for restoration.

This lesson belongs to the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module teaches indexing, full-text search, and document analysis, from mappings, analyzers, Query DSL, and relevance scoring to aggregations and vector search; it also covers hands-on shard administration, query optimization, security, backup, and integrating Java or Spring Data Elasticsearch. Within the **Backup and Recovery** chapter, this article focuses on how to create snapshots, select indices or data streams, decide whether to include cluster state, track progress, and verify results.

## 1. How do snapshots work?

Elasticsearch takes snapshots at the shard level. Each shard is captured from a consistent data state of that shard while the cluster can continue receiving search and write requests. Snapshots do not require stopping the entire cluster, although backup operations still consume disk read, CPU, and network resources.

A snapshot repository is where Elasticsearch stores snapshot segments and metadata. A repository can reside on a shared filesystem or a storage service supported by Elasticsearch, such as object storage. The repository must be registered properly, and all required nodes must be able to access it according to the repository configuration.

Key characteristics to remember:

- **Snapshots are incremental:** subsequent snapshots can reuse segments already stored in the repository and only add new or changed data. Therefore, the logical size of each snapshot does not necessarily equal the number of newly written bytes.
- **Each snapshot has its own metadata:** snapshot name, start/end timestamps, list of indices, successful/failed shards, and operator-provided metadata.
- **A snapshot is not a copy of a node's data directory:** do not manually copy the Elasticsearch data directory to create a snapshot.
- **The repository is managed by Elasticsearch:** do not modify, rename, or delete files inside the repository using filesystem or object storage tools. Always use the Snapshot API to create and delete snapshots.
- **Snapshots do not replace every type of backup:** node configuration, keystore files, certificates, deployment configuration, external scripts, and data from other applications require their own backup procedures.

A single snapshot can contain multiple indices and data streams. However, a snapshot does not create a cross-cutting transaction across all indices in the cluster. Each shard has its own point of consistency; if the application needs to ensure a multi-index business process is at the same logical state, coordinate writes or create an application checkpoint before taking the snapshot.

## 2. Preparing and verifying the snapshot repository

Before creating a snapshot, the repository must be registered in the cluster. This lesson assumes a repository named **prod-repository** has been configured by an administrator with valid access permissions.

View the registered repository:

~~~http
GET _snapshot/prod-repository
~~~

Ask Elasticsearch to verify repository accessibility from the nodes:

~~~http
POST _snapshot/prod-repository/_verify
~~~

If verification fails, resolve the root cause before proceeding. Common errors include:

- The repository is not registered or the repository name is wrong.
- The required repository plugin is not installed on the nodes.
- Nodes cannot access the filesystem or object storage.
- Credentials, bucket permissions, or directory permissions are incorrect.
- Nodes see inconsistent repository configurations.
- The repository is already used by another cluster or was modified outside Elasticsearch.

For a filesystem repository, the path must be allowed in the node configuration according to Elasticsearch requirements. For object storage, plugins, endpoints, credentials, and access permissions must be configured according to the provider's documentation and the running version.

A shared repository must be protected from uncoordinated writes by multiple clusters. Do not mount the same repository across multiple independent clusters simultaneously without an Elasticsearch-supported mechanism and proper configuration; doing so can corrupt repository metadata.

After verification succeeds, confirm that the repository targets the right environment, the right storage region, and has appropriate protection policies. For critical data, consider restricted write permissions, versioning, or retention locks at the object storage layer when supported by the platform. These protection mechanisms must be designed alongside snapshot deletion procedures to avoid accidentally losing backups that need to be retained.

## 3. Selecting indices and data streams to back up

The **indices** field in a snapshot creation request specifies the indices or data streams to include in the backup. You can specify exact names or wildcard patterns.

For example, back up only the orders and customers indices:

~~~json
PUT _snapshot/prod-repository/orders-before-release?wait_for_completion=false
{
  "indices": "orders-2026.11,customers",
  "ignore_unavailable": false,
  "include_global_state": false,
  "partial": false,
  "metadata": {
    "purpose": "before-release",
    "owner": "search-platform"
  }
}
~~~

In this example:

- **indices** selects two specific indices.
- **ignore_unavailable: false** causes the request to fail if a requested index does not exist or cannot be included in the snapshot per API conditions.
- **include_global_state: false** excludes cluster-wide state from this snapshot. This is the right choice for a narrowly scoped index data backup, especially when you do not want to restore cluster configuration into another environment.
- **partial: false** requires that the snapshot not be considered complete if any shard to be backed up cannot be captured completely.
- **metadata** records information describing the snapshot's purpose; do not put passwords, API keys, or credentials in metadata.

You can select multiple indices using patterns:

~~~json
PUT _snapshot/prod-repository/logs-before-maintenance?wait_for_completion=false
{
  "indices": "logs-app-*,logs-api-*",
  "ignore_unavailable": false,
  "include_global_state": false,
  "partial": false,
  "metadata": {
    "purpose": "maintenance-window"
  }
}
~~~

Wildcard patterns are convenient for daily or per-application indices, but verify the actual set of matching indices before taking a snapshot. An overly broad pattern may include unrelated indices; an overly narrow pattern may miss critical indices.

If the `indices` field is omitted, the API may select a broader default scope than expected. In controlled backup procedures, explicitly specify the indices or data streams to protect, then verify the actual list in the snapshot metadata.

### Selecting data streams

For log, metric, or event workloads using data streams, you can specify the data stream name in the `indices` field:

~~~json
PUT _snapshot/prod-repository/logs-app-backup?wait_for_completion=false
{
  "indices": "logs-app",
  "ignore_unavailable": false,
  "include_global_state": false,
  "partial": false
}
~~~

The snapshot will include the data of the backing indices belonging to the data stream. When restoring, ensure the components needed to use the data stream—such as index templates and related metadata—are also prepared. Depending on the version and restore scope, you may need to snapshot cluster state or appropriate feature states; check the restore guide for the Elasticsearch version deployed.

### Handling unavailable indices

Two options must be understood separately:

| Option | Meaning | When to use |
|---|---|---|
| ignore_unavailable | Skip indices that are requested but unavailable per API conditions | Enable only when skipping missing indices is intentional |
| partial | Allow the snapshot to contain partial shards if some shards cannot be captured | Enable only when an incomplete backup is acceptable and a handling procedure exists |

For production backups, it is usually best to keep **ignore_unavailable: false** and **partial: false** so failures are surfaced clearly. If `ignore_unavailable` is enabled, a missing index may be absent from the snapshot while the process continues. If `partial` is enabled, the snapshot may complete with some failed shards. Both cases must be reflected in checks and alerts.

Before taking a snapshot, cross-check the required index list against the CAT API output:

~~~http
GET _cat/indices?v&h=health,status,index,pri,rep,docs.count,pri.store.size
~~~

You can store the expected index list in the application's or operations system's backup configuration. After the snapshot completes, compare that list with the `indices` field in the snapshot metadata to detect missing data.

## 4. Deciding whether to include cluster state in the snapshot

Cluster state contains cluster-level metadata such as persistent settings, templates, ingest pipelines, lifecycle policies, and other related configurations. A snapshot can store global cluster state depending on the **include_global_state** option.

For snapshots intended to restore a specific group of indices, typically set:

~~~json
{
  "include_global_state": false
}
~~~

This keeps the snapshot focused only on the selected data. When restoring to another cluster, administrators can proactively inspect and apply templates, pipelines, or policies suited to the target environment.

For cluster-level disaster recovery plans, saving cluster state and feature states may be necessary. In that case, you must clearly understand which metadata will be restored and its impact on the target cluster. Restoring cluster state can overwrite or alter existing configurations; do not enable it merely to get a "full backup" without a restore plan.

Key principles:

- **Application-level index backups:** select specific indices and consider disabling global state to reduce blast radius during restore.
- **Disaster recovery backups:** clearly define requirements for templates, persistent settings, ingest pipelines, lifecycle policies, and feature states.
- **System feature backups:** use the feature state mechanism provided by Elasticsearch for system features, following the version's documentation. Do not arbitrarily back up or restore individual Elasticsearch-managed system indices.
- **Restoring to another environment:** verify version compatibility, plugins, templates, security configuration, and dependencies before restoring global state.

Snapshot metadata should clearly document the purpose, owner, or change ticket. Do not put secrets in metadata because it can be read by anyone with permission to view snapshots.

## 5. Creating synchronous or asynchronous snapshots

The snapshot creation API can wait until completion or return immediately so the process continues in the background.

**Wait for completion:** use `wait_for_completion=true` when the snapshot is small or when the client can wait for the request to finish. The request only returns after the snapshot succeeds or fails.

~~~http
PUT _snapshot/prod-repository/customers-manual-backup?wait_for_completion=true
{
  "indices": "customers",
  "ignore_unavailable": false,
  "include_global_state": false,
  "partial": false
}
~~~

**Run asynchronously:** use `wait_for_completion=false` for large snapshots or operational workflows that need control returned promptly. After initiation, continue checking progress with the Snapshot Status API.

~~~http
PUT _snapshot/prod-repository/nightly-2026.11.29?wait_for_completion=false
{
  "indices": "orders-*,customers,logs-app",
  "ignore_unavailable": false,
  "include_global_state": false,
  "partial": false,
  "metadata": {
    "purpose": "nightly-backup",
    "backup_date": "2026-11-29"
  }
}
~~~

Repository and snapshot names in the examples are illustrative; snapshot names must be unique within a repository. Name them using a convention with date, environment, and purpose for easier searching, auditing, and automation.

Snapshots can increase disk read activity and network traffic. For clusters under heavy ingest or search load, choose an appropriate backup window and monitor impacts on latency, disk I/O, network, and recovery. Do not repeatedly trigger the same snapshot just because an asynchronous initial request returned before completion.

## 6. Monitoring running snapshots

When a snapshot is created with `wait_for_completion=false`, use the Snapshot Status API to check progress:

~~~http
GET _snapshot/prod-repository/nightly-2026.11.29/_status
~~~

To view running snapshots across repositories:

~~~http
GET _snapshot/_status
~~~

The status response provides snapshot- and shard-level information, such as:

- **state:** current state of the snapshot.
- **shards_stats.total:** total number of shards processed in the snapshot status.
- **shards_stats.done:** number of shards that finished processing; also check `failed` to see if any errors occurred.
- **shards_stats.failed:** number of failed shards.
- **indices:** progress details per index and shard, including status and size or timing information when provided by the API.

A running snapshot may show the count of successful shards increasing over time. Do not treat a snapshot as successful simply because the create snapshot API returned an HTTP success code; for asynchronous requests, that only confirms the operation was initiated.

Condensed example response:

~~~json
{
  "snapshots": [
    {
      "snapshot": "nightly-2026.11.29",
      "repository": "prod-repository",
      "state": "IN_PROGRESS",
      "shards_stats": {
        "initializing": 1,
        "started": 2,
        "finalizing": 0,
        "done": 5,
        "failed": 0,
        "total": 8
      }
    }
  ]
}
~~~

Detailed response structure may vary by Elasticsearch version and endpoint called. Rely on actual status fields, shard counts, and failure lists rather than assuming all snapshots have the same shard count or completion time.

### Monitoring snapshot-level status

The Status API is used to inspect detailed progress of a running snapshot. Once the snapshot finishes, retrieve the final metadata using the Get Snapshot API:

~~~http
GET _snapshot/prod-repository/nightly-2026.11.29
~~~

List snapshots in a repository:

~~~http
GET _snapshot/prod-repository/_all
~~~

Final metadata helps confirm:

- Whether the snapshot has state **SUCCESS** or an incomplete state.
- Start and end timestamps.
- List of indices/data streams stored.
- Total, successful, and failed shard counts in the snapshot metadata.
- List of per-index/shard failures, if any.
- Metadata describing the backup purpose.

Once a snapshot has completed, calling the status API again does not replace inspecting the final metadata. Use the Get Snapshot API to evaluate storage results after the process ends.

## 7. Handling slow or failed snapshots

When a snapshot takes longer than expected, first determine what state the snapshot is in and which shards have not completed. Then inspect nodes, repository, disk space, and I/O activity.

Common causes:

| Symptom | Possible cause | What to check |
|---|---|---|
| Some shards have not started | Shards are initializing, relocating, or node is not ready | Cluster health, shard allocation, and recovery |
| Snapshot stalls on a shard | Busy node, slow disk I/O, or large shard | Node stats, disk latency, recovery, and tasks |
| Repository verification failed | Incorrect storage permissions or connectivity | Repository settings, plugins, credentials, and network |
| One or more shards failed | Shard unavailable or repository read/write error | `failures` field in snapshot status and node logs |
| Snapshot increases cluster load | High volume of new data or storage/network bottleneck | Disk I/O, throughput, indexing/search latency |
| Snapshot finished but missing indices | Wrong selection pattern or `ignore_unavailable` enabled | Snapshot metadata and expected index list |

Investigation steps:

1. Call the Snapshot Status API to identify the running snapshot and shards.
2. Check cluster health and the list of unassigned shards.
3. Inspect logs of relevant nodes for repository or I/O errors.
4. Check repository access permissions and available capacity.
5. Compare requested indices against snapshot metadata after the process completes.
6. If the snapshot failed, fix the root cause, run a new snapshot with an appropriate name, and document the incident.

Do not manually delete repository files to "free up space" for snapshots. Do not delete snapshots currently used by another process. Use the Snapshot Delete API and retention policies to manage backup lifecycles.

## 8. Verifying a snapshot after completion

An API response with a successful state is a necessary condition, but a reliable backup process also requires verifying scope and restorability.

### Checking metadata and shard counts

Retrieve snapshot metadata:

~~~http
GET _snapshot/prod-repository/nightly-2026.11.29
~~~

Verify:

- Snapshot and repository names match the environment.
- The index/data stream set contains all required data.
- The successful shard count equals the expected shard count.
- There are no unaccepted shard failures.
- `include_global_state` matches the backup purpose.
- Creation timestamp and metadata match the schedule.

If a snapshot has state `PARTIAL` or has failed shards, treat it as an incomplete backup for the affected indices. Only accept a partial snapshot with an explicit decision, exact knowledge of missing data, and a compensatory backup plan.

### Testing restorability

The strongest verification is performing a test restore in a test environment or isolated cluster. Before restoring, ensure the repository is registered on the target cluster and the Elasticsearch versions are compatible.

Example of restoring an index under a different name to verify:

~~~json
POST _snapshot/prod-repository/nightly-2026.11.29/_restore
{
  "indices": "customers",
  "ignore_unavailable": false,
  "include_global_state": false,
  "rename_pattern": "(.+)",
  "rename_replacement": "restore_test_$1",
  "include_aliases": false
}
~~~

The index name is prefixed with `restore_test_` to avoid overwriting an index in use. Before restoring into a shared environment, ensure the target index name does not already exist and does not conflict with existing aliases or data streams.

After restoring:

~~~http
GET _cat/indices?v&h=health,status,index,docs.count,pri.store.size
~~~

Verify document count, mapping, required settings, and run representative queries. For critical applications, test both read and write flows against the restored copy in a safe environment.

Restore testing must be performed periodically, not only after the first snapshot is created. A backup that has never been test-restored still carries risks regarding repository permissions, versions, mappings, plugins, and cutover procedures.

## 9. Snapshot lifecycle management

Incremental snapshots save duplicate data in the repository, yet the number of snapshots and metadata still grow over time. A retention policy aligned with RPO, RTO, audit requirements, and storage cost is required.

You can use Snapshot Lifecycle Management (SLM) to automate scheduled snapshot creation and delete old snapshots per retention rules. SLM is suitable for periodic backup schedules; you still need to check actual status and alert when snapshots fail.

Example SLM policy creating a daily snapshot and keeping up to 30 snapshots:

~~~json
PUT _slm/policy/daily-backup
{
  "schedule": "0 30 1 * * ?",
  "name": "<daily-{now/d}>",
  "repository": "prod-repository",
  "config": {
    "indices": "orders-*,customers,logs-app",
    "ignore_unavailable": false,
    "include_global_state": false,
    "partial": false
  },
  "retention": {
    "expire_after": "30d",
    "min_count": 7,
    "max_count": 30
  }
}
~~~

The cron schedule in this example runs daily at 01:30 according to Elasticsearch's schedule; check timezone and execution timing in your deployment environment. Retention attempts to keep at least 7 snapshots even if some are older than `expire_after`, while capping the maximum count at 30. Values must be chosen based on storage requirements and repository capacity.

View the policy:

~~~http
GET _slm/policy/daily-backup
~~~

Run the policy manually to test:

~~~http
POST _slm/policy/daily-backup/_execute
~~~

View SLM status:

~~~http
GET _slm/status
~~~

View recent snapshot history:

~~~http
GET _slm/stats
~~~

SLM enables automation but does not replace monitoring. Set alerts when the latest successful snapshot is too old, a snapshot fails, `failed` shards exceed 0, retention stops running, or the repository becomes unreachable.

## 10. Designing a backup workflow around recovery objectives

Two metrics must be defined upfront:

- **RPO (Recovery Point Objective):** the maximum amount of data an organization can afford to lose during an incident. A 24-hour RPO typically requires at least one successful snapshot per day, accounting for snapshot creation time.
- **RTO (Recovery Time Objective):** the maximum time to restore service. RTO depends on data volume to restore, storage/network throughput, shard count, node count, allocation time, and application verification.

Snapshot frequency must match the RPO. A snapshot that runs daily yet regularly takes 10 hours to complete does not mean the system has an exact 24-hour RPO in every situation. Track the timestamp of the latest successful snapshot, not just when the schedule starts.

RTO must be measured via restore tests. Downloading data from the repository is only part of the work; the cluster must also open shards, restore metadata, allocate replicas, warm caches if needed, and verify the application.

A backup workflow may include:

1. Identify required indices/data streams and metadata.
2. Verify the repository before the backup schedule or periodically.
3. Create snapshots with `ignore_unavailable` and `partial` set according to an explicit policy.
4. Monitor status until completion.
5. Verify the index list, shard counts, and failures.
6. Record the latest successful snapshot and completion time.
7. Run scheduled restore tests.
8. Enforce retention and protect the repository.
9. Alert when RPO, expected RTO, or snapshot health is violated.

## 11. Common mistakes

- **Looking only at HTTP 200 on the create snapshot request:** an asynchronous request may have only started; you must check the final status.
- **Omitting `indices`:** may back up a broader scope than expected.
- **Using overly broad wildcards:** snapshots include many unrelated indices, wasting storage and prolonging restore.
- **Enabling `ignore_unavailable` without checking the missing list:** backups may silently skip critical indices.
- **Enabling `partial` so snapshots always "succeed":** results may be missing shard data.
- **Always enabling `include_global_state`:** restores may bring in cluster settings incompatible with the target environment.
- **Backing up indices only while forgetting required metadata:** templates, pipelines, lifecycle policies, or feature states may need separate management.
- **Copying repository files with external tools:** can break metadata and snapshot integrity.
- **Not testing restores:** backups may fail to meet requirements when a real incident occurs.
- **Not managing retention:** the repository grows unexpectedly or deletes needed backups.
- **Not tracking the latest successful snapshot timestamp:** a running schedule does not guarantee data is protected.

## 12. Snapshot creation and monitoring checklist

- [ ] Repository is registered and verified successfully.
- [ ] Repository has appropriate access permissions and storage capacity.
- [ ] Required list of indices/data streams is defined.
- [ ] Wildcards are checked before execution.
- [ ] `ignore_unavailable` and `partial` are set according to the backup policy.
- [ ] `include_global_state` is chosen based on restore intent.
- [ ] Snapshot name and metadata allow tracing its purpose.
- [ ] Asynchronous snapshots are monitored through to their final status.
- [ ] Successful and failed shard counts are checked.
- [ ] Index list in the snapshot matches the expected list.
- [ ] Latest successful snapshot meets the RPO.
- [ ] Restore tests are run periodically to validate RTO.
- [ ] SLM retention and alerting are checked.
- [ ] Repository is protected and not manually modified.

A snapshot only becomes a reliable part of a recovery plan when the organization knows exactly what data is stored, how the snapshot completed, and that it can be restored within the required time. Combine explicit index selection, end-to-end status checks, intentional global state management, and periodic restore testing to catch errors before a real incident happens.
