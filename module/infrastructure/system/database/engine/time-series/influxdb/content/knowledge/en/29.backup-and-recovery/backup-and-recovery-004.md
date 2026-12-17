# Backing Up and Restoring InfluxDB 2.x with influx backup and influx restore

> **Chapter:** Backup and Recovery  
> **Scope:** Using InfluxDB CLI v2 to back up and restore data and metadata of InfluxDB OSS 2.x. This lesson distinguishes full-instance backup from bucket/organization-scoped backup, data-only restore from full instance-replacing restore, and critical token-hashing changes starting in InfluxDB 2.9.
>
> **Target Outcomes:** Design a backup schedule aligned with RPO/RTO; choose the right token and backup scope; protect backup file sets; restore a single bucket or an entire instance; recover onto a new host; handle token hashing differences; and prove backup restorability through periodic drills.

## 1. Identifying the Exact Product Scope

`influx backup` and `influx restore` are InfluxDB CLI commands for **InfluxDB OSS 2.x**. They operate on backup file sets created from InfluxDB OSS 2.x.

| Product | Appropriate Mechanism | Notes |
| --- | --- | --- |
| InfluxDB OSS 2.x | `influx backup` and `influx restore` | Primary scope of this lesson |
| InfluxDB Cloud (TSM) | Service durability/backup procedures and InfluxData guidance | CLI backup/restore does not support Cloud |
| InfluxDB 1.x | `influxd backup` and `influxd restore` | Different CLI, backup format, and workflow |
| InfluxDB 3 Core/Enterprise/Cloud | InfluxDB 3 dedicated backup tools and workflows | Do not apply v2 commands verbatim to v3 catalogs/storage |

Never infer that all products named InfluxDB share the same backup format. If using Cloud or InfluxDB 3, switch to the backup documentation for that exact product.

### 1.1. Checking Server and CLI Versions

Since InfluxDB 2.1, the CLI is packaged and released independently of the server. Therefore, the CLI version number may differ from the InfluxDB server version.

Before creating or restoring a backup, record:
- InfluxDB server version.
- Influx CLI version.
- Operating system and machine architecture.
- Source and target host/port.
- Relevant organization and bucket.
- Token used for backup/restore.
- Backup directory and available disk space.

Example checking the CLI:

~~~bash
influx version
influx backup --help
influx restore --help
~~~

When pairing a newer CLI with an older server, check command-specific compatibility. For example, InfluxData documentation states that InfluxDB 2.10 CLI backup is incompatible with servers prior to 2.0.0.

Do not upgrade the CLI mid-drill during a production recovery exercise without testing against the target server version first.

---

## 2. What Backups Contain and Which Credentials Are Needed

### 2.1. Full-Instance Backup

The backup command does not export points alone. A full-instance backup saves the data and metadata required to restore InfluxDB OSS 2.x into a set of files inside the destination directory.

Metadata may include administrative resources such as:
- Organization and bucket metadata.
- Token and user metadata.
- Dashboards and other InfluxDB key-value configurations.
- Resources supported in the backup set of that server version.

To perform a full-instance backup, documentation requires the root authorization token—the operator token created during initial setup or an operator token with equivalent privileges.

Do not use a read/write token scoped to a single bucket as a substitute for an operator token when attempting to back up the entire instance.

### 2.2. Organization- or Bucket-Scoped Backup

Backups can be scoped by:
- Organization name or ID.
- Bucket name or ID.

Per-bucket backups help:
- Recover data for an individual workload.
- Test before modifying production data.
- Migrate a bucket to another environment.
- Reduce file set scope and size.

When backing up by bucket, record external operational metadata alongside it: source organization, bucket ID/name, retention, token owners, and dependent applications. Do not assume backing up one bucket equals backing up all users, tokens, dashboards, and instance configurations.

### 2.3. A Backup Is Not a Copy of Every File on the Host

`influx backup` protects InfluxDB data and metadata via the backup API. It does not replace backing up external deployment components, such as:
- Server configuration files.
- Service units or container/orchestrator configurations.
- TLS certificates and private keys.
- Operational scripts and backup schedules.
- Telegraf configurations.
- Secrets in a secret manager.
- Reverse proxy, firewall, and DNS configurations.
- Application configuration files connecting to InfluxDB.

