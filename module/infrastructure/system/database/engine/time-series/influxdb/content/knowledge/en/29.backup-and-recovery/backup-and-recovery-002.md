# Distinguishing Data, Metadata, Configuration, and Credentials Backups

> **Chapter:** Backup and Recovery. **Scope:** identifying the four asset layers to protect when operating InfluxDB: time-series data, metadata/catalog, deployment configuration, and credentials. This lesson explains what is typically included in backups across InfluxDB 1.x, 2.x, and 3.x, which components must be managed separately, and how to plan and validate recoverability.

A backup may contain terabytes of points and still be insufficient to rebuild the service. Without database/bucket metadata, object storage configuration, TLS certificates, or administrative tokens, the data may be intact while applications cannot connect or proper access permissions cannot be restored.

Conversely, backing up only configuration files and tokens cannot replace time-series data. Therefore, before designing a backup schedule, clearly identify the four asset layers:

1. **Data:** points and storage files containing measurement values, events, and timestamps.
2. **Metadata:** logical structures enabling InfluxDB to interpret data, such as databases, retention policies, buckets, organizations, tables/catalog, shards, or user information depending on version.
3. **Configuration:** how the node/cluster is deployed and operated, including config files, startup flags, environment variables, service/container manifests, and network and storage settings.
4. **Credentials and secrets:** tokens, passwords, TLS keys, encryption keys, object storage credentials, IAM/service-account credentials, and secrets for dependent systems.

These four layers may reside in different backup locations. Never assume a single InfluxDB backup command automatically captures all four layers.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish data, metadata, configuration, and credentials.
2. Identify which components are captured by the backup tools of each InfluxDB version.
3. Recognize the metadata required to interpret and access data after restore.
4. Inventory configurations and secrets residing outside data backups.
5. Distinguish backups across InfluxDB OSS, Enterprise, and Cloud/managed services.
6. Understand backup/restore limitations specific to TSM 1.x/2.x and InfluxDB 3.
7. Design backup manifests, protection schedules, and access controls.
8. Define RPO/RTO for each asset layer.
9. Perform restore drills and verify data, metadata, configuration, and credentials.
10. Prevent backups from exposing secrets or becoming undecryptable when recovery is needed.

## 2. The Four Asset Layers to Protect

### 2.1 Data — Time-Series Data

Data is the content applications collect and query: measurements/tables, tag sets, field values, timestamps, and events. Depending on the engine, data may reside in shard/TSM files, WAL, snapshots, Parquet files, or object storage.

Example telemetry line:

```text
environment,site=hcm,device_id=ahu-17 temperature_c=27.4,humidity_pct=63.2 1796083200000000000
```

In this example, the measurement is `environment`, tags are `site` and `device_id`, fields are temperature/humidity values, and the timestamp marks the measurement instant. Data backups must preserve these exact values and timestamps so post-restore queries yield identical results.

Data is typically the largest portion of a backup. However, keeping raw data files alone without metadata can prevent the database from recognizing the corresponding shards, tables, or snapshots.

### 2.2 Metadata — Structure and Catalog

Metadata describes how data is organized and governed. Depending on version, it may include:

- InfluxDB 1.x: databases, retention policies, shard groups, shard metadata, and related administrative metadata.
- InfluxDB 2.x: organizations, buckets, retention durations, bucket IDs, users, tokens, dashboards, and key-value resources depending on backup scope.
- InfluxDB 3.x: catalog checkpoints/logs, database/table definitions, and internal metadata required to interpret WAL, snapshots, and Parquet files; Enterprise also includes cluster metadata and product configuration/license files.

Metadata is not synonymous with data. For instance, a bucket named `telemetry-prod` may exist in metadata, yet if shard/Parquet data is lost, the bucket remains empty. Conversely, a set of data files without a compatible catalog may not be recognized by the engine as a valid state.

### 2.3 Configuration — How the Service Is Deployed

Configuration defines how the InfluxDB process runs and integrates with infrastructure:

- Configuration files such as `influxdb.conf` or product-specific TOML configs.
- Command-line flags and environment variables.
- systemd units, drop-in overrides, Docker Compose, Kubernetes Deployments/StatefulSets, and volume mounts.
- Data directory paths, node ID, cluster ID, and object-store backend.
- TLS listeners, bind addresses, ports, proxies, load balancers, firewalls, and DNS.
- Retention, resource limits, query settings, logging, monitoring, and backup schedules.
- Configurations for Telegraf, Grafana, Kapacitor, or data writer/reader applications.

Configuration generally resides outside data backups. Some Enterprise 3 setups include cluster config files in object storage backups, yet deployment manifests, systemd/container orchestration, and external infrastructure configs still must be retained separately.

### 2.4 Credentials and Secrets

Credentials are secret materials allowing a person or service to authenticate. Examples:

- InfluxDB API tokens, operator/admin tokens, and tokens used by Telegraf/Grafana.
- Usernames/passwords for InfluxDB 1.x Enterprise or integrated accounts.
- Private keys and certificates for TLS/mTLS.
- AWS access keys, session tokens, Azure storage keys, Google service-account keys.
- KMS keys, encryption keys, or secrets used to decrypt backups.
- Passwords for backup repositories, object-store replication, or external vaults.

Credentials must be managed as secrets. Do not record plaintext tokens, passwords, or private keys in READMEs, backup manifests, tickets, or logs. Manifests should record only secret names, storage systems, version/rotation references, and owners.

## 3. Matrix: Which Backup Protects Which Layer?

| Asset Layer | Example Contents | Possibly Included in Database Backup? | Requires Separate Plan? |
|---|---|---|---|
| Data | Points, fields, timestamps, shards, WAL, Parquet | Yes, depending on engine and persistence state | Yes: verify RPO, scope, and integrity |
| Metadata | Database/bucket/catalog, retention, org, user/token metadata | Yes, depending on command and version | Yes: verify restore scope |
| Configuration | `influxdb.conf`, environment, systemd, containers, TLS listeners | Usually incomplete | Yes |
| Credentials | Tokens, passwords, private keys, cloud storage keys | Never assume included | Yes, via secret manager/vault |
| Dependent infrastructure | DNS, IAM policies, KMS, object-store lifecycle, firewalls | No | Yes |
| Tooling and versions | InfluxDB binary/image, CLI, Telegraf, plugins | No | Yes |

A backup command may include metadata while omitting server configurations. In other cases, metadata backups contain sensitive information. Always read the documentation for your exact product/version, inspect backup manifests, and run test restores to know the actual contents.

## 4. Relationship Between Data, Metadata, Configuration, and Credentials

The recovery workflow can be viewed as four dependencies:

```mermaid
flowchart TD
    A[Data: points, WAL, shards, Parquet] --> E[InfluxDB operational after restore]
    B[Metadata: database, bucket, catalog] --> E
    C[Configuration: node, storage, network, runtime] --> E
    D[Credentials: tokens, passwords, keys] --> E
    F[External dependencies: DNS, IAM, KMS, TLS CA] --> E
```

- Data provides the content to query.
- Metadata tells the engine which database/table/bucket the data belongs to.
- Configuration specifies storage locations, node identity, listeners, and runtime behavior.
- Credentials allow processes, operators, and clients to authenticate.
- External dependencies enable connecting to object storage, decrypting data, and validating TLS.

If any layer cannot be recovered, the service might start yet remain unusable for applications. For example, succeeding in data restore while losing Telegraf's token halts ingestion; restoring tokens without the CA certificate can cause clients to reject TLS connections.

## 5. Scoping Backups via Inventory

Before choosing tools, compile an inventory per instance/cluster:

| Category | Questions to Answer | Evidence to Keep |
|---|---|---|
| Data | Which databases/buckets/tables need protection? What are their sizes and retentions? | Namespace list, sizes, point counts |
| Metadata | Which databases/RPs, orgs/buckets, catalogs, users, and dashboards need recovery? | Export/listing or backup manifest |
| Configuration | Where are files, flags, environments, and deployment manifests located? | Config inventory, version control commit |
| Credentials | Which tokens/secrets are needed for startup, backup, and client reconnection? | Secret reference, owner, rotation record |
| Storage | Does data reside on local disk, S3, Azure, GCS, or another backend? | Endpoint, bucket/container, IAM reference |
| External services | Are there KMS, DNS, TLS CA, proxies, monitoring, or alerting? | Dependency map and recovery contacts |

Do not write secret values into the inventory. Record references—for example `vault://production/influxdb/operator-token`, the secret version, and the re-issuance procedure. Verify that on-call responders have vault access during disaster recovery.

## 6. InfluxDB 1.x: Separating Shard Data and Metadata

### 6.1 InfluxDB OSS 1.x

The `influxd backup` utility creates backups of time-series data and metadata. The portable format is generally the right choice from InfluxDB 1.5 onward; it produces these components:

| Component | Meaning |
|---|---|
| `.meta` file | InfluxDB metadata |
| `.sNN.tar.gz` files | Shard time-series data |
| `.manifest` file | Describes the collected components |

The legacy format is only for InfluxDB OSS 1.x. Portable format is compatible across InfluxDB 1.5–1.13 and InfluxDB Enterprise. Always verify source/target format and versions before restoring; do not use v2 backup commands on 1.x instances.

Example creating a portable backup:

```bash
influxd backup -portable /backup/influxdb-v1/2026-12-07
```

An important detail: the InfluxDB OSS 1.x backup utility skips WAL files and data still in the in-memory cache. If a low RPO is required, understand the write/flush behavior of your running version and verify that shard backups cover the required data threshold. Do not copy an active data directory directly and assume it is a consistent backup.

Time-based backups with `-start` or `-stop` do not slice individual points strictly by time either. InfluxDB selects shards containing data within the requested interval; entire shards are included in the backup. Upon restore, points outside the specified time range may appear.

