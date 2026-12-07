# Estimating Storage Capacity and Headroom for WAL and Compaction

## 1. Real-World Problem: 30-Day Retention Configured Yet Disk Still Fills Up

In the **OBSERVABILITY_METRICS_PROMETHEUS** module, Prometheus scrapes metrics from targets, creates labeled time series, writes to TSDB, serves PromQL, and feeds recording/alerting rules and Grafana. In production deployments, operations teams often have to choose **how many GiB of persistent volume (PVC)/disk** to provision for 15 or 30 days of history.

The answer cannot simply be "samples × 1.5 bytes", because TSDB also consumes space for:

- **WAL (write-ahead log)**: recovers the head on Prometheus restart; data here is far less compressed than compacted blocks.
- **`chunks_head/`**: head chunks memory-mapped onto disk.
- **Block index, metadata, and chunks**: compacted historical data, including label/cardinality overhead.
- **Temporary compaction space**: input blocks and the new output block coexist until compaction completes and cleans up.
- **Checkpoints/auxiliary files, retention cleanup lag, filesystem metadata, and traffic growth**.

A deployment can run cleanly for days and then **run out of disk mid-compaction**, even when `retention.size` is smaller than the total volume size. Sizing must therefore sum **baseline storage + peak transient headroom**, validated against real measurements and growth factors.

### Target Outcomes

After this lesson, you will be able to:

1. Explain the data flow across TSDB, WAL, `chunks_head`, and compacted blocks.
2. Estimate ingestion rate from series count, scrape interval, and Prometheus metrics.
3. Calculate block storage for retention, converting **GB/GiB** accurately.
4. Budget the WAL from **real observed peaks**, rather than equating it with compressed block size.
5. Distinguish checkpoints, head, temporary compaction overhead, and retention cleanup.
6. Size headroom using both capacity formulas and Prometheus's **~80–85% of volume for `retention.size`** recommendation.
7. Configure retention per version, monitor disk/TSDB, and handle near-full capacity safely.
8. Run calculation and verification labs without editing data or stopping production Prometheus.

## 2. Diagram of a Sample's Path Through TSDB

```mermaid
flowchart TD
    E["Exporter / application metrics"] --> S["Prometheus scrape + ingest"]
    S --> H["Head block / in-memory series state"]
    S --> W["WAL: write-ahead log<br/>128 MiB segments (typical)"]
    H --> M["chunks_head: m-mapped chunks"]
    H --> B["Persist ~2h block<br/>chunks + index + meta"]
    W --> C["Checkpoint / WAL truncate<br/>after head safely persisted"]
    B --> K["Compaction<br/>multiple blocks -> larger block"]
    K --> R["Time/size retention<br/>delete old blocks per policy"]
    B --> Q["PromQL query"]
    K --> Q
    H --> Q
```

**This illustrates responsibilities, not exact syscall-by-syscall I/O sequence.** A new sample enters the head and is protected in the WAL; closed chunks can sit on disk in `chunks_head`; once the head cuts a block, historical data moves into block directories. WAL/checkpoint and block files **overlap in time**.

### Common Directory Layout

```text
/prometheus/
├── 01J.../                # a historical ULID block
│   ├── chunks/
│   │   └── 000001
│   ├── index
│   ├── meta.json
│   └── tombstones
├── 01K.../                # another historical block
├── chunks_head/           # mmapped head chunks
├── wal/                   # WAL segments and checkpoint
│   ├── 000000123
│   ├── 000000124
│   └── checkpoint.000000xx/
└── [other version-dependent files and directories]
```

**Never delete these directories to "save disk".** Deleting WAL, checkpoints, or blocks in production without understanding TSDB state risks data loss and broken restarts. Manage disk usage via retention, capacity planning, and approved backup/restore workflows.

## 3. Which Portions Are Durable Data and Which Are Headroom?

| Component | Role | Behavior over time | Common mistake |
| --- | --- | --- | --- |
| Compacted blocks | Stores compressed TSDB history and index | Grows with retention; drops on block deletion | Using this bytes/sample to guess WAL size |
| WAL | Recovers unpersisted head changes | Segmented, truncated/checkpointed, rises/falls cyclically | Treating WAL as 0 once retention is set |
| `chunks_head` | Head chunks on disk for mmap | Changes with head/compaction | Ignoring it thinking head is purely in RAM |
| Checkpoint | Condenses WAL for faster recovery | Can coexist with WAL during transitions | Counting only the active WAL segment |
| Compacting block | Newly written output block | Temporarily overlaps source blocks | Assuming retention prevents all peaks |
| Tombstones/index/metadata | Deletion marks and series lookup | Scales with cardinality/deletions | Multiplying only raw 8-byte floats |
| Snapshots/backups on same volume | Data copies if operations create them | Can take huge space outside active TSDB | Assuming snapshots cost zero space |
| Filesystem overhead | Metadata, journal, reserved blocks | Filesystem-dependent | Allocating 100% of block device to TSDB |

**Separate three quantities:**

1. **Data that must be stored** to satisfy retention.
2. **Temporary peak space** consumed during WAL/head/compaction/checkpointing.
3. **Volume capacity to provision**, including growth, PVC expansion lead time, and safety margin.

## 4. Base Formula: Samples/Second × Retention × Bytes/Sample

Official Prometheus docs provide the approximation:

\[
D_{\mathrm{block}} \approx R_{\mathrm{ingest}}\times T_{\mathrm{retention}}\times b_{\mathrm{compressed}}
\]

Where:

- `R_ingest`: actual samples ingested into TSDB **per second**.
- `T_retention`: retention duration in seconds, e.g., 15 days = `15×86400`.
- `b_compressed`: compressed bytes/sample inside blocks; Prometheus gives **1–2 bytes/sample as a reference range**.
- `D_block`: **estimated steady-state block data size**, **not** total required disk.

### Ingestion Rate Formula

If `N_active` series are scraped uniformly every `I` seconds:

\[
R_{\mathrm{ingest}} \approx \frac{N_{\mathrm{active}}}{I}
\]

For `200,000` series with a `15s` scrape interval:

\[
R\approx\frac{200000}{15}=13333.33\ \mathrm{samples/s}.
\]

**Hidden assumptions:** every series emits one sample every scrape; excludes dynamically spawned series, targets with differing scrape intervals, failed/rejected samples, native histograms, and backfills. **Never treat `head_series / scrape_interval` as your sole real-world measurement.**

## 5. Getting Units Right: Bytes, GB, GiB

**Bytes** are the base unit, yet disk providers, `df`, and YAML use two different bases:

| Unit | Bytes | Notes |
| --- | ---: | --- |
| `1 MB` (SI) | 1,000,000 | Common in marketing/decimal docs |
| `1 MiB` (IEC) | 1,048,576 | 1024² |
| `1 GB` (SI) | 1,000,000,000 | 1000³ |
| `1 GiB` (IEC) | 1,073,741,824 | 1024³ |
| `1 TiB` (IEC) | 1,099,511,627,776 | 1024⁴ |

In **Prometheus size retention**, current docs specify `KB/MB/GB/TB` syntax, yet **convert in powers of 2** (e.g., `1KB = 1024 B`). Thus `size: 90GB` in TSDB config means roughly **90 GiB**, **differing** from a cloud provider's decimal 90 GB disk.

Never compare "90GB" directly with "90Gi" in a dashboard without normalizing units. Even a 7.4% discrepancy can wipe out your buffer near disk full.

### Conversion Example

```text
51,840,000,000 bytes / 1,000,000,000 = 51.84 GB
51,840,000,000 bytes / 1,073,741,824 ≈ 48.28 GiB
```

## 6. Block Capacity Example A: 200,000 Series, 15s, 30 Days

Suppose:

| Variable | Value | Reason |
| --- | ---: | --- |
| Active series | 200,000 | Regularly sampled metric labelsets |
| Scrape interval | 15 s | Common across targets in example |
| Retention | 30 days = 2,592,000 s | History window |
| Ingest rate | ~13,333.33 samples/s | `200000/15` |
| Assumed compressed bytes/sample | 1.5 B | Midpoint of 1–2 B/sample guideline |

