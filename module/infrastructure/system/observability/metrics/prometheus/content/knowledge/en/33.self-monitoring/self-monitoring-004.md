# Monitoring WAL, Compaction, and Disk Write Health

A Prometheus cluster ingests 100,000 samples/second. Dashboards still render historical data, yet after a cardinality surge the disk starts filling up: the <code>wal/</code> directory grows rapidly, compaction slows down, scrapes flip to <code>up=0</code>, and logs record <code>no space left on device</code>. The on-call team plans to delete a few WAL segments to free space. That is a dangerous move: the WAL holds data not yet persisted into blocks, and deleting it manually can lose samples and break crash recovery.

This lesson explains how to perform **internal Prometheus monitoring** using TSDB's own metrics alongside **independent signals from the OS/PVC**. We must answer three distinct questions: **Can WAL be written and synced? Can blocks be compacted and stored? Does the filesystem holding the TSDB still have free space, inodes, and write capability?** Only by separating these three layers can dashboards and alerts avoid false positives or miss a data-loss incident.

This lesson belongs to the **Internal Monitoring** chapter of the **OBSERVABILITY_METRICS_PROMETHEUS** module: operating Prometheus from the time-series/scrape/discovery model through PromQL, TSDB, recording/alerting rules, Grafana, and performance/cardinality tuning. The numbers, paths, and instance names below are **illustrative fixtures**; lab commands are read-only and never delete WAL, checkpoints, blocks, or PVCs.

> **Version scope:** metric names and TSDB internals can differ across Prometheus Server, Agent mode, and releases. Examples are checked against official storage documentation and Prometheus metric source code. Always verify actual series at <code>/metrics</code> on the running binary; never treat a missing metric as proof the TSDB is healthy.

## 1. Learning Objectives

After this lesson, learners will be able to:

1. Describe the flow **scrape → append Head/WAL → checkpoint/truncate WAL → persistent block → compaction/retention**.
2. Distinguish WAL durability from TSDB blocks, post-restart crash recovery, and long-term storage.
3. Identify WAL segments, checkpoints, <code>chunks_head/</code>, ULID blocks, <code>meta.json</code>, <code>index</code>, and <code>chunks</code>.
4. Monitor <code>prometheus_tsdb_wal_writes_failed_total</code>, <code>prometheus_tsdb_wal_fsync_duration_seconds</code>, WAL storage size, corruption, and truncation failures.
5. Monitor compaction counts, compaction duration histogram, <code>prometheus_tsdb_compactions_failed_total</code>, and checkpoint/head truncation errors.
6. Correctly interpret <code>prometheus_tsdb_head_samples_appended_total</code>, <code>prometheus_tsdb_head_series</code>, and the difference between ingest rate, cardinality, and disk growth.
7. Measure actual capacity, available bytes, free inodes, read-only filesystems, and disk I/O via node-exporter/PVC telemetry.
8. Understand why <code>storage.tsdb.retention.size</code> is not a hard cap for WAL + head + compaction transient space.
9. Use PromQL to compute error increases, mean fsync duration, compaction latency, and capacity ratios without confusing Counter, Summary, Histogram, and Gauge types.
10. Use independent alerts to detect Prometheus down or unwritable disks even when Prometheus itself cannot scrape itself.
11. Diagnose ENOSPC, inode exhaustion, permission denied, read-only filesystems, disk stalls, slow compaction, and WAL corruption.
12. Build capacity forecasts incorporating bytes/sample, retention, WAL/head overhead, and compaction buffer.
13. Run read-only labs, rule-checking canaries, and non-destructive incident runbooks.

## 2. Sample Write Path Diagram and Where Each Failure Occurs

~~~mermaid
flowchart TD
  EX["Exporters / Metrics endpoints"] --> SC["Scrape + metric relabel"]
  SC --> APP["TSDB appender / Head"]
  APP --> WAL["WAL segments<br/>write log for recovery"]
  APP --> HEAD["Head in memory + mmap chunks_head"]
  WAL --> CK["Checkpoint / truncate old<br/>when safe"]
  HEAD --> BLOCK["Create 2-hour block<br/>chunks + index + meta.json"]
  BLOCK --> COMP["Background compaction<br/>merge into larger blocks"]
  COMP --> RET["Retention / delete expired blocks"]
  WAL -. "Disk writes/fsync" .-> FS["Filesystem/PVC<br/>bytes, inodes, I/O, readonly"]
  HEAD -. "Mmap chunks" .-> FS
  BLOCK -. "Temp + persistent writes" .-> FS
  COMP -. "Temp read/write" .-> FS
  RET -. "Free disk after cleanup" .-> FS
  FS --> OBS["Node exporter / kubelet PVC stats<br/>and external monitoring"]
~~~

**Important:** The WAL is not a long-term backup layer. It is a write-ahead log to recover **Head data not yet persisted into blocks**; TSDB can still lose data if the filesystem/PVC fails or if errors occur before data is synced. A local Prometheus TSDB **does not gain replicas automatically** just because its Pod runs on Kubernetes.

## 3. TSDB Directory Layout on Disk

Abridged example from Prometheus documentation:

~~~text
data/
├── 01H...BLOCK_A/
│   ├── chunks/
│   │   └── 000001
│   ├── index
│   ├── meta.json
│   └── tombstones
├── 01H...BLOCK_B/
│   ├── chunks/
│   ├── index
│   └── meta.json
├── chunks_head/
│   └── 000001
└── wal/
    ├── 000000123
    ├── 000000124
    └── checkpoint.000000122/
        └── 00000000
~~~

| Component | Purpose | What NOT to do |
|---|---|---|
| <code>wal/</code> | Logs Head recovery records, including samples/series records | Do not manually delete segments to free disk space |
| <code>wal/checkpoint...</code> | Checkpoints supporting replay/truncation | Do not delete just because it looks "old" |
| <code>chunks_head/</code> | Memory-mapped Head chunks | Do not mistake for persistent blocks safe to delete freely |
| ULID block directory | Compacted/persisted data for a time range | Do not manually delete while Prometheus is running |
| <code>index</code> | Maps series labels/chunks for queries | Do not treat as a disposable cache |
| <code>meta.json</code> | Min/max time metadata and compaction info | Do not hand-edit to "fix" timestamps |
| <code>tombstones</code> | Logical deletion markers inside a block | Logical deletion does not immediately free all disk space |

The real storage path comes from `--storage.tsdb.path` (default `data/` relative to the process working directory). On Kubernetes, it usually resides on a PVC mount; never assume `/prometheus` without reading runtime flags and Pod mounts.

## 4. What Does the WAL Protect During a Prometheus Restart?

By TSDB design, new samples enter the Head and are written to the WAL so they can be replayed after a crash/restart before durable blocks are cut. WAL segments default to **128 MiB** per documentation and retain at least **three WAL files**, or more to cover roughly **two hours** of data (or longer under high ingest).

Startup may need to:

1. Inspect existing persistent blocks.
2. Read the latest checkpoint if present.
3. Replay valid WAL segments (and related Head data) to reconstruct series/samples not yet in blocks.
4. Resume scraping/ingesting once TSDB is ready.

If the WAL is corrupted or missing segments, the newest data window may be lost. **Never diagnose WAL corruption by trial-deleting <code>wal/</code> in production**. Recovery must follow an authorized snapshot/backup runbook, assessing RPO and forensic evidence.

## 5. Initial Blocks and Background Compaction

Prometheus flushes samples into initial **roughly two-hour blocks**. Background compaction then merges multiple small blocks into larger spans. Per storage documentation, the maximum span of a compacted block is roughly **10% of retention time** or **31 days**, whichever is smaller.

Compaction needs to:

- **Read** source blocks.
- **Write** a new destination block (chunks, index, and metadata).
- Verify data consistency.
- Only upon success can eligible source blocks be removed.

Consequently, **disk usage can spike temporarily during compaction**, because source and destination coexist. Alerts on free bytes must leave buffer for this; a Grafana panel looking only at `retention.size` will not reflect peak disk usage.

## 6. WAL Is Not Compaction, Checkpointing Is Not Retention

| Operation | Purpose | Observable signals |
|---|---|---|
| WAL append | Log new samples for recovery | <code>prometheus_tsdb_wal_writes_failed_total</code> |
| WAL fsync | Sync WAL writes per TSDB mechanism | <code>prometheus_tsdb_wal_fsync_duration_seconds</code> |
| WAL checkpoint | Retain replay-needed data while truncating WAL | Checkpoint creations/failures |
| WAL truncation | Remove WAL portions no longer needed for Head | Truncation duration/failures |
| Head block creation | Convert a portion of Head into a persistent block | Head truncate/compaction logs, head metrics |
| Background compaction | Merge persistent blocks | <code>prometheus_tsdb_compactions_total</code>, duration/failures |
| Retention | Delete eligible blocks by time/size | Time/size retention counters and disk |

For example, `prometheus_tsdb_wal_storage_size_bytes` rises and drops periodically after checkpoints/truncation; seeing it **not drop over a 10-minute window** does not prove an error. Correlate **ingest rate, compaction timing, checkpoint failures, available disk, and TSDB logs**.

## 7. WAL Self-Monitoring Metric Group

The following names are verified against Prometheus TSDB WAL metrics; availability depends on release/mode:

