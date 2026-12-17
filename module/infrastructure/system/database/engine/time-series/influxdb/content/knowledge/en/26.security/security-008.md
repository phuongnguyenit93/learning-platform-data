# Protecting Object Storage, Disks, and Backups

> **Chapter:** Security  
> **Module:** `DATABASE_ENGINE_TIME_SERIES_INFLUXDB` — organizing and querying time-series data in InfluxDB for metrics, sensors, and events; distinguishing tags, fields, timestamps, InfluxDB generations, and appropriate query languages; practicing Telegraf collection, data retention, alerting, and operational optimization.

## 1. Objectives of Data Protection at the Storage Layer

InfluxDB data can contain IP addresses, device IDs, locations, operational rhythms, access histories, manufacturing metrics, or commercially valuable sensor readings. When securing a system, it is not only APIs and tokens that require protection. Copies of TSM, WAL, Parquet, catalog files, or backup directories can expose nearly the entire dataset and system metadata.

This lesson focuses on three layers:

1. **Object storage:** buckets/containers or S3-compatible object stores where InfluxDB 3 stores Parquet files and metadata.
2. **Disks:** TSM/WAL/meta directories of InfluxDB 1.x/2.x, local data directories of InfluxDB 3 Core, container volumes, and backup staging areas.
3. **Backups:** access permissions, encryption, consistency, retention periods, off-fault-domain copies, and recoverability.

The goal is not merely creating an extra copy of data. A secure strategy must answer: who can read or delete data, where data is encrypted, whether backups are consistent, where decryption keys are kept, and whether operations can recover within committed SLAs.

### 1.1. Threat Scenarios

| Scenario | Consequence | Primary Mitigation |
| --- | --- | --- |
| Public bucket or overly broad policy | Outsiders read or download all Parquet files | Block public access, IAM least privilege, audit bucket policies |
| Object store access key leaked | Attackers read, overwrite, or delete data | Short-lived IAM roles, credential rotation, auditing, and scoped permissions |
| Server or disk stolen | Local TSM/WAL/meta or Parquet files read offline | Volume encryption, restricted filesystem permissions, key protection |
| Ransomware deletes both data and backups sharing credentials | Loss of recovery capability | Backups in separate account/bucket, separate credentials, versioning/immutability |
| Files change while backup is running | Backup set contains inconsistent catalog and data states | Use the backup procedure matching your version and storage engine |
| Restore uses wrong version or order | Node fails to start or catalog mismatches Parquet | Record version, node/cluster IDs, and test restores |
| Backup contains tokens or sensitive configs | Access credentials exposed upon stealing backup | Encrypt backups, restrict readers, manage secrets separately |

### 1.2. Distinguishing Data Protection from Availability

Replication, high availability, and backups solve different problems. Replicas keep serving when a node fails; they can also replicate accidental deletions or corrupted writes. Backups preserve an independent recovery point. Encryption protects confidentiality when data rests on disk or in object storage; it does not stop an authorized identity from querying data.

Therefore, combine authorization, encryption, independent backups, and restore drills. Never treat any single mechanism as a full substitute for the others.

## 2. Storage Models Across InfluxDB Generations

InfluxDB generations differ in physical layout and backup tooling. Never run one generation's backup tool directly on another generation's internal files.

| Generation | Main Storage Components | Locations to Protect | Typical Backup Method |
| --- | --- | --- | --- |
| InfluxDB 1.x / TSM | TSM shard files, WAL, metastore | `data.dir`, `wal-dir`, `meta.dir`, and backup directory | `influxd backup -portable` / `influxd restore -portable` |
| InfluxDB 2.x / TSM | TSM engine, BoltDB metadata, engine data/WAL | Data directory, BoltDB, backup directory, and operational tokens/secrets | `influx backup` / `influx restore` |
| InfluxDB 3 Core | Parquet objects and catalog/WAL/snapshots in object store or local file object store | Bucket/container, node prefix, credentials, and data directory if using `file` | Manual ordered object-store backup; Core has no built-in backup/restore CLI |
| InfluxDB 3 Enterprise | Shared object storage for cluster and node state | Cluster prefix, node prefixes, compactor state, license/config, and bucket credentials | CLI backup/restore on upgraded storage engine; manual procedure for legacy Parquet engine |

### 2.1. InfluxDB 1.x and 2.x Using TSM

TSM stores shard data in read-optimized files; the WAL holds recent writes before compaction into TSM. The metastore or metadata database holds databases, retention policies, shards, and configuration. Copying only the TSM directory while omitting WAL or metadata can leave out recent writes or lack metadata needed to open shards.

InfluxDB 1.x commonly configures three separate paths: `data.dir`, `data.wal-dir`, and `meta.dir`. InfluxDB 2.x manages data directories and the metadata database according to the installed version's layout. Verify exact directories from node configuration before designing snapshots or filesystem backups. <sup>[1], [2]</sup>

### 2.2. InfluxDB 3 Using Object Storage and Parquet

InfluxDB 3 Core can use `file` object storage on local disk, `s3` (including S3-compatible services like MinIO), Google Cloud Storage, or Azure Blob Storage. Data is written as Parquet; catalog, WAL, and snapshots also live inside the object storage hierarchy. Object storage is the source of truth for catalog state, not just an export folder to sync arbitrarily. <sup>[3], [4]</sup>

InfluxDB 3 Enterprise uses object storage for cluster data and metadata. Depending on the storage engine, backups may use built-in commands or manual ordered object copies. Always record edition, version, storage engine, cluster ID, and node ID in runbooks. <sup>[5]</sup>

## 3. Building Trust Boundaries for Object Storage

Object stores typically hold persistent data and catalogs. Bucket access credentials therefore carry massive authority over InfluxDB data. Create dedicated identities per cluster or workload; never share one access key with other applications, analytics tools, or backup jobs.

### 3.1. Separating Data Buckets and Backup Buckets

Reference design:

```mermaid
flowchart TD
    A["InfluxDB 3 node / cluster"] -->|"IAM role: read/write/delete prefix"| B["Primary object bucket"]
    B --> C["Parquet, WAL, snapshots, catalog"]
    D["Backup job / Enterprise backup engine"] -->|"read source"| B
    D -->|"write only"| E["Separate backup bucket / account"]
    F["Restore operator"] -->|"temporary read access"| E
    F -->|"controlled restore"| G["Recovery environment"]
    H["KMS / key management"] --> B
    H --> E
```

Backup buckets should sit in a separate account or project, under separate administrative control, and must not be writable/deletable by credentials running InfluxDB. If the same IAM role can delete both data and backup buckets, ransomware or a leaked access key can destroy both.

### 3.2. Least Privilege for S3

InfluxDB 3 Core documentation provides baseline least-privilege examples for S3 object stores:

- On the bucket: `s3:GetBucketLocation` and `s3:ListBucket`.
- On objects in the bucket: `s3:PutObject`, `s3:GetObject`, and `s3:DeleteObject`.

These are permissions for the InfluxDB process to read/write/manage objects in the bucket. Never grant `s3:*` across every bucket in the account. Restrict `Resource` to the exact bucket and cluster/node prefix. In production, prefer IAM roles (such as instance profiles or workload identity/IRSA on EKS) over long-lived access keys when supported by the platform. <sup>[6]</sup>

Minimal illustrative policy showing resource scope:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "BucketMetadata",
      "Effect": "Allow",
      "Action": [
        "s3:GetBucketLocation",
        "s3:ListBucket"
      ],
      "Resource": "arn:aws:s3:::influxdb-prod"
    },
    {
      "Sid": "InfluxObjects",
      "Effect": "Allow",
      "Action": [
        "s3:GetObject",
        "s3:PutObject",
        "s3:DeleteObject"
      ],
      "Resource": "arn:aws:s3:::influxdb-prod/cluster-a/*"
    }
  ]
}
```

Real policies must fit your deployment, prefix, provider, and backup/restore operations. When enabling SSE-KMS with customer-managed keys, grant required KMS permissions to the role (usually encrypt/data-key generation on writes and decrypt on reads) and scope key policies to exact principals. Do not grant key-administration permissions to the InfluxDB process unless needed.

### 3.3. Never Make Buckets Public

On S3, enable Block Public Access at both account and bucket levels; never create public ACLs or policies allowing anonymous principals. Use bucket policies to deny non-TLS requests and allow only approved workload principals. On Azure Blob or GCS, disable anonymous/public access and use managed identities/service accounts.

Do not confuse private endpoints (private endpoint/VPC endpoint) with encryption. Private networking reduces exposure surface; TLS is still needed to protect data in transit.

### 3.4. Object Stores Must Provide Appropriate Consistency Semantics

InfluxDB 3 Core requires an object store with:

1. Strong read-after-write: a `GET` immediately after a successful `PUT` must observe the newly written object.
2. Strong list-after-write: a `LIST` immediately after a `PUT` must show the new key.
3. Conditional PUT (`PUT`-if-not-exists): two concurrent creations of the same key must be serialized; only one succeeds.

Backends lacking these semantics can cause catalog split-brain, stale reads at node startup, or node state warnings. Never substitute S3 with an "S3-compatible" service based solely on protocol name; verify consistency semantics and provider support requirements. <sup>[4]</sup>

## 4. Object Storage Encryption and Key Management

At-rest encryption in object stores is typically handled by the storage provider. On S3, configure default bucket encryption (SSE-S3 or SSE-KMS); on Azure Blob and Google Cloud Storage, use service-side encryption or customer-managed keys per organizational policy. InfluxDB 3 writes Parquet to object storage, so do not assume enabling InfluxDB tokens/auth automatically encrypts objects in the bucket.

### 4.1. Choosing Provider-Managed vs. Customer-Managed Keys

| Mechanism | When Appropriate | Controls Required |
| --- | --- | --- |
| Provider-managed key | Basic at-rest encryption, simple operations | Confirm service enables it by default and check scope |
| Customer-managed key (KMS/Key Vault/Cloud KMS) | Need key policy control, auditing, rotation, and revocation | Encrypt/decrypt permissions, key availability, rotation, and key recovery |
| Volume/disk encryption | Object store is local filesystem or TSM sits on disk | Volume unlock keys, snapshots, and backups must follow the same standard |
| Separate backup encryption | Backups downloaded to NAS, removable media, or isolated storage | Backup keys separated from primary bucket and database account |

With customer-managed keys, backups cannot be decrypted if the key is deleted or KMS permissions are revoked. Never delete old keys immediately after rotation; retain needed key versions for the full backup retention period. Restore drills must verify decrypt permissions using the exact identity that will be used in an incident.

### 4.2. TLS Encryption to Object Storage

InfluxDB 3 Core has `--object-store-tls-allow-insecure` for certain object-store environments with invalid certificates. This option disables TLS certificate verification and should only be used in testing; production must install valid CAs/certificates, use HTTPS, and verify hostnames. <sup>[7]</sup>

Never pass access keys on the command line if the system logs process arguments or shell history. Prefer workload identities/roles; if secrets are unavoidable, load them from a secret manager or config files readable only by the service account.

### 4.3. Versioning, Soft Delete, and Object Lock

Object versioning/soft delete can help recover accidentally overwritten or deleted objects. Core documentation suggests considering short-term versioning, typically around 1–2 days, on data buckets. InfluxDB 3 writes mostly immutable Parquet files and compaction produces new objects, so versioning is most helpful for recovering accidentally deleted objects; keeping versions longer increases cost. Versioning does not replace periodic backups to a separate bucket/account. <sup>[8]</sup>

Object Lock/WORM can fit backup buckets to block unauthorized deletion, provided retention and deletion permissions are designed properly. Never blindly apply retention locks to active data buckets: InfluxDB compaction and lifecycle management must manage old objects. Test with your provider and InfluxData before applying immutability policies to a primary object store.

## 5. Protecting Disks and Filesystems

For InfluxDB 1.x/2.x, data, WAL, and metadata normally reside on the host filesystem. For InfluxDB 3 Core using `--object-store file`, Parquet, catalog, WAL, and snapshots are likewise written to a local data directory. Filesystem read access bypasses InfluxDB's API/token layer; therefore, only authorized processes and operators should be able to read these directories.

### 5.1. Ownership and Permissions

- Run InfluxDB under a dedicated service account, never as `root` or an interactive user account.
- Allow only the service account and approved operations groups to read/write data, WAL, meta, configs, and logs.
- Set restrictive default permissions (for example, `0750` on directories, `0600` on files holding secrets/private keys); adjust for actual users/groups and deployment methods.
- Never place data directories under web roots, public shared folders, or user home directories.
- Restrict read access on configuration files containing object-store credentials, TLS private keys, and bootstrap tokens.
- Use ACLs, filesystem auditing, and `sudo` controls to prevent unrelated operators from copying database directories.

Example ownership check on Linux:

```bash
sudo install -d -o influxdb -g influxdb -m 0750 /var/lib/influxdb/data
sudo install -d -o influxdb -g influxdb -m 0750 /var/lib/influxdb/wal
sudo install -d -o influxdb -g influxdb -m 0750 /var/lib/influxdb/meta

