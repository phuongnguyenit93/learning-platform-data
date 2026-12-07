# Disk Full, Slow Compaction, or Slow Restarts

## 1. Typical Incident: Slow Prometheus, Repeated Restarts, and Data Gaps

A Prometheus cluster ingests 300,000 samples/second across exporters, Kubernetes service discovery, and Java Spring Boot apps. After a new release adds a label containing request IDs, active series climb rapidly. Grafana dashboards turn sluggish, disk-full warnings fire, and Prometheus logs report `no space left on device`. An operator assumes cutting retention from 15 days to 7 days and restarting will fix it.

Yet reality is far trickier:

- Local storage filled up: no space remains to write WAL segments, head chunks, or new blocks.
- A **compaction** run is writing a destination block while source blocks still occupy disk, creating a temporary space peak.
- Retention is configured, yet existing blocks have not expired wholly—or disk consumption sits mainly inside WAL/head.
- Storage IOPS/latency is throttled, slowing compaction and WAL fsync despite free disk space.
- Rising series cardinality/churn expands head RAM, WAL, and index size rapidly.
- Pod restarts with huge WALs must replay many segments, stretching readiness; `CrashLoopBackOff` cycles destabilize recovery further.
- Disk has free bytes yet **inodes are exhausted**, or the filesystem remounted read-only from I/O errors.
- Mounted PVC differs from assumed node storage; host node disk capacity does not equal Pod filesystem availability.
- Backups/snapshots, logs, deleted-but-open files, or sibling workloads share the exact same filesystem.

This lesson belongs to the **Troubleshooting** chapter of module **OBSERVABILITY_METRICS_PROMETHEUS**. It ties together scraping/discovery/relabeling, PromQL, label design, recording/alerting rules, TSDB, Grafana, and performance/cardinality, focusing directly on **disk full, slow compaction, and slow restarts**.

### Learning Objectives

After this lesson, you can:

1. Trace the sample path: scrape → head/WAL → chunks → block → compaction → retention.
2. Distinguish blocks, WAL, `chunks_head`, `wbl`, and non-TSDB data sharing the same filesystem.
3. Explain why `storage.tsdb.retention.size` is not a hard ceiling capping every byte of disk usage.
4. Separate issues driven by bytes, inodes, I/O latency, throughput, CPU/RAM, PVC binding, or corruption.
5. Use PromQL/self-metrics, Linux/Kubernetes diagnostics, and logs to isolate bottlenecks.
6. Prioritize **evidence preservation, snapshots/backups, and headroom recovery** over destructive deletes.
7. Interpret compaction throughput, failures, block retention, and temporary peak space.
8. Monitor startup WAL replay, readiness, liveness, and `CrashLoopBackOff` without reflexively deleting WALs.
9. Quantify ingestion/cardinality, retention/disk budgets, recovery time, and RPO.
10. Separate handling across Prometheus server vs Agent Mode, HA replicas, and remote-write receivers.
11. Build workload-calibrated alerts/dashboards with proper no-data guards.
12. Execute runbooks, safe labs, and acceptance checklists.

## 2. TSDB Storage Architecture and Disk Pressure Paths

~~~mermaid
flowchart TB
    X["Exporters / targets"] -->|"scrape samples"| H["TSDB Head<br/>active series / chunks"]
    H --> WAL["WAL / checkpoints<br/>durability + replay"]
    H --> MM["chunks_head<br/>memory-mapped head chunks"]
    H -->|"~2h head block cut"| B["Persisted TSDB block<br/>index + chunks + meta.json"]
    B --> C["Background compaction<br/>read source blocks + write new block"]
    C --> L["Larger immutable blocks"]
    L --> R["Retention cleanup<br/>delete eligible old blocks"]
    WAL --> START["Startup replay<br/>reconstruct head"]
    MM --> START
    I["Disk filesystem bytes / inodes<br/>IOPS + throughput + latency"] -.-> WAL
    I -.-> MM
    I -.-> B
    I -.-> C
    G["Grafana / PromQL"] --> Q["Query head + blocks"]
    Q --> H
    Q --> L
~~~

The diagram depicts **Prometheus server local TSDB**. Remote-write queue managers read WAL to ship outbound samples; remote receivers are not automatic, real-time, complete replicas of local TSDB. **Agent Mode** uses WAL/buffering with separate retention semantics and lacks full local querying/rules.

### 2.1. TSDB Directory Layout

General layout example (ULID names and components vary by version):

~~~text
/prometheus/
  wal/
    00000001
    00000002
    checkpoint.00000000/
  chunks_head/
    000001
    000002
  wbl/                          may exist if OOO WAL is used
  01H...BLOCK_ULID/
    meta.json
    index
    chunks/
      000001
    tombstones
  01J...ANOTHER_BLOCK_ULID/
    meta.json
    index
    chunks/
      000001
~~~

Roles and cautions:

| Component | Function | What to avoid |
| --- | --- | --- |
| `wal/` | Write-ahead log enabling recent head replay on restart | **Never delete** while Prometheus runs |
| `checkpoint.*` | Compacts processed WAL records per TSDB lifecycle | Do not delete to "shrink WAL size" |
| `chunks_head/` | Memory-mapped head chunks persisted to disk | Do not clean manually |
| `wbl/` | Out-of-order WAL where OOO feature/version applies | Never treat as junk logs |
| `BLOCK_ULID/chunks/` | Compressed sample chunks inside block | Never delete individual chunk files |
| `BLOCK_ULID/index` | Series/label lookup index for block | Never edit or truncate |
| `BLOCK_ULID/meta.json` | Time range, compaction level, and block metadata | Never rely on ULID names instead of `meta.json` when checking age |
| `tombstones` | Logical deletion markers for series data | Does not reclaim bytes immediately |
| `queries.active`/locks/snapshots (if present) | Query tracking, locks, or backup artifacts | Verify owner and lifecycle before touching |

Directories outside `--storage.tsdb.path` can share the same filesystem too—such as logs, container runtime caches, snapshots, and unlinked files still held open by running processes.

### 2.2. WAL and Durability

Prometheus writes WAL in segments; local storage docs describe ~**128 MiB** segments keeping a minimum number (commonly at least three) to support head recovery. WAL size differs from compressed block sizes; WAL stores uncompressed sample/series records with distinct write amplification.

WAL is **essential for crash recovery of recent data**. Deleting WAL destroys uncompacted head samples, breaks remote-write replay, and expands RPO. Never treat WAL deletion like cache clearing.

### 2.3. Head, Memory-Mapped Chunks, and Series Cardinality

Active head series carry in-memory label/index structures and chunks. When active series or churn explodes:

- RAM climbs with series count and labelset length.
- WAL writes surge with series and sample records.
- Chunks flush/mmap to disk, stressing I/O and page caches.
- Compaction burns heavy CPU and I/O over bloated indexes and chunks.
- Restarts endure lengthy WAL replays reconstructing massive head state.

A single metric attaching per-request labels like `request_id` or `order_id` strains TSDB severely even if total sample rate stays flat.

### 2.4. Blocks Are Immutable and Compaction Spikes Disk Usage

Initial blocks typically span **two hours** of samples before leveled compaction merges them into larger immutable blocks. Compaction reads source blocks, writes a new destination block, verifies integrity, and only then removes sources. Briefly, **both source and destination blocks coexist on disk**.

~~~text
Suppose source blocks total 30 GiB and compressed destination is 26 GiB:

Before compaction:   30 GiB
Writing destination: 30 GiB + up to 26 GiB
Post-completion:     ~26 GiB once sources clean up per lifecycle
~~~

This illustrates **temporary peak space**, not an exact formula accounting for parallel compactions, head/WAL, and fragmentation. Never size disks purely on steady-state block totals.

### 2.5. Time-Based vs Size-Based Retention

Prometheus supports two primary policies:

- **Time retention:** retains samples for a configured window, deleting a block only once the block **wholly expires**.
- **Size retention:** caps local TSDB disk footprint using **persistent blocks** as the unit of deletion. WAL and memory-mapped head chunks **count toward total size** yet cannot be evicted piece-by-piece like old persisted blocks to stay under the cap immediately.

Per official docs, when both time and size limits are specified, **whichever limit triggers first applies**. Retention cleanup runs periodically in the background rather than freeing bytes the instant a threshold is crossed. Newer releases also expose YAML fields inside `prometheus.yml` alongside flags; check your release.

### 2.6. Why `retention.size` Does Not Guarantee Preventing Disk Full

1. WAL/`chunks_head` form a baseline footprint that cannot be trimmed like expired blocks.
2. Compaction allocates new destination blocks before freeing old source blocks.
3. Block retention deletes **whole blocks**, never trimming partial samples past a byte line.
4. Once disk hits 100%, Prometheus can lack bytes even to create blocks, markers, or metadata required to run cleanup.
5. Non-TSDB logs, snapshots, sidecars, or OS files occupy shared filesystem space outside TSDB's count.
6. Size retention may remain inactive due to failed config reloads or unsupported flags.

**Lesson:** always reserve headroom for WAL peaks, `chunks_head` peaks, compaction peaks, and OS usage; never set size retention to 100% of PVC capacity.

## 3. Identifying Symptoms Accurately and Setting Priorities

### 3.1. Three Distinct Failures in This Topic

| Symptom | Primary suspects | First signals |
| --- | --- | --- |
| **Disk full** | Bytes or inodes exhausted, compaction peak, head/WAL surge | `df -h`/`df -i`, PVC capacity, `no space left on device` |
| **Slow compaction** | I/O throughput/latency, CPU/memory limits, bloated blocks/series | TSDB compaction duration/failures, `iowait`, disk latency |
| **Slow restart** | Long WAL/checkpoint/mmap replay, slow disk, locks, corruption, or OOM | `Replaying WAL` logs, segment counts/elapsed, readiness/events |

All three interact yet remain **distinct failures**. Restarting to "fix" slow compaction only forces longer WAL replay; deleting WAL to boot fast destroys operational data teams depend on.

### 3.2. Separate Capacity, Performance, and Data Corruption

- **ENOSPC:** filesystem returns `no space left on device`; inspect both bytes and inodes.
- **EIO:** hardware/volume backend I/O error; blind restarts rarely help.
- **EROFS:** filesystem remounted read-only following storage/permission faults.
- **ENOMEM/OOMKilled:** out of memory during replay or compaction; logs/Kubernetes events differ sharply from disk full.
- **Permission denied:** UID/GID/`fsGroup`/mount ownership mismatch, unrelated to retention.
- **Corruption:** WAL/block checksum or index failure; preserve copies and recover carefully.

Never tweak retention or scrape intervals when the real fault is a detached PV or read-only mount.

### 3.3. Strict Priority Order

1. **Protect data:** never delete `wal/`, `chunks_head/`, or random ULID blocks to free space.
2. **Preserve evidence:** capture logs, PVC status, versions, startup/compaction timelines, disk numbers, and backup state.
3. **Contain impact:** verify independent monitoring, HA peer availability, or remote backends; consider offloading heavy queries.
4. **Restore headroom least destructively:** expand volumes cleanly, fix storage bottlenecks, or reduce non-critical ingestion after review.
5. **Fix root cause:** unbounded cardinality/churn, mis-sized retention budgets, IOPS throttling, expensive rules, or unsupported filesystems.
6. **Verify recovery:** targets UP, healthy TSDB writes/compaction, accurate queries, zero errors across a full compaction/restart cycle.

### 3.4. Capture Scope Before Making Changes

~~~text
Incident ID, UTC start/end:
Cluster, namespace, Prometheus CR/StatefulSet/Pod:
Prometheus version/build; server vs Agent Mode:
Node / Availability Zone / StorageClass / PVC / PV:
storage.tsdb.path and mount point:
PVC requested / actual capacity, used, available, inodes:
Current time/size/percentage retention config:
Ingested samples/s and active series:
WAL/chunks_head/blocks sizes and block count:
Compaction latest success/failure, duration:
WAL replay progress and startup elapsed:
CPU/memory, iowait, disk latency/throughput:
Remote_write status and HA replica state:
Last known good backup/snapshot and RPO:
Change owner / rollback / approval:
~~~

Never paste credentials, OAuth tokens, Kubernetes Secrets, or PII-laden labelsets into incident logs. Record a **factual timeline** rather than panicking "Prometheus lost everything."

## 4. Gathering Evidence: Filesystem, TSDB, and Kubernetes

### 4.1. Check the Exact Filesystem Hosting the Data Path

Never run `df -h /` and assume the Prometheus PVC is full/empty. `--storage.tsdb.path=/prometheus` normally mounts its own volume. Run **read-only** checks inside the permitted Pod/host:

~~~bash
df -hT /prometheus
df -i /prometheus
findmnt -T /prometheus
stat -f -c 'block_size=%S blocks=%b avail=%a free_inodes=%d' \
  /prometheus
~~~

Adjust `/prometheus` to match the live Pod's actual data path flag. `df -hT` checks bytes/filesystem type, `df -i` checks inodes, and `findmnt` confirms device and mountpoint. Watch `Avail` (available to non-root processes) rather than `Size - Used`, accounting for reserved blocks.

### 4.2. Break Down Disk Consumption by Directory

While disks remain responsive without severe saturation:

~~~bash
du -shx /prometheus/wal /prometheus/chunks_head \
  /prometheus/wbl 2>/dev/null

du -shx /prometheus
~~~

`wbl` may be absent; `-x` stays inside one filesystem on GNU/Linux `du`. Scanning millions of files adds heavy I/O—never cron this every 15 seconds in production.

List top-level TSDB directories cleanly:

~~~bash
find /prometheus -mindepth 1 -maxdepth 1 \
  -type d -printf '%f\n'
~~~

ULID folder names are never authorization to manually `rm` old blocks. Lifecycle decisions rely on `meta.json`, block retention, and TSDB ownership—**never delete folders by filesystem mtime**.