Maintain a separate inventory for these components. Do not store raw tokens, passwords, or private keys in the same backup directory without matching encryption and access controls.

### 2.4. Selecting Tokens by Purpose

| Operation | Credential |
| --- | --- |
| Full-instance backup | Operator/root authorization token |
| Bucket/organization backup | Token with sufficient backup permissions; practically, use an operator token per CLI docs |
| Data/metadata restore | Token with privileges matching the restore scope |
| Full restore | Operator token; may additionally require `--operator-token` when backups use hashed tokens |
| Post-restore verification | Application token or test token with least privilege |

Never hardcode tokens directly into script files, source control, or broadly readable command logs. Use environment variables provisioned via a secret manager or secure OS credential mechanism.

---

## 3. Defining Backup Policy: RPO, RTO, and Retention

Before choosing a schedule, define two objectives:

- **RPO (Recovery Point Objective):** the maximum duration of data loss tolerable when an incident occurs.
- **RTO (Recovery Time Objective):** how long it takes to bring the system back into operation.

Examples:
- 24-hour RPO: daily backups may satisfy this if backups complete and verify on schedule.
- 1-hour RPO: daily backups are insufficient; design a more frequent schedule or supplemental data-protection mechanisms.
- 2-hour RTO: measure file-set copy time, server setup, restore, and application verification in a drill.

RPO does not equal the duration configured in a bucket's retention policy. Retention governs how long online data persists; backup retention governs how far back in backup history you can restore.

### 3.1. Reference Backup Schedule Matrix

| Data Type | Example Schedule | Objective |
| --- | --- | --- |
| Standard operational metrics | Daily | Daily RPO |
| Critical data, continuous ingest | Multiple times per day | Reduce data loss window |
| Frequently changing metadata/config | After approved changes and on schedule | Recover governance configuration |
| Pre-server/CLI upgrade | Immediately before maintenance window | Verified rollback point |
| Pre-bucket deletion or major schema change | Prior to operation | Protect against operator error |

These are examples, not default schedules for every system. Finalize schedules using ingest rates, data size, RPO/RTO, and actual backup durations.

### 3.2. Full Backup vs. Bucket Backup?

The v2 CLI provides full-data backups or backups scoped by bucket/organization. Do not apply InfluxDB Enterprise 1.x incremental backup semantics to the OSS 2.x CLI.

Do not design a dependency chain like "weekly full backup + hourly incremental backup" when the tool in use does not create corresponding incremental sets. Design schedules according to actual v2 CLI capabilities, store each backup set independently, and test restores.

### 3.3. Multi-Copy Retention Rules

A policy may include:
- Most recent copy for fast recovery.
- Daily copies retained for several weeks.
- Weekly copies retained longer.
- Pre-upgrade copies before every major upgrade.
- Off-site copy in a separate failure domain.

Retention days must follow organizational policy, compliance, and storage costs. Never let cleanup scripts delete older backups until the newest backup is verified complete, readable, and safely replicated to a second location.

---

## 4. Creating Backups with influx backup

### 4.1. Basic Syntax

~~~bash
influx backup [flags] <backup-path>
~~~

Common flags:

| Flag | Purpose |
| --- | --- |
| `--host` | InfluxDB server address |
| `-t`, `--token` | API authorization token |
| `-o`, `--org` | Organization name |
| `--org-id` | Organization ID |
| `-b`, `--bucket` | Bucket name |
| `--bucket-id` | Bucket ID |
| `--compression` | Compresses local backup files; defaults to gzip |
| `--gzip-compression-level` | Server-side gzip level when downloading backup; CLI 2.8+ and server 2.9+ |
| `--active-config` | Selects CLI configuration |
| `--skip-verify` | Skips TLS certificate verification; avoid in production |

`--bucket` and `--bucket-id` are mutually exclusive; the same applies to `--org` and `--org-id`.

### 4.2. Full-Instance Backup

Linux example:

~~~bash
export INFLUX_HOST="https://influxdb.example.internal:8086"
export INFLUX_OPERATOR_TOKEN="LOAD_FROM_SECRET_MANAGER"