Sample count:

\[
n=\frac{200000}{15}\times(30\times86400)
=34{,}560{,}000{,}000.
\]

Compressed block size **under the basic model**:

\[
D_{\mathrm{block}}=34.56\times10^9\times1.5
=51.84\times10^9\ \mathrm{bytes}
\approx48.28\ \mathrm{GiB}.
\]

### What If Bytes/Sample Is 1 B or 2 B?

| Compression assumption | Size for 30 days |
| --- | ---: |
| 1 B/sample | 34.56 GB ≈ **32.19 GiB** |
| 1.5 B/sample | 51.84 GB ≈ **48.28 GiB** |
| 2 B/sample | 69.12 GB ≈ **64.37 GiB** |

**Never choose a 48 GiB PVC simply because the average reads 48.28 GiB.** That number **excludes** WAL, `chunks_head`, temporary compaction space, retention cleanup lag, and growth.

### Daily Size for Sanity-Checking

At 1.5 B/sample:

\[
D_{\mathrm{day}}=13333.33\times86400\times1.5
=1.728\times10^9\ \mathrm{bytes}
\approx1.61\ \mathrm{GiB/day}.
\]

Once TSDB reaches steady state, measure actual daily block growth. If it vastly exceeds **1.61 GiB/day**, inspect series churn, labels, histogram cardinality, compression, and actual samples/s before extending retention.

## 7. Why "1–2 B/sample" Is Not Total Physical Storage

Prometheus's rule-of-thumb average reflects local block compression under typical workloads. It is not a byte-level promise:

- **High churn**: short-lived series appearing briefly and vanishing impose substantial index and symbol-table overhead.
- **Long, diverse labels**: `url` with dynamic IDs, `user_id`, or `trace_id` explode cardinality.
- **Irregular samples**: compress timestamps/values less cleanly than steady intervals.
- **Native histograms**: one composite histogram sample holds bucket populations; bytes/sample differs from float samples.
- **Exemplars**, metadata, and newer features add storage/processing depending on config.
- **Out-of-order samples**: add head/WAL structures or files depending on version.
- **Index/meta/chunk overhead** scales with series count and labelsets.

Treat 1.5 B/sample strictly as an **initial estimate**, updating from live measurements:

```text
Observed bytes/sample during steady state
  ≈ block storage growth / corresponding accepted samples
```

This division is meaningful only across **matching intervals** after accounting for compaction and retention. **Never** take a drop in `prometheus_tsdb_storage_blocks_bytes` right after a retention sweep and conclude compression is "negative".

## 8. Measuring Real Ingest Rate Using Self-Metrics

An essential self-monitoring metric:

```promql
sum(
  rate(prometheus_tsdb_head_samples_appended_total[5m])
)
```

This measures the rate of **accepted/appended samples** entering TSDB across sample types exposed by your version. Some versions attach a `type` label separating floats and histograms.

### Comparing Short and Long Windows

```promql
# Near-current ingest rate
sum(rate(prometheus_tsdb_head_samples_appended_total[5m]))

# Longer-term average ingest rate; requires sufficient data
sum(rate(prometheus_tsdb_head_samples_appended_total[6h]))

# Series currently present in head
prometheus_tsdb_head_series
```

### Do Not Confuse Scrape Metrics

- `scrape_samples_scraped`: samples read by the parser from a target during a scrape.
- `scrape_samples_post_metric_relabeling`: samples remaining after metric relabeling.
- `prometheus_tsdb_head_samples_appended_total`: samples **actually appended** into TSDB; reflects rejects/duplicates/out-of-order and ingestion paths.
- `prometheus_tsdb_head_series`: series **currently in head**, not samples appended per second.

If a metric is missing in your running version or mode, check `/metrics`/Prometheus UI and substitute the equivalent metric; **never force missing metrics to 0**.

### Capturing Peak Values for Sizing

```promql
# Peak observed ingest/s over 5m windows across 7 days,
# taking the maximum across evaluation steps.
max_over_time(
  (sum(rate(prometheus_tsdb_head_samples_appended_total[5m])))[7d:5m]
)
```

This is a relatively heavy subquery; run it in a lab/scoped window or via a recording rule. Treat it as an **observed peak signal**, not an absolute ceiling against future cardinality explosions.

## 9. How Series Count, Scrape Interval, and Cardinality Affect Usage

Under uniform assumptions, doubling `N` roughly doubles samples/s and **block storage** if bytes/sample holds steady. In practice:

| Change | Expected impact | What to verify |
| --- | --- | --- |
| Scale replicas from 10 to 20 | More `instance` labelsets | `head_series`, ingest rate, and RAM |
| Scrape 15s → 30s | Roughly half the samples if series unchanged | Resolution and incident detection speed |
| Remove dynamic `user_id` label | Sharp drop in churn/series index | Metric contract retains needed dimensions |
| Add classic histogram buckets | More float series | `_bucket{le}` count × labelsets |
| Adopt native histograms | Usually fewer series | Measure composite sample/chunk sizes |
| Grow route templates 8 → 80 | Label combinations up ~10× | Do not confuse templates with raw ID paths |
| Introduce high-cardinality tenant labels | Series explosion and huge index | Isolate tenancy or cap instrumentation |

### Estimating Labelsets from Label Combinations

If a metric has:

```text
replica   = 20 values
route     = 10 values
method    = 4 values
status    = 5 values
=> at most 20 × 10 × 4 × 5 = 4,000 labelsets / metric name
```

If it is a classic histogram with **10 finite buckets**, each labelset has 10 buckets + `+Inf` + `_sum` + `_count` = **13 series**, yielding up to **52,000 series** for a single histogram. This is the theoretical combinatorial ceiling if all combinations occur, not automatic live series count.

**Always control cardinality before simply throwing more disk at it.** High churn costs CPU, RAM, WAL, and restart recovery time—not just storage bytes.

## 10. WAL: Recovery Role and Storage Characteristics

The **Write-Ahead Log** logs changes before data finishes persisting into TSDB blocks, enabling head recovery on crash/restart. Per Prometheus storage docs:

- The WAL resides in `wal/`.
- Segments have a nominal size around **128 MB** (often described as 128 MiB at the implementation level).
- Prometheus retains **at least three WAL files/segments**.
- Under heavy ingest, more than three segments are retained to cover **at least roughly two hours of raw data** needed by the head.
- The WAL stores less compressed data than compacted blocks, so **WAL bytes/sample is far higher** than the 1–2 B/sample block ratio.
- The WAL uses **checkpoints**; truncation causes disk usage to rise and drop cyclically.

### Calculating the Three-Segment Structural Floor

Assuming each segment fills to 128 MiB:

\[
3\times128\ \mathrm{MiB}=384\ \mathrm{MiB}.
\]

**384 MiB is a structural milestone to understand "three segments", not a WAL peak forecast.** The active segment may be partially full, while checkpoints, ingest volume, and auxiliary files change real numbers. On large servers, the WAL easily reaches multiple GiB or more.

### Retaining ~Two Hours Does Not Mean WAL Equals Two Hours of Raw Block Data

Due to checkpoint/truncation timing, overlap during head persistence, and restart/compaction phases, peak usage rises. Never write:

```text
WAL size = 2h × rate × 1.5 B/sample  # WRONG: uses block compression ratio
```

Measure actual WAL sizes **across multiple cycles** or model with an uncertainty-adjusted WAL bytes/sample factor.

## 11. Estimating WAL From Real Measurements

The best approach is checking the self-metric, when exposed by your server:

```promql
prometheus_tsdb_wal_storage_size_bytes
```

This reports the **size of the WAL directory**, not `wal + chunks_head + temporary compaction`. When comparing against `du`, note checkpoints reside inside `wal/` and are included per that version's metric implementation.

### Inspecting 24-Hour and 7-Day Peaks

