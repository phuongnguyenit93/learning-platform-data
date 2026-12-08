# Registering and Verifying a Snapshot Repository

A snapshot repository is where snapshots are stored outside Elasticsearch's data path. Before creating or restoring a snapshot, the cluster must register the repository so it knows the storage type, data location, credentials, and access method. The repository must operate reliably across all nodes that may participate in snapshots or restores.

This lesson belongs to the **Backup and Recovery** chapter of the **DATABASE_ENGINE_SEARCH_ELASTICSEARCH** module. The module teaches indexing, full-text search, mappings, analyzers, Query DSL, relevance scoring, aggregations, vector search, shard administration, query optimization, security, and Java/Spring Data Elasticsearch integration.

After this lesson, you can:

1. Explain the role of a snapshot repository and distinguish a repository from a snapshot.
2. Choose an appropriate repository type for self-managed, cloud storage, or read-only sources.
3. Register shared filesystem repositories and cloud repositories.
4. Manage credentials using the Elasticsearch keystore or infrastructure identities.
5. Register repositories in read-write or read-only mode for the right purpose.
6. Verify repositories cluster-wide using the Verify API.
7. Deeply test semantics and performance using the Repository Analysis API.
8. Select a default repository, troubleshoot common errors, and operate repositories safely.

> API examples follow current Elasticsearch 8.19/9.x documentation. Some repository type details, secure settings, and deployment workflows vary by version or platform; check documentation for your exact running version.

## 1. What is a snapshot repository?

A snapshot is a consistent backup of one or more indices, data streams, and cluster metadata created by the Elasticsearch Snapshot and Restore API. A snapshot repository is the storage location Elasticsearch uses to store those snapshots.

One repository can hold many snapshots. Each snapshot references shard data already saved in the repository; multiple snapshots can share identical segments/blobs to save storage. Therefore, never manually delete files or directories inside a repository.

### 1.1. How is a repository different from a snapshot?

| Component | Meaning | Example |
|---|---|---|
| Repository | Configuration connecting to the snapshot storage location | `archive_repo` |
| Snapshot | A point-in-time capture of data | `nightly-2026.11.29` |
| Index in snapshot | An index included in the snapshot | `orders-2026.11` |
| Storage backend | Where blobs and metadata are stored | S3 bucket, Azure container, GCS bucket, NFS |
| Repository settings | Configuration for location, client, base path, read-only, throttling | `bucket`, `location`, `readonly` |

A repository does not create snapshots automatically. After registration, use the Snapshot API or Snapshot Lifecycle Management (SLM) to create and manage snapshots.

### 1.2. Registration and verification flow

```mermaid
flowchart TD
    A["Choose storage backend"] --> B["Prepare permissions and network"]
    B --> C["Configure secure settings / path.repo"]
    C --> D["Register repository"]
    D --> E["Elasticsearch auto-verifies nodes"]
    E --> F{"Verify succeeded?"}
    F -->|No| G["Check credentials, path, DNS, TLS, permissions"]
    G --> D
    F -->|Yes| H["GET repository / _verify"]
    H --> I["Repository Analysis"]
    I --> J["Create smoke-test snapshot"]
    J --> K["Verify snapshot and test restore"]
```

A successful verify is necessary but does not prove the storage satisfies full semantics when multiple nodes read and write concurrently. Repository Analysis and smoke tests provide deeper validation.

## 2. Choosing a repository type

For self-managed Elasticsearch, common built-in repository types include:

| Type | Backend | Access mode | Suitable use cases |
|---|---|---|---|
| `fs` | Shared filesystem such as NFS or shared mount | Read-write or read-only | Self-managed infrastructure with shared storage |
| `s3` | AWS S3 or fully compatible implementation | Read-write or read-only | Backups on object storage |
| `gcs` | Google Cloud Storage | Read-write or read-only | Clusters running on GCP or using GCS |
| `azure` | Azure Blob Storage | Read-write or read-only | Clusters running on Azure or using Blob Storage |
| `url` | Allowed `file`, `http`, `https`, `ftp` URLs | Always read-only | Restoring snapshots from a source published via URL |
| `source` | Source-only repository delegating to another repository type | Per delegated repository settings | Specialized source-only use cases |
| HDFS | Hadoop Distributed File System via official plugin | Per plugin/backend | Existing Hadoop systems |