influx backup \
  --host "$INFLUX_HOST" \
  --token "$INFLUX_OPERATOR_TOKEN" \
  /srv/influx-backups/2026-12-07-full
~~~

Omit `--bucket` and `--org` when the goal is backing up the full scope supported by the command. To back up a single organization or bucket, specify its scope explicitly.

The backup path is the destination directory for the file set. Use a unique directory per timestamp or backup ID; never reuse a directory already containing another backup set.

### 4.3. Backing Up a Single Bucket

~~~bash
influx backup \
  --host "$INFLUX_HOST" \
  --org "platform" \
  --bucket "metrics-prod" \
  --token "$INFLUX_OPERATOR_TOKEN" \
  /srv/influx-backups/2026-12-07-metrics-prod
~~~

Before running, confirm:
- Organization is accurate.
- Bucket name/ID is accurate.
- Token has required permissions.
- Backup destination has sufficient disk space.
- It will not overwrite or mix with another backup set.

Record the scope in an internal backup manifest or change record. Directory names should reflect environment, organization/bucket, and timestamp.

### 4.4. Backing Up by Bucket ID

When identically named buckets exist across different organizations, use bucket ID to reduce ambiguity:

~~~bash
influx backup \
  --host "$INFLUX_HOST" \
  --bucket-id "0123456789abcdef" \
  --token "$INFLUX_OPERATOR_TOKEN" \
  /srv/influx-backups/2026-12-07-bucket-id
~~~

Note that source IDs may differ after restoring to another environment. When verifying results, cross-check returned names, organizations, and IDs.

### 4.5. Compression

`--compression` controls compression of backup files written to local disk. The default is `gzip`; set `none` if local compression needs to be disabled.

Since InfluxDB server 2.9 and CLI 2.8, `--gzip-compression-level` controls server-side gzip compression when downloading snapshots:
- `default`: balanced default.
- `full`: prioritizes higher compression ratio.
- `speedy`: prioritizes speed.
- `none`: no server-side gzip.

Example:

~~~bash
influx backup \
  --host "$INFLUX_HOST" \
  --token "$INFLUX_OPERATOR_TOKEN" \
  --gzip-compression-level speedy \
  /srv/influx-backups/2026-12-07-speedy
~~~

These are two separate compression layers:
- Server-side gzip affects data transferred over HTTP.
- Local compression affects files saved on the backup disk.

Compression is not encryption. If backups contain sensitive data, protect them with encryption at rest, filesystem permissions, TLS, and key-management policies.

---

## 5. Automating Backups on Windows and Linux

### 5.1. PowerShell Script

Example creating a timestamped backup directory, invoking the CLI, checking exit code, and generating checksums:

~~~powershell
$ErrorActionPreference = "Stop"

$backupRoot = "E:\InfluxBackups"
$stamp = Get-Date -Format "yyyyMMdd-HHmmss"
$destination = Join-Path $backupRoot $stamp

if (-not (Test-Path -LiteralPath $backupRoot)) {
    New-Item -ItemType Directory -Path $backupRoot -Force | Out-Null
}

New-Item -ItemType Directory -Path $destination -Force | Out-Null

if ([string]::IsNullOrWhiteSpace($env:INFLUX_HOST)) {
    throw "INFLUX_HOST is not configured"
}

if ([string]::IsNullOrWhiteSpace($env:INFLUX_OPERATOR_TOKEN)) {
    throw "INFLUX_OPERATOR_TOKEN is not configured"
}

& influx backup --host $env:INFLUX_HOST --token $env:INFLUX_OPERATOR_TOKEN $destination

if ($LASTEXITCODE -ne 0) {
    throw "influx backup failed with exit code $LASTEXITCODE"
}

$files = @(Get-ChildItem -LiteralPath $destination -File -Recurse)

if ($files.Count -eq 0) {
    throw "Backup directory is empty"
}

 $files | ForEach-Object {
    Get-FileHash -LiteralPath $_.FullName -Algorithm SHA256
} |
    Export-Csv -NoTypeInformation -Path (Join-Path $backupRoot "$stamp-SHA256SUMS.csv")