```promql
# Current WAL size, GiB
prometheus_tsdb_wal_storage_size_bytes / 1024^3

# 24h peak WAL, GiB
max_over_time(prometheus_tsdb_wal_storage_size_bytes[24h]) / 1024^3

# 7d peak WAL, GiB: compare against deploy schedules, load spikes, and compaction cycles.
max_over_time(prometheus_tsdb_wal_storage_size_bytes[7d]) / 1024^3
```

**These reflect peaks observed at scrape intervals**, not guaranteeing capture of sub-scrape micro-spikes lasting a few seconds. During rapid WAL growth, combine with host filesystem telemetry or direct disk checks.

### If Self-Metrics Are Unavailable

On a host/container with **read permission**, measure:

```bash
du -sh /prometheus/wal
du -sh /prometheus/chunks_head
df -h /prometheus
```

`du` measures directory disk usage while `df` shows filesystem availability; neither equals logical compressed bytes/sample. Never run `rm -rf /prometheus/wal` to bring down large numbers.

### WAL Budget Formula for Capacity Planning

```text
WAL_budget = max(
  observed_peak_wal × growth_factor,
  observed_peak_wal + operational_extra_margin,
  structural_minimum_and_checkpoint_margin
)
```

Factors are chosen by operations based on risk tolerance; this is a **sizing model**, not an internal Prometheus formula.

## 12. WAL Compression: Helpful, Yet Never Guarantees Exact Halving

Prometheus supports **WAL compression**. Storage docs note it can **substantially shrink WAL size** (roughly by half in many workloads) for modest CPU overhead. Modern releases enable it by default (flag introduced in 2.11, default-enabled in 2.20).

However:

1. Savings depend on your data and sample types.
2. Never assume WAL stays exactly 50% smaller at all times, especially across checkpoints/overlaps.
3. Native histograms, churn, and metadata alter compression ratios.
4. Changing compression settings or downgrading past older releases requires compatibility checks.
5. CPU/write throughput and replay speed should still be benchmarked.

**Never disable WAL compression on a hunch to fix latency.** If CPU issues arise, profile to confirm the bottleneck first—turning compression off can rapidly fill the disk.

## 13. `chunks_head`: The Piece Many Forget in Disk Sizing

The Head tracks series state in memory, yet Prometheus also writes **memory-mapped head chunks** to disk:

```text
/prometheus/chunks_head/
```

Key self-metric:

```promql
prometheus_tsdb_head_chunks_storage_size_bytes
```

Capture peak:

```promql
max_over_time(
  prometheus_tsdb_head_chunks_storage_size_bytes[24h]
) / 1024^3
```

### What Makes Head/`chunks_head` Grow?

- High active series count.
- Long head-cutting and compaction cycles.
- Rising ingest rate and chunk count.
- High churn or irregular sample timestamps.
- Depending on version, out-of-order samples and native histograms add overhead.

**Never equate Head RAM with `chunks_head` bytes.** Head also holds metadata, series structs, and indexes in RAM, which can be huge even when `chunks_head` on disk looks small. Plan **RAM and disk separately**, even though both respond to cardinality.

## 14. Checkpoints: Why Does WAL Size Follow a Sawtooth Pattern?

```mermaid
flowchart LR
    A["New WAL segments<br/>writing samples"] --> B["Head persists eligible span<br/>creates ~2h block"]
    B --> C["Checkpoint + WAL truncate"]
    C --> D["Clean up old WAL segments"]
    D --> A
```

**Operational explanation:** as WAL segments accumulate and then checkpoint/truncate at head/block boundaries, WAL size does not grow monotonically forever. It typically:

- Climbs steadily during ingestion.
- Shows a brief **spike** while writing checkpoints or awaiting truncation.
- Drops abruptly once unneeded segments are removed.

### Signs of Suspect Checkpoint/Truncation Failures

If the WAL climbs steadily for hours past normal sawtooth cycles, inspect:

- `prometheus_tsdb_wal_truncations_failed_total` if exposed by your version.
- `prometheus_tsdb_checkpoint_creations_failed_total` if exposed.
- Logs mentioning "WAL checkpoint/truncation" and TSDB compaction.
- Disk I/O errors, `fsync` latency, permissions, and OOMs/restarts.

**Do not automatically treat 30 minutes of WAL growth as a bug.** Evaluate across full 2-hour cycles and ingestion shifts. Conclude an error only when growth breaks pattern alongside failure signals.

## 15. Compaction: Why Do You Need Space for Two Copies at Once?

Prometheus cuts samples into roughly **two-hour** blocks, then **merges multiple blocks** into longer blocks to optimize storage and querying.

Per official docs, large blocks formed by background compaction typically span **at most 10% of retention time or 31 days**, whichever is smaller (subject to version-specific variants/features).

Example for **30d** retention:

```text
10% of 30 days = 3 days
min(3 days, 31 days) = 3 days
=> a typical large block can cover up to roughly 3 days
```

### Coexistence Mechanism

```mermaid
flowchart TD
    A["Block A: 1 GiB"] --> C["Compaction process"]
    B["Block B: 1 GiB"] --> C
    C --> D["New Block AB: ~1.7 GiB"]
    D --> E["Verify & commit new block"]
    E --> F["Clean up sources A/B<br/>when safe"]
```

While writing the new block, disk temporarily holds **A + B + AB**:

```text
Before  = A + B         = 2.0 GiB
During  = A + B + AB    = 3.7 GiB
After  ≈ AB            = 1.7 GiB
Extra peak vs. before ≈ 1.7 GiB
```

These are **illustrative numbers**, not a fixed compression ratio. Output usually stays in the same order of magnitude as inputs, shifting slightly based on duplicate removal, tombstones, indexing, and chunk encoding.

### Do Not Confuse "Percent of Retention" With "Percent of Disk Headroom"

The **block span ≤ 10% of retention** rule is **not** a rule that "compaction only ever needs 10% of volume space". With uneven traffic, major ingest bursts, varying block byte sizes, or concurrent operations, **temporary peak overhead can exceed** naive time-span ratios.

## 16. Sizing Compaction Overhead From Real Block Sizes

For a merge of input blocks totaling `S_input` producing output size `S_output`:

\[
D_{\mathrm{during}} \approx D_{\mathrm{before}}+S_{\mathrm{output}}.
\]

Therefore minimum compaction headroom requires:

\[
H_{\mathrm{compact}}\gtrsim
\max_{\mathrm{compactions}}\left(S_{\mathrm{output}}\right)
\text{ + safety margin}.
\]

Since predicting exact `S_output` ahead of time is hard, you should:

1. Inspect real block sizes by time span.
2. Monitor peak filesystem usage across multiple compaction runs.
3. Record the max net disk jump during compaction before source cleanup.
4. Model worst likely cases under planned ingest, retention, or cardinality growth.
5. Add extra buffer for checkpoints/WAL/head coinciding with compaction.

### Rough Estimate (Not a Hard Bound)

Continuing **48.28 GiB of blocks / 30 days** under steady ingest:

\[
D_{\mathrm{3day\ block}}\approx48.28\times\frac{3}{30}
\approx4.83\ \mathrm{GiB}.
\]

A 3-day block is roughly 4.83 GiB **if rate and bytes/sample stay flat**. Traffic bursts, index overhead, and compaction variations can push it higher—so the complete worked example below budgets a dedicated **compaction peak allowance** rather than relying on 4.83 GiB as a hard ceiling.

## 17. Time-Based and Size-Based Retention

Prometheus supports **time-based** and **size-based retention**. When both are configured, **whichever triggers first** governs block deletion.

| Type | Controlling question | Behavior |
| --- | --- | --- |
| Time-based | "How long should samples remain?" | Deletes whole blocks once completely expired |
| Size-based | "Have total blocks/TSDB exceeded the budget?" | Deletes **oldest blocks**; no day guarantee |
| Both | "Keep up to X days within a byte budget" | Rising load shrinks real historical horizon |

### 15-Day Default

Per Prometheus docs, if neither time nor size retention is defined, **time retention defaults to 15d**, with size retention disabled.

**Do not misunderstand:** setting `time: 30d` does not mean "Prometheus retains strictly 30×24 hours per sample". Retention deletes **whole blocks**; cleanup runs in the background, and a block must expire entirely before removal.

