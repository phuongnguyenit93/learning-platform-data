# Backing Up and Restoring InfluxDB 1.x with Native Tools

> **Chapter: Backup and Recovery.** This lesson belongs to the DATABASE_ENGINE_TIME_SERIES_INFLUXDB module, helping learners organize and query time-series data for metrics, sensors, and events. This guide covers backup/restore workflows for InfluxDB OSS 1.x using native tools: `influxd backup`, `influxd restore`, `influx_inspect export`, and `influx -import`. Focus areas include selecting the right format, backing up metadata alongside shard data, safe restoration, handling existing databases, and verifying data after restore.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Explain that InfluxDB 1.x backups comprise metadata and shard data.
2. Distinguish between the portable format and legacy format.
3. Choose portable backups for InfluxDB OSS 1.5 and later, and recognize cases requiring legacy format.
4. Back up an entire instance, a single database, a retention policy, or a shard.
5. Understand how time-range backups select shards rather than extracting individual points.
6. Restore a full backup or a single database/retention policy into a target instance.
7. Avoid online restores into an existing database and use a temporary database for selective recovery.
8. Distinguish portable online restore from destructive legacy offline restore.
9. Use `influx_inspect export` and `influx -import` when line protocol data is needed.
10. Verify version compatibility, backup RPC, and backup directory security.
11. Design backup schedules aligned with RPO/RTO and conduct periodic restore tests.
12. Verify data, retention policies, shards, and queryability after recovery.

## 2. InfluxDB 1.x Backup Scope and Architecture

This lesson focuses on **InfluxDB OSS 1.x**, commonly seen in versions 1.7, 1.8, and the 1.13 documentation. Native tools provided with InfluxDB:

| Tool | Role |
|---|---|
| `influxd backup` | Creates a copy of metadata and time-series data |
| `influxd restore` | Restores a backup into an InfluxDB instance |
| `influx_inspect export` | Exports data to line protocol, optionally bounded by time |
| `influx -import` | Loads line protocol along with DDL/DML metadata into a database |

For most OSS systems, use the backup/restore utilities. Export/import is suited for handling very large datasets, exchanging line protocol, or debugging. Export/import does not fully replace an instance backup because it does not produce the same metadata and shard bundle as the backup utility.

### 2.1. Metadata and Shard Data

InfluxDB 1.x stores metadata and time-series data separately:

- **Metadata** describes databases, retention policies, shard metadata, users, and related governance structures.
- **Shard data** holds time-series data partitioned by database, retention policy, and time interval.
- Each shard has its own ID and time range.
- A database can have multiple retention policies; each retention policy can have multiple shards.

A portable backup typically produces files like:

```text
backup-directory/
  20060102T150405Z.meta
  20060102T150405Z.s00.tar.gz
  20060102T150405Z.s01.tar.gz
  20060102T150405Z.manifest
```

Where:

- The `.meta` file contains InfluxDB metadata.
- The shard `.tar.gz` files contain the time-series data for each corresponding shard.
- The `.manifest` file describes the backup contents and structure.

The filenames above only illustrate the UTC timestamp format. Actual filenames are generated from the backup timestamp and shard IDs.

The backup utility skips WAL files and data residing in the in-memory cache. Therefore, use the proper utility and run restore tests to confirm that the newest protected data level aligns with your system's RPO. Do not infer that merely copying TSM files visible on disk produces a consistent backup.

### 2.2. What Backups Do Not Replace

Backing up metadata and shard data does not mean the entire application infrastructure is backed up. Maintain a separate inventory for:

- The `influxdb.conf` configuration file.
- TLS certificates and private keys.
- Service definitions, systemd units, or Windows service configurations.
- Operational scripts, cron/task scheduler jobs, and job secrets.
- Telegraf, Kapacitor, Chronograf, and dashboard configurations.
- Firewall, reverse proxy, DNS, and storage mount configurations.
- Version documentation, plugins, and deployment procedures.

If disaster recovery requires rebuilding the entire host, these components must be backed up according to OS/infrastructure policies. Do not assume `influxd backup` packages them.

## 3. Choosing Portable vs. Legacy Format

InfluxDB 1.x supports two backup formats.