~~~

Registering the script in Windows Task Scheduler:
1. Run under a dedicated backup service account.
2. Grant write permissions on the backup volume.
3. Grant read access to secrets/tokens via a secret manager or credential store.
4. Schedule according to RPO.
5. Configure logging of stdout/stderr and exit codes.
6. Alert if the job fails to run or the backup directory is empty.
7. Never store tokens directly inside scripts or Task Scheduler arguments.

Checksums only detect post-creation file modification or corruption. They do not prove InfluxDB can restore successfully; restore drills are still mandatory.

### 5.2. Linux Shell Script

Example:

~~~bash
#!/usr/bin/env bash
set -euo pipefail

if [ -z "$INFLUX_HOST" ] || [ -z "$INFLUX_OPERATOR_TOKEN" ]; then
  echo "INFLUX_HOST and INFLUX_OPERATOR_TOKEN are required" >&2
  exit 1
fi

BACKUP_ROOT="/srv/influx-backups"
STAMP="$(date -u +%Y%m%dT%H%M%SZ)"
DESTINATION="$BACKUP_ROOT/$STAMP"

mkdir -p "$DESTINATION"

influx backup \
  --host "$INFLUX_HOST" \
  --token "$INFLUX_OPERATOR_TOKEN" \
  "$DESTINATION"

find "$DESTINATION" -type f -print0 |
  sort -z |
  xargs -0 sha256sum > "$DESTINATION.sha256"
~~~

With cron or systemd timers:
- Log output and exit status.
- Use UTC in backup names.
- Prevent concurrent jobs from running against the same destination.
- Check available disk space before running.
- Transfer completed backups off-site after local backup succeeds.
- Alert if backups fall overdue relative to RPO.

### 5.3. Checking Backup Outcomes

After each run:
- Check the CLI exit code.
- Confirm the backup directory contains files.
- Confirm file sizes are not anomalous compared to previous runs.
- Generate checksums.
- Record start/end times, server version, CLI version, and scope.
- Copy to a secondary storage location.
- Verify checksums after copying.

Do not rename files or modify contents or structure inside a backup set. Preserve the exact file set created by the CLI so `influx restore` can recognize it.

---

## 6. Protecting Backups

Backups frequently contain sensitive data and metadata. Full backups may contain token/user metadata and administrative configurations; bucket backups may contain business telemetry.

### 6.1. Access Control

- Only the backup service account and operations team may read/write the directory.
- Separate backup read privileges from InfluxDB administrative privileges.
- Never expose over public HTTP/FTP shares.
- Audit copy, download, delete, and restore actions.
- Enforce MFA on backup repository admin accounts where supported.

### 6.2. Encryption

- Use encrypted disks/volumes or object storage encryption.
- Use TLS when backups are transferred across the network.
- If file-level encryption before off-site storage is required, use external encryption tools per organizational key-management procedures.
- Store encryption keys in a separate system; never place keys next to backup files.
- Test decryption during restore drills.

`--compression` and gzip do not encrypt files. Do not treat compressed files as protected files.

### 6.3. Off-Site and Immutable Copies

Keep at least one backup in a different failure domain:
- Different host or volume.
- Different cloud account/project if the risk model requires it.
- Separate delete permissions.
- Object lock/immutable retention if required by policy.

If an attacker gains permissions to delete both production data and backups using the same credential, backups can be wiped alongside primary data.

### 6.4. Retention and Cleanup

Run cleanup only after:
1. The new backup job succeeded.
2. The new file set has checksums.
3. The off-site copy is verified.
4. The retention policy is applied accurately.
5. At least one valid restore point satisfying RPO remains.

Never run wildcard deletions on a backup directory while a job is running. Never delete the sole copy that passed the most recent restore test.

---

## 7. Restoring Data with influx restore

### 7.1. Restoring All Time-Series Data

Basic command:

~~~bash
influx restore \
  --host "http://localhost:8086" \
  --token "$INFLUX_OPERATOR_TOKEN" \
  /srv/influx-backups/2026-12-07-full
~~~

Restoring without `--full` restores time-series data from the backup set. Use this when bringing data back without replacing all key-value server metadata.