Restoring a portable backup:

```bash
influxd restore -portable /backup/influxdb-v1/2026-12-07
```

Source and target must run the same version or differ only within documented minor-version limits. InfluxDB OSS 1.13 does not support incremental backups and does not restore directly into an existing database under normal online workflows. If an existing database must be preserved, restore into a temporary database and migrate data under a verified plan.

### 6.2 InfluxDB 1 Enterprise

InfluxDB 1 Enterprise has a cluster metastore and shard data. The backup utility creates copies of both at backup time:

- **Metastore:** cluster structure and administrative information.
- **Shard archives:** time-series data.
- **Manifest:** describes backup contents and creation time.

Enterprise documentation states that metastore backups (`.meta`) include usernames and passwords. Consequently, Enterprise metadata backups must be classified as sensitive data, encrypted at rest, and restricted in read access.

Enterprise supports these types:

| Backup Type | Contents |
|---|---|
| Full | Metastore and shard data |
| Incremental | Metastore and shard data changed since the previous backup |
| Metastore-only | Cluster metadata only |

Incremental is the default in some Enterprise workflows. Keep full, incremental, and metastore-only backups in separate directories to avoid confusing restore chains. Protect the metastore even when shard data is backed up more frequently, because losing the metastore can prevent restoring cluster governance.

### 6.3 What Still Needs Separate Backup in v1

Even though portable/Enterprise backups include metadata, you must still manage separately:

- `influxdb.conf` and environment variables.
- systemd services, init scripts, container definitions, and volume mounts.
- TLS certificates/private keys, CA chains, and listener settings.
- Firewalls, DNS, load balancers, RPC bind addresses, and network policies.
- Telegraf/Grafana/Kapacitor configs and client tokens/passwords.
- Binaries/packages, versions, plugins, and installation procedures.
- Backup encryption keys and backup repository access controls.

For Enterprise in particular, metastore backups may contain usernames/passwords; never share `.meta` files over support channels or treat them as ordinary data files.

## 7. InfluxDB 2.x: Data Backups and Key-Value Metadata

### 7.1 Backup Contents

InfluxDB OSS 2.x uses `influx backup` to back up time-series data and metadata into a set of files in a destination directory. The command requires a backup path and a root authorization token for authentication.

Example:

```bash
influx backup /backup/influxdb-v2/2026-12-07 -t "$INFLUX_OPERATOR_TOKEN"
```

Do not put tokens directly into shell history or logs. Retrieve tokens from a secret manager or protected environment variables; ensure pipeline output does not print secret values.

The `influx restore` command can restore a specific bucket or use `--full` to replace all time-series data and InfluxDB key-value data such as tokens, users, and dashboards. This is a critical distinction between selective restore and full restore.

### 7.2 Selective Restore and Full Restore

Example restoring a single bucket under a new name:

```bash
influx restore \
  --bucket telemetry \
  --new-bucket telemetry-recovered \
  /backup/influxdb-v2/2026-12-07
```

The CLI cannot restore directly into an existing bucket. If you want to keep the bucket name, plan how to handle the target bucket per version guidelines, including deleting the old bucket if choosing replacement. This is a data-impacting operation; verify the organization, bucket ID, and backup before proceeding.

Full restore:

```bash
influx restore --full /backup/influxdb-v2/2026-12-07
```

`--full` replaces all data and key-value resources on the server. Do not run it on production merely to test a single bucket. Use a dedicated recovery instance or a controlled change plan.

### 7.3 Token Hashing Since InfluxDB OSS 2.9

Starting in InfluxDB OSS 2.9.0, token hashing is enabled by default. Tokens are stored as hashes; backups created from 2.9+ instances by default do not contain a retrievable plaintext operator token. When restoring this type of full backup, the CLI requires a separate operator token via `--operator-token` and a supported CLI version (2.8.0+). Save the recovery token before first startup when upgrading to 2.9.0; hashed tokens cannot be recovered in plaintext by reading database or backup files.

Example:

```bash
influx restore --full --operator-token "$INFLUX_RESTORE_OPERATOR_TOKEN" /backup/influxdb-v2/2026-12-07
```

The token used for recovery is a distinct secret. Metadata backups may retain token/user objects, but that does not mean old plaintext tokens are restored for clients to continue using. Prepare a token re-issuance/rotation workflow to update Telegraf, Grafana, applications, and automation after restore.

### 7.4 CLI Config Is Not a Server Backup

The Influx CLI can store hosts, organizations, and tokens in the operator's local config. This is client configuration, not a substitute for server backups. Manage separately:

- CLI config path and version.
- Default host/organization.
- Token references or how tokens are fetched from a vault.
- TLS CA/certificates required to connect.
- Permissions of the account used for backup/restore.

InfluxDB Cloud TSM cannot be backed up with the OSS v2 `influx backup` command. For managed services, use provider-supported export/backup mechanisms and review service retention/restore terms.