### 4.3. When `du` and `df` Disagree Sharply

Unlinked files still held open by a process continue consuming blocks:

~~~text
du stops counting unlinked directory entries
df keeps counting blocks until every file descriptor closes
~~~

Admins may inspect `lsof +L1` in the matching mount namespace with proper privileges to catch deleted-but-open files (mind resource impact). Never restart Prometheus purely to free an unknown unlinked file without assessing long WAL replay and RPO impact.

Other culprits: filesystem snapshots, reserved blocks, overlayfs upperdirs, thin-provisioned storage backends, logs, backups, or exhausted inodes. Clean non-TSDB files only with owner approval.

### 4.4. CPU, I/O, and Network Storage Contention

Ample free bytes can still stall compaction and WAL fsync under IOPS/throughput caps, exhausted burst credits, `iowait`, CPU throttling, Go heap/GC churn, page-cache contention, CSI/network latency, or concurrent backup jobs.

Illustrative `node-exporter` metrics:

~~~promql
rate(node_disk_read_bytes_total[5m])
~~~

~~~promql
rate(node_disk_written_bytes_total[5m])
~~~

~~~promql
rate(node_disk_io_time_seconds_total[5m])
~~~

~~~promql
rate(node_disk_io_time_weighted_seconds_total[5m])
~~~

Filter accurately to the backing device/instance—keeping in mind kernel block devices do not always map trivially to CSI volumes, and kernel busy-time never replaces vendor storage-array IOPS/latency telemetry on network storage.

### 4.5. Kubernetes PVCs and StorageClasses

Read-only diagnostic commands (example names):

~~~bash
kubectl -n monitoring get pods -o wide
kubectl -n monitoring get pvc -o wide
kubectl -n monitoring describe pvc prometheus-data
kubectl -n monitoring describe pod prometheus-k8s-0
kubectl -n monitoring get events --sort-by=.lastTimestamp
kubectl -n monitoring get prometheus -o yaml
~~~

Verify:

1. PVC is `Bound` to the expected PV, StorageClass, node/AZ, and filesystem.
2. Requested size vs `status.capacity.storage` vs live `df` inside the Pod.
3. StorageClass `allowVolumeExpansion` and online/offline CSI resize support.
4. Volume attach/mount/resize warnings or node DiskPressure evictions.
5. Restart reasons: `OOMKilled`, probe kills, `ENOSPC`, or CSI faults.
6. Each Prometheus replica holds its own data volume rather than sharing a writable path.

Kubelet volume metrics (where exposed by CSI/kubelet):

~~~promql
kubelet_volume_stats_capacity_bytes
~~~

~~~promql
kubelet_volume_stats_available_bytes
~~~

~~~promql
kubelet_volume_stats_inodes_free
~~~

Some CSI drivers omit these series—never interpret absent metrics as "0 bytes free"; verify live `df` and storage vendor dashboards.

### 4.6. Volume Expansion and Safety Limits

Kubernetes expands PVCs when StorageClass and CSI drivers support it. Control-plane resize often finishes before the filesystem inside the Pod grows (online resize vs Pod restart varies by driver/filesystem). Confirm end-to-end:

~~~text
New PVC spec capacity
    -> New PVC status capacity
    -> CSI expansion completed
    -> Live Pod df reflects new size
    -> TSDB appends and compacts cleanly
~~~

Never assume `kubectl patch pvc` returning cleanly means usable bytes exist inside Prometheus. PVCs cannot shrink by editing requests down. Switching StorageClasses or migrating volumes requires planned backup/restore windows—yet expanding disks safely always beats deleting WAL in emergencies.

## 5. Prometheus Self-Metrics for Root-Cause Discovery

### 5.1. Monitor Prometheus from Outside Its Failure Domain

A crashing or unready Prometheus **cannot reliably alert on itself**. Run an independent monitor scraping `/metrics`, kubelet/PVC/node stats, and routing alerts independently.

Correlate three telemetry streams:

- **Prometheus self-metrics:** head, WAL, compaction, ingestion, process health.
- **Node/PVC metrics:** bytes/inodes, IOPS/latency, filesystem status.
- **Kubernetes events/logs:** startup progress, restarts, `OOMKilled`, mount faults, probe failures.

Keep missing streams surfaced as **Unknown / No data** rather than zero-filling.

### 5.2. Key Self-Metrics to Know

Names below come from recent Prometheus releases; confirm availability via `/metrics` on your live binary (many vanish in Agent Mode or depend on features):

| Metric | Operational meaning |
| --- | --- |
| `prometheus_tsdb_head_series` | Active series currently in head |
| `prometheus_tsdb_head_series_created_total` | Series created; measures churn |
| `prometheus_tsdb_head_series_removed_total` | Series evicted from head |
| `prometheus_tsdb_head_chunks` | Head chunk count |
| `prometheus_tsdb_head_chunks_storage_size_bytes` | Disk bytes in `chunks_head` |
| `prometheus_tsdb_head_samples_appended_total{type=...}` | Appended samples by type |
| `prometheus_tsdb_compactions_total` | Compaction runs executed (not exclusively successes) |
| `prometheus_tsdb_compactions_failed_total` | Compactions failed |
| `prometheus_tsdb_compaction_duration_seconds_bucket` | Compaction duration histogram |
| `prometheus_tsdb_compaction_populating_block` | 1 while writing a compacted block |
| `prometheus_tsdb_reloads_failures_total` | Disk block metadata reload errors |
| `prometheus_tsdb_wal_corruptions_total` | WAL corruptions detected |
| `prometheus_tsdb_mmap_chunk_corruptions_total` | Memory-mapped chunk corruptions |
| `prometheus_tsdb_data_replay_duration_seconds` | Disk replay duration of most recent startup |
| `prometheus_tsdb_checkpoint_creations_failed_total` | Failed WAL checkpoint creations |
| `prometheus_tsdb_checkpoint_deletions_failed_total` | Failed checkpoint cleanups |
| `prometheus_tsdb_head_truncations_failed_total` | Failed head truncations |
| `prometheus_tsdb_time_retentions_total` | Blocks deleted by time retention |
| `prometheus_tsdb_size_retentions_total` | Blocks deleted by size retention |
| `prometheus_tsdb_blocks_loaded` | Blocks loaded in TSDB (version-dependent) |
| `prometheus_config_last_reload_successful` | Latest config reload status |
| `process_resident_memory_bytes` | Process RSS |
| `process_cpu_seconds_total` | Cumulative process CPU |
| `go_goroutines` | Live Go goroutine count |

**Note:** an absent metric never means 0. Agent Mode omits most server TSDB metrics. Check release changelogs and live `/metrics` before alerting on them.

### 5.3. Ingestion, Series Churn, and Head Pressure

~~~promql
sum by(instance,type) (
  rate(prometheus_tsdb_head_samples_appended_total[5m])
)
~~~

~~~promql
prometheus_tsdb_head_series
~~~

~~~promql
rate(prometheus_tsdb_head_series_created_total[5m])
~~~

~~~promql
rate(prometheus_tsdb_head_series_removed_total[5m])
~~~

Interpretation:

- Appended samples rise while series stay flat: heavier write volume, higher WAL/disk throughput.
- Series count climbs sharply: rising head RAM and index cardinality.
- High `created/s` while `head_series` stays flat: heavy churn—still burning heavy CPU, WAL, and index work.
- Pair with target scrape metrics to pinpoint the culprit job, namespace, or metric family.

Never run `count({__name__=~".+"})` across a stressed TSDB just to gauge cardinality; heavy wildcard scans worsen CPU and I/O contention. Use `/api/v1/status/tsdb` or pre-aggregated diagnostics cleanly.

### 5.4. Compaction Rate and Duration

~~~promql
increase(prometheus_tsdb_compactions_failed_total[3h])
~~~

~~~promql
increase(prometheus_tsdb_compactions_total[3h])
~~~

~~~promql
prometheus_tsdb_compaction_populating_block
~~~

Classic histogram duration:

~~~promql
histogram_quantile(
  0.95,
  sum by(instance,le) (
    rate(prometheus_tsdb_compaction_duration_seconds_bucket[6h])
  )
)
~~~

Compaction runs intermittently rather than smoothly. With very few runs in 6 hours, p95 looks noisy; verify sample counts, per-run log durations, block sizes, and I/O latency—never merge HA replicas A/B as one compactor.

### 5.5. WAL Replay and Corruption

~~~promql
prometheus_tsdb_data_replay_duration_seconds
~~~

~~~promql
increase(prometheus_tsdb_wal_corruptions_total[1d])
~~~

~~~promql
increase(prometheus_tsdb_mmap_chunk_corruptions_total[1d])
~~~

`data_replay_duration_seconds` records **the completed startup replay duration** once Prometheus boots, not live seconds during an ongoing boot. While Prometheus is still booting, rely on container logs, Pod events, and external monitors. Post-boot, compare replay duration against baselines for comparable load/version.

Zero corruption counters **never prove all files are intact**—the server might still be crashing before reaching corrupted segments.

### 5.6. CPU, RSS, GC, and Container Limits

~~~promql
rate(process_cpu_seconds_total{job="prometheus-self"}[5m])
~~~

~~~promql
process_resident_memory_bytes{job="prometheus-self"}
~~~

~~~promql
go_goroutines{job="prometheus-self"}
~~~

Look past node-level free RAM. A Kubernetes Pod capped at tight cgroup limits gets `OOMKilled` from RSS, cache, or Go heap spikes even on nearly idle nodes. Inspect `container_memory_working_set_bytes`, CPU throttling, and Kubernetes termination reasons where available.

### 5.7. Sample Ingestion vs Remote Write Throughput

Prometheus can keep scraping and writing locally while `remote_write` stalls. Whenever WAL/disks swell, check:

~~~promql
prometheus_remote_storage_samples_pending
~~~

~~~promql
rate(prometheus_remote_storage_samples_failed_total[5m])
~~~

~~~promql
clamp_min(
  prometheus_remote_storage_queue_highest_timestamp_seconds
-
  prometheus_remote_storage_queue_highest_sent_timestamp_seconds,
  0
)
~~~

`samples_pending` tracks shard queue RAM while WAL watchers hold deeper backlogs. Remote-write outages rarely break local compaction directly yet add WAL pressure and widen RPO risk. Never wipe WAL to clear remote-write backlogs.

## 6. Why Compaction Runs Slowly or Fails

### 6.1. Which Resources Does Compaction Consume?

Prometheus compaction reads chunks/indexes from source blocks, re-encodes chunks/postings, applies tombstones, writes new index/chunks/metadata, and only afterward frees source blocks. It demands:

- **Disk read throughput**, especially reading indexes and chunks.
- **Disk write throughput and IOPS** writing destination blocks.
- **CPU** encoding chunks and sorting indexes/postings.
- **Memory/page cache** streaming chunks.
- **Temporary disk headroom** while source and destination blocks coexist.
- **POSIX-reliable filesystem semantics** for atomic renames and fsync.

A huge block packing millions of series compacts slowly long after live `samples/sec` calmed down.

### 6.2. Running Slowly Is Not Failing

Separate cleanly:

- **Slow yet progressing:** read/write I/O stays active, destination block grows, zero new errors—monitor headroom, elapsed time, and SLAs.
- **Failing:** `compactions_failed_total` rises with logs showing `ENOSPC`, `EIO`, permission errors, checksum/index corruption, or config bugs.
- **Hung/stalled:** process stays alive with near-zero CPU/I/O and stale logs—suspect locks, cgroup throttling, blocked storage I/O, cache thrash, or deadlocks.

Save logs and timestamps before restarting. Killing mid-compaction forces re-work on the next boot, burning headroom and delaying recovery.

### 6.3. Resource Contention Against PromQL/Grafana/Rules

Heavy 30-day Grafana charts, broad regexes, massive `histogram_quantile` calls, or heavy recording rules fight compaction for CPU and I/O:

1. Inspect active queries and recently changed dashboards/alert rules.
2. Compare `prometheus_engine_query_duration_seconds`, query CPU, and timeouts against compaction spikes.
3. Check Kubernetes CPU limits/throttling and node `iowait`.
4. Check whether backups, snapshots, log shippers, or AV scans run concurrently.
5. Optimize queries/rules or trim concurrency inside reviewed windows with rollback.
6. Never disable compaction long-term to "save I/O"—uncompacted blocks, WAL, and head overhead pile up fast.

### 6.4. Tombstones and `delete_series` Never Free Disk Instantly

Prometheus Admin API `delete_series` records logical tombstones across a time window. Bytes remain on disk until subsequent compaction rewrites blocks; `clean_tombstones` incurs heavy I/O and requires admin privileges. On a full disk, deleting/cleaning can consume **additional temporary space** before reclaiming anything.

**Never enable `--web.enable-admin-api` just to panic-delete production series.** If sensitive/PII leaks mandate purging, follow security-approved procedures with snapshots, scoped matchers, disk headroom projections, and rollback plans.

### 6.5. Too Many Blocks or Overlapping Blocks

Compaction/reload failures strike when overlapping blocks or corrupt metadata exist. Never delete random ULID block directories. Instead:

- Record exact ULIDs and timestamps from error logs.
- Inspect block metadata (on a snapshot/offline copy where possible).
- Compare against backups or object-storage shipped blocks.
- Run version-matching `promtool tsdb list`/`analyze` offline against copies.
- Restore from verified backups or run controlled repair procedures.

### 6.6. Filesystems Unsuitable for Local TSDB

Per Prometheus guidelines, NFS and POSIX-unsafe network filesystems are **unsupported** for local TSDB due to corruption risks. Every Prometheus HA replica requires dedicated local/block PVC storage—never share one writable TSDB directory across replicas or mount NFS to "scale storage." For long-term shared storage, use purpose-built remote storage architectures.

### 6.7. Signs Compaction Just Triggered Disk Full