Before running:
- Verify the target host.
- Verify the backup path.
- Verify the organization/bucket to restore.
- Confirm target buckets do not conflict.
- Use an isolated environment if unsure about impact.

### 7.2. Restoring a Single Bucket

~~~bash
influx restore \
  --host "http://localhost:8086" \
  --token "$INFLUX_OPERATOR_TOKEN" \
  --bucket "metrics-prod" \
  /srv/influx-backups/2026-12-07-metrics-prod
~~~

`--bucket-id` can replace `--bucket` when selecting by ID.

**Cannot restore directly into an existing bucket with the same name/ID.** If the target bucket already exists, there are two options:
- Use `--new-bucket` to create a new bucket with a different name.
- Delete the existing bucket under an approved change plan, then restore under the original name.

Example restoring into a new bucket:

~~~bash
influx restore \
  --host "http://localhost:8086" \
  --token "$INFLUX_OPERATOR_TOKEN" \
  --bucket "metrics-prod" \
  --new-bucket "metrics-prod-recovered" \
  /srv/influx-backups/2026-12-07-metrics-prod
~~~

`--new-org` can specify a different destination organization where supported by the CLI. Check exact flags for your CLI version before running.

Restoring into a new bucket is useful for verifying data or comparing before/after states without impacting an active production bucket.

### 7.3. Full Restore Replacing the Entire Instance

`--full` requests restoring all server data and key-value metadata. Metadata can include users, tokens, dashboards, and other governance resources.

~~~bash
influx restore \
  --host "http://localhost:8086" \
  --token "$INFLUX_OPERATOR_TOKEN" \
  --full \
  /srv/influx-backups/2026-12-07-full
~~~

Treat `--full` as an instance-state replacement operation. Never run it on a server serving live traffic without a maintenance window, a current-state backup, and a rollback plan.

Before a full restore:
1. Announce downtime.
2. Stop data-writing applications or switch them into maintenance mode.
3. Confirm the backup is verified.
4. Confirm operator token and token-hashing requirements.
5. Check available target disk space.
6. Record current configuration.
7. Verify the exact target host.
8. Run the restore.
9. Verify server and applications before reopening traffic.

Do not confuse full restore with a merge. It replaces data and key-value metadata; tokens or users created after the backup timestamp may no longer exist in the post-restore state.

---

## 8. Restoring onto a New InfluxDB Host

A common DR scenario is losing the source server and needing to stand up a replacement instance.

### 8.1. Using the Source Operator Token When Setting Up the Target

To full-restore onto a new server, InfluxData documentation requires using the source instance's operator token as the operator token when setting up the target instance.

Setup example:

~~~bash
influx setup \
  --host "http://restore-node:8086" \
  --username "admin" \
  --password "LOAD_FROM_SECRET_MANAGER" \
  --org "platform" \
  --bucket "default" \
  --token "$SOURCE_OPERATOR_TOKEN"
~~~

Then restore:

~~~bash
influx restore \
  --host "http://restore-node:8086" \
  --token "$SOURCE_OPERATOR_TOKEN" \
  --full \
  /srv/influx-backups/2026-12-07-full
~~~

Why the source token is required:
- The restore API first replaces the new server's key-value store, which includes the operator token generated during setup.
- Subsequent restore API calls require authentication to upload time-series data.
- If the token used to set up the target differs from the operator token in the backup, the setup token may be overwritten, causing subsequent requests to fail authentication.

Therefore, do not set up the target with a random new token expecting full restore to reconcile credentials automatically. Prepare the source token and protect it as a critical secret.

If the backup came from a 2.9+ server with default token hashing, append `--operator-token "$SOURCE_OPERATOR_TOKEN"` to the full restore command as shown in Section 9.2, and use Influx CLI 2.8.0 or later.

### 8.2. Pre-Traffic Verification

- Target is running a compatible version.
- Server started and health endpoint responds.
- Organizations and buckets are restored.
- Administrative tokens authenticate.
- Application tokens have proper permissions.
- Queries return data across expected time ranges.
- Critical dashboards/tasks and administrative configs exist.
- Telegraf/agents can write new data.
- Retention policies and bucket settings are accurate.
- Applications are no longer pointed at the old source host.

