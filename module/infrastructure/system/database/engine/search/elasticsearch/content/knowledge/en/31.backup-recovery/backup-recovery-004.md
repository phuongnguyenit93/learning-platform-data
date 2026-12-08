# Snapshot Lifecycle Management and Retention Policies

Snapshot Lifecycle Management (SLM) automates scheduled Elasticsearch snapshot creation and manages retention periods. Instead of waiting until an incident occurs to create a backup, administrators define the snapshot repository, schedule, data scope, and retention policy. Elasticsearch executes snapshots periodically, records success/failure status, and deletes expired snapshots according to the policy.

SLM is one part of a backup/recovery strategy. It does not replace restore testing, repository credential management, or planning Recovery Point Objective (RPO) and Recovery Time Objective (RTO). A policy showing green every day is still insufficient if the repository is unreachable during a disaster or the snapshots have never been test-restored.

## 1. Snapshots, repositories, and SLM

A snapshot is a consistent backup of one or more indices, data streams, and selected portions of cluster state. Snapshots are stored in a **snapshot repository**, typically a shared filesystem or object storage such as S3. Elasticsearch organizes snapshots incrementally: subsequent snapshots reuse existing segments and only write necessary new data. Therefore, daily snapshots do not mean copying all data every day.

Three concepts to distinguish:

| Component | Responsibility | Example |
|---|---|---|
| Snapshot repository | Stores snapshot data and repository metadata | Shared filesystem, S3 bucket |
| Snapshot | A backup point created at a specific point in time | `orders-daily-2026.11.29` |
| Snapshot Lifecycle Management | Schedules snapshot creation and applies retention policies | Daily snapshot, retain for 30 days |

SLM manages snapshot lifecycles; Index Lifecycle Management (ILM) manages index lifecycles. Both mechanisms can operate simultaneously, but they handle two different resource types:

| Mechanism | Manages | Example actions |
|---|---|---|
| ILM | Indices and data stream backing indices | Rollover, shrink, migrate tier, delete index |
| SLM | Snapshots in a repository | Create scheduled snapshots, delete expired snapshots |

Deleting an index via ILM does not automatically delete snapshots stored in a repository. Conversely, SLM retention does not delete live indices in the cluster. Both online data retention and backup retention must be designed separately.

## 2. Defining RPO, RTO, and backup scope

Before creating a policy, determine how much data loss and downtime the application can tolerate:

- **RPO (Recovery Point Objective):** the maximum period of data that can be lost, measured from the latest usable backup point.
- **RTO (Recovery Time Objective):** the target time to restore the service to a state that meets business requirements.

For example, if RPO is 24 hours, daily snapshots can be a starting point, but you must also account for failed or long-running snapshots. If RPO is 15 minutes, daily snapshots do not meet the requirement; additional architecture such as replication or replay-capable pipelines is required.

RPO/RTO should be defined per data group:

| Data group | Reference RPO | Restore requirements |
|---|---|---|
| Critical transactional indices | Short, per business requirements | Prioritize fast recovery, verify integrity and mappings |
| Operational logs/metrics | Can tolerate longer backup intervals | Restore by time range or specific indices |
| Historical data for audit | Per compliance policy | Long-term backup retention, verify readability |
| Cluster and security configuration | Per configuration change frequency | Procedures to restore templates, settings, feature states, and access permissions |

The snapshot scope must include the exact indices, data streams, feature states, and cluster metadata the system needs to operate. Backing up data indices alone may be insufficient if restoration also requires mapping templates, ingest pipelines, lifecycle policies, or security configurations.

## 3. Preparing the snapshot repository

SLM can only create snapshots in a registered and verified repository. The repository must be configured before creating a policy.

### Shared filesystem repository

For `fs` repositories, the snapshot storage path must be within `path.repo` and mounted identically across eligible nodes. Example in `elasticsearch.yml` on relevant nodes:

```yaml
path.repo:
  - /mnt/es-snapshots
```

After updating configuration, restart nodes according to the deployment procedure. Register the repository:

```http
PUT _snapshot/production-fs
{
  "type": "fs",
  "settings": {
    "location": "/mnt/es-snapshots/production",
    "compress": true
  }
}
```

The path must exist and have appropriate read/write permissions for the user running Elasticsearch. In a multi-node cluster, all nodes that may participate in snapshot/restore must see the exact same truly shared repository. If each node points to a different local directory with the same name, the repository will not work properly.

