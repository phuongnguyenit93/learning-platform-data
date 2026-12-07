# Snapshots, Backups, and Restore Testing for Prometheus TSDB Data

## 1. Operational Problem: You Can Still Lose Data Even With Snapshots

A Prometheus instance monitoring a payment service lost the disk holding `storage.tsdb.path`. The on-call team discovered `snapshots/` had stored previous data snapshots, yet that directory sat on the **exact disk that just failed**. They had a copy of `prometheus.yml` in Git, yet lost the historical metrics needed to investigate the incident.

This outage illustrates three distinct concepts:

1. **Snapshot:** Prometheus creates a consistent TSDB capture inside `snapshots/<name>` under the data directory.
2. **Backup:** copying the snapshot and verification metadata to isolated off-node storage with access controls, retention, and integrity checks.
3. **Restore drill:** pulling a **copy from the backup repository**, restoring into an empty data directory, starting a test Prometheus instance, and verifying samples are actually queryable.

**A successful snapshot is not a complete backup; a backup with a matching checksum does not prove it can be restored.**

This lesson belongs to the **TSDB** chapter, topic **"Snapshots, Backups, and Data Recovery Testing"** in the `OBSERVABILITY_METRICS_PROMETHEUS` module. The module covers operating Prometheus across scraping, service discovery and relabeling, metric/label design, PromQL, recording/alerting rules, TSDB, Grafana, and performance/cardinality. Exercises use an isolated lab only; never modify production Prometheus.

### After This Lesson, You Will Be Able To

- Explain immutable TSDB blocks, index/chunks, Head, WAL, `chunks_head`, and compaction.
- Compare the TSDB Admin API snapshot with filesystem/PVC snapshots and hot directory copies.
- Understand the impact of `skip_head=true` on the newest data and Recovery Point Objective (RPO).
- Create a snapshot via `POST /api/v1/admin/tsdb/snapshot` in a safe environment.
- Store archive/checksums, manifests, versions, and time bounds in off-node storage.
- Restore **into a new, empty data directory**, never overwriting an actively writing TSDB.
- Start an isolated test instance and use `promtool tsdb list`, the HTTP API, and PromQL for acceptance testing.
- Calculate RPO, measure RTO, rehearse failure scenarios, and write a Disaster Recovery (DR) runbook.
- Separate TSDB backups from backups of config, rules, secrets, Alertmanager, and Grafana.
- Design security, retention, immutability, backup-failure monitoring, and volume capacity safeguards.

## 2. Storage Architecture: Why Must WAL and Blocks Be Handled Differently?

Prometheus writes samples from exporters, recording rules, and other ingest paths into a local time-series database. Active writes sit in the **head**; the WAL enables recovering the head after an abrupt stop. After compaction, data resides in **TSDB blocks** containing chunks and indexes.

```mermaid
flowchart TD
    A["Scrape / ingest samples"] --> H["Head<br/>mutable, actively written"]
    A --> W["WAL / checkpoint<br/>crash recovery"]
    H --> B["Compaction<br/>immutable blocks"]
    B --> C["Longer blocks<br/>retention/compaction"]
    H --> S["TSDB Snapshot API<br/>head unless skip_head"]
    B --> S
    S --> O["Off-node backup<br/>archive + checksum"]
    O --> R["Isolated restore"]
    R --> Q["Query + validate historical data"]
```

Example directory tree:

```text
/var/lib/prometheus/
├── 01JABCDE000000000000000001/
│   ├── chunks/
│   │   └── 000001
│   ├── index
│   ├── meta.json
│   └── tombstones
├── 01JABCDE000000000000000002/
│   ├── chunks/
│   ├── index
│   └── meta.json
├── chunks_head/
├── wal/
│   ├── 000000003
│   └── checkpoint.00000002/
├── lock
└── snapshots/
    └── <timestamp>-<random>/
        └── <snapshot-blocks>/
```

ULIDs and directory names are illustrative. Different Prometheus versions, feature flags, and datasets can generate `wbl`, checkpoints, internal snapshots, or differing block layouts.

| Item | Contents | Significance for backups |
| --- | --- | --- |
| ULID Block | Compacted data for a time span | Stable unit for snapshots |
| `chunks/` | Compressed samples | Missing chunks means lost data |
| `index` | Maps labels → chunks | Missing/corrupted index prevents querying |
| `meta.json` | Time bounds, stats, compaction metadata | Used to verify block ranges |
| `tombstones` | Logical deletion markers | Must stay consistent with the block |
| `wal/` | Write-Ahead Log recovering head after crash | **Never** hot-copy arbitrarily |
| `chunks_head/` | Memory-mapped head chunks | Actively changing data |
| `wbl/` (if present) | Out-of-order WAL per config | Not an immutable block |
| `snapshots/` | Output of Snapshot API | On the same volume, offers zero DR |

Prometheus typically builds initial blocks roughly **2 hours** long, then compacts them into larger blocks. Before a sample lands in an immutable block, it may exist solely in head/WAL. Proper snapshots therefore must account for recent samples.

### 2.1. Crash Recovery Is Not Disaster Recovery

If the Prometheus process is killed while the **disk remains intact**, restarting replays the WAL to recover the head. If the disk fails completely, the WAL vanishes too, and replay cannot help.

A backup stored in an independent failure domain is essential whenever historical data must be preserved.

### 2.2. Never Take Raw WAL Size as Block Compression

The WAL stores raw uncompacted records and can occupy far more bytes/sample than compressed immutable blocks. Backup capacity planning must cover blocks, snapshot head output, archive staging, compaction, and multi-version retention.

### 2.3. What Is Not Included in a TSDB Snapshot

A TSDB snapshot **does not automatically protect**:

- `prometheus.yml`, `rule_files`, and file SD target lists.
- Recording/alerting rule sources, Helm charts, and Prometheus Operator resources.
- TLS certificates/credentials and secret references.
- Alertmanager routing, silences, and notification state.
- Grafana dashboards, users, data source provisioning, and permissions.
- Long-term remote storage, logs, traces, runbooks, or CI/CD history.
- Retention policies, feature flags, binary versions, and recovery infrastructure.

Manage **data recovery** and **observability service recovery** as related yet distinct scopes.

## 3. What Do Snapshots, Backups, HA, and Remote Write Protect?

| Mechanism | Primary purpose | Limitations |
| --- | --- | --- |
| Prometheus TSDB snapshot | Captures consistent TSDB state for copying/restoring | Same volume can fail together with source data |
| Off-node archive snapshot | Recovery copy surviving node/volume loss | Unproven restoreability or missing decryption keys |
| Restore drill | Verifies restoreability and recovery time | Reflects only the test scope if omitting production topology |
| HA Prometheus replicas | Maintains scraping/queries when one instance fails | Doesn't protect against shared config errors or total history loss |
| Remote write | Pushes samples to external backend | Durability, retention, recovery depend on backend/lag/acks |
| Long-term object storage | Retains longer history under appropriate architecture | Does not automatically replace local TSDB restore if needed |

**HA is not a backup.** Two replicas can suffer identical config errors, retention sweeps, or regional outages; continuous replication alone does not give a historical point-in-time restore point.

**Remote write does not automatically replace backups.** You must verify the receiver actually stored data, backlogs weren't dropped, retention meets requirements, and a reliable query/restore workflow exists.

### 3.1. Minimum Failure Domains

A DR policy should ask:

- If a **process** dies, are disk/WAL intact?
- If a **PVC/volume** is lost, is the snapshot lost with it?
- If a **node/AZ/region** fails, does an off-region copy exist?
- If an operator accidentally deletes data, do object versioning/immutability exist?
- If credentials/keys are lost, can backups still be decrypted?
- If config/rules are misconfigured or deleted, do versioned copies exist in Git/backups?

No single mechanism handles every failure domain.

## 4. RPO and RTO: Defining With Evidence

**Recovery Point Objective (RPO)**: maximum acceptable data loss measured in time.

**Recovery Time Objective (RTO)**: target elapsed time to restore service functionality after an incident.