Do not open traffic solely because the restore command exited with code 0. Verify read paths, write paths, and access permissions.

---

## 9. Token Hashing Since InfluxDB 2.9

This is the most critical change to note when backing up and restoring modern InfluxDB 2.x servers.

### 9.1. What Is Token Hashing?

Starting with InfluxDB OSS 2.9.0, token hashing is enabled by default. Tokens are stored in hashed form on disk so copying database files does not expose usable plaintext tokens.

When a server starts for the first time with hashing enabled:
1. Existing plaintext tokens are converted to hashed form.
2. Original tokens can no longer be retrieved from the server.
3. Newly created tokens are also stored hashed.
4. Clients holding plaintext tokens continue authenticating normally.

| Server Version | Default Token Hashing |
| --- | --- |
| 2.9.0 and later | Enabled |
| 2.8.x | Supported, disabled by default |
| 2.7 and earlier | Not supported |

### 9.2. Backups from 2.9+ Servers Lack Plaintext Operator Tokens

Backups created from 2.9+ servers with default token hashing do not contain the plaintext operator token.

To run a full restore, you need:
- Influx CLI 2.8.0 or later.
- The securely saved plaintext operator token.
- The `--operator-token` flag during restore.

Example:

~~~bash
influx restore \
  --host "http://restore-node:8086" \
  --token "$SOURCE_OPERATOR_TOKEN" \
  --full \
  --operator-token "$SOURCE_OPERATOR_TOKEN" \
  /srv/influx-backups/2026-12-07-full
~~~

`--operator-token` provides the operator token the CLI needs to authenticate subsequent requests after metadata is restored. This flag applies only to full restores.

### 9.3. Preparing Before Upgrading to 2.9

Before the first startup of a 2.9 server:
1. Capture the plaintext operator token.
2. Capture application tokens still needed.
3. Store secrets in a secret manager.
4. Update token and owner inventories.
5. Verify a restore drill works using the saved token.

Once hashing runs, the server cannot recover old plaintext token strings. If a token is lost, generate a new token per recovery procedures; do not attempt to extract plaintext from hashes.

### 9.4. Do Not Confuse Token Hashing with Backup Encryption

Token hashing protects tokens stored in the metadata database. It does not encrypt the entire backup file set and does not protect time-series data from anyone with read access to the backup.

Backups must still be encrypted at the storage layer, restricted in read permissions, and accompanied by separate operator-token protection.

---

## 10. Handling Errors During Restore

### 10.1. InfluxDB Preserves Existing Data in a Temporary Directory

While a restore runs, InfluxDB temporarily moves existing data and metadata. Upon successful restore, the temporary files are removed. If restore fails, the server preserves old data inside a `tmp` directory within the target engine path.

Documentation notes the default engine path is:

~~~text
~/.influxdbv2/engine
~~~

Actual paths depend on configuration and installation method. Confirm the instance's exact target engine path before taking action.

### 10.2. Recovering from a Failed Restore

Official documentation describes these recovery steps:
1. Copy the temporary files back into the engine directory.
2. Remove the `.tmp` extension from the copied files.
3. Restart the `influxd` service.

This operates directly on engine files. Before executing:
- Preserve an untouched copy of the temporary directory in a safe location.
- Do not delete original files before taking a copy.
- Do not bulk-rename files until verifying the exact file list.
- If the layout does not match documentation or restore corrupted multiple components, pause and engage experienced personnel or InfluxData Support.

Never delete the `tmp` directory solely to reclaim disk space before confirming whether the restore succeeded.

### 10.3. Common Errors

