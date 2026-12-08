# Protecting Repositories, Access Permissions, and Handling Failed Snapshots

A snapshot is a backup created by Elasticsearch from a running cluster and stored in a **snapshot repository** located outside the cluster. A repository typically holds business data, index metadata, cluster state, and potentially feature states for Security, Kibana, Fleet, or other components. Protecting the repository therefore protects the availability, confidentiality, and integrity of the system.

A secure repository requires least-privilege access, properly stored credentials, encrypted transport, appropriate retention policies, and the rule that only one cluster writes. When a snapshot fails, identify whether the error occurred at the repository, node, shard, permission, or SLM policy layer before retrying. This lesson covers registering and securing repositories, snapshot authorization, error tracking, data recovery, and verifying backups.

## 1. What does a snapshot repository store?

A snapshot repository is external storage outside the cluster, such as AWS S3, Google Cloud Storage, Azure Blob Storage, or a shared filesystem. Elasticsearch manages metadata and blobs inside the repository in its own format. A snapshot is not a directory containing copies of a node's data directory files.

When taking a snapshot, Elasticsearch copies the necessary Lucene segments. Because segments are immutable, subsequent snapshots can reuse existing segments and write only new data. This mechanism makes snapshots incremental and reduces transfer and storage usage. Each snapshot can still be treated as a logically independent unit. When deleting a snapshot via API, Elasticsearch removes only data no longer referenced by any other snapshot.

Snapshots can include cluster state, regular indices, data streams, and feature states when configured. Only open indices are included in a snapshot; closed indices are skipped. Feature states contain system data serving specific features, such as Security, Kibana, or Fleet configurations. This is why a repository can contain sensitive information even when application data is encrypted at another layer.

Snapshots do not replace node configuration backups. Files such as `elasticsearch.yml`, `elasticsearch.keystore`, TLS private keys, realm configuration files, and files in `$ES_PATH_CONF` must be protected and backed up separately per node. Because these files can hold credentials or private keys, backup copies must be encrypted and strictly access-controlled.

```mermaid
flowchart TD
    C[Elasticsearch cluster] --> S[Snapshot operation]
    S --> M[Snapshot metadata]
    S --> L[Lucene segments]
    S --> F[Feature states if selected]
    M --> R[External snapshot repository]
    L --> R
    F --> R
    N[Node config, keystore, TLS keys] --> B[Separate configuration backup]
```

Only snapshots via the Snapshot API or SLM are supported backup and restore methods in Elasticsearch. Directly copying a node's data directory—even with the node stopped or via filesystem snapshots—does not produce a consistent cluster backup and is not a supported recovery method.

## 2. Defining repository scope and sensitivity

Before creating a repository, determine what data is protected, who has read/write access, and which clusters will use the repository.

| Data type | Examples | Protection requirements |
|---|---|---|
| Business data | Customers, orders, payments, events, logs | Restrict access to operations and application teams; encrypt in transit and at rest |
| Cluster state | Persistent settings, index templates, ingest pipelines, ILM policies, stored scripts | Allow only personnel responsible for backup/restore to manage |
| Security feature state | System indices storing users, roles, API key metadata, and Security config | Dedicated repository or strict access policy; protect integrity as well |
| Kibana/Fleet/feature state | Saved objects, Fleet settings, integrations, alerting configuration | Protect according to sensitivity of configurations and integration data |
| External node configuration | Keystores, certificates, private keys, realm files | Back up separately, encrypt, and enforce OS/secret-manager access controls |

In particular, snapshots containing the Security feature state can include usernames, password hashes, and other sensitive data. Password hashes do not automatically grant login access, yet someone able to modify the repository could alter a snapshot to plant unauthorized access configurations. Consequently, write access to a repository is as sensitive as Security administration privileges.

A useful pattern is separating regular data repositories from cluster-state/security repositories. Policies for cluster state can run less frequently, maintain separate retention, and allow only a restricted admin group to read or write. During recovery, operators can restore the exact feature state instead of restoring the entire cluster.

## 3. Repository protection principles

### 3.1. Only one cluster may write to a repository

If multiple clusters need to read the same repository, only one cluster may register the repository with write permissions. All other clusters must register it with `readonly: true`. Two clusters writing to the same repository can corrupt repository metadata or contents.

For example, a production cluster creates snapshots while a DR cluster reads them for testing or restoration:

```http
PUT _snapshot/company_backup
{
  "type": "s3",
  "settings": {
    "bucket": "company-es-backup",
    "base_path": "production/search",
    "readonly": true
  }
}
```

The snippet above is for the DR cluster. On the production cluster acting as writer, register the same bucket/prefix with `readonly` omitted or set to `false`. Bucket names and `base_path` are illustrative. Ensure both clusters reference the exact same repository identity and only one side has write capability.

`readonly: true` is an Elasticsearch-side safeguard. Supplement it with an IAM or bucket policy so the DR cluster's credentials only have object read permissions. That way, a misconfiguration in Elasticsearch cannot easily turn the DR cluster into a writer.

### 3.2. Do not modify repository contents with external tools

Never delete, rename, move, or overwrite files/blobs inside a repository using shells, storage SDKs, bucket UIs, or file-sync utilities. Do not run cloud provider lifecycle rules or garbage-collection tasks in a way that deletes objects Elasticsearch still references.

Use only the Snapshot API, SLM, or supported snapshot management features to create and delete snapshots. If an entire repository must be deleted, first unregister the repository from clusters and verify no cluster is still using it; then follow change-controlled storage deletion procedures.

### 3.3. Protecting confidentiality, integrity, and availability

- **Confidentiality:** encrypt data in transit with TLS and at rest via storage encryption; restrict object read permissions.
- **Integrity:** restrict write/delete permissions, enable versioning or provider-appropriate immutability mechanisms, and monitor policy and credential changes.
- **Availability:** use storage with suitable durability and consistency, adequate capacity, stable networking, and a recovery plan if the storage/region fails.
- **Isolation:** store backups in a separate account, project, or security boundary from the production cluster when the operating model permits.
- **Verifiability:** log operations, verify repositories, run test snapshots, and drill restores periodically.

If Object Lock/WORM or storage-level retention locks are enabled, design lock durations and SLM retention to be compatible. SLM may attempt to delete a snapshot while storage blocks object deletion before the lock expires. This operational conflict must be tested in advance; do not enable immutable policies without verifying deletion and recovery workflows.

## 4. Credentials and secure settings

Never place access keys, secret keys, session tokens, service account private keys, or passwords into repository registration requests, application YAML files, Git, or documentation. Repository settings can be read via API; only non-sensitive settings belong in the request body.

For self-managed Elasticsearch, repository plugin credentials are stored in the Elasticsearch keystore on every node. For AWS S3, for example, add access key and secret key:

```shell
bin/elasticsearch-keystore add s3.client.default.access_key
bin/elasticsearch-keystore add s3.client.default.secret_key
```

A session token can be added when using temporary credentials:

```shell
bin/elasticsearch-keystore add s3.client.default.session_token
```

In production, prefer IAM instance profiles, container roles, or workload identities when supported by the environment. This minimizes static key distribution and supports automatic credential rotation. If static keys are unavoidable, create a dedicated snapshot identity, restrict permissions to the required bucket/prefix, and schedule rotation.

Repository plugin secure settings must exist on all nodes that may participate in snapshots or restores. For S3, credential settings are reloadable; after updating the keystore on every node, call the Nodes reload secure settings API to apply them to subsequent snapshot operations. The API requires the keystore password if the keystore is password-protected:

```http
POST _nodes/reload_secure_settings
{
  "secure_settings_password": "<keystore-password>"
}
```

Do not put actual passwords in logs or shell history. In-flight operations may continue using old values; only snapshot operations started after reload completes use the new credentials.

For GCS, Azure, or other repository plugins, credential storage depends on the plugin and deployment type. Always consult repository plugin docs for your exact version; apply the same principle that credentials belong in secure settings or environment-managed identities.

## 5. Registering and verifying repositories

### 5.1. Shared filesystem repository

For `fs` repositories, `path.repo` must be configured on all relevant master-eligible and data nodes. The path must point to the same shared filesystem with appropriate read/write permissions on every node. Never use a single node's local disk as a repository for a distributed cluster.

Node configuration example:

```yaml
path.repo:
  - /mnt/elasticsearch-backups
```

After updating this static setting, restart nodes per deployment procedures. Register the repository:

```http
PUT _snapshot/fs_backup
{
  "type": "fs",
  "settings": {
    "location": "/mnt/elasticsearch-backups/production",
    "compress": true
  }
}
```