Not every protocol-compatible storage system is suitable. For example, S3-compatible storage must accurately implement the APIs, error behaviors, consistency, and concurrent access semantics Elasticsearch requires. Merely being able to list a bucket or upload one file does not prove the storage is safe for a snapshot repository.

### 2.1. Choosing a backend by deployment

- **Self-managed:** can register supported repository types directly; shared filesystems require configuring `path.repo`.
- **Elastic Cloud Hosted:** deployments usually already include a platform-managed `found-snapshots` repository. Custom repositories can be registered if the use case and storage type are supported.
- **Elastic Cloud Enterprise (ECE):** automated backup repositories are managed at the platform level; custom repositories follow separate workflows.
- **Elastic Cloud on Kubernetes (ECK):** Elasticsearch uses the same repository types as self-managed, though ECK does not automatically configure every repository for the cluster.
- **Read-only restore source:** consider a URL repository or registering a backend repository with `readonly: true`.

Do not mechanically create a new repository if the deployment already has a platform-managed repository. First inspect the repository list and deployment documentation.

### 2.2. A repository should have only one writer

If multiple clusters access the same bucket/repository, only one cluster may have write access. All other clusters must register the repository with `readonly: true`.

Never let multiple clusters write concurrently to the same repository. Doing so can corrupt repository metadata and render snapshots unrestorable. Read-only registration also prevents a cluster from caching repository contents in ways that hide changes made by another writer.

If a repository is shared across clusters, maintain the same Elasticsearch version across clusters accessing it. A repository written by a newer version may be incompatible with an older version.

## 3. Permissions and prerequisites before registration

### 3.1. Cluster privileges

The Create or update snapshot repository API requires the `manage` cluster privilege. Users operating via Kibana Snapshot and Restore need appropriate privileges for snapshot/repository management, such as `monitor`, `manage_slm`, `cluster:admin/snapshot`, and `cluster:admin/repository`; changing the default repository also requires cluster settings update permissions.

Global cluster metadata must be writable. If the cluster has a read-only block or metadata write block, repository registration will fail.

### 3.2. Storage backend permissions

The Elasticsearch process must have appropriate repository permissions:

- Shared filesystem: permissions to read, create, write, rename, and list files/directories as required by the repository.
- S3: bucket/object permissions for list, read, write, multipart upload, and delete operations performed during the snapshot lifecycle.
- GCS/Azure: container/bucket and object permissions per operation type.
- URL repository: nodes must reach the URL over the network and the URL must be allowlisted if using HTTP/HTTPS/FTP.

Grant permissions following the principle of least privilege. Read-only permissions suit restore-only clusters; snapshot-creating clusters need write and blob-deletion permissions per workflow.

### 3.3. Networking and TLS

Check DNS, routing, firewalls, proxies, TLS certificates, and endpoints from relevant Elasticsearch nodes. For cloud object storage, every node that may participate in snapshots/restores must reach the storage endpoint.

If only master nodes can reach the bucket while data nodes cannot, repository verification can fail. Never disable TLS verification or open broad network access solely to force requests through.

### 3.4. Registration permissions differ from snapshot creation permissions

Successfully registering a repository does not mean runtime users have permission to create snapshots. Separate repository administration, snapshot creation, snapshot restoration, and monitoring roles so applications or operators receive only the permissions they need.

## 4. Registering a shared filesystem repository

Shared filesystem repositories apply only to self-managed Elasticsearch. All master-eligible nodes and data nodes must mount the identical filesystem at the identical path; writes from one node must be consistently visible on all other nodes.

### 4.1. Declaring path.repo

In `elasticsearch.yml` on all master-eligible and data nodes:

```yaml
path:
  repo:
    - /mnt/es-snapshots
```

On Windows, DOS or UNC paths can be used; escape backslashes in YAML:

```yaml
path:
  repo:
    - "E:\\Mount\\Backups"
    - "\\\\BACKUP-SERVER\\Elasticsearch\\Snapshots"
```

`path.repo` is a static node setting. On a running cluster, changing it requires a rolling restart of relevant nodes. Path configuration must be consistent across all nodes that may participate in snapshots/restores; do not configure it only on the elected master.

### 4.2. Registering the repository

Once the filesystem is mounted and nodes have restarted with `path.repo`, register the repository:

```http
PUT _snapshot/fs_archive
{
  "type": "fs",
  "settings": {
    "location": "/mnt/es-snapshots/production",
    "compress": true
  }
}
```

If `location` is a relative path, Elasticsearch resolves it relative to the first entry in `path.repo`. Example:

```http
PUT _snapshot/fs_archive
{
  "type": "fs",
  "settings": {
    "location": "production"
  }
}
```

Windows example:

```http
PUT _snapshot/fs_archive
{
  "type": "fs",
  "settings": {
    "location": "E:\\Mount\\Backups\\production"
  }
}
```

The `location` path must reside within a path declared in `path.repo`. Do not use a single node's local disk as a shared repository if other nodes cannot access it.

### 4.3. Checking filesystem permissions

Elasticsearch runs under its own OS user. This user must have read/write permissions on the repository path. For NFS, verify numeric UIDs/GIDs across nodes; two users both named `elasticsearch` with different UIDs/GIDs may not have the expected permissions.

Verify the ability to create, rename, list, and read files from the exact security context used by Elasticsearch. If Verify or Analysis API reports permission denied, fix filesystem/NFS mounts and OS permissions before retrying.

## 5. Registering an AWS S3 repository

An S3 repository uses `type: s3`. A bucket configuration is required; client credentials are configured separately via secure settings or infrastructure identity.

### 5.1. Preferring workload identity

In AWS, prefer an IAM role attached to the EC2 instance, ECS task, or Kubernetes service account/workload identity when supported by the deployment. This uses temporary credentials and avoids storing long-lived static access keys.

If static access keys are required, store them in the Elasticsearch keystore. Never put secrets into JSON requests, `elasticsearch.yml`, Git, or public config files.

### 5.2. Configuring secure settings

On every node needing S3 access, add credentials to the Elasticsearch keystore:

```bash
bin/elasticsearch-keystore add s3.client.default.access_key
bin/elasticsearch-keystore add s3.client.default.secret_key
```

If using temporary session credentials, also configure `s3.client.default.session_token`. The keystore stores secure settings; do not copy secrets into logs or shell command arguments.

If a specific region must be set, this is an S3 client setting in `elasticsearch.yml`, not a repository setting:

```yaml
s3.client.default.region: ap-southeast-1
```

S3 client secure settings are reloadable. After updating the keystore on all nodes needing repository access, call:

```http
POST _nodes/reload_secure_settings
```

If the keystore is password-protected, include `secure_settings_password` in the request body. Confirm the response shows `failed: 0`. If a modified setting does not support hot reload in the running version, perform a planned restart.

### 5.3. Registering the S3 repository

```http
PUT _snapshot/s3_archive
{
  "type": "s3",
  "settings": {
    "bucket": "company-es-snapshots",
    "client": "default",
    "base_path": "production/search-cluster"
  }
}
```

`client` references the configured S3 client. `base_path` separates repository data within the same bucket; never point two repositories to the same location/base path and treat them as two independent repositories.

The region must match the bucket. Endpoints, proxies, and other S3 client settings should be configured per S3 repository settings documentation. Do not add custom endpoints without verifying implementation compatibility.

The IAM policy must grant least-privilege bucket/object permissions for repository operations—typically listing the bucket, getting bucket location, listing multipart uploads, reading/writing/deleting objects, aborting multipart uploads, and listing multipart upload parts. Scope resource ARNs to the dedicated bucket and prefix for the repository.

### 5.4. Warning about storage classes and lifecycles

Do not transition snapshot objects to unsupported storage classes such as Glacier/Deep Archive, and do not set lifecycle rules to automatically expire objects inside the repository. Deleting or transitioning objects Elasticsearch needs can render snapshots unrestorable. Only use lifecycle rules confirmed compatible by Elasticsearch and storage provider documentation.

## 6. Registering Google Cloud Storage and Azure Blob Storage

### 6.1. Google Cloud Storage

A GCS repository uses `type: gcs` and a bucket:

```http
PUT _snapshot/gcs_archive
{
  "type": "gcs",
  "settings": {
    "bucket": "company-es-snapshots",
    "base_path": "production/search-cluster",
    "client": "default"
  }
}
```

Configure authentication per GCS client settings and your environment's service account/identity mechanism. Never embed service account JSON or private keys directly in the request body.