### Cleanup Lag

Per storage docs, expired block cleanup can lag **up to roughly two hours** behind policy thresholds. Filesystem usage can therefore keep rising temporarily even after retention thresholds are crossed. Never pick a PVC right at the bare calculated total.

## 18. Retention Config in Modern Prometheus

In current Prometheus versions, TSDB retention can be set in **`prometheus.yml`** under `global.storage.tsdb.retention` (or top-level `storage.tsdb.retention` depending on config schema—check your running version):

```yaml
# prometheus.yml excerpt for versions supporting this structure.
global:
  scrape_interval: 15s
  evaluation_interval: 30s
  storage:
    tsdb:
      retention:
        time: 30d
        size: 90GB
```

Here:

- `time: 30d`: keeps up to 30 days if capacity allows.
- `size: 90GB`: size retention cap using **binary units per Prometheus docs** (~90 GiB).
- When both time and size are set, whichever policy hits first deletes older blocks.

### Older Versions With Flags

Many earlier Prometheus 2.x and 3.x deployments use:

```text
--storage.tsdb.retention.time=30d
--storage.tsdb.retention.size=90GB
--storage.tsdb.path=/prometheus
```

**Both retention CLI flags are marked deprecated in current CLI docs**, favoring YAML retention fields where supported by your target version. **Never paste modern snippets into an older Prometheus** without verifying version compatibility.

### Validate Config Before Applying

```bash
promtool check config ./prometheus.yml
```

Never reload or change production retention just to practice. Before rolling out, verify version behavior via `prometheus --help` and version-matched config documentation.

### Why Doesn't Lowering Retention Free Disk Immediately?

Deletion waits on block boundaries, cleanup/compaction cycles, and storage state; blocks still holding samples inside the new policy remain untouched. When lowering retention from 30d to 15d, **do not expect free space to jump the second after reload**.

## 19. The 80–85% Guideline: Real Meaning and Limits

Official Prometheus docs recommend capping size retention at **roughly 80–85% of the disk allocated to Prometheus**, leaving **15–20% headroom** primarily for temporary blocks written during compaction.

On a **150 GiB volume**, reference thresholds:

```text
80% × 150 GiB = 120 GiB
85% × 150 GiB = 127.5 GiB
15-20% buffer = 22.5-30 GiB
```

**Yet 120 GiB is not a guaranteed safe retention for a 150 GiB volume.** If WAL/head runs high or compaction produces large temporary blocks, disk can still fill before cleanup runs. **80–85% is a starting guideline, not a byte-level safety guarantee.**

### More Conservative Check Formula

\[
D_{\mathrm{blocks,limit}}
+W_{\mathrm{peak}}
+H_{\mathrm{head,peak}}
+C_{\mathrm{extra,peak}}
+O_{\mathrm{reserve}}
\lt D_{\mathrm{volume}}.
\]

Components may partially overlap in storage metrics; this formula is **deliberately conservative** so sizing doesn't hinge on transient timing/metric quirks. If a block metric already includes temp files or another includes checkpoints, **avoid double-counting when calibrating against real metrics** by cross-checking `df`/`du`.

### Mistake to Avoid

```text
PVC = 150 GiB
retention.size = 150GB
=> "Prometheus self-cleans so it will never fill"  # WRONG
```

Compaction must write new blocks while old ones stay on disk, and WAL/head demand their own space. Retention cleanup also does not run per sample continuously.

## 20. Comprehensive Headroom Plan Across Multiple Budgets

A practical capacity planning model:

\[
D_{\mathrm{needed}}=
D_{\mathrm{blocks,forecast}}
+W_{\mathrm{peak}}
+H_{\mathrm{head,peak}}
+C_{\mathrm{peak}}
+O_{\mathrm{safety}}
\]

Where:

- `D_blocks,forecast`: projected block storage at expected ingestion growth.
- `W_peak`: WAL size including checkpoints, measured at peak over multiple cycles and scaled by growth factor.
- `H_head,peak`: on-disk head chunks, budgeted at peak.
- `C_peak`: **extra space** needed for compaction output before source blocks are deleted.
- `O_safety`: allowance for filesystem metadata, variance, retention lag, auxiliary snapshots, and resize lead time.

**No single "20% is always enough" fits every server.** High-cardinality/churn systems with huge Head/WAL demand much larger buffers.

### Practical Sizing Tiers

| Tier | Goal | Characteristics |
| --- | --- | --- |
| **Baseline** | Initial estimate | `R×T×b`, ignores peaks — **never use as PVC capacity** |
| **Operational** | Steady-state operation | Adds measured WAL/head/compaction peaks |
| **Resilient** | Survives bursts/retention lag | Adds growth factor, volume resize delay, I/O buffer |
| **Recovery** | Snapshots/restores on same storage | Budgets extra temp restore/snapshot space per workflow |

The strongest safeguard is not a "magic multiplier", but **real observations validated across multiple operating cycles**.

## 21. Complete Problem B: Designing a 150 GiB PVC

Continuing the **200,000 series, 15s, 30d** example with **48.28 GiB** baseline blocks.

Suppose over a representative week operations measures:

| Component | Current observed peak | Forecast at 50% load growth |
| --- | ---: | ---: |
| Compressed blocks (30d) | 48.28 GiB modeled | **72.42 GiB** |
| WAL + checkpoint peak | 8 GiB lab/observed | **12 GiB** |
| `chunks_head` peak | 4 GiB lab/observed | **6 GiB** |
| Compaction extra peak | 7.3 GiB measured/estimated | **11 GiB** (rounded) |
| Filesystem/ops safety margin | — | **15 GiB** |
| **Total forecast** | — | **≈116.42 GiB** |

These WAL/head/compaction figures are **controlled calculation assumptions**, **not official Prometheus defaults**.

Calculation:

\[
D_{\mathrm{forecast}}
=72.42+12+6+11+15
=116.42\ \mathrm{GiB}.
\]

With a **150 GiB PVC**, remaining buffer at forecast load:

\[
150-116.42=33.58\ \mathrm{GiB}.
\]

### Choosing Size Retention Beyond a Blind 80%

On a 150 GiB disk, 80% is **120 GiB**, yet setting `size: 120GB` won't safely protect the disk if blocks approach 120 GiB while WAL+head+compaction also run:

```text
120 + 12 + 6 + 11 + 15 = 164 GiB > 150 GiB PVC
```

A **more conservative lab setting** is `size: 90GB` (~90 GiB):

```text
90 + 12 + 6 + 11 + 15 = 134 GiB < 150 GiB PVC
=> leaves 16 GiB headroom even if blocks hit the size limit
```

Under the assumed 50% growth, blocks need **72.42 GiB**, below the 90 GiB limit, so **average capacity** likely satisfies the full 30-day window. Still, no guarantee holds against unexpected traffic bursts, cleanup lag, or oversized compaction peaks.

**Historical SLO decision:** If keeping 30 full days is mandatory, size capacity for both retention **and** peaks, or scale/design remote storage appropriately. Never quietly shrink effective retention via a low size cap while advertising 30-day history.

## 22. Building a Capacity Sizing Worksheet Updated Weekly

A self-maintained worksheet can include:

| Field | Unit | Formula / Source |
| --- | --- | --- |
| `series_current` | count | `prometheus_tsdb_head_series` |
| `ingest_rate_avg` | samples/s | `sum(rate(prometheus_tsdb_head_samples_appended_total[6h]))` |
| `ingest_rate_peak` | samples/s | max observed over measurement window |
| `retention_days` | days | Per data contract and storage policy |
| `bytes_per_sample` | B/sample | 1–2 initially, then measured/reconciled |
| `growth_factor` | × | Projection from roadmap, deploys, traffic peaks |
| `wal_peak` | GiB | `max_over_time(wal_storage_size[7d])` or host check |
| `head_peak` | GiB | `max_over_time(head_chunks_size[7d])` |
| `compaction_extra_peak` | GiB | Logs/`df` + block size observation |
| `safety_margin` | GiB | Budget for unknowns and provisioning lead time |
| `volume_capacity` | GiB | Real PVC/filesystem size |
| `retention_size_limit` | GiB | Must sit below calculated safe bound |