| Metric | Type | How to read |
|---|---|---|
| <code>prometheus_tsdb_wal_writes_failed_total</code> | Counter | Failed WAL writes; any increase warrants attention |
| <code>prometheus_tsdb_wal_fsync_duration_seconds</code> | Summary | Fsync duration; use <code>_sum</code>/<code>_count</code> for mean |
| <code>prometheus_tsdb_wal_storage_size_bytes</code> | Gauge | Bytes in WAL directory; cyclic growth/shrinkage |
| <code>prometheus_tsdb_wal_segment_current</code> | Gauge | Index of segment currently being written, not count of segments |
| <code>prometheus_tsdb_wal_corruptions_total</code> | Counter | WAL corruption events; investigate immediately |
| <code>prometheus_tsdb_wal_truncations_failed_total</code> | Counter | Failed WAL truncations |
| <code>prometheus_tsdb_wal_truncate_duration_seconds</code> | Summary | High-level WAL truncation duration |
| <code>prometheus_tsdb_checkpoint_creations_failed_total</code> | Counter | Checkpoint creation errors |
| <code>prometheus_tsdb_checkpoint_deletions_failed_total</code> | Counter | Old checkpoint deletion errors |

Watch out for **similarly named metrics with different scopes**: `prometheus_tsdb_wal_truncations_failed_total` tracks write-log truncation; `prometheus_tsdb_head_truncations_failed_total` tracks head truncation; `prometheus_tsdb_checkpoint_creations_failed_total` tracks checkpoint creation. Never swap these names in alerts.

## 8. Compaction and Head Metric Group

| Metric | Type | Operational meaning |
|---|---|---|
| <code>prometheus_tsdb_compactions_total</code> | Counter | Number of compactions executed |
| <code>prometheus_tsdb_compactions_failed_total</code> | Counter | Failed compactions; investigate with logs |
| <code>prometheus_tsdb_compaction_duration_seconds</code> | Histogram | Compaction duration distribution; <code>_bucket/_sum/_count</code> |
| <code>prometheus_tsdb_compaction_populating_block</code> | Gauge | Whether a new block is currently being populated (when present in release) |
| <code>prometheus_tsdb_head_series</code> | Gauge | Series currently in Head |
| <code>prometheus_tsdb_head_chunks</code> | Gauge | Head chunk count (distinct from bytes) |
| <code>prometheus_tsdb_head_samples_appended_total</code> | CounterVec | Samples appended to Head by <code>type</code> (version-dependent) |
| <code>prometheus_tsdb_head_truncations_failed_total</code> | Counter | Head truncation errors |
| <code>prometheus_tsdb_reloads_failures_total</code> | Counter | TSDB block reload failures |
| <code>prometheus_tsdb_data_replay_duration_seconds</code> | Gauge | Duration of on-disk data replay at TSDB startup |

**Do not treat low compaction counts as an absolute error.** When there are not enough blocks to merge, compaction may not run in a short window. Conversely, **high compaction counts are not necessarily good** if high ingest/churn forces frequent compactions and saturates disk I/O.

## 9. Separating "Write Succeeded" from "Scrape Succeeded"

An exporter can return HTTP 200 while Prometheus loses the ability to write TSDB if the filesystem is full/read-only or WAL append fails. Observation layers:

~~~text
Exporter HTTP 200
    ≠
Sample appended to Head
    ≠
WAL safely synced
    ≠
Persistent block compacted
    ≠
Block backed up / replicated
~~~

`up=1` only reflects a successful target scrape per scrape semantics, not that the entire storage/backup path is healthy. `scrape_samples_scraped` is the sample count received from the target in one scrape, **not** all samples ultimately persisted; metric relabeling, timestamp/duplicate/out-of-order checks, and append errors can all make actual written sample counts differ.

## 10. Ingest Rate and Cardinality Bloat WAL and Blocks

~~~promql
# Total samples/s recorded by the appender by sample type.
sum by (instance, type) (
  rate(prometheus_tsdb_head_samples_appended_total[5m])
)

# Active series count in TSDB Head.
prometheus_tsdb_head_series

# New series creation rate, reflecting churn.
rate(prometheus_tsdb_head_series_created_total[5m])
~~~

**Cardinality**, **sample rate**, and **series churn** are distinct axes:

- 10,000 series scraped every 15 seconds generates a higher sample rate than 10,000 series scraped every 60 seconds.
- 100,000 steady active series incur different disk index/memory costs than 100,000 constantly renamed series.
- Classic histograms multiply series by buckets; native histograms have different encoding/size.
- Every new Pod UID, dynamic label, or request ID forces TSDB to allocate a new series and increases pressure on index/WAL.

Do not try to fix disk issues by setting a huge `scrape_interval` if it destroys the resolution needed for alerts/SLOs. Prioritize stripping unnecessary labels, reducing cardinality at the source, applying sample limits carefully, and re-measuring.

## 11. WAL Size Is a Gauge; Do Not Use `rate()` as if It Were a Counter

~~~promql
# Current bytes: can rise and drop with truncation.
prometheus_tsdb_wal_storage_size_bytes

# Difference between end and start of window (Gauge), for trend observation only:
delta(prometheus_tsdb_wal_storage_size_bytes[1h])

# Estimated linear slope in bytes/sec, noisy across checkpoints:
deriv(prometheus_tsdb_wal_storage_size_bytes[1h])
~~~

Because `prometheus_tsdb_wal_storage_size_bytes` is a **Gauge that can legitimately decrease**, `rate()`—built for reset-aware Counters—is semantically wrong. `delta()`/`deriv()` can still be negative during normal cleanup; never alert on a single positive slope alone.

Combine with:

~~~promql
# Actual failed WAL writes in 10 minutes:
increase(prometheus_tsdb_wal_writes_failed_total[10m]) > 0

# Failed checkpoint creations:
increase(prometheus_tsdb_checkpoint_creations_failed_total[30m]) > 0
~~~

When a counter is absent because the metric is unexported or Prometheus is down, the expression can return **no series** instead of 0; independent availability monitoring is required.

## 12. Fsync Duration: Mean, Quantiles, and Summary Limits

`prometheus_tsdb_wal_fsync_duration_seconds` is a Summary in the referenced implementation. It has:

~~~text
prometheus_tsdb_wal_fsync_duration_seconds_sum
prometheus_tsdb_wal_fsync_duration_seconds_count
prometheus_tsdb_wal_fsync_duration_seconds{quantile="0.99"}  # if Summary exports quantiles
~~~

Mean fsync duration per **Prometheus instance**:

~~~promql
sum by (instance) (
  rate(prometheus_tsdb_wal_fsync_duration_seconds_sum[5m])
)
/
clamp_min(
  sum by (instance) (
    rate(prometheus_tsdb_wal_fsync_duration_seconds_count[5m])
  ),
  1e-9
)
~~~

The unit is **seconds/fsync**, not seconds/scrape. If `count` does not increment in the window and division only relies on `clamp_min`, the mean becomes meaningless; add a gate:

~~~promql
increase(prometheus_tsdb_wal_fsync_duration_seconds_count[5m]) > 0
~~~

**Never average Summary quantiles** across multiple Prometheus instances and call it fleet-wide p99. Per-instance Summary quantiles cannot be merged like histogram buckets; a global distribution requires histogram instrumentation or per-instance analysis.

## 13. Compaction Duration: Histogram Measures Compaction Runs, Not WAL Fsync

~~~promql
# p95 duration per Prometheus instance, when enough events/buckets exist.
histogram_quantile(
  0.95,
  sum by (instance, le) (
    rate(prometheus_tsdb_compaction_duration_seconds_bucket[6h])
  )
)

# Compaction mean duration:
sum by (instance) (
  rate(prometheus_tsdb_compaction_duration_seconds_sum[6h])
)
/
clamp_min(
  sum by (instance) (
    rate(prometheus_tsdb_compaction_duration_seconds_count[6h])
  ),
  1e-9
)
~~~

Compactions can be **infrequent** (unlike 15s scrapes). If a six-hour window contains very few events, p95 estimation is statistically weak; inspect counts and raw logs. Never compare compaction p95 with scrape duration p95—they are two operations with completely different frequencies and functions.

## 14. Do Not Monitor Compaction Latency While Ignoring Failures

~~~promql
# Compaction errors in 30 minutes.
increase(prometheus_tsdb_compactions_failed_total[30m]) > 0

# Whether compaction events occurred in six hours.
increase(prometheus_tsdb_compactions_total[6h]) > 0

# Head truncation errors.
increase(prometheus_tsdb_head_truncations_failed_total[30m]) > 0

# WAL truncation errors.
increase(prometheus_tsdb_wal_truncations_failed_total[30m]) > 0
~~~

Compaction failures can result from **I/O errors, ENOSPC, missing permissions, read-only mounts, corrupted blocks, or process shutdown**, not necessarily excessive CPU. Logs showing block ULID/TSDB path and error codes are essential; the Counter only tells you failures happened.

**Not every compaction failure causes immediate data loss.** TSDB can keep ingesting into WAL/Head while background blocks stop merging and disk consumption grows. Conversely, zero compaction errors **does not prove the WAL write path is safe**. Monitor both counter groups independently.

## 15. Disk Write Capability: Must Be Monitored Outside TSDB

Relying solely on `prometheus_tsdb_wal_...` to alert on disk errors has a blind spot: when Prometheus hangs or dies because it cannot write, it **cannot emit new self-metrics**. You need an independent source observing the filesystem:

| Source | Metric / check | Meaning |
|---|---|---|
| node-exporter | <code>node_filesystem_avail_bytes</code> | Space allocatable to unprivileged processes |
| node-exporter | <code>node_filesystem_size_bytes</code> | Total size of the corresponding filesystem |
| node-exporter | <code>node_filesystem_readonly</code> | Whether the filesystem is mounted read-only |
| node-exporter | <code>node_filesystem_files_free</code> / <code>node_filesystem_files</code> | Free/total inodes (for inode-based filesystems) |
| node-exporter | <code>node_filesystem_device_error</code> | Error when exporter reads filesystem stats |
| kubelet PVC stats | <code>kubelet_volume_stats_available_bytes</code> / <code>capacity_bytes</code> | PVC available/capacity if CSI/kubelet provides it |
| kubelet PVC stats | <code>kubelet_volume_stats_inodes_free</code> / <code>inodes</code> | PVC inodes if supported by exporter |
| OS/kubelet | I/O logs, filesystem remounts, PVC events | Actual root cause |