If using a service account JSON file on a self-managed cluster, add the file via `add-file` into the keystore, e.g., `gcs.client.default.credentials_file`; do not rely on `GOOGLE_APPLICATION_CREDENTIALS` pointing to a local file because that discovery mechanism is not fully supported in Elasticsearch.

Example adding a credential file to the keystore on each node:

```bash
bin/elasticsearch-keystore add-file gcs.client.default.credentials_file /secure/path/service-account.json
```

### 6.2. Azure Blob Storage

An Azure repository uses `type: azure` and a container:

```http
PUT _snapshot/azure_archive
{
  "type": "azure",
  "settings": {
    "container": "elasticsearch-snapshots",
    "base_path": "production/search-cluster",
    "client": "default"
  }
}
```

Configure the storage account and credentials via secure settings per Azure repository documentation. Verify the container exists, blob read/write/list/delete permissions are appropriate, and the endpoint is reachable from nodes.

For self-managed clusters, the default client requires secure setting `azure.client.default.account`; if using a shared key or SAS token, add `azure.client.default.key` or `azure.client.default.sas_token` to the keystore. Managed Identity or Workload Identity can be used when supported by the environment.

Example creating the default client via keystore:

```bash
bin/elasticsearch-keystore add azure.client.default.account
bin/elasticsearch-keystore add azure.client.default.key
```

### 6.3. Do not mix credentials across clients

Multiple named clients can be configured if one cluster must access multiple buckets/accounts. Name clients clearly and have each repository reference its dedicated client—for example `s3.client.archive_eu.*` or `gcs.client.analytics.*`; corresponding secure settings must exist on all nodes that execute repository operations.

## 7. Read-only URL and source-only repositories

### 7.1. Read-only URL repository

A URL repository gives a cluster read access to snapshots published via URL. Supported protocols include `file`, `http`, `https`, `ftp`, and `jar`; this repository type is always read-only.

Example HTTP source:

```http
PUT _snapshot/remote_archive
{
  "type": "url",
  "settings": {
    "url": "https://backup.example.net/elasticsearch/snapshots"
  }
}
```

For URLs using HTTP, HTTPS, or FTP, configure the `repositories.url.allowed_urls` allowlist on nodes per version requirements. For `file:` URLs, the path must be a shared filesystem accessible from all master/data nodes and declared in `path.repo`.

URL repositories cannot create snapshots, cannot serve as the default repository, and are suitable only for restoring or reading snapshots from a published source.

### 7.2. Source-only repository

A source-only repository stores snapshots containing only `_source` and required metadata, delegating storage to a registered backend repository. This can substantially reduce storage usage, but snapshots lack the index/doc values structures needed for immediate search.

Important constraints:

- Indices must have `_source` enabled without source filtering.
- Indices using synthetic source cannot be restored from source-only snapshots.
- Indices restored from a source-only snapshot are read-only and support only `match_all`/scroll plus `_get` for reindexing.
- Original mappings remain in metadata; data must be reindexed into a new index/data stream for normal querying.

Example source-only repository delegating storage to a shared filesystem location declared in `path.repo`:

```http
PUT _snapshot/source_archive
{
  "type": "source",
  "settings": {
    "delegate_type": "fs",
    "location": "/mnt/es-snapshots/source-only"
  }
}
```

This is a specialized option for archiving or migration when post-restore reindexing is acceptable. Do not use source-only snapshots as direct restores to serve production queries.

## 8. Registering and updating repositories via API

### 8.1. Create or update repository API

Primary API:

```http
PUT _snapshot/<repository_name>
{
  "type": "fs",
  "settings": {
    "location": "/mnt/es-snapshots/production"
  }
}
```

`POST` can be used instead of `PUT`. The API requires cluster privilege `manage`, and cluster global metadata must be writable.

During registration, `verify` defaults to `true`; Elasticsearch automatically verifies the repository across all master and data nodes. You can skip automatic verification with query parameter `?verify=false`, but use this only in intentional diagnostic scenarios. If skipped, run the Verify API manually afterward.

### 8.2. Listing and reading repositories

List registered repositories:

```http
GET _snapshot
```

Read a specific repository configuration:

```http
GET _snapshot/fs_archive
```

List all repositories:

```http
GET _snapshot/_all
```