### Spreadsheet Formulas

```text
seconds_in_day       = 86400
samples_in_retention = ingest_rate_avg * retention_days * 86400
block_bytes          = samples_in_retention * bytes_per_sample
block_gib            = block_bytes / (1024^3)
block_growth_gib     = block_gib * growth_factor

needed_gib = block_growth_gib
             + wal_peak_gib * growth_factor
             + head_peak_gib * growth_factor
             + compaction_extra_gib * growth_factor
             + safety_margin_gib

retention_size_limit_gib <= volume_gib - (
    wal_peak_gib * growth_factor
  + head_peak_gib * growth_factor
  + compaction_extra_gib * growth_factor
  + safety_margin_gib
)
```

This is an **illustrative worksheet**, not Prometheus internal code. Peak growth does not always scale linearly with traffic/series; replace simple `growth_factor` multipliers with multi-scenario modeling once data matures.

## 23. Three-Scenario Modeling Instead of a Single Average

| Scenario | Series / ingest | Retention | Characteristics |
| --- | --- | --- | --- |
| **Normal** | 200k series, ~13.3k samples/s | 30d | Block forecast ~48.28 GiB at 1.5 B/sample |
| **Growth** | 300k series, ~20k samples/s | 30d | Blocks ~72.42 GiB if bytes/sample holds |
| **Incident/burst** | e.g. 500k series, high churn for a few hours | 30d | WAL/head/index surge sharply; bytes/sample shifts |

### With a 500k-Series Burst at 15s Scrape

```text
500,000 / 15 ≈ 33,333 samples/s
compared to 13,333 baseline => temporary ~2.5× ingest spike
```

**Do not model all 30 days at 500k series** if the burst lasts only 3 hours; model across **piecewise time intervals**:

\[
D_{\mathrm{blocks}}\approx
\sum_i (R_i\times T_i\times b_i).
\]

Yet even a short burst drives immediate WAL/head disk spikes—which is why capacity cannot rely on monthly averages alone.

## 24. Should Remote Write Be Added to Local TSDB Storage?

Prometheus can ship samples to a remote storage system via remote write, yet:

- Ingested data is still saved in the **local TSDB** per local retention, unless running **Agent mode** or a different architecture.
- Remote-write queues, network retries, and WAL-related state carry their own costs; never assume local disk shrinks simply because remote write is enabled.
- Remote storage has its own retention and billing; never assume it is "free" on the Prometheus PVC.
- Deployments use the WAL for both replay and remote write; high queue backlogs impact performance/shipping without extending local retention.

**Never equate Prometheus Server mode with Agent mode.** Prometheus Agent manages WAL and retention purely for forwarding data, without Server mode's local compacted-block model.

### When to Move Long-Term Storage Off Local Disk?

When needing 180 days/1 year, multi-tenancy, global queries, or high durability, evaluate remote write to a long-term backend, Thanos/Mimir, or another suitable architecture. Still keep capacity planning split cleanly:

```text
Local Prometheus: head + WAL + local blocks + peaks
Remote backend:   ingest + retention + replication + object storage/query costs
```

Never claim any backend is always cheaper or more durable without benchmarking your workload and architecture.

## 25. Metrics to Reconcile Forecasts Against Real Disk Usage

| Metric / Source | Meaning | Notes |
| --- | --- | --- |
| `prometheus_tsdb_head_series` | Series currently in head | Not all historical series |
| `prometheus_tsdb_head_samples_appended_total` | Total appended samples | Counter; apply `rate` |
| `prometheus_tsdb_storage_blocks_bytes` | Bytes of loaded persistent blocks | Excludes full WAL/head/temporary files |
| `prometheus_tsdb_wal_storage_size_bytes` | WAL directory bytes | Observe checkpoints/cycles |
| `prometheus_tsdb_head_chunks_storage_size_bytes` | `chunks_head` bytes | Not equivalent to Head RAM |
| `prometheus_tsdb_compactions_failed_total` | Compaction failures count | Counter; use `increase`/`rate` |
| `prometheus_tsdb_wal_truncations_failed_total` | WAL truncation failures | Verify metric in your version |
| `prometheus_tsdb_checkpoint_creations_failed_total` | Checkpoint creation failures | Verify metric in your version |
| `node_filesystem_avail_bytes` | Available bytes on node filesystem | Filter to the **exact mount/volume** holding TSDB |
| `node_filesystem_size_bytes` | Filesystem capacity | Compare with avail; watch disk quotas |
| `kubelet_volume_stats_available_bytes` | PVC available bytes if exposed by cluster/exporter | Map exact namespace/PVC |

**Never add `prometheus_tsdb_storage_blocks_bytes` directly to `node_filesystem_*`**: one measures TSDB blocks while the other measures the entire filesystem—they are not disjoint sets. To understand total usage, use filesystem occupancy and break it down by directories.

### Useful Read-Only PromQL Set

```promql
# Samples/s at TSDB
sum(rate(prometheus_tsdb_head_samples_appended_total[5m]))

# Series count in head
prometheus_tsdb_head_series

# Persisted block size, GiB
prometheus_tsdb_storage_blocks_bytes / 1024^3

# WAL size, GiB
prometheus_tsdb_wal_storage_size_bytes / 1024^3

# Head chunks size, GiB
prometheus_tsdb_head_chunks_storage_size_bytes / 1024^3

# Any compaction failures in the last hour?
increase(prometheus_tsdb_compactions_failed_total[1h])
```

Self-monitoring metrics can vary by version or mode. Before building dashboards, check live metrics at `/metrics`; an empty expression **does not mean size 0**.

## 26. Calculating Free Percentage and Time to Full

For the filesystem holding local TSDB:

```promql
100 *
node_filesystem_avail_bytes{
  mountpoint="/var/lib/prometheus",
  fstype!~"tmpfs|overlay"
}
/
node_filesystem_size_bytes{
  mountpoint="/var/lib/prometheus",
  fstype!~"tmpfs|overlay"
}
```

**Important:** `mountpoint="/var/lib/prometheus"` is an example. In Kubernetes, Node Exporter sees **host mount paths** differing from `/prometheus` inside the Pod; PVC metrics or container filesystem telemetry may fit better.

### Estimating Consumption Rate via `predict_linear`

```promql
# Evaluation example: projected available bytes in 24h.
predict_linear(
  node_filesystem_avail_bytes{
    mountpoint="/var/lib/prometheus"
  }[6h],
  24 * 3600
)
```

**Major pitfall:** TSDB disk occupancy follows a **sawtooth** shape from compaction and retention rather than falling linearly; `predict_linear` can mispredict right before or after cleanup. Use forecasts as supplemental warnings, never the sole gauge of safety.

### When Should You Alert Early?

Aligned with your team's operational SLOs, consider alerting when:

- Available disk drops below a threshold like 15–20%.
- WAL/head peaks approach budgeted limits.
- Compaction failures or WAL checkpoint/truncation errors rise.
- Projected capacity falls below the **lead time required to provision/expand a PVC**.
- Cardinality/ingestion climbs faster than planned.

An example 15% threshold is only a starting point; small volumes with large WALs may need far higher headroom percentages.

## 27. Building a Grafana Dashboard for TSDB Capacity

Include dedicated panels for:

| Panel | Data | Interpretation |
| --- | --- | --- |
| Filesystem free % / free GiB | Node exporter/PVC metrics | **Direct signal** of disk-full risk |
| TSDB blocks bytes | `prometheus_tsdb_storage_blocks_bytes` | Compacted historical usage |
| WAL size + 24h peak | `prometheus_tsdb_wal_storage_size_bytes` | Sawtooth cycles, bursts, and truncation |
| Head chunks size | `prometheus_tsdb_head_chunks_storage_size_bytes` | On-disk head overhead |
| Head series | `prometheus_tsdb_head_series` | Cardinality |
| Ingest samples/s | `sum(rate(...appended_total[5m]))` | Main driver of storage growth |
| Compaction failures | `increase(...compactions_failed_total[1h])` | Block writing issues |
| Checkpoint/WAL failures | Counters + logs | Suspect stalled WAL truncation |
| Retention size/time config | Config/status if available | Active goals and boundaries |
| PVC resize events & deploys | Annotations | Correlate usage shifts with changes |