Timeline to verify:

~~~text
T0: block compaction begins
T1: disk usage climbs rapidly as destination block writes
T2: available space hits ~0; Prometheus logs ENOSPC
T3: compaction fails / WAL writes fail
T4: appends, rules, targets, and readiness degrade
~~~

Treat this as **one hypothesis**, not default truth. If disk usage climbed steadily well before `T0` alongside surging label churn, ingestion growth is the root cause and compaction merely tripped the final threshold.

## 7. Slow Restarts: Deconstructing Startup and WAL Replay

### 7.1. Why Prometheus Stays Unready Even Though Process Is Running

Local TSDB server startup follows phases like:

~~~mermaid
flowchart TD
    B["Start process / load flags"] --> L["Acquire TSDB lock / filesystem checks"]
    L --> M["Load persistent block metadata"]
    M --> MM["Replay on-disk m-mapped head chunks"]
    MM --> CP["Read latest WAL checkpoint"]
    CP --> W["Replay WAL segments / reconstruct head"]
    W --> DB["TSDB started"]
    DB --> C["Load configuration, SD, rules"]
    C --> R["Ready for queries and scrapes"]
    R --> RR["Remote queues / rule groups stabilize"]
~~~

Exact sequences vary by version and runtime. **Seeing a running PID or open TCP port never means TSDB replay finished**; rely on readiness probes and synthetic queries to confirm serving state.

### 7.2. Common Startup Log Milestones

Recent Prometheus logs emit milestones like:

~~~text
Replaying on-disk memory mappable chunks if any
On-disk memory mappable chunks replay completed
Replaying WAL, this may take a while
WAL checkpoint loaded
WAL segment loaded  segment=... maxSegment=...
WAL replay completed  ... total_replay_duration=...
TSDB started
Completed loading of configuration file
Server is ready to receive web requests.
~~~

Capture UTC timestamps and elapsed duration per phase (field names vary by version). Advancing `WAL segment loaded` counts show **healthy yet slow progress**. Stalling indefinitely on a single segment warrants inspecting disk I/O, hardware errors, and RAM.

### 7.3. Large WALs Are Not Just Sample Volume

Replay duration scales with:

- Number of WAL segments and checkpoint size to read.
- Series record counts and active cardinality—not samples alone.
- Label lengths, series churn, native histograms, and exemplar payloads.
- Out-of-order entries, WBL/OOO chunks (if enabled).
- CPU speed, decompression, heap allocations, and GC overhead.
- Disk read latency, throughput, and filesystem health.
- Cold OS page caches post-restart or rescheduling onto slower nodes.
- Feature flags like memory snapshots on shutdown (never toggle without consulting version docs).

Two Prometheus servers holding identical 2-hour WAL durations can have wildly different replay times depending on churn.

### 7.4. Startup Duration Is a Measurable Budget

Suppose a Pod measures:

~~~text
Container init / volume attach:  35 seconds
TSDB block scan:                 15 seconds
Mmap chunks replay:              70 seconds
WAL checkpoint + segments:      300 seconds
Load config / discovery / rules: 20 seconds

Total (modeled):                440 seconds = 7 min 20 sec
~~~

If a liveness probe kills containers after **60 seconds**, Prometheus will **never finish booting** even on healthy storage. Use Kubernetes `startupProbe` to protect legitimate slow startups (`failureThreshold × periodSeconds` exceeding measured WAL replay baseline plus safety margin), keeping readiness false until serving.

Never stretch `startupProbe` infinitely to mask hung processes or storage corruption; monitor startup duration and log progress independently.

### 7.5. Three Distinct Restart Loop Patterns

| Symptom | Hypothesis | Action |
| --- | --- | --- |
| Pod Running then killed at fixed probe interval | Overly tight liveness probe, missing `startupProbe` | Tune probes from evidence; inspect replay logs |
| Pod `OOMKilled` mid-WAL replay | Head cardinality/churn exceeds memory limit | Raise RAM / fix series load, size properly, canary |
| Process exits with `corrupt WAL/index/checksum` | TSDB storage corruption | Execute backup/snapshot/restore plan; never wipe blindly |
| Process exits with `no space left on device` | `ENOSPC` during replay/writes | Restore disk headroom before restarting |
| Pod `Pending`/`ContainerCreating` with mount error | CSI/PVC attach/resize/permission fault | Fix storage/K8s layer before TSDB |
| Process Running, silent logs, stalled I/O | Kernel/volume stall | Engage storage backend team |
| Query HTTP 503 while replay progresses | Readiness still false | Monitor progress; do not route query traffic early |

### 7.6. When to Suspect Storage Corruption

Watch for phrases like `unexpected EOF`, `invalid checksum`, `corruption in segment`, `invalid record type`, `block index`, or `failed to read checkpoint`. Some warnings occur even when Prometheus auto-recovers trailing WAL entries—read **full logs and exit status** to judge whether data loss actually happened.

Distinguish transient I/O or permission errors from genuine corruption. Never delete `wal/` simply because `Replaying WAL` looks slow; doing so throws away the most recent uncompacted telemetry.

### 7.7. Post-Ready Recovery Still Takes Time

- Service discovery needs full reconcile and scrape cycles.
- Recording and alerting rules need evaluation cycles to repopulate derived series.
- Remote-write queues replay WAL backlogs, temporarily trailing behind live time.
- Grafana queries lag briefly on cold OS page caches.
- Alertmanager notifications/silences/HA dedup settle after catching up.

**Ready** proves HTTP handlers respond, not that remote-write backlogs drained or every rule fired.

## 8. Long-Term Pressure Drivers: Cardinality, Sample Rate, Retention, and Storage

### 8.1. Cardinality Explodes Head and Index Footprint

Dangerous metric pattern:

~~~text
http_requests_total{
  method="GET",
  route="/orders/12345678",
  user_id="987654321",
  trace_id="f90e..."
}
~~~

Per-request `route`/`user_id`/`trace_id` values mint a **brand-new series per combination**, expanding TSDB head RAM, WAL series records, chunks/indexes, and compaction costs simultaneously.

Proper bounded labels:

~~~text
http_requests_total{
  method="GET",
  route="/orders/{id}",
  status_class="2xx"
}
~~~

Keep request/user IDs in traces and structured logs, never Prometheus labels. Once bloated series land in TSDB, fixing instrumentation **stops new growth**, while legacy blocks linger until retention/compaction ages them out—disks do not shrink instantly.

### 8.2. Scrape Density and Sample Ingestion

50,000 series scraped every 15 seconds yields roughly:

~~~text
50,000 / 15 ≈ 3,333 samples/s
~~~

Scaling targets 4× or adding 500 framework metrics per Pod scales ingestion linearly. Still, `scrape_samples_scraped` never equals appended samples verbatim when `metric_relabel_configs`, scrape errors, native histograms/exemplars, or duplicate samples intervene.

Diagnostics:

~~~promql
sum by(job) (
  scrape_samples_scraped
)
~~~

~~~promql
sum by(job) (
  scrape_samples_post_metric_relabeling
)
~~~

~~~promql
topk(
  10,
  sum by(job) (scrape_samples_post_metric_relabeling)
)
~~~

Filter by concrete `job` labels to keep diagnostic cost minimal under load—never issue cluster-wide wildcard counts mid-incident.

### 8.3. Recording Rules Can Add Series Too

A rule keeping unbounded dimensions:

~~~promql
sum by(service,route,customer_id) (
  rate(http_requests_total[5m])
)
~~~

mints high-cardinality derived series in local TSDB. Use bounded groups instead:

~~~promql
sum by(service,route) (
  rate(http_requests_total[5m])
)
~~~

Remove high-cardinality labels only where analytics/tenant rules permit, while fixing instrumentation upstream to shrink local TSDB pressure. Remember `write_relabel_configs` filters solely outbound `remote_write`, never local storage.

### 8.4. Retention Is Not a Substitute for Storage Architecture

If an organization needs 1-year history while local PVCs fit 14 days:

- Keep hot working data in local Prometheus sized with WAL/compaction headroom.
- Offload long-term history to approved remote storage (Thanos, Mimir, VictoriaMetrics) auditing ingestion/query SLOs, tenancy/auth, and HA dedup.
- Evaluate rules/queries at the right architectural tier without assuming instant remote-query consistency.
- Before trimming local retention, verify **remote storage genuinely received and retained historical data**—enabling `remote_write` alone is not an automatic verified backup.

### 8.5. Multiple Replicas Multiply Storage Costs

HA pairs A/B scraping identically demand **two separate disks/PVCs and memory pools**, never sharing one TSDB directory. Sharding `2 shards × 2 replicas` multiplies into four distinct storage footprints; size disks per shard/replica including failover load.

Even when HA query dedup hides one disk-full replica inside Grafana, your redundancy vanished. Monitor disk, WAL, restarts, and compaction **per `instance` and PVC**, never solely via cluster-wide sums.

## 9. Runbook A — Disk Nearly Full or Full

### 9.1. Branch A1: Nearly Full, Prometheus Still Writing

Proceed in least-destructive order:

1. **Halt destructive commands:** never delete `wal/`, `chunks_head/`, checkpoints, or random ULID blocks.
2. **Measure the true volume:** `df -hT /prometheus`, `df -i`, PVC, StorageClass, and mount info.
3. **Quantify growth:** bytes used/available, inodes, 1h/24h burn rate, active series, and samples/sec.
4. **Separate consumers:** WAL/head vs persisted blocks vs non-TSDB logs/snapshots/backups.
5. **Audit effective retention:** Prometheus version, loaded time/size settings, block ages, and buffer margins.
6. **Prioritize capacity/IOPS expansion** per policy, factoring in compaction peak space.
7. **Trim input pressure cleanly:** fix label/cardinality regressions, drop optional debug scrapes, or relax scrape cadence if business SLOs permit.
8. **If trimming retention:** understand it removes only fully expired persisted blocks rather than reclaiming space instantly.
9. **Observe across at least one full TSDB block/compaction cycle** confirming stable headroom.
10. **Log changes/rollbacks** ensuring zero silent loss of critical targets or rules.

Never relax scrape intervals or drop SLO metrics casually. At 98% disk usage when compaction needs 15–20% buffer, shaving 1 day off retention rarely rescues an in-flight block write.

### 9.2. Branch A2: Disk Already Hit `ENOSPC`

Primary goal: **restore enough free bytes/inodes for TSDB to resume writing safely**:

~~~text
Identify ENOSPC in logs / df
  -> Separate bytes exhaustion vs inode exhaustion
  -> Pin exact PVC and underlying filesystem
  -> Assess backups / RPO / surviving HA peer
  -> Pick non-destructive expansion or remove verified non-TSDB files
  -> Confirm live df inside Pod reflects reclaimed space
  -> Watch Prometheus appends, WAL, and compaction recover
  -> Reconcile data gaps
~~~

Priority actions:

- **Expand PVC/volume** where CSI drivers and change windows allow; verify resized `df` inside the Pod.
- Clean **non-TSDB logs/tmp/backups/snapshots** only after owner confirmation and verifying no open file handles remain.
- Raise storage backend quotas/IOPS if volume limits stalled throughput rather than raw TSDB size.
- Route heavy dashboard queries to a healthy HA replica temporarily without sharing writable disks.
- If ingestion cuts are unavoidable, target **offending cardinality families or non-critical jobs** per SLO with explicit rollback.

**Strongly discouraged:** deleting WAL, deleting `chunks_head`, removing block folders manually, `rm -rf /prometheus/*`, deleting PVCs, or panic-invoking `delete_series`/`clean_tombstones`. All risk irreversible data loss, corrupted compaction, or heavy extra I/O on a saturated disk.

### 9.3. Inodes Exhausted Despite Free Gigabytes

Symptoms:

~~~text
df -h -> tens of GiB free
df -i -> IUse%=100%, IFree=0
Prometheus/OS file creation -> ENOSPC
~~~

Often unrelated to TSDB itself: uncontrolled log rotation, temp artifacts, or backup tools spawn millions of tiny files exhausting inodes. Locate the inode-heavy tree using **I/O-bounded scans** and clean safely with owners. Note expanding a PVC does not always raise inode limits linearly on every filesystem—verify filesystem-specific mechanics.

### 9.4. When Prometheus Enters `CrashLoopBackOff` After `ENOSPC`

- Inspect Pod termination reasons, Events, and `--previous` logs rather than assuming corruption immediately.
- Confirm usable disk headroom returned before letting Kubernetes keep restarting the container.
- Ensure `startupProbe` allows clean WAL replay without masking real I/O stalls.
- If both HA peers failed, remediate **one at a time** so both never risk simultaneous downtime.
- Verify fresh samples post-boot rather than assuming readiness 200 equals full recovery.

### 9.5. How to Confirm the System Is Truly Safe Again

- Filesystem headroom covers compaction peaks plus WAL/head margins.
- `prometheus_tsdb_compactions_failed_total` and write errors stop climbing.
- WAL/head/chunk appends stay steady and targets stay UP.
- PromQL/Grafana return fresh sample timestamps (not cached history).
- Alerts and recording rules evaluate normally on the right backend.
- Remote-write queues/lags clear cleanly where configured.
- Any outage gaps and RPO impacts are quantified.
- Sibling HA replicas and shared storage dependencies remain error-free.

## 10. Runbook B — Slow or Repeatedly Failing Compaction

### 10.1. Required Evidence

- Rising compaction duration vs baseline, or climbing `prometheus_tsdb_compactions_failed_total`.
- Abnormal changes across block/WAL/head disk footprint, `chunks_head`, and block counts.
- Disk IOPS/`iowait`, CPU, cgroup throttling, and RAM proximity to limits.
- Query/rule p95 latency spikes coinciding with compaction windows.
- Log messages showing `ENOSPC`, `EIO`, permissions, checksum/index errors, or overlaps.