| Error | Possible Cause | Resolution |
| --- | --- | --- |
| Unauthorized | Token lacks permissions or target operator token mismatch | Verify token, scope, and full-restore token requirements |
| Cannot restore into bucket | Target bucket already exists | Use `--new-bucket` or handle bucket conflict per change plan |
| Full restore fails on subsequent request | Target setup used a different token than source | Set up target using the source operator token |
| 2.9+ backup lacks plaintext operator token | Token hashing enabled by default | Use CLI 2.8+ and `--operator-token` |
| CLI incompatible with server | CLI/server versions outside supported compatibility | Check versions and use a compatible CLI |
| Restore file set corrupt/missing files | Incomplete backup copy or file corruption | Re-copy from off-site copy with verified checksums |
| Disk full | Target lacks capacity | Expand volume or pick a target with adequate capacity before restore |
| Queries return no data | Restored wrong organization/bucket/time range or metadata-only | Check backup scope, restore flags, and bucket mappings |
| Cloud rejects restore command | CLI backup/restore is for OSS only | Follow Cloud durability procedures / Support |
| Restore interrupted | Server/process or filesystem failure | Check `tmp` in engine path and follow documented recovery |

---

## 11. Validating Backups via Restore Drills

A backup holds recovery value only once proven restorable and usable by applications.

### 11.1. Testing in an Isolated Environment

Never use production for first-time tests. Stand up a dedicated InfluxDB OSS 2.x instance:
- Version compatible with the backup.
- Storage with sufficient capacity.
- Isolated or restricted network.
- Dedicated tokens and hostname.
- Prevent production Telegraf from writing to the test target.
- Prevent production dashboards from pointing to the test target.

### 11.2. Post-Restore Checks

| Check | How to Verify |
| --- | --- |
| Server health | Call `/health` or run `influx ping` |
| Organization | List orgs and cross-check names/IDs |
| Bucket | List buckets, retention, and schemas |
| Token | Authenticate with admin and application tokens |
| Data completeness | Query min/max times, counts, and critical measurements |
| Dashboard | Open dashboards and confirm queries run |
| Task | Verify task existence and status |
| Write path | Send a test point to a test bucket |
| Read path | Query back the newly written point |
| Application | Connect from a test app and check for auth errors |
| Recovery duration | Record total time for setup, copy, restore, and validation |

Example listing buckets:

~~~bash
influx bucket list \
  --host "http://restore-node:8086" \
  --token "$RESTORE_OPERATOR_TOKEN"
~~~

Example querying data with Flux:

~~~bash
influx query \
  --host "http://restore-node:8086" \
  --org "platform" \
  --token "$RESTORE_OPERATOR_TOKEN" \
  'from(bucket: "metrics-prod")
    |> range(start: -24h)
    |> limit(n: 10)'
~~~

Compare results against backup timestamp and source data. For bucket backups, verify the new or restored bucket has the right retention and owner.

### 11.3. Measuring Actual RPO/RTO

During a restore drill, record:
- Backup timestamp.
- Timestamp of newest point in the backup.
- Simulated incident start time.
- Timestamp when server recovers.
- Timestamp when queries work.
- Timestamp when application read/write succeeds.

Actual RPO is the potential data loss window from the recovery point to the incident timestamp. Actual RTO is the time until the service meets operational criteria again—not merely the restore command runtime.

If RTO exceeds target, optimize storage copying, compute, restore procedures, or reduce manual steps; never sacrifice data integrity for speed.

---

## 12. Hands-on Lab: Backing Up and Restoring a Metrics Bucket

Assume:
- InfluxDB OSS 2.x at `https://influxdb.example.internal:8086`.
- Organization `platform`.
- Bucket `metrics-prod`.
- Operator token stored in a secret manager.
- Encrypted backup volume with off-site copy.

### Step 1 — Record Versions and Scope

~~~bash
influx version
influx bucket list \
  --host "$INFLUX_HOST" \
  --token "$INFLUX_OPERATOR_TOKEN"
~~~

Record server version, CLI version, bucket ID, organization, and retention.

### Step 2 — Back Up Bucket

~~~bash
influx backup \
  --host "$INFLUX_HOST" \
  --org "platform" \
  --bucket "metrics-prod" \
  --token "$INFLUX_OPERATOR_TOKEN" \
  /srv/influx-backups/metrics-prod-2026-12-07
~~~

Verify exit code, file set, and checksums. Copy off-site.

### Step 3 — Prepare Test Target

Stand up a dedicated InfluxDB OSS 2.x instance with a compatible version. Provision target and appropriate tokens; do not connect production agents to the target.

### Step 4 — Restore into a New Bucket