The `location` directory must lie within a path permitted by `path.repo`. Verify mounts, UIDs/GIDs, directory permissions, and accessibility across all nodes capable of running snapshots/restores.

### 5.2. Object storage repository

Example registering S3 after credentials are supplied via keystore or IAM role:

```http
PUT _snapshot/s3_backup
{
  "type": "s3",
  "settings": {
    "bucket": "company-es-backup",
    "base_path": "production/elasticsearch",
    "region": "ap-southeast-1",
    "server_side_encryption": true
  }
}
```

Do not put `access_key` or `secret_key` in the JSON. `server_side_encryption` instructs S3 to encrypt objects server-side per repository settings; if the organization uses KMS or customer-managed keys, configure key policies and IAM permissions according to AWS/Elastic documentation.

### 5.3. Verify and repository analysis

When registering a repository, Elasticsearch automatically verifies the repository across master and data nodes. You can re-run verification after changing credentials, networking, storage policies, or restoring service:

```http
POST _snapshot/s3_backup/_verify
```

A successful response lists the nodes that participated in verification. If it fails, check which node could not reach the repository and inspect that node's logs.

For S3-compatible storage or third-party filesystems, the Repository Analysis API can deeper test write, read, list, and concurrency characteristics. If analysis does not complete or reveals unsuitable performance/consistency, do not use that storage as a production repository until the provider fixes the issue.

Do not skip verification in production merely to make repository registration succeed. `verify=false` is only appropriate for specific diagnosed cases with an alternative verification step before use.

## 6. Snapshot and repository access permissions

Authorization should separate repository administrators, snapshot creators, monitors, and restore operators. Never grant `superuser` to a backup job merely to avoid permission errors.

Important cluster privileges:

| Privilege | Scope |
|---|---|
| `create_snapshot` | Create snapshots in registered repositories; can also list and inspect repository/snapshot details |
| `monitor_snapshot` | Read-only access to list and inspect repository/snapshot details |
| `manage_slm` | Create, edit, run, and stop SLM policies |
| `read_slm` | Read SLM policies, status, and related history |
| `cluster:admin/snapshot/*` | Broader snapshot operations such as creating and deleting snapshots; can affect indices the user cannot access directly |
| `cluster:admin/repository/*` | Manage repository registrations |
| `monitor` | Cluster monitoring operations required by some workflows and Kibana UI |
| `manage` | Broad cluster administration privileges, including snapshot operations and updating cluster settings; should not be granted by default to backup accounts |

Specific operations and required privileges may vary by version/API. Check the Security privileges and Snapshot API reference for your exact version before granting permissions. The Kibana Snapshot and Restore UI also requires additional cluster/index privileges, such as monitor permissions on relevant indices and read access to SLM history.

Example role for administrators managing SLM policies and snapshots in environments requiring full snapshot operation control:

```http
POST _security/role/snapshot-operator
{
  "cluster": [
    "manage_slm",
    "cluster:admin/snapshot/*",
    "cluster:admin/repository/*"
  ],
  "indices": [
    {
      "names": [ ".slm-history-*" ],
      "privileges": [ "all" ]
    }
  ]
}
```

This is a snapshot administration role, not a read-only role. For users who only inspect status, prefer `monitor_snapshot`, `read_slm`, and appropriate SLM history read permissions. For jobs creating snapshots, grant snapshot creation privileges and necessary metadata read access; do not automatically grant repository deletion or retention modification if the job does not need them.

Example read-only role for viewing repository, snapshot, and SLM history details:

```http
POST _security/role/snapshot-auditor
{
  "cluster": [ "monitor_snapshot", "read_slm" ],
  "indices": [
    {
      "names": [ ".slm-history-*" ],
      "privileges": [ "read" ]
    }
  ]
}
```

This role serves auditing and reporting. If access to the Kibana Snapshot and Restore UI is needed, verify additional UI-required privileges for your version; minimal API permissions and UI permissions are not always identical.

### 6.1. Snapshot privileges do not replace storage permissions

Elasticsearch roles only govern actions through the API. Nodes still require permissions at the storage layer: IAM policies, bucket policies, filesystem ACLs, network access, and KMS key policies. Conversely, an IAM role with bucket read/write permissions does not mean an Elasticsearch user is allowed to call the Snapshot API.

Check both layers:

- Is the user or API key in Elasticsearch permitted to create, read, or delete snapshots or manage repositories?
- Does the identity used by Elasticsearch nodes have read/write permissions on objects or the filesystem within the proper scope?