sudo chown -R influxdb:influxdb /var/lib/influxdb
sudo chmod 0750 /etc/influxdb
```

The paths and usernames in this example match a typical Linux InfluxDB 1.x installation; do not apply them verbatim to containers, InfluxDB 2.x, or InfluxDB 3 Core packages. Before changing ownership/permissions on a running node, verify the actual service user and mounts so the database does not lose access.

### 5.2. Volume and Snapshot Encryption

InfluxDB OSS v1 has no built-in data-at-rest encryption; InfluxData documentation recommends disk-layer encryption. For TSM/WAL/meta on VMs or bare metal, use cloud encrypted block volumes or full-disk encryption such as LUKS/dm-crypt. For InfluxDB 3 Core's local object store, encrypt the volume hosting the data directory. <sup>[9]</sup>

Token hashing in InfluxDB OSS 2.9.0 protects tokens stored in metadata; it does not encrypt TSM/WAL files or the entire data directory. Therefore, still apply OS/cloud volume encryption for InfluxDB 2.x data and protect decryption keys independently.

Volume encryption protects data only when a device/volume is detached or a snapshot is accessed without authorization. While the volume is mounted and the service is running, processes with read access can still read data. Thus, filesystem permissions, process privileges, and snapshot permissions must still be restricted.

Volume snapshots are also data copies. Verify whether snapshots inherit encryption keys, retention, IAM policies, and secure storage locations. Never treat snapshots in the same account with the same deletion permissions as an independent backup.

### 5.3. Separate Mounts and WAL Protection

With TSM, data and WAL can be placed on separate volumes for performance/IOPS requirements. This helps capacity management and recovery, but backups must preserve consistency across WAL, TSM, and metadata. When snapshotting multiple volumes, use consistent snapshot groups or follow stop/flush procedures; snapshotting individual volumes at different timestamps can leave an inconsistent state.

Never delete WAL files via filesystem commands to free disk space. The WAL is part of the durability path; if a filesystem fills up, follow capacity runbooks and InfluxDB procedures rather than deleting files open by the running process.

### 5.4. Default Sandbox of InfluxDB 3 Core

On Linux installed via DEB/RPM with systemd 248 or later, InfluxDB 3 Core ships a sandboxed service unit: running as unprivileged user `influxdb3`, `UMask=0027`, `ProtectSystem=strict`, `ProtectHome=true`, `PrivateTmp=true`, `NoNewPrivileges=true`, plus syscall/namespace restrictions. This limits blast radius if the process is compromised; it does not replace bucket permissions or volume encryption. <sup>[10]</sup>

The default configuration directory is `/etc/influxdb3`; if placing sensitive credentials there, documentation recommends tightening permissions to `0750`. The default data directory for the DEB/RPM package's `file` object store is `/var/lib/influxdb3/data`. Customize the unit only via `systemctl edit influxdb3-core`, never by editing the packaged unit file directly. Full sandboxing requires systemd 248+; on older versions, some directives may not be enforced. <sup>[10]</sup>

### 5.5. Containers and Volume Mounts

- Mount the data directory onto a persistent volume; never rely on the container's writable layer.
- Mount backup volumes only into containers running backup jobs when needed; never let the database container write/delete backups.
- Run containers under unprivileged UIDs/GIDs and align volume ownership.
- Restrict access to the Docker socket; controlling Docker is nearly equivalent to root on the host.
- Protect compose files, Kubernetes Secrets, environment files, and manifests containing object-store credentials.
- During restores, verify the container user can read files without widening permissions beyond what is needed.

## 6. Encrypting Transit and Intermediate Staging

At-rest encryption does not protect data in transit between Telegraf, applications, InfluxDB, object stores, or backup targets. Enable TLS across network links and verify certificates on both clients and servers.

### 6.1. Client Connections to InfluxDB

For InfluxDB 3 Core/Enterprise, configure certificate and private key via `--tls-cert` and `--tls-key`; set minimum TLS version to `tls-1.2` or `tls-1.3` per environment requirements. For InfluxDB 1.x/2.x, enable HTTPS/TLS with the version's respective settings. Telegraf, CLIs, Java clients, and proxies must trust the CA and verify hostnames; never disable certificate verification in production. <sup>[11], [12]</sup>

### 6.2. Internal Networks and Backup Ports

Open only necessary ports to approved subnets/clients. InfluxDB 1.x uses port `8088` for backup/restore RPC; never expose this port to the Internet, and if remote backup is needed, allowlist only the backup host. Query/write APIs must be restricted by firewalls, security groups, or private endpoints. <sup>[9]</sup>

For InfluxDB 3, avoid binding the API publicly before configuring authentication and network policies. Prefer private networks or a TLS reverse proxy/API gateway with access control, and restrict egress strictly to the required object-store endpoint.

### 6.3. Protecting Staging Areas and Backup Files

Backups often pass through a temporary staging area before upload to another repository. The staging directory must have permissions equal to or stricter than the data directory, be encrypted, have dedicated capacity/quotas, and be cleaned up per retention. Never place backup files in web server folders, broad shared drives, or uncontrolled user directories.

After uploading, verify objects/manifests and checksums if your workflow generates them; then securely remove staging files per media policy. On SSDs/cloud block storage, file deletion does not guarantee physical overwrite; volume encryption and revoking keys/permissions are stronger protections.

## 7. Designing a Recoverable Backup Strategy

Backups must be designed around recovery targets, not just cron schedules.

- **RPO (Recovery Point Objective):** maximum acceptable data loss measured in time.
- **RTO (Recovery Time Objective):** maximum time allowed to restore service after an incident.
- **Retention:** duration to keep full/incremental backups and immutable copies.
- **Restore scope:** a single bucket/database, one node, a cluster, or an entire environment.
- **Dependencies:** InfluxDB binary/version, storage engine, node/cluster IDs, credentials, TLS certificates, KMS keys, and configs needed to reopen data.

Example: if RPO is 15 minutes and RTO is 2 hours, daily backups will not meet RPO. You must choose appropriate snapshot/backup or persistence mechanisms and measure actual restore times. Never infer RPO solely from backup job frequency; in InfluxDB 3, recent writes may remain in memory/WAL and not yet be captured at a backup point depending on engine type.

### 7.1. The 3-2-1 Model and Deletion-Resistant Copies

A reference design:

1. Primary dataset on production object store or volume.
2. Scheduled backup in a different bucket, different account/project, or fault domain.
3. A third copy in an independent or offline location according to recovery requirements.
4. Backup credentials differ from InfluxDB credentials; the database process has no permission to delete backups.
5. Versioning/immutability and retention lock on the backup target where appropriate.

The 3-2-1 model is an operational principle; not every environment must use a single provider. What matters is that a primary failure or compromised primary credential cannot simultaneously destroy all backup copies.

### 7.2. What Needs to Be Backed Up

| Component | Why Needed | Notes |
| --- | --- | --- |
| Time-series data | Metrics, sensor readings, and events | Use backup tooling matching the exact version |
| Metadata/catalog | Databases, buckets, schemas, retention, catalog state | Do not separate from data files during manual backups |
| WAL/snapshots | Uncompacted writes and consistency points | Do not omit if the version's procedure requires them |
| Server configuration | Endpoints, storage paths, TLS, node/cluster IDs | Store copies with secrets redacted |
| Tokens/credentials | Authentication on restore and startup | Manage via secret manager; never leave plaintext arbitrarily in backups |
| TLS certificates/private keys | Restore TLS channels | Protect private keys separately and track expiry |
| KMS key metadata/policies | Decrypt encrypted objects/volumes | Keys must not be deleted before backup retention expires |
| License/Enterprise config | Start Enterprise clusters | Back up per edition requirements and official procedures |

### 7.3. Protecting Backups

- Encrypt backups in transit and at rest.
- Separate permissions for creating backups, reading backups, deleting backups, and restoring.
- Use unique backup names; record manifests, versions, and checksums.
- Store restore runbooks alongside backups, but never store plaintext tokens/secrets in runbooks.
- Enable auditing on read, delete, retention-change, and key-policy-change operations.
- Set lifecycle rules to expire per approved retention; verify incremental parents are not deleted while dependent children remain.
- Regularly test-restore into an isolated environment and verify data, rather than merely checking that files exist.

### 7.4. Why Snapshots/Replicas Do Not Replace Backups

Snapshots can share the same account, key, and delete permissions as primary storage. Replicas typically synchronize deletions or corrupted data. Versioning helps recover deleted/overwritten objects over a short window, but does not always restore an entire dataset to a consistent point in time. Separate backups and tested restores provide predictable recovery.

## 8. Backing Up and Restoring InfluxDB 1.x

InfluxDB 1.x uses TSM and provides `influxd backup`/`influxd restore`. For InfluxDB OSS 1.5+, prefer the portable format when compatibility across supported versions is needed. Legacy format is only for compatibility with very old versions. <sup>[13]</sup>

### 8.1. Portable Backup

Example backing up all databases:

```bash
influxd backup -portable /secure-backups/influxdb-1/full-2026-12-07
```

Backing up a single database or time window can add `-db`, `-start`, `-stop` flags per version documentation. Note that time-based backups select shards containing points in the range rather than trimming points at exact boundaries; restored data may include points outside the requested range. <sup>[13]</sup>

### 8.2. Consistency Requirements and Limitations

- The InfluxDB service must be running when using the standard backup utility; exceptions exist for certain offline legacy restores.
- Restore source and target must match versions or differ within documented minor-version compatibility bounds.
- Portable backup skips the WAL and in-memory cache; it is not a byte-for-byte copy of every live file.
- Do not manually copy `data/` while the server is writing and treat it as a complete backup.
- Backup/restore RPC defaults to port `8088`; keep this port on private networks and allow only authorized backup hosts.

### 8.3. Restore

Example restoring a portable backup:

```bash
influxd restore -portable /secure-backups/influxdb-1/full-2026-12-07
```

Before restoring to production, verify target version, format, disk space, and database scope. When performing an offline legacy restore, note that it overwrites destination data. Test on a fresh node/volume and verify databases, retention policies, shards, and sample queries before switching traffic.

### 8.4. Protecting Metadata and Backup RPC

The metastore can contain database names, retention policies, shards, and continuous queries; metadata backups are as sensitive as data backups. Never open port `8088` to the Internet. If backing up across hosts, firewall rules must permit only the backup host's IP; protect backup directories and metadata files under the same data classification as the database. <sup>[2], [9], [13]</sup>

## 9. Backing Up and Restoring InfluxDB 2.x

InfluxDB OSS 2.x provides `influx backup` and `influx restore` to back up data plus metadata from an OSS instance. Backups are written as a set of files in the destination directory. The CLI requires credentials/tokens appropriate for the instance and organization. <sup>[14]</sup>

### 9.1. Backing Up the Full OSS Instance

Example using a CLI config or environment variables set for host, org, and token:

```bash
influx backup /secure-backups/influxdb-2/full-2026-12-07
```

You can pass `--host`, `--org` or `--org-id`, and `--token` as needed. Never place tokens directly in committed scripts, CI logs, or shell history. Prefer a secret manager and a backup identity with least-privilege permissions.

### 9.2. Restore and Bucket Restrictions

Example restoring a backup into an OSS instance:

```bash
influx restore /secure-backups/influxdb-2/full-2026-12-07
```

The restore command cannot restore directly into an already-existing bucket. Use `--new-bucket` to create a new bucket, or delete the target bucket before restoring if approved by procedure and old data is safely protected. Be cautious with `--full`: it replaces all time-series data and key-value metadata such as tokens, dashboards, users, and other metadata. <sup>[15]</sup>

### 9.3. Token Hashing Starting in InfluxDB OSS 2.9.0

Starting in InfluxDB OSS 2.9.0, token hashing is enabled by default: tokens are stored hashed on disk; copies of database files do not contain directly usable plaintext tokens. Original tokens cannot be reverse-recovered once hashed. Backups taken from 2.9.0+ instances do not contain a plaintext operator token by default; a full restore requires supplying the operator token via `influx restore --operator-token` with `influx` CLI 2.8.0 or later. Capture the operator token needed for restore before the first startup when upgrading to 2.9.0. <sup>[14], [15]</sup>

### 9.4. Things Not to Confuse

- `influx backup` is an InfluxDB OSS v2 command; do not use it for InfluxDB Cloud or to back up internal files of InfluxDB 1.x.
- v2 backups do not automatically replace backups of OS configs, TLS private keys, secret managers, or KMS policies.
- v2.9+ backups and restore procedures must account for token hashing; keep the operator token in a controlled secret vault.
- When restoring into a new bucket for verification, use `--new-bucket` and verify data before pointing applications to that bucket.

## 10. Backing Up and Restoring InfluxDB 3 Core

InfluxDB 3 Core stores data and metadata in object storage. Per current Core documentation, Core **has no built-in backup/restore commands**; objects must be copied in the published order. This procedure applies to durable object stores such as local `file`, S3/S3-compatible (MinIO), Azure Blob, and Google Cloud Storage; it does not apply to `memory` object stores because data is not persisted. <sup>[8]</sup>

### 10.1. Object Structure to Understand

| Path Under Node Prefix | Contents | Role in Recovery |
| --- | --- | --- |
| `<node_id>/_catalog_checkpoint` | Catalog checkpoint | Checkpoint of catalog state |
| `<node_id>/catalog/` | Catalog log | Metadata changes since the checkpoint |
| `<node_id>/wal/` | Write-ahead log | Writes not yet fully reflected in snapshots/Parquet |
| `<node_id>/snapshots/` | Snapshot files | Manifests/summaries referencing persisted Parquet files |
| `<node_id>/dbs/<db>/<table>/<date>/` | Parquet files | Data organized by database, table, and time |
| `<node_id>/table-snapshots/` | Table snapshot cache | Rebuilt on restart; not required in Core backups |

Node ID and prefix are part of the layout. When copying to a backup bucket, preserve the directory structure and record node ID, object-store type, InfluxDB version, and backup timestamp in the manifest/runbook. <sup>[8]</sup>

### 10.2. Manual Backup Order

Core documentation recommends copying in this order:

1. `snapshots/`
2. `dbs/`
3. `wal/`
4. `catalog/`
5. `_catalog_checkpoint`

Perform this during downtime or low-load periods if possible. Copying files while the server is active is a transient operation; if files change mid-copy, the backup may not reflect a consistent state. Use storage/filesystem snapshots if the platform supports them and semantics are verified. <sup>[8]</sup>

Example with a local `file` object store:

```bash
set -euo pipefail

