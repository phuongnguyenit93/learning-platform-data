# Local Disk Limits, Shared Filesystems, and Running Multiple Processes

## Lesson Objectives

Prometheus includes a **local TSDB** (time series database) optimized for continuous metric writes and PromQL queries. This design delivers strong efficiency yet is not a distributed database allowing multiple writers to mutate the same directory concurrently. When deploying on VMs, Docker, or Kubernetes, three decisions are commonly misunderstood:

1. **Disk capacity:** does setting 200 GiB retention guarantee a 200 GiB disk never fills up?
2. **Filesystems:** can you use NFS, EFS, an RWX PVC, or a network folder so multiple machines see the same data?
3. **Processes:** can two Prometheus instances share `--storage.tsdb.path` simultaneously for HA or faster queries?

The short answers are: **retention does not guarantee a hard cap on total disk usage**, **NFS/EFS is not supported by Prometheus for local TSDB**, and **each TSDB directory allows only one Prometheus writer process**. For HA, run two independent TSDBs; for longer retention or unified querying, evaluate dedicated remote storage/query components rather than opening the same TSDB folder twice.

This lesson belongs to the **TSDB** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module, covering Prometheus operations from scraping, discovery, relabeling, PromQL, and recording/alerting rules to TSDB, Grafana, and performance/cardinality troubleshooting. The goal is not merely memorizing "don't use NFS", but **understanding how corruption happens**, **sizing disks**, **picking valid PVCs**, **avoiding dual writers**, **practicing verified backups/restores**, and **monitoring early disk exhaustion signals**.

After this lesson, you will be able to:

- Trace a sample's lifecycle across **Head, WAL, mmap chunks, persistent blocks, and compaction**.
- Distinguish `retention.time` from `retention.size`, the **whichever triggers first** rule, and why block cleanup doesn't immediately shrink the WAL.
- Estimate capacity via **samples/s × retention duration × bytes/sample** plus budgets for index/metadata/WAL/Head/compaction.
- Explain why **local POSIX filesystems** are recommended, why NFS/EFS falls outside support, and the difference between a network *block device* and a network *filesystem*.
- Understand why **lockfiles are not an HA solution** and why `--storage.tsdb.no-lockfile` must never be used to allow dual writers.
- Design HA Prometheus on VMs/Docker/Kubernetes: **one data directory/PVC per replica**, scraping the same targets without sharing writable state.
- Evaluate `ReadWriteOnce` (RWO) vs. `ReadWriteOncePod` (RWOP) without confusing mount access modes with file-level safety guarantees.
- Use snapshots, backups, and restore drills; never `rm -rf` WAL or blocks under disk pressure without assessing consequences.
- Build dashboards and alerts monitoring free space, inodes, TSDB growth, compaction duration, and ingestion.

> **Version note:** Prometheus has evolved how retention is declared across releases. Current docs feature `storage.tsdb.retention` in `prometheus.yml`, while older versions relied primarily on `--storage.tsdb.retention.*` CLI flags. Always check `prometheus --version` and `prometheus --help` for your real binary. Paths and metric names in examples must be adapted to your environment and do not represent commands run in production.

## 1. What Can and Cannot Local TSDB Do?

### 1.1. Strengths of Single-Node TSDB

A Prometheus process collects metrics and writes to **its own** TSDB:

```mermaid
flowchart LR
    A["Targets /metrics"] -->|"Scrape"| B["Prometheus server A"]
    B --> C["In-memory Head"]
    B --> D["Write-ahead log WAL"]
    C --> E["Head mmap chunks"]
    C --> F["Immutable blocks + compaction"]
    D -.->|"Crash recovery"| C
    E -.-> F
    F --> G["PromQL, recording rules, Grafana"]
```

Advantages:

- Writes high volumes of periodic time series in a format optimized for timestamp/value compression.
- Queries locally by metric name and labels right on the node.
- Fast sample appends alongside background compaction.
- Simple deployment when each server covers a workload slice or runs as independent HA replicas.

### 1.2. What It Does **Not** Provide Out of the Box

Local TSDB does not natively provide:

- **Distributed write coordination:** no consensus layer letting multiple Prometheus instances mutate one TSDB together.
- **Shared-disk database clustering:** no multi-writer mode opening `/prometheus` concurrently.
- **Automatic synchronous replication:** data on disk A never auto-replicates to disk B.
- **Disk-independent durability:** disk loss, host loss, or PVC deletion loses unbacked-up / unshipped local data.
- **Automatic multi-node query aggregation:** two separate data directories on two servers do not merge into one logical TSDB automatically.

These are **architectural** limits, not parameters solved by setting `retention` higher.

### 1.3. Valid vs. Invalid Architectures

| Architecture | Recommended? | Reason |
|---|---|---|
| One Prometheus, local ext4/XFS on dedicated disk | **Yes** | Single writer, proper local filesystem; still needs backups and capacity sizing. |
| Two Prometheus instances, each with its own data dir | **Yes** | Collection-layer HA without sharing TSDB write state. |
| Two Prometheus instances writing `/var/lib/prometheus` on NFS | **No** | Shared writes + NFS unsupported; high corruption risk. |
| Two containers on same host writable-mounting same hostPath TSDB | **No** | Still two concurrent writers on one dataset, even locally. |
| One Prometheus using NFS/EFS as its data dir | **Unsupported** | Incompatible filesystem semantics regardless of writer count. |
| One Prometheus on a block PVC formatted ext4/XFS | **Conditionally yes** | Verify driver, POSIX semantics, IOPS, latency, and ownership. |
| Two Prometheus pods each with independent PVC, global query layer above | **Yes** | Writers isolated; query layer handles dedup when needed. |
| Prometheus remote_write to remote TSDB | **Conditionally yes** | Addresses long-term storage/retention per backend; local WAL still needs disk. |

**Distinction:** "same underlying storage backend" does not mean "same directory". Two separate PVCs on the same physical storage class remain two independent TSDBs.

## 2. Inside the Data Directory: Why Is Disk Usage Hard to Estimate?

### 2.1. Typical On-Disk Layout

Illustrative example (ULIDs vary everywhere):

```text
/var/lib/prometheus/
├── wal/
│   ├── 000000124
│   ├── 000000125
│   ├── 000000126
│   └── checkpoint.000000122/
├── chunks_head/
│   ├── 000001
│   └── 000002
├── 01JEXAMPLEBLOCKAAAAAAAAAAA/
│   ├── chunks/
│   │   ├── 000001
│   │   └── 000002
│   ├── index
│   ├── meta.json
│   └── tombstones
├── 01JEXAMPLEBLOCKBBBBBBBBBBB/
│   ├── chunks/
│   ├── index
│   └── meta.json
└── lock
```

This is a **simulated directory tree**, not output from a live machine. Some versions add `wbl/`, snapshots, metadata/temp folders, and other files. Never write cleanup scripts blindly deleting paths based on an illustrative tree.

### 2.2. Head: Data Actively Being Ingested

The **Head** holds recent time series and index structures in memory while using **memory-mapped head chunks** under `chunks_head/` as needed. The Head is not equivalent to a closed persistent block.

When Prometheus restarts, it reconstructs the Head from WAL/checkpoints and related components. With large series counts, Head recovery demands significant time, RAM, and I/O—especially after an ungraceful crash.

### 2.3. WAL: Crash Recovery

The **Write-Ahead Log (WAL)** protects samples not yet flushed into persistent blocks. Data inside `wal/` is **far less compressed** than block data, so never extrapolate WAL sizes from final compacted block ratios.

Per Prometheus documentation:

- The WAL is segmented, typically around **128 MiB** per segment depending on format/version.
- A minimum number of segments is kept; high-ingestion servers can retain **more than three segments**.
- WAL/checkpoints can spike temporarily during compaction and checkpointing.
- The WAL is not an "optional log" safe to delete for quick cleanup; deleting it breaks replay and risks losing recent data.

### 2.4. Persistent Blocks: Closed Data

Prometheus initially writes blocks spanning **roughly two hours**, then compacts them into longer blocks. Each block holds:

- `chunks/`: compressed samples.
- `index`: maps series, labels, and postings for querying.
- `meta.json`: block metadata, min/max time, and compaction lineage.
- `tombstones` when intervals have been logically deleted.

Blocks are largely **immutable** on normal write paths; compaction writes new blocks and replaces source blocks cleanly. Never manually copy or move block directories while Prometheus writes without a safe workflow.

### 2.5. Compaction: Source and Target Coexist Temporarily

```mermaid
flowchart TB
    A["Block A ~2h"] --> C["Compaction writes larger Block ABC"]
    B["Block B ~2h"] --> C
    D["Block C ~2h"] --> C
    C --> E["Verify/atomic publish"]
    E --> F["Clean up source blocks on schedule"]
```

During compaction:

1. Old blocks remain intact for queries.
2. Target block is written, consuming **temporary disk space**.
3. Only after the target validates and cleanup runs is source space freed.

Consequently, **disk can fill up even when post-compaction block totals fit inside size retention**. Retention sweeps and compaction also do not happen at exact second-level operator schedules.

## 3. Time and Size Retention Are **Not Disk Quotas**

### 3.1. Two Retention Policies

Prometheus offers two retention bounds:

| Mechanism | Input | Meaning | What it does NOT guarantee |
|---|---|---|---|
| **Time retention** | `30d`, `15d`… | Old data removed by block age. | Does not guarantee **full** 30 days if size retention hits first; does not cap byte usage. |
| **Size retention** | `200GB`, `512MB`… | Targets TSDB storage budget by pruning persistent blocks. | **Not a hard cap** on total filesystem `df`. |

When both are set, **whichever triggers first** drives old block deletion—the "whichever triggers first" rule in Prometheus Storage documentation.

Example:

```text
Time retention:   30 days
Size retention:   200 GiB (configured limit)
Growth:           heavy ingest spike during the week
Outcome:          may retain only ~12 days because size limit triggered first
```

Never promise SRE teams "always 30 full days of history" solely from `retention.time=30d` when size retention is also active and metric volumes fluctuate.

### 3.2. Current Prometheus Configuration Example

Recent Prometheus releases support runtime-reloadable retention inside `prometheus.yml`:

```yaml
global:
  scrape_interval: 15s
  evaluation_interval: 1m

storage:
  tsdb:
    retention:
      time: 30d
      size: 200GB

scrape_configs:
  - job_name: prometheus
    static_configs:
      - targets:
          - localhost:9090
```

**This example applies to versions supporting `storage.tsdb.retention`.** On older binaries lacking these fields, `promtool check config` fails. Test:

```bash
prometheus --version
promtool check config /etc/prometheus/prometheus.yml
```

Local TSDB directory path is still normally passed via **CLI flag** (not a `storage.tsdb.path` YAML key):

```bash
prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --storage.tsdb.path=/var/lib/prometheus
```

Per **current CLI documentation**, `--storage.tsdb.retention.time` and `--storage.tsdb.retention.size` are marked **deprecated** in favor of YAML retention config. They still appear in legacy setups:

```bash
# Legacy style common in older versions.
prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --storage.tsdb.path=/var/lib/prometheus \
  --storage.tsdb.retention.time=30d \
  --storage.tsdb.retention.size=200GB
```

**Never mix modern YAML config and legacy flags carelessly.** Check version precedence; newer releases give YAML retention precedence over deprecated flags. Verify via Status → Configuration and live command-line runtime flags.

### 3.3. What Does `200GB` Actually Cover?

Per Storage docs:

- When calculating size retention, **WAL and memory-mapped head chunks count toward total TSDB size**.
- Yet retention **only prunes persistent blocks** to satisfy the cap.
- If WAL + `chunks_head` and unremovable components already exceed the threshold, retention **cannot delete the active Head to force usage down**.
- During compaction, source and output blocks **temporarily coexist**, pushing on-disk usage above size retention.
- The same filesystem may also store OS logs, core dumps, snapshots, or unrelated files.

Therefore:

```text
retention.size=200GB
DOES NOT MEAN: df -h /var/lib/prometheus is always <= 200GB
DOES NOT MEAN: Prometheus halts writes cleanly at 0 bytes free
DOES NOT MEAN: WAL and Head get purged near 200GB
```

**Conclusion:** `retention.size` is a **size-driven block-pruning policy**, not a cgroup filesystem quota, PVC quota, or hard safety fuse covering all TSDB components.

### 3.4. Time Retention Deletes **Whole Blocks**

A block must **completely expire** before time retention can remove it. If a block spans 10:00 to 12:00 and the retention cutoff sits at 11:30, Prometheus never slices off half a block to keep 11:30 onward.

Hence oldest sample age and free disk shift at **block boundaries**, not continuously every second. Storage docs note expired block cleanup runs asynchronously and **can take up to roughly two hours**.

### 3.5. Can Default Retention Differ Across Setups?

When neither time nor size retention is specified, many Prometheus releases default to **15 days**. However:

- Docker images, Helm charts, Operators, or wrapper scripts may inject flags.
- Newer binary releases support reloadable YAML settings.
- Remote storage maintains independent retention, **not synchronized** with local Prometheus retention.

When investigating why only seven days remain, inspect the **effective runtime configuration**, not just defaults in docs.

## 4. Leaving Headroom: Why Recommend Capping at 80–85%?

Official Prometheus Storage docs recommend, when setting size retention, **aiming for at most ~80–85% of allocated disk**, reserving **15–20% buffer** for compaction and fluctuations. This is an **operational guideline**, not an absolute guarantee across all workloads.

### 4.1. Example 250 GiB Volume

Suppose a dedicated filesystem for Prometheus has **250 GiB usable**.

```text
Capacity:                  250 GiB
Target retention budget:   80% × 250 = 200 GiB
Remaining buffer:          50 GiB
```

Purpose of the remaining 50 GiB:

- Growing WAL/checkpoints.
- `chunks_head` and Head mmap chunks.
- Temporary compaction output blocks.
- Filesystem metadata, temporary snapshots, logs, and ingestion surges.
- Emergency response headroom before hitting `ENOSPC`.

In YAML, Prometheus interprets `GB` in size config using **powers of 2**, unlike SI units used by many cloud vendors. Compare raw bytes reported by the filesystem and Prometheus to avoid GB/GiB confusion.

### 4.2. Why Might 80% Still Be Insufficient?

Suppose on a 250 GiB volume:

```text
WAL + chunks_head peak:       35 GiB
Compaction temporary peak:    30 GiB
Active persistent blocks:    195 GiB
Other files/overhead:         10 GiB
-----------------------------------
Total:                       270 GiB  → exceeds 250 GiB
```

These numbers are a **hypothetical risk scenario**. Separate "active blocks counted in retention" from "temporary compaction/duplication overhead to reserve". Simultaneous peak footprints determine whether the disk runs out of space.

Beyond the 80–85% guideline, measure **peak WAL**, **peak compaction**, and daily growth. With heavy cardinality churn or on-volume snapshots, real workloads often need well above 20% headroom.

### 4.3. Plan Three Budgets Instead of One Number

| Budget | Question | Example measurement |
|---|---|---|
| **Sustained storage** | Over 7/30/90 days, how much do blocks consume? | Block bytes and steady post-compaction on-disk usage |
| **Transient working set** | During compaction/checkpoint/replay/snapshot, how high do peaks go? | Max WAL/Head/temp usage across multiple cycles |
| **Safety margin** | If ingestion doubles for a day, is there time to respond? | Free disk, inodes, and time-to-full projection |

A disk sized strictly for sustained storage tends to fill up **right during compaction** or **immediately after a cardinality surge**.

## 5. Estimating Storage From Ingest Rate and Cardinality

### 5.1. Foundational Formula

Prometheus documents an approximate rule:

```text
needed_disk_space ≈ retention_seconds × ingested_samples_per_second × bytes_per_sample
```

On-disk compression often averages around **1–2 bytes/sample** for typical workloads; this is an **approximation**, not an upper bound. Indexes, metadata, histograms, label churn, exemplars, WAL, filesystem overhead, and cardinality growth alter the true number.

Suppose:

```text
Active series:             200,000
Scrape interval:           15 seconds
Samples/second:            200,000 / 15 ≈ 13,333
Retention:                 30 × 86,400 = 2,592,000 seconds
Compressed bytes/sample:   2
```

Estimated sample payload:

```text
2,592,000 × 13,333 × 2 ≈ 69,118,272,000 bytes
≈ 69.1 decimal GB ≈ 64.4 GiB
```

**Never** conclude "we only need a 65 GiB disk". Add index/label/churn costs, WAL/Head, compaction overhead, and buffer, then check against real retention targets.

### 5.2. Active-Series Formulas Are Only a Starting Point

If all 200,000 series receive one sample every 15 seconds, `series / scrape_interval` helps estimate. In reality:

- Targets may use varying scrape intervals.
- Exporters scale series counts as Pods/jobs fluctuate.
- Sparse or event-driven metrics emit irregularly.
- Recording rules **write extra time series** into the same TSDB.
- Target and metric relabeling drop series before ingestion.
- Native histograms hold multiple bucket populations **inside one sample**, breaking "2 bytes per sample" assumptions.
- Label churn creates huge numbers of **new series per day** despite modest instantaneous active series; indexes grow and Head/GC/replay suffer.

Always pull real ingestion rates from **live metrics**, then feed them into your capacity plan.

### 5.3. Actual Measurement Metrics

Example Prometheus self-monitoring metrics (verify exact names/labels on your running version):

```promql
# Sample ingestion rate into TSDB (samples/s):
rate(prometheus_tsdb_head_samples_appended_total[5m])

# Series currently in Head:
prometheus_tsdb_head_series

# Rate of new series created:
rate(prometheus_tsdb_head_series_created_total[5m])

# Size of persistent blocks recorded by Prometheus:
prometheus_tsdb_storage_blocks_bytes
```

Never take `rate(prometheus_tsdb_head_samples_appended_total[5m])` directly as disk bytes/s without measuring bytes/sample. It measures **samples/s**, not bytes per second.

### 5.4. Forecasting Cardinality Growth

Suppose a `request_id` label produces 10,000 new values per minute. Attaching request IDs to a metric that originally had a few hundred labelsets causes:

1. Unique series counts to soar.
2. Head index, WAL, and compaction costs to surge.
3. Size retention to drop older blocks sooner than expected.
4. Post-restart WAL replay time to balloon.
5. Queries and recording rules to slow down across bloated labelsets.

The answer is not merely raising `retention.size`; fix **instrumentation**, removing high-cardinality labels or aggregating pre-ingest when per-user/per-request granularity isn't appropriate in metrics.

### 5.5. Scrape Interval Is a Lever With Trade-Offs

Increasing scrape interval from 15s to 30s **can** roughly halve raw samples/s for affected targets, yet also:

- Lowers time resolution.
- Makes short spikes harder to catch.
- Requires checking `rate`/`irate` windows still have enough raw samples.
- Delays detecting target outages or missing metrics.

Prioritize **cutting unnecessary metrics/labels** before degrading essential monitoring resolution.

## 6. Why Does Prometheus Recommend **Local Filesystems With POSIX Semantics**?

### 6.1. Operations TSDB Relies on the Filesystem Performing Correctly

An actively writing and compacting TSDB depends on properties such as:

- Consistent read/write ordering as expected by the database.
- Reliable flushing to storage (`fsync` and equivalents) for durability.
- Reliable file/directory renames and atomic publishing so half-written blocks aren't exposed.
- Safe interaction with **memory-mapped files** in Head/chunks.
- Concurrent reads across files being compacted or rotated under controlled sequencing.
- File locking to detect another writer opening the data directory.

Filesystem semantics vary across platforms. Never claim "since `mkdir` and `cp` work, it's safe for TSDB". Databases rely on far stricter guarantees than basic file creation.

### 6.2. NFS and AWS EFS Are **Unsupported** for Local TSDB

Official Prometheus Storage documentation warns:

> Non-POSIX compliant filesystems are not supported ... NFS filesystems (including AWS's EFS) are not supported.

In plain terms: filesystems failing required POSIX semantics can cause **unrecoverable corruption**; Prometheus **does not support NFS, including Amazon EFS**, for hosting **local TSDB**.

The issue isn't merely NFS latency or cost. Even when an NFS server claims partial POSIX compliance, Prometheus warns most implementations fail required guarantees and yield unreliable behavior.

**Never try "provisioning higher NFS IOPS" to fix a storage setup that is fundamentally unsupported for correctness.**

### 6.3. Shared Filesystems Differ From Network-Attached Block Devices

| Storage type | Examples | Key traits | Assessment for local TSDB |
|---|---|---|---|
| Local filesystem on disk/SSD | ext4/XFS on local disk | Single host owns filesystem and I/O | Recommended when operational requirements met. |
| Network **block** volume + local filesystem | EBS-like block device, CSI block volume formatted ext4/XFS | Host sees a block device and mounts filesystem locally | Can fit **one writer**; verify driver, durability, and latency. |
| Network **filesystem** | NFS mount, AWS EFS | Multiple clients share a filesystem protocol | **Unsupported** for Prometheus local TSDB. |
| Distributed shared filesystem | Certain CephFS/SMB/FUSE setups | Implementation/semantics dependent | Not safe by default; evaluate actual semantics rather than assuming from RWX support. |
| Object storage | S3-compatible bucket | Object API, not a POSIX block filesystem | Never mount a bucket directly as local `data/`; use backends/shippers designed for object storage. |
| `tmpfs` | RAM-backed filesystem | Non-persistent on node/container loss | Fine for short labs, unsuitable for persistent TSDBs. |

Crucial insight: **remote storage does not automatically mean NFS**. A network block device mounted locally as ext4/XFS can serve **one writer** cleanly; conversely, a multi-node shared filesystem is not automatically compatible with TSDB.

### 6.4. Why Is "A Single Writer on NFS" Still Invalid?

Two independent risks:

1. **Multiple processes writing** one TSDB → lacks multi-writer coordination.
2. **Unsupported filesystem semantics** → puts even a **single writer** at risk.

Reducing process count to 1 **does not make NFS/EFS supported**. Switching from NFS to a block volume while sharing `data` across two processes **does not solve dual writers** either.

### 6.5. Questions to Audit a Filesystem

Before placing Prometheus on a volume, ask your storage team:

1. Is this a **filesystem mount** over NFS/SMB/FUSE, or a **block volume** formatted ext4/XFS by Linux?
2. Could failover ever let two hosts **writable-mount** the same block filesystem concurrently?
3. Do the CSI driver/hypervisor enforce single-writer attach and fencing?
4. Do storage latency and IOPS handle ingestion + queries + compaction?
5. Are provisioned capacity and free bytes observable via Node Exporter/kubelet?
6. Upon host power loss mid-compaction, what WAL replay and file durability guarantees hold?
7. Do volume snapshots capture a consistent recovery point compatible with TSDB procedures?

Never accept "RWX mounted cleanly" as an acceptance test. That tests **access capability**, not **database correctness guarantees**.

## 7. Why Must You **Never Run Multiple Prometheus Writers on the Same TSDB Directory**?

### 7.1. Lockfiles Are Detection Guardrails, Not Distributed Locks

When opening a local TSDB, Prometheus creates a lockfile in the data directory to prevent two processes from opening the database for writing concurrently:

```text
Process A:
  --storage.tsdb.path=/var/lib/prometheus

Process B:
  --storage.tsdb.path=/var/lib/prometheus

=> Same database path: MUST NOT run concurrently.
```

Process B fails to acquire the lock and exits on startup. **That is an intentional safety guard**, not a bug to "bypass" for extra replicas.

### 7.2. Why Do Dual Writers Corrupt Data?

With two concurrent writers:

- Both append series metadata and WAL entries in conflicting orders.
- One process reads partially written blocks/segments/checkpoints produced by the other.
- Both run compaction, block pruning, and metadata updates simultaneously.
- One deletes blocks via retention while the other queries or replays them.
- There is no transaction coordinator serializing a **single** write order.

Consequences go far beyond duplicate samples—including **TSDB corruption, startup crashes, or missing chunks of history**.

### 7.3. Never Use `--storage.tsdb.no-lockfile` to "Enable HA"

Prometheus has a flag:

```bash
prometheus --storage.tsdb.no-lockfile
```

Per CLI documentation, this disables lockfile creation. It **does not**:

- Provide consensus or leader election across writers.
- Provide a distributed WAL.
- Make NFS/EFS supported.
- Make parallel compactions atomic.
- Turn an RWX PVC into a clustered database.

**Never pass this flag just to bypass a "database locked" error or open one data path from two Prometheus instances.** When hitting lock errors, check for a running writer, lingering old process, wrong mount path, or duplicate orchestrator replica.

### 7.4. Identical Container Paths Do Not Imply Separate Directories

Suppose two containers configure:

```text
Container A: /prometheus  → host /srv/metrics/prometheus
Container B: /prometheus  → host /srv/metrics/prometheus
```

Even inside separate container namespaces, both **write to the same host directory**. Running Docker Compose `--scale` or multiple `docker run` containers sharing a writable bind mount is unsafe.

Instead:

```text
Container A: /prometheus  → host /srv/metrics/prometheus-a
Container B: /prometheus  → host /srv/metrics/prometheus-b
```

creates **two separate databases**, isolating writes properly. Though sharing a host/disk still shares hardware failure domains, write correctness stays separated per directory.

### 7.5. Are Two Subdirectories on the Same Filesystem Valid?

If:

```text
/data/prom-a/  ← written only by Process A
/data/prom-b/  ← written only by Process B
```

on a **supported local filesystem**, these are **two independent TSDBs**. Still, sharing one disk means competing for I/O, space, and failing together if the disk dies. **Process** HA does not equal **node/disk** HA.

If those subdirectories sit on **NFS/EFS**, unsupported-filesystem risks still apply to each process.

### 7.6. Can Other Processes **Read** the Data?

The "single writer" rule prohibits **multiple Prometheus TSDB writers**. It does not forbid all read/inspection tools:

- Prometheus API/PromQL allows many **clients** querying the running server; clients **never open TSDB files to write**.
- Specialized tools like **Thanos sidecar** are explicitly engineered to read block metadata and ship finalized blocks alongside Prometheus via supported protocols.
- `promtool tsdb list/analyze` inspects data using read-only workflows; still, avoid assuming arbitrary tools accessing live directories during active compaction are completely race-free. For strict consistency, inspect a snapshot or stopped copy.

Do not overgeneralize into "only one process may ever look at the directory", yet never use read-only tooling as an excuse to run a **second writer**.

### 7.7. Process Count Decision Matrix

| Scenario | Valid? | Notes |
|---|---|---|
| 1 Prometheus writer, 1 TSDB path | Yes | Standard design. |
| 2 Prometheus writers, **same path** | **No** | High corruption risk even on local disk. |
| 2 writers, **distinct local paths** | Yes | Two separate TSDBs; unified querying requires another layer. |
| 2 writers, **distinct paths on NFS** | **Unsupported** | Fails filesystem semantics check. |
| 2 Prometheus on separate nodes, 1 block PVC each | Yes | HA collection; requires external labels/dedup. |
| 1 writer, multiple HTTP query clients | Yes | All queries go through the server API. |
| 1 writer + Admin API snapshot | Yes via supported workflow | Account for snapshot disk cost and Admin API security. |

## 8. VM and Docker Deployments: Mapping Paths Properly

### 8.1. Single VM With Local TSDB

Example setup:

```text
Disk /dev/vdb1  (ext4/XFS, verified)
        │
        └── mount /var/lib/prometheus
                     │
                     └── Single Prometheus process
                         --storage.tsdb.path=/var/lib/prometheus
```

Pre-start checklist:

1. Directory sits on the intended mountpoint rather than silently falling back onto root `/` when a volume fails to mount.
2. Write ownership belongs to the Prometheus user.
3. Sufficient disk bytes and inodes exist.
4. Service manager / container restart policies cannot spawn duplicate processes.
5. No hidden NFS/EFS mount sits underneath via symlink or bind mount.
6. Size/time retention and backup policies are configured.

### 8.2. Read-Only Mount Inspection Commands

```bash
# Check which filesystem backs the path.
findmnt -T /var/lib/prometheus

# Free space on the actual mountpoint.
df -h /var/lib/prometheus

# Inode availability.
df -i /var/lib/prometheus

# Size of individual TSDB directories (reads filesystem; may incur I/O).
du -sh /var/lib/prometheus/wal \
       /var/lib/prometheus/chunks_head

# Inspect running process and actual flags (OS-dependent).
ps -ef | grep '[p]rometheus'
```

**These are illustrative inspection commands, not commands executed on a live server.** Running `du` over huge TSDB trees incurs I/O; schedule thoughtfully. Use `findmnt -T` to confirm the real mount instead of misreading root `df -h` output.

### 8.3. Docker Containers: Never Leave TSDB Inside the Writable Container Layer

A Prometheus container can run without a persistent volume mounted, yet data vanishes whenever the container is removed or recreated.

Mistake:

```text
docker run prom/prometheus
container writable layer = sole location holding local data
container replaced → no persistent volume guarantee for TSDB
```

In production, attach a dedicated persistent volume and confirm the **underlying Docker volume uses a supported filesystem**, rather than trusting "a Docker volume is mounted".

### 8.4. Docker Compose With Two Replicas and **Two Independent Volumes**

**Structural illustration** (substitute approved tested image tags and supply config files at the matching paths):

```yaml
services:
  prometheus-a:
    image: prom/prometheus:v3.11.0
    ports:
      - "9090:9090"
    command:
      - "--config.file=/etc/prometheus/prometheus.yml"
      - "--storage.tsdb.path=/prometheus"
    volumes:
      - "./prometheus-a.yml:/etc/prometheus/prometheus.yml:ro"
      - "prometheus-a-data:/prometheus"
    restart: unless-stopped

  prometheus-b:
    image: prom/prometheus:v3.11.0
    ports:
      - "9091:9090"
    command:
      - "--config.file=/etc/prometheus/prometheus.yml"
      - "--storage.tsdb.path=/prometheus"
    volumes:
      - "./prometheus-b.yml:/etc/prometheus/prometheus.yml:ro"
      - "prometheus-b-data:/prometheus"
    restart: unless-stopped

volumes:
  prometheus-a-data: {}
  prometheus-b-data: {}
```

Here each container writes to `/prometheus` internally, yet maps to a **different Docker named volume**. Note:

- Both named volumes typically sit on the **same Docker host**, sharing host failure domains. This isolates writers, **not node-level HA**.
- Docker volume drivers can point to local or remote filesystems; inspect the driver so a volume name doesn't hide NFS/EFS.
- If both Prometheus instances scrape identical targets and `remote_write` to one backend, configure **distinct replica `external_labels`** and proper **deduplication**.
- Never run `docker compose --scale prometheus-a=2` against a shared writable volume expecting Docker to build two separate databases.
- Example image versions must be **pinned and tested per approved team releases** rather than blindly copying doc tags.

### 8.5. Two Processes on One VM for Load Sharding: When Valid?

You can run:

```text
Prometheus A → /data/prom-a → scrapes job group A
Prometheus B → /data/prom-b → scrapes job group B
```

When each process owns a separate local data directory, that is valid **collection sharding**. Still:

- Each process needs distinct flags and listen ports.
- Target/metric assignments must be partitioned cleanly without accidental duplication.
- Grafana querying across both shards needs multiple datasources or a query proxy layer.
- A single host failure still takes out both shards.

Never shard by letting two processes write to the same directory and filtering labels "logically"—the data directory supports no such coordination.

## 9. Kubernetes: PVC Modes RWO/RWX/RWOP Do Not Guarantee TSDB Safety Alone

### 9.1. What Do Access Modes Actually Control?

Kubernetes defines PVC access modes:

| Access mode | Primary meaning | Implication for Prometheus |
|---|---|---|
| `ReadWriteOnce` (RWO) | Volume mountable read-write by one **node** at a time (driver-dependent). | **Insufficient** to prevent two Pods on that same node from writing. |
| `ReadWriteOncePod` (RWOP) | Volume mountable read-write by **a single Pod**; depends on CSI/K8s version. | Stronger single-pod ownership, yet the Pod still must run only one Prometheus writer. |
| `ReadWriteMany` (RWX) | Volume writable from multiple nodes. | **Does not mean** TSDB supports multiple writers or shared filesystems. |
| `ReadOnlyMany` (ROX) | Multiple nodes mount read-only. | Unsuitable for a local Prometheus writer ingesting data. |

Per Kubernetes documentation, **RWO still allows multiple Pods on the same node to access one volume**. RWOP restricts volume mounting to a **single Pod**, subject to CSI driver and Kubernetes version support.

### 9.2. Why Is an RWX PVC on NFS Invalid?

A classic anti-pattern:

```yaml
# ANTI-PATTERN — never use for production TSDB.
apiVersion: v1
kind: PersistentVolumeClaim
metadata:
  name: shared-prometheus-data
spec:
  accessModes:
    - ReadWriteMany
  storageClassName: nfs-shared
  resources:
    requests:
      storage: 500Gi
```

Even if Kubernetes shows `Bound` and both pods mount cleanly:

1. NFS is an **unsupported filesystem** for Prometheus local TSDB.
2. If pods mount the **same data path** running Prometheus writers, you also trigger **multi-writer corruption**.
3. PVC `Bound` proves mount readiness, not POSIX semantics required by TSDB.

Switching `ReadWriteMany` to `ReadWriteOnce` while staying **on the same NFS** still leaves it unsupported.

### 9.3. StatefulSet + `volumeClaimTemplates`: One PVC Per Replica

Recommended architecture:

```text
StatefulSet prometheus (replicas=2)
├── Pod prometheus-0
│   ├── Prometheus writer #0
│   └── PVC tsdb-prometheus-0 → block volume A → ext4/XFS
└── Pod prometheus-1
    ├── Prometheus writer #1
    └── PVC tsdb-prometheus-1 → block volume B → ext4/XFS

HA query / external backend: deduplicate replicas when needed.
```

Condensed StatefulSet example:

```yaml
apiVersion: apps/v1
kind: StatefulSet
metadata:
  name: prometheus
spec:
  serviceName: prometheus-headless
  replicas: 2
  selector:
    matchLabels:
      app: prometheus
  template:
    metadata:
      labels:
        app: prometheus
    spec:
      containers:
        - name: prometheus
          image: prom/prometheus:v3.11.0
          args:
            - "--config.file=/etc/prometheus/prometheus.yml"
            - "--storage.tsdb.path=/prometheus"
          ports:
            - name: web
              containerPort: 9090
          volumeMounts:
            - name: config
              mountPath: /etc/prometheus
              readOnly: true
            - name: tsdb
              mountPath: /prometheus
      volumes:
        - name: config
          configMap:
            name: prometheus-config
  volumeClaimTemplates:
    - metadata:
        name: tsdb
      spec:
        accessModes:
          - ReadWriteOnce
        storageClassName: fast-block
        resources:
          requests:
            storage: 250Gi
```

**Not a complete production manifest.** It assumes an existing `prometheus-config` ConfigMap, headless Service, compatible block CSI StorageClass, `securityContext`, ServiceAccount/RBAC, scrape config, and node anti-affinity. Most importantly, **`volumeClaimTemplates` provisions a dedicated PVC per Pod**, unlike two Pods referencing a single shared PVC.

### 9.4. RWO Can Still Allow Two Pods on the Same Node

If a rollout or orchestrator glitch schedules two Pods claiming the same RWO PVC on the **same node**, RWO offers no strict single-writer guarantee. When stronger single-Pod ownership is desired, consider RWOP if your CSI driver supports it:

```yaml
accessModes:
  - ReadWriteOncePod
```

Still:

- RWOP does not make NFS/EFS supported by Prometheus.
- RWOP does not prevent **two Prometheus processes inside one Pod** from opening the same data directory.
- RWOP does not replace fencing, backups, recovery plans, and monitoring.
- Always check driver/version/operational support before changing access modes on live volumes.

### 9.5. Node Failure and PVC Reattach

For block volumes capable of detaching and reattaching across nodes, failover requires:

1. Verifying the old writer **is no longer running/writing** to the volume.
2. Safely unmounting/detaching the volume from the old node.
3. Kubelet/CSI attaching and mounting on the new node.
4. Starting the new Prometheus **only after single-writer exclusivity is guaranteed**.
5. TSDB replaying WAL and verifying blocks/queries/health.

If both old and new nodes think they own the volume, **split-brain storage** corruption threatens. Even if a block volume supports multi-attach, that does not turn ext4/XFS into a multi-writer filesystem accepted by Prometheus.

### 9.6. Local PVs and Topology

A node-pinned local PV offers fast I/O, yet if that node dies, the volume cannot migrate elsewhere. When HA is required, deploy a second Prometheus replica on another node with its own PVC and suitable query/alerting coordination.

When using network-backed block PVCs, inspect latency, single-writer fencing, and quotas. Never compare local PVs and cloud block PVCs purely by RWO access mode—their **failure domains and mobility** differ fundamentally.

### 9.7. Rescheduled Pods Can Lose `emptyDir` Data

If TSDB sits on `emptyDir`:

```yaml
# DO NOT use if local data must survive Pod recreation.
volumes:
  - name: tsdb
    emptyDir: {}
```

data lifetime ties strictly to the Pod; recreated Pods start empty. `emptyDir` can fit **temporary tests** or ephemeral collectors paired with well-designed remote storage, yet should never be pitched as durable production TSDB storage.

If a persistent volume fails to mount and the container writes onto the root filesystem instead, you risk **losing old history** while **filling node disk**. Verify actual mounts and `--storage.tsdb.path` post-rollout.

## 10. HA: Two Independent Prometheus Instances, Not Dual Writers on One Disk

### 10.1. HA Collection Model

```mermaid
flowchart LR
    T1["Node /metrics"]
    T2["API /metrics"]
    T1 --> A["Prometheus A"]
    T2 --> A
    T1 --> B["Prometheus B"]
    T2 --> B
    A --> DA[("Local TSDB A")]
    B --> DB[("Local TSDB B")]
    A --> R["Remote write / global query layer"]
    B --> R
    R --> G["Grafana / Alert consumers"]
```

Each replica **scrapes the same targets** per config, while **writing to its own dedicated TSDB**. If Prometheus A fails, Prometheus B keeps recording samples—no two processes ever fight over a shared data directory.

**Caveat:** local data in A and B won't match timestamp-for-timestamp. Scrape timing, transient blips, and rule evaluation offsets differ.

### 10.2. External Labels Distinguish Replicas

Config on A:

```yaml
global:
  external_labels:
    cluster: prod-a
    replica: prom-a
```

Config on B:

```yaml
global:
  external_labels:
    cluster: prod-a
    replica: prom-b
```

**Important:** `external_labels` apply primarily when communicating externally (remote write, federation, Alertmanager); they are not automatically injected onto **every local TSDB sample** for local queries. Replica identification must align with your HA query/deduplication architecture.

If a remote backend receives identical metrics from both A and B, summing blindly:

```promql
sum(rate(http_requests_total[5m]))
```

risks **double-counting** because both replicas scraped the same workload. Deduplicate replicas at the **query/storage layer** or in PromQL per your stack—never just hide the `replica` label in a Grafana legend pretending deduplication occurred.

### 10.3. Alerting HA Also Requires Deduplication

If both Prometheus servers evaluate the same alert, they send two nearly identical notifications. Alertmanager deduplicates and groups when **alert labels match cleanly**, yet arbitrary per-replica label differences or uncoordinated Alertmanagers still trigger duplicate alerts.

Design HA end-to-end across **ingestion, querying, and alerting**, rather than stopping at "two Running Pods".

### 10.4. An Independent Data Directory Is Not a Backup

If A and B scrape independently yet sit on the same host/storage pool, host or storage failures hit both simultaneously. Even across separate nodes, pushing a broken `metric_relabel_configs` change drops series on both replicas at once.

**HA** protects against single-instance collection loss. **Backups** protect against history loss and corruption. **Remote storage** addresses cross-cluster retention/querying depending on architecture. None replaces the other two.

## 11. Remote Storage: Scaling Retention Does Not Mean "Shared `data/` Mounts"

### 11.1. Local TSDB and Remote Storage Are Separate Layers

Prometheus supports integration via **remote write** and **remote read** depending on version/config. Long-term backends scale ingestion/querying horizontally and leverage object storage through **dedicated protocols and components**, never by letting two Prometheus instances mutate shared block files.

High-level view:

```text
Targets
   ├─> Prometheus A -> Local WAL/TSDB A -> remote_write -> Long-term backend
   └─> Prometheus B -> Local WAL/TSDB B -> remote_write -> Long-term backend
                                                    |
                                                    v
                                            Global query / Grafana
```

Here:

- **TSDB A/B stay isolated with their own local disk budgets.**
- The remote backend ingests over network protocols without mounting `/var/lib/prometheus`.
- When running both replicas, the backend/query tier handles replica deduplication appropriately.
- Remote storage carries its own ingestion, retention, consistency, auth, and cost models.

### 11.2. Remote Write Does Not Eliminate Local Disk Needs

Even when relying on a remote backend for long-term history, Prometheus still writes Head/WAL and queue buffers locally for scraping, remote write queues, and retries.

Claiming "with `remote_write`, local retention can be 0 on a tiny disk" is flawed because:

- WAL/Head still maintain an active working set.
- Remote backend slowdowns or outages grow queues and disk backlogs.
- Replay/retry is bounded by WAL lifecycle; prolonged outages still cause remote gaps.
- Local disk exhaustion breaks scraping/ingestion even before remote storage fills up.

When desiring a pure forwarding collector, **Prometheus Agent mode** can suit certain topologies better than full Server mode, though it uses distinct flags/storage semantics—never assume Agent needs zero disk.

### 11.3. Proper Object Storage Is Not NFS

Long-term architectures (such as Thanos or compatible backends) store blocks in object storage using purpose-built components to ship, index, and query them.

This is worlds apart from:

```text
mount -t fuse s3://bucket /var/lib/prometheus
prometheus --storage.tsdb.path=/var/lib/prometheus
```

The snippet above is an **anti-pattern**, never recommended. Object stores do not provide local POSIX filesystem semantics for WAL, Head, and compaction.

### 11.4. When to Stay Local vs. Go Remote?

| Need | Architectural guidance |
|---|---|
| Single-node lab, a few days of history | Local TSDB on suitable persistent volume |
| Moderate production, weeks of retention | Independent local TSDB per replica + backups/HA |
| Months/years of history across clusters | Consider long-term remote storage/query backend |
| Survive one Prometheus node dying | Two replicas with separate TSDBs + HA query/alerting |
| Multiple writers into **one** data directory | **Never** — distribute at remote storage tier, not shared paths |
| Two readers querying one local dataset | Query via Prometheus API or supported query layer; never launch a second writer |

## 12. TSDB Backups: Consistent Snapshots Matter More Than Hot Copies

### 12.1. Why Is Running `cp -r /var/lib/prometheus` Live Risky?

Mid-copy:

- Prometheus keeps appending to the WAL.
- Compaction creates and deletes blocks.
- Head mmap chunks mutate.
- A block may appear before all related files finish copying.

An uncoordinated live copy captures a **hybrid state across shifting timestamps** that may not open cleanly. Prometheus docs recommend **TSDB snapshots** for backups.

### 12.2. Snapshots via HTTP Admin API

Prometheus configured with the Admin API enabled:

```bash
# Server flags must enforce strict access controls.
prometheus \
  --config.file=/etc/prometheus/prometheus.yml \
  --storage.tsdb.path=/var/lib/prometheus \
  --web.enable-admin-api
```

From an authorized management host:

```bash
curl -X POST \
  'http://localhost:9090/api/v1/admin/tsdb/snapshot'
```

The API returns JSON:

```json
{
  "status": "success",
  "data": {
    "name": "snapshot-example-identifier"
  }
}
```

The snapshot resides at:

```text
/var/lib/prometheus/snapshots/<snapshot-name>
```

This illustrates the **path structure**, not a pre-existing snapshot. Passing `skip_head=true` omits Head-only data; confirm whether losing the newest window is acceptable.

**Security:** `--web.enable-admin-api` exposes data-mutating endpoints. Never expose publicly; enforce admin networks, reverse-proxy/ingress auth, firewalls, auditing, and organizational access policies.

### 12.3. Snapshots Still Consume Disk

Snapshots are created **inside the data directory**. Always:

1. Verify snapshot creation succeeded.
2. Copy/upload the snapshot to an **independent backup destination**.
3. Verify checksums and manifests per backup policy.
4. Test restores periodically.
5. Prune old snapshots inside TSDB so they don't fill the disk.

If a backup job creates snapshots yet **forgets to clean up old snapshots**, the volume fills up even while TSDB retention works fine, because snapshots are not expired TSDB blocks removed by retention.

### 12.4. Online Snapshots, Filesystem Snapshots, and Offline Copies

| Backup approach | Characteristics | Risks to manage |
|---|---|---|
| TSDB Admin API snapshot | Officially supported TSDB snapshot mechanism | Secure Admin API; budget disk for snapshots and off-host copy |
| Offline copy after clean Prometheus stop | Zero concurrent writer mutations | Requires downtime; confirm **writer fully stopped** |
| Cloud/CSI block/filesystem snapshot | Point-in-time storage layer capture | Crash-consistent ≠ application-consistent; test WAL replay/restore |
| Uncoordinated live file copy | Simple scripting | High risk of inconsistent state during compaction/WAL writes |
| Copy closed persistent blocks only | Restores partial history | Drops latest Head/WAL data; document RPO clearly |

A volume snapshot **can** work well when crash recovery via WAL replay is tested and verified, yet never claim every online volume snapshot automatically equals a TSDB Admin API snapshot.

### 12.5. Snapshots Kept on the Same Disk Are Not True Backups

If snapshots share the volume with the data directory and that volume dies, both original data and snapshots vanish together.

**Real backups** require a copy in a separate failure domain: another storage service, isolated bucket/account, separate host, or cold storage per durability/retention goals. Only an **independent restore test** proves a backup actually works.

### 12.6. Clearly Define RPO and RTO

- **RPO (Recovery Point Objective):** maximum acceptable time window of lost data (e.g., 15 minutes, 1 hour).
- **RTO (Recovery Time Objective):** maximum acceptable time to restore querying and ingestion (e.g., 30 minutes, 4 hours).

Daily backups every 24 hours cannot satisfy a 15-minute RPO **alone**. HA replicas or remote write may narrow exposure depending on design, yet RPO must always be measured through drills.

### 12.7. Restoring Into a TSDB Directory **With Zero Competing Writers**

Safe restoration principles:

1. Choose the recovery point and verify backup metadata/hashes.
2. Create a **clean, fresh data directory owned by one single Prometheus writer**.
3. Ensure no old writer still touches the target path; use fencing on node failovers.
4. Restore snapshot/backup files per version docs and file permissions.
5. Verify filesystem type, free space, permissions, and Prometheus version compatibility with block formats.
6. Start **one** Prometheus writer, monitoring WAL replay, warnings/errors, loaded blocks, and `up`.
7. Query oldest/newest timestamps, critical metrics, and recording/alerting rules.
8. Cut traffic/datasources over to the new instance only after verification passes.

**Never extract backups into a live directory written by another Prometheus** and never run two instances on the same mount trying to "minimize downtime".

## 13. Monitoring TSDB Capacity and Performance Before Disk Fills Up

### 13.1. Monitor Two Layers: Filesystem and TSDB

Protecting production Prometheus requires both:

1. **Filesystem metrics:** free space, inodes, read-only mounts, I/O errors, and throughput/latency.
2. **Prometheus TSDB metrics:** block bytes, WAL size, Head/chunks, active series, ingestion rate, compaction failures, and WAL replay.

Watching `prometheus_tsdb_storage_blocks_bytes` alone misses snapshots, WAL, logs, non-TSDB directories, and wrong mounts. Watching `df` alone won't tell you why Prometheus started writing so fast.

### 13.2. Helpful Self-Monitoring Metrics

These PromQL examples assume Prometheus scrapes its own `/metrics` endpoint and matching metric names exist in your version:

```promql
# Persistent block size, bytes:
prometheus_tsdb_storage_blocks_bytes

# Total WAL directory size, bytes:
prometheus_tsdb_wal_storage_size_bytes

# chunks_head size, bytes:
prometheus_tsdb_head_chunks_storage_size_bytes

# Series in Head:
prometheus_tsdb_head_series

# Sample ingest rate/second, summing across types if a type label exists:
sum by (job, instance) (
  rate(prometheus_tsdb_head_samples_appended_total[5m])
)

# New series creation rate/second:
rate(prometheus_tsdb_head_series_created_total[5m])

# Compaction failures in the past hour:
increase(prometheus_tsdb_compactions_failed_total[1h])

# Any new WAL corruptions in the past hour?
increase(prometheus_tsdb_wal_corruptions_total[1h])
```

**Not every version exports identical metric names/labels.** Check `/metrics` at runtime before deploying alerts. A histogram metric expands into `_sum`, `_count`, and `_bucket` series; never mistake an empty chart for "zero errors" when a metric was renamed or disabled.

### 13.3. Filesystem Space via Node Exporter

Suppose the node mounts a dedicated filesystem at `/var/lib/prometheus`. Host Node Exporter exposes:

```promql
node_filesystem_avail_bytes{
  mountpoint="/var/lib/prometheus"
}

node_filesystem_size_bytes{
  mountpoint="/var/lib/prometheus"
}
```

Available capacity ratio:

```promql
node_filesystem_avail_bytes{mountpoint="/var/lib/prometheus"}
/
node_filesystem_size_bytes{mountpoint="/var/lib/prometheus"}
```

A value of `0.12` means **12% available capacity remaining**, not "12% used". To view 88% used:

```promql
1 -
(
  node_filesystem_avail_bytes{mountpoint="/var/lib/prometheus"}
  /
  node_filesystem_size_bytes{mountpoint="/var/lib/prometheus"}
)
```

**Watch out for `mountpoint`:** if `/var/lib/prometheus` is just a **subdirectory** inside `/` or `/var`, Node Exporter won't emit `mountpoint="/var/lib/prometheus"`. Check real mounts via `findmnt -T` and verify `mountpoint` labels on Node Exporter.

In Kubernetes, Node Exporter runs in the host mount namespace; host paths backing block PVCs differ from `/prometheus` inside Pods. Map to actual host mounts/devices or use kubelet/CSI PVC metrics.

### 13.4. Inodes Can Exhaust Before Bytes

A filesystem can still show free GiB while running **out of inodes** due to massive counts of small files, snapshots, logs, temp directories, or neighbor workloads. `df -i` is vital for diagnosis.

With Node Exporter, metrics like `node_filesystem_files_free` and `node_filesystem_files` (if collector enabled) track free inode ratio. Never alert exclusively on `avail_bytes`.

### 13.5. Low Disk Space Alert

The rule below is an **example for a specific mountpoint**; replace selectors for your host:

```yaml
groups:
  - name: prometheus-storage-alerts
    interval: 1m
    rules:
      - alert: PrometheusStorageFilesystemLow
        expr: |
          (
            node_filesystem_avail_bytes{
              mountpoint="/var/lib/prometheus"
            }
            /
            node_filesystem_size_bytes{
              mountpoint="/var/lib/prometheus"
            }
          ) < 0.15
        for: 10m
        labels:
          severity: warning
          category: tsdb
        annotations:
          summary: "Prometheus storage volume below 15% free"
          description: "Check filesystem, WAL/Head, compaction, and snapshots; size retention is not a hard quota."
```

The 15% threshold is an **example**, not a universal safety number. 15% of 50 GiB is only 7.5 GiB—smaller than many compaction peaks—while 15% of 10 TiB is 1.5 TiB. Combine **percentage with absolute remaining bytes**, growth rate, and service criticality.

### 13.6. Predicting Exhaustion Time With `predict_linear`

```promql
predict_linear(
  node_filesystem_avail_bytes{
    mountpoint="/var/lib/prometheus"
  }[6h],
  24 * 3600
) < 0
```

Meaning: fits a linear trend over the past 6 hours of **available bytes** to predict whether it drops below zero within **24 hours**. Useful as an **early signal**, yet noisy:

- Compaction creates and deletes blocks in discrete steps, not linearly.
- Short-lived snapshots distort forecasts pessimistically.
- Retention cleanup is non-linear.
- Sudden ingestion/cardinality spikes invalidate the 6-hour baseline.

Never treat `predict_linear` as an exact countdown guarantee. Pair with free-byte thresholds, disk I/O pressure, logs, and capacity planning.

### 13.7. TSDB Blocks Bytes Differs From Total `df`

Suppose:

```text
prometheus_tsdb_storage_blocks_bytes ≈ 150 GiB
du -sh /var/lib/prometheus/wal          ≈ 12 GiB
du -sh /var/lib/prometheus/chunks_head  ≈ 8 GiB
snapshots/other files                   ≈ 35 GiB
-----------------------------------------------
TSDB volume used can exceed 205 GiB plus other metadata
```

Avoid naively adding measurements that overlap or involve filesystem-level snapshots counted differently. This simply illustrates that **block bytes never represent total disk occupancy**; verify using `df` and `du` at matching times.

### 13.8. Dashboard Should Contain at Least Six Panels

| Panel | Unit | Question |
|---|---|---|
| Available filesystem size | GiB/TiB | How many usable bytes remain? |
| Free fraction | % 0–100 | Are we nearing disk-full thresholds? |
| TSDB blocks bytes | Bytes | How much historical block data exists? |
| WAL & Head bytes | Bytes | Is the active working set swelling abnormally? |
| Samples appended/s | Samples/s | Are ingestion spikes occurring? |
| Head series & churn | Series, series/s | Are label cardinality/churn exceeding baseline? |

Also add compaction failures, storage I/O latency, and backup freshness for critical workloads. A **blank panel** never means "empty disk"—maintain independent monitoring alerting when self-scraping fails.

## 14. Incident Runbooks: Full Disk, Lockfiles, and WAL Replay

### 14.1. Case A: Disk Nearing Full While Prometheus Still Runs

Safe response sequence:

1. Identify the **actual filesystem** via mountpoint/volume and Prometheus user identity.
2. Check `df -h`, `df -i`, disk quotas, and PVC/node alerts.
3. Break down **TSDB blocks**, `wal`, `chunks_head`, snapshots, logs, and temp directories.
4. Inspect **effective retention config**; if only time retention exists, assess adding size retention to protect the volume.
5. Check recent spikes in ingestion, Head series, or cardinality; pinpoint offending labels.
6. Check for compaction errors or giant blocks currently writing.
7. Expand volume capacity or throttle ingestion safely; accept shorter retention if RPO permits.
8. Watch free bytes and growth across multiple compaction cycles afterward.

**Never** delete open blocks manually to free space. If lowering retention urgently, use official config mechanisms knowing cleanup **is not instantaneous**.

### 14.2. Case B: Volume Completely Full; Ingest/Compaction Failing

Possible symptoms:

```text
no space left on device
write-ahead log / checkpoint write error
compaction failed
failed to persist block
TSDB append failure or readiness failure
```

Procedure:

1. Document status; **never repeatedly restart-loop** while the filesystem stays full.
2. Check volume bytes and inodes at the **exact mountpoint**.
3. Look for snapshots/logs **outside data blocks** consuming space. Clean up **non-TSDB files** only per approved runbook after confirming ownership.
4. If possible, **expand the volume** safely via storage/CSI tooling and verify filesystem resize completed.
5. If lowering retention is unavoidable, set the target accepting historical loss and background deletion lag.
6. If Prometheus crashed or won't open the DB, **verify zero live writers remain** before recovery actions.
7. Once space frees up, watch startup, WAL replay, loaded blocks, and query freshness.
8. Post-incident, address root cause: insufficient headroom, cardinality spike, misconfigured NFS mount, snapshot leak, log bloat, or compaction errors.

**Never treat deleting `wal/`, `chunks_head/`, or blocks as "default first aid".** They hold recovery data; deletion risks losing samples and breaking consistency.

### 14.3. Case C: Prometheus Fails to Start Due to `lockfile`

Logs mention lock/TSDB directory conflict. Procedure:

1. Check `--storage.tsdb.path` across **every process, container, and Pod** with access.
2. Check if the service manager or orchestrator still runs an **old writer**—do not trust Pod status `Terminating` alone.
3. Check for bind mounts or symlinks making two paths resolve to the same physical directory.
4. During failover, verify the old node was **fenced** and the volume detached cleanly.
5. Guarantee only one writer starts against that data path.
6. If a stale lock remained after a crash, follow **version-specific recovery guidance** only after confirming zero writers remain—**never** disable locking so two processes run concurrently.

**Never delete the lockfile or add `--storage.tsdb.no-lockfile` as a knee-jerk first step.** That removes the safety guard protecting against an active writer, turning a clean startup refusal into data corruption.

### 14.4. Case D: Very Long WAL Replay

After restart, Prometheus may spend significant time rebuilding Head from WAL/mmap chunks. Check:

- WAL replay logs, progress rate, and integrity errors.
- Disk I/O latency, CPU, and memory; is the cloud volume throttled?
- Pre-restart series counts and churn.
- Any abnormal block/WAL segments or read errors?
- Is a second writer competing for the data path?

A large WAL does not automatically mean corruption. Repeatedly restarting mid-replay drags out recovery even longer. Distinguish **healthy slow replay** from **broken replay**, and never delete the WAL to "boot faster" without accepting RPO data loss.

### 14.5. Case E: Suspected Corruption

Symptoms:

- Logs report TSDB block/WAL, checksum, index, or mmap chunk read errors.
- Prometheus fails to open DB on restart.
- Queries fail consistently across historical intervals.
- Filesystem/kernel logs show I/O errors.

Response:

1. **Halt writes to the original copy** while preserving evidence.
2. Collect logs, version, and disk health; take a backup or filesystem snapshot **before editing** if possible.
3. Verify filesystem type/driver to check whether NFS/EFS or dual writers caused it.
4. Attempt restoration onto a **separate directory and host** from a verified snapshot/backup.
5. Only if last-resort intervention on corrupt files is unavoidable, get formal approval for data loss and follow version-specific guidance; never edit arbitrarily.

Storage docs describe deleting corrupted blocks/WAL strictly as a **last resort when no backup exists**. Any such deletion risks losing one or more spans of data.

## 15. Read-Only Verification via CLI and API

### 15.1. Check Version and Effective Startup Arguments

```bash
prometheus --version
prometheus --help | grep -E 'storage.tsdb.(path|retention|no-lockfile)'

# On a Linux host where you have admin access:
ps -ef | grep '[p]rometheus'
```

Remember some flags are deprecated in newer Prometheus releases while remaining active in older deployments. Never deduce effective configuration from a single YAML file alone; CLI flags, Operator CRDs, or Helm values may override it.

### 15.2. Inspect Config and Targets via API

```bash
curl -fsS 'http://localhost:9090/api/v1/status/config'

curl -fsS 'http://localhost:9090/api/v1/status/flags'

curl -fsS 'http://localhost:9090/api/v1/targets?state=active'
```

These endpoints expose runtime config, flags, and targets; they do not replace checking real mountpoints and free space. Follow system authentication, proxy, and TLS rules.

### 15.3. Inspect TSDB Health With `promtool`

```bash
# List blocks, time bounds, series counts, and sizes.
promtool tsdb list --human-readable /var/lib/prometheus

# Analyze churn, cardinality, and label pairs inside a block.
promtool tsdb analyze /var/lib/prometheus
```

These are **inspection commands**, not auto-repair tools. Block opening and output formats vary across versions; on a live compacting filesystem, prefer running against a **snapshot or copy** for consistent results without racing file rotations.

Never run `promtool tsdb dump` carelessly on huge volumes during peak hours: it emits massive output and heavy I/O. Verify `promtool --help` and version docs for all tools.

### 15.4. TSDB Status HTTP API

Prometheus provides a TSDB stats endpoint:

```bash
curl -fsS 'http://localhost:9090/api/v1/status/tsdb'
```

Response can report:

- Series count.
- Label name cardinality.
- Metric name cardinality.
- High-cardinality label-value pairs.

Useful for catching `pod_uid`/`user_id` labels bloating the database. Check field names against your running version.

Recent versions also expose a blocks listing endpoint:

```bash
curl -fsS 'http://localhost:9090/api/v1/status/tsdb/blocks'
```

**Note:** the blocks endpoint is documented as **experimental**; avoid tightly coupling critical automation to its schema without compatibility checks.

### 15.5. Targeted Snapshot Verification

When backups are needed and the Admin API is safely enabled:

```bash
curl -X POST \
  'http://localhost:9090/api/v1/admin/tsdb/snapshot?skip_head=false'
```

`skip_head=false` includes Head data via snapshot mechanics; `true` omits Head-only data. Check success status, disk cost, and off-node upload steps.

**Never** call the Admin API without understanding impact or holding operational authorization. Creating snapshots adds disk pressure precisely when volumes near full.

### 15.6. Procedure to Verify Paths Are Not Shared

In a test environment:

1. Check the **effective `--storage.tsdb.path`** of each Prometheus.
2. Resolve bind mounts/PVCs down to their **physical backing directories**.
3. Build an ownership table: `process/pod → container path → host mount/PVC → filesystem type`.
4. Confirm zero directories are shared by two writers.
5. Confirm no filesystem is NFS/EFS and POSIX semantics are verified.
6. Confirm data persists cleanly across valid Pod/container restarts.
7. In HA setups, verify queries/alerts avoid double-counting identical targets.

Never look solely at `--storage.tsdb.path=/prometheus` inside two containers assuming paths differ: always trace the **underlying host/PVC mapping**.

## 16. Common Misunderstood Configurations: Choosing Right for the Requirement

### 16.1. "We Want Two HA Replicas, So Let's Share One PVC So Both See History"

**Invalid design.** Two Prometheus instances sharing one data path is unsupported. Give each replica:

- Its own dedicated PVC and single writer.
- Targets scraped per HA plan.
- A unified global query layer if combined querying is needed.
- Remote backends, replication, or snapshot copies if unified long history is needed.

Never try solving HA by disabling lockfiles or switching to RWX.

### 16.2. "EFS Is Highly Durable, So TSDB Will Be Durable Too"

Durability of a **network file service** does not provide the POSIX filesystem semantics TSDB demands. Prometheus **does not support NFS/EFS** for local TSDB. For durable long-term storage, use local block volumes + backups/remote storage—never put WAL/Head directly on EFS.

### 16.3. "Only One Prometheus Uses EFS, So No Lock Conflicts?"

A single writer addresses **multi-process conflicts**, not **unsupported filesystem semantics**. Both conditions must hold independently.

### 16.4. "Set `retention.size` to 100% of Volume to Maximize Space"

Unsafe: WAL, Head, compaction, snapshots, and filesystem metadata require additional room. Prometheus docs recommend aiming size retention **at most ~80–85%** of volume capacity while measuring real peaks.

### 16.5. "Remote Write Is Enabled, So Drop Local Disk"

False: scraping, Head, WAL, and remote queues still require local working storage. If you want a forwarding-only collector, evaluate Prometheus Agent mode and its own WAL bounds rather than running Server mode expecting zero disk use.

### 16.6. "Lowering `retention.time` Cleans Disk Instantly"

Not guaranteed. Time retention removes only **completely expired blocks** on background sweeps, and size retention removes only persistent blocks. If a huge snapshot filled the disk, lowering retention won't free it.

### 16.7. "Turning On `--storage.tsdb.no-lockfile` Enables Safe Concurrency"

`--storage.tsdb.no-lockfile` disables lockfile protection; it **never makes concurrent writers safe**. Do not enable it to bypass startup lock errors.

### 16.8. "An RWO PVC Guarantees Only One Pod Can Mount It"

Not strictly: Kubernetes allows multiple Pods **on the same node** to mount an RWO volume. RWOP enforces tighter single-Pod attachment when CSI supports it, yet still cannot stop dual writer processes inside one Pod or fix an unsupported filesystem.

### 16.9. "Thanos/Mimir Use Object Storage, So Prometheus Can Mount an Object Bucket"

False. Remote backends use **custom data models and protocols** to ship, index, and query blocks or ingest samples. FUSE-mounting an S3 bucket as Prometheus's `storage.tsdb.path` is not equivalent or supported.

### 16.10. "Two Prometheus Instances on One Host With Two Volumes Gives Node-Failure HA"

Separate directories solve dual-writer conflicts, yet **do not** survive host failure. If the host dies, both processes and volumes go offline together. Separate replicas across distinct failure domains for genuine HA.

### 16.11. "If WAL Replay Fails, Just Delete `wal/`"

Deleting the WAL drops uncompacted data and risks consistency issues. Treat it strictly as a **last resort** requiring backups, approved data-loss acceptance, and version-specific instructions—not a standard playbook.

### 16.12. "A Leftover Lockfile Means It's Safe to Delete Immediately"

First verify whether an old process is still alive, inspect container/PVC mappings, check split-brain risks, and confirm ownership. Deleting a lockfile or disabling locking while a writer lives turns a clean safety stop into silent corruption. Recovery rests on **single-writer proof**, not the presence or absence of a file.

## 17. Architectural Decisions by Failure Domain

| Requirement | Single-node local | HA separate PVCs | Remote storage / query |
|---|---|---|---|
| Scrape and immediate local query | Yes | Yes | Depends on query setup |
| Single writer per TSDB path | Yes | Yes | Remote ingest uses dedicated protocol |
| Survives one Prometheus process crash | No if single instance | Yes if sibling replica independent | Depends on ingestion pipeline |
| Survives node loss | No | Yes if split across nodes | Depends on backend durability/replicas |
| Long-term system-wide history | Bounded by local disk | Each local TSDB bounded | Yes, per backend retention and storage |
| Single query API across replicas | Not automatic | Needs global query/HA layer | Normally supported via dedicated tier |
| Independent backups | Still required | Still required | Per backend policy |
| No need to watch local free disk | **False** | **False** | Collectors/WAL still need local disk |

### 17.1. Questions Every Sound HA Design Must Answer

- **Ownership:** which process/pod owns which path, and what guarantees zero second writers?
- **Storage:** what exact block device/filesystem is used, is it supported, and is the mount stable?
- **Capacity:** time/size retention, WAL/Head peaks, compaction overhead, and safety reserve?
- **Failure:** if a pod/node/zone dies, is data lost and is fencing enforced?
- **Data consistency:** replicas scrape slightly different timestamps—where is deduplication handled?
- **Alerting:** what alerts if one Prometheus dies, or if both die simultaneously?
- **Recovery:** when was the last snapshot/backup restore tested, and what are RPO/RTO?

If the answer to any question is "shared RWX PVC probably works", the design is unsafe.

## 18. Practice Exercises With Solutions

**General context:** figures below are calculation examples. When evaluating a live deployment, substitute real `prometheus --version`, instance metrics, PVC/filesystem capacity, and observed ingestion. Never run destructive TSDB actions in production for practice.

### 18.1. Exercise 1 — Two Writers, One Directory

Two processes:

```text
Prometheus A → --storage.tsdb.path=/data/metrics
Prometheus B → --storage.tsdb.path=/data/metrics
```

run on the same VM with local ext4. Is passing `--storage.tsdb.no-lockfile` to B valid?

**Solution:** **No**. Local ext4 satisfies the filesystem requirement, yet does not enable multi-writer coordination. Disabling the lockfile merely strips away conflict detection; both processes overwrite WAL/blocks/compaction and corrupt TSDB. Use two separate paths.

### 18.2. Exercise 2 — Single Prometheus on EFS

A single Prometheus runs:

```text
--storage.tsdb.path=/mnt/efs/prometheus
```

with zero second writers. Is this safe per Prometheus docs?

**Solution:** **Unsupported**. EFS is an NFS filesystem; Prometheus warns NFS/EFS is unsupported for local TSDB even with only one writer. Use a supported local filesystem or properly mounted block volume for one writer.

### 18.3. Exercise 3 — Block Volume vs. EFS

A volume attaches as a block device, Linux formats it ext4 and mounts `/var/lib/prometheus`. It is still backed by the cloud provider's network storage. Is it automatically banned like EFS?

**Solution:** **Not necessarily**. Distinguish a **network block device** from a **network filesystem**. A block volume mounted locally with ext4/XFS by a single node and a single Prometheus writer can work if driver/latency/durability meet requirements. Never say "all remote storage is NFS".

### 18.4. Exercise 4 — 30-Day and 200 GiB Retention

Settings:

```text
retention.time=30d
retention.size=200GB
```

Due to surging ingestion, after 11 days TSDB hits the size limit. Will it keep all 30 days?

**Solution:** **No guarantee**. When both policies are set, whichever triggers first prunes old blocks. Size retention can trim history well below 30 days. Guaranteeing 30 days requires sufficient capacity, monitoring ingest growth, and verifying effective oldest samples.

### 18.5. Exercise 5 — Size Retention at 100% of Volume

A PVC provides 250 GiB. An operator plans `retention.size=250GB` thinking "Prometheus will auto-clean at that limit."

**Solution:** Unsuitable. WAL, Head, snapshots, temporary compaction output, and metadata all consume disk. Prometheus advises capping size retention at **no more than ~80–85%** of allocated filesystem space and checking actual peaks (~**200–212.5 GiB** initially here, not a hard guarantee).

### 18.6. Exercise 6 — Does 200 GiB Retention Mean `df` Never Exceeds 200 GiB?

Volume 250 GiB, size retention 200 GiB. Mid-compaction, `df` reports 225 GiB used. Misconfiguration or broken TSDB?

**Solution:** **Insufficient evidence of error**. Compaction temporarily retains both source and output blocks alongside WAL/Head and snapshots; `retention.size` is not a hard filesystem cap. Inspect directory breakdown, peaks, and free bytes rather than reading the retention setting alone.

### 18.7. Exercise 7 — Calculating Samples/Second

Prometheus tracks **200,000 active series**, scraped uniformly every 15 seconds. Estimate samples/s.

**Solution:** `200000 / 15 ≈ 13,333 samples/s`, assuming one sample per series per scrape and no extra rule series. Use `sum(rate(prometheus_tsdb_head_samples_appended_total[5m]))` to measure real ingestion.

### 18.8. Exercise 8 — Estimating Compressed Sample Size

Using Exercise 7's rate, assuming **2 bytes/sample** and 30-day retention, roughly how many bytes do compressed samples alone take?

**Solution:**

```text
30d = 30 × 86400 = 2,592,000 s
13,333 samples/s × 2,592,000 s × 2 bytes/sample
≈ 69,118,272,000 bytes ≈ 69.1 decimal GB ≈ 64.4 GiB
```

This is **not total disk**: add index, labels/churn, Head, WAL, compaction, and buffer.

### 18.9. Exercise 9 — Increasing Scrape Interval

Keeping active series constant, increase scrape interval from 15s to 30s. How does raw samples/s change?

**Solution:** Under uniform assumptions, drops from ~13,333 to ~6,667 samples/s—**nearly half**. In return, resolution drops and `rate/irate` PromQL windows must be checked. If a dynamic `request_id` label drives cardinality, slowing scrapes does not solve index churn.

### 18.10. Exercise 10 — NFS RWX PVC Across Two Pods

Kubernetes lets two pods run cleanly sharing an RWX `ReadWriteMany` PVC on NFS. Does that prove multi-writer TSDB works?

**Solution:** **No**. Kubernetes only verified mount capability, not database correctness semantics. NFS is unsupported by Prometheus for local TSDB, and two writers on one path violate single-writer rules.

### 18.11. Exercise 11 — Does RWO Guarantee One Pod?

Two Pods on the same node mount one RWO PVC. One Pod runs Prometheus while the second also tries writing to the same directory. Does RWO strictly block the second Pod?

**Solution:** **No**. Per Kubernetes docs, RWO restricts read-write mounts at the **node** level and can still permit multiple Pods on the same node to access it. Give each Pod its own PVC; RWOP enforces tighter single-Pod ownership where supported.

### 18.12. Exercise 12 — Does RWOP Allow Two Processes Inside One Pod?

A `ReadWriteOncePod` PVC attaches strictly to one Pod. Inside that Pod, two containers or two processes both open `--storage.tsdb.path=/prometheus`. Safe?

**Solution:** **No**. RWOP governs **Pod-level mount ownership**, not process-level locking across multiple TSDB writers inside one Pod. Keep one writer per data directory; sidecars must use supported APIs or read-only protocols.

### 18.13. Exercise 13 — Two Replicas, Two PVCs, Same Node

Two independent Prometheus pods hold separate PVC A and PVC B, yet schedule onto the same Kubernetes node. Is node-failure HA achieved?

**Solution:** **No**. Writer conflicts are solved, yet both share the **node failure domain**. If the node dies, both go down together. Add topology spread / pod anti-affinity, storage failover/fencing, and HA querying/alerting.

### 18.14. Exercise 14 — Remote Write and Local Disk

Prometheus remote-writes all samples to a long-term backend. Can you run with a tiny `emptyDir` assuming zero data loss if the remote backend goes down for 24 hours?

**Solution:** Unwarranted assumption. Prometheus still needs WAL/Head and buffers. A prolonged remote outage can outlast WAL retry limits or exhaust tiny local disk. Size capacity for queues/outage windows, monitor remote write, and drill RPO.

### 18.15. Exercise 15 — Two HA Replicas and Double Counting

Prometheus A and B both scrape the same service, each observing ~100 requests/s; the remote backend stores both with `replica="a"` and `replica="b"`. Query:

```promql
sum(rate(http_requests_total[5m]))
```

returns ~200 requests/s. Did real traffic double?

**Solution:** No. That is **double-counting because both HA replicas collected the same workload**. Deduplicate replicas at the backend/query layer or adjust PromQL properly—never merely hide `replica` in a Grafana legend.

### 18.16. Exercise 16 — Snapshot With `skip_head=true`

A backup job calls:

```text
POST /api/v1/admin/tsdb/snapshot?skip_head=true
```

Can it recover all newest samples still residing in the Head?

**Solution:** **No** with that option: data present solely in the Head is omitted. For tighter RPO, include Head in snapshots per supported APIs and test backup/restore, or pair with appropriate durability. Ensure disk space for snapshots and never run them when volumes are nearly full.

### 18.17. Exercise 17 — Copying Live Data Directory

A script runs `cp -a /var/lib/prometheus /backup` while Prometheus is compacting. Is that a consistent backup?

**Solution:** No. WAL, blocks, and Head change mid-copy, yielding inconsistent files. Use TSDB snapshots, verified offline copies with writer stopped, or tested application-consistent backup procedures.

### 18.18. Exercise 18 — Low Free Disk Alert Yet Small TSDB Blocks Metric

Filesystem capacity is 200 GiB, `prometheus_tsdb_storage_blocks_bytes` reads only 120 GiB, yet `df` reports 195 GiB used. What causes should you check?

**Solution:** WAL, `chunks_head`, snapshot leaks, logs, temporary files, filesystem metadata, other applications sharing the partition, or an unexpected mountpoint. Measure real filesystem mounts and directories rather than assuming "small blocks mean free disk".

### 18.19. Exercise 19 — Lockfile After a Failover

An old Pod is stuck `Terminating` on an unreachable node; a new Pod mounts the PVC and Prometheus fails with a lock error. Should you delete the lockfile immediately?

**Solution:** **No**. Confirm the old writer genuinely stopped and the volume was properly fenced/detached; `Terminating` alone does not prove the old process stopped writing. Once single-writer exclusivity is verified, follow version-matched recovery procedures. Deleting locks or disabling locking prematurely risks split-brain corruption.

### 18.20. Exercise 20 — Label Churn and Disk Space

A new exporter attaches `request_id` to a latency metric. Active series surge from 200,000 to over 1,000,000 in hours. Should you just raise size retention and expand the disk?

**Solution:** Adding disk buys brief breathing room, yet you must fix **cardinality at the source**: strip, bucket, or normalize unbounded labels, fix instrumentation/relabeling, and monitor series creation rate. Churn bloats Head/WAL/index, query CPU, replay, and compaction; size retention never fixes a broken label model.

### 18.21. Safe Lab — Distinguishing Storage Types and Ownership

Perform strictly inside a **lab containing zero production data**:

1. Deploy Prometheus with a local persistent directory; verify `--storage.tsdb.path` and filesystem type using read-only commands.
2. Check `prometheus --version` and `promtool check config`, identifying whether YAML or flags configure retention in that version.
3. Query `prometheus_tsdb_head_series` and `prometheus_tsdb_storage_blocks_bytes`; track trends across several scrape cycles.
4. Inspect `df -h`, `df -i`, and the real mountpoint. Never infer free disk solely from `prometheus_tsdb_storage_blocks_bytes`.
5. Compute actual samples/s via `rate(prometheus_tsdb_head_samples_appended_total[5m])` and compare against series/scrape interval.
6. On a lab copy, run `promtool tsdb list` to inspect block min/max times and sizes.
7. Take a snapshot via lab API if Admin API is enabled, verify creation, and copy it to a separate backup location.
8. Restore the snapshot into a **separate writer-free directory** and verify historical queries/oldest samples without touching the running directory.
9. Sketch two PVC architectures: a shared RWX PVC (anti-pattern) vs. two dedicated block PVCs (conditionally valid). Note how RWO and RWOP differ.
10. Walk through a paper exercise of failover without fencing an old node, explaining why disabling lockfiles is forbidden.
11. Compare two HA Prometheus instances scraping the same target: specify `external_labels` and where deduplication happens if remote storage stores both.
12. Write lab alerts for low free disk, surging Head series, and compaction failures; validate with `promtool check rules` if available.
13. Build a disk consumption breakdown table covering blocks/WAL/Head/snapshots/temp, tracking compaction peaks.
14. Draft a runbook for a 95%-full volume: list **read-only** checks first, capacity expansion options, and prerequisites before any deletion/mutation.
15. Summarize RPO/RTO: backup cadence, restore duration, potential sample gaps, and escalation owner if both HA replicas fail.

**Lab completion criteria:** distinguish *single writer per TSDB directory*, *supported filesystems*, *retention is not a hard quota*, *backups differ from HA*, and *remote storage does not mean mounting shared local data directories*. There is zero need to intentionally corrupt data to prove these principles.

## 19. TSDB Design and Operations Checklist

### 19.1. Filesystem and Single Writer

- [ ] `--storage.tsdb.path` explicitly configured, with actual mount verified on running process/container/pod.
- [ ] Filesystem is not NFS/EFS; local filesystem/block device/driver vetted.
- [ ] **Exactly one Prometheus writer** owns write access to each TSDB directory.
- [ ] `--storage.tsdb.no-lockfile` is never enabled to bypass lock protection across replicas.
- [ ] Underlying Docker bind mounts/named volumes never point multiple writers to the **same data directory**.
- [ ] Each HA replica has its own PVC/volume/data directory.
- [ ] Kubernetes RWO is not treated as a single-Pod lock; RWOP evaluated where CSI supports it and single-Pod ownership is needed.
- [ ] Detach/fencing procedures prevent old and new writers from mutating the same block volume during failover.
- [ ] HA replicas sit across separate failure domains matching fault-tolerance targets.
- [ ] Secondary read tools use APIs/snapshots or supported protocols rather than opening a second TSDB writer.

### 19.2. Capacity, Retention, and Performance

- [ ] Measured real **ingested samples/s**, active Head series, and churn instead of estimating from target counts alone.
- [ ] Compressed sample forecasts account for retention seconds, ingest rate, and actual bytes/sample.
- [ ] Budgets include index/labels, WAL/Head, checkpoints, compaction, snapshots, and filesystem metadata.
- [ ] `retention.time` and `retention.size` configured per version, understanding **whichever triggers first**.
- [ ] Size retention is never mistaken for a hard filesystem quota.
- [ ] Considered the ~80–85% volume guideline for size retention and validated against observed peaks.
- [ ] Alerts configured on free disk and free inodes before hitting `no space left on device`.
- [ ] WAL/Head/compaction peaks observed across several normal cycles.
- [ ] Real host mountpoint mapping for PVCs/containers confirmed when using Node Exporter.
- [ ] Plans ready for volume expansion, retention adjustments, and cardinality reduction on ingest spikes.
- [ ] Unbounded labels like request IDs or session IDs banned from metrics without strong justification.
- [ ] Storage impacts of recording rules, native histograms, remote write, and new metrics evaluated.
- [ ] Increasing scrape intervals never relied on as the sole fix when label churn is the root cause.

### 19.3. Backups, Recovery, and Historical Data

- [ ] **TSDB-consistent** snapshot/backup policy in place rather than hot-copying live files.
- [ ] Backups copied to a separate failure domain, not left solely in `data/snapshots`.
- [ ] Local snapshot cleanup scheduled with sufficient peak disk margin.
- [ ] `skip_head=true` impact on uncompacted data understood and reflected in published RPO.
- [ ] Admin API, when enabled, restricted to authorized management access and never exposed publicly.
- [ ] RPO/RTO defined and verified via independent restore drills, not merely checking file existence.
- [ ] Restores run into a **writer-free** directory with blocks and queries verified.
- [ ] Never delete `wal`, `chunks_head`, or block dirs as a default disk-full remedy.
- [ ] Procedures exist to preserve originals/logs and escalate before intervening on corruption.
- [ ] HA replication, backups, and remote retention recognized as three separate mechanisms with distinct goals.

### 19.4. HA, Querying, and Alerting

- [ ] Each HA replica has an isolated write path with no shared data directory mounts.
- [ ] `cluster`/`replica`/`tenant` labels and query/remote-backend deduplication policies established.
- [ ] Metrics from dual HA replicas never blindly summed without proper deduplication.
- [ ] Alertmanager routing/dedup and dead-man's alerting tested for single- or dual-replica loss.
- [ ] Dashboards track `prometheus_tsdb_head_series`, WAL bytes, Head chunks bytes, and block bytes.
- [ ] Alerts monitor disk usage/available bytes, compaction failures, WAL errors, and ingest/churn spikes.
- [ ] Blank dashboard panels never assumed to mean "healthy storage".
- [ ] All read-only verification and mutating recovery steps have clear RBAC/runbooks.
- [ ] Version/config verified before applying YAML `storage.tsdb.retention` or deprecated flags.

## 20. Core Takeaways

Three foundational rules:

1. **Local TSDB is not a clustered/shared-disk database.** Only **one writer** may own a data directory. Whether on local ext4 or NFS, never run two writers on the same folder; enabling `--storage.tsdb.no-lockfile` fixes nothing.
2. **The filesystem underpins data correctness.** Prometheus recommends a local filesystem with POSIX semantics; **NFS and AWS EFS are unsupported** for local TSDB even with a single writer. Distinguish locally mounted network block devices from shared network filesystems.
3. **Retention is not a hard disk quota.** WAL, Head, checkpoints, compaction, snapshots, and external files all consume space. Size retention requires headroom (typically keeping <= 80–85% of volume) alongside monitoring free bytes, inodes, ingestion, and real peaks.

A safe operational design always answers:

```text
Who is writing?      → One writer, one path, clear ownership/fencing.
Where is it stored?  → Real filesystem/mount, supported driver, local POSIX semantics.
How long kept?       → Time & size retention, sized for steady + transient peaks.
If disk fills up?    → Observe first; expand/shed load cleanly; never wipe WAL blindly.
If node dies?        → HA replica with separate data dir + dedup/query/alerting plan.
If data is lost?     → Off-failure-domain snapshot/backup; tested restores.
```

**Conclusion:** Running multiple Prometheus instances safely is **easy** when each process owns its own TSDB. Running multiple Prometheus instances writing to the same TSDB is an **unsupported anti-pattern**, not an HA shortcut. To achieve true reliability, invest in supported filesystems, capacity headroom, independent HA replicas, and tested backups/remote storage.

## 21. Official References

### Prometheus — Local Storage, Configuration, and APIs

- [Prometheus — Storage](https://prometheus.io/docs/prometheus/latest/storage/): WAL/Head/block layout, compaction, time/size retention, single-node limits, unsupported NFS/EFS warning, and 80–85% buffer guideline.
- [Prometheus — Configuration](https://prometheus.io/docs/prometheus/latest/configuration/configuration/): `storage.tsdb.retention` config, YAML precedence over deprecated flags, and version-specific reloadable settings.
- [Prometheus — Command-line reference](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/): `--storage.tsdb.path`, `--storage.tsdb.no-lockfile`, `--web.enable-admin-api`, and retention flag deprecation status.
- [Prometheus — HTTP API](https://prometheus.io/docs/prometheus/latest/querying/api/): `/api/v1/status/tsdb`, `/api/v1/status/tsdb/blocks`, `/api/v1/status/flags`, `/api/v1/admin/tsdb/snapshot`, and API limits.
- [Prometheus — promtool command-line](https://prometheus.io/docs/prometheus/latest/command-line/promtool/): `promtool tsdb list/analyze`, `promtool check config`, and metadata/churn inspection.
- [Prometheus — TSDB format](https://github.com/prometheus/prometheus/blob/main/tsdb/docs/format/README.md): block/index/chunk formats and metadata; cross-check by version when building internal tools.
- [Prometheus — Remote write tuning](https://prometheus.io/docs/practices/remote_write/): queue behavior, WAL, costs, and monitoring when remote backends lag or go down.
- [Prometheus — Agent mode](https://prometheus.io/docs/prometheus/latest/agent/): forwarding collector mode differing from Server-mode local TSDB.
- [Prometheus — Data model](https://prometheus.io/docs/concepts/data_model/): time series, labels, and cardinality impacts.

### Kubernetes — Volume Access and Single-Writer Semantics

- [Kubernetes — Persistent Volumes](https://kubernetes.io/docs/concepts/storage/persistent-volumes/): `ReadWriteOnce`, `ReadWriteOncePod`, `ReadWriteMany`, and what access modes actually enforce.
- [Kubernetes — Change access mode to ReadWriteOncePod](https://kubernetes.io/docs/tasks/administer-cluster/change-pv-access-mode-readwriteoncepod/): CSI requirements, RWO vs. RWOP differences, and rollout caveats.
- [Kubernetes — StatefulSet](https://kubernetes.io/docs/concepts/workloads/controllers/statefulset/): stable identities and `volumeClaimTemplates` provisioning isolated PVCs per replica.
- [Kubernetes — Storage Classes](https://kubernetes.io/docs/concepts/storage/storage-classes/): selecting provisioner/CSI, topology, and storage allocation for workloads.