~~~promql
increase(prometheus_tsdb_compactions_failed_total[3h])
~~~

~~~promql
prometheus_tsdb_compaction_populating_block
~~~

~~~promql
prometheus_tsdb_head_series
~~~

~~~promql
prometheus_tsdb_head_chunks_storage_size_bytes
~~~

Read-only Kubernetes log filter:

~~~bash
kubectl -n monitoring logs pod/prometheus-k8s-0 \
  -c prometheus --timestamps --since=2h \
  | grep -Ei 'compact|block|wal|corrupt|error|no space|io'
~~~

Treat grep solely as a quick filter; inspect surrounding context for stack traces, start times, and triggers (add `--previous` after restarts).

### 10.2. Compaction Error Triage Matrix

| Symptom | Hypothesis | Verify |
| --- | --- | --- |
| `no space left on device` writing block | Compaction temp peak exceeds headroom | `df`/PVC and source+dest block sizes |
| `permission denied` | Owner/`fsGroup`/mount permissions | Pod `securityContext`, `stat`, Events |
| `input/output error` | Storage backend / filesystem fault | CSI/node/kernel/vendor telemetry |
| `checksum mismatch` / `invalid index` | Corruption | Block ULID and offline snapshot/backup |
| High duration, zero errors | Slow I/O/CPU or bloated series | IO quotas, cgroup CPU, label churn |
| Zero new compactions running | TSDB startup/reload stalled | Logs, head state, process liveness |
| Failures after storage change | Unsupported filesystem semantics | StorageClass, mount type, driver |
| Failures after metric-format change | Histogram/OOO/version support mismatch | Release notes, error string, config |

### 10.3. Pinpoint the Bottleneck Before Scaling Hardware

**CPU saturated:** check RSS/GC/throttling and heavy queries/rules; expand CPU thoughtfully if workload cannot shrink.

**Disk saturated:** check read/write bytes, IO latency, provisioned IOPS/throughput, storage tiers, and burst credits. Stagger concurrent snapshot/backup jobs.

**RAM near limit:** adjust memory headroom when justified while fixing series churn; compaction and queries both spike RAM.

**Disk full:** expand PVC or remove verified non-TSDB files rather than tweaking compaction concurrency blindly.

**Zero progress:** gather logs, block metadata, and brief profiles/stacks during a low-impact window checking locks, stalled I/O, corruption, or bugs.

Test one prioritized hypothesis against baseline per change.

### 10.4. Analyze Blocks Offline Using Snapshots/Copies

Against an approved offline copy or snapshot:

~~~bash
promtool tsdb list /snapshots/prometheus-data
promtool tsdb analyze /snapshots/prometheus-data
~~~

Check `promtool tsdb --help` for your version first. Analysis scans consume heavy CPU and I/O—avoid running them against saturated live PVCs whenever snapshots exist.

Questions to answer:

- Do blocks show healthy time ranges and compaction levels?
- Are there broken ULIDs, unexpected overlaps, or corrupt indexes/checksums?
- Which metric families or labels exploded?
- Did `tombstones` accumulate awaiting compaction cleanup?
- Do block sizes match expected ingestion and retention?

**Never copy snapshot blocks back into a writable live data directory.** Restores demand clean stop/isolation procedures.

### 10.5. What Can Retention Help With—and What Not?

Trimming time/size retention shrinks **long-term immutable blocks** yet never resolves:

- Active Head cardinality.
- WAL/`chunks_head` space needed for durability.
- Temporary peak disk required by in-flight compaction.
- Checksum corruption, slow disk I/O, or unsupported filesystems.
- Samples already dropped during `ENOSPC`.

Time retention only deletes wholly expired blocks; size retention evicts whole oldest blocks. Raising retention later **cannot restore deleted blocks**.

### 10.6. Compaction Branch Closure Criteria

1. Compaction failure counters stop climbing across observation windows.
2. At least one fresh compaction finishes cleanly under comparable load.
3. Usable disk bytes and inodes stayed comfortably positive through peak block writes.
4. CPU/IOPS/latency and TSDB RAM settled back to healthy baselines.
5. Block retention advances smoothly without piling up stale uncompacted blocks.
6. Queries, rules, remote write, and alerting run error-free.
7. Any corrupt-block data gaps or restores are explicitly documented.

## 11. Runbook C — Slow Restarts

### 11.1. Pinpoint Which Startup Stage Slowed Down

~~~mermaid
flowchart TD
    A["Pod scheduling / PVC attach"] --> B["Container initialization"]
    B --> C["Start Prometheus process"]
    C --> D["Scan persistent block metadata"]
    D --> E["Replay memory-mapped head chunks"]
    E --> F["Replay latest WAL checkpoint"]
    F --> G["Replay WAL / optional WBL records"]
    G --> H["TSDB started"]
    H --> I["Load config, scrape discovery, rules"]
    I --> J["Ready / metrics & query available"]
~~~

Model diagram only; log wording varies across releases.

| Stage | Evidence source | Typical root cause |
| --- | --- | --- |
| Pod Pending / ContainerCreating | `kubectl describe pod`, Events | PVC attach, mount, scheduler, CSI |
| Container init | Init/main container logs | Missing config, permissions, image pull |
| TSDB block scan | Pre-WAL TSDB logs | Many blocks, corrupt index/metadata, slow disk |
| Mmap head chunks | `On-disk memory mappable chunks replay completed` | Bloated/corrupt `chunks_head`, slow I/O |
| Checkpoint / WAL | `WAL segment loaded` / `WAL replay completed` | High segment count, series churn, CPU/RAM |
| Config / rules | `Completed loading of configuration file` | Slow validation, massive rule files, SD |
| Process Ready yet Grafana slow | Query logs/API/self-metrics | Cold OS page cache, heavy queries, remote store |

### 11.2. Read-Only Kubernetes Checks

~~~bash
kubectl -n monitoring get pod prometheus-k8s-0 -o wide
kubectl -n monitoring describe pod prometheus-k8s-0

kubectl -n monitoring logs pod/prometheus-k8s-0 \
  -c prometheus --timestamps --since=2h

kubectl -n monitoring logs pod/prometheus-k8s-0 \
  -c prometheus --previous --timestamps
~~~

Names are illustrative (Operator/sharded setups vary). `--previous` may expire cleanly, and unmounted PVCs produce zero Prometheus process logs—check CSI/storage Events instead.

### 11.3. Progressing WAL Replay vs Hung Startup

Example healthy log sequence:

~~~text
09:00:00 Starting TSDB
09:00:12 Replaying on-disk memory mappable chunks
09:00:40 On-disk memory mappable chunks replay completed
09:00:40 Replaying WAL, this may take a while
09:01:30 WAL segment loaded segment=52 maxSegment=80
09:03:40 WAL segment loaded segment=80 maxSegment=80
09:03:41 WAL replay completed total_replay_duration=181s
09:03:55 TSDB started
09:04:00 Server is ready to receive web requests.
~~~

Advancing segment numbers paired with active disk reads/CPU mean **normal progressing replay**. Halting repeatedly on one segment with checksum/IO errors or probe kills demands fixing the root fault rather than loop restarting.

Segment counts alone cannot linearly predict remaining seconds because record density, churn, checkpoints, mmap chunks, and cold storage speeds vary; measure total elapsed times against comparable workloads.

### 11.4. Startup Budget and Kubernetes Probes

Modeled breakdown:

~~~text
PVC attach + mount:        30 seconds
Block scan + mmap head:   110 seconds
WAL replay:               280 seconds
Load config / rules:       20 seconds

Total:                    440 seconds ≈ 7m 20s
~~~

A liveness probe killing after 60 seconds guarantees **permanent CrashLoop**, forcing repeated replays.

Use `startupProbe` so liveness and readiness wait safely during valid boot cycles (illustrative fragment—**calibrate before deploying**):

~~~yaml
startupProbe:
  httpGet:
    path: /-/ready
    port: web
  periodSeconds: 10
  failureThreshold: 90

readinessProbe:
  httpGet:
    path: /-/ready
    port: web
  periodSeconds: 5
  failureThreshold: 3

livenessProbe:
  httpGet:
    path: /-/healthy
    port: web
  periodSeconds: 10
  failureThreshold: 3
~~~

This illustrative `startupProbe` budgets up to 15 minutes (`90 × 10s`), **not a copy-paste production default**. Calibrate from measured p95/p99 replay durations, storage tiers, and canary runs, verifying port name (`web`) matches the container. Under Prometheus Operator, edit CR/Helm values per chart version rather than patching Operator-managed StatefulSets directly.

Never stretch timeouts endlessly to disguise hung processes or corruption; investigate whenever logs and I/O stall past reasonable budgets.

### 11.5. Distinguish `OOMKilled` from Liveness Kills

- **Exit code 137 / `OOMKilled`:** memory limit exceeded by head series/replay allocations. Check termination reason, cgroup usage, and head cardinality.
- **Liveness failed:** kubelet terminated container due to short probe budget; compare container start time vs probe failure Events.
- **Readiness failed:** Pod withheld from service endpoints yet left running to finish WAL replay.
- **Non-zero exit + error log:** TSDB corruption, invalid CLI flags/config, `ENOSPC`, permissions, or signals.
- **Pod Pending:** stuck in CSI volume attach/mount, filesystem expansion, or scheduling prior to replay.

Always verify **termination reason and logs** rather than guessing from an exit code number alone.

### 11.6. Long-Term Fixes When Churn Slows WAL Replay

1. Locate churning metrics/labels and patch instrumentation (route templates, bounded enums).
2. Review scrape targets, intervals, and cardinality budgets.
3. Track `prometheus_tsdb_head_series_created_total`, head memory, and WAL footprint.
4. Benchmark disk read throughput/latency and CPU/GC headroom.
5. Shard workloads cleanly with isolated data paths when load exceeds single-instance limits.
6. Test startup replay times in staging/canary against production-like series footprints.
7. Size `startupProbe` around measured upper bounds.
8. Perform rolling restarts **one replica at a time**, never killing both HA peers together.

Fixing instrumentation reduces **future WAL growth**; pre-existing WAL segments still age out naturally so the very next restart after patching remains heavy.

### 11.7. Safe Response on WAL/Chunk/Index Corruption Logs

**Safe workflow:**

- Record exact error text, segment/block ULID, timestamp, Prometheus version, and storage backend.
- Stop infinite crash loops immediately to keep evidence intact.
- Verify valid backups, surviving HA/remote copies, and acceptable RPO.
- Run `promtool` and filesystem checks strictly against **offline copies/snapshots**.
- Practice restores into an **isolated environment** before touching production storage.
- Only under break-glass approval with zero usable backups should corrupted files be isolated per official guidance—explicitly **accepting data loss in that window**.
- Never wipe `wal/` or block directories on live DBs as a default troubleshooting step.
- Reconcile resulting data gaps and remote-write replay state afterward.

Prometheus documentation explicitly warns removing corrupt files is a **last resort**, never routine maintenance.

### 11.8. Readiness Does Not Mean Full Business Recovery

After boot:

- `/-/ready` and TSDB health pass.
- Historical TSDB data is queryable and fresh samples arrive.
- Targets stay UP across multiple scrape cycles without new scrape failures.
- Recording and alerting rules load and evaluate cleanly.
- Remote-write queues drain backlogs without rising failures/drops.
- Grafana queries return fresh timestamps with expected labels (not stale cache).
- Zero CrashLoop/OOM/CSI warnings over the stabilization window.

Document any lost WAL records or blocks honestly in RPO records instead of assuming `/-/ready` proves zero data loss.

## 12. Capacity Planning: Retention, Samples/s, and Compaction Buffer

### 12.1. Sample-Block Estimation Formula

Prometheus storage docs approximate data bytes via:

~~~text
disk_for_samples ≈
    ingested_samples_per_second
  × retention_seconds
  × compressed_bytes_per_sample
~~~

Typical TSDB compression lands around **1–2 bytes/sample** for many workloads, though never a guaranteed ceiling. Actual consumption varies heavily with label lengths, indexes, churn, histogram buckets, metadata, exemplars, OOO data, and compression ratios. **This formula omits WAL/head peaks, index overhead, snapshots, and compaction temporary bytes.**

### 12.2. Sizing Example at 180,000 Samples/s

Assume:

~~~text
Average ingestion:   180,000 samples/s
Retention:           10 days = 864,000 seconds
Assumed compression: 1.5 bytes/sample
~~~

Math:

~~~text
Samples = 180,000 × 864,000
        = 155,520,000,000 samples

Compressed sample bytes ≈ 155,520,000,000 × 1.5
                        = 233,280,000,000 bytes
                        ≈ 217.3 GiB
~~~

This gives **sample payload only**, NOT your PVC size. Add:

- Block indexes, label symbol tables, and metadata.
- Peak WAL + checkpoints + `chunks_head`.
- Temporary destination block during compaction alongside source blocks.
- Filesystem metadata, reserved blocks, and any shared logs/snapshots.
- Headroom for cardinality growth, traffic bursts, and disk I/O jitter.
- Independent duplicate footprints for HA replicas.

Provisioning a 230 GiB PVC for that workload leaves virtually zero headroom despite the 217 GiB estimate.

### 12.3. Layered Disk Budgeting

~~~text
Usable PVC disk
  = steady retained persistent blocks
  + WAL/checkpoint peak
  + chunks_head peak
  + compaction temporary peak
  + filesystem metadata / operational artifacts
  + emergency free-space buffer
~~~

**Never** set `retention.size = PVC.size`. Prometheus docs advise capping size retention at roughly **80–85% of disk** as a starting point to leave 15–20% for temporary compaction growth—and heavy-churn clusters often require more than 20%.

### 12.4. Example 500 GiB Allocation

Assuming 500 GiB usable PVC space (post filesystem overhead):