Verify `type`, `settings`, and `readonly` to confirm the cluster uses the intended backend. Do not infer storage location from the repository name; the name is merely an administrator-assigned identifier.

### 8.3. Updating a repository

You can call `PUT _snapshot/<repository_name>` again to update settings. Before changing `location`, `bucket`, `container`, or `base_path`, confirm whether that repository has snapshots currently in use.

Do not reuse an old repository name to point to a different storage location without a migration plan. Reconfiguring the same name can make older snapshots inaccessible to the cluster. When migrating data, register a separate target repository, copy via supported snapshot/restore procedures, and verify restores before retiring the source repository.

## 9. Verifying a repository

The Verify API catches common misconfigurations, especially repository connectivity and access across relevant nodes.

Both the Verify API and Repository Analysis API require the `manage` cluster privilege.

### 9.1. Running the Verify API

```http
POST _snapshot/fs_archive/_verify
```

If successful, the response lists the nodes that participated in verification. Cross-check node IDs/names to ensure all relevant master/data nodes can reach the repository.

If it fails, the response typically identifies the failing node or operation. Check Elasticsearch logs on that node along with filesystem permissions, DNS, TLS, proxies, credentials, and network routes.

### 9.2. Automatic verification during registration

When calling the Create or update repository API with defaults, Elasticsearch already performs verification. Thus, a successful registration response indicates initial verification passed.

Still run the Verify API after:

- Changing mounts, credentials, or networking.
- Adding new nodes to the cluster.
- Changing node roles or data tiers.
- Modifying IAM roles/service accounts or storage permissions.
- Restoring a repository from an independent backup.
- Investigating snapshot/restore or repository access failures.

### 9.3. Verification is not a comprehensive test

The Verify API checks that the repository is available and functional across nodes. It does not simulate all scenarios involving concurrent reads/writes, atomicity, overwrites, multipart uploads, or production load.

To evaluate storage compatibility and performance, use the Repository Analysis API in the next section. Afterward, create a small snapshot and test restoring it in a test environment to validate the full flow.

## 10. Repository Analysis API

Repository Analysis runs a series of read/write operations on the repository to detect incorrect behaviors and measure performance characteristics. This API is valuable for NFS, object storage, or third-party S3-compatible storage.

### 10.1. Running a small initial analysis

Start with a small configuration:

```http
POST _snapshot/s3_archive/_analyze?blob_count=10&max_blob_size=1mb&timeout=120s
```

The API writes test blobs, reads them back from multiple nodes, tests concurrent operations, and deletes test data. The response includes a summary and can include timing details if `detailed=true` is enabled.

Do not begin with a multi-terabyte test on production. Repository Analysis consumes network bandwidth, storage I/O, request quotas, and repository capacity. Pick an appropriate window, monitor load, and set a sufficiently long timeout.

### 10.2. Evaluating near-production storage

If the small test passes, scale up load on a multi-node cluster sized near production. Current API docs suggest for realistic analysis scaling up to at least:

- `blob_count` around 2,000.
- `max_blob_size` around 2 GB.
- `max_total_data_size` around 1 TB.
- `register_operation_count` around 100.
- Sufficiently large timeout, potentially one hour or more.

These are reference testing scales, not default commands to run in every environment. Coordinate with the storage owner to avoid impacting other workloads; bandwidth can be throttled via repository settings and `indices.recovery.max_bytes_per_sec`.

### 10.3. Semantics tested by the API

The repository must guarantee:

- Written blobs are immediately readable per required read-after-write guarantees.
- Reads concurrent with writes never return partial data.
- Overwrites never return content mixing old and new blobs.
- Aborted writes never appear as complete blobs.
- Compare-and-exchange on linearizable registers behaves properly under multi-node contention.
- Written data is durable without silent corruption.

Repository Analysis tests a finite set of behaviors; passing does not strictly prove durability or immunity to silent corruption under every failure. The storage backend still needs its own durability, redundancy, integrity monitoring, and SLA.

### 10.4. Handling failure results

If the API detects anomalous behavior, do not use that repository for production snapshots until the cause is resolved. Inspect `issues_detected`, failing operations, executing nodes, and logs.

If the test is aborted or fails, the API may leave leftover test data. Check the lingering blob paths reported in the response/logs and follow cleanup instructions. Never delete random files inside the repository; only handle the exact paths identified by the API after confirming safety.

