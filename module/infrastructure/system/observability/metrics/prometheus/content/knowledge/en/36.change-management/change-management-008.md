# Backing Up Before Storage Changes and Preparing Rollback Plans

## 1. Real-World Problem: One Storage Change Can Destroy Your Entire Metric History

Within the **OBSERVABILITY_METRICS_PROMETHEUS** module, Prometheus collects time series from exporters via scraping, service discovery, and relabeling, writes them to **TSDB**, evaluates PromQL and recording/alerting rules, visualizes them in Grafana, and optionally forwards data to remote storage. When modifying retention, TSDB paths, PVCs/StorageClasses, the WAL, compaction settings, or upgrading server versions, the risk is not just that a Pod fails to start: **deleted historical samples may be impossible to regenerate**.

For instance, on deployment day an engineer cuts retention from 30 days to 7 days to save cost, then discovers an audit system still requires 30 days of metrics. Rolling the YAML back to 30 days **does not recreate** the 23 days of data already purged by retention cleanup. Another case: migrating a data directory by copying files while Prometheus is actively writing to the WAL; the result can be inconsistent or missing head data, even though the new directory contains valid block files.

**Core principle:** before any change capable of deleting, converting, or cutting off access to data, prepare a **restorable and tested backup**, alongside a **rollback plan that explicitly defines service recovery, data recovery, and RPO/RTO limits**.

### Learning Outcomes

After completing this lesson, learners will be able to:

1. Distinguish TSDB snapshots, offsite backups, VolumeSnapshots, offline copies, and remote storage.
2. Explain data stored in blocks, head, WAL, and `chunks_head`, plus the effects of compaction and retention.
3. Build a risk assessment for retention changes, PVC expansion/migration, `--storage.tsdb.path` moves, and Prometheus upgrades.
4. Select the right backup method and consistency strategy per failure domain.
5. Collect backup evidence: time range, manifest, checksums, tool/version, and restore tests.
6. Practice restoring in **staging with a new data directory** without touching the running TSDB.
7. Draft a rollback runbook specifying RPO/RTO, stop conditions, owners, permissions, and data validation.
8. Explain why rolling back configuration does not equate to restoring historical data.

> **Safety scope:** CLI/YAML examples apply strictly to **authorized lab/staging environments**, except read-only status commands. Never independently enable the Prometheus Admin API in production, delete or move WAL/blocks, modify PVCs/StatefulSets/retention, or run a restore into a volume currently mounted by Prometheus. Require change approval and an off-volume backup before live storage operations.

## 2. Data and Backup Boundary Diagram

```mermaid
flowchart LR
  E["Exporter / OTLP source"] --> P["Prometheus server"]
  P -->|"append"| H["Head + WAL + chunks_head"]
  H -->|"compaction"| B["TSDB immutable blocks"]
  P -->|"Remote Write"| R["Remote backend"]
  B -->|"TSDB snapshot"| S["Snapshot directory"]
  H -->|"head materialization (if selected)"| S
  S -->|"verified transfer"| O["Off-volume, encrypted backup"]
  O -->|"restore into NEW TSDB directory"| T["Isolated restore test"]
  R -->|"independent backup policy"| RO["Remote backend backup"]
```

**Key distinction:** a snapshot inside the same PVC **is not yet a backup resilient to PVC loss or failure**. Remote Write **does not automatically act as a local TSDB recovery copy**: the receiver has different retention, labels, deduplication, queue lag, data gaps, and read/backfill APIs.

## 3. Six Concepts Commonly Lumped Together as "Backup"

| Concept | Meaning | Limitation |
| --- | --- | --- |
| **TSDB Snapshot** | Structured Prometheus point-in-time capture via the snapshot API | Resides inside the same data directory by default |
| **Offline file-level backup** | Full copy of TSDB after the process stops cleanly | Requires downtime; still requires verify/restore |
| **CSI VolumeSnapshot** | Volume/PVC-level capture provided by the CSI driver | May be only crash-consistent |
| **Offsite backup** | Data transferred to another failure domain with separate retention and access controls | Useful only if it can actually be restored |
| **HA replica** | Another Prometheus scraping the same targets | Does not protect against data deletion, bugs, or bad config pushed to both |
| **Remote Write** | Forwards samples to another backend | Does not guarantee every sample arrived or enable restoring local TSDB blocks verbatim |

**Rollback** reverts configuration or deployment revisions, whereas **restore** recovers data. Some changes only require binary/YAML rollback, whereas changes that delete blocks usually require a **restore** and still incur an RPO gap.

## 4. RPO, RTO, and PITR Must Be Defined Before Any Change

- **RPO (Recovery Point Objective):** maximum acceptable data loss—for example, 5 minutes of samples.
- **RTO (Recovery Time Objective):** maximum time to restore querying, scraping, and alerting—for example, 30 minutes.
- **PITR (Point-in-Time Recovery):** restoring an exact historical point in time; **not provided by default** merely by taking a TSDB snapshot.
- **Retention:** the history window Prometheus *targets keeping*, not a backup guarantee or recovery commitment.

### Example

```text
Change window: 14:00–15:00
Snapshot finished: 13:50
Failure detected: 14:35

Restore from 13:50 snapshot:
  RPO exposure: up to ~45 minutes of data not yet in the backup
  RTO: depends on copy/verify/startup/WAL replay/query validations
```

If scraping continued between 13:50 and 14:35 and recent samples must be preserved, you need a separate strategy: HA, a remote backend, valid backfill, or a fresher consistent backup. Never promise "zero data loss" by simply rolling back an image 45 minutes later.

## 5. TSDB On-Disk Layout: Know What Component You Are Backing Up

A typical Prometheus data directory:

```text
/prometheus/
  01H...A/                 # Block directory (ULID)
    chunks/
    index
    meta.json
    tombstones
  01H...B/                 # Another block
  wal/
    000000001
    checkpoint.00000000/
  chunks_head/
  wbl/                     # If the version includes/uses it
  snapshots/
    20261206T033000Z-.../  # Snapshot created inside data dir
  lock
```

**Not every version includes `wbl/` or shares the exact same layout.** Blocks store persisted chunks, indexes, and timestamps. The head holds newly ingested data in RAM plus memory-mapped head chunks and the WAL for crash recovery. TSDB uses a lock file to stop multiple processes from unsafely opening the same data directory simultaneously.

### Per-Component Risks

| Component | Risk if copied arbitrarily while live |
| --- | --- |
| Block ULID dirs | Compaction or retention may replace/delete a block mid-copy |
| WAL/checkpoints | Actively written, truncated, or checkpointed; copy may mismatch the head |
| `chunks_head/` | Memory-mapped files with live writes tied to WAL/head recovery |
| `wbl/` | Behavior depends on TSDB, native histograms, and Prometheus version |
| `snapshots/` | Snapshots consume extra space **on the same volume** |
| `lock` | Must not be copied as data to restore into a running process |

Source: [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/).

## 6. Why Prometheus Recommends Snapshots Instead of Copying a Running Data Directory

In its storage documentation, Prometheus **recommends snapshots for backups**. Backing up without a snapshot risks missing samples still sitting in the head/WAL; meanwhile, restoring a backup that omits `wal/`, `chunks_head/`, and `wbl/` may yield a cleaner set of persistent blocks while **losing the most recent uncompacted data**.

### Different Cases

1. **TSDB snapshot API with head:** attempts to materialize head data into the snapshot at capture time; suitable when near-complete recent samples are needed.
2. **Snapshot with `skip_head=true`:** omits data present only in the head, cutting cost/duration at the expense of a **larger RPO**.
3. **Live filesystem copy:** no snapshot or quiescing; provides zero application-consistency guarantee.
4. **Cold copy after graceful stop:** can copy WAL/head/block files cleanly while writes are stopped, but still requires version checks and a real restore test.
5. **Live CSI snapshot:** block/device-level consistency depending on the CSI driver; does not automatically guarantee **Prometheus-level consistency**.

**Never equate "copy succeeded" with "restore boots and serves valid queries."**

## 7. Storage Changes Requiring a Backup and Rollback Plan First

| Change | Suggested Risk Level | Data-Loss Risk |
| --- | --- | --- |
| Reduce retention time/size | High/Critical | Old blocks deleted; rolling back retention will not recreate them |
| Change `--storage.tsdb.path` | High | Wrong mount/path/permissions; data appears missing |
| Move data across PVC/node/StorageClass | High/Critical | Inconsistent copy, data gap, attach/mount failure |
| Upgrade Prometheus major version | High | TSDB/WAL format compatibility and downgrade risk |
| Toggle WAL compression / native histogram flag | High | Downgrade compatibility and format shifts |
| Change Remote Write / Thanos sidecar / retention | High | Local vs. remote coverage and shipper gaps |
| PVC expansion | Medium/High | Resize failure/quota/CSI issues; cannot trivially shrink afterward |
| Cut retention to free disk in an emergency | Critical when near full | Early data deletion; compaction itself still consumes temporary space |
| Reset/delete corrupt block or WAL to fix startup | Critical | Permanent loss of the deleted time range |
| Change PVC `reclaimPolicy` / `deletionPolicy` | High/Critical | Can destroy volumes or underlying snapshots |

Risk levels are **review templates** and must be calibrated against production SLOs, compliance rules, retention obligations, and HA architecture.

## 8. Retention Is Not a Backup: Time and Size Limits Both Apply

Prometheus supports both **time-based** and **size-based** retention. When both are set, whichever limit hits first can cause older data to be deleted sooner. Only persistent blocks are removed to honor size retention; the WAL, head, and temporary compaction files still occupy disk.

### Check Configuration Style Against Your Version

Long-standing deployments typically use flags:

```text
--storage.tsdb.retention.time=30d
--storage.tsdb.retention.size=200GB
```