| Component | Illustrative budget |
| --- | ---: |
| Steady-state retained blocks | 340 GiB |
| WAL + checkpoints peak | 35 GiB |
| `chunks_head`/mmap + misc TSDB files | 25 GiB |
| Compaction temporary growth | 60 GiB |
| Emergency free-space buffer | 40 GiB |
| **Total** | **500 GiB** |

Figures are **purely illustrative**, not universal guarantees across compaction levels. Never sum these arbitrarily and set `retention.size: 340GiB` forgetting that Prometheus **counts WAL and head chunks inside total size while deleting only persisted blocks**. Validate against live TSDB behavior and actual retention goals.

### 12.5. Burn Rate and Time-to-Full Estimates

Using available/used mountpoint metrics:

~~~text
D_free = 80 GiB
Observed growth rate = 8 GiB/h

T_to_full ≈ 80 / 8 = 10 hours
~~~

Simple ratios mislead right after compaction frees 40 GiB or during transient bursts. Compare 1h/6h/24h trends against block cycles, cardinality, backups, and retention cleanups rather than trusting one instantaneous slope.

PromQL linear forecast:

~~~promql
predict_linear(
  node_filesystem_avail_bytes{
    job="node",
    mountpoint="/var/lib/prometheus"
  }[6h],
  4 * 3600
) < 0
~~~

Projects 4 hours ahead on exact physical mountpoints (filtering out pseudo-filesystems). On Kubernetes CSI PVCs absent from host mountpoint rules, use `kubelet_volume_stats_available_bytes` per namespace/PVC or vendor CSI stats:

~~~promql
predict_linear(
  kubelet_volume_stats_available_bytes{
    namespace="monitoring",
    persistentvolumeclaim="prometheus-data"
  }[6h],
  4 * 3600
) < 0
~~~

**Warning:** compaction sawtooths and block deletes distort linear slopes; never trigger automated data deletion from `predict_linear` alone. Combine absolute free percentages, trends, and buffers.

### 12.6. Storage Capacity Is Not Just Bytes

Slow disks with plenty of free bytes still break Prometheus:

- Elevated WAL `fsync` latency capping ingestion throughput.
- Compaction failing to finish before the next cycle starts.
- High query scan latency.
- Prolonged WAL replay and Pod startup.
- CSI timeouts/retries and node `iowait` hurting sibling workloads.

Capacity plans must specify **IOPS, MB/s throughput, tail latency, filesystem guarantees**, and burst-credit budgets—tested via near-production canary loads.

### 12.7. Reduce Metric Footprint at the Source

Ranked by impact:

1. Remove unbounded labels (`trace_id`, `request_id`, `user_id`).
2. Enforce router templates rather than raw request URLs.
3. Drop unused debug/test metrics from production builds.
4. Trim excessive histogram bucket counts and tune native histograms intentionally.
5. Audit bloated exporters emitting thousands of unused per-Pod metrics.
6. Relax `scrape_interval` **intentionally** where SLOs and alert latency permit.
7. Apply `metric_relabel_configs` to cut **local ingest** when urgent (`write_relabel_configs` only cuts remote outbound payloads).
8. Shard targets cleanly and enforce bounded `sample_limit`/series budgets.
9. Alert on `head_series_created_total` post-rollout to catch regressions early.

## 13. Retention Settings Across Prometheus Versions

### 13.1. Do Not Assume Every Release Shares Identical Syntax

Older deployments configure flags:

~~~bash
prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --storage.tsdb.path=/prometheus \
  --storage.tsdb.retention.time=10d \
  --storage.tsdb.retention.size=350GB
~~~

**Newer** Prometheus docs support reloadable YAML fields in `prometheus.yml` (deprecating the legacy CLI retention flags):

~~~yaml
storage:
  tsdb:
    retention:
      time: 10d
      size: 350GB
~~~

**Never mix both blindly.** Check `prometheus --version/--help`, exact release docs, and live effective config. Docs note YAML fields override legacy flags when present, whereas older binaries fail validation on YAML retention keys. Under `kube-prometheus-stack`/Prometheus Operator, edit Prometheus CR/Helm values per CRD schema rather than patching StatefulSet args manually.

### 13.2. 15-Day Time Retention Is a Conditional Default

Per docs, when **neither time nor size retention is specified**, default time retention is normally **15 days**. When `size` is set without `time`, do not assume `15d` applies automatically across every version—inspect live effective settings. When both are set, whichever hits first triggers deletion.

Thus `time: 10d` + `size: 350GB` may actually retain only 4 days under heavy ingestion, or the full 10 days under light load. Verify **oldest retained sample timestamps** via PromQL/API when compliance/SLOs require guaranteed minimum history.

### 13.3. Realistic Expectations for Disk Reclamation

- Retention cleanup runs asynchronously in the background per whole block.
- Blocks must **wholly expire** before time retention deletes them.
- Size policy deletes whole oldest blocks to bring size down per implementation.
- WAL and `chunks_head` count toward total footprint yet **cannot be evicted individually** to enforce limits.
- Active compaction writing a destination block can push usage temporarily above configured limits.
- Release docs note varying cleanup cadences (historically ~2h cycles, faster block reload cycles in newer builds)—never promise instant reclamation within seconds of config reload.

Shrinking retention on a 100%-full volume often fails to clear `ENOSPC` alone whenever Pod unhealthiness or lack of temporary write bytes stalls cleanup.

### 13.4. Experimental Percentage Retention

Recent releases introduced experimental `storage.tsdb.retention.percentage`, scaling retention automatically as a percentage of filesystem capacity (adapting across PVC resizes). Verify **exact release behavior, feature status, and interaction** with `size`/`time` before enabling. Do not paste:

~~~yaml
storage:
  tsdb:
    retention:
      percentage: 80
~~~

into untested environments—per docs, startup can fail if Prometheus cannot query filesystem capacity while that option is enabled. For predictable compliance auditing, fixed size budgets aligned to disk plans often remain clearer until teams verify experimental behavior.

### 13.5. Validate Config Before Rollout

Where matching binaries exist:

~~~bash
promtool check config /etc/prometheus/prometheus.yml
~~~

Under Kubernetes Operator, inspect rendered Prometheus CRs, generated Secrets, and **live `/api/v1/status/config`** rather than relying solely on local YAML files. Valid syntax confirms structure—not that retention stays inside physical disk budgets. Remember **retention is a lifecycle policy, not a backup system**.

## 14. Dashboards and Alerting Rules for Disk, Compaction, and Restarts

### 14.1. Minimum Operational Dashboard Panels

| Panel | Source | Question answered |
| --- | --- | --- |
| PVC available bytes / % | kubelet/CSI | Approaching disk exhaustion? |
| Inode availability | node/kubelet | Running out of inodes despite free GiB? |
| Growth rate & time-to-full | PVC/node | Steady growth vs compaction peak? |
| Head series / chunks | TSDB self | Unexpected cardinality surge? |
| New series/s & appended samples/s | TSDB self | Churn vs traffic spike? |
| Compaction failures / duration | TSDB self | Slow progress vs failing? |
| WAL / head footprint | TSDB/filesystem | How large are replay/compaction peaks? |
| Replay duration / restarts / readiness | TSDB + kube-state-metrics | Boot slowness from TSDB vs CSI? |
| CPU / RSS / throttling / IOPS | node/process | Where is the resource bottleneck? |
| Remote-write lag / failed samples | remote self | Risk of outbound transport loss? |
| Latest sample freshness | Canary query | Are fresh samples reaching users? |

Scrape Pod/node/PVC metrics from an external failure domain because a disk-full Prometheus may **not stay alive to page itself**. Dashboards backed strictly by the failing sender also show No data right when needed most.

### 14.2. PVC Used Percentage

Where kubelet/CSI exposes volume metrics:

~~~promql
100 *
(
  1 -
  kubelet_volume_stats_available_bytes{
    namespace="monitoring",
    persistentvolumeclaim="prometheus-data"
  }
  /
  kubelet_volume_stats_capacity_bytes{
    namespace="monitoring",
    persistentvolumeclaim="prometheus-data"
  }
)
~~~

Not every CSI driver emits these series; missing series never mean 0% used—check `df` on the live mountpoint or storage provider dashboards.

### 14.3. Node Filesystem Used Percentage on Known Mountpoints

~~~promql
100 *
(
  1 -
  node_filesystem_avail_bytes{
    mountpoint="/var/lib/prometheus",
    fstype!~"tmpfs|overlay"
  }
  /
  node_filesystem_size_bytes{
    mountpoint="/var/lib/prometheus",
    fstype!~"tmpfs|overlay"
  }
)
~~~

Use only when Prometheus storage **actually resides on that host mountpoint** (Kubernetes PVCs usually mount elsewhere). Never read the wrong mountpoint and report "TSDB has 40% free."

### 14.4. Bounded Disk-Exhaustion Forecast

~~~promql
predict_linear(
  kubelet_volume_stats_available_bytes{
    namespace="monitoring",
    persistentvolumeclaim="prometheus-data"
  }[6h],
  4 * 3600
) < 0
~~~

True signals a linear projection hitting zero within 4 hours—never an exact deadline. Compaction/deletion sawtooths skew slopes, so pair forecasts with absolute bytes, growth trends, and compaction state.

### 14.5. Sample Rules Evaluated on an Independent Monitor

~~~yaml
groups:
  - name: prometheus-storage-alerts
    interval: 30s
    rules:
      - alert: PrometheusPVCFreeSpaceLow
        expr: |
          (
            kubelet_volume_stats_available_bytes{
              namespace="monitoring",
              persistentvolumeclaim="prometheus-data"
            }
            /
            kubelet_volume_stats_capacity_bytes{
              namespace="monitoring",
              persistentvolumeclaim="prometheus-data"
            }
          ) < 0.15
        for: 15m
        labels:
          severity: warning
        annotations:
          summary: "Prometheus PVC below 15% free space"
          description: "Inspect WAL/head and compaction headroom."

      - alert: PrometheusTSDBCompactionFailures
        expr: |
          increase(
            prometheus_tsdb_compactions_failed_total{
              job="prometheus-self"
            }[3h]
          ) > 0
        for: 5m
        labels:
          severity: warning
        annotations:
          summary: "Compaction failing on {{ $labels.instance }}"
          description: "Check ENOSPC, I/O, block metadata, and filesystem."

      - alert: PrometheusWALCorruptionsDetected
        expr: |
          increase(
            prometheus_tsdb_wal_corruptions_total{
              job="prometheus-self"
            }[1d]
          ) > 0
        for: 2m
        labels:
          severity: critical
        annotations:
          summary: "WAL corruption on {{ $labels.instance }}"
          description: "Preserve evidence and run backup/restore runbook."
~~~

Calibrate illustrative labels and thresholds to real cluster footprints. Because these go silent if self-metrics stop arriving, pair with expected target inventories, `up==0`, missing-PVC checks, Pod readiness, and restart-rate alerts—never forcing identical cardinality caps across unequal shards.

### 14.6. Replay Duration Does Not Measure Pods Currently Stuck Booting

~~~promql
prometheus_tsdb_data_replay_duration_seconds > 300
~~~

reports startup duration **after the process finishes booting and exposes `/metrics`**, not live elapsed time while still unready. Catch hung startups via independent monitors and Kubernetes Pod state/Events:

~~~promql
up{job="prometheus-self"} == 0
~~~

Pair with absence guards to catch Pods missing from discovery altogether, cleanly separating steady replay progress, `OOMKilled`, probe kills, PVC mount failures, and corrupt WALs.

## 15. Kubernetes Operator, StatefulSets, PVCs, and Rollouts

### 15.1. Do Not Confuse State Layers

~~~text
Helm values / Git source
    -> Prometheus Custom Resource (live desired state)
       -> Prometheus Operator reconciliation
          -> StatefulSet / Pod template
          -> PVC / PV / CSI volume
          -> Prometheus process / TSDB path
          -> Grafana, Alertmanager, remote storage
~~~

Helm values diverge from rendered manifests and live CRs, and the Operator overwrites ad-hoc StatefulSet edits during reconciliation. Storage also carries **PVC/PV immutability and StorageClass rules**—unlike changing a container image tag.

### 15.2. Match the Exact PVC to the Failing Pod

~~~bash
kubectl -n monitoring get prometheus -o wide
kubectl -n monitoring get statefulsets -o wide
kubectl -n monitoring get pods -o wide
kubectl -n monitoring get pvc -o wide

kubectl -n monitoring describe pod prometheus-k8s-0
kubectl -n monitoring describe pvc prometheus-data
~~~

Inspect `volumeMounts`, `--storage.tsdb.path`, and live `df -hT` inside the failing container rather than inspecting an unrelated replica/shard PVC.

### 15.3. Illustrative Prometheus CR Using `volumeClaimTemplate`

~~~yaml
apiVersion: monitoring.coreos.com/v1
kind: Prometheus
metadata:
  name: k8s
  namespace: monitoring
spec:
  replicas: 2
  storage:
    volumeClaimTemplate:
      spec:
        accessModes: [ReadWriteOnce]
        storageClassName: fast-ssd
        resources:
          requests:
            storage: 500Gi
~~~

This is an **illustrative** snippet, not a patch instruction. CRD/chart schemas vary by version. Editing `volumeClaimTemplate` rarely resizes **pre-existing PVCs** due to StatefulSet template immutability; resize existing PVCs via approved CSI workflows while syncing Git desired state.

**Never delete StatefulSets/PVCs to recreate from a CR** without validated backups/restores: deleting PVCs permanently wipes data depending on `reclaimPolicy`.

### 15.4. Pre-Expansion Volume Checklist