**`free_bytes` differs from `avail_bytes`** on filesystems with reserved blocks: `avail_bytes` is more accurate for processes without privilege to use reserved blocks. Make sure node exporter is inspecting **the exact mount containing TSDB**, not the node's root filesystem if the PVC is mounted elsewhere.

## 16. PromQL for Host-Direct Filesystems

If Prometheus TSDB sits on mountpoint `/var/lib/prometheus` **accurately monitored by node-exporter**:

~~~promql
# Available ratio of the filesystem holding TSDB.
node_filesystem_avail_bytes{
  mountpoint="/var/lib/prometheus",
  fstype!~"tmpfs|overlay"
}
/
node_filesystem_size_bytes{
  mountpoint="/var/lib/prometheus",
  fstype!~"tmpfs|overlay"
}

# Filesystem remounted read-only.
node_filesystem_readonly{mountpoint="/var/lib/prometheus"} == 1

# Inode free ratio, where filesystem type uses meaningful inodes.
node_filesystem_files_free{mountpoint="/var/lib/prometheus"}
/
node_filesystem_files{mountpoint="/var/lib/prometheus"}
~~~

The `mountpoint=...` selectors here are **fixtures**; in Kubernetes, node-exporter typically sees mountpoints **in the host namespace**, whereas Prometheus sees mount paths inside the container. Matching string paths on a dashboard **does not prove** both metrics describe the same underlying device.

If multiple nodes use the same mountpoint name, preserve `instance` or `device`; never `sum` filesystem ratios across hosts and treat them as a single PVC.

## 17. PromQL for Kubernetes PVCs When Volume Stats Exist

When Prometheus uses PersistentVolumeClaim `prometheus-data-0` in namespace `monitoring`, you can track:

~~~promql
# Available ratio of the PVC, if kubelet/CSI exports the metric.
kubelet_volume_stats_available_bytes{
  namespace="monitoring",
  persistentvolumeclaim="prometheus-data-0"
}
/
kubelet_volume_stats_capacity_bytes{
  namespace="monitoring",
  persistentvolumeclaim="prometheus-data-0"
}
~~~

Do not assume every CSI driver exports `kubelet_volume_stats_*`. Some backends do not supply node volume stats, leaving metrics absent or partial. PVC status from `kube-state-metrics` like `kube_persistentvolumeclaim_status_phase` reflects **Kubernetes object state**, not measured free bytes or actual writes.

With HA replicas, each Prometheus Pod typically has its own PVC. Check each PVC/Pod individually; a global PromQL sum can hide one replica whose disk is full.

## 18. I/O Pressure: A Non-Full Disk Can Still Fall Behind on Writes

Even when a disk is not full, WAL fsync jumping from milliseconds to hundreds of milliseconds risks backlog and scrape/ingest delays. Observe:

~~~promql
# Bytes written/sec on the block device, not exclusive to Prometheus.
rate(node_disk_written_bytes_total[5m])

# Fraction of window disk had I/O activity, approximate busy fraction.
rate(node_disk_io_time_seconds_total[5m])

# Time spent writing I/O (seconds/s), not per-WAL-fsync latency.
rate(node_disk_write_time_seconds_total[5m])
~~~

`node_disk_*` metrics measure **block devices on the node**, which may include other workloads or dm/NVMe/RAID layers; a networked PVC does not necessarily map 1:1. Do not divide the rate of `node_disk_write_time_seconds_total` by the rate of `node_disk_written_bytes_total` and call it p99 latency per WAL write.

To investigate, combine cloud block-volume IOPS/latency/queue depth, kubelet/CSI alerts, `iostat`, or authorized infrastructure dashboards; correlate I/O spikes with slow `fsync` and block compaction windows.

## 19. Size Retention Is Not a Hard Cap

Key Prometheus Server flags:

~~~text
--storage.tsdb.path=/prometheus
--storage.tsdb.retention.time=15d
--storage.tsdb.retention.size=400GB
--storage.tsdb.wal-compression
~~~

`retention.time` and `retention.size` apply to persistent blocks, and **whichever condition triggers first can delete old blocks**. Storage docs state:

- WAL and `chunks_head/` are **included in the total size calculation for size retention**, yet **retention only deletes persistent blocks** and does not delete WAL/head to enforce a hard disk quota.
- During compaction, **source and destination blocks exist simultaneously**; peak on-disk usage can temporarily exceed the retention size.
- Expired block cleanup runs in the background and can lag; blocks must expire completely to qualify for time-based deletion.
- Prometheus recommends setting `retention.size` to at most **80–85% of provisioned disk**, leaving buffer for compaction/head/WAL.

**Example:** On a 500 GiB disk/PVC, a 450 GiB size retention is too tight. Consider around 400–425 GiB or lower depending on WAL/head peaks, compression, disk I/O, and other data sharing the filesystem. The 15–20% buffer is a starting rule of thumb, **not a guarantee** for workloads with large cardinality spikes.

## 20. Capacity Calculation from Ingest Rate (Estimate, Not Absolute Prediction)

Per Prometheus Storage docs, a rough model:

~~~text
block_data_bytes
  ≈ retention_seconds × ingested_samples_per_second × bytes_per_sample

disk_required
  > block_data_bytes + WAL/head + index/metadata
    + temporary compaction space + operating headroom
~~~

Example with **100,000 samples/s**, **7 days retention**, assuming **2 bytes/sample** in blocks:

~~~text
7 days                = 604,800 seconds
Samples               = 100,000 × 604,800 = 60,480,000,000
Compressed block data ≈ 60.48 billion × 2 bytes = 120.96 GB (decimal)
~~~

**120.96 GB covers only expected data blocks**, excluding full series index, per-series metadata, uncompacted WAL, Head mmap chunks, compression variance, tombstones, and transient compaction space. A high-cardinality job can consume more bytes/sample; histograms/native histograms also change actual sizes.

Never use 2 bytes/sample to estimate **raw WAL segments**: WAL holds replay records and per docs is generally larger than compressed blocks. In HA with two independent replicas, compute capacity separately per disk/replica, rather than sizing one replica and treating the whole fleet as identical.

## 21. Capacity Example During an Abnormal Cardinality Surge

Suppose before deploy:

~~~text
Ingest:       100,000 samples/s
Head series:  3,000,000
WAL dir:      ~8 GiB
Free disk:    180 GiB
~~~

After deploying instrumentation that adds `user_id` to labels:

~~~text
Ingest:       250,000 samples/s
Head series:  15,000,000
WAL dir:      ~21 GiB and growing
Free disk:    70 GiB
~~~

Do not immediately delete the WAL. Focus on the **source of new series**, identify the exploding metric/label cardinality, and roll back instrumentation or trim series at the source per change procedures. Simultaneously assess disk headroom for compaction and preservation of existing data.

Metrics to correlate:

~~~promql
prometheus_tsdb_head_series

rate(prometheus_tsdb_head_series_created_total[5m])

sum by (instance) (
  rate(prometheus_tsdb_head_samples_appended_total[5m])
)

prometheus_tsdb_wal_storage_size_bytes
~~~

For large applications, consider `promtool tsdb analyze` on an authorized **offline snapshot/backup** and read-only APIs to inspect top label cardinality; never run TSDB-mutating operations on production just to measure.

## 22. "Disk Full" Errors Take Multiple Forms

| Symptom | Explanation | Evidence to check |
|---|---|---|
| <code>no space left on device</code> | Available bytes exhausted | <code>df -h</code>, PVC available, WAL/head |
| <code>no space left on device</code> while bytes remain | Possible **inode exhaustion** | <code>df -i</code>, inode metrics |
| <code>read-only file system</code> | FS mount switched to RO | `node_filesystem_readonly`, mount/kubelet/kernel logs |
| <code>permission denied</code> | UID/GID, volume ownership/SELinux/AppArmor | File permissions, security context |
| <code>input/output error</code> | Backend/device/CSI/network disk error | Kernel/CSI logs and storage health |
| <code>fsync slow</code> | Disk I/O queue, noisy neighbor, burst limits | Fsync duration + node/cloud disk I/O |
| Compaction fail writing block | Missing temp disk, metadata/index error | Compaction failure counter + TSDB logs |
| WAL truncation fail | Checkpoint/truncate I/O or corruption | WAL truncation/checkpoint metrics + logs |
| Very long replay after restart | Large WAL or slow storage | Replay duration, WAL size, ingest |
| Scrapes still UP yet query data gaps | Backpressure or append failures | WAL writes failed, samples appended, query consistency |

**Do not lump everything into "Prometheus CPU is high"**: if the filesystem went read-only, adding CPU will not help. If inodes ran out, freeing blocks via retention policy may take time; verify the real filesystem and choose a data-preserving remedy.

## 23. Storage Errors Are High-Priority Signals

Example counter increases that should trigger alerts:

~~~promql
increase(prometheus_tsdb_wal_writes_failed_total[5m]) > 0

increase(prometheus_tsdb_wal_corruptions_total[1h]) > 0

increase(prometheus_tsdb_compactions_failed_total[30m]) > 0

increase(prometheus_tsdb_checkpoint_creations_failed_total[30m]) > 0