: "$DATA_DIR"
: "$NODE_ID"
: "$BACKUP_DIR"

SOURCE="$DATA_DIR/$NODE_ID"
DEST="$BACKUP_DIR/$NODE_ID"

mkdir -p "$DEST"
cp -a "$SOURCE/snapshots" "$DEST/"
cp -a "$SOURCE/dbs" "$DEST/"
cp -a "$SOURCE/wal" "$DEST/"
cp -a "$SOURCE/catalog" "$DEST/"
cp -a "$SOURCE/_catalog_checkpoint" "$DEST/"

printf 'Backup copied to %s\n' "$DEST"
```

This illustrates copying in documented order, not a transactional snapshot tool. Run it during a maintenance window or after taking a consistent storage snapshot. The destination must reside outside the data directory and be independently encrypted and access-restricted.

### 10.3. Copying from S3 to a Backup Bucket

Example commands illustrating object prefix ordering:

```bash
set -euo pipefail

SOURCE_BUCKET="influx-primary"
BACKUP_BUCKET="influx-backups"
NODE_ID="node-a"
BACKUP_PREFIX="backup-20261207"

aws s3 sync "s3://$SOURCE_BUCKET/$NODE_ID/snapshots/" \
  "s3://$BACKUP_BUCKET/$BACKUP_PREFIX/$NODE_ID/snapshots/"
