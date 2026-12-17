# Backup Scheduling, Encryption, Off-Site Storage, and Integrity Verification

> **Chapter:** Backup and Recovery  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Scope:** Building an automated backup pipeline, encryption in transit and at rest, independent off-site storage, retention management, checksum verification, and restorability validation. Examples distinguish InfluxDB 1.x, OSS 2.x, 3 Core, and 3 Enterprise by storage engine.

## 1. A Backup Is Only Valuable When It Can Be Restored

Backup is a multi-step pipeline. A job that successfully creates files does not prove the data left the host, was properly encrypted, remained unaltered during transfer, or can be restored.

A complete workflow requires evidence at each layer:

1. **Creating a consistent copy:** the version-appropriate tool or procedure captured complete data and metadata.
2. **Packaging and encryption:** sensitive data is protected before leaving the trust boundary.
3. **Off-site transfer:** the copy resides in a different failure domain from primary InfluxDB.
4. **Integrity verification:** sizes, file listings, checksums, and signatures are verified.
5. **Usability testing:** the backup can be decrypted, its layout read, and test-restored into an isolated environment.
6. **Monitoring and retention:** failed jobs, stale backups, broken chains, or expiring backups trigger alerts.

~~~mermaid
flowchart TD
    A["InfluxDB: consistent backup"] --> B["Restricted-access staging"]
    B --> C["Manifest + SHA-256"]
    C --> D["Package and encrypt"]
    D --> E["Transfer over TLS"]
    E --> F["Off-site repository / account / region"]
    F --> G["Immutable retention / versioning"]
    F --> H["Verify checksums and signature"]
    H --> I["Decrypt in recovery environment"]
    I --> J["Test restore and verify queries"]
    J --> K["RPO/RTO evidence and report"]
~~~

Do not equate these outcomes:
- **Backup command succeeded:** the command returned no error.
- **Offsite copy succeeded:** data was transferred to an independent repository.
- **Integrity verified:** checksums/signatures match.
- **Restore tested:** data was actually read and recovered successfully.

Only the final step proves the process can bring the service back into operation.

## 2. Defining Backup Schedules from RPO and System Load

The backup schedule must meet the workload's RPO. If target RPO is 15 minutes, running backups every 15 minutes leaves no safety margin for execution time, retries, or destination storage hiccups.

An illustrative schedule:

| Data Type | Target RPO | Reference Backup Schedule | Notes |
| --- | ---: | --- | --- |
| Irreplaceable production events | 5 minutes | Frequent backups per engine capability | Must measure completion time and write durability |
| Buffered sensor telemetry | 15 minutes | 5–10 minutes | Cross-check device replay capability |
| System metrics | 1 hour | 30 minutes | Partially regenerable, though history remains useful |
| Low-churn analytics data | 24 hours | Daily | Can combine periodic full with incremental if supported |

These are design examples, not fixed schedules for every cluster. Frequency must account for:
- Data size and hourly growth rate.
- p95 backup duration and upload duration.
- Compaction, snapshot, and ingest traffic windows.
- Storage, request, and egress costs.
- Concurrency limits on simultaneous backups.
- Remaining time before breaching RPO if one job fails.

Track the age of the verified recovery point, not merely when the last job ran:

~~~text
recovery_point_age = now - newest_verified_recovery_point
backup_job_duration = completed_at - started_at
offsite_copy_age = now - newest_verified_offsite_copy
integrity_check_age = now - newest_successful_integrity_check
restore_drill_age = now - newest_successful_restore_test
~~~

Alert when `recovery_point_age` approaches RPO, when off-site copies fall behind, or when restore tests become overdue.

## 3. Choosing Run Times and Avoiding Overlapping Jobs

Backups can contend for disk I/O, CPU, network, and object-store requests against ingest/queries. Choose low-load windows while observing actual workloads; never assume nighttime is always low load.

Scheduling rules:
- Run in UTC or state timezones explicitly to avoid drift across daylight saving changes.
- Use locks to prevent two jobs from backing up the same source or writing to the same staging directory concurrently.
- Configure timeouts, bounded retries, and backoff.
- If a prior job is still running, skip the new run or queue it per policy.
- Never delete staging/older backups until the new job is verified.
- Log start time, finish time, version, scope, exit code, and recovery point.
- Alert on consecutive failures, missed backups, or slow uploads.
- Never log tokens, passwords, private keys, or URLs containing credentials.

### 3.1. Linux: cron or systemd Timers

Cron fits simple tasks. Example running a script daily at 01:30 host local time:

~~~cron
30 1 * * * /usr/local/sbin/influxdb-backup.sh
~~~

Cron uses the system's configured timezone. When a UTC schedule is needed, set the timezone explicitly or use a systemd timer with timezone specification.

Example systemd service:

~~~ini
[Unit]
Description=Create and verify InfluxDB backup