Example:

- Snapshot taken at **08:00**.
- Archive upload finishes and verifies at **08:12**.
- Live disk fails at **09:47**.
- Latest recoverable off-site copy holds samples up to roughly **08:00**.

Actual RPO is roughly **1 hour 47 minutes** from data timestamps, **not** 1 hour 35 minutes counted from the 08:12 upload completion. If the next snapshot failed or `skip_head=true` was used, RPO worsens further.

### 4.1. RPO Does Not Equal the Cron Schedule

An hourly cron job does not guarantee a 1-hour RPO because:

1. A job can fail silently.
2. Snapshot finishes yet upload fails.
3. Archive object is corrupted or checksum mismatches.
4. `skip_head=true` omits recent head data.
5. An older snapshot gets purged by retention before restoration.
6. Scrape/ingest already missed upstream data—snapshots cannot recreate unscraped samples.

**Effective recovery point** is the newest sample timestamp recoverable from a **verified off-site backup copy**, not when the HTTP API returned success.

### 4.2. Define Clearly When RTO Is Met

If the binary starts yet Grafana still lacks history and alerts remain broken, monitoring has not operationally recovered.

Example RTO definition:

> From incident declaration, within two hours a replacement Prometheus must start, historical data across the required window must be queryable, target scraping must resume, recording/alerting rules must load, and Grafana/Alertmanager integrations must be verified healthy.

Measure each milestone: locate backup, download, verify checksum, extract, start/replay, query, enable scrapes, and verify rules/dashboards/paging.

### 4.3. Sample Policy Table

| Attribute | Example target | Evidence |
| --- | --- | --- |
| Snapshot frequency | 60 minutes | Scheduler logs + API success |
| Archive upload | Within 15 minutes of snapshot | Object version, checksum |
| RPO | <= 90 minutes | Latest restored sample vs. incident time |
| RTO | <= 2 hours | Timestamped restore drill |
| Off-site retention | 14 days | Object lifecycle policy |
| Restore drill | Monthly | PASS/FAIL report, observed data loss |
| Ownership | Observability team | Owner, escalation, and audit logs |

Figures are illustrative, not default Prometheus SLAs.

## 5. Copy Methods and Their Risks

| Method | While server running? | Assessment |
| --- | --- | --- |
| **Admin TSDB Snapshot API** | Supported | **Preferred** for consistent capture |
| Filesystem/CSI volume snapshot | Possible at storage layer | Crash-consistency does not equal application-consistency |
| Stop Prometheus then cold-copy | Safe once fully stopped | Requires downtime; check path/version/WAL |
| Copy existing ULID blocks individually | Omits head, faces compaction/retention races | Poor choice for tight RPO |
| `cp -r` whole data directory while live | **Discouraged** | WAL/head/chunks mutate mid-copy, yielding skewed timestamps |
| Remote write to another backend | Runs continuously | Requires verifying durability and separate recovery |

Prometheus documentation recommends snapshots for backups. For file-based backups without snapshots, omitting `wal/`, `chunks_head/`, and `wbl/` keeps blocks more consistent, **at the cost of losing uncompacted data**. Never advertise that as a "zero-loss full TSDB backup".

### 5.1. Why Is Hot-Copying WAL Dangerous?

Suppose a copy runs from 10:00:00 to 10:04:00:

- `wal` is copied at T1.
- `chunks_head` is read at T2.
- Compaction builds a new block at T3 and removes old blocks.
- `index/meta.json` may be copied at T4.

These pieces represent different TSDB states. Such a copy may fail to open or lose recent samples. Never try to "patch" a consistent snapshot by copying live WAL files over it.

### 5.2. Snapshot API Alone Does Not Replace Off-Host Backups

Snapshots live inside the data directory; if the data disk fails before archiving/uploading, that snapshot disappears too. Treat **snapshot success → copy/upload → verify → retain** as one atomic workflow.

## 6. Admin API Snapshot: Endpoint, Flag, and Access Control

Prometheus exposes:

```http
POST /api/v1/admin/tsdb/snapshot
PUT  /api/v1/admin/tsdb/snapshot
```

Admin endpoints activate only when running with:

```text
--web.enable-admin-api
```

Because the Admin API also includes destructive TSDB endpoints like deleting series, **never expose this port publicly**. Production enablement requires formal approval, network policy/TLS/auth, least privilege, and audit logging.

### 6.1. Calling POST in a Test Environment

```bash
curl -fsS -X POST \
  'http://127.0.0.1:19090/api/v1/admin/tsdb/snapshot'
```

Sample response:

```json
{
  "status": "success",
  "data": {
    "name": "20261206T031500Z-3c928b4e66a0bf25"
  }
}
```

Prometheus generates the snapshot name. The directory is placed at:

```text
<storage.tsdb.path>/snapshots/<name>
```

### 6.2. `skip_head`: Recent Data Handling

Query parameter:

```text
skip_head=<bool>
```

By default snapshots can include uncompacted head data; invoke explicitly:

```bash
# Includes head; suited for tighter RPO requirements.
curl -fsS -X POST \
  'http://127.0.0.1:19090/api/v1/admin/tsdb/snapshot?skip_head=false'
```

```bash
# Only when losing head-only recent data is acceptable.
curl -fsS -X POST \
  'http://127.0.0.1:19090/api/v1/admin/tsdb/snapshot?skip_head=true'
```

With `skip_head=true`, the snapshot **deliberately omits samples residing only in the head**. Seeing a gap near the end upon restoration is not corruption. The exact gap depends on compaction, ingestion, and snapshot timing—do not assume it is always exactly 2 hours.

With `skip_head=false`, the API flushes head data into the snapshot, yet **cannot** guarantee samples arriving after the snapshot call or unscraped exporter data appear in the capture.

### 6.3. When the Endpoint Errors

| Symptom | What to check |
| --- | --- |
| HTTP 404/405 | Path, POST/PUT method, version, or reverse proxy |
| HTTP 403 | Auth/proxy policy or Admin API blocked |
| Endpoint missing | Is `--web.enable-admin-api` enabled on the target server? |
| HTTP 5xx | Prometheus logs, disk space, file permissions, TSDB errors |
| API succeeds yet snapshot dir absent | Are you inspecting the right `storage.tsdb.path`/container/PVC? |
| Snapshot dir exists yet upload fails | Backup workflow error, not Snapshot API |
| Disk full after multiple snapshots | Broken snapshot cleanup/retention; add headroom and manage archives |

Never use `GET` to create a snapshot. Never call the admin API on production just to "test if it works" without authorization.

## 7. Disk Space, Hard Links, and Snapshot Lifecycle

Snapshots can use hard links for immutable blocks to avoid immediately duplicating all bytes at capture time; however, head flushing and archiving still carry storage costs. Never assume snapshots are "free of disk usage".

A volume at 85% utilization can run out of space when:

- Head snapshotting writes new output.
- Archive staging sits on the same TSDB volume.
- Background compaction temporarily retains both source and new blocks.
- Stale uncleaned snapshots pin bytes past TSDB retention.
- WAL/head expands rapidly due to cardinality spikes.

### 7.1. Safe Processing Order

```mermaid
flowchart TD
    S["Create snapshot"] --> V["Verify snapshot dir and metadata"]
    V --> A["Archive/copy"]
    A --> U["Upload off-node"]
    U --> C["Checksum + catalog + verify object"]
    C --> T["Scheduled restore drill"]
    C --> D["Cleanup local snapshot per policy"]
```

Never delete a local snapshot before archiving finishes. Use locking/idempotency so overlapping backup jobs never delete each other's files.

### 7.2. Backup Retention Is Not Prometheus Retention

`storage.tsdb.retention.time` / `storage.tsdb.retention.size` controls the **live** TSDB, whereas off-site object storage needs its own lifecycle policy.

If live TSDB retention is 15 days while backups require 90 days, do not expect live retention to preserve object backups. Conversely, restoring a 90-day-old backup onto a server configured with 15-day retention will trigger background cleanup of the old data after startup. Configure restore tests with sufficiently long retention and clear historical goals.