| Characteristic | Portable Format | Legacy Format |
|---|---|---|
| Selection method | Add `-portable` flag | Omit `-portable` flag |
| CLI default | No | Yes |
| Compatibility | InfluxDB OSS 1.5–1.13 and InfluxDB Enterprise | InfluxDB OSS 1.x only |
| Multi-database backup | Yes | Limited |
| Retention policy backup | Yes | Limited |
| Time-range backup | Yes | Limited |
| Remote host backup | Yes | Limited |
| Manifest | Yes | Not in portable structure |

**Recommendation:** use the portable format for InfluxDB 1.5 and later, unless recovery to InfluxDB OSS 1.4 or older is required. Portable format is also more convenient when moving backups between OSS and compatible Enterprise releases.

Common pitfall: the CLI defaults to legacy backups. If you want portable format, explicitly pass `-portable` in the backup command; when restoring a portable backup, also pass `-portable`. Never guess the format solely from the directory name without inspecting the file layout.

### 3.1. Identifying Format by Directory Structure

Portable format typically contains:

```text
backup-directory/
  <timestamp>.meta
  <timestamp>.s00.tar.gz
  <timestamp>.s01.tar.gz
  <timestamp>.manifest
```

Legacy format typically contains:

```text
backup-directory/
  meta.00
  <database>.<retention-policy>.00000.00
  <database>.<retention-policy>.00001.00
```

The manifest is an essential part of a portable backup. Keep the entire backup directory intact; do not separate shard files from the manifest, rename files arbitrarily, or copy only a single `.tar.gz` file.

## 4. Prerequisites Before Backup

Before running the command:

1. Confirm the server version and backup/restore binary version.
2. Identify the databases, retention policies, and data ranges to protect.
3. Verify destination storage has sufficient space for metadata and shard data.
4. Choose a dedicated backup directory for each run.
5. Check write permissions for the user running `influxd backup`.
6. Determine whether the backup runs locally or remotely over backup RPC.
7. Ensure the backup destination is not on the same single disk as the data directory if disaster recovery is the goal.
8. Record start time, end time, exit code, and backup size.

### 4.1. Version Verification

On both source and target hosts, record the version:

```bash
influxd version
```

The backup/restore utilities require source and target to run the same version or differ only within supported minor-version limits. For example, documentation allows backing up from 1.7 and restoring into 1.8; there is a documented compatibility exception when restoring 1.8 data into 1.11. Do not generalize that every 1.x version pair is compatible.

The safest approach is to test restore on the exact source version first. If an upgrade is needed, restore onto a compatible version first and then follow a separate upgrade procedure per release notes.

Some CLI flag names also differ across documentation and minor releases: older examples may use `-database` and `-retention`, whereas OSS 1.13 guides use `-db` and `-rp`. Reference docs for `influxd backup` list `-end`, while OSS 1.13 backup/restore guides use `-stop`. Before writing automated scripts, inspect `influxd backup -help` and `influxd restore -help` on the installed binary itself; do not mix flags from examples of different versions.

### 4.2. Inspecting Databases, Retention Policies, and Shards

Use InfluxQL:

```sql
SHOW DATABASES
SHOW RETENTION POLICIES ON "telemetry"
SHOW SHARDS
```

Record:

- Database names.
- Default retention policy and retention durations.
- Shard IDs to back up if performing shard-level backups.
- Shard time ranges.
- Shard sizes and counts.

A backup command targeting a specific shard must specify the correct database and retention policy; a shard ID is not a measurement name.

## 5. Backing Up with influxd backup

### 5.1. Backing Up All Databases

On InfluxDB 1.5 and later, create a portable backup:

```bash
influxd backup -portable /backup/influxdb/full-2026-12-07
```

When `-db` is omitted, portable backup includes all databases. When `-rp` is omitted, the utility includes all retention policies of the selected databases.

This is the simplest choice for full OSS instance backups. Use a fresh directory for each run so files from two backups do not mix.

### 5.2. Backing Up a Single Database

```bash
influxd backup -portable -db telemetry /backup/influxdb/telemetry-2026-12-07
```

This creates a backup for the `telemetry` database. It still includes required metadata and shards within that database scope per the utility.