### Keep Time Ranges Long Enough

A 10-minute chart may catch WAL climbing and mistakenly warn disk is filling up. View at least **24–72h** to observe head/compaction cycles, plus **7–30 days** to spot genuine growth trends.

**No data is not 0 GiB.** If Prometheus fails to self-scrape, self-metric dashboards go blank; always monitor storage/Pods from an independent monitoring system or HA sibling.

## 28. Example Disk and Compaction Alerts (Adapt Labels to Real Environment)

An **illustrative** alert rule—not a drop-in file:

```yaml
groups:
  - name: prometheus-storage-capacity
    interval: 1m
    rules:
      - alert: PrometheusStorageLowFreeSpace
        expr: |
          (
            node_filesystem_avail_bytes{
              mountpoint="/var/lib/prometheus",
              fstype!~"tmpfs|overlay"
            }
            /
            node_filesystem_size_bytes{
              mountpoint="/var/lib/prometheus",
              fstype!~"tmpfs|overlay"
            }
          ) < 0.15
        for: 10m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "Prometheus volume low on space: {{ $labels.instance }}"
          description: |
            Disk available <15% on the corresponding mount.
            Check WAL/head/compaction peaks and ingestion growth.

      - alert: PrometheusTSDBCompactionFailures
        expr: |
          increase(prometheus_tsdb_compactions_failed_total[15m]) > 0
        for: 2m
        labels:
          severity: warning
          team: observability
        annotations:
          summary: "TSDB compaction failed"
```

**Before production:** replace `mountpoint`, `job`/`instance`, and labels to match reality; verify Node Exporter measures the actual PVC. On `increase` over failure counters, empty vectors can hide issues—pair with target/metric absence alerts.

### Avoid Alerting Only Against Retention Size

`retention.size=90GB` does not mean the only alarm needed is `blocks_bytes > 90GB`. Disk can still fill when WAL/head/temporary files spike. **The signal for write survivability is filesystem free space**; breaking down blocks/WAL/head explains the cause.

## 29. How Can a Blocked Compaction Worsen Disk Usage?

```mermaid
flowchart TD
    A["Compaction fails to finish"] --> B["Old blocks + temporary files linger"]
    B --> C["Disk usage climbs"]
    C --> D["WAL/checkpoint/head keep accumulating"]
    D --> E["Not enough free space for new writes"]
    E --> F["Ingestion/rules/queries risk failing"]
    F --> G["Prometheus alerts may fail to fire<br/>if Prometheus itself is impacted"]
```

In this situation:

1. **Never randomly delete WAL/chunks/blocks**.
2. Read Prometheus logs, `prometheus_tsdb_compactions_failed_total`, checkpoint failures, and filesystem I/O errors.
3. Check for **lingering temporary files** left by failed compactions; clean up strictly under a **proven safe procedure** and with snapshots/backups when needed.
4. Check whether the volume supports **online expansion** or needs a change window.
5. Investigate root cause: disk full, file permissions, corrupted blocks, slow I/O, OOM, or churn.

If Prometheus self-monitors and dies from disk full, **self-metrics stop updating**. Maintain external monitoring at the Kubernetes/host/cloud layer to alert early and detect when Prometheus itself fails.

## 30. Safe Ways to Reduce Storage Demand

| Measure | Impact | Trade-off |
| --- | --- | --- |
| Remove high-cardinality labels | Cuts series count, churn, WAL, and index | Loses dimension; requires instrumentation updates |
| Increase scrape interval 15s → 30s | Halves samples/s when series unchanged | Lower signal resolution, slower alerts |
| Drop low-value metrics via `metric_relabel_configs` | Cuts TSDB ingestion | Dropped metrics cannot be queried |
| Trim histogram buckets/labels | Cuts classic histogram series | Quantile error / SLO threshold coarseness may increase |
| Adopt native histograms properly | Typically fewer series | Composite samples carry their own size cost |
| Shorten time retention by policy | Reduces historical blocks | Limits old incident analysis; check data compliance |
| Set conservative size retention | Lowers disk-full risk | May retain fewer days than expected |
| Expand PVC / add shards | Adds capacity | Cost and operational complexity |
| Long-term remote storage | Offloads long local retention per architecture | Remote/replication cost and query complexity |

**Never expect remote write's `write_relabel_configs` to shrink local TSDB**: labels/series dropped right before remote shipping have already been stored locally. To cut local ingestion, control metric generation or `metric_relabel_configs` **prior to local ingest**.

### Changing Intervals Is Not Free

Raising scrape intervals from 15s to 60s cuts samples/s roughly 4×, yet makes detecting 30s incidents harder or less accurate, and `rate(...[1m])` windows may lack samples. Adjust SLOs and alerting windows in tandem.

## 31. Size Retention Does Not Trim Disk Byte-by-Byte

Real-world behaviors:

- Prometheus removes **whole old blocks**, never shaving 10% off a block just to hit an exact byte figure.
- With dual policies, size can purge history prior to the time threshold.
- During compaction, **sources and output coexist**, temporarily pushing total disk above `retention.size`.
- WAL/head still require working space; they cannot be purged like historical blocks.
- Cleanup runs periodically, not as synchronous disk quota enforcement.
- Local snapshots/backups on the same volume consume additional disk.

### Boundaries of a Storage Solution

**Retention config does not replace Linux filesystem quotas, PVC capacity, and free-space alerts.** Treat `retention.size` as a **history-budget policy**, and disk size/headroom as **real operational capacity**.

## 32. Inspecting Actual Configuration Without Guessing Your Running Version

Verification sources:

```bash
# Validate intended config syntax (does not reload)
promtool check config ./prometheus.yml

# Inspect runtime build info on an authorized server
curl -fsS 'http://127.0.0.1:9090/api/v1/status/buildinfo'

# Inspect status config if permitted (may expose sensitive details)
curl -fsS 'http://127.0.0.1:9090/api/v1/status/config'
```

**Never paste full configs into public chats/tickets**: they may contain internal paths, endpoints, or secrets (masked or partially unmasked depending on version).

When using Prometheus Operator or Helm, retention may live in CRDs/values rather than directly edited `prometheus.yml`. **This lesson does not read or edit another repo's CRDs**; consult docs for your deployed Operator version.

### Confirm These Details

1. Prometheus version and whether running server mode or agent mode.
2. `--storage.tsdb.path` and real volume mount.
3. Whether retention is set in `global.storage.tsdb.retention` or CLI flags.
4. Time/size limits and precedence when both exist.
5. TSDB head/WAL compression behavior.
6. Available volume capacity and expansion capability.

## 33. Read-Only Lab: Measuring a Running Prometheus Server

**Scope:** test or production environment with **read-only access**. Never modify retention, trigger cleanup/deletes, restart, or send signals.

### Step 1 — Verify Metrics Exist

In Prometheus UI, run:

```promql
prometheus_tsdb_head_series
prometheus_tsdb_storage_blocks_bytes
prometheus_tsdb_wal_storage_size_bytes
prometheus_tsdb_head_chunks_storage_size_bytes
```

If any query returns empty, never substitute 0; inspect version, permissions, and self-scrape config.

### Step 2 — Read Ingest Rate

```promql
sum(rate(prometheus_tsdb_head_samples_appended_total[5m]))
```

Record 24h `R_avg` and 7d window peak. Never size a full month from a single quiet-hour sample.

### Step 3 — Record WAL/Head Peaks

```promql
max_over_time(prometheus_tsdb_wal_storage_size_bytes[24h])
max_over_time(prometheus_tsdb_head_chunks_storage_size_bytes[24h])
```

Repeat over 7d if retention covers it, adjusting subquery step to avoid overloading the server.

### Step 4 — Measure Real Disk

On an authorized node/container (read-only commands):