## 8. InfluxDB 3 Core: Manual Backups in Object Storage

### 8.1 Why Does Core Require a Dedicated Procedure?

InfluxDB 3 Core stores data and metadata in object storage. Core currently does not provide built-in backup/restore commands like some other products' CLIs; object-store state must be copied in the documented order to maintain consistency.

Supported backends include local filesystem, AWS S3 and S3-compatible storage such as MinIO, Azure Blob Storage, and Google Cloud Storage. This procedure does not apply to memory-based object stores because in-memory data is not durable storage that can be copied like object files.

### 8.2 Components in Node State

| Relative Path | Role |
|---|---|
| `<node_id>/_catalog_checkpoint` | Catalog state checkpoint |
| `<node_id>/catalog/` | Catalog log recording metadata changes |
| `<node_id>/wal/` | Write-ahead log containing written data |
| `<node_id>/snapshots/` | Snapshots describing persisted Parquet files |
| `<node_id>/dbs/<db>/<table>/<date>/` | Parquet files organized by database, table, and date |
| `<node_id>/table-snapshots/` | Table snapshots regenerable on restart; marked optional for backup in documentation |

These components are interconnected. Copying only the `dbs/` directory does not form a complete backup because the catalog, snapshots, and WAL also participate in defining a recoverable state.

### 8.3 Backup and Restore Order

Recommended backup copy order:

1. `snapshots/`
2. `dbs/`
3. `wal/`
4. `catalog/`
5. `_catalog_checkpoint`

During restore, the order is reversed:

1. `_catalog_checkpoint`
2. `catalog/`
3. `wal/`
4. `dbs/`
5. `snapshots/`

Perform this during downtime or low load if possible. If the object store continues changing during the copy, copied files may represent different points in time. Do not alter the order or copy only folders that appear to hold the most data.

### 8.4 Recovery Point and Limitations

Successful recovery to a consistent point aligns with the newest snapshot present in the backup. Data written after the snapshot may not appear if the corresponding WAL was deleted after the backup took its copy. Parquet files without a snapshot reference are ignored.

Restore overwrites existing state; the manual procedure requires stopping InfluxDB, restoring the exact node state, and ensuring proper owner/permissions before starting. Execute only against a confirmed target data directory and always verify backups before running an operation that can overwrite data.

### 8.5 Object-Store Versioning Does Not Replace Backups

Provider versioning or soft delete can help recover accidentally deleted/overwritten objects within a short window. However, it does not replace periodic backups to a separate bucket/account:

- A failure or compromise of the primary object store can affect both data and versions.
- Bad data written to the primary store can propagate to replicas.
- Compaction creates additional Parquet files and increases versioning costs.
- Bulk recovery by selecting individual object versions can be impractical.

Use versioning as an additional short-term safeguard; maintain independent backups with manifests and restore drills.

## 9. InfluxDB 3 Enterprise: Identify the Storage Engine Before Backing Up

### 9.1 Enterprise on the Upgraded Storage Engine

InfluxDB 3 Enterprise includes a built-in backup/restore CLI when the cluster uses the upgraded storage engine (Pacha tree). This is the default for new clusters or older clusters that have run the storage engine upgrade step. Clusters using the legacy Parquet engine—for example, clusters initialized on 3.10 or earlier that have not upgraded—still use the manual object-storage copy procedure.

Therefore, before running backup commands, verify the cluster's engine. Backup endpoints only function when the backup engine is present on a node performing compaction. Query-only or ingest-only nodes are not valid locations to run backups. Commands require an admin token or admin user.

### 9.2 Full and Incremental Backups

Example creating a full backup:

```bash
influxdb3 create backup --name base
influxdb3 status backup --name base
```

Backups run asynchronously. The create backup command may return as soon as the job starts; wait for the `completed` status before using that backup as a parent for a subsequent incremental backup.

Example incremental chain:

```bash
influxdb3 create backup --name inc-1 --incremental --parent base
influxdb3 status backup --name inc-1
influxdb3 create backup --name inc-2 --incremental --parent inc-1
influxdb3 status backup --name inc-2
```

Restoring from the final incremental follows the parent chain back to the base full backup; you do not need to manually restore each link. However, deleting an incremental backup that has children can delete all backups depending on it. Protect the backup chain as an interrelated set; never delete a file or backup name without checking dependencies.

### 9.3 What Enterprise Backups Contain

Enterprise object storage layout contains both cluster files and node files:

| Scope | Components |
|---|---|
| Cluster | Catalog checkpoint/log, Enterprise config, commercial/trial license file if present |
| Node | WAL, snapshots, Parquet data files, table snapshots |
| Compactor node | Compaction summary/detail and generation/Parquet files |

Backups capture data persisted to object storage. Writes still sitting solely in memory buffers and not flushed to the WAL are not included. To reduce the unpersisted data window prior to backup, documentation recommends keeping the default write behavior `no_sync=false`, meaning writes are acknowledged only after WAL persistence completes.