## 8. Preparing an Isolated Linux Lab

All commands below are for **learners running in a lab**, not actions executed here. `/tmp/tsdb-backup-lab` is an example path.

### 8.1. Prerequisites

- Version-matched `prometheus` and `promtool` binaries.
- `curl`, `jq`, `tar`, `sha256sum`, `rsync` (depending on step).
- Free ports `127.0.0.1:19090` and `127.0.0.1:19091`.
- Sufficient disk for source TSDB, snapshot, archive, and restore.
- Read/write access to the lab directory; **never use a production data path**.

### 8.2. Create Fresh Directories Without Overwriting Existing Data

```bash
LAB="/tmp/tsdb-backup-lab"

test ! -e "$LAB" || {
  echo "Lab path already exists; choose another clean path" >&2
  exit 1
}

mkdir -p "$LAB/live" "$LAB/backup" "$LAB/stage" "$LAB/restored"
```

### 8.3. Self-Scraping Prometheus Config File

Create `$LAB/prometheus.yml`:

```yaml
global:
  scrape_interval: 15s
  scrape_timeout: 10s
  evaluation_interval: 30s

scrape_configs:
  - job_name: prometheus-tsdb-lab
    static_configs:
      - targets: ["127.0.0.1:19090"]
```

### 8.4. Validate and Start Lab Prometheus

```bash
promtool check config "$LAB/prometheus.yml"

prometheus \
  --config.file="$LAB/prometheus.yml" \
  --storage.tsdb.path="$LAB/live" \
  --storage.tsdb.retention.time=7d \
  --web.listen-address=127.0.0.1:19090 \
  --web.enable-admin-api
```

Run in the foreground in a lab terminal, never pointing at a data directory used by another Prometheus. Port binds strictly to loopback.

### 8.5. Verify Samples Before Backing Up

In a second terminal:

```bash
curl -fsS 'http://127.0.0.1:19090/-/ready'

curl -G -fsS 'http://127.0.0.1:19090/api/v1/query' \
  --data-urlencode 'query=up{job="prometheus-tsdb-lab"}'
```

Wait through several scrape cycles to accumulate samples, note the **UTC timestamp of observed data**, and save a few baseline responses. If samples are missing or `up=0`, troubleshoot config/port before taking a snapshot.

## 9. Creating a Snapshot and Extracting the Exact Directory From Response

### 9.1. Create One Snapshot Including Head

```bash
LAB="/tmp/tsdb-backup-lab"
PROM_URL="http://127.0.0.1:19090"
DATA_DIR="$LAB/live"

SNAP_NAME="$(
  curl -fsS -X POST \
    "$PROM_URL/api/v1/admin/tsdb/snapshot?skip_head=false" |
  jq -er '.data.name'
)"

SNAP_DIR="$DATA_DIR/snapshots/$SNAP_NAME"
test -d "$SNAP_DIR" || {
  echo "Snapshot directory not found" >&2
  exit 1
}

printf 'Snapshot: %s\n' "$SNAP_DIR"
```

`jq -er` ensures the script fails if no valid name is returned; production automation should also validate name formatting, prevent path traversal, and handle HTTP/JSON errors.

### 9.2. Check Minimum Files

```bash
find "$SNAP_DIR" -maxdepth 2 -type f -name meta.json -print
du -sh "$SNAP_DIR"
```

Block counts vary by retention, compaction, and head state. Never assume a snapshot always has exactly one or three blocks, and never treat file count as proof of data completeness.

### 9.3. Avoid Using the Wrong Path

Snapshots are written under Prometheus's `storage.tsdb.path`, **not necessarily** `./data` from your current shell directory. In containers or Kubernetes, archiving must access the **process's mounted volume**.

Never copy a random host directory assuming it holds TSDB data if container mounts point elsewhere.

## 10. Archiving, Checksumming, and Moving to Independent Storage

### 10.1. Archive the Snapshot, Not the Live TSDB

```bash
LAB="/tmp/tsdb-backup-lab"
BACKUP_DIR="$LAB/backup"
SNAP_PARENT="$LAB/live/snapshots"
ARCHIVE="$BACKUP_DIR/$SNAP_NAME.tar.gz"

test -d "$SNAP_PARENT/$SNAP_NAME" || exit 1

tar -C "$SNAP_PARENT" -czf "$ARCHIVE" "$SNAP_NAME"
```

This archives the **captured snapshot**, rather than hot-copying `wal/`/`chunks_head/` from a live TSDB.

In production, archive staging must sit **outside the TSDB volume** or within safely budgeted headroom. Keeping `$LAB/backup` on the same machine here is strictly for lab convenience.

### 10.2. Record Checksum

```bash
(
  cd "$BACKUP_DIR"
  sha256sum "$SNAP_NAME.tar.gz" > "$SNAP_NAME.tar.gz.sha256"
  sha256sum -c "$SNAP_NAME.tar.gz.sha256"
)
```

Expected output:

```text
<snapshot-name>.tar.gz: OK
```

The checksum proves the archive has not changed since hashing. It **does not prove** blocks inside are corruption-free or readable by Prometheus; a restore drill is required.

### 10.3. Upload to Storage Surviving Node/Volume Loss

Production requires a complete pipeline:

```text
snapshot → archive → checksum → encrypted upload
         → verify object exists and checksum matches
         → catalog manifest → local cleanup policy
```

The target destination should provide:

- Separate failure domain from live TSDB (different zone, region, or account as required).
- TLS in transit, encryption at rest, and verifiable key management.
- Versioning, immutability/WORM where appropriate, and retention lifecycle rules.
- Restricted backup write permissions; delete permissions separated from Prometheus runtime credentials.
- On-call access to backups and decryption keys per the DR runbook.
- Monitoring for upload failures, anomalous archive sizes, and backup age.

**A backup sitting in `data/snapshots/` or on the same disk does not survive node loss.**

## 11. Manifest: Documenting Exactly What Was Backed Up

Each backup should ship with a **manifest** beside the archive and checksum, rather than relying purely on a cron timestamp in the filename.

```yaml
schema_version: 1
backup_id: "prom-prod-east-20261206-0315"
source:
  cluster: "prod-east"
  replica: "prometheus-a"
  prometheus_version: "record-actual-version"
  tsdb_path: "/var/lib/prometheus"
snapshot:
  name: "20261206T031500Z-3c928b4e66a0bf25"
  skip_head: false
  snapshot_created_at_utc: "2026-12-06T03:15:00Z"
archive:
  object_key: "prometheus/prod-east/2026/12/06/snapshot.tar.gz"
  sha256: "replace-with-calculated-hash"
verification:
  archive_checksum_ok: true
  restore_tested_at_utc: null
  oldest_sample_time_utc: "measure-after-restore"
  newest_sample_time_utc: "measure-after-restore"
```

This is a metadata template; placeholders like `replace-...` or `measure-...` are **not measured outputs**.

### 11.1. Essential Metadata

- Prometheus version/build and TSDB-relevant feature flags.
- Snapshot API parameter `skip_head`.
- Source: cluster/replica/namespace and original data path.
- Snapshot creation timestamp, upload completion timestamp, and verification timestamp.
- Archive path/key, checksum, and archive size.
- Expected time range and a baseline metric/series for validation.
- Retention configuration and backup expiration date.
- Latest restore drill outcome plus measured RPO/RTO.
- Owner and escalation contact if the backup fails to read.

### 11.2. Why Do Data Timestamps Differ From Archive Timestamps?

An archive created at 12:00 may hold samples only up to 11:45 or earlier due to `skip_head`, ingestion lag, or restoring a snapshot captured earlier. Reporting RPO strictly from the archive upload filename is wrong. Query real samples inside the restored TSDB.

## 12. Snapshots Do Not Replace Config and Infrastructure Backups

A DR runbook must categorize all required artifacts:

| Artifacts | Backup source | When needed |
| --- | --- | --- |
| TSDB snapshot/backup | Snapshot + off-site archive | Restoring metric history |
| `prometheus.yml` | Git/versioned backup | Restoring scrape jobs, rule files, external labels |
| Rules | Git/Operator/Helm manifests | Restoring recording/alerting logic |
| File SD target inventories | Config/inventory repository | Letting targets be discovered |
| TLS/auth secrets | Secret manager/backup policy | Connecting to targets and remote write |
| Alertmanager config/state | Separate Alertmanager backup | Routing, silences, and notification state |
| Grafana dashboards/datasources | Grafana API provisioning / DB backup | Restoring UI and permissions |
| Kubernetes/PVC manifests | IaC/cluster recovery | Provisioning storage/Pods with right specs |
| Remote storage data | Respective backend policy | Querying history outside local Prometheus |

**Never place secrets inside public archives or READMEs.** Backups and restores should pull secrets securely from a secret manager.

## 13. Restore Principle: Never Overwrite a Running TSDB

Before every test:

1. Create a **fresh, empty data directory**.
2. Run **one** Prometheus process against that data directory.
3. Never extract an archive into production's `storage.tsdb.path`.
4. Never manually combine ULID folders from multiple backups/sources; time ranges may overlap.
5. Never copy live WAL/`chunks_head` into an already consistent snapshot.
6. Never use configs that scrape real targets or fire real alerts when merely testing historical data.
7. Check version compatibility, retention, and feature flags.
8. Never delete the old data source or backup until restoration is signed off.

**Treat the restore target as an independent database**, not a folder to "patch" in place.

### 13.1. Why Stop Any Process Before Replacing Data?

Prometheus holds a file lock and performs continuous background writes and compaction in the data directory. Swapping blocks underneath a live server risks severe corruption. Promoting restored data into production requires planned cutover downtime, replica replacement, or an appropriate storage workflow.

### 13.2. Restore Snapshot Contents, Not the Outer Wrapper Folder

In the lab, the archive extracts to:

```text
<snapshot-name>/
  <ULID-block-1>/
  <ULID-block-2>/
  ...
```

The **restored data directory** must receive the **ULID block directories from inside the snapshot**, rather than nesting `<snapshot-name>` under `restored/` and expecting Prometheus to discover blocks a level deeper.

### 13.3. Never Mix `snapshots/` Into the Data Root

The `snapshots` directory is simply where Prometheus creates captures. Never point a live TSDB path at a directory nesting snapshot names; copy the **snapshot's inner contents** cleanly into the new data root.

## 14. Restore Drill: Verifying the Archive Before Extraction

This assumes `SNAP_NAME` and the archive/checksum reside in `$LAB/backup`.

### 14.1. Verify Checksum at the Restore Destination

```bash
LAB="/tmp/tsdb-backup-lab"
BACKUP_DIR="$LAB/backup"

(
  cd "$BACKUP_DIR"
  sha256sum -c "$SNAP_NAME.tar.gz.sha256"
)
```

If checksum verification fails, **abort the restore** and select another backup. Never tweak a checksum manually to "make it pass".

In production, verify checksums on the **newly downloaded object** from off-site storage, not merely on the source staging copy.

### 14.2. List Archive Contents Before Extracting

```bash
tar -tzf "$BACKUP_DIR/$SNAP_NAME.tar.gz" | head -n 30
```

Confirm the top-level directory matches the snapshot name and contains ULID block directories. Never extract **untrusted** archives as root; `tar` files from unverified sources can carry dangerous paths or symlinks. Use sandboxed validation and restore only archives produced by your trusted pipeline.

### 14.3. Ensure a Clean Restore Directory

```bash
STAGE="$LAB/stage"
RESTORE_DATA="$LAB/restored"

test -d "$RESTORE_DATA" || exit 1
test -z "$(ls -A "$RESTORE_DATA")" || {
  echo "Restore destination is not empty" >&2
  exit 1
}
```

A non-empty destination might contain a previous restore drill. **Never wipe it automatically**; pick a fresh path to preserve safety and auditability.

### 14.4. Extract to Staging

```bash
tar -xzf "$BACKUP_DIR/$SNAP_NAME.tar.gz" -C "$STAGE"

test -d "$STAGE/$SNAP_NAME" || {
  echo "Extracted snapshot directory missing" >&2
  exit 1
}
```

### 14.5. Copy Snapshot Contents into the Target TSDB

```bash
rsync -a -- "$STAGE/$SNAP_NAME/" "$RESTORE_DATA/"
```

The trailing slash on `"$STAGE/$SNAP_NAME/"` is critical: it copies the **inner contents**, rather than nesting the snapshot-name directory itself.

Now `$RESTORE_DATA` holds the snapshot's ULID block folders, **free of hot WAL/`chunks_head` files from a live database**.

### 14.6. Never Edit Block Metadata to "Make It Fit"

Never change `minTime/maxTime` in `meta.json`, arbitrarily rename ULIDs, delete `index`, or modify chunks. If tooling reports a corrupted block, fall back to a good backup or run a specialized recovery workflow after preserving evidence.

## 15. Inspecting Blocks With `promtool` Before Startup

Prometheus provides `promtool tsdb list` to inspect blocks.

```bash
promtool tsdb list "$RESTORE_DATA"
```

Add `-r` for human-readable sizes if supported by your binary:

```bash
promtool tsdb list -r "$RESTORE_DATA"
```

### 15.1. What to Check

- Are ULID blocks listed, or is output unexpectedly empty?
- Do `minTime` and `maxTime` cover the window you need to recover?
- Do metadata/stats align reasonably with the snapshot manifest?
- Are there any errors reading blocks, index, or chunks?
- Are there unexpected overlapping block ranges?
- If the backup was meant to preserve very recent data, was the head actually snapshotted?

Do not treat `promtool tsdb list` as an absolute integrity check of **every sample**. It is a structural check; follow up by querying historical data via Prometheus.

### 15.2. Metadata Timestamps Are in Unix Milliseconds

`minTime/maxTime` fields in TSDB block metadata are in **milliseconds since Unix epoch**. Never confuse them with seconds from `time()` or HTTP API query timestamps. Convert units explicitly when comparing against UTC manifest timestamps.

### 15.3. Use the Blocks API When Needed

Supporting Prometheus versions expose:

```http
GET /api/v1/status/tsdb/blocks
```

Docs mark this endpoint **experimental**, meaning its schema may change. `promtool tsdb list` is handy for offline inspection of block folders. Never rely on an experimental API as the sole contract for long-term auditing.

## 16. Starting Test Prometheus Against Restored Data

To verify a snapshot, avoid scraping production or sending real alerts. Start an isolated Prometheus on port `19091` with minimal config pointing at `$RESTORE_DATA`.

### 16.1. Test Config That Collects No New Data

File `$LAB/restore.yml`:

```yaml
global:
  scrape_interval: 30s
  evaluation_interval: 30s

scrape_configs: []
```

This config:

- Avoids calling production exporters.
- Loads no production recording/alerting rules, preventing new series or unwanted alerts.
- Enables querying historical immutable blocks cleanly.
- Keeps snapshot data strictly separated from newly scraped samples.

### 16.2. Start Isolated Instance

```bash
promtool check config "$LAB/restore.yml"

prometheus \
  --config.file="$LAB/restore.yml" \
  --storage.tsdb.path="$RESTORE_DATA" \
  --storage.tsdb.retention.time=90d \
  --web.listen-address=127.0.0.1:19091
```

Here `90d` is an **example**, chosen so startup retention doesn't accidentally delete the historical blocks being tested. If the backup is older than 90 days or size retention is set, adjust accordingly. Keep the Admin API disabled on a read-only verification server.

**Never run two processes writing to `$RESTORE_DATA`.** If test Prometheus hits a lockfile or permission error, fix the root cause instead of deleting the lockfile on an active directory.

### 16.3. Readiness Does Not Prove Data Is Accurate

```bash
curl -fsS 'http://127.0.0.1:19091/-/ready'
```

This only verifies the HTTP server is ready. It proves nothing about metric/label/time-range completeness. Acceptance requires checking blocks and querying historical timestamps.