1. Which Pod/replica/shard faces disk pressure, and is its HA peer healthy?
2. Which exact PVC is Bound and mounted to the TSDB path?
3. Does the StorageClass set `allowVolumeExpansion: true`?
4. Do the CSI driver, filesystem (`ext4`/`XFS`), and volume tier support online expansion?
5. Do higher byte tiers alter IOPS/throughput quotas?
6. Are `reclaimPolicy`, backups/snapshots, and RPO verified?
7. Could OOM or probe kills interrupt containers mid-resize?
8. Did PVC status capacity update while live Pod `df` stayed unchanged?
9. Is there Helm/CR/StatefulSet drift needing reconciliation?
10. What is the rollback/migration plan if resizing hangs `Pending`?

Kubernetes PVCs can **grow, never shrink** via normal expansion. If a StorageClass forbids expansion, migrate cleanly onto a larger PVC via tested backup/restore and phased cutover.

### 15.5. Never Restart Both HA Peers Simultaneously

~~~text
Prometheus A healthy
Prometheus B needs resize/restart
  -> confirm backup/snapshot readiness
  -> apply change to B via controlled workflow
  -> wait until WAL replay, queries, targets, alerting, and remote_write turn healthy
  -> only then touch A if genuinely required
~~~

In `shards × replicas` setups, identify the exact **peer replicas of the same shard** rather than assuming every Pod holds identical targets. Shard 0 never covers missing targets from a broken Shard 1.

### 15.6. When Root Cause Sits in Node/CSI Rather Than TSDB

A Pod stuck in `ContainerCreating` with mount/attach errors has not even started Prometheus: debug CSI Controller/Node plugins, permissions, zone affinity, and Events. A read-only filesystem or `EIO` belongs to storage owners—tweaking retention or PromQL does nothing. Verify read/write health before letting TSDB replay, and never run filesystem `fsck` repairs on a mounted live writable PVC.

### 15.7. Protect Data Across Version Upgrades and WAL Changes

Prior to major upgrades or downgrades:

- Read Prometheus release notes for TSDB block/WAL format compatibility.
- Verify WAL compression settings and experimental native histogram/OOO flags.
- Canary with a backup and test startup WAL replay on a cloned volume.
- Never downgrade onto newer WAL/chunk formats and delete files just to make it boot.
- Maintain strict storage isolation across peers—zero shared writable directories.
- Maintain a **data-compatible rollback plan**, not solely an image rollback.

## 16. Snapshots, Backups, Corruption, and RPO

### 16.1. Hot-Copying Files Is Not a Sound Backup

Because Prometheus TSDB actively mutates `wal`, `chunks_head`, and ULID blocks, naive `cp`/`rsync` across live directories risks **inconsistent backups** unless backed by crash/application-consistent snapshots.

Prometheus docs recommend **TSDB snapshots**. Releases supporting `--web.enable-admin-api` expose a snapshot API—which carries security risk, so guard access tightly via approved internal channels rather than opening Admin APIs publicly or firing ad-hoc POSTs to dodge disk full.

For CSI/volume snapshots, weigh **crash consistency vs application consistency**, vendor quiesce rules, and RPO before relying on restores.

### 16.2. Stop Assuming "`remote_write` Equals Backup"

Remote write ships WAL samples through shard queues. If receivers return 401/503 or shard queues lag, recent history falls behind. Similarly, Thanos sidecars upload immutable 2h blocks post-cut—recent head/WAL samples are not yet backed by object storage.

Verify directly before modifying local TSDB:

- Do receivers/remote queries return latest timestamps, expected labels/tenants, and valid HA dedup?
- Do remote-write failed/dropped/pending counters show sample loss?
- Which exact time ranges do shipped object-storage blocks cover (beyond counting files)?
- Do Replicas A/B carry identical scopes or distinct shards?
- Can backups actually restore into queryable Prometheus instances (verified via periodic restore drills)?

Never trust green Grafana panels or remote HTTP 2xx alone to claim the local Head is safely backed up.

### 16.3. Where Data Loss Actually Happens

| Event | At-risk data window |
| --- | --- |
| Scrape fails during target outage | Samples **never collected** while target failed |
| Local append fails on `ENOSPC` | Samples dropped unpersisted |
| Deleting WAL / checkpoints | Uncompacted head samples and remote-write replay history lost |
| Deleting corrupt block directory | Every sample inside that block's range wiped |
| Trimming retention + block cleanup | Older history purged per new policy |
| Receiver 401/403 permanent failure | Local TSDB intact yet remote copy missing |
| Head / WAL corruption | Recent tail partially lost or awaiting restore |
| Inconsistent snapshot / restore | Query gaps or TSDB startup failure |

Quantify RPO from query ranges, sample freshness, logs, and backup/remote coverage—never guess from deleted WAL bytes.

### 16.4. Corruption Response: Preserve Originals First

1. Log exact corrupt files/blocks/segments and timestamps.
2. Freeze automated/ad-hoc cleanup scripts immediately.
3. Verify valid backups and owner approvals.
4. Capture consistent snapshots/copies where feasible.
5. Inspect **offline copies** with matching `promtool` versions.
6. Test restores inside a **separate staging instance**, querying both old and fresh ranges.
7. Execute production restores via reviewed canary/rollout/rollback plans.
8. Only if zero backups exist, execute break-glass corruption isolation under approval with documented RPO acceptance.
9. Record exact missing intervals and notify impacted alert/data consumers.
10. Remediate root storage/permissions/IOPS/bug faults post-recovery.

**Never bake `rm -rf /prometheus/wal` into standard runbooks.** Purging corrupt local TSDB files is a severe-risk last resort.

### 16.5. `delete_series`/`clean_tombstones` Are Not Emergency `ENOSPC` Fixes

Admin API `delete_series` (logical tombstones) and `clean_tombstones` (compaction rewrites) generate heavy I/O and temporary disk spikes rather than freeing immediate bytes on full volumes. Keep Admin API disabled by default; run authorized deletions outside `ENOSPC` crises with backups, scoped matchers, headroom forecasts, and owner approval.

## 17. Differences Across HA, Sharding, Agent Mode, and Remote Storage

### 17.1. Server Local TSDB, Agent WAL, and Long-Term Storage Are Distinct Problems

| Architecture | Local storage contents | Recovery profile | Avoid |
| --- | --- | --- | --- |
| Prometheus server | Head/WAL/`chunks_head`/blocks, query/rules | Block scan + WAL replay, compaction/retention | Using Agent flags/deletes on server TSDB |
| Prometheus Agent Mode | WAL/buffer for `remote_write`, no full local query/rules | Agent WAL retention and queue replay | Trying server `storage.tsdb.retention.*` on Agent |
| Prometheus HA A/B | Two independent local TSDBs | Peer serves queries while sibling recovers | Sharing one writable TSDB folder |
| Sharded + HA Prometheus | Disjoint target slices per shard, replicated | Track both shard and replica on failovers | Assuming Shard 0 holds Shard 1 targets |
| Thanos sidecar + object store | Local TSDB + uploaded blocks | Object store lags head until block cut | Assuming fresh WAL samples exist in S3/GCS |
| Remote write to Mimir/other | WAL sender + remote ingest backend | Retry/drop rules governed by HTTP/backend | Assuming 2xx equals complete backup |
| Self-hosted remote receiver | Separate ingestion/storage engine | Follow that backend's runbook | Running local Prometheus TSDB tools against receiver files |

### 17.2. Agent Mode Has Dedicated Flags

Agent builds use options like `--storage.agent.path` and `--storage.agent.retention.min-time`/`max-time` rather than server `--storage.tsdb.retention.time`. Because Agents omit local PromQL/rule engines, external systems handle monitoring and alerting. Read matching version docs and budget Agent WAL disk headroom separately.

### 17.3. HA Does Not Shield Against Shared Faults

Two HA peers scraping identical high-cardinality exporters can **both fill disks** hours apart. Sharing a StorageClass, node, AZ, or CSI quota fails to isolate failure domains. Even while one surviving peer keeps Grafana charts populated via dedup, redundancy is gone.

Monitor individually per:

- `cluster, shard, replica, instance` for every Pod.
- PVC name, namespace, PV, and StorageClass.
- Head series/churn and WAL/compaction health.
- Remote-write queues and destinations.
- Post-dedup Grafana sample freshness.

### 17.4. Consistency Risks When Sidecars Ship Blocks

While Thanos sidecars upload blocks from local Prometheus, wiping or swapping local directories mid-ship creates overlapping blocks or query gaps downstream. Coordinate local TSDB lifecycle, shippers, object-store compactors, and bucket stores cleanly, verifying **both local and remote** retention, overlaps, and external labels on restores.

### 17.5. Do Not Mistake Sharded Partial Responses for Healthy Clusters

If Shard 1 stalls in WAL replay while Shard 0 stays green, dashboards look populated yet silently drop Shard 1's targets. Query frontends may serve partial responses or missing label dimensions. Close sharded incidents only once expected inventories and canaries confirm fresh timestamps across **every shard**.

## 18. Quick Diagnostic and Triage Matrix

| Symptom | Likely root cause | Decisive check | Safe initial action |
| --- | --- | --- | --- |
| `df` 100%, `du` ~equal | TSDB blocks/WAL/head filled volume | `du` breakdown, TSDB stats, retention | Expand volume / protect data |
| `df` 100%, `du` much lower | Deleted-open files, snapshots, reserved blocks | Careful `lsof`, FS/vendor stats | Identify owner before touching |
| `df -h` free, `df -i` 100% | Inode exhaustion | FS inode stats, tiny file trees | Approved non-TSDB file cleanup |
| Compaction fails `ENOSPC` | Temp destination block exceeds headroom | Compaction logs, disk trend | Restore buffer; never wipe WAL |
| Compaction fails `EIO` | Storage backend I/O fault | CSI/kernel/vendor errors | Storage owner fixes volume |
| Compaction slow, `failures=0` | Progressing slowly; I/O or CPU bound | Duration, I/O bandwidth, CPU | Reduce contention / tune resources |
| Slow compaction aligns with Grafana surges | Query vs compaction contention | Query duration vs I/O trends | Optimize/cap expensive queries |
| Head series explodes post-deploy | Unbounded label cardinality | `created/s`, label values | Patch instrumentation / canary rollback |
| Head flat yet `created/s` high | Continuous series churn | Created vs removed rates, app labels | Fix dynamic labels |
| WAL size surges | Ingest burst/churn, delayed checkpoints | WAL segments, checkpoint errors | Fix source, I/O, headroom |
| WAL corruptions climb | WAL/checkpoint corruption | Segment/checksum logs, snapshot | Preserve evidence / restore plan |
| Data path read-only | Filesystem remounted `EROFS` | `findmnt`, kernel/CSI logs | Fix storage, not retention |
| Pod Pending / ContainerCreating | PVC attach/mount/resize | Events, VolumeAttachment, CSI | Fix K8s/storage layer |
| Pod Running yet Unready mid-replay | Replay still running | WAL segment logs, progress | Monitor; tune `startupProbe` |
| CrashLoop matches probe period | Liveness kills before replay finishes | Pod Events, probe timeline | Calibrate `startupProbe` |
| `OOMKilled` during replay | Head series/RAM exceeds limit | LastState, RSS, cgroup | Scale RAM / cut cardinality |
| WAL segment stuck with checksum error | Storage corruption | Exact error/segment | Snapshot/restore; never wipe hastily |
| Pod Ready yet Targets DOWN | Post-boot scrape error | Targets `lastError` | Fix auth/path/network |
| Pod Ready yet Grafana stale | Query/remote/cache/rules lagging | Sample timestamps, canary | Trace end-to-end pipeline |
| Lowered retention, disk stays full | Blocks not expired yet / delayed cleanup | Block ranges, version lifecycle | Monitor; never delete blindly |
| Bloated block count despite time limit | Delayed/failing compactions | Logs, block ranges, failure counters | Repair compaction bottleneck |
| Host I/O busy, PVC space idle | IOPS/throughput cap or noisy neighbor | Device/CSI metrics | Upgrade storage tier / isolate load |
| One HA replica disk full | Replica-specific storage/load | Per-PVC/instance metrics | Protect healthy peer; fix one-by-one |
| Both HA peers disk full | Shared cardinality, sizing, StorageClass limit | Diff both peers, recent releases | Broad incident; avoid simultaneous changes |
| Remote-write backlog post-boot | Replay catch-up + receiver bottleneck | Queue lag/failed/retried | Restore receiver; never delete WAL |
| Admin `delete_series` frees zero bytes | Logical tombstones awaiting compaction | Block/tombstone state, compaction | Plan cleanup once headroom exists |
| Local TSDB mounted on NFS/EFS | Unsupported filesystem | Mount type, vendor config | Migrate to supported block storage |
| `retention.size = 100% PVC` | Zero compaction/WAL headroom | Loaded config vs peak usage | Lower cap / resize PVC |

**Never diagnose from a single metric.** Slow boots can combine churn and I/O throttling; 100%-full disks can come from sibling non-TSDB backups. Start from exact mountpoints and error strings, then map onto Head/WAL/block/compaction mechanics.

## 19. Controlled Troubleshooting Labs

**Never intentionally fill production PVCs, delete live WAL/`chunks_head`/blocks, corrupt blocks, or throttle production I/O.** Labs require synthetic data, dedicated test namespaces/volumes, hard quotas, owners, and cleanup plans. Perform fault injection solely on snapshotted test VMs/containers.

### Lab A — Separate `df`, `du`, Bytes, and Inodes

1. Provision a small quota-capped ephemeral test filesystem/PVC.
2. Run `df -hT`, `df -i`, and `du -shx` on the test mountpoint.
3. Write small synthetic test files **safely under quota** and observe deltas (never fill host disks).
4. Demonstrate why `df` and `du` diverge (e.g., an unlinked-but-open test file cleanly closed afterward).
5. Compare against `node_exporter`/kubelet volume metrics where available.
6. Compare requested vs usable PVC space.
7. Never touch live TSDB files for tests.
8. Clean test artifacts and confirm baseline restoration.