[Service]
Type=oneshot
User=influx-backup
Group=influx-backup
ExecStart=/usr/local/sbin/influxdb-backup.sh
UMask=0077
NoNewPrivileges=true
PrivateTmp=true
~~~

Example timer running daily at 01:30 UTC:

~~~ini
[Unit]
Description=Daily InfluxDB backup schedule

[Timer]
OnCalendar=*-*-* 01:30:00 UTC
Persistent=true
RandomizedDelaySec=5m

[Install]
WantedBy=timers.target
~~~

`Persistent=true` lets the timer catch up on a missed run if the host was powered off. With cron, you must build missed-run detection yourself.

### 3.2. Windows: Task Scheduler

On Windows, Task Scheduler can run PowerShell or wrapper scripts on a schedule:

- Run under a dedicated service account with read access to the backup source and write access to the backup destination.
- Select **Run whether user is logged on or not** for background execution.
- Set schedule triggers and verify the machine's timezone.
- Enable **Do not start a new instance** while the task is already running.
- Set execution timeouts and failure actions.
- Store logs in a directory readable only by the backup service account and operations team.
- Never embed tokens in the Arguments field or committed script files; inject secrets via a secret manager or protected environment.

Example creating a daily task at 01:30:

~~~powershell
$action = New-ScheduledTaskAction -Execute "PowerShell.exe" -Argument "-NoProfile -File D:\BackupJobs\InfluxBackup.ps1"
$trigger = New-ScheduledTaskTrigger -Daily -At 1:30AM
$settings = New-ScheduledTaskSettingsSet -MultipleInstances IgnoreNew -StartWhenAvailable -ExecutionTimeLimit (New-TimeSpan -Hours 3)
Register-ScheduledTask -TaskName "InfluxDB-Backup" -Action $action -Trigger $trigger -Settings $settings -User "DOMAIN\svc-influx-backup"
~~~

Configure service account credentials per organizational Windows policy. Never use personal administrator accounts for recurring tasks.

## 4. Backup Procedures by InfluxDB Version

Never apply a single script across every generation. Identify version, edition, and storage engine before scheduling.

| Version | How to Create Backup | Checks Before Marking Successful |
| --- | --- | --- |
| InfluxDB 1.5–1.13 | `influxd backup -portable` | Metadata file, shard `.tar.gz`, manifest; compatible version |
| InfluxDB OSS 2.x | `influx backup <path> -t <root-token>` | Complete file set created; token supplied securely; OSS CLI does not back up InfluxDB Cloud |
| InfluxDB 3 Core | Copy object-store state in documented order | Complete `snapshots`, `dbs`, `wal`, `catalog`, `checkpoint` with preserved node structure |
| InfluxDB 3 Enterprise, upgraded storage engine | `influxdb3 create backup` | Backup status must be `completed`; run only on a node with compactor role |
| InfluxDB 3 Enterprise, legacy Parquet engine | Manual object-storage copy | Copy compactor files, node data, catalog/checkpoint, and license in exact order |

### 4.1. InfluxDB 1.x: Portable Backup and Manifest Files

For InfluxDB 1.5–1.13, portable format is generally recommended unless restoring to InfluxDB 1.4 or earlier is needed.

Example:

~~~bash
umask 077
BACKUP_DIR="/var/backups/influxdb/$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$BACKUP_DIR"

influxd backup -portable "$BACKUP_DIR"
~~~

Portable backups typically contain:
- `.meta` file containing metadata.
- Shard files formatted as `.sNN.tar.gz`.
- `.manifest` file describing the backup.

Shards are already gzip-compressed. Do not assume adding another gzip layer will meaningfully shrink size. Measure before choosing to re-compress the entire directory.

Post-backup:
- Check the exit code of `influxd backup`.
- Inspect the manifest and expected shard count.
- Verify no files have zero size.
- Generate an external SHA-256 manifest.
- Transfer the entire backup directory and layout to off-site storage.

Never rename or delete files inside a portable backup after the manifest is created. On restore, use the exact supported format and version; never use a 1.x portable backup as a direct migration format to 2.x/3.x.

### 4.2. InfluxDB OSS 2.x: Backup File Set

OSS 2.x uses `influx backup` to back up data and metadata:

~~~bash
umask 077
BACKUP_DIR="/var/backups/influxdb2/$(date -u +%Y%m%dT%H%M%SZ)"
mkdir -p "$BACKUP_DIR"

influx backup "$BACKUP_DIR" -t "$INFLUX_ROOT_TOKEN"
~~~

The root token must be supplied to the process via a secret manager or protected environment. Never record tokens in shell history, command logs, or scripts.

Post-command:
- Check exit code.
- Inspect the full file set, sizes, and creation timestamp.
- Record InfluxDB and CLI versions.
- Generate a checksum manifest.
- Package/encrypt or rely on encryption at rest at the backup destination.
- Upload the full directory/file set without omitting metadata.