## 17. Verifying Restored Data With PromQL and HTTP API

### 17.1. Choose a Timestamp Containing Data

A snapshot captured yesterday has no samples for today. Querying at `now` returns empty due to lookback/staleness even though historical blocks are intact.

Pick a timestamp from the manifest/block metadata, e.g.:

```bash
RESTORE_URL="http://127.0.0.1:19091"
RECOVERED_TIME="2026-12-06T03:10:00Z"

curl -G -fsS "$RESTORE_URL/api/v1/query" \
  --data-urlencode 'query=up{job="prometheus-tsdb-lab"}' \
  --data-urlencode "time=$RECOVERED_TIME"
```

**Replace `RECOVERED_TIME` with an actual timestamp containing samples** in your restored dataset. The example timestamp isn't guaranteed to match your run.

### 17.2. Query Across a Range

```bash
curl -G -fsS "$RESTORE_URL/api/v1/query_range" \
  --data-urlencode 'query=up{job="prometheus-tsdb-lab"}' \
  --data-urlencode 'start=2026-12-06T03:00:00Z' \
  --data-urlencode 'end=2026-12-06T03:15:00Z' \
  --data-urlencode 'step=30s'
```

Successful responses require `status="success"` and `data.result` containing expected series—never check HTTP 200 alone. `result: []` can reflect mismatched time ranges/labels or genuinely missing data.

### 17.3. Verify Critical Metrics

Pick at least:

| Metric / Group | Check |
| --- | --- |
| `up{job="prometheus-tsdb-lab"}` | Self-scrape data existed up to snapshot time |
| `prometheus_tsdb_head_series` | Internal series metric has historical samples |
| `http_requests_total` | Real application Counter if included in backup |
| `http_request_duration_seconds_bucket` | Histogram buckets and `le` labels |
| Recording metric like `service:http_requests:rate5m` | Rules had already written outputs before snapshot |
| Labels `cluster`, `service`, `instance` | Match pre-outage scope |

If a metric was never instrumented at the source, it won't be in the backup; absence alone doesn't prove corruption. Compare against a **source baseline** collected pre-snapshot.

### 17.4. `rate` Queries Need Sufficient Samples

Example:

```promql
rate(http_requests_total{service="checkout"}[5m])
```

An instant query right at the leading edge of a block range may lack two samples in the 5-minute window and return empty. Verify raw counters at a valid timestamp first, then query `rate` across a window containing enough samples.

### 17.5. Compare Against Source at the Exact Same Timestamp

If the source lab Prometheus is still running, query the **same expression at the same evaluation timestamp** on ports 19090 and 19091. Never compare `now` on the live source (still ingesting) against the restored server (not ingesting).

```bash
T="2026-12-06T03:10:00Z"
Q='up{job="prometheus-tsdb-lab"}'

curl -G -fsS 'http://127.0.0.1:19090/api/v1/query' \
  --data-urlencode "query=$Q" \
  --data-urlencode "time=$T"

curl -G -fsS 'http://127.0.0.1:19091/api/v1/query' \
  --data-urlencode "query=$Q" \
  --data-urlencode "time=$T"
```

If source and restore use different versions/features, document any query-semantic differences. In HA setups, each replica scrapes at slightly different timestamps even for the same targets, so never require replica A's backup to match replica B sample-for-sample.

### 17.6. When Is Data Restoration Considered Complete?

- Test Prometheus starts with zero TSDB/block/index errors.
- `promtool tsdb list` shows expected time bounds.
- Instant/range historical queries return series and samples matching baseline.
- Critical counter/histogram/recorded metrics retain accurate labels.
- No gaps exceed accepted RPO limits.
- Restarting the test server (after clean shutdown) remains queryable.
- Manifest is updated with verification time and source backup ID.

**Only when all applicable checks pass should you record `RESTORE_DATA_PASS`.** This still represents a data-only restore if config, rules, and Alertmanager remain untested.

## 18. Measuring RPO and RTO From a Restore Drill

### 18.1. Empirical RPO

Suppose:

- Simulated incident: 10:00 UTC.
- Restored backup's latest sample from a steadily scraped canary metric: 09:05 UTC.
- Potential data loss gap: 55 minutes.

```text
Observed RPO = incident_time - latest_recoverable_sample_time
             = 10:00 - 09:05
             = 55 minutes
```

If the RPO target is 60 minutes, this passes. However, a low-traffic metric whose last sample happened to be old **is insufficient** to measure RPO; use a continuously scraped canary metric or inspect block coverage alongside scrape/ingest baselines.

### 18.2. Empirical RTO

| Milestone | Illustrative time |
| --- | --- |
| Simulated incident begins | 10:00 |
| Version-matched archive identified | 10:05 |
| Archive downloaded and checksum passed | 10:18 |
| Blocks extracted/copied | 10:30 |
| Prometheus ready and historical data queryable | 10:40 |
| Grafana/rules/alerts end-to-end tests passed | 11:10 |

If RTO defines **end-to-end monitoring restored**, the result here is **70 minutes**—not 40 minutes merely because the binary started at 10:40.

### 18.3. Comparing Against Targets

```text
RPO target: <= 60 minutes; observed: 55 minutes -> PASS
RTO target: <= 60 minutes; observed: 70 minutes -> FAIL
```

These are **simulated** figures. Failing an RTO target in a drill reveals concrete bottlenecks (slow downloads, missing permissions, missing binary, broken Grafana config) to improve—never a reason to hide results.

### 18.4. Clocks and Units

- TSDB metadata typically uses Unix milliseconds for `minTime/maxTime`.
- HTTP Query API accepts Unix seconds or RFC3339 timestamps.
- Record all DR milestones in UTC; if local time is noted, include the timezone explicitly.
- Never report RPO from archive file creation time if underlying samples stopped earlier.

## 19. Testing Controlled Failure Scenarios

A meaningful restore drill tests beyond the happy path:

| Scenario | Expected behavior |
| --- | --- |
| Off-site repository unreachable | Job reports FAIL and triggers escalation |
| Archive altered by one byte | Checksum FAILS; restore **aborts** |
| Snapshot used `skip_head=true` | Measured RPO accounts for missing head window |
| Prior backup version still usable | Fall back to older backup per runbook |
| Restore directory non-empty | Script halts without wiping automatically |
| Another Prometheus holds TSDB lock | Halts cleanly without deleting lock |
| Restore binary too old / incompatible | Halts and picks valid compatible version |
| Blocks present yet historical queries empty | Check time bounds, labels, and retention |
| Config/rules missing | Mark data-only; full-service RTO not yet met |
| Grafana datasource points to old server | Fix cutover before declaring completion |
| Lab sends alerts to production | Treat as environment isolation failure |
| Availability Zone lost | Off-site backup remains downloadable and restorable |

**Never simulate volume loss by deleting a production PVC or data directory.** Use a dedicated restore environment with source access revoked, or corrupt a **disposable test copy** with no real data.

### 19.1. Testing Missing or Corrupted Checksums

Clone a test archive, modify one byte in the clone, and confirm checksum verification fails. Never tamper with original archives or regenerate checksums to force a PASS. This tests your pipeline's corruption guardrails safely.

### 19.2. Testing Restore Directly From Off-Site Object Storage

Testing solely against local `snapshots/` on the Prometheus node leaves credentials, network transfer, and remote availability untested during node loss. True DR drills pull **from the independent backup store**.

## 20. Kubernetes: Prometheus PVCs and VolumeSnapshots

Prometheus StatefulSets/Operators normally mount TSDB on a PVC. Across Pod restarts, data survives if the PVC persists; if the PVC or underlying cloud volume is lost, local TSDB can be lost.

### 20.1. A PVC Is Not Automatically a Backup

A persistent PVC does not guarantee multi-version retention, protection from accidental deletion, or survivability if an availability zone goes down. Assess StorageClass, volume topology, reclaim policy, access controls, and cluster backup systems.

### 20.2. CSI VolumeSnapshots Differ From TSDB Snapshots