Do not reuse one bucket-admin credential across all applications. Separate identities for snapshot writers, restore readers, storage auditors, and cloud account administrators whenever possible.

## 7. Automating with Snapshot Lifecycle Management

Snapshot Lifecycle Management (SLM) automatically creates snapshots on a schedule and deletes old snapshots per retention rules. SLM is well suited for periodic backups because policies live inside the cluster and can be monitored via API.

Example policy creating a daily snapshot, retaining for 30 days, keeping at least 5 and at most 50 snapshots:

```http
PUT _slm/policy/nightly-backup
{
  "schedule": "0 30 1 * * ?",
  "name": "<nightly-snap-{now/d}>",
  "repository": "s3_backup",
  "config": {
    "indices": "*",
    "include_global_state": true
  },
  "retention": {
    "expire_after": "30d",
    "min_count": 5,
    "max_count": 50
  }
}
```

This example covers all indices and cluster state. In production, choose scope based on RPO, data, feature states, and security requirements. If snapshots contain the Security feature state, consider a separate repository with stricter access permissions.

SLM retention runs as a separate cluster-level task and does not necessarily run at the exact time snapshots are taken. Retention timing relies on the system clock, so node clocks must be synchronized. A policy's retention rules apply only to snapshots created by that policy; manual snapshots or snapshots from other policies are not automatically deleted by the same rule.

Check SLM status:

```http
GET _slm/status
GET _slm/stats
GET _slm/policy/nightly-backup
```

You can run the policy immediately to test:

```http
POST _slm/policy/nightly-backup/_execute
```

A successful execute call only proves SLM initiated the snapshot process; verify the snapshot finishes with zero failed shards.

## 8. Monitoring snapshots and identifying failures

### 8.1. Monitoring running snapshots

Create a manual snapshot:

```http
PUT _snapshot/s3_backup/pre_upgrade_2026_11_29?wait_for_completion=false
{
  "indices": "*",
  "include_global_state": true
}
```

Monitor running snapshots:

```http
GET _snapshot/s3_backup/_current
GET _snapshot/_status
```

List snapshots and inspect a single snapshot's details:

```http
GET _snapshot/s3_backup/*?verbose=false
GET _snapshot/s3_backup/pre_upgrade_2026_11_29
```

In the response, inspect `state`, `start_time`, `end_time`, `duration_in_millis`, shard counts (`total`, `successful`, `failed`), and the `failures` array. A snapshot in state `PARTIAL` or with `failed > 0` is not a complete backup for all requested shards.

### 8.2. Monitoring SLM history

```http
GET _slm/stats
GET _slm/policy/nightly-backup
GET .slm-history-*/_search
```

SLM stats show policy invocation counts, snapshot successes/failures, and retention status. Policy history helps identify the latest run, latest success, and failure details. Do not rely solely on the existence of an SLM schedule; confirm the latest snapshot actually completed.

### 8.3. Distinguishing failure types

| Symptom | Common cause | First check |
|---|---|---|
| `repository_missing_exception` | Repository not registered on cluster or wrong name | `GET _snapshot` and verify repository name |
| `repository_verification_exception` | Nodes cannot access storage or cannot read/write | `_verify`, node logs, mounts, IAM, DNS, and network |
| `access_denied` / HTTP 403 from storage | Missing permissions in IAM, bucket policy, filesystem ACL, or KMS policy | Verify actual node identity and bucket/prefix permissions |
| Credential expired/invalid | Expired or wrong access key, token, or service account credential | Check secure settings, identity provider, and rotation schedule |
| Timeout, socket, or DNS error | Unstable network, endpoint, proxy, TLS, or DNS | Test connectivity from each node to storage endpoint |
| `snapshot_in_progress_exception` | Too many concurrent snapshot/restore operations or duplicate name | Check `_current`, snapshot name, and concurrency limits |
| Shard failure in `failures` | Shard unavailable, index block, departing node, or shard read error | Check cluster health, shard allocation, index blocks, and node logs |
| `not all shards available` or partial snapshot | Some shards could not be snapshotted at runtime | Identify failed shards/indices and rerun after recovery |
| Storage quota/capacity error | Out of space, quota, multipart upload, or object limits | Check capacity, quotas, and storage provider metrics |
| Repository analysis failed | Storage does not satisfy Elasticsearch semantics or consistency requirements | Run Repository Analysis API and work with storage provider |