### Object storage repository

For production data, object storage is often more convenient because it decouples the backup lifecycle from Elasticsearch servers. Example registering an S3 repository:

```http
PUT _snapshot/production-s3
{
  "type": "s3",
  "settings": {
    "bucket": "company-es-backups",
    "base_path": "production/elasticsearch",
    "client": "default"
  }
}
```

S3 client credentials are stored in the Elasticsearch keystore on nodes needing repository access, such as `s3.client.default.access_key`, `s3.client.default.secret_key`, or the corresponding session token. Do not write access keys and secret keys into repository registration requests, YAML files in Git, or deployment logs. Repository plugins/clients and bucket access permissions must be prepared according to the running version and platform.

### Verifying the repository

After registration, run verify:

```http
POST _snapshot/production-s3/_verify
```

Inspect the registered repository:

```http
GET _snapshot/production-s3
```

Verification confirms nodes can access the repository under the current configuration. It does not prove that snapshots have been created, retention runs properly, or restores will meet RTO. Those must be validated via test snapshots and restore drills.

## 4. Creating a snapshot policy with SLM

An SLM policy consists of a schedule, snapshot name, repository, snapshot scope configuration, and retention policy. The following example creates a snapshot daily at 01:30 UTC, includes log and order indices, excludes global cluster state, and retains backups within defined limits:

```http
PUT _slm/policy/production-daily
{
  "schedule": "0 30 1 * * ?",
  "name": "<production-daily-{now/d}>",
  "repository": "production-s3",
  "config": {
    "indices": ["logs-*", "orders-*"],
    "ignore_unavailable": true,
    "include_global_state": false,
    "metadata": {
      "environment": "production",
      "managed_by": "slm"
    }
  },
  "retention": {
    "expire_after": "30d",
    "min_count": 7,
    "max_count": 60
  }
}
```

In this example, the schedule expression uses Elasticsearch cron syntax with the seconds field first. The snapshot name uses date math so each run generates a distinct name by date. Choose a timezone and run time suited to the backup window, ingest load, and system maintenance hours.

`indices` accepts index names, wildcards, or data streams per configuration. `ignore_unavailable: true` allows the snapshot to continue when an item in the list does not exist or is unavailable; consider carefully if every index is mandatory in the backup. If set to `false`, errors with unavailable indices can prevent the snapshot from completing as desired.

`include_global_state: false` is appropriate when you only want to back up selected data and do not want restores to overwrite the target cluster's global cluster state. If you need to protect cluster configurations or feature states, design an appropriate snapshot scope and verify restore procedures separately for each feature. Do not assume a snapshot containing only data indices is sufficient to rebuild the entire environment.

### Running the policy immediately to test

You do not need to wait for the scheduled run to test a policy. You can trigger execution directly:

```http
POST _slm/policy/production-daily/_execute
```

The API returns details of the initiated snapshot. The snapshot may take time to complete; monitor status using the APIs in the monitoring section.

## 5. Designing retention policies

A retention policy determines which snapshots are kept and which can be deleted. SLM supports three commonly used limits:

| Property | Meaning | Example |
|---|---|---|
| `expire_after` | Maximum age of a snapshot before becoming eligible for deletion | `30d` |
| `min_count` | Minimum number of snapshots to retain | `7` |
| `max_count` | Maximum number of snapshots to retain | `60` |

These conditions work together so retention keeps a minimum number of snapshots while removing snapshots that exceed the age or count limits set by the policy. For example, `expire_after: 30d`, `min_count: 7` means at least the seven most recent snapshots are protected from age-based deletion; if the snapshot schedule is interrupted, the most recent copies can still be preserved. `max_count` caps the number of copies accumulated when the policy runs regularly.

Choose retention based on RPO/RTO, audit requirements, repository capacity, and restorability. Do not set `max_count` too low if many recovery points are needed over a long period. Also do not set `min_count` higher than sustainable capacity or expected snapshot count if the policy has just started running.

### Multi-tier retention example

A system can use two separate policies:

| Policy | Schedule | Reference retention | Purpose |
|---|---|---|---|
| Daily | Every day | 30 days, minimum 7 copies | Recent operational recovery |
| Weekly | Every week | 180 days, minimum 8 copies | Long-term recovery and audit |