increase(prometheus_tsdb_head_truncations_failed_total[30m]) > 0
~~~

**Counter resets:** series can reset on Prometheus restart; `increase` handles resets but still relies on samples within the window. If Prometheus dies before a second scrape, this query may return empty. Monitoring outside the failure domain must supplement with `up`, endpoint, and disk alerts.

Whether a counter increments once, continuously, or across multiple counters dictates different severity and remediation. For example, a WAL write failure sits right on the ingest path and needs fast action; a compaction failure after one attempt may warrant trend inspection while ingest continues.

## 24. Monitoring Whether "Prometheus Is Alive" Must Live Outside Prometheus

~~~mermaid
flowchart LR
  TARGET["App/exporter targets"] --> P["Prometheus A<br/>TSDB on PVC A"]
  P -->|"self-scrape /metrics"| P
  MON["Monitoring B / external blackbox"] -->|"GET /-/ready / metrics"| P
  NODE["node-exporter / kubelet PVC stats"] --> MON
  MON --> ALERT["Alertmanager / on-call"]
  P -. "If P is down, P itself cannot alert" .-> ALERT
~~~

Prometheus self-scraping `localhost:9090/metrics` is hugely valuable for TSDB counters and latency, yet insufficient to report when the process itself dies. Design an **external watcher** or independent monitor:

1. Poll `/-/ready` or scrape `/metrics` from outside with appropriate auth/TLS.
2. Read disk/PVC stats via a collector separate from the monitored Prometheus.
3. Route alerts through an independent path able to operate when one Prometheus TSDB is down.
4. In HA Prometheus, verify each replica and its storage individually, not only globally deduplicated query results.

An error counter not incrementing is **not** healthy if the metric is stale or the Prometheus process is no longer running.

## 25. Alerting Rules for WAL Write Failures

Example critical rule group (place in a rules file validated for your Prometheus release):

~~~yaml
groups:
  - name: prometheus-storage-health
    interval: 30s
    rules:
      - alert: PrometheusWALWriteFailures
        expr: |
          increase(prometheus_tsdb_wal_writes_failed_total[5m]) > 0
        for: 0m
        labels:
          severity: critical
        annotations:
          summary: "Prometheus WAL has write failures"
          description: "Check TSDB path/PVC/ENOSPC/RO/I/O for {{ $labels.instance }}"

      - alert: PrometheusWALCorruption
        expr: |
          increase(prometheus_tsdb_wal_corruptions_total[1h]) > 0
        for: 0m
        labels:
          severity: critical
        annotations:
          summary: "Prometheus TSDB WAL corruption detected"
~~~

**Why no high threshold:** a single WAL write failure or detected corruption can jeopardize the latest data and demands immediate investigation. However, real response SLA and severity depend on SLOs, HA replicas, data loss impact, and independent monitoring.

**Limitation:** if the process dies right after the error, Prometheus's own rules may never evaluate or notify. External monitoring of Prometheus and its volume remains mandatory.

## 26. Alerting Rules for Compaction, Checkpoints, and Head

~~~yaml
groups:
  - name: prometheus-compaction-health
    interval: 30s
    rules:
      - alert: PrometheusCompactionFailures
        expr: |
          increase(prometheus_tsdb_compactions_failed_total[30m]) > 0
        for: 0m
        labels:
          severity: warning
        annotations:
          summary: "TSDB compaction failed; check disk and blocks"

      - alert: PrometheusCheckpointCreationFailures
        expr: |
          increase(prometheus_tsdb_checkpoint_creations_failed_total[30m]) > 0
        for: 0m
        labels:
          severity: warning
        annotations:
          summary: "TSDB WAL checkpoint creation failed"

      - alert: PrometheusHeadTruncationFailures
        expr: |
          increase(prometheus_tsdb_head_truncations_failed_total[30m]) > 0
        for: 0m
        labels:
          severity: warning
        annotations:
          summary: "TSDB head truncation failed"
~~~

These alerts can start as warning on first occurrence, yet should escalate if accompanied by near-full disk, WAL write failures, or repeated errors. Alert fatigue can be managed via Alertmanager grouping/routing; **never silence corruption or WAL failure signals completely**.

## 27. Alerting on Disk/PVC Capacity: Use the Right Source and Denominator

Example using **kubelet PVC stats** when available:

~~~yaml
groups:
  - name: prometheus-external-disk
    rules:
      - alert: PrometheusPVCFreeSpaceLow
        expr: |
          (
            kubelet_volume_stats_available_bytes{
              namespace="monitoring",
              persistentvolumeclaim=~"prometheus-data-.*"
            }
            /
            kubelet_volume_stats_capacity_bytes{
              namespace="monitoring",
              persistentvolumeclaim=~"prometheus-data-.*"
            }
          ) < 0.15
        for: 15m
        labels:
          severity: warning
        annotations:
          summary: "Prometheus PVC below 15% available capacity"
~~~

**Resource names here are examples:** change namespace/PVC naming and align labels if kubelet emits multiple copies for the same PVC. Apply only when metrics truly measure the **volume holding TSDB**; never use PVC "Requested storage" from KSM as free bytes.

With a node-exporter watching the actual TSDB mountpoint:

~~~promql
(
  node_filesystem_avail_bytes{mountpoint="/var/lib/prometheus"}
  /
  node_filesystem_size_bytes{mountpoint="/var/lib/prometheus"}
) < 0.15
~~~

Add separate alerts for:

~~~promql
node_filesystem_readonly{mountpoint="/var/lib/prometheus"} == 1

(
  node_filesystem_files_free{mountpoint="/var/lib/prometheus"}
  /
  node_filesystem_files{mountpoint="/var/lib/prometheus"}
) < 0.10
~~~

**Never state "15% free is always safe."** When compaction writes a large block, required temporary buffer can exceed 15%; use historical compaction/WAL peaks, alert ahead of real volume thresholds, and monitor time-to-exhaustion.

## 28. Disk Forecasts Can Be Wrong When WAL/Compaction Are Cyclic

PromQL:

~~~promql
# Estimated available bytes after 4 hours,
# based on a linear fit over the past 6h of data.
predict_linear(
  node_filesystem_avail_bytes{
    mountpoint="/var/lib/prometheus"
  }[6h],
  4 * 3600
) < 0
~~~

`predict_linear` works on Gauges yet extrapolates using a **linear** model. TSDB disk usage moves in steps and cycles: WAL grows then truncates, compaction temporarily duplicates blocks, retention cleanup frees disk, and backfills or traffic spikes alter the slope. Therefore:

- Use forecasting only as a **supporting signal**, never the sole decision-maker.
- With low free space and rising WAL or compaction failures, prioritize actual values and failure counters.
- Exclude or annotate windows with PVC resizes, migrations, or snapshots.
- Verify at least a few compaction/retention cycles before locking thresholds.

A slow p99 fsync alert should also be evaluated against disk class baseline and Summary semantics; never apply a 10ms threshold uniformly across all networked storage.

## 29. Do Not Use `retention.size` to Guarantee "20 GiB Spare"

Example:

~~~text
PVC capacity:                  500 GiB
storage.tsdb.retention.size:   425 GiB
WAL + chunks_head peak:         55 GiB
Compaction transient:           65 GiB
Other files/metadata:            8 GiB

Temporary peak total: 425 + 55 + 65 + 8 = 553 GiB > 500 GiB
~~~

These numbers are a **hypothetical risk model**, not fixed Prometheus overhead ratios. Even though 425 GiB equals 85% of the PVC, high ingest/churn and compaction peaks can still fill the disk. Measure empirical WAL/head/compaction peaks to pick a lower retention size, expand capacity, or split shards.

If you lower retention, block deletion **does not necessarily occur immediately** and cannot delete uncompacted WAL. Hence, changing a retention flag when nearly out of disk **cannot be relied upon as an instant rescue**.

## 30. Read-Only APIs and OS Commands to Inspect the Right Path

### Prometheus HTTP API

~~~bash
# READ-ONLY, access only within authorized network/permissions.
curl -fsS 'http://127.0.0.1:9090/api/v1/status/flags'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/runtimeinfo'
curl -fsS 'http://127.0.0.1:9090/api/v1/status/tsdb'
curl -fsS 'http://127.0.0.1:9090/api/v1/targets?state=active'
~~~

From `/status/flags`, note path and retention flags if exported by the API/version. `/status/tsdb` gives API-level head/cardinality stats but **does not replace** filesystem free bytes.

### OS, Read-Only

~~~bash
# Read space and inodes of the filesystem holding TSDB,
# executed in the right mount namespace (host or container).
df -h /prometheus
df -i /prometheus

# Compute logical size of TSDB parts only,
# requires read permission and exact path; can cost I/O on large disks.
du -sh /prometheus/wal /prometheus/chunks_head
~~~

Under heavy load, `du` on large directories incurs I/O cost; rely on existing metrics and pick low-impact windows or snapshots/backups. **Never run** `rm`, `truncate`, `fsck`, `chown -R`, or manual compaction on a live TSDB as a "test". If lacking mount read access, log the blocker and coordinate with the infrastructure owner.

## 31. Monitoring Prometheus Agent Mode Differs from Server Mode

Prometheus Agent mode targets **scrape and remote-write**, not serving queries/local TSDB blocks like a full Prometheus Server. Agent has a WAL/queue and metrics prefixed with `prometheus_agent_...`, such as:

~~~promql
prometheus_agent_active_series
prometheus_agent_samples_appended_total
prometheus_agent_corruptions_total
prometheus_agent_truncate_duration_seconds
~~~