aws s3 sync "s3://$SOURCE_BUCKET/$NODE_ID/dbs/" \
  "s3://$BACKUP_BUCKET/$BACKUP_PREFIX/$NODE_ID/dbs/"
aws s3 sync "s3://$SOURCE_BUCKET/$NODE_ID/wal/" \
  "s3://$BACKUP_BUCKET/$BACKUP_PREFIX/$NODE_ID/wal/"
aws s3 sync "s3://$SOURCE_BUCKET/$NODE_ID/catalog/" \
  "s3://$BACKUP_BUCKET/$BACKUP_PREFIX/$NODE_ID/catalog/"
aws s3 cp "s3://$SOURCE_BUCKET/$NODE_ID/_catalog_checkpoint" \
  "s3://$BACKUP_BUCKET/$BACKUP_PREFIX/$NODE_ID/_catalog_checkpoint"
```

In production, replace bucket/node IDs with real values fetched from a secret/config store; never embed credentials in scripts. The backup role only needs read on primary and write on the backup prefix. Never grant primary delete permission to the backup job unless required.

### 10.4. Restoring Core

Restoring overwrites existing state. Prefer restoring into a fresh data directory/bucket or recovery environment; replace production only after verifying the backup and establishing a rollback plan. Core documentation recommends this restore order:

1. Catalog checkpoint file.
2. Catalog directory.
3. WAL directory.
4. Database (`dbs`) directory.
5. Snapshots directory.

Example restoring into a new local data directory:

```bash
set -euo pipefail