### 9.4 Restore Is a Point-in-Time Rollback

Example starting a restore:

```bash
influxdb3 create restore --backup base
influxdb3 status restore
```

Restore runs asynchronously, and only one restore may run cluster-wide at a time. Restore is a point-in-time rollback to the backup, not an additive merge into the current state. The catalog is restored and the WAL is truncated to the backup's watermark so node restarts do not replay rolled-back writes.

Because restore alters cluster state, record the backup name, restore ID/status, start/end timestamps, and responsible operator. Thoroughly verify the target cluster and backup chain before starting.

### 9.5 What Still Needs to Be Kept Separately

Even though Enterprise object storage backups may contain Enterprise config and license files, manage separately:

- Deployment manifests, service managers, container orchestration, and volume/network definitions.
- Object-store accounts, IAM policies, credentials, endpoints, and regions.
- Admin tokens or admin identities used to run backup/restore.
- TLS certificates, private keys, CA bundles, and client secrets.
- KMS/encryption keys, monitoring, DNS, load balancers, and backup destination access.
- Version/build, storage-engine upgrade state, and node/cluster identity.

Do not assume cluster config files or license files replace these secrets and infrastructure resources.

## 10. Configuration and Credentials Must Be Managed Separately

### 10.1 Controlled Configuration Backups

Configuration should be version-controlled so you know which change produced a given service state. Store:

- Server configuration files stripped of secrets or with secret values replaced by references.
- systemd units and drop-ins, Docker Compose files, Kubernetes manifests.
- Command-line flags, environment variable names, and non-sensitive values.
- Data directory, node ID, cluster ID, object-store type, and endpoint.
- TLS listeners, ports, bind addresses, proxies, and network rules.
- Retention, resource limits, logging, monitoring, and backup schedules.
- InfluxDB, CLI, Telegraf, and plugin versions, plus container image digests.

Never commit plaintext tokens/passwords/private keys to Git. Use secret references or secret injection at deploy time. A saved config lacking secret references or a retrieval procedure is insufficient to start the system.

### 10.2 Configuration Notes for InfluxDB 3 Core

InfluxDB 3 Core accepts configuration via command-line options or environment variables; CLI flags take precedence over environment variables. For DEB/RPM installations, the TOML file typically resides at `/etc/influxdb3/influxdb3-core.conf`; the systemd launcher reads this file and converts each option into an `INFLUXDB3_*` environment variable before running `influxdb3 serve`. `influxdb3 serve` itself does not currently read TOML directly via that mechanism.

When backing up configurations, save the TOML file, systemd launcher/overrides, environment names, and actual flags. If you copy only the TOML file while the target deployment does not use the corresponding systemd launcher, settings may not be applied. Document the exact version and service startup method.

### 10.3 Credentials Are Not Ordinary Configuration

Separate secret values from configuration. Examples:

| Secret | Purpose | Where Managed |
|---|---|---|
| Operator/admin token | Backup, restore, administration | Secret manager |
| Telegraf write token | Metrics ingestion | Secret manager / agent secret store |
| Grafana read token | Dashboard queries | Secret manager |
| TLS private key | Server/client authentication | PKI / secret manager |
| Object-store access key | S3/Azure/GCS read/write | IAM role or secret manager |
| KMS key reference/material | Backup decryption | KMS / escrow per policy |
| Backup repository credential | Backup repo read/write | Secret manager |

Prefer IAM roles, workload identities, or short-lived credentials over long-lived access keys when supported by the platform. Assign separate permissions for backup writers, restore operators, and backup readers. Backup permissions can allow reading all data and metadata, so treat them as sensitive privileges.

### 10.4 Post-Restore Token Plan

After restore, do not assume every client token remains valid. Verify:

1. Which tokens or users were recovered according to the backup type.
2. Which plaintext tokens must be reissued because only hashes were stored.
3. Which tokens have expired, been revoked, or been rotated.
4. Which clients require new secrets: Telegraf, Grafana, applications, scheduled jobs.
5. Audit logs and least-privilege permissions after re-issuance.

If an old token cannot be recovered, issue a new token with equivalent least-privilege permissions and update clients in a controlled sequence.

## 11. Backup Manifest: Recording What Was Protected

Every backup set should have an accompanying manifest independent of the backed-up data. The manifest tells incident responders which system the backup belongs to, which layers are included, and which restore procedure to use.

### 11.1 Recommended Manifest Fields