```bash
df -h /prometheus
du -sh /prometheus/wal /prometheus/chunks_head
du -sh /prometheus
```

**Results may differ from TSDB self-metrics** due to non-TSDB files on the filesystem, block allocation vs. logical byte accounting, retention cleanup lag, or mount path differences.

### Step 5 — Calculate Storage From Formula

Fill in:

```text
R_avg = ... samples/s
T = ... days
b = ... B/sample (assumed or measured)
D_blocks = R_avg × T × 86400 × b / 1024^3 GiB
W_peak = ... GiB
H_peak = ... GiB
C_peak = ... GiB
Safety = ... GiB
PVC_needed = D_blocks + W_peak + H_peak + C_peak + Safety
```

### Step 6 — Reconcile Results

Tabulate gaps between forecast and actuals, explaining via churn, histograms, overhead, bursts, and retention policy. If the forecast turns out significantly higher than current usage, **do not** immediately downsize the PVC; observe across multiple cycles and verify backup/restore space needs.

## 34. Scenario Lab: 3-Day Compaction Peak

Suppose:

```text
30d block storage = 48.28 GiB
30d retention => typical max compacted block span <= 3d
Relatively steady ingest/bytes
=> rough 3d block ≈ 48.28 × 3 / 30 = 4.83 GiB
```

With input blocks totaling 4.9 GiB and a compacted output block of 4.6 GiB:

```text
Before compaction: 4.9 GiB for source blocks
During compaction: 4.9 + 4.6 = 9.5 GiB
After compaction:  4.6 GiB for output
Extra peak:        4.6 GiB
```

### Three Analytical Questions

1. If the filesystem has **3 GiB** left, is that enough for the 4.6 GiB output? **No**.
2. If size retention is set to 80% of volume, is it guaranteed to fit? **No**; it still depends on WAL/head/compaction/free space.
3. Should you immediately delete source blocks with `rm` before compaction finishes? **No**, that risks corrupting data.

**This is an illustrative numeric exercise**, not a fixed Prometheus block size. Measure real block/temporary peaks using TSDB stats, logs, and filesystem metrics, especially around compaction windows.

## 35. Runbook: Free Disk Dropping Rapidly While Prometheus Still Serves Queries

**Goal:** identify the growth source before writes fail and lose data.

1. **Verify exact volume**: which PVC/host mount holds `--storage.tsdb.path`?
2. **Check free bytes/inodes**: `df -h`, `df -i`; critically low space stops writes.
3. **Check ingest rate and series**: any traffic burst, classic histogram bucket jump, or label churn?
4. **Compare WAL/head peaks** against 24h/7d patterns; is a checkpoint/truncation cycle due soon?
5. **Check compaction failures/logs**; are temporary compaction outputs lingering?
6. **Check retention policy**: size/time limits, whole-block pruning behavior, cleanup lag.
7. **Check snapshots/backups** on the same mount, or non-TSDB files consuming space.
8. **Estimate remaining runway** from current free space and growth trend, keeping sawtooth dynamics in mind.
9. **Prioritize expanding capacity or curbing ingestion under change control**, never deleting active WAL files.
10. **Verify post-action**: ingestion healthy, free disk stably recovered, compactions succeeding, Grafana/alerts intact.

### Actions Never to Take Without a Runbook and Backup

- `rm -rf /prometheus/wal` or `chunks_head`.
- Manually deleting ULID block directories while Prometheus runs.
- Calling TSDB admin `delete_series` for "instant relief", as it creates tombstones without immediate disk reclamation.
- Shutting down all production scraping to save disk without evaluating on-call/SLO impact.
- Slashing retention below compliance/audit mandates without formal decision.
- Hot-copying a live writing filesystem assuming a consistent backup.

## 36. Runbook: Large WAL and Slow Prometheus Restarts

**Symptom:** WAL size swells, Prometheus replays slowly after restart, `/-/ready` returns 503 for a long time.

### Investigation Steps

1. Measure WAL peak, checkpoints, and samples/s; compare against historical peaks.
2. Check last successful compaction, WAL checkpoint/truncation failures, and disk I/O.
3. Inspect head cardinality, churn, and new metric labels introduced after deploys.
4. Verify a compatible filesystem (local/POSIX), not unsupported NFS/EFS per docs.
5. Read WAL replay logs, corruption warnings, and startup timing.
6. Ensure Kubernetes `startupProbe` allows enough time for WAL replay so liveness doesn't crash-loop it.
7. If corruption repair is needed, follow backup/restore procedures and approved data-loss tolerances.

### A Large WAL Is Not Necessarily an Error

On high-ingest Prometheus servers, the WAL holds at least ~two hours of raw data and can legitimately grow far larger than 384 MiB. **Judge against baseline peaks and failure/lag metrics**, not an arbitrary "WAL > 1 GiB means broken" rule.

## 37. Common Calculation Mistakes

| False claim | Why it is wrong | Correct practice |
| --- | --- | --- |
| "30d × samples/s × 1.5B is enough for the PVC" | Omits WAL/head/compaction | Add peaks + safety margin |
| "WAL is also only 1–2 B/sample" | Raw WAL compresses far less than blocks | Use measured WAL bytes, not block ratios |
| "3 segments = WAL always 384 MiB" | High-ingest retains more segments | Track peaks across cycles |
| "Size retention at 100% of volume is safe" | Compaction needs output space and WAL keeps growing | Leave headroom and verify worst case |
| "`retention.time=30d` guarantees exact 30 days" | Block granularity and size limits can trim | Monitor oldest sample / time coverage |
| "Compaction uses at most 10% of PVC" | 10% is the **block time span** | Forecast real output block bytes |
| "WAL growing for 1h means checkpoint broken" | WAL follows multi-hour sawtooth cycles | Compare across cycles + failure metrics |
| "`head_series` equals samples/s" | Series count ≠ sample rate | Use `rate(head_samples_appended_total)` |
| "`sum(scrape_samples_scraped)` equals actual ingest" | Drops/rejects/failed scrapes differ | Read TSDB append counter |
| "Dropping remote-write labels shrinks local TSDB" | Local ingestion already happened | Apply metric relabeling pre-ingest |
| "`df` equals `blocks_bytes` metric" | `df` counts all filesystem files | Reconcile `du`, WAL/head/blocks |
| "Local snapshots cost zero space" | Snapshots/copies can consume disk | Budget separately or store backups off-node |
| "No query data means delete the WAL" | Could be I/O, RAM, corruption, mount | Diagnose and back up first |
| "1 native histogram series = 1 float sample" | Composite samples are larger | Benchmark bytes/ingest and query cost |
| "`size: 90GB` means 90×10⁹ B" | Prometheus size units use powers of two | Follow docs and convert in GiB |

## 38. Calculation Exercises and Answers

### Exercise 1 — Samples per Second

**Prompt:** 120,000 series scraped every 20s. Estimate ingestion rate if every series yields one sample per scrape.

**Answer:** `120000 / 20 = 6000 samples/s`. This is baseline; self-metrics may differ due to rejects, missing samples, or dynamic series.

### Exercise 2 — Compressed Block Size for 15 Days

**Prompt:** 6,000 samples/s, 15d, 1.5 B/sample.

**Answer:**

```text
15d = 15 × 86400 = 1,296,000s
Samples = 6,000 × 1,296,000 = 7,776,000,000
Bytes = 7,776,000,000 × 1.5 = 11,664,000,000
GiB ≈ 10.86
```

This **excludes** WAL/head/compaction.

### Exercise 3 — Compression Range

**Prompt:** 34.56 billion samples, compressed at 1–2 B/sample.

**Answer:** Roughly **32.19–64.37 GiB** of compressed blocks; 1.5 B/sample midpoint ≈ 48.28 GiB.

### Exercise 4 — Minimum WAL

**Prompt:** Why shouldn't you budget WAL at exactly 3×128 MiB?

**Answer:** Three segments is a structural floor; WAL also scales with ~2 hours of raw ingestion, checkpoints, and peaks requiring more segments. Always measure observed peaks.

### Exercise 5 — 80% Size Retention

**Prompt:** 150 GiB PVC; what is 80%?