**Do not copy Server compaction dashboards verbatim** onto Agent mode and treat missing `prometheus_tsdb_compactions_total` as an error. Agent does not share the same persistent TSDB block/compaction lifecycle for local querying. However, disk errors, Agent WAL, and remote write availability still require monitoring.

Additionally, a Prometheus Server with `remote_write` enabled still keeps a local WAL for Head/TSDB; **remote_write queue backlog** and remote backend write errors form a separate layer. Healthy WAL appends do not prove the remote destination received all samples, and remote write failures do not by themselves prove local WAL corruption.

## 32. Slow Restart Incidents: Reading Replay Duration in Context

~~~promql
# Gauge reflecting startup replay duration of on-disk data.
prometheus_tsdb_data_replay_duration_seconds

# Current WAL bytes Gauge.
prometheus_tsdb_wal_storage_size_bytes

# Series count after startup and replay.
prometheus_tsdb_head_series
~~~

**Do not** run `rate(prometheus_tsdb_data_replay_duration_seconds[5m])` as if it were a Counter; it is the duration of a single replay reported as a Gauge. Right after Prometheus restarts, check readiness/health endpoints, replay/chunk logs, WAL size, disk I/O, RAM limits, and the scrape gap window.

If startup takes a very long time:

1. Confirm the PVC actually mounted the right volume rather than a fresh `emptyDir`.
2. Check disk I/O/latency and WAL/checkpoint warnings.
3. Check for recent cardinality spikes making Head replay heavy.
4. Never delete WAL to "boot faster" without an approved data-loss decision.
5. If an HA replica remains up, ensure query/global dedup serves data while one copy replays.

## 33. Configuring a Minimal Self-Scrape Job

~~~yaml
# prometheus.yml snippet, used per Prometheus instance.
scrape_configs:
  - job_name: prometheus-self
    scrape_interval: 15s
    static_configs:
      - targets: ["127.0.0.1:9090"]
        labels:
          component: prometheus
~~~

This example assumes the Prometheus web endpoint shares the loopback network namespace and permits HTTP metric reads. In real deployments with HTTPS/auth/proxies, or sidecar/cross-namespace setups, adjust `scheme`, `tls_config`, auth, and target address. Never expose Prometheus web UI to the Internet just for self-scrape.

**Signals to watch:**

~~~promql
up{job="prometheus-self"}
scrape_samples_scraped{job="prometheus-self"}
prometheus_tsdb_wal_writes_failed_total
prometheus_tsdb_compactions_failed_total
~~~

With multiple replicas, each scrapes itself; ensure labels/identities remain distinct when aggregated in global monitoring, and never sum replicated counters carelessly.

## 34. Suggested Grafana Dashboard for Storage Health

| Panel group | Query/source | Interpretation |
|---|---|---|
| Ingest samples/s | <code>rate(prometheus_tsdb_head_samples_appended_total[5m])</code> | Head ingest by type |
| Active series | <code>prometheus_tsdb_head_series</code> | Head cardinality |
| Series churn/s | <code>rate(prometheus_tsdb_head_series_created_total[5m])</code> | Rapid series creation |
| WAL bytes | <code>prometheus_tsdb_wal_storage_size_bytes</code> | WAL growth/truncation cycle |
| WAL write failures | <code>increase(prometheus_tsdb_wal_writes_failed_total[10m])</code> | Write errors near ingest |
| WAL fsync mean | <code>rate(..._sum)/rate(..._count)</code> | Seconds/fsync per instance |
| WAL corruptions | <code>increase(prometheus_tsdb_wal_corruptions_total[1h])</code> | Replay/recovery integrity impacted |
| Checkpoint/truncation failures | Corresponding failure counters | Head/WAL cleanup path |
| Compaction failures | <code>increase(prometheus_tsdb_compactions_failed_total[1h])</code> | Writing/merging persistent blocks |
| Compaction durations | Histogram <code>prometheus_tsdb_compaction_duration_seconds</code> | Distribution across events |
| Disk/PVC available | node-exporter or kubelet volume stats | Real available capacity |
| Inodes, readonly | <code>node_filesystem_files_free</code>/<code>readonly</code> | Not just bytes |
| Disk I/O pressure | node-exporter/cloud storage telemetry | Fsync/compaction slowdown |
| Readiness from external source | Blackbox/external scraper | Detects Prometheus process down |
| Last reload/startup | Prometheus runtime API and TSDB logs | Replay/volume issues |

In Grafana, label units clearly: **bytes**, **bytes/s**, **seconds**, **seconds/fsync**, **samples/s**, **active series**. Choose a time range spanning several compaction/WAL cycles; a "Last 5m" dashboard can hide a multi-hour decline in free disk.

## 35. Runbook: Prometheus Suddenly Cannot Write TSDB

This is a **safe incident response procedure prioritizing data preservation**. Operations modifying volumes, retention, resources, or TSDB contents may only occur under incident/change policy with verified backups and rollback.

### Step 1 — Define Scope

Record:

~~~text
Prometheus instance/replica: ...
Actual data path: ...
PVC / node / volume ID: ...
Storage mode: Server / Agent: ...
First failed append (UTC): ...
Last successful scrape/query: ...
Current external readiness: ...
HA replica health: ...
~~~

If multiple HA replicas fail simultaneously, check **shared failure domains**: same storage class, shared network disk, node pressure, or configuration/churn bugs, rather than assuming each Pod failed independently.

### Step 2 — Read Errors from Independent Sources

- Node/PVC available bytes and free inodes.
- Read-only filesystem indicator and kernel/CSI/cloud disk events.
- External watcher confirming whether Prometheus still serves endpoints.
- Scrape samples and WAL/compaction counters near failure time, if Prometheus still serves metrics.

**Never take a stalled Grafana panel as proof the application stopped receiving traffic**: Prometheus may simply have lost write capability.

### Step 3 — Classify the Failure Type

| Evidence | Direction |
|---|---|
| <code>wal_writes_failed</code> rising, disk bytes low | Direct WAL write capability impaired |
| WAL writes fine, `compactions_failed` rising | Background block compaction failing |
| <code>head_truncations_failed</code> rising | Head conversion/truncation after block creation failing |
| Checkpoint/truncation failures rising | WAL cleanup path failing |
| `Readonly=1` | Filesystem remounted or volume/CSI failure |
| Free inodes near 0 | ENOSPC from metadata inodes, not just bytes |
| Fsync duration spiking, disk not full | Disk latency/IOPS saturation/noisy neighbor |
| Only one replica down | Volume, node, secret/path differences across replicas |

### Step 4 — Reduce Ingest Pressure Safely

If there is a cardinality spike:

- Identify the latest instrumentation/exporter change.
- Prioritize rolling back unnecessary dynamic labels, e.g. `user_id`/`request_id`/raw path.
- Evaluate reducing cardinality at the source or adjusting scrape policy with approval; **never** drop critical SLO metrics haphazardly.
- With HA/remote backends, confirm global queries still cover sources and fresh data.

Limiting new ingest slows future WAL growth, yet **does not delete WAL already required for replay**.

### Step 5 — Restore Capacity at the Right Layer

When disk shortage is confirmed, runbook options include expanding the PVC/volume if the storage class supports it, adding shards/instances with a historical data plan, or tuning retention **after evaluation**. Never manually delete files inside `wal/`, `chunks_head/`, or blocks to trade data for quick free space.

If block/WAL corruption has occurred, **preserve evidence and take a snapshot/backup** before any recovery step; deleting corrupted WAL/blocks, if unavoidable, is a last resort carrying data loss risk, never a default lab trick.

### Step 6 — Post-Recovery Verification

~~~promql
up{job="prometheus-self"}

increase(prometheus_tsdb_wal_writes_failed_total[10m])

increase(prometheus_tsdb_compactions_failed_total[1h])

prometheus_tsdb_wal_storage_size_bytes

prometheus_tsdb_head_series
~~~

Compare before/after for **disk available, inodes, read-only, fsync duration, append rate, and compaction state**. Also verify SLO/recording rules have data and alerts are not masked by Prometheus's own gap.

### Step 7 — Close with Evidence, Not Just "Pod Running"

An incident should not be closed solely because the Pod restarted cleanly. Prove the path **scrape → append/WAL → compaction → disk capacity** is healthy, HA/remote sources are intact, and any lost data window is recorded in the incident report.

## 36. Quick Diagnostic Table

| Symptom | Check first | Do NOT jump to conclusion |
|---|---|---|
| WAL bytes climbing steadily | Ingest/churn and checkpoint timing | "WAL corrupt" just from high size |
| WAL writes failure > 0 | Filesystem bytes/inodes/RO/permissions | "Network scrape error" |
| Compaction duration climbing | Disk IO, block size, event count | "All scrapes are slow" |
| No compaction for 15 minutes | Available blocks, `minBlockDuration` | "Compaction is dead" |
| Compactions failed rising | Logs, ENOSPC, corrupt block | "Just delete the newest block" |
| WAL corruption rising | Logs/backup/RPO/volume health | "Delete `wal` to clear error" |
| WAL fsync p99 rising | Disk latency/class/queue depth | "Disk is out of space" |
| Disk avail low yet WAL small | Blocks/index/other data/snapshots | "WAL is the culprit" |
| `retention.size` set yet FS full | WAL/head/compaction peaks and cleanup delay | "Retention is definitely broken" |
| Filesystem read-only | Kernel/CSI/cloud volume | "Just add more RAM" |
| Disk bytes free yet ENOSPC | Inodes, quotas/reservations | "Byte measurement is wrong" |
| Head series spikes suddenly | Label cardinality/exporter change | "Pod count scaled proportionally" |
| Ingest samples/s drops | Scrape health, appends, source targets | "Traffic dropped" |
| Slow startup replay | WAL/chunks size, IO, memory | "Delete WAL to boot fast" |
| One HA replica UP, replica B DOWN | Per-instance PVC/Node | "Entire HA cluster is healthy" |
| Prometheus does not self-alert | External monitoring architecture | "A good WAL alert rule is enough" |
| node-exporter disk free = 90% yet PVC full | Different mountpoint/volume mapping | "PVC telemetry must be wrong" |
| PVC metric absent | CSI volume stats support | "Disk is gone" |
| Compaction OK yet remote backend missing samples | Remote write queue/receiver | "Local WAL guarantees remote delivery" |
| Agent compaction metrics absent | Agent mode lacks full block compaction | "TSDB compaction failed" |