| Field | Example or Meaning |
|---|---|
| `backup_id` | Unique name and UTC timestamp |
| `product/edition/version` | InfluxDB OSS 2.9.1 or InfluxDB 3 Core build |
| `storage_engine` | TSM, Parquet, upgraded engine |
| `source_cluster/node` | Cluster ID, node ID, environment |
| `backup_type` | Full, incremental, metadata-only, object-store copy |
| `data_scope` | Database/bucket/table, shard/time range |
| `metadata_scope` | Catalog, org, bucket, users/tokens metadata |
| `config_reference` | Git commit or artifact version |
| `credential_reference` | Secret/vault reference name; no plaintext |
| `object_store` | Backend, account/bucket reference, region |
| `consistency_point` | Snapshot/checkpoint/WAL watermark or backup timestamp |
| `encryption` | Algorithm/key reference and key version |
| `checksum` | SHA-256 or provider checksum |
| `restore_compatibility` | Verified target versions/editions |
| `status` | Started, completed, failed, and completion time |
| `owner` | Responsible team or individual |
| `restore_test` | Latest test date, result, and recovery duration |

### 11.2 Example Secret-Free Manifest

```yaml
backup:
  id: influx-prod-2026-12-07T010000Z
  product: influxdb-oss
  edition: v2
  version: 2.9.1
  backup_type: full
  completed_at: "2026-12-07T01:18:42Z"

scope:
  data: all-buckets
  metadata: full-key-value
  config_reference: git://ops/influxdb-config@a31c9d2
  credential_reference:
    operator_token: vault://prod/influxdb/operator
    telegraf_token: vault://prod/telegraf/influx-write

security:
  encryption: provider-managed-kms
  key_reference: kms://backup-prod/influxdb
  checksum_file: SHA256SUMS

recovery:
  rpo_target: 1h
  rto_target: 2h
  restore_test: "2026-11-30"
```

Manifests contain only references and operational metadata. Never write real tokens, passwords, private keys, or secret file contents into manifests or backup logs.

### 11.3 Verifying Backup Completion

A job returning a started status does not mean the backup has completed. For asynchronous jobs, poll status until `completed`; record `failed` and preserve error logs if unsuccessful. Verify file count, total size, checksums, and readability from the backup destination. Never create an incremental child based on a full/incremental backup that is still `in_progress`.

## 12. Setting RPO/RTO per Asset Layer

### 12.1 Distinguishing RPO and RTO

- **RPO (Recovery Point Objective):** the maximum tolerable loss of data or state, measured backward from the incident time to the latest recoverable recovery point.
- **RTO (Recovery Time Objective):** the maximum time to bring the service back to its committed operational level.

RPO is not the backup job start time. For InfluxDB 3 Enterprise, backups contain only data persisted to object storage; for InfluxDB 3 Core, the recovery point depends on snapshot/WAL state. For InfluxDB OSS 1.x, the backup utility skips the WAL and memory cache. Consequently, measure the gap between acknowledged data, persisted data, and the state actually captured in the backup.

### 12.2 Example Targets by Layer

| Layer | Illustrative RPO | Illustrative RTO | Verification Method |
|---|---:|---:|---|
| Telemetry data | 15 minutes | 2 hours | Query newest timestamp and windowed counts |
| Metadata/catalog | 1 hour | 1 hour | Compare databases/buckets/tables, retention, and catalog |
| Configuration | After each change | 30–60 minutes | Redeploy from artifact/version control |
| Credentials | Per rotation event | 30 minutes | Fetch exact secret version and authenticate clients |
| External dependencies | Per change | Per dependency | Verify IAM, KMS, DNS, TLS, and object-store connectivity |

These numbers are illustrative. Production systems must define RPO/RTO based on data loss consequences, ingest cadence, dashboard/alert requirements, and credential re-issuance time.

### 12.3 Protection Schedules Differ Across Layers

- Large, continuously changing data: periodic full backups combined with incremental or object-store copies as supported by the engine.
- Metadata/catalog: backed up at the same recovery point as data; supplement with metadata-only backups when supported by the product and upon structural changes.
- Configuration: saved after every approved change, with version history and deployment checks.
- Credentials: stored in a secret manager with versioning/rotation and an emergency access mechanism.
- KMS/encryption keys: maintain decryption capability throughout the backup retention period; losing the key can render backup files useless.

Never treat a retention policy as a backup. Retention deletes data by design; it provides no recovery copy when accidental deletion or storage corruption occurs. Replication also does not replace independent backups because bad data or delete commands can propagate to replicas.

## 13. Protecting Backups and Secrets

### 13.1 Encryption and Separation of Duties

Protect backups in both states:

- **In transit:** TLS or encrypted transport channels when copying to the backup destination.
- **At rest:** filesystem/object storage or backup archive encryption using an appropriate KMS/key.
- **Access control:** only the backup service and restore operators hold necessary permissions.
- **Isolation:** backup destination in a separate account/project/bucket from production whenever possible.
- **Immutability:** use object lock/retention lock or separated delete permissions when ransomware protection is required.

Never use the same admin token for data-writing applications, data-reading dashboards, and the backup system. Separate identities and privileges so one compromised credential does not expose every asset layer.

### 13.2 Protecting Keys That Can Decrypt Backups

If backups are encrypted with KMS or customer-managed keys, protect both the keys and the policies allowing restore. Keeping the key in the same single storage account as the backup creates a risk of losing both in one incident.

Disaster recovery procedures must specify:

- The key ID/alias and version to use.
- The KMS region/account or HSM location.
- Who has authority to grant decryption permissions in an emergency.
- How to restore IAM policies/service identities.
- Testing decryption from the recovery environment.

Never store plaintext encryption keys alongside backup files. Maintain references, versions, and a secure access procedure.

### 13.3 Classifying Backups by Sensitivity

| Component | Typical Sensitivity | Reason |
|---|---|---|
| Shard/Parquet data | High | May contain telemetry, events, and business data |
| Catalog/metadata | Medium to high | Exposes system structure, namespaces, permissions |
| Enterprise v1 metastore | Very high | Documentation confirms it contains usernames/passwords |
| InfluxDB 2.x full backup | High | May contain key-value resources such as users/tokens/dashboards |
| Config files | Medium to very high | May inadvertently contain endpoints and secrets |
| Tokens/private keys/KMS keys | Very high | Allow authentication, access, or decryption |

Apply retention, auditing, and access logging according to the highest sensitivity level in the backup set. A backup containing both data and metadata must not be permissioned like an ordinary log file.

## 14. Restore Drill: Proving All Four Layers Recover

### 14.1 Why Test Restores?

A backup job reporting success only proves the tool created artifacts according to its logic. It does not prove that:

- Files are uncorrupted and readable/decryptable.
- The backup contains all required data, metadata, and the needed recovery point.
- Target configuration is compatible with the backup's version/edition.
- Credentials remain valid and have access permissions.
- Clients can connect and query/ingest after recovery.

Restore drills must run periodically in an isolated environment or controlled target. Never use production as a testbed for full restores.

### 14.2 Testing Procedure

1. Select a backup set marked `completed` and verify its manifest/checksums.
2. Prepare a recovery host or cluster, storage, and network matching requirements.
3. Obtain the exact compatible InfluxDB product, edition, version/build, and CLI.
4. Restore configuration, node/cluster identity, and object-store access per version instructions.
5. Retrieve credentials from the secret manager; verify the operator/admin identity has permission to perform the restore.
6. Restore data and metadata using the correct tool, order, and backup type.
7. Wait for asynchronous jobs to complete if the product uses async backup/restore.
8. Start or inspect the cluster per product procedure.
9. Verify databases/buckets/tables, retention, organizations, users, and catalog.
10. Query representative time windows; verify point counts, newest timestamp, min/max, and sample aggregates.
11. Verify Telegraf/Grafana/applications connect using issued or rotated tokens.
12. Run a controlled test write, query it back, and check auditing/monitoring.
13. Measure total completion time to validate RTO; record the recovery point to validate RPO.
14. Document errors, inventory gaps, and corrective actions before the next test.

### 14.3 Post-Restore Verification Matrix

| Check | PASS Evidence |
|---|---|
| Data | Counts by database/bucket/table and time window match expectations |
| Timestamp | Min/max timestamps and precision are accurate |
| Query | Sample queries return expected results with no missing fields |
| Metadata | Databases/RPs, orgs/buckets, catalog, and retention exist |
| Configuration | Node starts with correct storage, network, TLS, and resource settings |
| Credentials | Admin/backup identities work; client tokens have least privilege |
| External dependencies | KMS decrypts; object store, DNS, and TLS connect |
| Application | Telegraf ingest and Grafana/API queries work |
| Monitoring | Health, logs, alerts, and backup schedules resume |

Do not merely check that the server process is running. An instance may return health OK while a bucket was not restored, a token expired, or Telegraf is still writing to the old endpoint.

### 14.4 Restore Is Not Migration

Backup/restore primarily recovers within the version/product boundaries supported by the documentation. Moving between major versions, between TSM and InfluxDB 3, or between OSS and Cloud/Enterprise may require separate migration/export/import workflows.

Never upgrade versions in the middle of a restore drill and conclude the original backup is incompatible. First restore onto the exact compatible product/version and verify data; then execute migration as a separate test.

## 15. Operational Workflow from Backup to Recovery

### 15.1 Before Backup

- Identify exact product, edition, version, and storage engine.
- Select data and metadata scope to protect.
- Confirm write/flush/persistence state according to the engine.
- Check backup destination, quota, object-store permissions, and encryption keys.
- Verify operator/admin identity and backup job permissions.
- Record manifest, start time, consistency point, and backup type.
- Ensure configs/secret references are updated after the latest change.

### 15.2 After Backup

- Wait for job completion; for Enterprise 3, verify status `completed`.
- Verify file count, size, manifest, and checksums.
- Copy backup to an independent location per retention policy.
- Record the backup chain if using incrementals.
- Verify read/decrypt permissions from the recovery account.
- Do not delete a parent backup while incremental children depend on it.
- Update latest restore test date and measured RPO/RTO.

### 15.3 During Disaster Recovery