**Answer:** **120 GiB**. This is a reference ceiling, not guaranteed safe if WAL/head/compaction are very large.

### Exercise 6 — Checking PVC Worst Case

**Prompt:** Blocks limit = 90 GiB, WAL = 12 GiB, head = 6 GiB, extra compaction = 11 GiB, margin = 15 GiB, PVC = 150 GiB.

**Answer:** Total 134 GiB, leaving **16 GiB** under the conservative model. Larger-than-projected peaks can still exhaust space.

### Exercise 7 — 50% Traffic Growth

**Prompt:** Baseline blocks 48.28 GiB, growth factor 1.5, bytes/sample unchanged.

**Answer:** ≈ **72.42 GiB**. Do not assume WAL/head scale by the exact same factor if churn or encoding shifts.

### Exercise 8 — 3-Day Compaction Block

**Prompt:** 30d retention, 48.28 GiB compressed blocks, steady ingest. Rough size of a max 3-day block?

**Answer:** Basic model `48.28 × 3 / 30 = 4.828 GiB`. Not a hard byte bound.

### Exercise 9 — Compaction Output Peak

**Prompt:** Source blocks 4.9 GiB, output 4.6 GiB.

**Answer:** During output writing, roughly **9.5 GiB** can coexist. Extra peak ≈ 4.6 GiB.

### Exercise 10 — 30d Retention + 90 GiB Size

**Prompt:** 30d requires 105 GiB of compressed blocks; size limit is 90 GiB.

**Answer:** Size policy deletes old blocks before 30d. You cannot promise a 30-day history SLO.

### Exercise 11 — Series vs. Samples/s

**Prompt:** Head series doubles while samples/s barely moves. Is that contradictory?

**Answer:** Not necessarily. Many series may exist/be stale without new samples, or intervals differ. Measure both accepted sample rate and churn.

### Exercise 12 — Disk Full Despite 80% `retention.size`

**Answer:** WAL/head, compaction source+output, checkpoints, retention cleanup lag, snapshots, or external files consumed the buffer. Check `df`/`du` and component metrics.

### Exercise 13 — Why Not Delete WAL Immediately?

**Answer:** WAL recovers unpersisted head state. Deleting it risks data loss and broken startups; only use recovery procedures with backups and assessed data loss.

### Exercise 14 — Changing Scrape Interval

**Prompt:** Keeping series constant, switch 15s → 30s. How does block growth change?

**Answer:** Drops roughly by half assuming regular per-scrape samples, though alerting resolution decreases and bytes/sample may shift.

### Exercise 15 — WAL and Remote Write

**Prompt:** Enabling remote write to a long-term backend drops local TSDB to 0?

**Answer:** No. In Prometheus server mode, local TSDB still retains data per local retention; external backends carry separate costs. Agent mode uses a different storage model.

### Exercise 16 — FS Metrics Wrong Mount

**Prompt:** `node_filesystem_avail_bytes{mountpoint="/prometheus"}` returns empty in a Pod.

**Answer:** Node Exporter observes host paths or different PVC mounts; map to the exact filesystem/volume. Never force an empty vector to 0 bytes.

### Exercise 17 — Checkpoint Sawtooth

**Prompt:** WAL grows for 90 minutes then drops sharply. Is it definitely an error?

**Answer:** No. That can be a normal checkpoint/truncation cycle. Check failure counters, logs, and longer-term patterns.

### Exercise 18 — Long Retention on Unsupported Filesystem

**Prompt:** Place TSDB on NFS/EFS to scale storage easily?

**Answer:** Prometheus docs warn NFS/EFS are unsupported for local TSDB due to POSIX/corruption risks. Prefer suitable local/POSIX filesystems; adopt dedicated remote/object storage architectures for scaling and HA.

## 39. Pre-Approval Checklist for Storage Plans

1. Know whether Prometheus runs in **server mode or agent mode**?
2. `--storage.tsdb.path` points to the actual volume/PVC without confusing container vs. host paths?
3. Defined the **retention SLO** in days, plus time/size policies?
4. Measured accepted ingested samples/s via self-metrics rather than series count alone?
5. Accounted for both average rate and peaks/bursts over time?
6. Forecasted series/cardinality growth from labels, deployments, and histogram buckets?
7. Measured real compressed bytes/sample, or clearly stated the 1–2 B/sample assumption range?
8. Converted **bytes/GB/GiB** and Prometheus size retention units accurately?
9. Separated compressed blocks from WAL/head in projections?
10. Accounted for WAL minimum three segments and holding over two hours of raw data?
11. Measured `max_over_time(wal_storage_size_bytes[24h/7d])`?
12. Accounted for checkpoint/truncate sawtooth peaks?
13. Measured `chunks_head` peaks separately without confusing with Head RAM?
14. Budgeted extra compaction output blocks before source deletion?
15. Understood max block span **10% retention or 31d** is duration, not a disk bound?
16. Accounted for whole-block retention cleanup and lag?
17. If setting size retention, checked the **≤ 80–85% of disk** guideline?
18. Verified **blocks limit + WAL + head + compaction + ops margin < PVC**?
19. With PVC filling up, is resize lead time sufficient before ingestion errors?
20. Monitoring **real filesystem free bytes** on the exact mount, not just `prometheus_tsdb_storage_blocks_bytes`?
21. Alerts exist for compaction failures, WAL checkpoint failures, and telemetry absence?
22. External meta-monitoring watches when Prometheus dies from full disk?
23. Checked `df -i` for inode exhaustion even when free bytes remain?
24. Verified retention config syntax supported by your **running version** (YAML fields vs. deprecated flags)?
25. Validated with `promtool check config` before changing policies?
26. Assigned owner, change record, backups, and rollback if retention falls short?
27. Avoided using TSDB admin deletes as a "disk cleanup shortcut" without planning?
28. Never deleted active WAL/chunks/head/blocks via shell?
29. Modeled separate snapshot/backup space if backups share the filesystem?
30. Checked remote-write queues/backlogs and long-term architecture when extending retention?
31. Adjusted alerting windows if increasing scrape intervals to save disk?
32. Verified filesystem supports POSIX and avoided NFS/EFS for local TSDB?
33. Re-measured 24h/7d post-rollout and updated the sizing worksheet?
34. Capable of expanding capacity/sharding if traffic exceeds planned peaks?
35. Verified sample completeness after any disk incident to assess SLO/alert impact?

**Summary:** To size TSDB accurately, start with `samples/s × retention_seconds × bytes/sample` for **compressed blocks**, then **add WAL, checkpoints, `chunks_head`, temporary compaction output, cleanup lag, and operational safety margin**. Prometheus retains at least three ~128 MB WAL segments, compacts historical blocks from ~2-hour windows, and compaction can temporarily push disk past size retention. The **80–85% max size retention** rule is only a starting baseline; measure your **workload's real peaks**, monitor real free space, and plan for growth. A solid plan not only keeps enough days of data, it keeps Prometheus **ingesting samples and evaluating alerts** right through peak WAL/checkpoint/compaction cycles.

### Official Documentation and Verification Sources

- [Prometheus – Storage: on-disk layout, WAL, compaction, retention, and sizing](https://prometheus.io/docs/prometheus/latest/storage/)
- [Prometheus – Configuration: global.storage.tsdb.retention](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
- [Prometheus – Command-line flags: storage.tsdb](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/)
- [Prometheus – TSDB format](https://prometheus.io/docs/prometheus/latest/storage/#on-disk-layout)
- [Prometheus – Metric and label naming / cardinality](https://prometheus.io/docs/practices/naming/)
- [Prometheus – Instrumentation best practices](https://prometheus.io/docs/practices/instrumentation/)
- [Prometheus – Histograms and summaries](https://prometheus.io/docs/practices/histograms/)
- [Prometheus – Recording rules](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
- [Prometheus – Alerting rules](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)
- [Prometheus – Security model and admin APIs](https://prometheus.io/docs/operating/security/)
- [Kubernetes – Persistent Volumes and resize behavior](https://kubernetes.io/docs/concepts/storage/persistent-volumes/)