### 5.3. Backing Up a Single Retention Policy

```bash
influxd backup -portable -db telemetry -rp autogen /backup/influxdb/telemetry-autogen-2026-12-07
```

Use this when protecting a specific retention policy, such as `autogen` or a `raw-data` policy. If a database has multiple retention policies, back up individual policies separately only when there is a clear operational reason; backing up the full database is usually simpler for complete recovery.

### 5.4. Backing Up a Single Shard

First obtain the shard ID:

```sql
SHOW SHARDS
```

Then run:

```bash
influxd backup -portable -db telemetry -rp autogen -shard 123 /backup/influxdb/telemetry-shard-123
```

When using `-shard`, both `-db` and `-rp` must be supplied. Single-shard backups suit repairing or moving a subset of data; they do not replace periodic full backups.

### 5.5. Backing Up by Time Range

Example backing up from early December to early January:

```bash
influxd backup -portable -start 2026-12-01T00:00:00Z -stop 2027-01-01T00:00:00Z /backup/influxdb/december-2026
```

- `-start` specifies the start timestamp in RFC3339 format.
- `-stop` specifies the end boundary; data after this timestamp falls outside the requested interval.
- Without `-start`, the backup can include data from all prior timestamps.
- Without `-stop`, the backup captures data up to the present per tool behavior.

The end-boundary flag name varies across 1.x docs/CLI releases: OSS 1.13 backup guides use `-stop`, while some 1.x `influxd backup` references list `-end`. On a host running InfluxDB 1.8, inspect `influxd backup -help` and use the exact flag supported by that binary; both indicate the end boundary of the backup window.

**Important:** time-range backups select shards, not individual points. If a shard contains at least one point within the selected interval, the entire shard is included in the backup. Upon restore, data outside the requested time range may appear because the shard holds points before or after that interval.

For example, a shard spans from 00:00 Dec 1 to 00:00 Dec 8. If you request a backup for Dec 5 only, the utility can still back up that entire shard. Do not use time-range backups as a precise daily filter for purging or extracting individual points.

### 5.6. Backing Up from a Remote InfluxDB Host

Backup RPC uses TCP `127.0.0.1:8088` by default. To back up from another host, specify the remote host:

```bash
influxd backup -portable -host 203.0.113.10:8088 -db telemetry /backup/influxdb/remote-telemetry
```

On the InfluxDB server, configure the bind address if remote connections are required:

```toml
# influxdb.conf
bind-address = "127.0.0.1:8088"
```

The value `127.0.0.1` permits loopback access only. If the backup client runs on another machine, bind to an appropriate management network address and restrict firewall rules so only the backup host can reach TCP 8088.

Never expose backup RPC to the Internet. Backups contain sensitive metadata and time-series data; use a private network, VPN, or management tunnel and encrypt backup storage.

## 6. Operational Differences Between Portable and Legacy Backups

### 6.1. Portable Backup

- Pass `-portable` when running `influxd backup`.
- Includes a manifest and portable file layout.
- Suited for OSS 1.5+ and Enterprise compatibility per documentation.
- Restored using `influxd restore -portable`.
- The `influxd` service must be running during online backup/restore workflows.

### 6.2. Legacy Backup

- Omit `-portable`.
- Default behavior of `influxd backup`/`restore`.
- Should only be used when compatibility with InfluxDB OSS 1.4 or older is required.
- Can be restored online with the `-online` flag or offline using `datadir`/`metadir`.
- Offline legacy restore can overwrite target data.

Do not choose offline legacy restore merely because it can write into an existing database. It is a destructive operation; prefer restoring into a temporary database and merging data in a controlled manner.

## 7. Restoring a Portable Backup

### 7.1. Restore Prerequisites

- Target InfluxDB must be running for a portable restore.
- Run the same or a compatible version per backup/restore requirements.
- Ensure the backup directory contains all metadata, shard files, and manifest.
- Verify whether the database/retention policy already exists on the target.
- If the database already exists, pick a new database name using `-newdb`.
- Check target disk space before starting.

### 7.2. Restoring All Databases

```bash
influxd restore -portable /backup/influxdb/full-2026-12-07
```