## 9. Step-by-step handling of failed snapshots

When a snapshot does not complete, leave the repository untouched and gather evidence before making changes.

1. **Record snapshot and policy.** Save repository name, snapshot name, SLM policy, start time, error response, and cluster version.
2. **Determine scope.** Check whether the snapshot failed completely or only on certain shards; read `state`, `failures`, `shards.failed`, and affected index/shard names.
3. **Check the repository.** Run `_verify`, inspect repository settings (which should contain no credentials), check bucket/prefix, endpoints, quotas, network, TLS, and storage permissions.
4. **Check nodes and shards.** Check cluster health, `_cat/shards`, allocation explain, node logs, disk watermarks, index blocks, and departed nodes.
5. **Check SLM.** Inspect `_slm/stats`, policy history, system clocks, retention, and in-progress snapshots.
6. **Fix the root cause.** Resolve IAM/ACLs, credentials, network, capacity, filesystem mounts, shard allocation, or blocked index conditions.
7. **Re-verify the repository.** After fixing, run `_snapshot/<repo>/_verify`. For non-standard storage, run the Repository Analysis API before proceeding.
8. **Create a new snapshot with a unique name.** Do not overwrite the old snapshot name. Monitor through to the final state and confirm `failed: 0` if a full backup is required.
9. **Check SLM history and alerts.** Ensure the new run is recorded as successful and retention did not accidentally delete needed backups.

Do not delete objects in the bucket, edit metadata files, or repeatedly unregister/reregister the repository to "make the error go away." Those actions can destroy diagnostic clues or render the repository unreadable. If repository tampering or corruption is suspected, stop all writers, preserve storage and logs, and follow supported repository recovery procedures.

## 10. Safely restoring data

Restore is an operation that can overwrite existing data. Before running it, identify the target cluster, compatible versions, indices to recover, capacity, and business approver.

### 10.1. Verifying snapshot and compatibility

```http
GET _snapshot/s3_backup/pre_upgrade_2026_11_29
```

Check indices/data streams, successful shards, feature states, and version. The snapshot and target cluster must be compatible. The target cluster needs the repository registered and accessible. If the source cluster still writes to the repository, the target cluster must register the repository read-only.

### 10.2. Restoring an index with a different name to validate

When you do not want to overwrite production indices yet, rename the restored index:

```http
POST _snapshot/s3_backup/pre_upgrade_2026_11_29/_restore
{
  "indices": "orders-2026.11",
  "include_global_state": false,
  "rename_pattern": "(.+)",
  "rename_replacement": "restore-check-$1"
}
```

After restoring, check the index, document count, mapping, settings, aliases, and representative business queries. For data streams, verify backing indices and matching index templates. You cannot restore over an open index with the same name; either close/delete the old index or use rename. Delete only after confirming scope and having a rollback plan.

### 10.3. Caution with the Security feature state

Snapshots may contain the `security` feature state. Starting in Elasticsearch 8.0, system indices and system data streams are recovered only via their corresponding feature states. Restoring the `security` feature state overwrites system indices used for authentication. Before proceeding, ensure a fallback administrative login method exists. For self-managed or ECK, you may need to create a temporary file-realm user with appropriate privileges following file-based access recovery guides. For Elastic Cloud Hosted/ECE, verify API Console access or provider-supported fallback administration mechanisms.

Example restoring only the `security` feature state:

```http
POST _snapshot/s3_backup/pre_upgrade_2026_11_29/_restore
{
  "feature_states": [ "security" ],
  "include_global_state": false,
  "indices": "-*"
}
```

Do not run this example without understanding the exact consequences. The feature state may contain old users, roles, API key metadata, and Security settings; after restore, current permissions and identities may change. Restoring full cluster state and feature states should only be used for rehearsed disaster recovery scenarios.

## 11. Repository cleanup and retention

Elasticsearch may retain blobs no longer referenced by any snapshot after failed snapshot attempts or snapshot deletions. You can run the Cleanup Repository API once the repository is confirmed healthy:

```http
POST _snapshot/s3_backup/_cleanup
```

Cleanup instructs Elasticsearch to inventory repository contents and delete unreferenced blobs. This is a supported storage management operation; do not replace it with custom object-deletion scripts.

To delete a snapshot, use the API:

```http
DELETE _snapshot/s3_backup/old_snapshot_2026_10_01
```