1. Restore infrastructure and required secret/KMS access permissions.
2. Stand up the exact compatible product/version and storage engine.
3. Restore configuration and connect storage/networking.
4. Restore metadata/data in the order required by product documentation.
5. Verify catalog, namespaces, data, and timestamps.
6. Issue or rotate credentials for operators and clients.
7. Reconnect Telegraf, Grafana, applications, and automation.
8. Verify monitoring, alerting, backup schedules, and auditing.
9. Record recovery point, recovery duration, missing data, and root causes.

Exact ordering varies by engine. For example, InfluxDB 3 Core requires copying catalog checkpoint/log, WAL, Parquet, and snapshots in a specific order; InfluxDB 2.x can restore time-series data separately or full key-value metadata; InfluxDB 1.x uses metadata/shard backups. Always follow the documentation of the target product/version.

## 16. Checklist for Distinguishing the Four Layers

- [ ] Identified the exact InfluxDB product, edition, version, and storage engine.
- [ ] Listed databases, buckets, tables, measurements, and retentions to protect.
- [ ] Identified whether data resides in shards/TSM, WAL, snapshots, Parquet, or object storage.
- [ ] Identified required metadata: databases/RPs, orgs/buckets, catalog, and user resources.
- [ ] Checked which metadata the backup utility includes.
- [ ] Checked whether the backup skips the WAL or memory cache.
- [ ] Specified backup type: full, incremental, metadata-only, or manual object copy.
- [ ] Saved config files, CLI flags, environment names, and service manifests.
- [ ] Saved node ID, cluster ID, data directory, and object-store settings.
- [ ] Stored TLS certificates, CA chains, and private keys in an appropriate secrets store.
- [ ] Inventoried API tokens, operator/admin tokens, and client tokens.
- [ ] Recorded secret references, owners, and rotation processes instead of plaintext secrets.
- [ ] Checked InfluxDB 2.9+ token hashing and stored the recovery operator token separately.
- [ ] Checked that InfluxDB 1 Enterprise metastore backups contain usernames/passwords.
- [ ] Checked InfluxDB 3 Core object-store copy order and restore order.
- [ ] Checked InfluxDB 3 Enterprise storage engine and backup-capable node roles.
- [ ] Defined separate RPO/RTO for data, metadata, config, and credentials.
- [ ] Encrypted backups in transit and at rest.
- [ ] Isolated backup destination permissions and failure domains from production.
- [ ] Prepared disaster recovery access procedures for KMS/encryption keys.
- [ ] Manifest records backup ID, scope, consistency point, checksums, and version.
- [ ] Backup job completed and artifacts are readable/decryptable.
- [ ] Restore drill verified data, metadata, config, credentials, and external dependencies.
- [ ] Verified Telegraf, Grafana, and application connections after restore.
- [ ] Documented RPO/RTO results and restore drill findings.

## 17. Conclusion

InfluxDB backups must protect four distinct asset layers: data containing points and timestamps; metadata describing databases, buckets, catalogs, and permissions; configuration defining how nodes/clusters connect to storage and networks; and credentials enabling authentication, object-store access, and backup decryption. A single backup command may capture data and metadata, yet it does not inherently include deployment files, secrets, TLS private keys, or dependent infrastructure.

Protection mechanisms vary by generation. InfluxDB 1.x OSS portable backups include metadata and shard archives while skipping WAL/cache; InfluxDB 1 Enterprise has a separate metastore, and documentation confirms it contains usernames/passwords. InfluxDB 2.x `--full` can restore key-value metadata such as users, tokens, and dashboards, but token hashing since 2.9 requires preserving the operator token separately. InfluxDB 3 Core requires manual ordered object-store state backups; InfluxDB 3 Enterprise uses built-in backup/restore only when the cluster has enabled the upgraded storage engine.

Maintain secret-free manifests, isolate backups from production, protect decryption keys, and run periodic restore tests. Only when data, metadata, configuration, credentials, and external dependencies can all be recovered within defined RPO/RTO does an organization have proof that its backups truly work.

### Official Reference Documentation

- [InfluxDB OSS 1.x — Back up and restore data](https://docs.influxdata.com/influxdb/v1/administration/backup_and_restore/).
- [InfluxDB Enterprise 1.x — Back up and restore](https://docs.influxdata.com/enterprise_influxdb/v1/administration/backup-and-restore/).
- [InfluxDB OSS 2.x — Back up data](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/backup/).
- [InfluxDB OSS 2.x — Restore data](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/restore/).
- [InfluxDB OSS 2.x — Restore CLI reference](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/restore/).
- [InfluxDB 3 Core — Back up and restore data](https://docs.influxdata.com/influxdb3/core/admin/backup-restore/).
- [InfluxDB 3 Core — Configuration options](https://docs.influxdata.com/influxdb3/core/reference/config-options/).
- [InfluxDB 3 Enterprise — Back up and restore data](https://docs.influxdata.com/influxdb3/enterprise/admin/backup-restore/).
- [InfluxDB 3 Enterprise — Backup and restore API](https://docs.influxdata.com/influxdb3/enterprise/api/backup-and-restore/).