The OSS 2.x CLI does not back up InfluxDB Cloud data. Cloud backup/restore must follow the service's native capabilities and policies.

Starting in OSS 2.9.0, token hashing is enabled by default. Full restores of backups from these instances require the operator token via `--operator-token`; preserve the recovery token prior to the first 2.9.0 startup. Protect the operator token copy independently of the backup data.

### 4.3. InfluxDB 3 Core: Manual Object Storage Backup

InfluxDB 3 Core has no built-in backup/restore commands. Backup involves copying objects in the documented order, ideally during downtime or low load to lower the risk of inconsistent state.

Copy order:
1. `node_id/snapshots/`
2. `node_id/dbs/`
3. `node_id/wal/`
4. `node_id/catalog/`
5. `node_id/_catalog_checkpoint`

Preserve exact node IDs, paths, and directory structure. The `table-snapshots` directory regenerates on restart and Core docs allow excluding it from backups.

When copying to a backup bucket:
- Copy in the above order into a dedicated timestamped prefix.
- Preserve exact objects and key names.
- Protect the bucket with encryption at rest, IAM, and versioning.
- Use an independent account or project if disaster recovery requires it.
- Record an inventory including source bucket, destination bucket, node ID, prefix, copy timestamp, and verification result.

Core's consistent recovery point is the newest snapshot included in the copy. Data written after that snapshot may be absent if the corresponding WAL was removed. Therefore, never treat sync completion time as the newest protected data timestamp.

### 4.4. InfluxDB 3 Enterprise: Upgraded Storage Engine

On clusters with the upgraded storage engine, use built-in backup commands:

~~~bash
influxdb3 create backup --name daily-20261207
influxdb3 status backup --name daily-20261207
~~~

`create backup` returns when the task starts, not when it completes. The scheduler must poll status until `completed` or `failed`.

Create incrementals only once the parent is `completed`:

~~~bash
influxdb3 create backup --name base-20261207

influxdb3 status backup --name base-20261207

influxdb3 create backup \
  --name inc-20261207-0130 \
  --incremental \
  --parent base-20261207

influxdb3 status backup --name inc-20261207-0130
~~~

Restoring from an incremental follows the parent chain back to the full backup. Never delete a parent arbitrarily because deleting an incremental parent can delete all dependent child backups.

Notes:
- Backups include only data persisted to object storage; writes still in memory and un-flushed to WAL are excluded.
- The default write behavior `no_sync=false` narrows the unpersisted write window.
- Backup commands must run on a node with the compactor role using an admin token/user.
- Starting in Enterprise 3.12.3, the compactor pauses file deletions while a backup is running so needed files are not purged mid-copy. Still wait for `completed` and monitor for hold errors.
- Built-in backups reside in the cluster's own object storage; add protection/replication to another failure domain if off-site redundancy is required.

### 4.5. InfluxDB 3 Enterprise: Legacy Parquet Engine

Clusters initialized on 3.10 or earlier that have not upgraded the storage engine use the manual object-storage procedure. Never invoke built-in backup commands as if the engine were upgraded.

Backup order:
1. Compactor node directories: `cs`, `cd`, `c`.
2. `snapshots`, `dbs`, `wal` of all nodes.
3. Cluster-level catalog and checkpoint.
4. License files and relevant Enterprise configs.

Compile a complete list of cluster ID, node IDs, and the compactor node. Missing a single node or license/config can prevent cluster recovery. Follow the official runbook for this engine; never substitute Core ordering.

## 5. Encryption in Transit and at Rest

Backups often contain sensitive operational data, internal topologies, device names, tags, fields, metadata, users, and tokens depending on version. Protect backups like production data.

### 5.1. Encryption in Transit

- Use HTTPS/TLS between InfluxDB clients, backup agents, and APIs.
- Use TLS for connections to object storage or backup servers.
- Verify certificates and hostnames; never disable TLS verification to work around connection errors.
- Use private endpoints/VPNs or network policies where appropriate.
- Never transfer backups over unencrypted HTTP, FTP, or public shares.
- Never embed credentials in URLs, query strings, or logs.

Transport encryption protects data while moving, not after files land at the destination.

### 5.2. Encryption at Rest

Two common layers exist:

**Server-side encryption (SSE):** the storage provider encrypts objects on write and decrypts them when authorized clients read. Examples include S3 SSE-KMS, Azure Storage encryption, or equivalent GCS mechanisms.

**Client-side encryption:** the backup agent encrypts files before upload. The storage provider sees only ciphertext. This helps when reducing trust in the storage account or requiring an encryption layer independent of the provider.

Both can be combined. For backup directories meant to be restored by InfluxDB, encrypt the backup copy at the storage layer or wrap it in an external encrypted backup artifact. Never directly encrypt live files inside an active InfluxDB data directory.

### 5.3. Example Encrypting Artifacts with age

Linux example using `age` with a recipient public key:

~~~bash
tar -czf influxdb-backup.tar.gz -C /var/backups/influxdb daily-backup

age -r age1RECIPIENTPUBLICKEY \
  -o influxdb-backup.tar.gz.age \
  influxdb-backup.tar.gz

sha256sum influxdb-backup.tar.gz.age \
  > influxdb-backup.tar.gz.age.sha256
~~~

To decrypt in the recovery environment:

~~~bash
sha256sum -c influxdb-backup.tar.gz.age.sha256

age -d -i /secure/recovery/age-identity.txt \
  -o influxdb-backup.tar.gz \
  influxdb-backup.tar.gz.age

tar -tzf influxdb-backup.tar.gz
~~~

Key strings in the example are placeholders, not usable keys. The public recipient can live with the backup job; the private identity must live exclusively in a secret manager or independent recovery vault with access controls and recovery procedures.

Never keep the sole private key on the same host storing the backup. If that host and key are wiped or encrypted by ransomware together, backups become un-decryptable. Maintain key escrow/recovery procedures, multi-person controls where required, and periodic key-retrieval tests.

### 5.4. Do Not Confuse Encryption with Checksums

- Encryption protects confidentiality; some authenticated encryption modes also detect ciphertext tampering.
- Checksums detect when file contents differ from recorded digests.
- Digital signatures verify that manifests/checksums originated from a trusted source.
- Restore tests verify that files are actually usable.

A successfully encrypted file may still contain a backup missing shards or objects. A matching checksum can still describe a logically inconsistent backup.

## 6. Off-Site Storage and Failure Domain Isolation

A backup stored on the same volume, host, or administrative account as primary InfluxDB can still be lost in a single incident.

~~~mermaid
flowchart LR
    A["Primary InfluxDB node / object store"] --> B["Backup job identity"]
    B --> C["Encrypted staging on separate backup host"]
    C --> D["TLS transfer"]
    D --> E["Independent backup account / bucket"]
    E --> F["Object Lock / immutable retention"]
    E --> G["Cross-region copy"]
    H["Recovery identity + KMS/age key"] --> I["Recovery environment"]
    E --> I
    I --> J["Restore test"]
~~~

The goal of off-site storage is minimizing the chance that a single incident destroys both source and copy.

### 6.1. Layered Isolation

- **Separate device:** never keep the sole copy on the same disk/volume.
- **Separate host:** dedicated backup server or storage node.
- **Separate account/project:** backup administrative rights are not shared with database operations accounts.
- **Separate region/site:** mitigates regional or datacenter outages.
- **Separate identity:** the backup writer can only write to its assigned prefix; it lacks permissions to delete older backups or shorten retention locks.
- **Separate keys:** encryption keys are managed independently with recovery backups.

When using S3-compatible storage, Azure Blob, or GCS, enable server-side encryption and restrictive access policies. Use versioning/soft delete for short-window recovery of accidentally overwritten or deleted objects. For critical data, consider Object Lock/WORM or immutable retention.

### 6.2. Separating Write and Delete Permissions

Example permission model:
- Backup job: permitted only to create objects in the backup prefix and read required sources.
- Retention manager: deletion privileges run under a separate account per policy.
- Recovery operator: read/decrypt/restore privileges granted via controlled procedure.
- Security administrator: manages KMS keys, object locks, and auditing.

Never grant retention-deletion or bucket-deletion rights to daily job credentials. If an attacker compromises the backup job credential, they must not be able to wipe older recovery points.

### 6.3. Versioning and Immutable Retention

Versioning helps when an object is accidentally overwritten or deleted. Immutable retention protects objects for a term that ordinary operators cannot shorten.

For InfluxDB 3 Core, documentation suggests short-term object versioning of around 1–2 days depending on cost and requirements. Versioning is a short-term safeguard; it does not replace periodic backups to an independent storage/account. Compaction generates new Parquet objects over time, so versioning can increase costs.

With full/incremental backups, retention must protect the entire dependency chain. Never delete a full backup or incremental parent while incremental children still require it for restore.

## 7. Packaging, Compression, and Encryption in Order

A standard processing pipeline:

1. Complete the backup in staging.
2. Verify the file set and metadata.
3. Generate a manifest containing path, size, mtime, version, and checksums.
4. Package.
5. Compress if beneficial.
6. Encrypt the artifact.
7. Generate checksums for the ciphertext and sign the manifest.
8. Upload over TLS.
9. Verify destination checksums and object metadata.
10. Only after verification, mark the off-site backup successful.

Compress before encrypting because ciphertext is virtually incompressible. InfluxDB 1.x `.tar.gz` and Parquet files are often already well-compressed; benchmark reduction ratios before adding compression steps that burn CPU and backup time with little space savings.

Name artifacts using UTC timestamps and secret-free paths:

~~~text
influxdb/
  production/
    influxdb-2/
      2026-12-07T013000Z/
        backup.tar.gz.age
        backup.tar.gz.age.sha256
        manifest.json.age
        manifest.sig
~~~

Never include tokens, sensitive hostnames, or customer data in filenames.

## 8. Generating Manifests and Verifying SHA-256

A manifest describes backup contents at creation time. For directory-based backups, generate per-file checksums to detect missing or modified files.

Linux example:

~~~bash
cd /var/backups/influxdb/daily-backup

find . -type f -print0 \
  | sort -z \
  | xargs -0 sha256sum \
  > SHA256SUMS

sha256sum -c SHA256SUMS
~~~

Example self-managed JSON manifest from a backup pipeline:

~~~json
{
  "backup_id": "influxdb-prod-20261207T013000Z",
  "product": "InfluxDB OSS 2.x",
  "product_version": "2.10.x",
  "backup_tool_version": "influx-cli 2.x",
  "created_at": "2026-12-07T01:30:00Z",
  "scope": {
    "organization": "factory-ops",
    "bucket": "telemetry"
  },
  "files": [
    {
      "path": "20261207T013000Z.manifest",
      "size_bytes": 2048,
      "sha256": "REPLACE_WITH_REAL_SHA256"
    }
  ],
  "encryption": {
    "method": "age",
    "key_reference": "backup-key-prod-2026"
  },
  "offsite": {
    "provider": "object-storage",
    "bucket_reference": "dr-backups",
    "verified": true
  }
}
~~~

This is an illustrative schema, not an official InfluxDB manifest file. Never insert tokens, passwords, or private keys into manifests. Avoid exposing sensitive object lists in unencrypted metadata if database/table names themselves are confidential.

### 8.1. Checking Checksums at Both Ends

Minimum workflow:
- Compute checksums in staging.
- Upload the artifact and manifest.
- Recompute checksums from the downloaded object or use a verified storage-provider checksum feature.
- Compare values.
- On mismatch, mark the backup invalid, preserve logs, and re-upload from staging.
- Never overwrite a good backup with an unverified artifact.

For encrypted artifacts, verify the ciphertext checksum prior to decryption. After decrypting, verify per-file checksums inside the backup. This distinguishes transport corruption from file-set corruption.

### 8.2. Do Not Treat S3 ETag as a Universal SHA-256

An object store's `ETag` is not always an MD5 of the entire content. Multipart uploads, encryption, and provider implementations can make `ETag` no longer represent a full-file checksum. Use pipeline-generated SHA-256 checksums or the provider's official checksum algorithms; verify how the provider computes and returns results.

### 8.3. Signing the Manifest

Checksums do not prove who created the manifest. If an attacker can alter both the backup and checksum file, they can tamper with data and recompute hashes.

Sign the manifest with a separately managed signing key. During verification:
1. Verify the signature using a trusted public key.
2. Verify the artifact checksum.
3. Decrypt the artifact.
4. Verify per-file checksums.
5. Check structure and run a test restore.

Never store the private signing key alongside backup artifacts. Keep the public verification key and key ID in separate recovery documentation.

## 9. Structural Checks Before Promoting a Copy to Valid

Matching checksums alone are insufficient. Check structure by generation:

| Version | Minimum Structural Checks |
| --- | --- |
| InfluxDB 1.x portable | Contains `.meta`, `.manifest`, and shard `.tar.gz` when database holds data; tar archives are readable |
| InfluxDB 2.x | Backup directory holds CLI-generated file set; logs confirm completion; version/org/bucket recorded |
| InfluxDB 3 Core | Contains full node ID, `snapshots`, `dbs`, `wal`, `catalog`, and `checkpoint` per scope; copy order followed |
| InfluxDB 3 Enterprise upgraded | Backup status is `completed`; parent chain intact; created from a compactor node |
| InfluxDB 3 Enterprise legacy Parquet | Contains compactor directories, all node data directories, catalog/checkpoint, and relevant license/config |

Example inspecting InfluxDB 1.x portable files:

~~~bash
find /backup/influxdb -type f \
  \( -name '*.meta' -o -name '*.manifest' -o -name '*.s*.tar.gz' \)

tar -tzf /backup/influxdb/20261207T013000Z.s00.tar.gz
~~~

These paths are examples. For InfluxDB 3 Core, do not just count files. Verify each object group copied completely while preserving prefixes and node IDs; reconcile against inventory before marking complete.

## 10. Testing Decryption and Restorability

A layered verification workflow:

**Layer A — Transport integrity**
- Artifact is downloadable.
- Ciphertext checksum matches.
- Manifest signature is valid.

**Layer B — Cryptographic integrity**
- Key reference is correct.
- Decryption succeeds.
- Authenticated encryption reports no tampering error.
- Private key/credential retrieved from the recovery secret store.

**Layer C — Archive integrity**
- Archive lists cleanly.
- No path traversal or paths escaping staging.
- File count and total bytes match the manifest.
- Internal checksums match.