This command restores all databases contained in the portable backup. Do not run it on a production instance that already has databases of the same names without determining the exact impact and target plan.

### 7.3. Restoring a Single Database

```bash
influxd restore -portable -db telemetry /backup/influxdb/telemetry-2026-12-07
```

This command extracts the `telemetry` database from the backup and restores it onto the target. With portable restore, a target database with the same name must not already exist per the utility's data-preservation rules.

### 7.4. Restoring to a New Database Name

If `telemetry` already exists, restore to a temporary or new database:

```bash
influxd restore -portable -db telemetry -newdb telemetry_restore_20261207 /backup/influxdb/telemetry-2026-12-07
```

The new name must not already exist on the target. This approach lets you inspect recovered data before deciding to merge or switch applications to the new database.

### 7.5. Restoring a Retention Policy or Shard

Restoring a retention policy under a new name:

```bash
influxd restore -portable -db telemetry -rp autogen -newrp autogen_restore /backup/influxdb/telemetry-autogen-2026-12-07
```

Restoring a single shard requires specifying the database and retention policy:

```bash
influxd restore -portable -db telemetry -rp autogen -shard 123 /backup/influxdb/telemetry-shard-123
```

Restore an individual shard only after understanding its shard ID and time range. Do not pick a shard ID from another instance without cross-checking the backup's manifest and metadata.

### 7.6. Restoring to a Remote Target

Portable restore can connect to a remote target's backup/restore RPC:

```bash
influxd restore -portable -host 203.0.113.20:8088 /backup/influxdb/full-2026-12-07
```

Ensure TCP 8088 is bound and permitted through the firewall from the restore host. Do not confuse the backup/restore RPC port 8088 with the standard HTTP API port 8086.

## 8. Restoring into an Existing Database

InfluxDB OSS 1.13 portable/online restore refuses to write directly into an existing database. This behavior protects existing data, preventing an ill-scoped restore from mixing with or replacing production data.

The safe workflow is to restore into a temporary database, verify, and then perform a controlled merge.

### Step 1 — Restore into a Temporary Database

```bash
influxd restore -portable -db telemetry -newdb telemetry_restore_tmp /backup/influxdb/telemetry-2026-12-07
```

### Step 2 — Inspect the Temporary Database

```sql
SHOW RETENTION POLICIES ON "telemetry_restore_tmp"
SHOW MEASUREMENTS ON "telemetry_restore_tmp"
```

Select the exact retention policy to merge. For example, both source and target databases have the `autogen` retention policy.

### Step 3 — Use SELECT INTO to Merge

Example merging all measurements from `autogen` of the temporary database into `autogen` of the target database:

```sql
SELECT *
INTO "telemetry".autogen.:MEASUREMENT
FROM "telemetry_restore_tmp".autogen./.*/
GROUP BY *
```

`SELECT INTO` runs in InfluxQL. The `:MEASUREMENT` syntax preserves source measurement names. The wildcard regex selects measurements within the specified retention policy.

Repeat for each retention policy to be merged. Before running in production, test with a small database and verify tag sets, timestamps, field types, and point counts.

InfluxDB handles duplicate points according to standard write rules. If the same measurement, tag set, and timestamp exist in both source and target, fields may be merged/overwritten per duplicate-point semantics. Do not assume `SELECT INTO` is a lossless join; decide beforehand which data is the authoritative source.

### Step 4 — Drop the Temporary Database After Verification

Drop it only after comparing and confirming the target data:

```sql
DROP DATABASE "telemetry_restore_tmp"
```

If rollback capability is needed, keep the temporary database until applications have fully switched and a fresh backup of the target database exists.

## 9. Legacy Restore: Online and Offline

### 9.1. Online Legacy Restore

A legacy backup can be restored online using the `-online` flag:

```bash
influxd restore -online -db telemetry /backup/influxdb/legacy-telemetry
```

To restore into a new database:

```bash
influxd restore -online -db telemetry -newdb telemetry_restore_tmp /backup/influxdb/legacy-telemetry
```

Online legacy restore requires the server to be running and uses backup RPC. If the target database already exists, use `-newdb` to avoid writing into an active database.

### 9.2. Offline Legacy Restore

Offline legacy restore requires:

- Stopping the `influxd` service.
- Running directly on the host containing InfluxDB.
- Using a legacy backup only.
- Specifying exact `data` and `meta` directories.
- Having a downtime and rollback plan.

Example:

```bash
sudo systemctl stop influxdb
influxd restore -db telemetry -datadir /var/lib/influxdb/data -metadir /var/lib/influxdb/meta /backup/influxdb/legacy-telemetry
sudo systemctl start influxdb
```

Offline restore can overwrite all data in the target database. Never run this example in production without a current-state snapshot and an approved change window. Wrong `data`/`meta` paths can corrupt or overwrite unintended data. On Windows, use the appropriate service control and configured `data`/`meta` paths on the host; do not copy `systemctl` commands verbatim.

### 9.3. When to Use Offline Restore?

Consider offline legacy restore only when:

- Direct recovery into an existing database is required.
- Approved downtime is available.
- Current state has already been backed up.
- Exact legacy backup and `data`/`meta` directories are verified.
- A clear rollback plan exists.

If these conditions are not met, restoring into a temporary database is safer.

## 10. Line Protocol Export/Import for Large Datasets or Debugging

When backup utilities do not fit the data volume or when exchanging line protocol is needed, InfluxDB 1.x provides:

- `influx_inspect export` to export line protocol.
- `influx -import` to ingest data from a file.

### 10.1. Exporting a Database and Time Range

```bash
influx_inspect export -database telemetry -retention autogen -start 2026-12-01T00:00:00.000Z -end 2026-12-02T00:00:00.000Z -datadir /var/lib/influxdb/data -waldir /var/lib/influxdb/wal -compress -out - > /backup/exports/telemetry.lp.gz
```

The export file may include:

- DDL: statements to create the database and retention policy.
- DML context: target database and retention policy.
- Line protocol data.

Time-range export filters data at the point level by timestamp, unlike the backup utility which selects entire shards.

### 10.2. Importing a Compressed File

```bash
influx -import -path=/backup/exports/telemetry.lp.gz -compressed
```

Filename and path must match the generated file. If the file contains DDL, the tool can create the database/retention policy; if target structures already exist, inspect DDL/DML contents before running.

### 10.3. Limitations of Export/Import

Export/import is useful for:

- Migrating a subset of data.
- Exchanging line protocol across environments.
- Debugging and inspecting contents.
- Exporting data over a more exact time range than shard-based backups.

However, it does not replace portable backups for full-instance disaster recovery. It does not produce the same metadata/shard manifest bundle and should not be treated as a full copy of users, governance structures, and all server metadata.

## 11. Designing a Backup Schedule from RPO and RTO

Backups are valuable only when they meet recovery objectives.

- **RPO (Recovery Point Objective):** maximum tolerable data loss, measured in time.
- **RTO (Recovery Time Objective):** maximum time to restore the service to operation.

For example, a 1-hour RPO means the organization tolerates losing at most roughly one hour of data in a defined incident scenario. A 4-hour RTO means the goal is restoring the service within four hours.

Backup schedules must be designed around these two targets, data size, write rate, and actual restore duration. Never choose a schedule based solely on disk capacity.

### 11.1. Reference Schedule Model

| Component | Example Policy | Purpose |
|---|---|---|
| Full backup | Daily or per operational window | Provides independent recovery points |
| Retention | Retain multiple daily/weekly/monthly copies | Recover before an issue is detected |
| Offsite copy | Replicate after backup completes | Protects against loss of entire host/volume |
| Immutable copy | Store modification/deletion-proof copy for a term | Protects against ransomware and human error |
| Restore test | On a periodic schedule | Validates backup usability |
| Configuration backup | Same cadence or on config change | Rebuilds service environment |

This is a reference template; exact frequency must reflect RPO/RTO and data churn rate. For continuously written data, weekly backups alone may fail to meet RPO.

### 11.2. Placing Backups on Independent Storage

Never keep the sole backup copy in the same data directory or same volume as InfluxDB. If the disk, host, or storage account is compromised, both primary data and backups can be lost together.

Keep at least one copy outside the primary host/volume. For critical data, apply multiple copies, multiple failure domains, and an immutable/offline copy per organizational policy.