| Approach | Layer | What must be verified |
| --- | --- | --- |
| Prometheus TSDB Admin API | TSDB-aware | Whether head is included; copied off-site? |
| CSI VolumeSnapshot | Block/volume layer via CSI driver | Crash consistency, filesystem semantics, quiesce/WAL replay |
| Cloud disk snapshot | Storage provider | Failure domain, incremental mechanics, restore access |
| Object archive from TSDB snapshot | Backup controller | Checksums, encryption, immutability, restore permissions |

Never assume a **live CSI snapshot equals an application-consistent TSDB backup**. It may require quiescing/freezing and testing WAL replay on a cloned volume. When Prometheus-level consistency is desired, prefer the TSDB Admin API paired with off-site archiving.

### 20.3. Restoring onto a New PVC

Conceptual safe workflow:

1. Provision a new PVC solely for the restore test.
2. Transfer the immutable backup archive into staging or a test pod.
3. Verify checksums and extract matching TSDB directory layout.
4. Ensure no other writer shares that PVC/data directory.
5. Start test Prometheus configured not to scrape or alert production.
6. Query historical samples and compare against baseline.
7. Only after PASS should you schedule a separate production cutover.

**Never copy blocks into a PVC actively mounted read-write by live Prometheus.**

### 20.4. Filesystem Hosting TSDB

Prometheus docs warn NFS/EFS are unsupported as local TSDB filesystems due to POSIX compatibility and corruption risks. Using object storage or a network share as a **backup archive destination** is entirely different; never mount that network storage as a live data path.

## 21. Retention Can Purge Restored Data Immediately After Startup

Suppose a backup holds 60-day-old blocks while test Prometheus starts with 15-day retention. Time-based cleanup can delete those older blocks, making you think the backup lacked data.

A restore plan must document:

- Source and target time retention.
- Size retention if configured.
- Backup snapshot time bounds.
- Target disk capacity.
- Compaction behavior of the version used.
- Objective: live service restoration vs. historical audit querying.

### 21.1. When Both Time and Size Retention Exist

Prometheus deletes blocks based on whichever policy triggers first. Never configure a tiny `storage.tsdb.retention.size` when extracting a large historical archive.

### 21.2. Headroom for Compaction

Compaction can temporarily hold source blocks alongside a new output block. Never provision disk strictly equal to archive size or average TSDB size. Prometheus docs suggest sizing `retention.size` around **80–85% of disk capacity** to leave room for compaction/WAL/head, calibrated against real data.

## 22. Version, Feature Flags, and Sample Compatibility

Prometheus versions can differ in block/index formats, WAL encodings, native histograms, and out-of-order support.

**Never blindly downgrade** and open a TSDB snapshot produced by a newer release. Instead:

1. Record `prometheus --version` at the source.
2. Save build info, runtime flags, and manifests.
3. Restore using a tested, compatible Prometheus version.
4. Check startup logs and raw historical samples.
5. Verify critical histogram and recorded series.
6. Restart the test server once to ensure clean re-opening.
7. Keep the original archive immutable so you can re-test on another version if needed.

### 22.1. OpenMetrics Dumps Do Not Replace Snapshots

`promtool tsdb dump-openmetrics` has limitations representing native histograms and staleness markers. It does not faithfully preserve all sample types in every scenario. Never swap snapshot backups for text dumps merely for readability.

### 22.2. Backfill Is Not Snapshot Restoration

`promtool tsdb create-blocks-from ...` is built for historical data imports/backfilling and can generate overlapping blocks if misused. It does not handle restoring snapshot archives. Never randomly inject backfilled blocks into a live TSDB when you actually need a clean directory restore.

## 23. Monitoring the Backup Pipeline and Reliability

A backup system is unreliable if jobs fail silently. A backup controller can expose **custom metrics**, such as:

```text
prometheus_backup_last_success_timestamp_seconds{cluster="prod-east"} 1796527200
prometheus_backup_failure_total{cluster="prod-east",stage="upload"} 1
prometheus_backup_success_total{cluster="prod-east"} 42
prometheus_backup_archive_size_bytes{cluster="prod-east"} 987654321
prometheus_restore_drill_last_success_timestamp_seconds{cluster="prod-east"} 1796500000
```

These names are **illustrative custom designs**, not built-in Prometheus server metrics.

### 23.1. Age of Latest Successful Backup

```promql
time() - prometheus_backup_last_success_timestamp_seconds{
  cluster="prod-east"
}
```

Unit is **seconds**. For a 2-hour freshness target:

```promql
(
  time() - prometheus_backup_last_success_timestamp_seconds{
    cluster="prod-east"
  }
) > 7200
```

Update this metric **only after the off-site object passes verification**. If the metric is emitted solely from the failing Prometheus node, losing the node hides the signal—run independent monitoring against the backup repository too.

### 23.2. Counting Backup Failures

```promql
increase(prometheus_backup_failure_total{cluster="prod-east"}[24h])
```

Never treat an absent failure series as 0 errors; monitor the backup controller itself and expected scheduled runs.

### 23.3. What Must Never Become Metric Labels

Archive filenames, object keys, snapshot UUIDs, dynamic timestamps, and backup request IDs spawn unbounded series. Store them in **manifests/logs**, never as Prometheus time-series labels.

### 23.4. TSDB Self-Metrics to Watch

Depending on version, Prometheus exposes metrics for head series, appended samples, WAL, and compaction. Inspect `/metrics` on your live server before writing alerts:

- `prometheus_tsdb_head_series`.
- `prometheus_tsdb_head_samples_appended_total`.
- `prometheus_tsdb_compactions_failed_total`.
- `prometheus_tsdb_wal_corruptions_total`.
- Free disk space, inodes, and I/O latency via Node Exporter.

Never assume every release shares identical metric names and labelsets.

## 24. Production Runbook: Orchestrating an End-to-End Backup

A naïve "cron `curl` then `tar`" script easily produces false positives. Production backups require explicit state tracking, idempotency, audit logs, and reporting success only once the off-site copy verifies cleanly.

```mermaid
flowchart TD
    A["Scheduled backup"] --> B["Check lock + disk capacity"]
    B --> C["POST snapshot<br/>skip_head configured"]
    C --> D["Check API JSON + snapshot directory"]
    D --> E["Create archive outside TSDB volume"]
    E --> F["Create checksum + manifest"]
    F --> G["Upload encrypted off-node"]
    G --> H["Verify remote object/checksum"]
    H --> I["Record SUCCESS + timestamp"]
    I --> J["Cleanup only eligible snapshots"]
    C -->|failure| X["Mark FAILURE + alert operator"]
    D -->|failure| X
    E -->|failure| X
    G -->|failure| X
    H -->|failure| X
```

### 24.1. Mandatory Steps

1. Identify exact cluster/Prometheus replica, version, TSDB path, and retention.
2. Acquire a backup lock so concurrent jobs never collide.
3. Check free filesystem bytes/inodes, compaction state, and staging capacity.
4. Invoke Snapshot API with `skip_head` configured per policy.
5. Parse `status=success` and `data.name`; validate name and path before use.
6. Confirm snapshot directory exists with expected block metadata.
7. Archive/copy from the **snapshot**, never from the live writing data directory.
8. Generate checksum and manifest; retain both alongside source metadata.
9. Upload to independent storage using least-privilege credentials.
10. Re-read or verify server-side checksums per storage guarantees rather than trusting upload exit codes alone.
11. Only after Step 10 succeeds, update the "last successful backup" metric.
12. Clean up local snapshots strictly by verified list/retention without touching snapshots actively being copied.

### 24.2. Error Handling Rules

- Snapshot API fails: never mark success, never archive an older folder pretending it is new.
- Archive fails: keep source snapshot for bounded troubleshooting/retry rather than spawning endless retries.
- Upload fails: retry uploading the immutable archive/key after checking partial uploads rather than creating new snapshots that fill disk.
- Checksum mismatch: quarantine object, alert, and fall back to another backup.
- Cleanup fails: backup still counts as succeeded **if the remote object verified**, yet raise a disk-growth alert.
- Monitoring agent missing: never assume success simply because failure metrics stopped arriving.