Both policies can share the same repository, but they need distinct snapshot names and clearly defined index scopes. Snapshot data is incremental in the repository, so actual storage cost depends on the number of segments still referenced by snapshots, not merely the sum of individual snapshot sizes displayed.

### Retention does not replace object storage lifecycle policies

Do not configure S3 lifecycle rules or external tools to delete objects in the repository folder by age. A snapshot repository manages metadata and blobs that may be referenced by multiple snapshots simultaneously. Deleting objects directly outside Elasticsearch can corrupt the repository and make snapshots unrestorable.

Let SLM delete snapshots according to retention. If using object storage lifecycle/immutability policies, design them to be compatible with snapshot retention periods, SLM deletion workflows, and the official documentation for the repository type. Never let a lifecycle rule delete objects Elasticsearch still needs.

## 6. Monitoring SLM status and history

SLM must be monitored like a production job. An existing policy does not mean snapshots have succeeded. Monitor the operation mode, last run, successful/failed snapshots, and retention failures.

Check overall status:

```http
GET _slm/status
```

List policies:

```http
GET _slm/policy
```

Check status of a single policy:

```http
GET _slm/policy/production-daily/_status
```

View SLM statistics:

```http
GET _slm/stats
```

List snapshots in a repository:

```http
GET _snapshot/production-s3/_all
```

Check status of a running or completed snapshot:

```http
GET _snapshot/production-s3/production-daily-2026.11.29/_status
```

Signals to monitor:

- Policy is stopped or SLM is not in the expected operation mode.
- `last_success` is too old relative to the schedule.
- `last_failure` changes or consecutive snapshots fail.
- Snapshot duration increases unusually and overlaps with the next scheduled run.
- Retention execution fails or snapshot count grows beyond expectations.
- Repository is unreachable, credentials expire, or object storage capacity/quota nears its limit.

Alert based on time elapsed since the latest successful snapshot, not only on error logs. For example, if a policy runs daily but `last_success` is 48 hours old, an alert should fire even if the scheduler is not reporting an explicit error.

## 7. Troubleshooting snapshot and retention failures

When a snapshot fails, check errors in order:

1. Is the repository registered and verified successfully?
2. Can all relevant nodes access the filesystem/object storage?
3. Are credentials valid with required read/write/list/delete permissions?
4. Do selected indices/data streams exist, and are they open and available?
5. Does the cluster have failed shards, departing nodes, or prolonged recovery?
6. Is the repository hitting quota, capacity, throttling, or network errors?
7. Is a previous snapshot still running, causing the next run to be delayed or skipped?

Inspect snapshot status and error details:

```http
GET _snapshot/production-s3/_all
GET _slm/stats
GET _cluster/health?pretty
```

If retention is not running, check SLM status, retention schedule, delete permissions in the repository, and errors recorded in SLM stats. Do not manually delete objects to free space. If the repository is broken, restore access and verify the repository before resuming snapshots or retention.

## 8. Restoring snapshots and verifying restorability

A snapshot is only valuable if it can be restored. Before a production recovery, use a test cluster or a differently named target index to verify the snapshot and application workflow.

### Listing and inspecting snapshots

```http
GET _snapshot/production-s3/_all
GET _snapshot/production-s3/production-daily-2026.11.29
```

Inspect included indices/data streams and snapshot status, checking creation time, Elasticsearch version, successful/failed shard counts, and data scope.

### Restoring to a different index name

If the original index still exists, you cannot restore directly over an open index. You can rename indices during restore for verification:

```http
POST _snapshot/production-s3/production-daily-2026.11.29/_restore
{
  "indices": "orders-*",
  "include_global_state": false,
  "rename_pattern": "(.+)",
  "rename_replacement": "restore-$1"
}
```

After restoring, inspect the new indices:

```http
GET _cat/indices/restore-*?v
GET restore-orders-*/_count
GET restore-orders-*/_mapping
```

Compare document counts, mappings, settings, data over time ranges, and business queries. For data streams or feature states, use the corresponding restore procedures and verify required templates/metadata.

### Restoring to replace an existing index

If you need to restore back to the original index name in the same cluster, the typical workflow is:

1. Stop or redirect writers so no changes occur during restoration.
2. Switch aliases or ensure the application does not write to the index being replaced.
3. Close or delete the target index according to a validated plan; restore does not overwrite open indices.
4. Call restore with the desired index name and wait for shard recovery.
5. Verify mappings, settings, document counts, aliases, and business queries.
6. Re-enable traffic and monitor indexing/search errors.

Do not delete the current index before confirming the snapshot is valid, the repository is readable, and a rollback plan is ready. If restoring to another cluster, ensure target version compatibility; a snapshot created by a newer version cannot be restored to an older Elasticsearch version.

## 9. Global state, feature states, and cluster recovery

A snapshot can contain global cluster state and feature states depending on configuration. Global state can include cluster settings and metadata needed to rebuild an environment; feature states store data belonging to specific Elastic Stack features. During restore, applying global state to a running cluster can affect existing settings, templates, or metadata.

Therefore, explicitly choose one of two goals:

- **Restoring index data:** restore needed indices/data streams, typically setting `include_global_state: false` to limit impact on the target cluster.
- **Restoring environment/cluster state:** use a snapshot containing the necessary metadata/feature state components and execute on the target cluster per proper procedures after evaluating conflicts and access permissions.

Do not assume an index-pattern snapshot automatically restores all application configurations, security realms, API keys, ingest pipelines, or lifecycle policies. Inventory the components needing backup and verify how snapshot/restore is supported for each feature in the running version.

## 10. Shared repositories and disaster recovery clusters

A snapshot repository can be registered on another cluster for disaster recovery. However, never allow multiple clusters to write to the same repository. A common safe pattern is for the primary cluster to write snapshots while the DR cluster registers the repository in read-only mode:

```http
PUT _snapshot/production-s3-dr
{
  "type": "s3",
  "settings": {
    "bucket": "company-es-backups",
    "base_path": "production/elasticsearch",
    "client": "default",
    "readonly": true
  }
}
```

The DR cluster only reads the repository to list and restore snapshots. Do not let the DR cluster run an SLM policy writing to the same repository. If independent backups from DR are needed, use a separate repository with separate write permissions and plans.

A snapshot repository is not a real-time synchronization mechanism. The timestamp of the latest snapshot defines the RPO boundary for backup-based restores. If the required RPO is shorter than the snapshot interval, combine replayable data sources, replication, or an additional recovery architecture.

## 11. Restore drills and measuring RTO

A policy is only considered reliable once the organization has tested restoration. Schedule periodic drills in an isolated environment:

1. Select the latest snapshot and an older snapshot according to retention requirements.
2. Register the repository on a test cluster in read-only mode if sharing a repository.
3. Verify the repository and list restorable snapshots.
4. Restore indices under a new name or into the test cluster.
5. Verify shard health, mappings, document counts, sample data, and business queries.
6. Record the time from start until the application can use the data; this is the actual metric to compare against RTO.
7. Clean up test data per procedure without touching the original backup repository.

Measure data transfer time, shard recovery, template/alias initialization, and application testing time separately. A snapshot may restore cleanly from Elasticsearch's perspective while the application remains unready if secrets, templates, pipelines, or external configurations are missing.

## 12. Production SLM build checklist

- [ ] RPO, RTO, index/data stream scope, and cluster/feature state backup requirements are defined.
- [ ] Repository is registered with durable storage, credentials, and proper access permissions.
- [ ] Repository verify has been run on the cluster.
- [ ] SLM policy is created with schedule, unique snapshot name, and clear data scope.
- [ ] `expire_after`, `min_count`, and `max_count` are configured per retention and capacity.
- [ ] Policy has been manually executed as a test and snapshot completion confirmed.
- [ ] Last success, failures, duration, SLM stats, and repository capacity are monitored.
- [ ] Alerts are configured when the latest successful snapshot becomes too old.
- [ ] No external lifecycle rules delete objects directly inside the repository.
- [ ] Periodic restore tests are performed and actual RTO is measured.
- [ ] Shared repository is verified in read-only mode on the DR cluster.
- [ ] Recovery runbooks, access permissions, credentials, and owners are documented.

SLM helps automate snapshot schedules and retention, yet backup reliability also depends on the repository, data scope, credentials, monitoring, and restorability. Only when RPO/RTO are clearly defined, policies are validated with actual snapshots, and restores are drilled regularly do snapshots become a trustworthy part of an Elasticsearch recovery plan.