### 11.3. Securing Backups

Backups can contain operational data, user metadata, and sensitive information. Therefore:

- Encrypt in transit and at rest.
- Restrict read permissions on backup directories.
- Use a dedicated backup account.
- Never place backups in a web root or public directory.
- Never put passwords/tokens in filenames or logs.
- Monitor access permissions and delete operations.
- Test decryption/recovery alongside key-management procedures.

If encryption keys are lost, backups may become unusable. Key management and key backups are part of disaster recovery.

## 12. Checking Backups After Creation

A command exiting with code 0 is not enough to prove a backup is restorable.

Post-backup checklist:

1. Check the exit code of `influxd backup`.
2. Confirm the destination directory was created.
3. Confirm metadata files, shard archives, and manifest are present for portable format.
4. Confirm file sizes are non-zero.
5. Record UTC timestamp, InfluxDB version, database, and retention policy.
6. Generate checksums for each file or archive if required by storage procedures.
7. Copy to independent storage.
8. Verify the copy after transfer.
9. Log backup success/failure and alert if the job fails to run.
10. Schedule restore tests on an isolated instance.

Example generating SHA-256 checksums on Linux:

```bash
find /backup/influxdb/full-2026-12-07 -type f -print0 | sort -z | xargs -0 sha256sum > /backup/influxdb/full-2026-12-07.sha256
```

When verifying:

```bash
sha256sum -c /backup/influxdb/full-2026-12-07.sha256
```

Checksums verify file-level integrity; they do not verify data semantics or restorability. Only a test restore validates the full recovery path.

## 13. Post-Restore Verification

After restore, verify both metadata and data.

### 13.1. Checking Databases and Retention Policies

```sql
SHOW DATABASES
SHOW RETENTION POLICIES ON "telemetry"
SHOW SHARDS
```

Cross-check:

- Databases exist.
- Retention policies have correct names, durations, and shard durations.
- Shards have appropriate time ranges.
- Default retention policy is configured correctly.
- Required users and access permissions still work.

### 13.2. Checking Measurements and Fields

```sql
SHOW MEASUREMENTS ON "telemetry"
SHOW FIELD KEYS ON "telemetry"
SHOW TAG KEYS ON "telemetry"
```

These commands confirm schema visibility via InfluxQL. Compare against inventory or pre-backup baselines to catch missing measurements/fields/tags.

### 13.3. Checking Time Ranges and Point Counts

Example:

```sql
SELECT COUNT("temperature"), MIN("temperature"), MAX("temperature")
FROM "telemetry"."autogen"."sensor"
WHERE time >= '2026-12-01T00:00:00Z'
  AND time < '2026-12-02T00:00:00Z'
```

Compare point counts and min/max against source data or baseline reports. Do not check just one measurement; sample representative measurements across workloads such as host metrics, sensors, and events.

### 13.4. Application Verification

- Connect using exact endpoints and credentials.
- Query representative dashboards.
- Verify Telegraf resumes writing.
- Verify Kapacitor tasks/alerts if deployed.
- Confirm no unexpected duplicates or gaps exist.
- Monitor server logs after enabling traffic.

If restoring to a temporary database, switch applications to that database only after confirming schema, retention, and queries are all accurate.

## 14. Disaster Recovery Drill Procedure

A drill should simulate a realistic incident without impacting production.

### Step 1 — Select Scenario

Examples:

- Data volume loss.
- Accidental database deletion.
- Metadata corruption.
- Migrating server to a new host.
- Recovering a single retention policy.
- Recovering data prior to when an error was detected.

### Step 2 — Prepare Isolated Target

- Use the exact InfluxDB version or a confirmed compatible release.
- Configure separate `data`/`meta` directories.
- Do not connect production Telegraf to the test target.
- Do not share RPC ports or endpoints where jobs might hit the wrong server.

### Step 3 — Restore Backup

Use portable restore into a clean target or temporary database. Record start/end times and command logs.

### Step 4 — Measure Actual RTO

Measure from the start of the recovery workflow until queries and test applications work. Compare against target RTO.

### Step 5 — Measure Actual RPO