Newer versions support configuring `storage.tsdb.retention` directly in YAML while deprecating flags. **Never drop a new YAML snippet blindly onto an older binary**; verify `prometheus --version`, `--help`, and the [configuration reference](https://prometheus.io/docs/prometheus/latest/configuration/configuration/).

```yaml
# Illustrative sample for binaries supporting storage.tsdb.retention.
storage:
  tsdb:
    retention:
      time: 30d
      size: 200GB
```

**Lowering retention and rolling back later does not restore deleted blocks.** Retention changes therefore carry data-loss risk and require a verified, restorable pre-change backup.

## 9. Capacity Sizing Must Include Head, WAL, and Compaction Peaks

A rough estimate:

\[
\mathrm{disk}_{\mathrm{blocks}}\approx
\mathrm{retention\_seconds}\times
\mathrm{samples\_per\_second}\times
\mathrm{bytes\_per\_sample}.
\]

Prometheus references roughly **1–2 bytes per sample** on average for block compression, yet that is **not** an exact disk forecast: labels/indexes, series churn, native histograms, metadata, WAL/head, snapshots, and compaction overhead can shift actual usage sharply.

### Sizing Example

```text
Samples appended/s:        50,000
Retention:                 30 days = 2,592,000 seconds
Assumption:                1.5 bytes/sample

Block data estimate:
  50,000 × 2,592,000 × 1.5
  ≈ 194,400,000,000 bytes ≈ 181 GiB

Excludes WAL, head, index overhead, snapshots, and compaction peaks.
```

According to the storage documentation, sizing retention at **roughly 80–85% of PVC capacity or less** leaves headroom so compaction can hold source and destination blocks concurrently. This is an **operational rule of thumb**, not a guarantee for arbitrary workloads. <https://prometheus.io/docs/prometheus/latest/storage/>.

## 10. Snapshots Also Require Disk Headroom and an Off-PVC Move Plan

```text
Existing TSDB blocks:      200 GiB
Available PVC free:         40 GiB
Snapshot materialization:   variable
Additional head block:      variable
External transfer buffer:   variable
Compaction peak:            variable
```

A snapshot created in `<data-dir>/snapshots/` may rely on hardlinks, copy-on-write, or block copies depending on implementation and filesystem, so **never assume it costs zero space**. Incoming head writes and how the snapshot is streamed out can push a tight volume to capacity.

Before creating a snapshot:

1. Check `df`/PVC free space and backup destination capacity.
2. Check active compaction, WAL size, and ingestion rate.
3. Schedule the change window outside heavy full compaction and retention sweeps.
4. Watch block, WAL, head, and volume usage during the snapshot.
5. Copy the snapshot to **storage outside the failure domain** before the change.
6. Verify checksums and a restore test before counting the snapshot as a backup.

**Never delete older snapshots that lack immutable backup protection just to free space for a new snapshot.**

## 11. Defining Success for a Storage Change

A change is not "complete" just because the Pod shows Running:

| Layer | Criterion |
| --- | --- |
| Process | Prometheus `/-/ready` succeeds with zero crash loops |
| Scrape | Expected targets discovered; `up` and scraped sample counts healthy |
| Recent data | Canary metrics and business-critical series receive fresh samples |
| Historical data | 1h/24h/7d/retention-boundary queries match baseline |
| TSDB integrity | Logs show zero corruption/WAL replay failures; block time ranges valid |
| Rules | Recording/alerting rules loaded with zero evaluation failures |
| Remote | Remote write queue and backend visibility healthy, if applicable |
| Storage | PVC/disk headroom intact, compaction steady, zero unexpected block deletions |
| Audit | Backup manifest, restore evidence, and config/image digests match approval |

If `up=1` holds while 30 days of history vanished or recording rules report No Data, the change **has failed**.

## 12. Pre-Backup Change Plan: Seven Mandatory Questions

1. **What is changing?** Retention, TSDB path, PVC size, CSI driver, binary, or remote path.
2. **Which data matters?** 24h, 7d, 30d, audit/compliance history, exemplars/histograms.
3. **What downtime is acceptable?** RTO and scrape/alert continuity requirements.
4. **What data loss is acceptable?** RPO and the potential gap between snapshot and failure.
5. **Where does the backup live?** Same PVC or off-volume/cross-region, with encryption and restore access?
6. **Who approves and who restores?** Platform owner, service owner, security/storage admin, on-call.
7. **How will rollback success be proven?** Historical queries, canary timestamps, labels/rules/Alertmanager/remote path.

Any change lacking clear answers to at least questions 3–5 **must not proceed if it carries data-deletion risk**.

## 13. Preflight: Verify Actual Configuration and Version Before Changing Anything

**Never guess flags from Helm values or a README.** An Operator deployment can translate values into different command-line arguments; newer runtimes move storage settings from legacy flags into config YAML.

### Read-Only Status Checks (Lab / Authorized Endpoints)

```bash
# Toolset binary version in an authorized environment.
promtool --version

# Read-only GET endpoints when access is granted.
curl -fsS http://127.0.0.1:9090/-/ready
curl -fsS http://127.0.0.1:9090/api/v1/status/buildinfo
curl -fsS http://127.0.0.1:9090/api/v1/status/flags
curl -fsS http://127.0.0.1:9090/api/v1/status/runtimeinfo
```

`/api/v1/status/config` can expose topology, remote URLs, and sensitive settings: **never paste raw responses into public PRs or logs**. Sanitize and hash artifacts per security policy when archiving evidence.

### Fields to Record

| Category | Examples |
| --- | --- |
| Version | Prometheus binary digest, Operator/chart version |
| Runtime | `storage.tsdb.path`, retention time/size, WAL compression |
| Resource | CPU/RAM, PVC size, StorageClass, `reclaimPolicy`, CSI driver |
| Topology | HA replicas, node/zone, remote backend/Thanos integration |
| Data | Earliest/latest retained block, samples/s, head series |
| Dependencies | Rules, Grafana dashboards, alert routing, compliance retention |

**Backing up TSDB alone does not back up Helm/Operator CRs, TLS credentials, or Alertmanager configuration**; version-control configuration components separately.

## 14. Preflight Inspection of TSDB Self-Metrics and Volume Stats

```promql
# Active series in the head (verify exact metric name for your version).
prometheus_tsdb_head_series

# Samples appended to the head per second.
rate(prometheus_tsdb_head_samples_appended_total[5m])

# Total size of persistent TSDB blocks.
prometheus_tsdb_storage_blocks_bytes

# WAL and head chunks sizes.
prometheus_tsdb_wal_storage_size_bytes
prometheus_tsdb_head_chunks_storage_size_bytes

# Process memory.
process_resident_memory_bytes
```

For Kubernetes where volume stats are exposed by CSI/kubelet:

```promql
kubelet_volume_stats_capacity_bytes{namespace="monitoring"}
kubelet_volume_stats_available_bytes{namespace="monitoring"}
```

**Never assume a Pod uses no disk just because volume stats return empty.** Some CSI drivers do not export those gauges. Verify PV/PVC metrics directly via the storage provider with appropriate privileges.

### Historical Baseline

Capture 30 minutes prior to the change (or multiple workload cycles): active series, ingest rate, WAL/blocks/PVC usage, compaction errors, target coverage, rule evaluation duration, and query p95. A valid snapshot checksum without **knowing baseline logical data** is insufficient for restore acceptance.

## 15. Identifying Historical Data to Verify After Restore

Pick a **representative canary query set**:

```promql
# Sample specific to an app/lab instance, not a fleet-wide query.
up{job="checkout",instance="checkout-a:8080"}

# Counter rate over an interval; results can shift across app reloads.
sum by (job) (rate(http_requests_total{job="checkout"}[5m]))

# TSDB self metric: checks near-present data.
prometheus_tsdb_head_series
```

For historical verification, run `/api/v1/query_range` across **fixed UTC windows**: prior to the snapshot, straddling the snapshot boundary, and near the retention boundary. Compare timestamps, labelsets, and values across identical ranges.

**Caution:** a single counter rate query does not prove every block is intact. Pick 3–5 critical metric families spanning high- and low-frequency samples and verify start/end timestamps.

## 16. Prometheus TSDB Snapshot API: Privileges and Constraints

Prometheus exposes the endpoint:

```text
POST /api/v1/admin/tsdb/snapshot
PUT  /api/v1/admin/tsdb/snapshot
```

This API is **disabled by default**; `--web.enable-admin-api` is required. Because this admin surface also exposes routes that **delete series and clean tombstones**, enabling the flag cannot be treated as a harmless toggle.

### Protection Policy

1. Allow access strictly from approved sources (loopback or private management plane).
2. Require TLS, authentication, and authorization (or an mTLS gateway).
3. Restrict allowed **routes and HTTP methods** where possible; never expose the Admin API to the public Internet.
4. Log requester identity, owner, change ID, and snapshot output for audit.
5. If temporarily enabled, perform a controlled rollout/restart and **disable it again** once the workflow completes.
6. Maintain an alternate backup workflow if security policy forbids enabling this endpoint.

Source: [Prometheus — HTTP API: TSDB snapshots](https://prometheus.io/docs/prometheus/latest/querying/api/#snapshot).

## 17. Taking a TSDB Snapshot via the API in a Lab Environment

**Only after confirming the Admin API is authorized in the lab**, invoke:

```bash
# Example strictly for loopback on an authorized lab Prometheus.
curl -fsS -X POST \
  'http://127.0.0.1:9090/api/v1/admin/tsdb/snapshot?skip_head=false'
```

Illustrative response:

```json
{
  "status": "success",
  "data": {
    "name": "20261206T033000Z-a1b2c3d4"
  }
}
```

Prometheus creates a directory such as:

```text
<storage.tsdb.path>/snapshots/20261206T033000Z-a1b2c3d4/
```

Use the exact name **returned by the server** rather than guessing it. API success only confirms the snapshot exists inside the local data directory; **it guarantees neither offsite transfer, checksums, nor restorability**.

### Immediate Post-Response Checks

- `status == "success"` and `data.name` is non-empty.
- Snapshot directory actually contains the expected blocks, `meta.json`, and `index`.
- Disk still has sufficient headroom after snapshot creation.
- Copy the snapshot to protected storage **outside the PVC**.
- Record the manifest and run an isolated restore test before any high-risk change.

## 18. `skip_head=true`: An RPO Trade-Off, Not a Free Speedup Flag

```bash
# Lab only: skips data residing exclusively in the TSDB head.
curl -fsS -X POST \
  'http://127.0.0.1:9090/api/v1/admin/tsdb/snapshot?skip_head=true'
```

| Mode | Data Included | Risk |
| --- | --- | --- |
| `skip_head=false` | Attempts to flush/include uncompacted head data | Can require extra time and disk |
| `skip_head=true` | Omits data present only in the head | **Loses recent samples** if restoring solely from the snapshot |

Documentation notes that snapshots with `skip_head` skip data not yet persisted in on-disk blocks. The missing duration **depends on the block/head lifecycle**; never claim "it only drops 2 hours" uniformly across deployments.

### Decision Rule

If your RPO is 5 minutes, do not set `skip_head=true` and claim RPO compliance unless an independent strategy protects head/WAL/recent samples.

## 19. A Fresh Snapshot on the Same PVC Is Not Safe Enough as a Backup

```text
PVC prometheus-data
  ├── wal/
  ├── block ULIDs/
  └── snapshots/
      └── newest-snapshot/

If PVC fails / CSI corrupts:
  BOTH live TSDB and snapshots can be lost together.
```

### Completing the Backup

1. Copy the created snapshot to **offsite storage** in a separate replication/failure domain.
2. Verify the copy tool preserves files, permissions, and required metadata.
3. Encrypt at rest and in transit; separate backup read, write, and delete permissions.
4. Record hashes/manifest, snapshot name, creation UTC timestamp, and source TSDB version.
5. Test restoring onto a new volume and querying the data.
6. Set retention/garbage collection for local internal snapshots **only after** the external copy is verified.
7. Schedule recurring backups and periodic restore drills rather than relying only on one-off change snapshots.

**Never treat a same-volume snapshot as protection against volume loss or ransomware.**

## 20. Lab Example: Copying a Snapshot Elsewhere

Assuming the snapshot exists and the destination resides on a **separate volume**:

```bash
# Run in a lab only; do not use literal production paths from this example.
SOURCE=/var/lib/prometheus/snapshots/20261206T033000Z-a1b2c3d4
DEST=/mnt/backup-lab/prometheus/20261206T033000Z-a1b2c3d4

# Verify SOURCE is the created snapshot and DEST sits on a separate filesystem.
test -d "$SOURCE"
test -d /mnt/backup-lab
mkdir -p "$DEST"

# Preserve permissions/links/timestamps appropriate to the tool and filesystem.
cp -a "$SOURCE"/. "$DEST"/
```

**This is not a production-ready script**: it only illustrates transfer mechanics. Production needs **atomic staging into a temporary prefix**, checksum verification, and then marking the snapshot "verified" so another backup/cleanup job never reads a partial copy. `cp -a` handles symlinks/hardlinks depending on implementation, and you must verify the destination shares no failure domain with the source.

## 21. Backup Manifest: Evidence Proving Snapshot Provenance

```json
{
  "schema_version": "1",
  "change_id": "CHG-EXAMPLE-042",
  "created_at_utc": "2026-12-06T03:30:00Z",
  "source": {
    "cluster": "lab-a",
    "prometheus_instance": "prometheus-0",
    "prometheus_version": "<verified-version>",
    "image_digest": "sha256:<verified-digest>",
    "tsdb_path": "/var/lib/prometheus",
    "retention_policy": "30d"
  },
  "snapshot": {
    "name": "20261206T033000Z-a1b2c3d4",
    "skip_head": false,
    "backup_location": "<verified-off-volume-uri>",
    "sha256_manifest": "<verified-hash>",
    "status": "TRANSFERRED_AND_VERIFIED"
  },
  "rpo_minutes": 5,
  "rto_minutes": 30,
  "restore_test_id": "<isolated-restore-run>",
  "approved_by": "<change-approval-reference>"
}
```

**All values above are illustrative.** Real manifests must be generated automatically by CI or the backup controller from observed metadata; never mark `TRANSFERRED_AND_VERIFIED` before transferring and verifying. Use immutable storage or signed provenance so an actor cannot tamper with both backup and manifest together.

## 22. Checksums Do Not Replace Restore Tests

Inside a **lab copy** of the snapshot:

```bash
cd /mnt/backup-lab/prometheus/20261206T033000Z-a1b2c3d4

# GNU coreutils: generate hashes for every regular file.
find . -type f -print0 | LC_ALL=C sort -z | xargs -0 -r sha256sum \
  > /mnt/backup-lab/prometheus/manifest.sha256

# Re-verify on the same copy (or after transfer to the restore host).
sha256sum -c /mnt/backup-lab/prometheus/manifest.sha256
```

### Limits of Hashes

- A passing hash proves **bytes stayed unchanged since hashing time**.
- A hash does not prove the source files were consistent, complete, or queryable.
- A manifest stored alongside the backup can be modified along with the backup; use immutable or signed attestations per your threat model.
- Hardlinks, symlinks, and permissions must be checked separately if the transfer tool treats them specially.
- Hashes do not protect sensitive data inside backups from anyone authorized to read them.

**A restore drill is the final test:** open the TSDB in an isolated environment and query expected historical samples, labels, and time ranges.

## 23. Backups Require Access Controls and Encryption

TSDB labels can contain hostnames, tenant IDs, request paths, and occasionally PII or secrets if instrumentation misbehaves. Backups are not public data.

### Controls

- Encrypt backup storage using centrally managed keys; **never print keys in manifests or CI logs**.
- Use a `write`-only service identity for creating backups; restrict `delete`.
- Grant backup reader / restore operator access only during approved incidents or drills.
- Enable audit logging for reads and deletions.
- Apply retention and legal holds per data governance policy; never purge before audit obligations expire.
- Verify lifecycle rules do not delete snapshots and offsite backups simultaneously.
- Test offsite/cross-region access when the primary region is down.
- Document who owns backup encryption key rotation and restore credentials.

**Backups can retain sensitive data long after the source metric stops being scraped.** Maintain dedicated incident and privacy handling procedures.

## 24. CSI VolumeSnapshot: Required Kubernetes Prerequisites

Per [Kubernetes Volume Snapshots](https://kubernetes.io/docs/concepts/storage/volume-snapshots/), you need:

1. A CSI driver supporting snapshots.
2. `VolumeSnapshot`, `VolumeSnapshotContent`, and `VolumeSnapshotClass` CRDs installed.
3. Snapshot controller and `csi-snapshotter` sidecar verified for version compatibility.
4. A `VolumeSnapshotClass` configured with the right driver and `deletionPolicy`.
5. A compatible source PVC, proper RBAC, and sufficient storage backend capacity.
6. Compatible restore topology, zone, and access mode when provisioning the new PVC.

**CSI volume snapshot ≠ TSDB API snapshot:** it captures the volume at the storage layer; if the volume is actively absorbing writes, consistency is typically only **crash-consistent** depending on the driver, not guaranteed application-consistent. When strict consistency is required, use graceful shutdown/quiescing or trigger a Prometheus API snapshot first.

## 25. Sample `VolumeSnapshot` for a Lab PVC

```yaml
apiVersion: snapshot.storage.k8s.io/v1
kind: VolumeSnapshot
metadata:
  name: prometheus-lab-prechange
  namespace: monitoring-lab
spec:
  volumeSnapshotClassName: csi-snapshotclass-lab
  source:
    persistentVolumeClaimName: prometheus-lab-data
```

### Checking Status

```bash
# Read-only; creates or modifies no resources.
kubectl -n monitoring-lab get volumesnapshot prometheus-lab-prechange
kubectl -n monitoring-lab describe volumesnapshot prometheus-lab-prechange
```

### Never Conclude Done from "Object Created"

- Confirm `status.readyToUse: true` per the CRD and driver.
- Verify `boundVolumeSnapshotContentName` and the underlying backend snapshot exist.
- Check whether `VolumeSnapshotClass.deletionPolicy` is `Retain` or `Delete`.
- Verify it can actually restore into a new PVC.
- Verify node/zone topology allows attaching the restored volume.
- If captured on a live TSDB, verify restore and WAL replay consistency.

**YAML samples are for learning only; never run `kubectl apply` directly against production.**

## 26. Restoring a CSI Snapshot into a **New** PVC Without Overwriting the Live Volume

In a lab cluster with snapshot CRDs and a restore-capable driver installed:

```yaml
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: prometheus-lab-restore-data
  namespace: monitoring-lab
spec:
  storageClassName: csi-storageclass-lab
  accessModes:
    - ReadWriteOnce
  resources:
    requests:
      storage: 200Gi
  dataSource:
    name: prometheus-lab-prechange
    kind: VolumeSnapshot
    apiGroup: snapshot.storage.k8s.io
```

### Key Requirements

- Destination claim size must meet or exceed snapshot and driver minimums.
- The `StorageClass` and CSI driver must support snapshot restore with compatible access modes and `volumeMode`.
- Restored volume is **distinct** from the PVC bound to the production StatefulSet.
- Some snapshots are pinned to specific zones, topologies, or provider accounts/permissions.
- Mount the restored volume into **one test Prometheus** with isolated identity, network, and ports.
- Never allow two Prometheus instances to write to the same TSDB PVC, even if the storage backend supports `ReadWriteMany`.

**A bound PVC created from a snapshot does not prove the TSDB restores cleanly.** Verify startup, blocks, timestamps, and queries after mounting it in a lab Pod.

## 27. `deletionPolicy: Delete` vs. `Retain` Can Decide the Fate of a Backup

`VolumeSnapshotClass` governs what happens to the underlying backend snapshot when the Kubernetes resource is deleted:

```yaml
apiVersion: snapshot.storage.k8s.io/v1
kind: VolumeSnapshotClass
metadata:
  name: csi-snapshotclass-lab
driver: csi.example.invalid
deletionPolicy: Retain
```

**This sample cannot be applied verbatim**: `csi.example.invalid` is a placeholder—use your cluster's actual driver ID and storage-admin-approved policy.

| Policy | Meaning | Risk |
| --- | --- | --- |
| `Delete` | Deleting the `VolumeSnapshot` object can delete the underlying backend snapshot | GitOps pruning can accidentally wipe backups |
| `Retain` | Preserves `VolumeSnapshotContent` / backend snapshot per lifecycle rules | Costs money; requires orphan tracking and cleanup |

Separately, PersistentVolumes also have `persistentVolumeReclaimPolicy` (`Delete` or `Retain`). Do not confuse the two policies, and never alter `reclaimPolicy` wholesale just to keep a backup without verifying resource identity and storage procedures.

## 28. Live CSI Snapshots Do Not Guarantee Application Consistency

### Three Levels of Consistency

1. **Filesystem/storage-level:** volume snapshot captures block state at a point exposed by the CSI driver.
2. **Crash-consistent:** equivalent to sudden power loss; the filesystem and TSDB must replay the WAL to recover.
3. **Application-consistent:** the application quiesces/flushes writes or writes a logically consistent TSDB snapshot.

A CSI snapshot may recover cleanly like normal crash recovery, but **you must test that behavior on your actual CSI driver and Prometheus version**. When strict head and compaction safety is needed, prefer the Prometheus snapshot API or an offline cold copy after graceful shutdown per your change plan.

### Multi-Volume Scenarios

If TSDB metrics, Alertmanager state, and config live on separate PVCs, **snapshotting each PVC independently does not produce an atomic cross-volume cut**. Coordinate application quiescing or group snapshots (if supported by CSI) and record matching config/version evidence.

## 29. Offline Backup: Option When the Admin API Cannot Be Enabled

When security policy forbids `--web.enable-admin-api`, use a **cold copy** during an approved downtime window:

```text
1. Confirm HA coverage / independent monitoring and the change window.
2. Stop inbound traffic and gracefully stop the lab Prometheus instance.
3. Confirm the process is no longer writing to the TSDB/data path.
4. Copy the entire data directory consistently to a separate volume.
5. Record checksums, permissions, and source version.
6. Run an isolated restore test from the copy.
7. Only after verification, update the TSDB path, PVC, or binary.
```

### Caveats

- Graceful stop does not guarantee **all Remote Write queues have drained**; inspect queue metrics beforehand.
- While stopped, that replica performs zero scraping, rule evaluation, or alerting; assess RTO and HA coverage.
- Never copy a directory still mounted and written by another Pod as a "cold backup."
- Avoid `kill -9` for a "quick stop" outside owner-approved emergencies; it forces crash recovery.
- `lock` and runtime metadata files may need version-appropriate handling during restore; never copy and run two processes against the same path.

**Never delete the WAL or `chunks_head` to shrink a backup**, as they may contain the only copy of recent uncompacted samples.

## 30. Off-Volume Backups, Remote Storage, and Object Stores Serve Different Roles

In architectures using Thanos, Mimir, VictoriaMetrics, or another remote backend:

```text
Prometheus local TSDB
   ├── TSDB snapshot backup -> offsite storage (local restore path)
   └── Remote Write / sidecar uploads -> long-term metrics backend
                                          └── separate backend retention/backup
```

**Never assume a remote backend is automatically a full backup**:

- Remote Write can lag or drop samples without guaranteeing local completeness.
- Write relabel configs may forward only a subset of series.
- Backend retention differs from local retention and can purge earlier.
- Stored data may be deduplicated, compacted, or label-transformed and cannot be dropped back verbatim as local TSDB blocks.
- Backends often expose query/read APIs without an export format suited for rehydrating local TSDB.
- Object stores holding uploaded blocks omit the un-uploaded head depending on component and shipper cadence.

Treat remote storage as a disaster-recovery layer only when backed by a **proven recovery procedure**, defined RPO/RTO, and clear ownership.

## 31. HA Replicas Reduce Downtime Risk, Not Every Data-Loss Bug

```mermaid
flowchart TD
  T["Targets"] --> P0["Prometheus replica 0 / PVC A"]
  T --> P1["Prometheus replica 1 / PVC B"]
  P0 --> Q["HA-aware query"]
  P1 --> Q
  P0 --> B0["Backup A"]
  P1 --> B1["Backup B"]
```

Two replicas maintain scraping and querying while one stops for migration or cold backup. However:

- Both replicas receiving a **bad relabel or retention change** can drop or purge data simultaneously.
- Shared zone or storage accounts can fail together.
- Replica 1 can have different scrape gaps than replica 0; never assume they are byte-for-byte interchangeable.
- Query layers need HA deduplication; copying blocks from two replicas into one data directory causes overlaps and duplicates.
- Give each replica its own **backup identifier** alongside recorded external labels and TSDB version.

If one replica must seed recovery for another, use a validated migration/merge workflow—**never randomly `rsync` two live TSDB directories together**.

## 32. Downgrading Prometheus After an Upgrade Is Not Always Supported

Changing binaries can:

- Modify TSDB block or WAL formats or feature flags.
- Write new sample types (such as native histograms) unreadable by older binaries.
- Alter WAL compression formats and startup behavior.
- Change PromQL parser/evaluation semantics or configuration syntax.

Prometheus documentation notes a historical example: enabling WAL compression in newer releases made downgrading to versions **prior to 2.11.0** require WAL handling with risk of losing recent data. Do not treat one historical version example as a universal rule for all newer versions.

### Upgrade Rules

1. Read release notes for **both source and target versions**.
2. Snapshot/back up using the **source version's format** and verify restore with the source binary.
3. Test the upgrade on a **clone** of the backup without mutating the original backup.
4. Confirm whether the vendor supports an in-place downgrade path.
5. Without a safe downgrade path, rollback may mean **restoring the TSDB from the pre-upgrade snapshot** and accepting the RPO gap.
6. Never feed a WAL written by a newer binary into an older binary expecting clean replay.

**Rolling back a binary does not roll back on-disk data formats.** For major upgrades, testing restore and downgrade paths before production rollout is an essential quality gate.

## 33. Changing `--storage.tsdb.path`: Focus on Data Presence and Filesystem Permissions

Example change:

```text
Before: --storage.tsdb.path=/prometheus
After:  --storage.tsdb.path=/prometheus-v2
```

### Checklist

1. Are binary, StatefulSet, Operator, and Helm arguments consistent?
2. Does the PVC mount at the new container path with matching UID/GID?
3. Was data restored/copied into the target directory **before startup** rather than letting Prometheus initialize an empty TSDB?
4. Are ownership, file modes, SELinux, AppArmor, and `fsGroup` configured?
5. Is there any mix-up of data from two distinct Prometheus instances?
6. Do retention, WAL compression, and feature flags match the backup?
7. Are the old path and old PVC **retained intact for rollback** until change closure?
8. Are startup logs free of "lockfile held" and WAL corruption errors, with historical queries returning expected series?

### Dangerous Symptom

A Pod becomes Ready, yet data starts only at the moment the path changed; usually **Prometheus initialized a brand-new empty TSDB**, meaning the migration failed.

## 34. PVC Expansion: Usually Growable, Never Directly Shrinkable

Kubernetes lets you expand a PVC when supported by the `StorageClass` and CSI driver. Kubernetes documentation explicitly notes that **shrinking a PV/PVC below its current size is not directly supported**.

### Change Procedure

1. Check `StorageClass.allowVolumeExpansion` and whether the CSI provider supports online or offline resizing.
2. Record PVC `requests`/`capacity`, PV details, node topology, and filesystem type.
3. Take a backup/snapshot and run a restore drill before high-risk resizes.
4. Size the target capacity from ingestion growth rate, retention, and compaction headroom.
5. Submit the approved size change through GitOps/Operator source of truth.
6. Monitor PVC events/status, underlying block resize, and filesystem resize.
7. Check actual free space inside the container after resize completes.
8. Never close the change merely because `spec.resources.requests.storage` updated.

### Realistic Rollback

If resize fails, recover via the Kubernetes/CSI controller recovery path; **you cannot simply edit the PVC size back down to shrink it**. If reducing size is truly required, you typically must **provision a new smaller PVC large enough for the data and restore into it**, evaluating downtime and risk separately.

Source: [Kubernetes — StorageClass volume expansion](https://kubernetes.io/docs/concepts/storage/storage-classes/#allow-volume-expansion).

## 35. Migrating StorageClass or Zone: Verify Restore Topology

Some volumes attach only within a single zone or node group. When moving a PVC:

| Area | Check |
| --- | --- |
| New CSI class | Supports snapshot restore and cross-class restore? |
| Access mode | `ReadWriteOnce` / `ReadWriteOncePod` / mount behavior |
| Zone/node affinity | Restored volume placement and Pod scheduling |
| Filesystem | XFS/ext4, permissions, encryption |
| Throughput | IOPS/latency for compaction and WAL writes |
| Capacity | Source blocks + WAL + head + compaction peak |
| Failback | Is the old volume/restore path still usable? |

**Never assume a CSI snapshot from class A can always restore into class B.** Some drivers disallow cross-class or cross-region restores or require copying backend snapshots first.

### Minimum Cutover Sequence

1. Keep the old volume read-only or fenced from writers.
2. Test the new volume using an isolated instance.
3. Verify history, queries, ingestion, alerts, and I/O performance.
4. Cut over traffic/scraping cleanly without duplicate writers.
5. Decommission the old volume only after the observation window and approval.

## 36. When Retention Shrinks: Configuration Rollback Does Not Restore Blocks

Suppose:

```text
Before: retention 30d
After:  retention 7d
At 14:10: Prometheus removes blocks older than 7d
At 14:20: revert retention to 30d
```

**Outcome:** the server begins keeping newer samples longer again, but deleted blocks never reappear. Restoring from a pre-change backup can recover older history, though you should **restore into a separate instance or merge safely** rather than overwriting live post-14:00 data.

### Usually Safer Approach

Restore the backup **into an isolated historical Prometheus instance** with matching retention, and expose read-only query access for the older window if your architecture allows it. Do not overwrite the live TSDB immediately, or you risk losing 14:00–14:20 samples.

Long-term remote storage may still retain older history, provided backend retention, queryability, and tenant identity are verified.

## 37. Retention Changes Require Data and Compliance Sign-Off

Required stakeholders depend on organization policy:

- **SRE / observability owner:** capacity, queries/alerts, TSDB risk.
- **Service owners:** SLI/reporting windows and incident RCA needs.
- **Security / privacy:** maximum retention, PII/secrets in labels, backup access controls.
- **Compliance / audit:** mandatory retention periods and legal holds.
- **Storage / DBA:** CSI/PV/snapshot/restore mechanics and DR topology.
- **Release manager:** rollout controls, stop conditions, and rollback approvals.

**Never slash retention solely because a PVC is nearly full** when legal or audit obligations apply. Trigger emergency capacity/backup/offsite-storage procedures and obtain owner approval before deleting data.

## 38. Backup Metadata and Configuration Source Must Travel Together

Alongside TSDB blocks/snapshots, store **secret-free** identifiers:

```text
Git commit SHA / source-of-truth revision
Prometheus image digest and version
Rendered config hash
Operator / Helm chart / CRD versions
StorageClass / PVC / SnapshotClass identifiers
TSDB path, WAL compression, feature flags
Retention size/time and external labels
Alertmanager endpoints and rule group identifiers
Remote Write destination names (without credentials)
Backup source and restore version compatibility
```

A restored TSDB snapshot might be queryable yet break alert routing or remote-write deduplication if launched with mismatched `external_labels`. Config provenance separates **lost data** from **present data missed by wrong query selectors**.

## 39. Protecting Integrity During Restore Tests: Copy, Never Mutate the Original

**Never boot a test Prometheus directly against an immutable backup directory**:

1. Restore from backup into a **new** volume or working directory separate from the backup store.
2. Keep the backup source read-only/immutable; record checksums first.
3. Ensure only one Prometheus process opens the destination data directory.
4. Use the verified matching or compatible Prometheus version.
5. Never mount production Remote Write credentials or production alert receivers in a restore test.
6. Disable or block outbound writes and notifications from the test instance.
7. Query historical ranges and data freshness at the **snapshot timestamp**, not expecting post-snapshot samples.
8. Record actual measured RTO and verified data coverage.

**A restore test can trigger WAL replay and compaction, modifying the restored directory**, so always test on a disposable clone rather than opening the master backup repository.

## 40. Cold Restore from a TSDB Snapshot into a New Directory

The Snapshot API produces a set of reloadable **block directories**. In a lab environment with the **test instance stopped**:

```bash
# Illustrative pseudo-workflow for a lab; never run against a live TSDB.
BACKUP=/mnt/backup-lab/prometheus/verified-snapshot
RESTORE=/mnt/restore-lab/prometheus-data

test -d "$BACKUP"
test ! -e "$RESTORE"
mkdir -p "$RESTORE"

# Copy snapshot contents into the ROOT of the new data directory,
# NOT nesting a "snapshots" folder as if it were a block.
cp -a "$BACKUP"/. "$RESTORE"/

# Verify blocks have valid ULID/meta.json layout before starting.
promtool tsdb list "$RESTORE"
```

### Why Skip Restoring WAL Here?

The TSDB Snapshot API creates a **server-consistent snapshot set**, normally already materializing the head unless `skip_head=true` was passed. Never mix a `wal/` or `chunks_head/` from another timestamp into a snapshot, as doing so invites duplicates, out-of-order errors, or corruption. Cold full-directory backups follow a **separate version-compatible procedure**.

### Next Step

Start a **lab Prometheus process** pointing `--storage.tsdb.path` at `RESTORE`; verify queries and time boundaries before signing off on the backup.

## 41. A Restored Prometheus Instance Must Be Isolated from Production

When launching a verification instance from a backup:

```text
Restore instance:
  Namespace/VM: isolated lab
  Storage: NEW PVC / NEW filesystem path
  Query API: private-only
  Remote Write: disabled or points to test backend
  Alertmanager: disabled/test-only route
  Scrape targets: disabled or isolated synthetic endpoints
  External labels: restore_test="true", source fixed for comparison
  Retention: long enough to examine restored history
```

### Why Block Outbound Traffic?

If restored with a production `prometheus.yml` containing Remote Write and alerting rules, a test instance can:

- Push historical data with production labels into the remote backend.
- Inject duplicate or out-of-order samples and corrupt HA deduplication.
- Re-fire historical alerts to on-call engineers.
- Scrape live targets from the lab and pollute the clone.
- Access production endpoints using mounted tenant tokens.

**Data recovery must never cause a second outage.** Use a dedicated lab config without production secrets, and verify egress, alerting, and remote-write routes are stripped or blocked before startup.

## 42. Acceptance Gates for a Restore

| Gate | How to Check | Pass Criterion |
| --- | --- | --- |
| Integrity | SHA-256 manifest, file count/size | Copy is byte-identical |
| Blocks | `promtool tsdb list` on restore dir | Valid blocks, expected min/max timestamps |
| Startup | Isolated Prometheus logs / `/-/ready` | Zero WAL/block corruption or crash loops |
| History | Range queries over fixed windows | Samples/labels/timestamps match snapshot |
| Coverage | Expected metric families and targets | No unexpected omissions across backup window |
| Data boundaries | Oldest/latest sample per canary | Actual RPO aligns with `skip_head` and snapshot time |
| Performance | Startup, compaction, query latency | Actual RTO within budget |
| Safety | Remote write / alert egress test route | Zero data or alerts sent to production |
| Repeatability | Manifest, runbook, tool version | Reproducible by another engineer |

**Only after passing the relevant gates should you mark `BACKUP_VERIFIED` in the change record.**

## 43. Queries to Verify Time Continuity After Restore

Assuming a snapshot taken at 13:50 UTC, inspect these windows:

```text
Window A: 24 hours prior to snapshot
Window B: 60 minutes prior to snapshot
Window C: 13:40–13:50
Window D: post-snapshot 13:50–14:10 (NOT expected in snapshot)
```

Example queries against the restored instance:

```promql
# Gauge representing a target inside the backup.
up{job="checkout",instance="checkout-a:8080"}

# Historical counter rate when sufficient samples exist.
rate(http_requests_total{job="checkout"}[5m])

# Sample count over 1 hour for a canary series.
count_over_time(up{job="checkout",instance="checkout-a:8080"}[1h])
```

**Run queries at evaluation timestamps inside the backup window**, not implicitly at `now()` days later; querying at the current wall-clock time makes valid restored historical series appear stale and empty.

### Expected Results

- Windows inside the snapshot contain samples and labels matching baseline.
- Post-snapshot windows may lack data per RPO; **never "beautify" gaps by zero-filling or interpolating**.
- Recording rules or sparse series can have expected gaps governed by their real evaluation contract.

## 44. Using the Query API for Validation Without Scanning All Data

Lab API examples:

```bash
# Instant query at a fixed timestamp (illustrative Unix seconds).
curl -fsSG http://127.0.0.1:9090/api/v1/query \
  --data-urlencode 'query=up{job="checkout"}' \
  --data-urlencode 'time=1796550000'

# Range query anchored to the snapshot window;
# timestamps below are illustrative—derive real bounds from the manifest.
curl -fsSG http://127.0.0.1:9090/api/v1/query_range \
  --data-urlencode 'query=up{job="checkout"}' \
  --data-urlencode 'start=1796546400' \
  --data-urlencode 'end=1796550000' \
  --data-urlencode 'step=60s'
```

**Never pass sample timestamps from a guide as evidence for a real snapshot.** Verification scripts must read bounds from the backup manifest, compare against recorded baseline responses, and validate tenant/labels. If HTTP 200 returns `result: []`, distinguish intentional no-data windows from restore failures.

## 45. Checking Time Ranges via Block Metadata

```bash
# Run ONLY against an isolated CLONE directory (never against a live DB).
promtool tsdb list /mnt/restore-lab/prometheus-data
```

Inspect block output for:

- Block count, ULIDs, `minTime`, and `maxTime`.
- Unexpected large gaps relative to baseline.
- Consistent compaction/source metadata.
- Overlapping or duplicate blocks causing startup/query issues.
- Presence of blocks up to the retention boundary.
- If `skip_head=true` was used, documented omission of recent uncompacted data.

**Block coverage alone does not prove individual series correctness.** It is a fast metadata check that must be followed by querying representative metric families.

## 46. Backups Must Not Be Auto-Deleted by Source-of-Truth Automation

A GitOps sync can prune resources "no longer in the repo," including `VolumeSnapshot` objects or old PVCs, and storage reclaim policies can purge the underlying data.

### Safeguards

1. Tag backup resources with retention, owner, and change ID.
2. Manage snapshots via a dedicated backup controller or approved DR lifecycle.
3. Verify `VolumeSnapshotClass.deletionPolicy` and PV `reclaimPolicy` before rollout.
4. Pin backup object/version IDs in the change record.
5. Decouple backup lifecycles from Helm/Operator release lifecycles.
6. Ensure `helm uninstall` or namespace cleanup cannot cascade-delete protected backups.
7. Separate backup deletion privileges from deployment privileges.

**A backup stored where rollback automation will delete it is not a dependable safety net.**

## 47. Safe-Order Backup Workflow

```mermaid
flowchart TD
  A["Lock change scope / RPO / RTO"] --> B["Preflight: versions, capacity, baseline"]
  B --> C["Create TSDB / CSI / cold snapshot per strategy"]
  C --> D["Transfer off-volume + encrypt"]
  D --> E["Hash / manifest + retention controls"]
  E --> F["Restore into isolated new volume"]
  F --> G{"History / queries / startup pass?"}
  G -->|No| X["BLOCK: fix backup or strategy"]
  G -->|Yes| H["Approve change artifact"]
  H --> I["Canary / progressive rollout"]
  I --> J["Post-change verification"]
  J --> K{"SLOs & data contract pass?"}
  K -->|Yes| L["Close change + retain backup per policy"]
  K -->|No| R["Stop + rollback / restore per runbook"]
```

**If the restore test fails, "the snapshot API returned HTTP 200" cannot override the gate.** Retake the backup, change strategy, or require explicit risk acceptance with substitute evidence from the change authority.

## 48. Sample Pre-Change Plan: Scope, Owner, Milestones, Stop Conditions

```text
Change: CHG-EXAMPLE-042
Module: Prometheus TSDB local storage
Target: prometheus-lab replica-1 (staging only)
Intent: move TSDB path to a new PVC
RPO: 5m; RTO: 30m

Before:
  - snapshot external transfer and checksum PASS
  - isolated restore PASS (query 24h/7d/30d)
  - replica-0 healthy with independent alerts

Canary:
  - stop only lab replica-1
  - mount restored new PVC
  - start with pinned compatible Prometheus

Stop:
  - readiness > RTO budget
  - historical query missing expected blocks
  - rule failures, data freshness or scrape coverage degraded
  - repeated WAL corruption or OOM

Rollback:
  - switch revision back to pinned image/config
  - remount original protected PVC (no concurrent writer)
  - validate historical + current data contract
```

In production, every change must flow through GitOps/Operator source of truth and change review—**never run lab scripts as a substitute for official operations**.

## 49. Stop Conditions Must Measure Data Correctness, Not Only Health Endpoints

| Trigger | Meaning | Recommended Decision |
| --- | --- | --- |
| `/-/ready` fails beyond threshold | Instance cannot serve | Stop / recover |
| Target count drops unexpectedly | SD or scrape disruption | Stop / rollback |
| Historical query missing blocks/series | Restore or migration lost data | Stop, protect old PVC |
| `prometheus_tsdb_head_series` spikes abnormally | Label or cardinality shift | Isolate |
| WAL replay / compaction errors | Inconsistent TSDB or resource pressure | Stop and investigate |
| PVC free drops below reserve headroom | Disk-full risk | Stop / expand capacity |
| Query p95 / 5xx rises | Storage performance regression | Stop / rollback |
| Alert rule evaluations miss or notifications fail | Monitoring blind spot | Stop |
| Remote Write lag climbs steadily | Cross-cluster history delayed | Triage sender / backend |

**Thresholds belong to the pre-approved change plan**; never relax thresholds after spotting errors just to declare a pass.

## 50. Rollback Is a Decision: Revert Config, Fail Back Volume, or Restore Backup?

```mermaid
flowchart TD
  A["Change causes regression"] --> B{"Was data deleted or converted?"}
  B -->|"No; only bad config/mount"| C["Revert pinned config/revision"]
  B -->|"Possibly; data path migration"| D{"Original TSDB/PVC intact?"}
  D -->|Yes| E["Quiesce writers; fail back to protected old PVC"]
  D -->|No| F["Restore verified backup to NEW volume"]
  B -->|"Retention deleted blocks"| G["Restore history into isolated read instance"]
  F --> H["Validate time range + RPO gap"]
  E --> H
  C --> H
  G --> H
```

### Comparing Outcomes

- **Config rollback:** restores configuration, **never restores purged samples**.
- **Volume failback:** returning to the old disk can leave behind samples written only to the new disk during the cutover window.
- **Snapshot restore:** returns to the backup point, incurring the RPO gap between backup time and now.
- **Historical read sidecar:** keeps recent data on the live instance while serving older history from a separate read instance, requiring a query layer to stitch views if needed.

**There is no built-in "overwrite live TSDB with an old snapshot while keeping all recent samples intact" feature.** Merging overlapping blocks or WAL segments requires dedicated tooling, design, and testing.

## 51. When Rollback Boots Cleanly Yet Data Is Actually Broken

Right after failback, Prometheus can return HTTP 200 and `up=1` while:

- Running against an empty TSDB from a bad mount path.
- Missing older blocks purged by retention.
- Scraping new metrics while pre-cutover history is blank.
- Recording/alerting rules lack required historical inputs.
- Changed `external_labels` break Grafana dashboards or Remote Write deduplication.
- Falling back to a replica that had outage gaps.

### Completion Criteria

Query representative metrics **before, during, and after the change window**, verify expected series counts and labels, verify Alertmanager and Remote Write paths, and document any **missing-data periods**. "Pod Running" is only a baseline health check.

## 52. Pre-Approval Evidence Package for the Change Authority

```text
change-id/
  plan.md                  # scope, owners, RPO, RTO, risk, rollback
  versions.json            # source/target binary + chart + CRD
  baseline.json            # query times, target counts, PVC capacity
  backup-manifest.json     # immutable backup ID, data window, skip_head
  sha256-checksums.txt     # hashes after offsite transfer
  restore-test.json        # tested version, query results, duration
  rendered-diff.txt        # config/PVC/retention/permissions changes
  approval-record          # review and change authorization
  post-change.json         # actual SLO verification or rollback evidence
```

**This layout illustrates the evidence package, not files you must create in this lesson.** Production artifacts can contain sensitive topologies or labels; redact before sharing and store with restricted access.

## 53. Timestamp Evidence Must Standardize on UTC and Resource Identity

Incidents span multiple milestones:

| Milestone | Meaning |
| --- | --- |
| `T_snapshot_start` | Snapshot initiation |
| `T_snapshot_complete` | Snapshot data finished writing |
| `T_backup_offsite` | Backup landed outside source domain |
| `T_hash_verified` | Transfer and integrity verification passed |
| `T_restore_test_pass` | Isolated restore query checks passed |
| `T_cutover` | Switch to new volume or revision |
| `T_failure` | Regression detected |
| `T_rollback` | Reverted revision/volume or started restore |
| `T_service_restored` | Queries, scrapes, and alerts healthy again |

**Actual RPO depends on the latest recoverable sample**, not just the snapshot request timestamp. Backup start/end timestamps, `skip_head`, and latest sample timestamps can differ. Never calculate RPO mechanically from button-press time alone.

## 54. Separate Retention Policies for Each Backup Tier

| Copy | Illustrative Retention | Purpose |
| --- | --- | --- |
| Temporary snapshot on PVC | Only until transferred & verified | Avoid filling live disk |
| Off-PVC daily backups | 7–30 days | Recent incident recovery |
| Pre-change immutable backup | Through observation + policy close | High-risk change rollback |
| Weekly/monthly archives | Per compliance / SLO | Long-term audit history |
| Cross-region DR copy | Per RPO / zone risk | Failure-domain isolation |
| Restore drill clones | Controlled deletion post-test | Avoid retaining sensitive data indefinitely |

**Day counts are illustrative**, not universal defaults. Factor in storage costs, legal holds, PII, key rotation, data-residency regions, and accessibility during a primary region outage.

## 55. Ensuring Backups Never Exhaust Prometheus Disk Space

A snapshot job that succeeds only to fill the PVC stops TSDB appends and blinds scrapes and alerts. Prevent that:

1. Check available filesystem space before creating snapshots.
2. Cap concurrent snapshots and transfers.
3. Monitor TSDB compaction and WAL/disk I/O.
4. Move snapshots to a separate volume or remote store promptly.
5. Delete temporary local snapshots **only after the external copy is verified**.
6. Alert on stale orphan snapshots lingering for days.
7. Alert when free disk approaches compaction headroom limits.
8. Without enough headroom, use an offline cold backup, staging copy, or approved PVC expansion.

**Never call the Admin API's `DeleteSeries` or `CleanTombstones` as an emergency disk-freeing measure without incident approval**; you can erase data needed for recovery.

## 56. Runbook A — Retention Reduced and 30 Days of History Disappeared

**Symptom:** After changing retention from 30d to 7d, Grafana loses older history; reverting to 30d does not bring deleted blocks back.

### Response Sequence

1. Record timestamps, source-of-truth config, retention flags, and runtime settings.
2. Confirm a pre-change backup exists covering the needed window with appropriate `skip_head`.
3. Inspect remaining blocks/series on the live instance without deleting anything else.
4. Check whether a long-term remote backend still holds the older history separately.
5. Stop restarting repeatedly hoping a retention rollback recreates deleted blocks.
6. Keep the live PVC intact so post-change samples are preserved.
7. Restore the verified snapshot **into an isolated historical instance**.
8. Query fixed historical windows on the restored instance and compare against baseline.
9. If unified querying across old and new data is needed, use an approved query federation layer rather than merging TSDB directories by hand.
10. Document the RPO gap, fix retention governance, and add a pre-change regression gate.

**Takeaway:** Retention cleanup **deletes data**, not just a query limit. Reverting YAML never brings back purged blocks.

## 57. Runbook B — Prometheus Initializes an Empty TSDB After Path/PVC Change

**Symptom:** Pod shows Ready and `up=1`, yet data starts only at deployment time.

### Checklist

1. Inspect the exact `--storage.tsdb.path` of the running process.
2. Verify `volumeMount.mountPath`, `subPath`, PVC binding, and `StorageClass`.
3. Verify UID/GID, filesystem permissions, `fsGroup`, and read-only mount flags.
4. Compare expected block ULID count and size against the mounted destination.
5. Check whether restore copied **snapshot contents into the data root** rather than nesting an extra subdirectory level.
6. Check whether an empty volume mount shadowed data or expected paths.
7. Inspect startup logs and WAL replay to see whether a fresh database was initialized.
8. Keep the old volume untouched and protected for failback.
9. Restore the verified snapshot into **another new volume** with the matching version.
10. Query 1h/24h/7d pre-cutover windows alongside fresh post-cutover samples.

**Evidence:** `promtool tsdb list` on a clone, flags, volume identity, and min/max sample timestamps. Pod Running does not prove migration succeeded.

## 58. Runbook C — CSI Snapshot Succeeded Yet PVC Restore Fails

**Symptom:** `VolumeSnapshot` exists with `readyToUse=false`, or the restored PVC stays Pending or fails to mount.

### Investigation

1. Confirm the CSI driver actually supports both snapshot and restore.
2. Confirm CRDs, snapshot controller, and `csi-snapshotter` versions match compatibility matrices.
3. Verify `VolumeSnapshotClass.driver` matches the source PVC's `StorageClass`.
4. Read `VolumeSnapshot.status.error`, `VolumeSnapshotContent` binding, and events.
5. Confirm the backend snapshot still exists and `deletionPolicy` has not purged it.
6. Verify the restore PVC's `dataSource` name, kind, `apiGroup`, and namespace.
7. Confirm target PVC capacity meets or exceeds snapshot and CSI provider minimums.
8. Check `storageClassName`, `volumeMode`, access mode, and node/zone topology.
9. Check cloud storage quotas and CSI controller IAM permissions.
10. Only after binding and mounting succeed, test Prometheus restore startup and queries.

**Never** manually edit CSI snapshot handles, delete the source PVC, or experiment on production data without storage-admin approval.

## 59. Runbook D — Snapshotting Drives the PVC Out of Disk Space

**Symptom:** The snapshot API succeeds, then free PVC space plunges and Prometheus WAL/compaction logs `no space left on device`.

1. Pause **new snapshot jobs**; allow in-flight transfers to be evaluated before interruption.
2. Check volume free space, WAL, `chunks_head`, `snapshots`, and active compaction.
3. Verify which snapshot has already transferred **off-PVC** with passing checksums/restore checks.
4. Clean up only **verified temporary snapshots** per backup retention and change policy.
5. If no verified copy exists yet, expand PVC capacity or pivot backup strategy with approval.
6. Never delete block ULIDs, WAL segments, or `chunks_head` to reclaim space.
7. Watch Prometheus sample appends, query availability, `up`, compaction, and PVC pressure.
8. Record an incident/RPO note if scrapes or appends dropped while the disk was full.
9. Reschedule backups away from compaction peaks and enforce concurrency/headroom thresholds.
10. Archive before/after disk metrics and verified external restore integrity.

**Note:** deleting a snapshot on the same PVC may free far less space than expected if hardlinks or storage-level shared blocks are used; measure actual free bytes afterward.

## 60. Runbook E — TSDB Fails to Open After Upgrade and Downgrade Also Fails

**Symptom:** The new binary fails to start, while reverting to the old binary reports an unsupported WAL or block format.

### Investigation and Recovery

1. Stop repeated restart/downgrade loops to preserve evidence.
2. Record source/target Prometheus versions, image digests, and feature flags.
3. Inspect logs to distinguish corruption, WAL compression, format incompatibility, permissions, and disk exhaustion.
4. Check release notes and supported downgrade paths.
5. **Never delete the WAL** merely because the old binary cannot parse it; that can wipe recent samples.
6. Select the pre-upgrade snapshot created by the source binary and **already restore-tested**.
7. Provision a new PVC from that backup and start the source-compatible binary in an isolated test.
8. Query historical windows and confirm the rule/label contract.
9. Check whether post-snapshot samples are preserved in an HA peer or remote backend.
10. Cut over only when `/-/ready`, queries, scrapes, and alerts meet criteria.
11. Document actual RPO, data gaps, and version-pinning rules for the next attempt.

**Never assume an image rollback equals a data rollback.** A newer binary writing new on-disk formats can prevent the older binary from reopening the same directory.

## 61. Runbook F — WAL Corruption After Filesystem Error or Power Loss

**Symptom:** Prometheus crash recovery reports a corrupt WAL/checkpoint, failing `/-/ready` or crash-looping.

### Distinguishing Root Causes

- Filesystem I/O errors, read-only remounts, truncated checkpoints/segments.
- Inconsistent WAL/head copied from an unquiesced live filesystem.
- Binary/feature format mismatch following an upgrade.
- OOM/crash mid-compaction where WAL replay can still recover cleanly.
- CSI storage failure, node disk pressure, or an unsupported filesystem.

### Response

1. Capture logs, Prometheus build ID, CSI/node I/O errors, and affected volume details.
2. Stop the crash loop and keep a forensic copy of the storage intact.
3. Verify off-volume backups and the source version.
4. Create an isolated restore clone from a verified snapshot or cold backup.
5. Run `promtool tsdb list` and `analyze` on the version-matched **clone**.
6. Recover into a new PVC instead of mutating the original storage in place.
7. Treat dropping a corrupted segment/block strictly as a **last resort on a clone**, with owner sign-off and documented RPO.
8. Post-recovery, query 1h/24h/7d windows and inspect recent samples and gaps.
9. Fix the root cause in CSI, filesystem, or capacity to prevent recurrence.

**Never delete WAL or TSDB blocks in production without a verified backup and data-loss assessment.**

## 62. Runbook G — PVC Resize Succeeds on the API Yet the Pod Sees Old Capacity

**Symptom:** `spec.resources.requests.storage` increases, but `df` inside the Pod or `status.capacity` stays unchanged.

1. Verify `StorageClass.allowVolumeExpansion` and CSI plugin version.
2. Compare `PVC.spec.resources.requests` against `PVC.status.capacity` and PV status.
3. Check events and `allocatedResourceStatuses` (if exposed by your Kubernetes version).
4. Confirm the backend block device expanded and the storage pool has quota.
5. Check whether an offline filesystem resize or supported Pod restart/remount is required.
6. Verify disk capacity **inside the container** once expansion finishes.
7. Never lower `spec.resources.requests` below actual capacity to attempt a "rollback."
8. If CSI expansion failed, follow the vendor/controller-approved recovery procedure.
9. If a smaller volume is required, create a separate volume and perform a verified copy/restore.
10. Attach PVC/CSI events and query/disk baselines to the change record.

**Rollback here means fixing capacity allocation or migrating to a new PVC**, not shrinking the live PVC with a YAML revert.

## 63. Runbook H — TSDB Restore Passed Yet Grafana Still Shows No Data

**Symptom:** Blocks exist in the clone and `promtool tsdb list` passes, yet dashboards show empty history.

1. Verify the restored Prometheus `/-/ready` and query directly at timestamps **inside the snapshot window**.
2. Check whether the Grafana datasource UID/URL/tenant actually points to the restored historical instance.
3. Compare `cluster`/`instance`/`job` labels and `external_labels` expected by the dashboard.
4. Check if the default dashboard time range only covers the last few live minutes.
5. Verify whether a remote/global query frontend knows about the historical source or holds stale caches.
6. Confirm restored recording-rule series carry matching metric names and labels.
7. If direct queries succeed while Grafana is empty, fix datasource, selectors, or ACLs.
8. If direct queries also return empty, re-check `skip_head`, blocks, and series coverage.
9. Never dump blocks onto the **live PVC** to work around a query-routing issue.
10. Separate data integrity from query routing/discovery in the incident report.

**Restoring data cleanly and users seeing it in dashboards are two distinct verifications.**

## 64. Runbook I — Backup Checksum Passes Yet Restore Fails

**Symptom:** The SHA-256 manifest passes, but the test Prometheus fails to boot or expected samples are missing.

### Likely Causes

- The hash was computed over a **backup that was already incomplete from the start**.
- `skip_head=true` was used while recent head samples were expected.
- A live TSDB copy captured inconsistent WAL/head state.
- Wrong directory depth on restore, such as copying `snapshots/` instead of the snapshot's contents.
- Incompatible Prometheus binary version or feature flags.
- Missing ownership/permissions/SELinux/`fsGroup` or insufficient disk space on restore.
- Block corruption, overlap, or malformed tombstones/compaction metadata.
- Transfer preserved file bytes while breaking symlink/hardlink semantics or permissions.

### Remediation

1. Keep the original backup **immutable**; never edit it in place to patch errors.
2. Work on a fresh clone for troubleshooting.
3. Inspect the backup manifest for source, version, data window, and `skip_head`.
4. Verify directory layout and block metadata on the clone.
5. Check checksums and permissions separately; hashes never prove application consistency.
6. Read startup logs, `promtool tsdb list`, and sample queries.
7. If the backup itself is flawed, take a fresh backup via a tested method rather than trusting a green hash.
8. Update runbooks and gates so the flaw cannot repeat.

**Only after restore and query checks return valid results can a snapshot serve as rollback evidence.**

## 65. Runbook J — HA Keeps Uptime Yet Pre- and Post-Failback History Is Split

**Symptom:** Replica A holds history before 14:00 and replica B holds samples after 14:00; global queries show gaps, duplicates, or inconsistent series.

1. Construct a UTC timeline per replica covering backup, cutover, and failback.
2. Query history directly against **each replica** rather than solely through global deduplication.
3. Compare `external_labels` and the HA replica identity contract.
4. Inspect WAL and blocks covering before, during, and after the change.
5. Verify whether the remote backend holds complete series rather than assuming it does.
6. Separate genuinely missing samples from query-frontend routing or caching artifacts.
7. **Never manually merge blocks from two replicas into one TSDB path.**
8. If required, restore historical blocks into an isolated instance and handle union/dedup at the query layer.
9. Audit alerting and rule ownership so two replicas do not double-page.
10. Document RPO/data gaps and require regression checks for HA storage changes.

**HA protects availability, not backup/PITR or automatic TSDB merging.** Queries can appear online during a change while two replicas diverge on historical intervals.

## 66. Lab A — Designing RPO/RTO Before Taking a Snapshot

**Lab assumptions:** 15s scrape interval, several hours of head data, 30d retention, 300Gi PVC.

### Given Parameters

| Attribute | Lab Value |
| --- | --- |
| Pre-change snapshot time | 13:50 UTC |
| Failure detected | 14:35 UTC |
| Backup transferred/verified | 13:55 UTC |
| RPO target | 5m |
| RTO target | 30m |
| Measured restore duration | 22m |

### Questions

1. Does the 13:50 snapshot meet the 5-minute RPO for a failure detected at 14:35?
2. Is a 30-minute RTO clearly guaranteed if restore alone took 22 minutes in the lab?
3. If `skip_head=true`, how can RPO worsen?
4. Can you declare "zero data loss" simply because an HA replica kept scraping?

### Answers

1. **Not automatically.** Up to 45 minutes elapsed between snapshot and failure, risking lost recent samples unless another copy exists; RPO must be evaluated from the latest recoverable sample.
2. **Potentially feasible**, yet 22 minutes covers only restore execution; add cutover, validation, alert recovery, and margin.
3. Uncompacted head data older than 13:50 can also be omitted; measure the actual sample cutoff.
4. No; HA provides an additional source only if replica/backend **coverage and recovery are verified**, never guaranteeing PITR.

### Acceptance Criteria

Produce a change plan stating RPO feasibility clearly, fallback sources, stop conditions, and who authorizes proceeding if RPO cannot be met.

## 67. Lab B — Reading Snapshot Structure and Spotting Fake Backups

**Never read, delete, or edit a production TSDB.** Use a mock directory structure in an isolated practice environment:

```text
lab-tsdb/
  01H...A/meta.json
  01H...A/index
  01H...A/chunks/
  01H...B/meta.json
  01H...B/index
  01H...B/chunks/
  wal/
  chunks_head/
  snapshots/20261206T033000Z-a1b2c3d4/
    01H...A/
    01H...B/
    01H...H/   # materialized head block (if present)
```

### Questions

- Is zipping only `lab-tsdb/wal/` a full historical backup?
- If you copy only `snapshots/` without tracking the snapshot name or inventory, is restore straightforward?
- Is copying the entire live directory during compaction safe by default?
- Why is `snapshots/...` on the same PVC not yet a DR backup?

### Answers

- **No:** the WAL does not retain full historical compacted blocks.
- It lacks provenance/metadata and risks misidentifying the root directory; track exact snapshot contents/root, version, and time range.
- **No:** retention deletions, compaction, and head writes mutate files concurrently.
- Losing the PVC can wipe the snapshots inside it; transfer snapshots off-volume.

### Acceptance Criteria

Diagram the flow `snapshot -> transfer -> manifest -> restored NEW TSDB root`, never pointing Prometheus startup directly at `snapshots/`.

## 68. Lab C — Verifying Backup Checksums and Integrity

**Goal:** hash and verify an **existing lab snapshot** without creating extra files inside the course repo being authored.

```bash
# Assumes the lab snapshot directory has already been copied to a backup volume.
cd /mnt/backup-lab/prometheus/verified-snapshot

find . -type f -print0 | LC_ALL=C sort -z | xargs -0 -r sha256sum \
  > /mnt/backup-lab/prometheus/verified-snapshot.sha256

sha256sum -c /mnt/backup-lab/prometheus/verified-snapshot.sha256
```

### Mutation Test

1. Keep the master backup immutable.
2. Copy the snapshot to another test directory.
3. Flip one byte in the **test copy** (never edit the master).
4. Run `sha256sum -c` and verify it fails with a checksum mismatch.
5. Clone cleanly from the master again and verify the checksum passes.

### Question

Does a passing checksum prove the snapshot is queryable?

**Answer:** No. A hash proves only that bytes stayed intact; you still need an application-consistent backup, matching version metadata, and an isolated restore/query test. If an attacker alters both backup and manifest, plain hashes are insufficient—consider signed attestations or immutable storage.

### Acceptance Criteria

Evidence records file count, total bytes, checksum count, UTC creation time, source TSDB path/version, and restore run ID.

## 69. Lab D — Comparing `skip_head=false` vs. `skip_head=true`

**Only on a lab Prometheus with an approved Admin API.** Take two snapshots close together:

```bash
curl -fsS -X POST \
  'http://127.0.0.1:9090/api/v1/admin/tsdb/snapshot?skip_head=false'

curl -fsS -X POST \
  'http://127.0.0.1:9090/api/v1/admin/tsdb/snapshot?skip_head=true'
```

Never take a test snapshot of production and paste outputs into chat. This exercise demonstrates **sample window completeness**.

### Steps

1. Record snapshot names, timestamps, and TSDB version.
2. Transfer both to a separate **off-volume sandbox** and hash them.
3. Restore each snapshot into its own **new data directory**.
4. Query the same target and metric family at timestamps approaching snapshot time.
5. Record the latest recoverable timestamp of each restore, not just folder size.
6. Measure restore runtime and disk footprint.
7. Compare both results against a 5m RPO target.

### Answer

The `skip_head=true` snapshot skips data present only in the head, widening recent history loss. Never assume `snapshot completed at 13:50` equals `latest recoverable sample == 13:50` without querying.

### Acceptance Criteria

Report both measured RPO values, both restore test results, and the resulting backup policy decision (retain head or supplement with WAL-consistent cold/independent backups).

## 70. Lab E — Restoring a CSI Snapshot into a New PVC

**Prerequisites:** Staging Kubernetes cluster with CSI snapshot CRDs/controller/driver, valid `StorageClass`, and lab namespace.

### Step 1 — Confirm the Snapshot Exists

```bash
kubectl -n monitoring-lab get volumesnapshot prometheus-lab-prechange
kubectl -n monitoring-lab describe volumesnapshot prometheus-lab-prechange
```

### Step 2 — Review the New PVC Manifest from Section 26

Fields to verify: `dataSource.kind: VolumeSnapshot`, `apiGroup: snapshot.storage.k8s.io`, source snapshot name, `volumeMode`, `storageClassName`, capacity, and access mode.

### Step 3 — Deploy in Authorized Staging

Never reuse a production PVC name. Use the new claim and a test restore Prometheus Pod with Remote Write and alert notifications disabled.

### Step 4 — Verify Results

| Criterion | Expected |
| --- | --- |
| Snapshot `readyToUse` | `true` |
| New PVC Bound | Yes |
| Pod mount | Zero permission or mount errors |
| TSDB blocks | `promtool tsdb list` passes on clone |
| Prometheus Ready | Yes |
| Historical queries | Samples present across snapshot window |
| Notifications / Remote Write | Zero traffic reaching production |

### Negative Scenario

If `VolumeSnapshotClass.driver` mismatches the source PVC, the test must **BLOCK** rather than falling back to ad-hoc volume copying. If the live snapshot is crash-consistent, the restore test must verify actual WAL replay and TSDB integrity.

## 71. Lab F — Retention Rollback After Blocks Have Already Been Purged

**Tabletop exercise only**—never lower production retention to test this.

### Scenario

```text
12:00 full 30-day history backup taken
12:10 new 7-day retention applied
12:30 blocks from days 8–30 deleted
12:40 retention compliance violation discovered
12:45 retention reverted to 30 days
```

### Questions

1. Does the live server automatically regain the 30-day history?
2. If you overwrite the live TSDB with the 12:00 snapshot, what happens to 12:00–12:45 samples?
3. What is the lower-risk recovery path?

### Answers

1. **No.** Cleanup already deleted the blocks.
2. Recent 12:00–12:45 samples risk being lost on overwrite, and naive file mixing risks overlaps or format corruption.
3. Keep the live TSDB running and restore the snapshot into an **isolated historical instance**; if combined reads are needed, design a proper query federation layer verifying labels, ranges, and RPO.

### Acceptance Criteria

The change record documents data recovery scope, storage access, historical read architecture, and compliance sign-off—never closing merely because old YAML was reapplied.

## 72. Lab G — Canary `--storage.tsdb.path` Change and Stop-Condition Check

**Environment:** two lab PVCs; revision A points to the source TSDB, revision B points to the restored target TSDB.

### Sample Baseline

```text
Before (revision A):
  Pod Ready: true
  Critical targets expected/active: 12/12
  Oldest retained data: 30 days
  prometheus_tsdb_head_series: 450000
  Alert rule evaluation failures: 0/15m
  PVC used: 180Gi/300Gi

Expected after (revision B):
  Same critical target identities and metric families
  Historical query windows unchanged up to snapshot RPO
  No corruption, OOM or unexpected retention cleanup
  PVC headroom >= prescribed budget
```

### Steps

1. Backup, off-volume checksum, and new-PVC restore test PASS.
2. Stop only the **lab replica** and switch mount/path via lab GitOps revision.
3. Watch startup, WAL replay, compaction logs, and `/-/ready`.
4. Query 24h/7d/30d windows with identical labels and fixed evaluation timestamps.
5. Check `up` and last-sample freshness once scrapes resume.
6. Check rule evaluation output and the Alertmanager test receiver.
7. Compare CPU/RSS, disk usage, and query p95 against baseline.
8. If critical historical series are missing, **stop** and keep the original PVC untouched.
9. Once passing, retain the old PVC per policy instead of deleting it immediately.
10. Attach timeline plus actual RTO and RPO.

### Answer

If the Pod is Ready yet oldest queries return only 2 minutes of data, **FAIL** even if `up=1`. Fix the mount/path or restore source rather than "passing provisionally" with a promise to fix later.

## 73. Lab H — Failback Drill and Post-Cutover RPO Assessment

**Tabletop/staging only.**

### Scenario

```text
13:40  Backup snapshot completed and verified
14:00  Switch to new PVC B
14:15  Queries on B fail
14:20  Failback to original PVC A
14:30  Service and queries restored
```

### Practice Steps

1. Measure RTO from failure 14:15 -> full recovery 14:30 = **15 minutes** (modeled).
2. Identify the **latest recoverable sample** on PVC A at 14:20; never assume A captured scrapes while B was active.
3. Check whether 14:00–14:20 samples exist in an HA peer or remote backend.
4. Build an incident timeline listing old/new PVC identities and config/image digests.
5. Run read-only queries per source to map gaps and overlaps.
6. Decide whether B should be mounted into a historical read-only instance to inspect 14:00–14:20 data.
7. Re-verify alerting and rules after failback.
8. Write a follow-up specifying new preflight checks before retrying the migration.

### Answer

**Volume failback restores uptime yet leaves a data gap**, because PVC A stopped receiving updates after 14:00. A 15-minute RTO does not prove a 5-minute RPO. Measure the actual latest recoverable timestamp or prove another HA/remote source retained those samples.

### Acceptance Condition

Record both `SERVICE_RECOVERED` and `DATA_RECOVERY_ASSESSED` separately rather than collapsing them into one "PASS" box. Review failback evidence before closing the change.

## 74. Self-Assessment Exercises (30 Questions with Answers)

### Exercise 1 — Is a TSDB Snapshot on the Same PVC Already a DR Backup?

**Answer:** No. PVC corruption or deletion can wipe both live data and snapshot together. Transfer it to storage outside the failure domain, verify checksums, and test restore.

### Exercise 2 — How Does `skip_head=true` Affect RPO?

**Answer:** It skips data residing only in the TSDB head, widening the missing recent-sample gap when restoring solely from the snapshot. Measure the latest recoverable timestamp rather than treating snapshot time as an exact cutoff.

### Exercise 3 — Is a File-Level Backup While Prometheus Is Writing Guaranteed Consistent?

**Answer:** No. WAL writes, head updates, compaction, and block deletions mutate concurrently. Use the TSDB snapshot API or a graceful-stop cold backup; live CSI snapshots must be tested for crash consistency.

### Exercise 4 — Why Is Copying Only `wal/` Insufficient for 30 Days of History?

**Answer:** Compacted historical samples live inside ULID block directories. The WAL protects recent head data for crash recovery, not the entire retention window.

### Exercise 5 — Why Can Copying Only Blocks Without `wal/` Lose Data?

**Answer:** Recent samples have not yet compacted into persistent blocks. Omitting WAL/head can yield cleaner block copies at the cost of a larger RPO gap.

### Exercise 6 — Is the Snapshot Admin API Enabled by Default?

**Answer:** No. It requires `--web.enable-admin-api`; restrict network/auth and require approval because the Admin API also exposes data-modification and deletion endpoints.

### Exercise 7 — Does Snapshot API Success Equal a Passing Restore Test?

**Answer:** No. It only creates a local snapshot inside the data directory. You still need off-volume transfer, checksums, isolated restore, and time-range queries.

### Exercise 8 — Is a Kubernetes `VolumeSnapshot` Guaranteed Application-Consistent?

**Answer:** No. It operates at the CSI/storage layer and may be only crash-consistent; coordinate application quiescing or run a restore test to confirm TSDB health.

### Exercise 9 — What Risk Does `VolumeSnapshotClass` `deletionPolicy: Delete` Carry?

**Answer:** Deleting the `VolumeSnapshot` Kubernetes object can trigger deletion of the underlying backend snapshot. Choose retention and ownership per DR policy so cleanup never destroys change-protection backups.

### Exercise 10 — Are `persistentVolumeReclaimPolicy` and `VolumeSnapshotClass.deletionPolicy` the Same?

**Answer:** No. PV `reclaimPolicy` governs the PV lifecycle after PVC release; snapshot `deletionPolicy` governs underlying `VolumeSnapshotContent`/backend snapshots. Review both independently.

### Exercise 11 — A PVC Grew from 100Gi to 200Gi; Does Reverting YAML to 100Gi Shrink It?

**Answer:** No. Kubernetes does not support shrinking PVs/PVCs directly that way; handle resize errors via CSI recovery or migrate/restore onto a new smaller volume if shrinking is truly required.

### Exercise 12 — Does Changing Retention 30d -> 7d -> 30d Restore the Older 23 Days?

**Answer:** No. Blocks purged by retention do not come back automatically. You must restore from a verified backup or remote store if available and verify coverage.

### Exercise 13 — Why Doesn't Backing Up Prometheus Cover Alertmanager Too?

**Answer:** A TSDB snapshot captures only metrics blocks. Alertmanager configs/silences/state, Grafana dashboards, Prometheus rules, and secrets require separate backups and version control.

### Exercise 14 — Do Two HA Prometheus Replicas Protect Against a Bad Retention Edit Applied to Both?

**Answer:** No. Both replicas apply the same erroneous config. HA boosts availability, not protection against bad config or deletion—immutable backups and restore testing are still mandatory.

### Exercise 15 — Why Pin Image Digests and TSDB Format Versions?

**Answer:** Newer binaries can alter WAL/block formats, native histogram support, or flags; directories written by newer versions are not always safely readable on downgrade.

### Exercise 16 — A Snapshot Checksum Passes Yet Test Prometheus Fails to Start; Is the Backup Valid?

**Answer:** No. Hashes verify bytes only. The snapshot might lack head data, be nested at the wrong folder depth, mismatch versions, or suffer inconsistency. Always require an isolated restore test.

### Exercise 17 — RPO Is 5m, Snapshot Finished at 13:50, Failure Occurred at 14:35; Is RPO Met?

**Answer:** No. The latest recoverable sample sits up to 45 minutes or more behind failure time (even worse if head was skipped). Another verified backup, HA peer, or remote source is required.

### Exercise 18 — RTO Is 30m and Lab Restore Took 22m; Can You Guarantee Compliance?

**Answer:** Not yet. Account for volume provisioning, mount permissions, WAL replay, query validation, cutover steps, and on-call response time. Rehearse end-to-end.

### Exercise 19 — Why Query at Timestamps Inside the Backup Window?

**Answer:** A restored instance only holds samples up to snapshot time; querying at `now()` later can return empty due to staleness/lookback even when all TSDB history is intact.

### Exercise 20 — Can `up=1` Prove 30 Days of History Were Restored?

**Answer:** No. `up=1` reflects only current scrape health; query historical ranges across metric families and inspect oldest/latest sample timestamps.

### Exercise 21 — Should You Run Restore Tests Directly Against the Master Immutable Backup Directory?

**Answer:** No. Startup can trigger WAL replay or compaction and modify files in place. Always restore onto a disposable clone and leave the master read-only.

### Exercise 22 — Should a Restored Test Instance Use Production Remote Write Tokens?

**Answer:** No. It could push duplicate or stale samples and corrupt HA deduplication; disable outbound Remote Write and alerting or point strictly to isolated test targets.

### Exercise 23 — Does Copying a Backup to Another Storage Account in the Same Region Protect Against Regional Outages?

**Answer:** No. Evaluate failure domains and keep a verified copy accessible if the primary region, account, or KMS keys become unavailable.

### Exercise 24 — Does Remote Write Automatically Restore Local TSDB Blocks Verbatim?

**Answer:** No. Senders can lag or drop samples, receivers apply distinct retention/dedup/label rules, and they seldom offer verbatim local-block rehydration. Treat remote storage as DR only once recovery is proven.

### Exercise 25 — Does `readyToUse=true` Guarantee Cross-Zone Restore Works?

**Answer:** No. Storage drivers may restrict topology or cross-zone restores; test provisioning a PVC in the target zone and verify mounting and queries.

### Exercise 26 — A Snapshot Succeeded in `snapshots/` on the Same PVC; Can You Delete the Original PVC?

**Answer:** No. Same-PVC snapshots can perish with the PVC. Transfer off-volume, verify hashes and restore first, then retire the original PVC only under approved change lifecycle rules.

### Exercise 27 — After Rolling Back to the Old PVC, Are the 20 Minutes of Samples Written to the New PVC Preserved There?

**Answer:** Not automatically. The old PVC lacks scrapes recorded while the new PVC ran. Measure the gap, check HA/remote copies, and never merge TSDB files haphazardly.

### Exercise 28 — PVC Usage Is 85%, a Snapshot Spikes Disk Usage, and Compaction Runs Concurrently; What Is the Risk?

**Answer:** Exhausting disk headroom needed for WAL, compaction, and snapshots breaks TSDB appends. Enforce capacity headroom, monitoring, and stop conditions.

### Exercise 29 — Why Store Config Hashes Alongside Snapshots?

**Answer:** Data may restore intact while mismatched `external_labels`, rules, retention, or remote-write settings cause No Data or duplicate alerts. Source-of-truth revisions ensure faithful reproduction.

### Exercise 30 — When Can a Storage Change Be Closed?

**Answer:** Off-domain backup verified, restore drill passed, deployed revision/digest matches approval, scrapes/queries/rules/alerts meet SLOs, history meets RPO, any gaps assessed, and rollback timeline plus evidence archived.

## 75. Pre- and Post-Storage-Change Acceptance Checklist (80 Points)

### A. Context, Ownership, and Risk

1. Change ID, business purpose, and affected clusters/instances documented?
2. Clarified whether target is Prometheus server, Agent mode, or another backend?
3. Architecture diagram covers local TSDB, HA replicas, Remote Write, object storage, and query layer?
4. Impact accurately classified across retention, PVC, TSDB path, CSI driver, or binary?
5. Owners, reviewers, storage admins, and on-call assigned?
6. RPO defined by **latest recoverable sample**, not just snapshot timestamp?
7. RTO covers end-to-end recovery and tolerable scrape/alert downtime?
8. Clear distinction drawn between config rollback, volume failback, and data restore?
9. Compliance, retention, and legal-hold review completed before reducing history?
10. Deployment stop criteria defined **before** starting the change?
11. HA coverage and per-replica failure domains documented?
12. Expected historical windows and critical metric families recorded?

### B. Version, Filesystem, and Baseline

13. Exact Prometheus binary, version, and image digest recorded?
14. Helm, Operator, CRD, `StorageClass`, and CSI versions pinned or evidenced?
15. Runtime `--storage.tsdb.path`, `mountPath`, and `subPath` verified?
16. Retention time/size, WAL compression, and feature flags recorded?
17. PVC used/free, available storage, and quotas measured pre-change?
18. Blocks, WAL, `chunks_head`, and head series inventoried?
19. Compaction/retention cleanup cycles and peak disk usage checked?
20. Baseline recorded for target count/`up`, samples/s, and rule/query latency?
21. Underlying filesystem/CSI confirmed compatible with Prometheus TSDB?
22. Permissions, `fsGroup`, SELinux/AppArmor, and mount access modes verified?
23. Avoided NFS or filesystems incompatible with Prometheus POSIX TSDB requirements?
24. Query baselines recorded for historical data at 1h/24h/7d timestamps?
25. Expected labels and `external_labels` for HA/global queries recorded?

### C. Backup Strategy and Snapshots

26. Rationale documented for choosing TSDB snapshot API, cold copy, or CSI snapshot?
27. Verified Admin API is disabled by default and enabled only with security approval?
28. Method, path, network, authentication, and authorization restricted for the Admin API?
29. Impact of `skip_head=true` on recent samples and RPO understood?
30. `skip_head` chosen from business RPO requirements rather than speed alone?
31. Snapshot API returned `status=success` and a server-supplied snapshot name?
32. On-disk snapshot path verified?
33. Sufficient free disk confirmed for snapshot, head block, and compaction headroom?
34. Snapshot transferred **off-PVC / outside the failure domain** before the change?
35. Copy tool confirmed to preserve file contents, permissions, and links?
36. Checksum/manifest generated post-transfer and verified on the copy?
37. Backups encrypted at rest and in transit per security policy?
38. Zero keys, secrets, or tokens leaked into artifacts or PR logs?
39. Backup ownership, ACLs/auditing, retention, and deletion guards configured?
40. Internal snapshots cleaned only after the external backup is verified?

### D. CSI/PVC and Recoverability

41. CSI driver supports `VolumeSnapshot` and restore in the real topology?
42. `VolumeSnapshotClass.driver` matches the CSI driver and source `StorageClass`?
43. `VolumeSnapshotClass.deletionPolicy` checked (`Delete` vs. `Retain`)?
44. PV `reclaimPolicy` reviewed **separately**?
45. `VolumeSnapshot.status.readyToUse` and `VolumeSnapshotContent` binding confirmed?
46. Snapshot/backup confirmed restorable into the intended zone, node, or region?
47. Sufficient capacity available for the new PVC and minimum snapshot restore size?
48. Restore PVC `dataSource` references the right snapshot name, kind, and `apiGroup`?
49. Access mode, `volumeMode`, `StorageClass`, and permissions compatible?
50. Restore instance uses a **new PVC**, never writing into the live PV?
51. Zero possibility of two Prometheus processes writing to one data directory?
52. For live CSI snapshots, crash/application consistency tested?
53. For PVC expansion, `allowVolumeExpansion` and filesystem resize verified?
54. Never promised direct PVC shrinking via YAML revert?
55. When changing `StorageClass`/node/zone, failback path tested?

### E. Restore Drill and Data Correctness

56. Clone built from a **verified backup** while keeping the master immutable?
57. Restored directory structure placed at the TSDB root, not nested under `snapshots/`?
58. No mismatched WAL/head files mixed into TSDB snapshot blocks?
59. Restore binary version/features compatible with the source snapshot?
60. Lab instance isolated from production DNS, network, auth, Remote Write, and Alertmanager?
61. Zero production credentials/secrets mounted into the restore test?
62. `promtool tsdb list` and block metadata checks PASS on the clone?
63. Lab Prometheus startup, `/-/ready`, and logs clean with zero corruption?
64. Historical series queried at fixed UTC timestamps within the snapshot window?
65. Min/max recoverable sample timestamps and actual RPO measured?
66. Metric families, labels, recording-rule outputs, and gaps checked?
67. End-to-end restore RTO measured, not just file-copy duration?
68. Capacity and performance of restored storage logged?
69. Restore test failure treated as a hard BLOCKER regardless of passing checksums?
70. Evidence records restore drill ID, owner, versions, and UTC timestamps?

### F. Deployment, Rollback, and Audit

71. Pre-change verified backup tied to the approved release SHA/commit/artifact?
72. Progressive rollout/canary bounded to a single failure domain?
73. Readiness, target coverage, and remote queues monitored after cutover?
74. Query p95, memory/CPU, WAL/compaction, and free PVC space within budget?
75. Historical queries verified up to the retention boundary with zero unexpected gaps?
76. Rule evaluations, Alertmanager delivery, and Grafana queries healthy?
77. Rollback path clear: config revert, old PVC failback, or snapshot restore?
78. Never claimed "zero loss" when post-snapshot samples remain unrecovered?
79. Old PVCs and backups retained until observation window closes with approval?
80. Change closed only when **service is healthy, historical data is verified, RPO/RTO are assessed, and evidence is reviewable**?

## 76. Summary: Back Up Properly Before Storage Changes, Roll Back What Actually Broke

Prometheus TSDB/storage changes are safe only with a **restorable backup** and a **pre-tested recovery workflow**. Having backup files on disk is not the same as having restorable data; having an old config revision is not the same as recovering purged samples.

### Five Core Principles

1. **Understand TSDB:** blocks hold compacted history; WAL, `chunks_head`, and head protect recent samples. Never copy, delete, or merge live files casually.
2. **Independent, consistent backups:** prefer the Prometheus TSDB snapshot API or an intentional cold copy; live CSI snapshots must prove consistency. Copy off-PVC, checksum, encrypt, and govern retention.
3. **Test restores, not just snapshots:** boot a clone in an isolated instance, verify startup/blocks, run PromQL at historical timestamps, and measure the latest recoverable sample.
4. **Match rollback to the real failure:** reverting config cannot restore retention-purged blocks; failing back to an old PVC can leave cutover-window samples behind; downgrading binaries may fail to read newer WAL formats.
5. **Preserve evidence and RPO/RTO:** backup identity, image/version digests, manifests/hashes, actual data windows, canary/rollback actions, historical query checks, and reviewer approvals.

```text
Change proposal + data obligation
  -> Risk / RPO / RTO / version and capacity baseline
  -> TSDB snapshot / cold backup / CSI snapshot
  -> OFF-VOLUME copy + SHA256 + retention controls
  -> ISOLATED restore and historical query test
  -> Approved source-of-truth artifact
  -> Canary / progressive change
  -> Runtime + historical SLO verification
  -> Close with evidence OR stop and recover/rollback
```

**Decision point:** A configuration change can be rolled back at the config layer; once data has been purged or on-disk formats altered, recovery requires restoring from a compatible backup under accepted RPO bounds. Never close an incident simply because Grafana shows green live metrics while historical data or alerts are silently gone.

### Official Documentation for Version-Specific Verification

- [Prometheus — Storage: layout, WAL/head, snapshots, backup, compaction, and retention](https://prometheus.io/docs/prometheus/latest/storage/)
- [Prometheus — HTTP API: TSDB snapshot, `skip_head`, Admin API security](https://prometheus.io/docs/prometheus/latest/querying/api/#snapshot)
- [Prometheus — Querying API: `runtimeinfo`, `flags`, `config`, TSDB status, `query_range`](https://prometheus.io/docs/prometheus/latest/querying/api/)
- [Prometheus — Configuration reference: storage TSDB retention options](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus — Prometheus command-line storage flags](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/)
- [Prometheus — `promtool tsdb list`, `analyze`, and versioned commands](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
- [Prometheus — Remote Write tuning and WAL queue risks](https://prometheus.io/docs/practices/remote_write/)
- [Prometheus — Security model and admin API risks](https://prometheus.io/docs/operating/security/)
- [Prometheus — Alerting/recording rule operations](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Kubernetes — Volume Snapshots: CRDs, driver, lifecycle, `dataSource`](https://kubernetes.io/docs/concepts/storage/volume-snapshots/)
- [Kubernetes — Volume Snapshot Classes and `deletionPolicy`](https://kubernetes.io/docs/concepts/storage/volume-snapshot-classes/)
- [Kubernetes — StorageClasses: `reclaimPolicy` and volume expansion](https://kubernetes.io/docs/concepts/storage/storage-classes/)
- [Kubernetes — Persistent Volumes and resize limitations](https://kubernetes.io/docs/concepts/storage/persistent-volumes/)
- [Kubernetes — Configure a Pod to use a PVC](https://kubernetes.io/docs/tasks/configure-pod-container/configure-persistent-volume-storage/)
- [Prometheus Operator — API reference for Prometheus and storage options](https://prometheus-operator.dev/docs/api-reference/api/)
- [Grafana — Prometheus data source troubleshooting](https://grafana.com/docs/grafana/latest/datasources/prometheus/troubleshooting/)