**Pass criterion:** pinpoint exact mountpoints and explain both byte exhaustion and inode exhaustion.

### Lab B — Calculate a Retention/Disk Budget

1. Model 180,000 samples/s over 10 days at 1.5 bytes/sample compression.
2. Compute ~217.3 GiB compressed sample payload.
3. Layer in head/WAL peaks, indexes, compaction temporary peak, and emergency buffer.
4. Allocate a 500 GiB PVC safely leaving headroom.
5. Re-calculate disk and effective retention under a +50% ingestion surge.
6. Cross-check against the 80–85% size-retention guideline.
7. Draft free-byte and time-to-full alerts.
8. Verify actual retained hours/days post-retention.

**Pass criterion:** separate raw sample payload formulas from total PVC sizing including compaction peaks.

### Lab C — Observe Churn Driven by Unbounded Labels

1. Start from bounded test counter `demo_requests_total{route="/orders/{id}",status_class="2xx"}`.
2. Record baseline `head_series`, `series_created/s`, WAL bytes, and Pod RSS.
3. In lab, push a bounded test batch injecting unique `request_id` labels cleanly capped in volume.
4. Compare active series, churn rate, WAL growth, and CPU without creating millions of series.
5. Restore bounded labels and confirm new series creation stops tracking requests.
6. Observe legacy series linger until retention rather than dropping immediately.
7. Write a churn-regression alert calibrated to baseline.
8. Clean test metrics/namespaces per policy.

**Pass criterion:** trace disk/memory growth to instrumentation without attempting WAL deletion.

### Lab D — Observe Live Compaction

1. Run a lab Prometheus generating enough blocks to trigger compaction.
2. Watch `prometheus_tsdb_compaction_populating_block` and compaction duration histograms.
3. Measure `Avail` bytes before, during, and after compacted block creation.
4. Observe source and destination blocks coexisting briefly on disk.
5. Watch CPU, IOPS, and query p95 during compaction.
6. If throttling test IOPS, keep strictly inside isolated VMs with rollback.
7. Never disable compaction in production; halt tests early if free buffer nears exhaustion.
8. Run offline `promtool tsdb list`/`analyze` against a snapshot copy.

**Pass criterion:** separate slow healthy compaction from failures and document temporary space spikes.

### Lab E — Restart and WAL Replay on a Volume Clone

1. Create an **isolated clone/snapshot** completely separate from live TSDB.
2. Confirm sufficient free space and run a matching Prometheus test version.
3. Timestamp `Starting TSDB` through `WAL replay completed` and `Server is ready`.
4. Watch `WAL segment loaded` progress, elapsed duration, and RSS.
5. Test an intentionally short `startupProbe` **strictly on the lab Pod** to observe probe-induced restarts.
6. Tune `startupProbe` to measured p95 + margin while keeping tight post-boot liveness checks.
7. Query historical and fresh samples confirming zero data loss across test windows.
8. Tear down clones/fixtures cleanly afterward.

**Pass criterion:** differentiate slow WAL replay, probe kills, and storage corruption without wiping WAL.

### Lab F — PVC Expansion in a Test Cluster

1. Provision a test PVC on a StorageClass with `allowVolumeExpansion: true`.
2. Record requested/status capacity and Pod `df -hT` beforehand.
3. Expand the PVC request inside the **test namespace** per CSI procedure.
4. Monitor PVC Events, CSI status, and filesystem resize progress.
5. Verify both PVC status and Pod-internal `df` reflect added capacity.
6. Verify whether IOPS/throughput stayed unchanged despite added GiB.
7. Separately test a non-expandable StorageClass safely in lab.
8. Clean up test PVCs after ownership checks.

**Pass criterion:** never mistake updated YAML requests for live expanded filesystem bytes inside Pods.

### Lab G — Time vs Size Retention Behavior

1. Use a lab Prometheus holding multiple persisted blocks on a verified config version.
2. Test distinct time-retention and size-retention bounds.
3. Inspect block time spans with `promtool tsdb list` on snapshots.
4. Confirm time retention keeps blocks until wholly expired.
5. Observe background cleanup cadences rather than expecting instant deletion post-reload.
6. Compare WAL/`chunks_head` usage as persisted blocks drop away.
7. Confirm queries spanning evicted ranges cleanly return No data without erroring.
8. Retain test backups to compare RPO.

**Pass criterion:** explain why trimming retention cannot rescue `ENOSPC` instantly and why raising retention never resurrects deleted data.

### Lab H — HA Peer Failure and Remote Query Continuity

1. Run two test Prometheus instances A/B with separate PVCs scraping one lab exporter.
2. Monitor disk, WAL, compaction, and head series per peer.
3. Gracefully take A offline in lab while leaving B wholly intact.
4. Confirm remote backend queries deduplicate cleanly across timestamps.
5. Confirm external monitors catch A down even while Grafana stays populated via B.
6. Restore A and track WAL replay, scrapes, rules, and remote-write catch-up.
7. Never touch B before A recovers completely.
8. Audit failover windows for RPO.

**Pass criterion:** separate query continuity from redundancy health; enforce isolated writable TSDBs.

### Lab I — Snapshot and Restore with Query Assertions

1. Seed synthetic known series and timestamps inside lab TSDB.
2. Take a version-supported backup/snapshot (never expose public Admin APIs).
3. Restore onto a **separate test Pod/VM**, never overwriting active paths.
4. Query old, mid-range, and recent timestamps proving full coverage.
5. Verify index/chunk consistency, TSDB startup, and WAL replay.
6. Measure real RPO: did snapshots include head/WAL or persisted blocks only?
7. Reconcile remote backend coverage where configured.
8. Report FAIL/INCONCLUSIVE on any missing data rather than assuming valid backups.
9. Clean test artifacts per security policy.

**Pass criterion:** validate backups via restored queries rather than trusting snapshot file existence.

### 19.1. Lab Report Template

~~~text
Lab ID:
Cluster / namespace / owner:
Prometheus build/mode / storage type:
PVC/StorageClass / mountpoint:
Workload samples/s and series count:
Baseline WAL/head/blocks sizes:
Compaction duration/failures:
Filesystem bytes/inodes:
Startup/replay timeline:
Query sample timestamps / alerting state:
Injected condition and safety bound:
Action taken / rollback:
Data loss or RPO evidence:
Outcome: PASS / FAIL / INCONCLUSIVE
Cleanup and artifacts (redacted):
~~~

**INCONCLUSIVE is never PASS.** If missing IOPS metrics, backups, or CSI telemetry, document test bounds rather than touching production to rescue a lab.

## 20. Self-Assessment Questions and Answers

### Question 1 — Why Can Disk Usage Exceed `retention.size`?

Prometheus configures 400 GiB `retention.size` on a 500 GiB PVC. Can disk usage still hit near 100%?

**Answer:** Yes. WAL, memory-mapped head chunks, temporary destination compaction blocks, filesystem overhead, and non-TSDB files can surge. Size retention deletes persisted blocks asynchronously rather than capping every byte in the volume.

### Question 2 — Deleting WAL on Disk Full?

`/prometheus/wal` holds 30 GiB. Should you immediately delete it to free emergency space?

**Answer:** No. WAL stores recent uncompacted head data needed for crash recovery and remote-write replay; deleting it drops samples and corrupts RPO/startup recovery.

### Question 3 — Is `chunks_head` a Disposable Cache?

`chunks_head` consumes several GiB. Can you delete it so Prometheus rebuilds cleanly with zero loss?

**Answer:** Never treat it as disposable cache. Those are live memory-mapped head chunks governed by TSDB lifecycle—deleting them on a live DB loses recent data.

### Question 4 — Does Time Retention Delete Individual Samples?

Retention is 7 days, and a 24h block's newest sample is 6 days 23 hours old. Does Prometheus delete the older half of that block?

**Answer:** No partial block trimming happens. Time-based deletion waits until the **entire** block ages past 7 days, freeing disk in discrete steps.

### Question 5 — Coexisting Source and Destination Blocks

Compaction merges 30 GiB of source blocks into a 26 GiB destination block. Does it need free space beyond those 30 GiB?

**Answer:** Yes. During destination block writes, source and target coexist—peaking around ~56 GiB for those blocks alone before accounting for WAL/head/filesystem overhead.

### Question 6 — WAL Segment Size

Roughly how large are WAL segments described in Prometheus storage documentation?

**Answer:** Roughly 128 MiB per segment in baseline docs (exact segment counts and formats vary by version/features).

### Question 7 — Default Retention

With neither time nor size retention set on standard Prometheus server versions, what is default time retention?

**Answer:** Typically 15 days when neither is configured per docs. Always inspect live effective settings when custom flags or builds apply.

### Question 8 — Does Size Retention Evict WAL to Stay Under Cap?

When total bytes pass `retention.size`, does Prometheus delete WAL/checkpoint files immediately?

**Answer:** No. WAL and head chunks count toward total size, yet size retention frees space strictly by removing oldest persisted blocks.

### Question 9 — Sizing Retention to 100% of PVC?

With steady traffic, should you set `retention.size` equal to total PVC capacity?

**Answer:** No. Reserve buffer for WAL/head and compaction temporary peaks. Docs suggest starting at roughly 80–85% of disk size max—and more headroom under high churn.

### Question 10 — Sample Compression Math

At 180,000 samples/s over 10 days with 1.5 bytes/sample, roughly how large is compressed sample payload?

**Answer:** `180,000 × 864,000 × 1.5 = 233,280,000,000 bytes ≈ 217.3 GiB`—excluding indexes, WAL/head/temp compaction, and safety buffers.

### Question 11 — Volume Capacity Does Not Equal IOPS

PVC grew 200 GiB → 500 GiB, yet compaction stays slow. Why?

**Answer:** Bottlenecks likely sit in IOPS/throughput, CPU, memory/cardinality, or storage latency; expanding GiB does not always upgrade storage performance tiers.

### Question 12 — `df` vs `du` Mismatch

`df` reports 100% while `du` totals only 70%. Is Prometheus reporting corrupted stats?

**Answer:** Not necessarily. Deleted-but-open file handles, reserved filesystem blocks, snapshots, mount crossings, or thin provisioning explain the gap; inspect mountpoints and open FDs.

### Question 13 — Inode Exhaustion

`df -h` shows 50 GiB free while `df -i` shows 100% inodes used. Can Prometheus still hit `ENOSPC`?

**Answer:** Yes. Filesystems cannot allocate new files once inodes run out despite free bytes; inspect file-count trees and filesystem settings.

### Question 14 — Read-Only Filesystem

Prometheus logs `read-only file system` instead of `ENOSPC`. Should you lower retention first?

**Answer:** No. Investigate filesystem remounts, kernel/CSI/device I/O errors, and permissions at the storage layer.

### Question 15 — Rising Compaction Counter

`prometheus_tsdb_compactions_total` keeps climbing. Does that prove every compaction succeeded?

**Answer:** Not alone; check `compactions_failed_total`, logs, and block progression.

### Question 16 — Compaction Duration p95

Only two compactions ran in 6 hours. Is p95 reliable as a sole performance SLO?

**Answer:** Very noisy on tiny counts. Read individual durations in logs alongside block sizes, I/O, and longer-window baselines.

### Question 17 — Slow Compaction Without Errors

Compaction runs long while destination block bytes climb and disk I/O ticks steadily. Is Prometheus hung?

**Answer:** No. It is slow yet progressing—monitor resource bottlenecks and headroom before restarting mid-run.

### Question 18 — Do Tombstones Reclaim Disk Instantly?

After running Admin `delete_series`, do disk bytes shrink immediately?

**Answer:** No. That only writes logical tombstones; disk space reclaims only after subsequent compaction/rewrite runs (costing I/O and temp space).

### Question 19 — NFS/EFS for Local TSDB

Can two Prometheus replicas mount a shared writable NFS/EFS export for local TSDB?

**Answer:** No. Prometheus docs explicitly warn against NFS/EFS due to corruption risk; each replica needs dedicated local/block storage.

### Question 20 — Spotting Churn Quickly

`head_series` climbs slowly while `head_series_created_total` rate spikes high. Which problem is active?

**Answer:** High churn: fresh series mint and get cleaned out rapidly, burning heavy WAL, index, and CPU overhead even while active head count plateaus.

### Question 21 — Attaching `trace_id` Labels

An app tags `trace_id` onto metrics to tie traces and metrics together. Is this safe for TSDB?

**Answer:** Usually unsafe. Every trace spawns a brand-new unbounded label value exploding TSDB cardinality; use logs, traces, or exemplars per design rather than raw series labels.

### Question 22 — Does Write Relabeling Shrink Local TSDB?

Adding `write_relabel_configs` drops a high-cardinality metric over `remote_write`. Does it drop those series from local TSDB?

**Answer:** No. Write relabeling filters outbound remote traffic only; shrinking local TSDB demands upstream instrumentation fixes or `metric_relabel_configs`.

### Question 23 — Slow Boot During WAL Replay

Logs print advancing `WAL segment loaded segment=N maxSegment=M` past minute 3. Should you kill the Pod immediately?

**Answer:** Not purely based on minutes elapsed. That shows progressing replay; evaluate against baselines, CPU/I/O, probe budgets, and error logs.

### Question 24 — `prometheus_tsdb_data_replay_duration_seconds` Timing

Does `prometheus_tsdb_data_replay_duration_seconds` report live progress before Prometheus exposes `/metrics`?

**Answer:** No. It records final boot replay time once `/metrics` starts serving; watch container logs and external probes during startup.

### Question 25 — Liveness vs `startupProbe`

Liveness kills Prometheus at 60s when healthy WAL replay takes 7 minutes. What fixes this?

**Answer:** Add a `startupProbe` sized to measured replay time plus safety margin so liveness stays paused until startup completes—keeping finite bounds to catch real hangs.

### Question 26 — Pod Pending on PVC