Retrieve the newest verifiable timestamp after restore. Compare against the simulated incident timestamp and target RPO.

### Step 6 — Record Bottlenecks

- Backup storage read throughput.
- Network throughput.
- Metadata restore duration.
- Shard restore duration.
- Target capacity.
- Query verification time.
- Manual steps requiring administrator intervention.

### Step 7 — Update Runbook

If restore exceeds RTO or falls short of RPO, adjust backup schedules, storage, versions, permissions, and procedures before a real incident occurs.

## 15. Common Errors and Troubleshooting

| Symptom | Possible Cause | Resolution |
|---|---|---|
| Restore reports unrecognized manifest | Portable backup missing files or `-portable` omitted | Inspect entire directory and format |
| Restore reports database already exists | Portable/online restore protects target data | Use `-newdb` to restore under a new name |
| Post-restore shows data outside time range | Time-range backup selects entire shards | Check shard start/end bounds; do not treat as a point-filter bug |
| Remote backup cannot connect | RPC 8088 not bound or blocked by firewall | Check `bind-address` and TCP 8088 allowlist |
| Cross-version restore fails | Source/target outside supported compatibility | Use same version or check compatibility matrix |
| Offline restore overwrote data | Legacy offline restore overwrites target database | Halt action, recover from current-state snapshot |
| Backup abnormally small | Missing database/shard or failed job | Inspect manifest, logs, size, and backup scope |
| Backup missing some recent points | Backup utility skips WAL and in-memory cache | Review RPO, backup schedule, and restore tests |
| Import reports line protocol error | Compression, timestamp, or line protocol syntax invalid | Inspect export file and `-compressed` flag |
| Backup succeeds but restore fails | Untested, corrupted files, or wrong version | Run periodic restore tests and checksums |
| Missing users/config after restore | Copied only shard data or omitted external configs | Back up metadata and OS/system configs separately |
| Backups deleted with server | Stored only on the same host/volume | Copy offsite and use immutable retention |

## 16. Hands-on Lab: Backing Up telemetry Database and Restoring to Test Environment

Goal: protect the `telemetry` database on InfluxDB OSS 1.8, then recover it into a test instance.

### Step 1 — Verify Version and Metadata

```bash
influxd version
```

```sql
SHOW DATABASES
SHOW RETENTION POLICIES ON "telemetry"
SHOW SHARDS
```

Record the required retention policy and shard IDs.

### Step 2 — Create a Portable Backup

```bash
influxd backup -portable -db telemetry /backup/influxdb/telemetry-2026-12-07
```

Wait for completion. Check exit code and manifest in the backup directory.

### Step 3 — Copy Backup to Independent Storage

Copy the entire backup directory to another storage system. Verify checksums after copying. Protect read permissions because backups contain sensitive data and metadata.

### Step 4 — Prepare Test Target

- Install a version compatible with the source.
- Configure separate `data`/`meta` directories.
- Start InfluxDB.
- Confirm the target does not have a `telemetry_restore_test` database.
- Ensure the target's backup RPC is ready.

### Step 5 — Restore to a New Database

```bash
influxd restore -portable -db telemetry -newdb telemetry_restore_test /backup/influxdb/telemetry-2026-12-07
```

### Step 6 — Verify Metadata and Data

```sql
SHOW RETENTION POLICIES ON "telemetry_restore_test"
SHOW MEASUREMENTS ON "telemetry_restore_test"
```

Query a representative measurement:

```sql
SELECT *
FROM "telemetry_restore_test"."autogen"."sensor"
WHERE time > now() - 24h
LIMIT 10
```

Compare results against source data or saved baselines.

### Step 7 — Record RTO/RPO

Record restore duration, newest recovered timestamp, measurement/retention policy counts, and any issues discovered. If results miss RTO/RPO, tune backup schedules and restore resources.

## 17. Production Checklist