### 24.3. Why Avoid Broad Cleanup Globs?

A privileged script running `rm -rf "$DATA_DIR/snapshots"/*` can wipe an active snapshot mid-copy or cause catastrophic damage if a variable is unset. Require an explicit list of expired snapshot IDs, job locking, confirmed off-site verification, and clear audit logging.

This lesson runs no real deletion commands: the goal is understanding safety principles before writing automation.

## 25. Production Recovery in Two Phases: Data First, Service Second

### Phase A — Verify Data

1. Pick the backup matching your recovery point and confirm decryption keys.
2. Download from off-site storage, verify checksum, and inspect manifest.
3. Provision a **fresh** volume/data path.
4. Extract/copy ULID blocks into the fresh root and inspect metadata.
5. Start test Prometheus with no-scrape/no-rules config on a separate port.
6. Query historical samples and compare against baseline.
7. Document actual RPO, gaps, and retention/version caveats.

### Phase B — Restore Monitoring Service

1. Restore config, service discovery, and rule files from verified version control.
2. Inject TLS/credentials from secret manager per policy.
3. Run `promtool check config` and `promtool check rules` on restored artifacts.
4. Deploy replacement instance / fresh PVC ensuring zero shared-writer paths.
5. Cut over Grafana datasources and endpoints under owner coordination.
6. Verify fresh target scrapes, `up`, recording rules, and alerting rules.
7. Verify Alertmanager routing/notifications don't duplicate or misroute.
8. If remote write is configured, check queues and backend connectivity separately.
9. Record end-to-end completion timestamp for RTO.
10. Keep the original backup archive immutable per post-incident policy.

### 25.1. Never Boot a Restored Instance Straight Into Production Config

An unverified restored server can immediately double-scrape live targets, fire stale/spurious alerts, push duplicate remote-write streams, or get selected as a live datasource prematurely. Separating **data-only validation** from **service cutover** sharply lowers risk.

### 25.2. Alertmanager Is Not Restored From TSDB Backups

Silences, routing configs, and notification states live in Alertmanager, not Prometheus TSDB blocks. Back up and drill Alertmanager separately when operational continuity requires preserving those states.

## 26. Typical Failure Case: Backup Reports Success Yet RPO Fails

Timeline:

| Time | Event |
| --- | --- |
| 01:00 | Last block finishes compaction |
| 02:20 | Backup job calls snapshot with `skip_head=true` |
| 02:30 | Archive uploaded, checksum PASSED |
| 02:45 | Live disk fails |
| 03:30 | Restore opens historical blocks cleanly |

The backup controller reported "Success" and test Prometheus started cleanly—yet all head data after the last block up to snapshot time was excluded.

### 26.1. Proper Investigation

- Check `skip_head` in the manifest.
- Compare latest restored sample timestamp against snapshot timestamp.
- Check block bounds, head compaction schedule, and failure timestamp.
- Do not blame corruption on a consistent archive that was **explicitly configured to skip head**.
- Re-evaluate RPO policy and switch to `skip_head=false` when retaining recent data is mandatory.

### 26.2. Operational Lesson

**Integrity** and **temporal completeness** are two different criteria. A matching hash does not prove a backup satisfies RPO.

## 27. Scenario: Restore Passes Yet Grafana Shows Blank Panels

Facts:

- `promtool tsdb list` shows valid blocks.
- `/api/v1/query?time=<historical>` returns historical samples.
- Production Grafana dashboard still displays `No data`.

Possible reasons:

- Grafana still points to the old Prometheus endpoint.
- Panels query "Last 1h", whereas the backup ends yesterday.
- `cluster`/`service` template variables don't match historical labels.
- Recording metrics used by the dashboard didn't exist yet when the snapshot was taken.
- Current `external_labels` differ from labels stored inside raw samples.
- Reverse proxy/auth blocks Grafana from reaching the restored server.

### 27.1. How to Check

Copy the **exact expression and timestamp** from Query Inspector and run it directly against the restored Prometheus endpoint. Check datasource URL, time range, label selectors, query step, and HTTP errors. Never rewrite TSDB block metadata just to make Grafana "find" old data.

## 28. Troubleshooting Matrix

| Symptom | Common cause | Remediation |
| --- | --- | --- |
| Snapshot existed yet vanished with node | Kept on the same volume | Add off-site copy to workflow |
| Snapshot API HTTP 404 | Admin API disabled, wrong path/proxy | Check version/flags and security |
| Snapshot succeeded, archive missing | Copied wrong path, job interrupted | Parse `data.name`, validate archive |
| RPO too large | Infrequent backups, failed uploads, `skip_head=true` | Measure RPO, adjust schedule/head policy |
| Backup file present yet hash mismatches | Corrupted archive or incomplete transfer | Halt restore, choose another backup |
| Restored server sees zero blocks | Nested snapshot wrapper directory one level deep | Place ULID folders directly at data root |
| Restore startup lock error | Another writer uses the data path | Stop/switch path; never blindly delete lock |
| Restore shows overlapping blocks | Mixed multiple snapshots or replicas | Restore cleanly from one source |
| Old data vanishes right after startup | Target retention too short | Set sufficiently long retention |
| No data at current time | Historical snapshot, not scraping live | Query past timestamps inside snapshot |
| Raw metric exists yet `rate` is empty | Window lacks enough samples | Verify raw points and pick suitable window |
| Missing recording metric | Rule hadn't run before snapshot | Compare against baseline/release timeline |
| Native histogram query fails | Incompatible version/sample type | Restore with matching binary, test thoroughly |
| Missing Grafana dashboards | TSDB backup excludes Grafana | Back up Grafana config/DB separately |
| Missing Alertmanager silences | TSDB backup excludes Alertmanager state | Separate Alertmanager backup policy |
| Backup metrics missing | Controller down or co-hosted on dead source | Independent backup monitoring |
| Disk fills up during `tar` | Archive staging on TSDB volume | Isolate staging, check free space first |
| RTO misses target | Slow download/decrypt/unpack, missing configs | Full-scope drills, optimize restore path |
| Weak security | Public Admin API or exposed backup keys | TLS/auth/least privilege/immutability |
| Only one backup archive retained | No rollback before a bad point | Versioned retention/lifecycle |

## 29. Recovery Testing Checklist

### 29.1. Before Backup

- [ ] Owner and RPO/RTO targets clearly defined.
- [ ] Source Prometheus build/version and TSDB path verified.
- [ ] `skip_head` setting explicit and loss of recent head data understood.
- [ ] Admin API enabled strictly within authorized and secured boundaries.
- [ ] Volume has adequate free space/inodes/IOPS for snapshots and compaction.
- [ ] Backup controller enforces locking, timeouts, retries, and failure policies.
- [ ] Destination sits in an independent failure domain with encryption and retention.
- [ ] Baseline metric/time range recorded for post-restore validation.

### 29.2. After Snapshot, Before Marking Success

- [ ] HTTP API returned `status=success` and valid `data.name`.
- [ ] Snapshot directory holds expected block metadata.
- [ ] Archive created from the snapshot, never hot WAL files.
- [ ] Checksum hash recorded and verified.
- [ ] Off-node/off-volume upload completed and object readable.
- [ ] Re-downloaded/remote checksum verified against local hash.
- [ ] Manifest includes source, version, `skip_head`, timestamps, hash, and remote key.
- [ ] Backup age/`last_success` metric updates **only once remote verification passes**.
- [ ] Local snapshot cleaned up per retention without affecting active jobs.

### 29.3. During Restore Drill