## 37. Lab A — Classifying WAL, Compaction, and Head Metrics

**Goal:** observe TSDB metrics **read-only**, without inducing artificial write or compaction errors. Use a sandbox Prometheus or a production Prometheus with read access.

### Step 1 — Query Metric Families

~~~bash
curl -fsS --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=prometheus_tsdb_wal_storage_size_bytes'

curl -fsS --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=prometheus_tsdb_head_series'

curl -fsS --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=prometheus_tsdb_compactions_total'

curl -fsS --get 'http://127.0.0.1:9090/api/v1/query' \
  --data-urlencode 'query=prometheus_tsdb_wal_writes_failed_total'
~~~

### Step 2 — Fill In the Table

| Metric | Type | Value | Trend | Failure scope |
|---|---|---|---|---|
| WAL bytes | Gauge | ... | Cyclic rise/drop | WAL storage |
| WAL writes failed | Counter | ... | Only watch increases | Writes |
| Head series | Gauge | ... | Cardinality | RAM/index/WAL |
| Compactions total | Counter | ... | Increments per event | Background compaction |

### Step 3 — Explain

For rising WAL bytes, state **two additional conditions** to inspect before calling it abnormal (e.g., rising ingest, checkpoint errors, available disk, compaction lag). Never rely on a single rising gauge to conclude failure.

**PASS Lab A:** accurately name Counter/Gauge/Histogram/Summary, identify metric sources, and execute no mutating API calls.

## 38. Lab B — Measuring Fsync Average and Compaction Histogram Correctly

### Step 1 — Fsync Summary

~~~promql
rate(prometheus_tsdb_wal_fsync_duration_seconds_sum[5m])
/
clamp_min(
  rate(prometheus_tsdb_wal_fsync_duration_seconds_count[5m]),
  1e-9
)
~~~

The result is seconds/fsync **per matching labelset**. If the metric exists on only one TSDB instance, `sum` is unnecessary. Across multiple replicas, preserve instance/replica labels properly.

### Step 2 — Compaction Histogram

~~~promql
histogram_quantile(
  0.95,
  sum by (instance, le) (
    rate(prometheus_tsdb_compaction_duration_seconds_bucket[6h])
  )
)

increase(prometheus_tsdb_compaction_duration_seconds_count[6h])
~~~

Read both event counts and durations; if `count` barely grew, p95 is statistically weak. WAL Summary quantiles must never be summed/averaged to compute global p95.

**PASS Lab B:** clearly explain why fsync Summary mean uses `_sum/_count`, while compaction histogram p95 uses `_bucket` keeping `le`.

## 39. Lab C — Reconciling Filesystem and PVC (Read-Only)

In a Kubernetes cluster with an observable Prometheus PVC:

~~~bash
# READ-ONLY object inventory.
kubectl get pvc -n monitoring
kubectl get pods -n monitoring -o wide

# Do not modify storage or restart Pods in the lab.
~~~

In Prometheus:

~~~promql
kubelet_volume_stats_available_bytes{namespace="monitoring"}

kubelet_volume_stats_capacity_bytes{namespace="monitoring"}

node_filesystem_avail_bytes

node_filesystem_readonly
~~~

### Questions

1. Which PVC is actually mounted by the Prometheus Pod for `storage.tsdb.path`?
2. Are `kubelet_volume_stats_*` exported by the CSI driver?
3. Does node-exporter see the corresponding mountpoint or only the root FS?
4. Are disk bytes, free inodes, and readonly signals all covered?
5. Why is `kube_persistentvolumeclaim_resource_requests_storage_bytes` from KSM only **requested capacity**, not remaining free bytes?

**PASS Lab C:** document exact volume/namespace/host mount mapping; if CSI stats are absent, record "source unavailable" and plan supplementation rather than faking free bytes from PVC requests.

## 40. Lab D — Capacity and Transient Compaction

Hypothetical figures:

~~~text
Samples/s:                    100,000
Retention:                    7 days
Block bytes/sample estimate:  2
PVC capacity:                 500 GiB
WAL + Head peak estimate:     55 GiB
Compaction overlap estimate:  65 GiB
~~~

**Question 1:** How many theoretical bytes of block data?

~~~text
100,000 × 7 × 86,400 × 2 = 120,960,000,000 bytes
                         ≈ 120.96 GB decimal
                         ≈ 112.65 GiB
~~~

**Question 2:** Counting only block data + WAL/Head peak + compaction overlap, roughly how much space is needed at minimum?

~~~text
112.65 + 55 + 65 = 232.65 GiB
~~~

This still excludes index/metadata, other files, and anomaly buffer. Never conclude a 233 GiB PVC is enough. Measure **actual bytes/sample** and historical disk usage across at least a few compaction cycles.

**Question 3:** Why is `retention.size=450GiB` on a 500 GiB PVC risky? Because head/WAL and compaction overlap add on top and can exceed capacity. Never treat `retention.size` as a hard quota.

**PASS Lab D:** convert GB vs GiB accurately and argue why headroom is necessary.

## 41. Lab E — Designing Alerts That Still Detect Prometheus Dying

**Architecture exercise—do not shut down production.** Given two monitors:

~~~text
Prometheus A: self-scrapes /metrics; writes WAL/TSDB on PVC A.
Monitor B: scrapes A and node/PVC exporter independently; has an Alertmanager route.
~~~

### Questions

1. If Prometheus A hits ENOSPC and dies, why isn't `increase(prometheus_tsdb_wal_writes_failed_total[5m])` running inside A guaranteed to alert?
2. Can Monitor B alert via `up{job="prometheus-a"} == 0`?
3. When A vanishes from service discovery, the `up` series can become stale; how does Monitor B need expected target inventory / absent detection?
4. Should disk/PVC stats be collected by an agent outside A?
5. Does HA replica B of Prometheus A automatically rescue replica A's WAL?

Independent hints:

~~~promql
# In Monitor B, while target A exists in SD:
up{job="prometheus-a"} == 0

# In Monitor B, when A disappears from SD and up series vanishes:
absent_over_time(up{job="prometheus-a"}[10m])
~~~

`absent_over_time` only detects when all series matching the selector are missing; it will not identify an individual missing replica/instance if another target remains in the job. Per-replica checks require external expected inventory and per-instance rules.

**PASS Lab E:** describe failure domains accurately and explain why self-monitoring requires an external watchdog.

## 42. Case Study A — WAL Bloat from Dynamic Label Churn

A team emits the metric:

~~~text
http_requests_total{route="/users/12345"}
http_requests_total{route="/users/67890"}
http_requests_total{route="/users/12346"}
... millions of distinct paths per day
~~~

Post-deploy:

~~~text
prometheus_tsdb_head_series:                     2M → 12M
prometheus_tsdb_head_series_created_total rate:  multiplied several-fold
prometheus_tsdb_wal_storage_size_bytes:          rose substantially
compaction_duration_seconds:                     increased
disk free:                                       dropped rapidly
~~~

**Diagnosis:** the `route` label carries concrete paths instead of route templates, generating cardinality/churn. The impact ripples through **Head index, WAL series records, block index, and compaction**.

**Resolution:** fix instrumentation to emit `route="/users/{id}"` or an equivalent route template; roll out/canary with the owner, preserve existing data, and let retention clean up naturally. Deleting WAL fails to fix the root cause and risks losing recent samples.

## 43. Case Study B — Compaction Fails Due to Lack of Temporary Space

A Prometheus sets `retention.size` very close to PVC capacity. When compaction starts merging blocks, the target block needs extra disk before source blocks can be deleted:

~~~text
Before compaction:     disk free 28 GiB
New block to write:    ~40 GiB
Compaction attempts:   fail, logging ENOSPC
WAL append:            may keep running temporarily
Disk:                  nearly full
~~~

**Analysis:** the retention limit never deletes source blocks before compaction completes because doing so would lose data. Lowering retention size mid-incident does not guarantee immediate disk relief.

**Response:** measure real disk/volume, assess PVC/capacity expansion, cut upstream high cardinality, and verify backups/HA availability. Once headroom is restored, verify failed counters stop incrementing, compaction succeeds, and free bytes recover cyclically.

## 44. Case Study C — Prometheus Down Yet Nobody Receives an Alert

A team runs one Prometheus self-scraping `127.0.0.1:9090/metrics` with the rule:

~~~promql
increase(prometheus_tsdb_wal_writes_failed_total[5m]) > 0
~~~

When the filesystem goes read-only, the process crashes and stops evaluating rules. Alertmanager receives no new notifications; on-call notices only when Grafana dashboards stop updating.

**Lesson:** self-monitoring provides deep TSDB insight, yet **cannot replace** external availability/disk monitoring. Deploy a Monitor B (or external monitoring service) watching Prometheus A's endpoint, node/PVC, and an independent notification path. Check blind spots even when DNS discovery drops a target.

## 45. Backup, Snapshots, and WAL Corruption: Limits of Recovery Actions