## 11. Selecting a default snapshot repository

Starting in Stack 9.5+, a default repository can be configured via cluster setting `repositories.default_repository`. Current features use this setting for Data stream lifecycle (DLM) when creating searchable snapshots to move data to the frozen tier.

Register the repository first, then set the default:

```http
PUT _cluster/settings
{
  "persistent": {
    "repositories.default_repository": "s3_archive"
  }
}
```

Read back the setting:

```http
GET _cluster/settings?include_defaults=true&filter_path=*.repositories.default_repository
```

Constraints:

- The repository must be registered before setting it as default.
- Read-only repositories cannot be the default.
- URL repositories cannot be the default.
- A repository currently set as default cannot be deleted; switch the default to another repository or clear the setting first.
- If no default repository is configured, DLM cannot perform searchable snapshot transitions relying on this setting.

SLM policies creating standard snapshots still specify the repository in the policy; do not assume `repositories.default_repository` replaces repository names across all snapshot workflows.

## 12. Smoke test: confirming snapshot write and read

Verify and Repository Analysis test the repository at the storage layer. A smoke-test snapshot confirms Elasticsearch can actually take a snapshot and read snapshot metadata.

### 12.1. Creating a lab index

```http
PUT repository-check
{
  "settings": {
    "number_of_shards": 1,
    "number_of_replicas": 0
  },
  "mappings": {
    "properties": {
      "message": {
        "type": "keyword"
      }
    }
  }
}

PUT repository-check/_doc/1
{
  "message": "snapshot repository smoke test"
}

POST repository-check/_refresh
```

### 12.2. Creating a test snapshot

```http
PUT _snapshot/s3_archive/repository-check-2026.11.29?wait_for_completion=true
{
  "indices": "repository-check",
  "include_global_state": false
}
```

Check snapshot status:

```http
GET _snapshot/s3_archive/repository-check-2026.11.29
```

Confirm the snapshot is `SUCCESS`, the index is included, shards succeeded, and zero shards failed. If the snapshot API succeeded yet some shards failed, do not consider the smoke test a PASS.

### 12.3. Testing restore onto a different index

In a lab environment, restore the snapshot under a new name:

```http
POST _snapshot/s3_archive/repository-check-2026.11.29/_restore
{
  "indices": "repository-check",
  "rename_pattern": "(.+)",
  "rename_replacement": "repository-check-restored",
  "include_global_state": false
}
```

Wait for recovery, then query the document:

```http
GET repository-check-restored/_search
{
  "query": {
    "term": {
      "message": "snapshot repository smoke test"
    }
  }
}
```

A repository should only enter production after both create and restore have been verified in an appropriate environment. Smoke tests do not replace periodic restore drills on realistic datasets and volumes.

## 13. Security, read-only, and sharing repositories

### 13.1. Read-only registration

Restore-only clusters register the repository with `readonly: true`:

```http
PUT _snapshot/central_archive
{
  "type": "s3",
  "settings": {
    "bucket": "company-es-snapshots",
    "base_path": "production/search-cluster",
    "readonly": true
  }
}
```

Only one cluster has write access to the repository. All remaining clusters access it read-only. If a repository is shared, synchronize Elasticsearch versions across clusters.

### 13.2. Protecting credentials

- Prefer IAM roles, workload identities, or service accounts with temporary credentials.
- When static secrets are required, store them in the Elasticsearch keystore.
- Never place keys in request bodies, shell scripts, Git, tickets, or logs.
- Grant least-privilege bucket/container permissions for snapshot/restore operations.
- Rotate credentials per cloud provider procedures and reload/restart as required by Elasticsearch.
- Use TLS and private endpoints when supported by infrastructure.

### 13.3. Who is allowed to manage repositories?

Separate the repository management privilege (`manage`) from everyday snapshot creation and restoration permissions. Do not grant cluster-wide `manage` to applications that only read data or trigger policy-based backups.

Record the owner, purpose, storage account, bucket/container, region, retention, writer cluster, and read-only consumers in an operational inventory.

## 14. Monitoring, cleanup, and integrity

### 14.1. Checking the snapshot list

Once the repository is active, inspect snapshots in the repository:

```http
GET _snapshot/s3_archive/_all
```