**Layer D — Product restore**
- Uses the exact version/edition and restore procedure.
- Restores into an isolated host/namespace.
- InfluxDB starts and catalog/metadata are valid.
- Queries on representative measurements/tables succeed.
- Earliest/latest timestamps and point counts verified.
- Telegraf/SDK writes verified in the test environment if needed.
- Record decryption, transfer, restore, and validation durations.

Never test restores against production databases or overwrite source data. Restore tests require an isolated environment, dedicated credentials, and data handling aligned with security policies.

## 11. Scheduling Integrity Checks

Different checks catch different failure modes:

| Check | Reference Cadence | Purpose |
| --- | --- | --- |
| Exit code and job status | Every backup | Detect command failures |
| File count/size | Every backup | Detect missing or empty files |
| SHA-256 and signature | Every upload | Detect tampering and manifest forgery |
| Destination object check | Every off-site copy | Confirm copy actually exists |
| Decryption and archive listing | Daily or per policy | Verify keys and artifact structure |
| Full test restore | Monthly or by risk tier | Verify real recoverability |
| Incremental chain check | Prior to parent expiry and during restore drills | Ensure chains remain intact |
| Key recovery check | Per key-control schedule | Ensure decryption works when primary host is lost |

Frequencies are suggestions. Critical workloads or strict compliance environments require more frequent restore drills. A backup checksummed daily that has never been restored still carries risks of incompatibility, missing metadata, or wrong versions.

## 12. Retaining Multiple Generations and Managing Retention

Backup retention must meet recovery and audit requirements. A GFS (Grandfather-Father-Son) pattern:

| Copy Type | Illustrative Count/Age | Purpose |
| --- | --- | --- |
| Hourly | Last 24 hours | Recover from recent incidents |
| Daily | 30 days | Recover from delayed-detection faults |
| Weekly | 8–12 weeks | Business-cycle recovery |
| Monthly | 12 months or per policy | Audits and long-term analysis |

Do not confuse this table with InfluxDB bucket/database retention policies. This defines how long backup copies are kept.

With incremental backups:
- Retain the base full backup and all required incremental children.
- Delete according to the dependency graph, not creation date alone.
- Verify restorability from the newest point before purging old chains.
- Create fresh full backups periodically to bound chain length.
- Never delete a parent while child incrementals still depend on it.

With object locks:
- Choose retention periods aligned with compliance and RPO/RTO.
- Ensure backup jobs can write new objects yet cannot shorten retention.
- Route deletion procedures through a separate role with auditing.
- Factor in storage/versioning costs and retrieval latencies.

## 13. Protecting Recovery Keys and Credentials

Encrypted backups are useful only if the organization can retrieve keys during an emergency.

Key management design:
- Separate encryption keys from backup data and InfluxDB hosts.
- Use KMS/HSM or an audited secret manager where appropriate.
- Record key reference, algorithm, key version, and owner in the inventory.
- Maintain recovery access independent of an identity provider that could go down in an incident.
- Establish break-glass procedures with approvals and logging.
- Train at least two individuals to execute key recovery.
- Verify rotation: older backups must remain decryptable using old key versions throughout their retention period.
- Never delete a key version while backups still depend on it.

When using KMS, the backup account/region requires `decrypt` permissions and matching key policies. Copying ciphertext into another account without granting decrypt access creates an unusable copy.

## 14. Example Backup Pipeline for InfluxDB OSS 2.x

The example below illustrates a simple Linux pipeline. It creates a local backup, verifies the file set, generates checksums, archives, encrypts, and uploads remotely. This is a reference skeleton; add locking, logging, alerting, secret injection, and retention matching your environment.

~~~bash
#!/usr/bin/env bash
set -euo pipefail
umask 077

STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
ROOT="/var/backups/influxdb2"
STAGE="$ROOT/$STAMP"
ARCHIVE="$ROOT/influxdb2-$STAMP.tar.gz"
ENCRYPTED="$ARCHIVE.age"
REMOTE="s3://company-dr-backups/influxdb2/$STAMP"

mkdir -p "$STAGE"

# Secret is injected from secret manager into the runtime environment.
test -n "$INFLUX_ROOT_TOKEN"

# 1. Back up data and metadata.
influx backup "$STAGE" -t "$INFLUX_ROOT_TOKEN"

# 2. Verify file set is non-empty.
test -n "$(find "$STAGE" -type f -print -quit)"

# 3. Checksum manifest of original files.
(
  cd "$STAGE"
  find . -type f ! -name SHA256SUMS -print0 \
    | sort -z \
    | xargs -0 sha256sum > SHA256SUMS
  sha256sum -c SHA256SUMS
)

# 4. Archive and encrypt.
tar -czf "$ARCHIVE" -C "$ROOT" "$STAMP"
age -r "$AGE_RECIPIENT" -o "$ENCRYPTED" "$ARCHIVE"