Pod sits in `ContainerCreating` awaiting volume attach. Should you troubleshoot WAL replay first?

**Answer:** No. Prometheus has not booted yet; troubleshoot Kubernetes Events, CSI, StorageClass, and PV attachment first.

### Question 27 — `OOMKilled` Mid-Replay

Prometheus gets `OOMKilled` while replaying WAL. Does shortening disk retention fix it?

**Answer:** No. Check memory limits, head series, Go heap, CPU, and I/O; fix cardinality and scale RAM, since retention affects only older persisted blocks.

### Question 28 — Corrupted WAL

Logs show checksum corruption in WAL. May you wipe `wal/` right away for a quick restart?

**Answer:** No. Preserve logs/evidence, check backups and RPO, test repair/restores on offline copies, and isolate corrupt files strictly as an approved last resort.

### Question 29 — PVC Requested vs Live Filesystem

PVC spec and status show `500Gi` while Pod `df` still reads `200Gi`. Is Prometheus caching stale sizes?

**Answer:** No. Online filesystem resize hasn't finished yet or the CSI driver needs a controlled Pod restart; check PVC Events and driver docs.

### Question 30 — Editing `volumeClaimTemplate`

Does updating `Prometheus.spec.storage.volumeClaimTemplate` automatically expand every existing PVC?

**Answer:** No. Existing PVCs require dedicated PVC/CSI resize workflows respecting StatefulSet immutability and Operator behavior.

### Question 31 — Healthy HA Peer Masking Disk Full

HA Grafana stays populated via Prometheus B while Prometheus A sits disk-full. Is the monitoring cluster healthy?

**Answer:** No. Redundancy is lost; alert per-PVC and per-instance so A is repaired before B fails.

### Question 32 — Agent Mode Storage

A Prometheus Agent fills its WAL disk. Should you apply server `--storage.tsdb.retention.size` and compaction runbooks?

**Answer:** No. Agent Mode uses distinct WAL buffering and retention options (`--storage.agent.*` per version) without server TSDB blocks/rules/queries.

### Question 33 — Is Remote Write a Verified Backup?

`remote_write` returns HTTP 2xx yet latest timestamps weren't verified. Safe to wipe local WAL?

**Answer:** No. HTTP 2xx never proves all samples/ranges landed cleanly and queryably downstream, and WAL remains vital for head recovery and replay.

### Question 34 — Deleting Blocks by Age or ULID

Can you manually delete old ULID block folders based on directory mtime?

**Answer:** No. Check `meta.json`, whole-block retention, backups, and TSDB lifecycle ownership—never `rm` TSDB directories manually by filesystem age.

### Question 35 — Running `promtool analyze` on a Saturated Live PVC

Should you run `promtool tsdb analyze` straight against a heavily I/O-throttled live PVC?

**Answer:** Not by default. Run offline against snapshots/clones to avoid hammering saturated live disks further.

### Question 36 — Is `predict_linear` Certain?

`predict_linear(free_bytes[6h], 4h) < 0` fires right after a compaction cycle. Will disk definitely run full in 4 hours?

**Answer:** No. Compaction/deletion sawtooths skew linear regressions; combine with absolute headroom, trends, and live inspection.

### Question 37 — Retention Flags vs YAML

Newer Prometheus releases support `storage.tsdb.retention.size` in YAML while legacy docs cite CLI flags. Apply both blindly?

**Answer:** No. Check binary version, release changelogs, effective config precedence, and Operator/Helm schemas.

### Question 38 — Remote Receiver Healthy While Local Disk Full

Remote backend holds queryable data while local disk stays full. Automatically wipe local TSDB?

**Answer:** No. Local TSDB drives live scrapes, rules, local queries, and buffers while remote coverage may lag; follow proper sizing, backups, and RPO audits.

### Question 39 — Is an Untested Snapshot Verified?

A CSI snapshot succeeded without ever running a restore drill. Does that count as verified RPO?

**Answer:** No. Restore into an isolated environment and query expected timestamp spans to prove consistency and RPO.

### Question 40 — When to Close an Incident

Pod turns Ready, `up=1`, and 25 GiB stays free on a 500 GiB PVC. Ready to close the disk-full ticket?

**Answer:** Not yet. 25 GiB (5%) likely starves compaction peaks; verify WAL/head peaks, clean compaction completion, retention progress, queries/alerts/remote delivery, and documented RPO gaps.

## 21. Production Checklist and Incident Closure Criteria

### Correct Data Source and Version

- [ ] Identified Prometheus server vs Agent Mode, binary version/build, and configuration origin.
- [ ] Identified cluster, namespace, Prometheus CR, Pod, replica, shard, and `--storage.tsdb.path`.
- [ ] Recorded incident start time, latest deploys/workload changes, severity, and impacted SLOs.
- [ ] Reconciled Helm values, rendered manifests, live Prometheus CR, and Pod flags/config.
- [ ] Checked version support, precedence, and reload behavior before changing TSDB retention flags/YAML.
- [ ] Separated storage behavior across remote-write senders, Agent WALs, and local server TSDBs.

### Disk, Inodes, and Filesystems

- [ ] Ran `df -hT` strictly against `storage.tsdb.path`, not node rootfs.
- [ ] Ran `df -i` to rule out inode exhaustion.
- [ ] Confirmed mount source, `fstype`, and POSIX-supported local TSDB storage.
- [ ] Reconciled PVC requested size, status capacity, and Pod-internal usable `df`.
- [ ] Accounted for `du` vs `df` gaps (deleted-open FDs, snapshots, reserved blocks).
- [ ] Classified space across WAL, checkpoints, `chunks_head`, persisted blocks, and non-TSDB files.
- [ ] Avoided hammering saturated disks with repeated `du`/`find` sweeps.
- [ ] Checked node/CSI metrics for throughput, IOPS, `iowait`, tail latency, and quota throttling.
- [ ] Planned removal of non-TSDB logs/tmp/backups **strictly after owner verification**, leaving TSDB intact.
- [ ] Kept `retention.size` comfortably below 100% of PVC capacity.

### TSDB, Compaction, and Retention

- [ ] Treated head, WAL, and mmap chunks as critical durable data—never disposable cache.
- [ ] Accounted for compaction's temporary source + destination coexistence overhead.
- [ ] Budgeted WAL/`chunks_head`/compaction peaks plus emergency free-space buffer.
- [ ] Monitored `compactions_failed_total`, duration histograms, and `populating_block`.
- [ ] Separated slow-but-progressing compaction from stuck/failing runs.
- [ ] Remembered time retention deletes blocks solely once wholly expired.
- [ ] Remembered size retention evicts persisted blocks—never directly trimming WAL/`chunks_head`.
- [ ] Avoided expecting retention changes to free gigabytes within seconds.
- [ ] Accounted for discrete step-drops in disk usage per whole-block deletion.
- [ ] Used offline snapshots/copies before running corruption/tombstone tools.
- [ ] Refrained from enabling Admin API/`delete_series`/`clean_tombstones` as routine `ENOSPC` fixes.
- [ ] Never disabled compaction long-term merely to cut CPU without factoring in uncompacted growth.

### Cardinality, Ingestion, and Resources

- [ ] Tracked baseline `head_series`, `series_created_total`, and appended samples/sec.
- [ ] Audited post-deploy dynamic labels (`request_id`, `user_id`, `trace_id`, raw URLs).
- [ ] Audited metric types, classic/native histogram sizes, and bloated exporters.
- [ ] Distinguished high standing cardinality from steady-head continuous churn.
- [ ] Enforced scoped relabeling/target selection without stripping critical SLO metrics.
- [ ] Avoided relying on `write_relabel_configs` to lower local TSDB memory/disk footprints.
- [ ] Monitored query/rule p95, disk contention, and CPU throttling together.
- [ ] Aligned scrape cadence and target counts with SLA and retention budgets.
- [ ] Checked per-shard saturation rather than hiding overloaded shards behind cluster averages.

### Startup/Replay, Probes, and HA

- [ ] Captured full boot timeline across block scan, mmap head, checkpoint, WAL segments, and Ready.
- [ ] Verified whether WAL replay advances steadily or hangs on errors.
- [ ] Separated `OOMKilled`, liveness probe kills, unready replay, Pending PVCs, and exit errors.
- [ ] Tuned `startupProbe` to measured replay upper bounds without making timeouts infinite.
- [ ] Targeted liveness/readiness probes cleanly so boots aren't killed prematurely.
- [ ] Avoided restarting entire HA pairs or sibling shard replicas together.
- [ ] Enforced separate local TSDB storage per HA replica—zero shared writable directories.
- [ ] Maintained external monitoring active even while Prometheus boots.
- [ ] Never wiped WAL/`chunks_head` to speed up restarts.
- [ ] Verified targets, queries, rules, and `remote_write` post-Ready instead of checking liveness alone.

### Backups, Security, and Recovery

- [ ] Used snapshot/backup practices compatible with active TSDB writes.
- [ ] Verified backups via isolated test restores and queries rather than trusting file existence.
- [ ] Confirmed exact time coverage and RPO across backups and remote stores.
- [ ] Never equated remote HTTP 2xx with verified complete queryable history downstream.
- [ ] Investigated corrupt WAL/blocks from logs/metadata rather than deleting blindly.
- [ ] Required explicit approvals, logged missing intervals, and clear ownership for any last-resort deletion.
- [ ] Never exposed Admin APIs or raw TSDB directories publicly for quick fixes.
- [ ] Redacted credentials/PII from incident artifacts following security retention rules.
- [ ] Maintained clear rollbacks for Helm/Operator edits, PVC migrations, and version changes.

### Alerting, Dashboards, and Acceptance

- [ ] Configured independent free-bytes/% and inode headroom alerts.
- [ ] Added compaction failure, WAL corruption, head-series churn, and Pod restart alerts.
- [ ] Included no-data inventory guards if Prometheus stops exporting metrics.
- [ ] Used `predict_linear` as an advisory trend alongside hard thresholds.
- [ ] Added per-PVC, per-Pod, and per-shard Grafana panels alongside HA-deduped overviews.
- [ ] Verified fresh scrapes and current sample timestamps on business metrics.
- [ ] Verified recording and alerting rule groups loaded and evaluate cleanly.
- [ ] Verified remote-write lag/error queues cleared post-replay.
- [ ] Confirmed disk maintains peak headroom across at least one representative compaction cycle.
- [ ] Confirmed zero new `ENOSPC`/`EIO`/`EROFS`/permission errors.
- [ ] Quantified data gaps and RPO honestly rather than claiming zero-loss unverified.
- [ ] Confirmed on-call, Storage, and Platform owners signed off on root cause, change, rollback, and follow-ups.

**Summary:** "Disk full," "slow compaction," and "slow restarts" all hit the storage layer yet require pinpointing exact root faults. **Never delete WAL, `chunks_head`, or ULID blocks just to silence a disk alert.** Separate bytes from inodes, check TSDB head/cardinality, measure compaction I/O and temporary peak headroom, trace WAL replay progress, audit PVC/CSI behavior, and size retention with real buffers. Close an incident only once **Prometheus ingestion, queries, alerting, and remote write** recover with verified data, stable storage, and quantified RPO.

## 22. References

- [Prometheus — Storage: WAL, blocks, compaction, retention, snapshots, and corruption recovery](https://prometheus.io/docs/prometheus/latest/storage/)
- [Prometheus — Configuration: `storage.tsdb.retention` and release-dependent reloadable fields](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus — CLI flags, `storage.tsdb` and `storage.agent`](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/)
- [Prometheus — `promtool tsdb list/analyze` and debug utilities](https://prometheus.io/docs/prometheus/latest/command-line/promtool/)
- [Prometheus — HTTP API: `status/config`, `tsdb` status, and Admin API](https://prometheus.io/docs/prometheus/latest/querying/api/)
- [Prometheus — Query functions: `rate`, `increase`, `predict_linear`, `histogram_quantile`](https://prometheus.io/docs/prometheus/latest/querying/functions/)
- [Prometheus — Remote write tuning: WAL, queue buffering, and replay constraints](https://prometheus.io/docs/practices/remote_write/)
- [Prometheus — Prometheus Mixin alerts: TSDB compactions, reloads, and storage](https://github.com/prometheus/prometheus/blob/main/documentation/prometheus-mixin/alerts.libsonnet)
- [Prometheus source — TSDB compactor metrics](https://github.com/prometheus/prometheus/blob/main/tsdb/compact.go)
- [Prometheus source — TSDB manager, retention, and compaction failure counters](https://github.com/prometheus/prometheus/blob/main/tsdb/db.go)
- [Prometheus source — TSDB head/WAL replay metrics and behavior](https://github.com/prometheus/prometheus/blob/main/tsdb/head.go)
- [Prometheus Operator — API Reference: Prometheus storage `volumeClaimTemplate`](https://prometheus-operator.dev/docs/api-reference/api/)
- [Prometheus Operator — Troubleshooting: Operator reconciliation and generated config](https://prometheus-operator.dev/docs/platform/troubleshooting/)
- [Kubernetes — Persistent Volumes, CSI expansion, and filesystem resize](https://kubernetes.io/docs/concepts/storage/persistent-volumes/)
- [Kubernetes — StorageClasses, `allowVolumeExpansion`, and reclaim policies](https://kubernetes.io/docs/concepts/storage/storage-classes/)
- [Kubernetes — Pod probes: startup/liveness/readiness semantics](https://kubernetes.io/docs/concepts/workloads/pods/probes/)
- [Kubernetes — Configure liveness, readiness and startup probes](https://kubernetes.io/docs/tasks/configure-pod-container/configure-liveness-readiness-startup-probes/)
- [Kubernetes — Resource management for Pods/containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/)
- [Grafana Labs — Prometheus monitoring and alerting integrations](https://grafana.com/docs/grafana/latest/datasources/prometheus/)