: "$BACKUP_DIR"
: "$DATA_DIR"
: "$NODE_ID"

DEST="$DATA_DIR/$NODE_ID"
mkdir -p "$DEST"

cp -a "$BACKUP_DIR/$NODE_ID/_catalog_checkpoint" "$DEST/"
cp -a "$BACKUP_DIR/$NODE_ID/catalog" "$DEST/"
cp -a "$BACKUP_DIR/$NODE_ID/wal" "$DEST/"
cp -a "$BACKUP_DIR/$NODE_ID/dbs" "$DEST/"
cp -a "$BACKUP_DIR/$NODE_ID/snapshots" "$DEST/"
```

Before starting the server, ensure the InfluxDB process is stopped if replacing an existing data directory, ownership matches the service account, and configuration points to the exact object store/node ID. Never run recursive deletes on production buckets or data directories without approval and a verified copy.

### 10.5. Recovery Point and Limitations

Core recovery reaches a consistent point at the latest snapshot present in the backup. Data written after that snapshot may be lost if the corresponding WAL was removed after the backup timestamp. Parquet files without snapshot references are ignored. The `table-snapshots/` directory can be excluded from backups because it is rebuilt on restart; including it merely inflates backup size. <sup>[8]</sup>

Core documentation recommends short-term versioning, typically 1–2 days, as an extra safeguard against accidental deletion; periodic backups to a separate object store remain essential to protect against corruption, compromise, or mass deletion in primary storage. <sup>[8]</sup>

## 11. Backing Up and Restoring InfluxDB 3 Enterprise

InfluxDB 3 Enterprise has two backup paths depending on the storage engine:

- Clusters on the upgraded storage engine (default for new clusters or after running `--upgrade-pacha-tree`): use the built-in `influxdb3` backup/restore CLI.
- Clusters still running the Parquet engine (such as clusters initialized on 3.10 or earlier and not yet upgraded): use the manual object-storage procedure.

Do not run the built-in backup CLI on legacy Parquet-engine clusters; the backup endpoint may return 404. Built-in backup/restore runs on nodes performing compaction and requires an admin token or admin user. Query-only and ingest-only nodes cannot fulfill this role. <sup>[5]</sup>

### 11.1. Full and Incremental Backups on the Upgraded Engine

Example creating a full backup:

```bash
influxdb3 create backup --name base --token "$ADMIN_TOKEN"
influxdb3 status backup --name base --token "$ADMIN_TOKEN"
```

The command returns when backup starts, not when it completes. Create an incremental child only after the parent reaches `completed` status.

```bash
influxdb3 create backup --name inc-1 \
  --incremental --parent base --token "$ADMIN_TOKEN"

influxdb3 status backup --name inc-1 --token "$ADMIN_TOKEN"

influxdb3 create backup --name inc-2 \
  --incremental --parent inc-1 --token "$ADMIN_TOKEN"