- [ ] Backup pulled from the **remote repository**, not merely a local `snapshots/` folder.
- [ ] Restore runs on a separate host/PVC with an empty data directory.
- [ ] No other Prometheus instance writes to that path.
- [ ] Archive checksum and internal layout verified.
- [ ] Binary version and retention configured appropriately.
- [ ] `promtool tsdb list` confirms blocks and time bounds.
- [ ] Test Prometheus is ready without scraping or paging production.
- [ ] Historical PromQL queries return real samples at target timestamps.
- [ ] Key labels, raw counters, histograms, and recording series match baseline.
- [ ] RPO measured from latest recoverable sample; RTO measured to full defined scope.
- [ ] Observed gaps and false assumptions documented.

### 29.4. After Restore Drill

- [ ] PASS/FAIL report filed with timestamp/log/query evidence.
- [ ] Clearly labeled data-only PASS vs. end-to-end service PASS.
- [ ] Owner assigned to update runbook for any failed checks.
- [ ] Source backup remains intact and immutable.
- [ ] Test environment cleaned up safely per policy.
- [ ] Next scheduled restore drill assigned an owner.

## 30. Practice Exercises

**Exercise 1 — RPO.** Snapshot taken at 08:00, upload finished 08:30, outage occurred 09:10, latest recoverable sample is 07:50. What is the RPO?

*Answer:* `09:10 − 07:50 =` **80 minutes**, not 40 minutes counted from upload time.

**Exercise 2 — Completeness.** A `skip_head=true` snapshot restores historical blocks yet misses the newest 75 minutes. Is the file corrupted?

*Answer:* Not necessarily. That is the direct consequence of skipping the head; measure the block/head gap and check RPO alignment.

**Exercise 3 — Off-site.** Nightly snapshots stay on the same PV as Prometheus. Does that provide DR against losing the PV?

*Answer:* No; losing the PV destroys the snapshots too. Copy them to a separate failure domain.

**Exercise 4 — Restore path.** An archive contains `snapshot-name/ULID/meta.json`. Extracting it to `data/snapshot-name/ULID`—is that valid?

*Answer:* No. The data root must contain ULID block directories directly, without nesting the snapshot name.

**Exercise 5 — Integrity.** SHA256 matches, yet an older Prometheus binary fails to read the blocks. Can you declare restore PASS?

*Answer:* No. Checksums prove only identical bytes; version compatibility and historical queries are mandatory.

**Exercise 6 — Retention.** A 45-day-old backup is restored onto a server with `retention=15d`. What is the risk?

*Answer:* Older blocks may be purged immediately as expired. Configure an appropriate test retention.

**Exercise 7 — RTO.** Test server is ready after 20 minutes, while Grafana/rules/alerts finish restoring at 75 minutes. If RTO covers full monitoring service, what do you report?

*Answer:* 75 minutes, not 20 minutes.

**Exercise 8 — HA.** An operator plans to merge blocks from two Prometheus replicas into a live TSDB to fill gaps.

*Answer:* Unsafe without specialized tooling: risks time overlaps, label conflicts, and dual writes. Restore each source independently or query via an appropriate HA layer.

**Exercise 9 — No data.** Querying `time=now` against yesterday's restore returns empty. Is the backup broken?

*Answer:* Not yet proven. Query timestamps inside the snapshot's range and compare against baseline.

**Exercise 10 — Backup workflow.** Snapshot API passes, `tar` passes, upload fails. Backup status?

*Answer:* **FAILED** or incomplete; never mark unverified off-node backups successful.

## 31. Review and Interview Questions

**Q1.** What endpoint creates a Prometheus snapshot?

*Answer:* `POST /api/v1/admin/tsdb/snapshot` (PUT also supported depending on version); requires `--web.enable-admin-api`.

**Q2.** Where are snapshots created?

*Answer:* `<storage.tsdb.path>/snapshots/<name>` on the Prometheus filesystem.

**Q3.** What is the WAL used for?

*Answer:* Crash recovery of the head when the disk survives; it is not an off-site backup.

**Q4.** Why not copy `wal/` while the server is live?

*Answer:* WAL/head/compaction mutate mid-copy, yielding an inconsistent capture.

**Q5.** What effect does `skip_head=true` have?

*Answer:* Omits samples residing solely in the head, typically dropping the newest data.

**Q6.** Does SHA256 passing suffice to certify TSDB restoration?

*Answer:* No. You must boot a compatible Prometheus binary and query historical data.

**Q7.** Is restoring directly into a running TSDB path safe?

*Answer:* No. Use a clean new directory with a single writer.

**Q8.** Why shouldn't you query `now` when testing an older backup?

*Answer:* Backups hold no live samples at current time; query historical timestamps covered by the snapshot.

**Q9.** How does RPO differ from RTO?

*Answer:* RPO measures maximum tolerable data loss; RTO measures time to restore operational functionality.

**Q10.** Does remote write fully replace snapshot backups?

*Answer:* Not automatically; you must verify receiver durability, lag, retention, and recovery paths.

**Q11.** Does a CSI VolumeSnapshot guarantee application consistency for Prometheus?

*Answer:* No; verify the driver, consistency/WAL replay, and test restores.

**Q12.** Why verify retention settings after restoring?

*Answer:* Expired older blocks can be pruned immediately after startup if retention is too short.

**Q13.** Do TSDB snapshots include Alertmanager silences?

*Answer:* No; back up Alertmanager state separately.

**Q14.** Does `promtool tsdb list` replace PromQL validation?

*Answer:* No. It checks block metadata, yet does not verify every sample or query works.

**Q15.** Is a restore drill reading only from the source node sufficient for DR validation?

*Answer:* No; always pull from the off-node backup repository.

**Q16.** Why shouldn't a backup job put snapshot UUIDs into metric labels?

*Answer:* It inflates cardinality on every run; store backup IDs in manifests/logs instead.

**Q17.** Is a data-only restore enough to resume on-call paging?

*Answer:* Not yet; config, rules, Alertmanager, and datasources must also be restored and tested end-to-end.

**Q18.** Should all local snapshots be deleted immediately after running `tar`?

*Answer:* No, not before the remote object is verified; clean up per policy without deleting snapshots still in use.

## 32. Conclusion

1. **TSDB snapshots** via the Admin API produce consistent captures for backup, yet snapshots inside `data/snapshots` **do not** survive loss of that volume.
2. **`skip_head=false`** includes head data in the snapshot; `skip_head=true` omits uncompacted samples, impacting RPO.
3. **True backups** require archiving/copying to an independent failure domain with checksums, manifests, encryption/retention, and DR accessibility.
4. **Restore drills** must pull from the remote store, open on a fresh TSDB path, query historical samples, and measure empirical RPO/RTO.
5. **Never hot-copy WAL/head**, arbitrarily merge blocks across replicas, or allow two Prometheus writers on one data directory.
6. **Retention, disk headroom, and versions/features** can purge restored data or block startup; verify all three beforehand.
7. **TSDB backups exclude config/rules/Grafana/Alertmanager**, so end-to-end DR requires separate policies per component.
8. **HA, remote write, and persistent PVCs** add resilience yet never replace off-site backups and restore testing.
9. **Measure backup success at the remote destination**, tracking backup age, failure stages, and restore drill dates; missing metrics can also signal backup failures.
10. **Close incidents only once required SLIs, metrics, dashboards, rules, and notifications are verified**, not merely when the binary starts.

### Official References

- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB layout, WAL/head, snapshot recommendations, compaction, retention, and filesystem caveats.
- [Prometheus — HTTP API (TSDB Admin Snapshot)](https://prometheus.io/docs/prometheus/latest/querying/api/#snapshot): snapshot endpoint, `skip_head`, and enabling the Admin API.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): instant/range queries, `buildinfo`, and TSDB blocks status.
- [Prometheus — Command line: prometheus](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): TSDB path, retention, and web admin flags.
- [Prometheus — Command line: promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `promtool tsdb list`, config/rule checks, and offline inspection.
- [Prometheus — Querying basics](https://prometheus.io/docs/prometheus/latest/querying/basics/): timestamps, lookback, and instant/range vectors.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `time`, `rate`, and series inspection functions.
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): queue/lag/durability considerations at the source.
- [Prometheus — Security](https://prometheus.io/docs/operating/security/): securing endpoints, secrets, and operator permissions.