- [ ] Identified the exact InfluxDB OSS 1.x version.
- [ ] Selected portable format for InfluxDB 1.5 and later.
- [ ] Used legacy only when older version compatibility is required.
- [ ] Documented databases, retention policies, shards, and time ranges.
- [ ] Backups include both metadata and shard data.
- [ ] Understood that the backup utility skips WAL and in-memory cache.
- [ ] Avoided confusing time-range backups with point-level filtering.
- [ ] Each backup uses a separate directory with a complete manifest.
- [ ] Remote backups expose RPC 8088 only on a trusted management network.
- [ ] Encrypted backups and restricted access permissions.
- [ ] Maintained at least one copy outside the primary host/volume.
- [ ] Defined backup retention policies and immutable/offline copies where needed.
- [ ] Verified source/target version compatibility.
- [ ] Portable restore runs while `influxd` is running.
- [ ] Avoided online restores directly into existing databases.
- [ ] Restored to a temporary database before merging production data.
- [ ] Understood that offline legacy restore overwrites target data.
- [ ] Captured current-state backup prior to destructive restore operations.
- [ ] Verified metadata, retention policies, shards, and measurements after restore.
- [ ] Queried to verify point counts and time ranges.
- [ ] Verified applications, Telegraf, and dashboards after restore.
- [ ] Conducted periodic restore tests in an isolated environment.
- [ ] Measured actual RPO/RTO and updated the runbook.

## 18. Version Scope and Compatibility

| Version | Notes |
|---|---|
| InfluxDB OSS 1.4 and earlier | Uses legacy backup format |
| InfluxDB OSS 1.5–1.13 | Prefer portable format; portable is compatible with Enterprise per docs |
| InfluxDB OSS 1.7 → 1.8 | Example minor-version pair supported by docs |
| InfluxDB OSS 1.8 → 1.11 | Documented exception to the minor-version-only rule; verify exact build guidance before deploying |
| InfluxDB OSS 1.13 | Portable/online restore does not support restoring incremental backups; do not use incremental chains without verifying the release |
| InfluxDB Enterprise 1.x | Cluster backup/restore has `influxd-ctl` and separate procedures; do not apply standalone OSS commands verbatim to a cluster |

When using an InfluxDB Enterprise cluster, backup/restore may involve metastore, replication factor, nodes, and anti-entropy workflows. Follow exact Enterprise docs and use `influxd-ctl`. This lesson covers standalone OSS 1.x workflows only; it does not replace an Enterprise cluster runbook.

## 19. Conclusion

For InfluxDB OSS 1.x, the backup/restore utilities are the primary choice to protect metadata and shard data. On version 1.5 and later, portable format is generally the right choice due to its manifest and broader compatibility; legacy format is reserved for older requirements or special offline restores.

A safe workflow identifies version, databases, retention policies, and shards; writes backups into dedicated directories; keeps manifests together with shard archives; copies to independent storage; and tests restores on isolated targets. Portable restore does not write directly into existing databases, whereas offline legacy restore can overwrite data. Time-range backups also select entire shards, which can restore data outside the specified interval. Only when restore testing, metadata/data checks, and RPO/RTO measurements pass can a backup be considered usable for disaster recovery.

## Official InfluxData References

1. InfluxDB OSS 1 — Back up and restore data, backup formats, requirements, time-based backup, restore and export/import: https://docs.influxdata.com/influxdb/v1/administration/backup_and_restore/
2. InfluxDB OSS 1 — influxd backup flags and portable format: https://docs.influxdata.com/influxdb/v1/tools/influxd/backup/
3. InfluxDB OSS 1 — influxd restore flags and restore modes: https://docs.influxdata.com/influxdb/v1/tools/influxd/restore/
4. InfluxDB OSS 1 — Configuration options and bind-address for backup/restore RPC: https://docs.influxdata.com/influxdb/v1/administration/config/
5. InfluxDB OSS 1 — Database and retention policy management: https://docs.influxdata.com/influxdb/v1/query_language/database_management/
6. InfluxDB OSS 1 - influx_inspect export options, output directory and line protocol: https://docs.influxdata.com/influxdb/v1/tools/influx_inspect/
7. InfluxDB OSS 1 - influx CLI import options, compressed files and batch guidance: https://docs.influxdata.com/influxdb/v1/tools/influx-cli/use-influx-cli/
8. InfluxDB Enterprise 1 - Cluster backup and restore, influxd-ctl and anti-entropy workflow: https://docs.influxdata.com/enterprise_influxdb/v1/administration/backup-and-restore/