# 5. Checksum ciphertext before upload.
sha256sum "$ENCRYPTED" > "$ENCRYPTED.sha256"

# 6. Upload over TLS; enable server-side encryption per bucket policy.
aws s3 cp "$ENCRYPTED" "$REMOTE/" --sse aws:kms \
  --sse-kms-key-id "$BACKUP_KMS_KEY_ID"
aws s3 cp "$ENCRYPTED.sha256" "$REMOTE/" --sse aws:kms \
  --sse-kms-key-id "$BACKUP_KMS_KEY_ID"

# 7. Verify object metadata/size/checksum via storage provider API.
aws s3api head-object \
  --bucket company-dr-backups \
  --key "influxdb2/$STAMP/$(basename "$ENCRYPTED")"

# Remove staging only after off-site verification succeeds
# and logs/manifests are recorded in the control system.
~~~

`AGE_RECIPIENT` and `BACKUP_KMS_KEY_ID` must be provisioned securely. This skeleton script does not yet download, verify signatures, or run a restore test; never treat upload exit codes or `head-object` alone as restore verification. In production, add concurrency locking, timeouts, backoff retries, redacted logging, and alerting.

## 15. Troubleshooting and Error Handling

| Symptom | Possible Cause | Action |
| --- | --- | --- |
| Backup command returns error | Invalid token, permissions, disk full, or server unavailable | Record exit code, inspect redacted logs, retry with limits |
| Backup directory missing shards/files | Job interrupted or wrong backup scope | Mark failed, recreate from scratch in new staging |
| Incremental status stays `in_progress` | Task not yet finished | Do not create child; keep polling and alert on timeout |
| Upload completed yet checksum differs | Transfer error, altered file, or wrong checksum | Retain failed artifact for investigation, re-upload from verified source |
| Decryption fails | Wrong key, lost key version, or corrupted ciphertext | Check key reference and signature; do not attempt altering original artifact |
| Archive listing fails | Truncated artifact or packaging error | Mark corrupt and recreate |
| Restore fails due to version | Incompatible backup/CLI/server | Recover with supported version, then plan separate migration |
| Restore succeeds yet recent data missing | Recovery point older than backup completion time | Verify snapshot/WAL semantics and actual recovery point |
| Off-site copy out of date | IAM, networking, quota, or lifecycle policy | Alert on RPO, fix permissions, rerun from staging |
| Cannot decrypt during DR | KMS/key in same failure domain or missing permissions | Trigger key recovery and verify break-glass procedure |

Never overwrite a known-good backup with a new unverified copy. Each run should write to a new immutable prefix; update inventory status only after all checks pass.

## 16. Common Design Pitfalls

1. Storing backups on the same volume as InfluxDB and calling it off-site.
2. Using replication or object versioning instead of independent periodic backups.
3. Encrypting files while keeping the sole private key on the source host.
4. Using one credential that both writes backups and deletes buckets/retention locks.
5. Checking only the exit code without inspecting the file set.
6. Assuming S3 `ETag` is always the MD5 of the full object.
7. Checksumming only ciphertext without verifying the archive after decryption.
8. Having checksums without signing the manifest, allowing an attacker to alter both.
9. Deleting an incremental parent before its children expire.
10. Marking an Enterprise backup successful right after `create` without waiting for `completed`.
11. Using the same backup procedure for Core and Enterprise legacy Parquet engine.
12. Running restore tests in production or skipping post-restore data checks.
13. Omitting version, edition, node ID, cluster ID, or storage engine from inventory.
14. Omitting off-site download and decryption time from RTO calculations.

## 17. Practice Exercises with Answers

**Exercise 1 — Backup schedule.** A workload has a 20-minute RPO; each job takes 6 minutes and upload takes 4 minutes. Is a 20-minute interval safe enough?

**Answer:** It cannot be declared compliant. Creation plus upload already consumes 10 minutes, excluding retries or failed runs. A shorter interval, actual recovery-point tracking, and alerts when copy age approaches RPO are needed.

**Exercise 2 — Off-site.** Backups are written to a different directory on the same InfluxDB host. Is this off-site?

**Answer:** No. Compromise or loss of the host, disk, or account can destroy both source and copy. Transfer to an independent host/account/region or object store.

**Exercise 3 — Encryption.** Should the `age` private key be stored next to `.age` files for restore convenience?

**Answer:** No. Keys must be protected independently with a recovery procedure. If an attacker obtains both ciphertext and the private key, encryption provides zero protection.

**Exercise 4 — Checksums.** Does a matching archive SHA-256 prove the backup can be restored?

**Answer:** No. It only proves contents match the recorded hash. You must decrypt, verify structure, and run a test restore.

**Exercise 5 — ETag.** Why should S3 `ETag` not be assumed to be the full-file MD5?