Prometheus Storage docs recommend taking a **TSDB snapshot** for consistent backups rather than arbitrarily copying block/WAL files from a live writing TSDB. Snapshots can be triggered via the **Admin API when authorized and permitted by the system owner**, yet that is a storage-impacting operation and **must not be executed in the read-only labs of this lesson**.

Principles:

1. **Backups need RPO/RTO:** define maximum acceptable data loss minutes and recovery time target.
2. **Never treat WAL as a backup:** WAL only replays Head data not yet converted to blocks; losing the PVC can lose both WAL and blocks.
3. **Never copy live WAL haphazardly:** unsynchronized copies may be inconsistent; snapshots/backup workflows are the recommended option.
4. **Never recover by immediately deleting corrupt blocks/WAL:** consider only after taking backups/evidence and evaluating data loss.
5. **Verify filesystem compatibility:** Prometheus local TSDB requires POSIX semantics; docs warn NFS/EFS are unsupported and can cause unrecoverable corruption.
6. **Test real restores:** having backup files does not prove restore/query/replay works; test in an isolated authorized environment.
7. **HA is not a long-term backup:** two Prometheus replicas can still suffer from a shared storage class, bug, or misconfigured retention; build a long-term strategy if SLOs require it.

### Warning Table of Dangerous Actions

| Proposed action | Why risky | Safer alternative |
|---|---|---|
| Delete files in <code>wal/</code> to free bytes | Loses un-blocked samples, breaks replay | Expand volume / reduce new data sources after assessment |
| Delete <code>chunks_head/</code> | Loses Head mmap data and risks integrity | Follow backup-first recovery runbook, never in labs |
| Delete ULID block while Prometheus runs | Index/query inconsistency, historical data loss | Official retention or controlled snapshot/restore |
| Run <code>fsck</code> on live mounted volume | Can corrupt data / stall I/O | Coordinate with storage owner, snapshot, maintenance window |
| Increase <code>retention.size</code> to "avoid filling" | Keeps more blocks, worsens pressure | Lower retention reasonably after capacity review |
| Disable WAL compression due to CPU | WAL bloats further, increasing disk writes | Benchmark CPU/disk trade-off by version via canary |
| Run Prometheus on NFS to share TSDB | Does not meet POSIX requirements per docs | Use supported storage class, separate HA replicas, or remote storage |

## 46. Synthesis Exercise: Making Decisions from Three Signals

Suppose an external monitor records:

~~~text
Timestamp UTC:                             10:00
node_filesystem_avail_bytes / size_bytes:  0.07
node_filesystem_readonly:                  0
prometheus_tsdb_wal_writes_failed_total:   +0 in 10 minutes
prometheus_tsdb_compactions_failed_total:  +2 in 30 minutes
prometheus_tsdb_wal_storage_size_bytes:    slight increase
prometheus_tsdb_head_series:               steady
prometheus self-scrape up:                 1
~~~

### Step 1 — Prioritize the Root Cause

Free disk is about **7%**, compaction failures are rising; there is likely **insufficient space to write new blocks**, even though WAL writes haven't failed yet. This is a situation where **the ingest path hasn't broken yet, but risk is imminent**. Never declare "healthy" just because `up=1` and the WAL error counter hasn't incremented.

### Step 2 — What Additional Evidence Is Needed?

- Compactor logs, errno, and involved block ULIDs.
- Disk/PVC mount matching `storage.tsdb.path`, inodes, and IO errors.
- Peak compaction block size, WAL/head footprint, and retention settings.
- Head series/churn/ingest rate over 24 hours for trend context.
- HA replica and backup/remote source availability if shifting traffic is needed.

### Step 3 — Safe Action Plan

Coordinate capacity expansion with the storage owner, alert on low disk thresholds, reduce source cardinality if spiking, prepare short-term contingencies, and verify compaction succeeds post-recovery. **Never delete WAL**; if lacking permissions to expand the volume, declare an incident and follow the organization's runbook.

**Practice PASS:** learner identifies risk **before WAL begins failing**, states non-destructive mitigations, and explains why error counters across two layers may not rise simultaneously.

## 47. Self-Assessment Questions with Answers

**1. What is the WAL in Prometheus TSDB?**

**Answer:** A write-ahead log supporting Head recovery after crashes/restarts before data becomes persistent blocks; not a long-term backup.

**2. Roughly how large are default WAL segments?**

**Answer:** Roughly **128 MiB/segment** per Prometheus Storage docs; check version/flags for custom settings.

**3. Minimum number of WAL segments retained per documentation?**

**Answer:** At least **three** segments, and potentially more to cover Head data needed for replay.

**4. What time span do initial blocks typically cover?**

**Answer:** Roughly **two hours**; background compaction creates larger blocks.

**5. Why does compaction require extra free space?**

**Answer:** While writing the destination block, source blocks must stay on disk to preserve data until compaction succeeds.

**6. How does WAL checkpointing differ from background compaction?**

**Answer:** Checkpointing/truncation manages WAL/replay; compaction merges persistent blocks for storage/query efficiency.

**7. Is `prometheus_tsdb_wal_storage_size_bytes` a Counter or a Gauge?**

**Answer:** A **bytes Gauge**, rising and falling with WAL writes and checkpoints/truncation; never apply `rate` like a Counter.

**8. Does WAL bytes rising for one hour guarantee an error?**

**Answer:** No. It can rise legitimately with ingest before dropping at truncation; check failures, time window, and disk space.

**9. Which metric signals failed WAL writes?**

**Answer:** `prometheus_tsdb_wal_writes_failed_total`, tracking increases via `increase()`.

**10. Which metric reports WAL corruption?**

**Answer:** `prometheus_tsdb_wal_corruptions_total`; a single event requires investigating data impact.

**11. How does `prometheus_tsdb_compactions_failed_total` differ from WAL write failures?**

**Answer:** It tracks failed block compactions, not append/WAL write failures directly. One layer can fail while the other keeps working temporarily.

**12. Is the fsync duration metric a Summary or a Histogram in the referenced implementation?**

**Answer:** **Summary**, with `_sum` and `_count`; verify on `/metrics` for your version.

**13. What formula computes mean fsync duration?**

**Answer:** `rate(fsync_duration_seconds_sum[W]) / rate(fsync_duration_seconds_count[W])` per instance/labelset.

**14. Can you average Summary p99 across two Prometheus instances for a fleet-wide p99?**

**Answer:** No. Summary quantiles do not merge like histogram buckets; keep per-instance or use proper distribution instrumentation.

**15. What metric type is compaction duration in this lesson?**

**Answer:** **Histogram** `prometheus_tsdb_compaction_duration_seconds`, with `_bucket/_sum/_count` series.

**16. Why can a `[5m]` compaction p95 be meaningless?**

**Answer:** Compaction events are sparse; a short window may have too few or zero observations.

**17. What does `prometheus_tsdb_head_series` reflect?**

**Answer:** Active series count in the Head, a cardinality signal; not directly disk bytes.

**18. What is `prometheus_tsdb_head_samples_appended_total` used for?**

**Answer:** Measuring samples appended to Head by type (version-dependent); its rate gives ingest throughput, though not all scraped samples necessarily survive.

**19. Does `scrape_samples_scraped` prove WAL fsync succeeded?**

**Answer:** No; it describes sample counts read from a target during one scrape, not WAL write/fsync/disk signals.

**20. Is `retention.size` an unbreakable hard ceiling on disk usage?**

**Answer:** No. WAL/head and compaction transient space can still push total disk usage past the configured threshold.

**21. Roughly what maximum percentage of allocated disk do Prometheus Storage docs recommend for size retention?**

**Answer:** Around **80–85%**, leaving buffer; workloads with heavy WAL/compaction peaks may need more buffer.

**22. Why does `node_filesystem_avail_bytes` differ from `free_bytes`?**

**Answer:** `avail_bytes` reflects bytes available to unprivileged processes on filesystems with reserved blocks.

**23. Can an out-of-inodes error occur while free bytes still remain?**

**Answer:** Yes. Check `df -i` and filesystem inode metrics.

**24. In Kubernetes, does a 500 GiB PVC request prove 500 GiB is currently free?**

**Answer:** No. Requested capacity is not measured free space; use kubelet volume stats/CSI when available.

**25. Why might a node-exporter mountpoint not match the PVC mount path inside a Pod?**

**Answer:** Different mount namespaces, host paths, and CSI mappings; reconcile the real volume rather than string-matching paths.

**26. Can `node_filesystem_readonly=1` explain WAL write failures?**

**Answer:** Yes; a filesystem remounted read-only breaks TSDB writes even if free bytes remain.

**27. What could cause high fsync duration despite large free disk?**

**Answer:** I/O latency, queue depth, noisy neighbors, or IOPS limits—not necessarily a full disk.

**28. Why not run `rate(prometheus_tsdb_wal_storage_size_bytes[5m])`?**

**Answer:** It is a gauge that legitimately decreases; use `delta`/`deriv` for trends and failure counters to confirm errors.

**29. What does `prometheus_tsdb_data_replay_duration_seconds` indicate?**

**Answer:** Duration of replaying on-disk data during startup, reported as a Gauge, not a Counter.

**30. If self-scrape goes DOWN and Prometheus itself dies, can it self-alert?**

**Answer:** Not reliably. An external monitor/watchdog in a different failure domain is needed.

**31. Why can a global HA query hide a full disk on one replica?**

**Answer:** The surviving replica keeps serving data and global query/dedup succeeds; monitor **each instance and PVC**.

**32. Does Prometheus Agent mode have the same full-block compaction as Server mode?**

**Answer:** No. Agent is WAL/remote-write-oriented; monitor its appropriate metric family instead of copying Server compaction alerts verbatim.