```

Incrementals contain only changes since their parent; when restoring an incremental, InfluxDB walks the parent chain back to the full backup to build a complete restore. Deleting an incremental with the `--incremental` flag also deletes dependent child backups; inspect the dependency chain before retention cleanup. <sup>[5]</sup>

### 11.2. Restore Is a Point-in-Time Rollback

Example restoring from a full or incremental backup:

```bash
influxdb3 create restore --backup inc-2 --token "$ADMIN_TOKEN"
influxdb3 show restores --token "$ADMIN_TOKEN"
```

Restore runs asynchronously and only one restore can run at a time cluster-wide. It is a point-in-time rollback, not an additive merge: the catalog is rolled back to the backup's checkpoint and the WAL is truncated to the matching watermark. Writes made after the backup point may be discarded from the restored state. <sup>[5]</sup>

Before running a production restore, communicate downtime/data impact, verify backup name and timestamp, capture current state if possible, and check downstream consumers. Never treat restore as a harmless "undo" operation to run casually.

### 11.3. Unpersisted Data and Version 3.12.3+

Backups include only data already persisted to object storage. Writes still in memory and not yet flushed to the WAL are excluded from the backup. The default behavior `no_sync=false` acknowledges writes after WAL persistence completes, reducing the window of unpersisted data prior to backup. <sup>[5]</sup>

In InfluxDB 3.12.3 and later, the compactor holds file deletions while a backup runs to avoid deleting files the backup still needs to copy; the `influxdb3_compactor_backup_deletes_held` metric equals 1 while a hold is active. Even so, monitor backup status until `completed`, watch for `backup hold lapsed` errors, and monitor object-store capacity/cost. <sup>[5], [16]</sup>

### 11.4. Recovering to a New Object Store

For disaster recovery to another object store, the Enterprise procedure requires copying the backup directory under the cluster prefix to an empty destination object store, preserving the original deployment's cluster ID and node IDs, and starting nodes per runbook. This is a cluster-level operation; do not change node IDs or cluster ID to "simplify" things without following a supported migration workflow. <sup>[5]</sup>

### 11.5. Protecting Backup/Restore Permissions

- Only compactor nodes and admin identities should be permitted to create/restore backups.
- Backup credentials should have write access to a separate backup prefix; restore operators should only be granted backup read and restore execution during maintenance windows.
- Never leave admin tokens in scripts or shell history; use a secret manager and revoke/rotate after incidents.
- Audit create, cancel, delete backup, and restore operations.
- Protect the cluster catalog, Enterprise configurations, and license files per version documentation.

## 12. Enterprise Still Running the Parquet Engine: Manual Backup

Enterprise clusters started on InfluxDB 3.10 or earlier that have not upgraded their storage engine continue using the manual object-storage procedure. Do not assume every Enterprise cluster has the built-in backup CLI. Verify engine status before picking a runbook. <sup>[5]</sup>

### 12.1. Components That Must Be Retained

| Scope | Object/Path | Meaning |
| --- | --- | --- |
| Cluster | `<cluster_id>/_catalog_checkpoint`, `<cluster_id>/catalog/` | Cluster catalog and metadata |
| Cluster | `<cluster_id>/enterprise` | Enterprise configuration |
| Cluster | `commercial_license`, `trial_or_home_license` | License file if present |
| Each node | `<node_id>/snapshots/`, `dbs/`, `wal/` | Per-node data and WAL |
| Compactor node | `<node_id>/cs`, `cd`, `c` | Compaction summary/detail and generation/Parquet files |

### 12.2. Backup and Restore Order

Enterprise docs for the legacy Parquet engine recommend:

| Operation | Order |
| --- | --- |
| Backup | 1) Compactor directories (`cs`, `cd`, `c`); 2) `snapshots`, `dbs`, `wal` of all nodes; 3) cluster catalog and checkpoint; 4) license files |
| Restore | 1) Cluster catalog and checkpoint; 2) license files; 3) `snapshots`, `dbs`, `wal` of all nodes; 4) compactor directories (`cs`, `cd`, `c`) |

Manual backups should run during downtime or low load to minimize copying an inconsistent set of objects. Restores overwrite existing state; stop all nodes per runbook, restore into a bucket/cluster with matching IDs, verify object counts/permissions, and then start nodes in the designed cluster startup order. <sup>[5]</sup>

For multi-node clusters, do not back up only a query-serving node. Maintain a complete inventory of node IDs, compactor nodes, cluster ID, licenses, and object prefixes. Missing compactor state or catalog files can prevent the cluster from reconstructing metadata/generations.

## 13. Restore Drills and Disaster Recovery Procedures

A backup is considered valid only once it has been successfully restored. A job reporting success or a bucket holding objects does not prove data is recoverable.

### 13.1. Periodic Drill Procedure

1. Select a scheduled backup and record InfluxDB version, edition, storage engine, cluster/node IDs, backup timestamp, and expected RPO.
2. Verify manifest, file counts, sizes, checksums if available, backup status, and parent chain if incremental.
3. Provision an isolated recovery environment; use a fresh object store/bucket or volume.
4. Grant backup read and KMS decrypt permissions via a dedicated restore identity; never reuse broad production credentials.
5. Restore using the exact tool and order for the version; never mix 1.x, 2.x, and 3.x CLIs.
6. Start InfluxDB with the compatible binary/storage engine; inspect logs, catalog, WAL replay, and file permissions.
7. Verify databases/buckets, tables/measurements, schemas, retention, time ranges, first/last points, and representative business queries.
8. Test Telegraf/application connectivity using reissued tokens/secrets; never depend on plaintext credentials incidentally present in a backup.
9. Measure elapsed time from start until test queries and writes succeed; record actual RTO.
10. Measure data loss relative to the simulated incident timestamp to verify RPO; update runbooks and backup schedules.

### 13.2. Pre-Production Restore Checklist

- Confirm exact backup name, timestamp, version, edition, and storage engine.
- Confirm the backup completed and any incremental parent chain is intact.
- Check target bucket/volume and available capacity.
- Check IAM/KMS permissions and TLS certificates.
- Take a snapshot/copy of the current state before destructive actions.
- Have a plan for stopping nodes, switching traffic, and rolling back.
- Identify who approves the restore and who validates data.
- Verify dashboards, alerts, Telegraf, APIs, and consumers after restore.

### 13.3. Upgrades and Version Compatibility

Never assume a backup from one major version can restore directly into another major version. InfluxDB 1.x portable format has its own compatibility range; InfluxDB 2.x has token hashing and CLI version requirements; InfluxDB 3 changes catalog/storage-engine formats across releases. Check two specific milestones:

- **InfluxDB 3.10:** first startup automatically upgrades the catalog format from v2 to v3; binaries 3.9.x and older cannot read the new catalog. Backing up the exact catalog path pre-upgrade is the rollback path to 3.9.x.
- **InfluxDB 3.12:** the catalog adds feature-level records unreadable by 3.11.x binaries once the cluster commits the new feature level. Back up the full catalog snapshot/log per 3.12 instructions before upgrading; restoring that catalog is required to roll back to 3.11.x.

For versions prior to 3.10, catalog paths may differ by source version; never assume a single path works across all releases. <sup>[13], [14], [15], [17]</sup>

Record the binary/container image or package version running at backup time, object store configs, and migration notes. When rolling back, follow supported rollback procedures rather than simply swapping the binary to an older version.

### 13.4. Recovering When an Object Store or Credential Is Lost

If the primary bucket is deleted or compromised, do not immediately restore back onto that same bucket. Create a new recovery bucket, verify encryption/key policies, IAM, and consistency semantics, then restore into the separate namespace/bucket. Once data is verified, update InfluxDB configuration to point to the recovery store before shifting traffic.

If an access key is lost while the bucket remains intact, create a new role/credential with least privilege; never reuse a suspected compromised key. If a KMS key is lost, having backup files is not enough to recover; key recovery must be part of the DR plan.

## 14. Common Issues and Troubleshooting

| Symptom | Common Cause | Resolution |
| --- | --- | --- |
| InfluxDB 3 Core lacks `influxdb3 create backup` | Core uses the manual object-storage procedure | Check edition; follow Core `snapshots/dbs/wal/catalog/checkpoint` order |
| Enterprise backup CLI returns 404 | Cluster still on Parquet engine or storage engine not upgraded | Check `--upgrade-pacha-tree`/engine state; use manual procedure if unupgraded |
| Enterprise backup returns 503 | Invoked on a query-only node or node without compactor service | Run command against a compactor node with an admin identity |
| Object store returns AccessDenied | IAM role lacks bucket/object actions or KMS key permission | Check bucket policy, prefix, role trust, and KMS key policy |
| Node reports stale catalog/split-brain on MinIO | Object store fails read-after-write/list-after-write/conditional PUT | Verify backend consistency semantics; use a supported backend |
| Core restore starts but misses recent data | Snapshot/WAL in backup did not cover latest writes | Check snapshot watermark and WAL timestamps; assess actual RPO |
| Core restore fails to read Parquet | Omitted `snapshots/dbs` or wrong node prefix/order | Compare backup layout with official node ID and restore order |
| Enterprise restore completes with unexpected state | Restore is a point-in-time rollback, not an additive merge | Check watermark and backup time; confirm post-backup writes rolled back |
| InfluxDB 2 restore says bucket already exists | CLI cannot restore directly into an existing bucket | Use `--new-bucket` or approved target bucket deletion workflow |
| Operator token stops working after v2.9+ full restore | Backup holds hashed tokens, not plaintext operator token | Supply `--operator-token` via influx CLI 2.8+ and pre-upgrade saved secret |
| InfluxDB 1 restore version error | Source/target exceed compatible version range | Use a supported target version; verify portable/legacy format |
| Filesystem full due to WAL | Insufficient capacity/retention/IOPS | Expand volume or follow runbook; never delete WAL manually |
| Incomplete object store backup | Copied while data mutated or copied out of order | Run during maintenance window/storage snapshot; check manifest and object list |
| Restore loses file read permissions | Ownership/permissions mismatch container/systemd service account | Fix owner/group/mode to service identity; never make world-readable |

## 15. Object Storage, Disk, and Backup Protection Checklist

- [ ] Documented edition, version, storage engine, cluster ID, node ID, and object-store type per environment.
- [ ] Using an object store satisfying InfluxDB 3's consistency semantics; never swap backends solely for S3 API compatibility.
- [ ] Disabled public access; restricted buckets/containers to private networks where possible.
- [ ] Using IAM roles/workload identities and least privilege per bucket/prefix; avoiding long-lived access keys.
- [ ] Separated primary bucket and backup bucket with distinct accounts/projects and credentials.
- [ ] Enabled server-side encryption or customer-managed keys per policy; protected keys and retained key versions across backup retention.
- [ ] Enabled TLS for client/server and object-store connections; never disabled certificate verification in production.
- [ ] Encrypted volumes containing TSM, WAL, meta, local object stores, and backup staging areas.
- [ ] Running the database under an unprivileged service account; restricted read permissions on data directories and secret files.
- [ ] Never manually deleting WAL or Parquet files via filesystem/object-store operations.
- [ ] Chosen the right backup tool for the generation: `influxd backup`, `influx backup`, Core manual procedure, or Enterprise upgraded-engine CLI.
- [ ] Documented RPO/RTO, retention, full/incremental schedules, and parent backup retention rules.
- [ ] Protected backups with encryption, appropriate versioning/immutability, and deletion auditing.
- [ ] Verified backup status, manifests, object counts, and checksums where available.
- [ ] Periodically drilled restores in an isolated environment; measured RTO and verified RPO.
- [ ] Protected operator tokens, TLS private keys, KMS policies, licenses, and configs required for restore.
- [ ] Maintained runbooks with versions, node/cluster IDs, backup/restore ordering, and approvers.

### Official References

1. [InfluxDB 1 OSS — Configure InfluxDB](https://docs.influxdata.com/influxdb/v1/administration/config/): metastore, data directory, and WAL directory.
2. [InfluxDB 1 OSS — File system layout](https://docs.influxdata.com/influxdb/v1/concepts/file-system-layout/): TSM, WAL, and metastore on the filesystem.
3. [InfluxDB 3 Core — Install InfluxDB 3 Core](https://docs.influxdata.com/influxdb3/core/install/): Parquet and object-store backends.
4. [InfluxDB 3 Core — Object store requirements](https://docs.influxdata.com/influxdb3/core/object-storage/): consistency and conditional PUT.
5. [InfluxDB 3 Enterprise — Back up and restore data](https://docs.influxdata.com/influxdb3/enterprise/admin/backup-restore/): upgraded engine, CLI backup/restore, and manual Parquet-engine procedure.
6. [InfluxDB 3 Core — Use Amazon S3 for object storage](https://docs.influxdata.com/influxdb3/core/object-storage/s3/): IAM policies and S3 configuration.
7. [InfluxDB 3 Core — Configuration options](https://docs.influxdata.com/influxdb3/core/reference/config-options/): object-store TLS options.
8. [InfluxDB 3 Core — Back up and restore data](https://docs.influxdata.com/influxdb3/core/admin/backup-restore/): manual backup/restore order and recovery expectations.
9. [InfluxDB 1 OSS — Manage InfluxDB security](https://docs.influxdata.com/influxdb/v1/administration/security/): HTTPS, host hardening, and disk encryption.
10. [InfluxDB 3 Core — Security](https://docs.influxdata.com/influxdb3/core/admin/security/): systemd sandbox, service account, umask, and filesystem layout.
11. [InfluxDB 3 Core — Configuration options](https://docs.influxdata.com/influxdb3/core/reference/config-options/): TLS certificate/key and minimum TLS version.
12. [InfluxDB OSS v2 — Enable TLS encryption](https://docs.influxdata.com/influxdb/v2/admin/security/enable-tls/): HTTPS/TLS for InfluxDB 2.x and clients.
13. [InfluxDB 1 OSS — Back up and restore data](https://docs.influxdata.com/influxdb/v1/administration/backup_and_restore/): portable/legacy backup, version compatibility, and restore.
14. [InfluxDB OSS v2 — Back up data](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/backup/): `influx backup` and token hashing starting in 2.9.0.
15. [InfluxDB OSS v2 — Restore data](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/restore/): `influx restore`, `--full`, and bucket conflicts.
16. [InfluxDB 3 Core — Release notes](https://docs.influxdata.com/influxdb3/core/release-notes/): v3.12.3 changes related to backups and compactor.
17. [InfluxDB 3 Core — Upgrade](https://docs.influxdata.com/influxdb3/core/admin/upgrade/): catalog migration and pre-upgrade backup.

**Takeaway:** Storage protection requires combining IAM least privilege, encryption on object stores/volumes, TLS, filesystem permissions, and independent backups. Choose the exact procedure for your generation/edition/storage engine; a backup is valuable only when restore has been drilled and meets committed RPO/RTO targets.