Deleting an in-progress snapshot cancels that snapshot operation. Other snapshots retain blobs they still reference. With SLM, configure `expire_after`, `min_count`, and `max_count` according to RPO, storage cost, and legal retention requirements. Monitor bucket usage and snapshot counts to detect stalled retention or deletion failures caused by storage locks.

Never unregister a repository merely to delete a single snapshot. Never delete objects directly inside a repository while clusters still have that repository registered. When decommissioning an entire repository, unregister it on all clusters using it and follow controlled storage decommissioning procedures.

## 12. Backup and restore drills

A successful snapshot does not prove the organization can recover within the required timeframe. Conduct periodic restore drills in an isolated cluster or staging environment.

Drill scenarios should include:

1. Create a snapshot via SLM or API, confirming `state: SUCCESS`, `shards.failed: 0`, and proper metadata scope.
2. Register the repository on the target cluster in read-only mode if the source cluster still has write access.
3. Restore a sample index with a different prefix to avoid conflicts.
4. Check document counts, mappings, settings, aliases, data streams, templates, and business queries.
5. Test restoring required feature states in an isolated environment, verifying admin access and ensuring no lockout occurs.
6. Measure elapsed time from restore start until data is ready to serve; compare against RTO.
7. Verify the latest data point in the snapshot against the incident time; compare against RPO.
8. Document errors, durations, operators, and improvement actions.

### 12.1. RPO and RTO

- **RPO (Recovery Point Objective):** maximum amount of data an organization tolerates losing, typically determining snapshot frequency and replay capability from external sources.
- **RTO (Recovery Time Objective):** maximum time to restore service, depending on snapshot size, storage/network bandwidth, shard count, node count, and validation procedures.

For example, if target RPO is 1 hour, daily snapshots do not meet that objective. If RTO is 2 hours, you must measure actual restores at near-production volume and topology; RTO cannot be extrapolated solely from snapshot upload speed.

## 13. Repository protection checklist

**Repository and storage**

- [ ] Repository is external to the cluster and registered via supported APIs.
- [ ] Only one cluster has write access; all others use `readonly: true`.
- [ ] Repository verification succeeds on all relevant nodes.
- [ ] Storage provides appropriate consistency, durability, capacity, and networking.
- [ ] No external jobs modify/delete blobs inside the repository.
- [ ] Encryption at rest, TLS, and storage access policies are configured.
- [ ] Retention/immutability is compatible with snapshot deletion workflows.

**Credentials and permissions**

- [ ] Credentials reside in secure settings or workload identities.
- [ ] No secrets are written into repository JSON, Git, logs, or documentation.
- [ ] Storage identity has least-privilege permissions on the bucket/prefix.
- [ ] Elasticsearch users/API keys have exact cluster/index privileges.
- [ ] Read/write permissions for Security feature state are restricted and audited.
- [ ] Credentials have a rotation schedule and post-rotation verification.

**Snapshots and recovery**

- [ ] SLM policies have schedule and retention aligned with RPO.
- [ ] Alerts exist when policies fail or snapshots have failed shards.
- [ ] Latest snapshot is successful and covers the expected scope.
- [ ] Node configurations, keystores, and TLS private keys are backed up separately.
- [ ] Restore drills are performed periodically with measured RTO/RPO.
- [ ] Backup admin accounts exist before restoring Security feature state.

## 14. Conclusion

A snapshot repository stores business data and may hold Elastic Stack security configurations, so it must be protected as a production asset. Restricting read/write access, allowing only a single writer cluster, storing credentials in secure settings, encrypting storage, and never manipulating blobs directly are core principles.

When a snapshot fails, inspect status, shard failures, repository verification, storage permissions, node logs, and SLM history before retrying. When restoring, verify compatibility, data scope, administrative permissions, and post-recovery accessibility. Backups are only truly reliable once restores have been rehearsed and proven to meet RPO/RTO.

## Official references

- [Snapshot and restore in Elasticsearch](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore)
- [Create, monitor and delete snapshots](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/create-snapshots)
- [Manage snapshot repositories in self-managed deployments](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/self-managed)
- [Restore a snapshot](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/restore-snapshot)
- [Elasticsearch privileges](https://www.elastic.co/docs/reference/elasticsearch/security-privileges)
- [S3 repository settings](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/s3-repository-settings)
- [S3 repository for Elasticsearch snapshots](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/s3-repository)