Track snapshot successes/failures, duration, shard failures, and storage growth. Repositories can grow even with incremental snapshots as new indices or new segments are created over time.

### 14.2. Cleaning up unreferenced data

The snapshot deletion API automatically manages shared blob references. Never delete objects or files directly from the bucket/NFS.

You can call the Cleanup Repository API to remove blobs no longer referenced by any snapshot:

```http
POST _snapshot/s3_archive/_cleanup
```

Cleanup generally does not need to run frequently if snapshot deletions proceed normally. Inspect `deleted_bytes` and `deleted_blobs`; always use the cleanup API rather than scripts deleting repository files.

### 14.3. Verifying repository integrity

Verify API and Repository Analysis are two different checks. Starting in Elasticsearch 8.16, a more comprehensive repository integrity API exists:

```http
POST _snapshot/s3_archive/_verify_integrity
```

This API is documented as experimental and may change across versions. If repository corruption is suspected, before running:

1. Stop all write activity to the repository.
2. Register the repository read-only or ensure no writers are active.
3. Do not create or delete snapshots while integrity verification runs.
4. Run the API, inspect anomalies, and remediate per storage backend runbooks.

Do not run integrity verification concurrently with snapshot create/delete because changing repository contents during verification can yield false results or miss errors.

## 15. Common errors and troubleshooting

| Symptom | Cause | Resolution |
|---|---|---|
| `repository_verification_exception` | Nodes cannot access the repository | Identify failing node, check network, mount, DNS, and endpoint |
| `path is not accessible` | `path.repo` undeclared or wrong path | Check static setting on all master/data nodes and restart as needed |
| `AccessDenied` from S3 | Missing IAM policy permissions or wrong credentials | Check role, bucket policy, access key, and secure settings |
| GCS/Azure authentication failure | Service account/credentials unreadable by nodes | Check client settings, keystore, identity, and bucket/container permissions |
| Verify succeeds yet snapshot fails | Verify only checks basic access; write semantics or storage quota/policy issue | Run Repository Analysis, smoke snapshot, and inspect shard failures |
| Repository Analysis fails | Storage lacks full consistency/concurrency support or is degraded | Halt production rollout, engage storage provider, and re-test |
| URL repository rejected | HTTP/HTTPS/FTP URL not allowlisted | Configure `repositories.url.allowed_urls` and verify URL from nodes |
| Multiple clusters writing to repository | Writer conflict risking metadata corruption | Keep one writer only; register other clusters `readonly: true` |
| Repository cannot be set as default | Repository is read-only or URL type | Use a supported writable repository type |
| Repository update loses old snapshots | Location/bucket/base path changed under the same name | Restore original config or register a repository at the right location; do not edit files manually |
| Snapshot has failed shards | Shard unavailable or storage read/write error | Inspect snapshot details, cluster health, logs, and retry after fixing cause |

### 15.1. Pre-production checklist

- [ ] Repository type is supported by the version and deployment.
- [ ] All master/data nodes can reach the backend.
- [ ] Credentials are managed via secure settings or workload identity.
- [ ] Only one cluster has write access to the repository.
- [ ] Repository verified automatically or manually via `_verify`.
- [ ] Repository Analysis ran at a load level commensurate with risk.
- [ ] Smoke snapshot and restore succeeded.
- [ ] Region, network throughput, quotas, and storage lifecycle are confirmed.
- [ ] Default repository is set properly if needed by DLM.
- [ ] Monitoring, owner, retention, and incident runbook are in place.

## 16. Self-check questions

**Question 1.** What is a snapshot repository?  
*Answer:* A storage location outside Elasticsearch's data path used to store snapshots.

**Question 2.** How does a repository differ from a snapshot?  
*Answer:* A repository is the storage configuration/backend; a snapshot is a data capture stored inside the repository.

**Question 3.** Why does a shared filesystem require `path.repo` on every master/data node?  
*Answer:* All nodes that may participate in snapshot/restore must access the same filesystem path.

**Question 4.** Why may only one cluster write to a shared repository?  
*Answer:* Multiple concurrent writers can corrupt repository contents/metadata.

**Question 5.** How do you register S3 credentials securely?  
*Answer:* Prefer workload identity/IAM roles; if using static keys, store them in the Elasticsearch keystore.