~~~bash
influx restore \
  --host "http://restore-node:8086" \
  --token "$RESTORE_OPERATOR_TOKEN" \
  --bucket "metrics-prod" \
  --new-bucket "metrics-prod-recovered" \
  /srv/influx-backups/metrics-prod-2026-12-07
~~~

The new bucket lets you inspect data without overwriting the existing production bucket.

### Step 5 — Verify Data

- List buckets.
- Query a representative time range.
- Compare measurement counts and newest timestamp.
- Check retention.
- Check application tokens.
- Perform a write/read test.

### Step 6 — Record Restore Drill Results

Save:
- Backup ID/path.
- Source/target versions.
- Scope.
- Checksums.
- Restore start/end times.
- Validation results.
- Actual RPO/RTO.
- Errors encountered and responsible owner.

Mark the backup passing only after all validation steps complete.

---

## 13. Production Checklist

### Before Backup

- [ ] Confirmed target is InfluxDB OSS 2.x.
- [ ] Checked compatibility between CLI and server.
- [ ] Determined full-instance vs. organization/bucket backup.
- [ ] Obtained an appropriate operator token.
- [ ] Saved tokens securely, especially prior to upgrading to 2.9.
- [ ] Backup destination has adequate capacity and permissions.
- [ ] Backup path is new and does not overwrite older file sets.
- [ ] Schedule aligns with RPO/RTO.
- [ ] Off-site copy and immutable policies configured where needed.

### During and After Backup

- [ ] CLI exit code succeeded.
- [ ] Backup directory is non-empty.
- [ ] File set preserved intact.
- [ ] Checksums generated.
- [ ] Off-site copy transferred and verified.
- [ ] Tokens/secrets absent from logs.
- [ ] Timestamp, version, scope, and backup ID logged.
- [ ] Cleanup does not delete the sole restorable copy.

### Before Restore

- [ ] Confirmed target host and backup path.
- [ ] Confirmed target version compatibility.
- [ ] Sufficient disk space available.
- [ ] Valid operator token ready.
- [ ] For 2.9+ backups, CLI 2.8+ and `--operator-token` ready for full restore.
- [ ] For bucket restore, checked for bucket conflicts.
- [ ] For full restore, full replacement of data/metadata approved.
- [ ] If restoring to a new server, target setup uses source operator token.
- [ ] Maintenance window and rollback plan in place.

### After Restore

- [ ] Server health is good.
- [ ] Orgs and buckets are accurate.
- [ ] Tokens and users verified.
- [ ] Queries return data for the correct time ranges.
- [ ] Critical dashboards/tasks operate properly.
- [ ] Write/read smoke test passed.
- [ ] Applications point to the right host.
- [ ] Actual RPO/RTO recorded.
- [ ] Restore drill results and approver logged.

**Key takeaway:** A successful backup only proves the CLI generated a file set. A restore drill proves data, metadata, tokens, and applications can return to operation. With InfluxDB OSS 2.x, clearly distinguish bucket restore from full restore; preserve the operator token before 2.9 token hashing; store backups outside production's failure domain; and measure RPO/RTO through real drills.

## Official Reference Documentation

1. [InfluxDB OSS v2 — Back up data](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/backup/) — backup scope, operator token, token hashing, and Cloud limitations.
2. [InfluxDB OSS v2 — influx backup CLI](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/backup/) — syntax, bucket/org flags, compression, and server gzip levels.
3. [InfluxDB OSS v2 — Restore data](https://docs.influxdata.com/influxdb/v2/admin/backup-restore/restore/) — data restore, bucket conflicts, full restore, new server, and failed restore recovery.
4. [InfluxDB OSS v2 — influx restore CLI](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/restore/) — `--full`, `--new-bucket`, `--new-org`, and `--operator-token` flags.
5. [InfluxDB OSS v2 — Manage API tokens](https://docs.influxdata.com/influxdb/v2/admin/tokens/) — operator token, token hashing from 2.9, and restore token requirements.
6. [InfluxDB OSS v2 — CLI reference](https://docs.influxdata.com/influxdb/v2/reference/cli/influx/) — independently released CLI and backup/restore command list.