**Answer:** Multipart uploads and certain encryption/provider mechanisms can cause `ETag` not to be the full-object MD5. Use SHA-256 checksums or the provider's official checksums.

**Exercise 6 — InfluxDB 1.x.** Why must portable backups verify `.manifest` and shard `.tar.gz` files?

**Answer:** Metadata, manifest, and shard files together form the backup set. Missing any piece can make restore incomplete even if individual files still open.

**Exercise 7 — InfluxDB 2.x.** Which credential must be prepared for full restore of OSS 2.9+ backups?

**Answer:** The operator token must be preserved before token hashing occurs; full restore uses `--operator-token` with a supported CLI.

**Exercise 8 — InfluxDB 3 Core.** Can `influx backup` be run to back up Core?

**Answer:** No. Core uses manual object-storage copies in the exact order: `snapshots`, `dbs`, `wal`, `catalog`, `checkpoint`.

**Exercise 9 — Enterprise incremental.** `create backup` returns immediately. Can an incremental child be created right away?

**Answer:** No. Poll `influxdb3 status backup` until the parent reaches `completed`.

**Exercise 10 — Restore drill.** A backup is checksummed daily yet has never been decrypted/restored. Is that sufficient DR evidence?

**Answer:** Not yet. Key recovery, decryption, archive listing, restore into an isolated environment, and queries on representative data must all be verified.

## 18. Production Checklist

| Item | Question | Acceptance Criterion |
| --- | --- | --- |
| Version | Have InfluxDB version, edition, and storage engine been identified? | Correct backup procedure selected |
| Schedule | Does the schedule meet RPO after factoring in runtime/upload? | Headroom and alerts in place |
| Concurrency | Are locks and overlap policies configured? | Never overwrites staging or backups |
| Consistency | Is the backup point consistent per engine? | Clear recovery point recorded |
| Completion | Was final status verified? | Enterprise async must be `completed` |
| Encryption in transit | Do uploads use TLS and certificate validation? | No plaintext HTTP |
| Encryption at rest | Is storage or artifact encrypted? | Policy and key references defined |
| Key recovery | Can keys be retrieved if the primary host is lost? | Break-glass procedure drilled |
| Off-site | Is the backup outside the primary failure domain? | Independent account/region/host |
| IAM | Does the backup writer lack retention-delete rights? | Least privilege enforced |
| Immutability | Are appropriate versioning/locks enabled? | Protected from accidental deletion |
| Manifest | Are file list, sizes, version, and timestamps recorded? | Complete inventory |
| Checksum | Is SHA-256 verified at source and destination? | Values match |
| Signature | Is the manifest signed? | Verified with trusted public key |
| Archive | Can the artifact be listed/extracted? | Uncorrupted |
| Incremental chain | Are parents and children intact? | Chain is restorable |
| Retention | Are daily/weekly/monthly rules dependency-aware? | Parents never deleted early |
| Restore drill | Are decryption and test restores run periodically? | Service usability evidenced |
| Monitoring | Are stale backups, failed uploads, and verify errors alerted? | RPO never breached silently |
| Auditing | Is access logged for creation, reads, deletes, and decryption? | Traceable audit trail |

## 19. Official Reference Documentation

1. [InfluxDB 1.x — Back up and restore data](https://docs.influxdata.com/influxdb/v1/administration/backup_and_restore/) — portable/legacy formats, manifest, shard archives, and compatibility requirements.
2. [InfluxDB OSS 2.x — Back up data](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/backup/) — `influx backup`, file sets, root token, and InfluxDB Cloud limits.
3. [InfluxDB OSS 2.x — Restore data](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/restore/) — full restore, bucket restore, and token hashing since 2.9.0.
4. [InfluxDB 3 Core — Back up and restore](https://docs.influxdata.com/influxdb3/core/admin/backup-restore/) — object-store copy order, recovery expectations, versioning, and periodic off-site backups.
5. [InfluxDB 3 Enterprise — Back up and restore](https://docs.influxdata.com/influxdb3/enterprise/admin/backup-restore/) — upgraded storage engine, incremental backup status, backup retention, and legacy Parquet engine.
6. [InfluxDB 3 Enterprise — Object storage](https://docs.influxdata.com/influxdb3/enterprise/admin/object-storage/) — object storage consistency requirements and required semantics.
7. [GNU Coreutils — sha256sum](https://www.gnu.org/software/coreutils/manual/html_node/sha2-utilities.html) — generating and checking SHA-256 checksums.
8. [age — File encryption tool](https://age-encryption.org/) — encrypting files with public recipients and decrypting with private identities.

> **Operational principle:** back up with the version-accurate tool, verify job completion, encrypt before leaving the trust boundary, transfer to an independent failure domain, verify signatures/checksums at the destination, and periodically test decryption and restore. A copy counts as a trustworthy recovery copy only when the organization can read and recover it with protected keys, versions, metadata, and runbooks.