**Question 6.** Can a URL repository create snapshots?  
*Answer:* No. URL repositories are always read-only.

**Question 7.** What does the Verify repository API check?  
*Answer:* It checks for common misconfigurations and repository accessibility from relevant nodes.

**Question 8.** How does the Repository Analysis API differ from the Verify API?  
*Answer:* Analysis performs read/write and concurrent operations to test deeper semantics and performance.

**Question 9.** Why must Repository Analysis be run cautiously?  
*Answer:* It writes/reads substantial data, consuming network, storage I/O, and quotas.

**Question 10.** What is `repositories.default_repository` used for?  
*Answer:* Specifies the default repository; in the current Stack, DLM uses this setting when transitioning data streams to frozen searchable snapshots.

**Question 11.** Can a source-only snapshot be queried like a regular snapshot immediately after restore?  
*Answer:* No. Data must be reindexed into a new index/data stream to build full search structures.

**Question 12.** Why must files inside a repository bucket never be deleted directly?  
*Answer:* Snapshots can share blobs; Elasticsearch must manage references and cleanup to avoid corrupting other snapshots.

**Question 13.** When repository integrity corruption is suspected, what must be done before verifying integrity?  
*Answer:* Stop all writes and ensure the repository does not change during the check.

**Question 14.** Does a passing Verify API replace restore drills?  
*Answer:* No. Smoke snapshots/restores and periodic restore drills are required to validate the full recovery workflow.

## 17. Official references

1. [Manage snapshot repositories — repository types and deployment differences](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/manage-snapshot-repositories).
2. [Self-managed snapshot repositories — registration, verification, cleanup, and repository backup](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/self-managed).
3. [Create or update a snapshot repository API — repository settings and verify behavior](https://www.elastic.co/docs/api/elasticsearch/operation/operation-snapshot-create-repository).
4. [Verify a snapshot repository API — checking node access](https://www.elastic.co/docs/api/elasticsearch/operation/operation-snapshot-verify-repository).
5. [Analyze a snapshot repository API — consistency, concurrency, and performance](https://www.elastic.co/docs/api/elasticsearch/operation/operation-snapshot-repository-analyze).
6. [Shared filesystem repository — `path.repo`, mounts, and permissions](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/shared-file-system-repository).
7. [S3 repository — bucket, client settings, and credentials](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/s3-repository).
8. [Read-only URL repository — URL allowlist and read-only behavior](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/read-only-url-repository).
9. [Source-only repository — delegated storage and source-only restore](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/source-only-repository).
10. [Snapshot and restore settings — `repositories.default_repository`](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/snapshot-restore-settings).
11. [Verify repository integrity API — detecting anomalies in a repository](https://www.elastic.co/docs/api/elasticsearch/operation/operation-snapshot-repository-verify-integrity).
12. [S3 repository settings — client region, endpoint, credentials, and bucket permissions](https://www.elastic.co/docs/reference/elasticsearch/configuration-reference/s3-repository-settings).
13. [Google Cloud Storage repository — service accounts and bucket setup](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/google-cloud-storage-repository).
14. [Azure repository — client authentication and container setup](https://www.elastic.co/docs/deploy-manage/tools/snapshot-and-restore/azure-repository).
15. [Secure settings — keystore and reloadable credentials](https://www.elastic.co/docs/deploy-manage/security/secure-settings).
16. [Reload secure settings API — applying keystore changes across nodes](https://www.elastic.co/docs/api/elasticsearch/operation/operation-nodes-reload-secure-settings).

Cross-check documentation for your exact Elasticsearch version and deployment. In particular, verify secure settings, S3-compatible storage, repository analysis, and default repository behavior before applying in production.

## 18. Cleaning up lab data

If you created a smoke-test snapshot and lab indices, first delete the snapshot via the Snapshot API:

```http
DELETE _snapshot/s3_archive/repository-check-2026.11.29
```

Then delete the lab indices:

```http
DELETE /repository-check
DELETE /repository-check-restored
```

Only delete a repository when no retained snapshots remain, SLM/restore workflows no longer reference it, and it is not the default repository. Before deleting a default repository, switch the default to another repository or set `repositories.default_repository` to an empty string to clear the setting.

```http
DELETE _snapshot/s3_archive
```

Do not delete objects or files directly in the storage backend. Only run cleanup commands against repositories and lab indices you created.