**33. Does Remote Write failing to send samples prove local WAL corruption?**

**Answer:** No. Remote queue/receiver/network are separate from TSDB WAL append; monitor them independently.

**34. Why is deleting `wal/` manually a dangerous "disk cleanup" method?**

**Answer:** It can lose recent samples not yet persisted into blocks and break replay; destructive recovery belongs only in backed-up, approved recovery workflows.

**35. Can NFS/EFS be used freely for local Prometheus TSDB?**

**Answer:** No; Prometheus storage docs warn non-POSIX filesystems and NFS/EFS are unsupported for local TSDB.

**36. Does zero compaction failure counter growth prove the disk is writable?**

**Answer:** No. Compaction may simply not have run or Prometheus/metrics may be stale; verify WAL counters, disk metrics, and external monitors.

**37. Once you have TSDB backup files, are you guaranteed recovery works?**

**Answer:** No. You need consistent backup workflows, snapshots where appropriate, and restore tests in an isolated environment.

**38. When both free disk and WAL writes look healthy yet `compactions_failed` rises, what to check first?**

**Answer:** Compactor logs, block metadata, I/O/permissions, transient headroom, and block states; never delete blocks casually.

**39. Why isn't lowering retention when nearly full a guaranteed instant rescue?**

**Answer:** Cleanup runs in the background, blocks must meet deletion criteria, and WAL/head cannot be arbitrarily pruned by `retention.size`.

**40. What are the three fundamental acceptance criteria for storage health?**

**Answer:** (1) Error-free WAL writes/replay, (2) healthy compaction/checkpoint/head lifecycle, and (3) filesystem/PVC capacity, inodes, and write health verified with independent external monitoring.

## 48. WAL, Compaction, and Disk Health Acceptance Checklist

| Category | Item to verify | PASS evidence |
|---|---|---|
| **Inventory** | Prometheus Server or Agent? | Version and runtime mode clearly recorded |
| Inventory | What is TSDB `--storage.tsdb.path`? | Flags read and actual volume verified |
| Inventory | Does each HA replica have its own PVC/node? | Per-filesystem inventory, not just global totals |
| **WAL** | Write failure Counter | Zero growth; alert configured on increase |
| WAL | Fsync Summary | `_sum/_count`, mean, and baseline latency tracked |
| WAL | Storage size | WAL growth/truncation cycle and peaks understood |
| WAL | Corruption events | Zero growth; backup/recovery escalation ready |
| WAL | Checkpoint creation/deletion failures | Exact failure counter names monitored |
| WAL | WAL truncation failures | Monitored separately from Head truncation |
| WAL | WAL replay startup duration | Baseline recorded and slow restarts analyzed |
| **Head** | Head series | Cardinality and growth trend known |
| Head | Series creation/churn | Threshold configured for label explosions |
| Head | Samples appended/s | Measured by sample type and properly scoped |
| Head | Head truncation failures | Alerted with runbook |
| **Compaction** | Compactions total | Sparse nature understood; not expecting 5m increments |
| Compaction | Duration histogram | Uses `_bucket`, preserving `le` |
| Compaction | Compactions failed | Alerting and log investigation wired |
| Compaction | Temporary headroom | Buffer covers simultaneous source + destination blocks |
| **Retention** | Time/size flags | Deletion triggers understood |
| Retention | Size threshold | Not treated as a hard disk cap |
| Retention | Sizing | Accounts for bytes/sample, WAL/head/index, compaction peaks |
| **Filesystem** | Available capacity | Measured on exact TSDB mount/PVC, not wrong root FS |
| Filesystem | Inodes | Free/total or equivalent monitored |
| Filesystem | Read-only/error | Signals and volume/CSI failure handling present |
| Filesystem | Disk I/O latency | Node/cloud telemetry matches real backend |
| Filesystem | Storage support | Filesystem meets Prometheus POSIX requirements, no unsupported NFS/EFS |
| **Alerts** | WAL failures/corruptions | Appropriate severity, never masking missing data |
| Alerts | Compaction/checkpoint failures | Never relying solely on `up` |
| Alerts | Low disk/inode/readonly | Sourced outside Prometheus A |
| Alerts | Prometheus process DOWN | External watcher / expected inventory |
| Alerts | HA copies | Each replica checked individually, unmasked by dedup |
| **Safety** | Backup/snapshot/restore | RPO/RTO defined, intact backups, tested restores |
| Safety | Runbook | Never arbitrarily delete WAL/`chunks_head`/ULID blocks |
| Safety | Rollback/canary | Owner, change plan, and post-change evidence present |
| **Readback** | Query/metrics restored | Sufficient samples, disk headroom, compaction succeeding |
| Readback | SLOs/alerts preserved | All data gaps and impacts documented |

**Do not accept** if disk remains below safe headroom, `up=1` while WAL failures rise, or the system cannot alert when a Prometheus process/PVC dies. A deployment "being Pod Running" does not prove data durability.

## 49. Official References

Metric names were verified against **Prometheus TSDB source code** and storage docs. Always check against your running release because Prometheus Server and Agent mode differ:

- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): TSDB layout, WAL segments, checkpoint/head, 2-hour blocks, compaction, time/size retention, 80–85% disk buffer, POSIX/NFS warnings, backup/restore.
- [Prometheus — TSDB WAL implementation](https://github.com/prometheus/prometheus/blob/main/tsdb/wlog/wlog.go): `prometheus_tsdb_wal_*` metrics (fsync duration, write failures, WAL bytes, segment, truncations).
- [Prometheus — TSDB Head implementation](https://github.com/prometheus/prometheus/blob/main/tsdb/head.go): `prometheus_tsdb_head_*`, checkpoint failures, WAL corruption, replay duration.
- [Prometheus — TSDB database implementation](https://github.com/prometheus/prometheus/blob/main/tsdb/db.go): failed/triggered compactions, reload failures, retention counters.
- [Prometheus — TSDB Compactor implementation](https://github.com/prometheus/prometheus/blob/main/tsdb/compact.go): compaction duration histogram, compaction count, and block creation states.
- [Prometheus — Configuration / recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/): evaluation groups, rule duration, and rule checks.
- [Prometheus — Configuration / alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/): `expr`, `for`, routing/annotations, and missing data.
- [Prometheus — Query functions](https://prometheus.io/docs/prometheus/latest/querying/functions/): `increase`, `rate`, `delta`, `deriv`, `histogram_quantile`, `predict_linear`.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/status/tsdb`, `/status/flags`, `/status/runtimeinfo`, `/api/v1/targets`, query APIs.
- [Prometheus — Command-line / promtool](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): config validation and TSDB management, distinguishing read-only analysis from data-mutating tools.
- [Prometheus — Agent mode](https://prometheus.io/docs/prometheus/latest/feature_flags/#agent): Agent characteristics, no full local TSDB compaction like Server mode; verify release.
- [Prometheus node_exporter — Filesystem collector](https://github.com/prometheus/node_exporter/blob/master/collector/filesystem_common.go): `node_filesystem_size_bytes`, `avail_bytes`, `readonly`, `files_free`, and error metrics.
- [Prometheus node_exporter — Diskstats collector](https://github.com/prometheus/node_exporter/blob/master/collector/diskstats_linux.go): disk written bytes, IO time, write time metrics.
- [Kubernetes — Node metrics](https://kubernetes.io/docs/reference/instrumentation/metrics/): `kubelet_volume_stats_*` when supported by the environment.
- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): PVC/PV lifecycle, storage classes, capacity, and the difference between requested capacity and actual free bytes.

Across all examples, `/prometheus`, `/var/lib/prometheus`, `prometheus-data-0`, sample rates, disk volumes, and warnings are **illustrative identifiers/figures**. No WAL deletions, TSDB edits, Admin API snapshots, Prometheus restarts, or production volume changes were executed while writing this lesson.

## 50. Conclusion

Monitoring Prometheus storage health must cover **three distinct operational layers**. **WAL** protects crash replay of Head data not yet converted into persistent blocks; watch WAL **write failures, fsync duration, corruption, storage size, and checkpoint/truncation failures**. **Compaction** creates and merges blocks for longer storage/querying; track **compaction counts, duration, failures, and the Head lifecycle**. **Filesystem/PVC** determines whether writes can actually happen; rely on independent metrics measuring **available bytes/inodes, read-only state, I/O latency, and storage backend health**.

Metrics must be read according to their types: `increase` for Counter failures, `rate(_sum)/rate(_count)` for Summary fsync mean, `histogram_quantile` from Histogram compaction buckets, and `delta`/`deriv` when inspecting Gauge WAL size trends. Never turn normal WAL gauge growth into a failure alert, nor infer from `up=1` that all samples are safely on disk.

TSDB capacity must be sized around **ingest samples/s, cardinality/churn, retention, actual bytes/sample, and headroom for WAL/Head/compaction**. `storage.tsdb.retention.size` only governs blocks eligible for deletion and **is not a hard cap**; per official guidance, keep a buffer—typically starting near 80–85% of allocated disk or lower for heavy workloads. Fresh data can keep writing even while compaction fails, or one HA replica can mask another's failure—so monitor **each instance and PVC**.

When ENOSPC, I/O errors, read-only filesystems, or corruption hit, prioritize **restoring capacity at the right layer, preserving evidence and backups, and fixing cardinality sources**, never deleting WAL/`chunks_head`/blocks by hand. Finally, an external **monitoring system outside Prometheus's own failure domain** must watch availability and disk/PVC health, because a downed Prometheus cannot reliably self-alert. Acceptance is achieved only when **WAL writes are reliable, compaction is stable, disk has buffer, and independent alerting works**.
