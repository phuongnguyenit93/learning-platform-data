# WAL Recovery After a Process Restart

## Lesson Objectives

Prometheus stores time series in a local TSDB. The newest samples not yet finalized into historical blocks require a mechanism to **recover after an unexpected process termination**. The primary mechanism is the **Write-Ahead Log (WAL)**: writing the necessary records before considering a data update complete, then using them to rebuild recent data on restart.

In this lesson, we observe the flow from **scrape → TSDB head → WAL/checkpoint → restart → replay → ready**, distinguishing what is protected, what still risks loss, and how to inspect without destructively altering storage.

This lesson belongs to the **TSDB** chapter of the `OBSERVABILITY_METRICS_PROMETHEUS` module, supporting Prometheus operations from scrape and discovery/relabeling through PromQL, rules, storage, Grafana, and performance/cardinality handling.

After this lesson, you will be able to:

1. Explain why the **TSDB head** needs a WAL even though Prometheus already has blocks on disk.
2. Recognize `wal/`, `checkpoint.*`, `chunks_head/`, and ULID-named block directories.
3. Describe WAL replay after restart, including restoring series identities, samples, and other records by format/version.
4. Distinguish **healthy**, **ready**, replay completion, and **active scraping**.
5. Read `GET /api/v1/status/walreplay`, startup log lines, and related self-metrics.
6. Measure/investigate slow startups caused by WAL size, disk I/O, cardinality, filesystem errors, or incompatible versions.
7. Distinguish graceful restarts, crashes, persistent-volume loss, corrupt WAL, and remote-write backlogs.
8. Verify counter/series continuity before and after restart, avoiding misinterpretations from `rate()`, staleness, and query lookback.
9. Follow a safe recovery workflow: **halt mutating actions, preserve evidence, perform controlled backup/restore, and never delete the WAL arbitrarily**.
10. Complete exercises, readiness checklists, and data verification steps.

**Central thesis:** The WAL enables Prometheus to **reconstruct the TSDB head after a restart**, but it is not a backup mechanism or a guarantee of "never losing a sample" across every hardware, filesystem, storage config, or human-error failure.

## 1. Why Does the TSDB Head Need a Recovery Mechanism?

### 1.1. Data Lifecycle from Scrape to Block

An application exposes:

~~~text
http_requests_total{job="checkout",instance="app-1:8080",code="200"} 12000
http_requests_total{job="checkout",instance="app-1:8080",code="500"} 80
~~~

Prometheus scrapes samples on `scrape_interval`, identifies a time series by **metric name and complete labelset**, and appends the sample into TSDB.

Recent data is kept in the **head** to serve near-real-time queries. Portions may already sit in memory-mapped chunks on disk, yet the head is not yet a finalized historical block (completed index/chunks/metadata). Prometheus periodically cuts persisted blocks and compacts them.

If it relied solely on RAM, a process crash would lose all unpersisted samples. Therefore, TSDB writes the required records to the **WAL** so they can be replayed when opening the database.

~~~mermaid
flowchart LR
  A["Application / Exporter"] --> B["Prometheus scrape"]
  B --> C["TSDB append"]
  C --> D["TSDB head<br/>active series/chunks"]
  C --> E["WAL segments<br/>write-ahead records"]
  D --> F["Periodic block cut / compaction"]
  F --> G["Persisted TSDB blocks"]
  E --> H["Startup WAL replay"]
  H --> I["Reconstructed head"]
  I --> J["Ready, query, scrape"]
~~~

This diagram is conceptual; actual execution also loads snapshots/checkpoints, memory-mapped head chunks, and performs other initialization steps. **WAL replay does not rebuild all data already stored in persisted blocks from scratch.**

### 1.2. Distinguishing Head, WAL, and Block

| Component | Contents / Role | On restart |
|---|---|---|
| **TSDB head** | Time series and recent samples, backed by in-memory and on-disk structures | State must be restored to resume querying and ingestion |
| **WAL** | Records providing durability/replay for data not yet finalized into blocks | Still-needed portions are read/replayed |
| **Checkpoint** | Condensed state from older WAL portions created during checkpoint/truncation | Acts as an appropriate starting point for replay instead of replaying all history |
| **`chunks_head/`** | On-disk head chunks that can be memory-mapped | Loaded/recovered alongside metadata/WAL depending on implementation |
| **Persisted TSDB blocks** | Blocks containing index, chunks, and metadata for closed time ranges | Opened as historical data; blocks are not "replayed like WAL" |
| **Remote storage** | External backend via remote write/read or other mechanism | Has its own durability/recovery workflow; does not directly replace local WAL |

**Do not confuse:** `wal/` holds the **recovery log**, not "a compressed block directory" or the sole historical database. An uncompacted WAL file can occupy more space than compacted data.

### 1.3. Example of Power Loss Between Compactions

Suppose:

- 09:00–10:00: the application sends samples; data resides in the head.
- 10:05: the host loses power abruptly.
- 10:10: the host boots with the old TSDB volume intact.
- Prometheus opens the database, processes checkpoints/head chunks, and replays the necessary WAL segments.
- Once TSDB is ready, durably written samples reappear in queries and scraping resumes.

**Conditions:** The right volume is mounted, WAL/chunks are not severely corrupted, versions are compatible, the filesystem honors required storage semantics, and records were durably flushed. Samples still in network queues, exporters, or incomplete appends/syncs may not be recoverable.

If the **persistent volume is completely lost**, the WAL is lost with it; restarting on an empty volume cannot replay old data. That situation requires backup/restore or a remote backend, not "waiting longer for replay".

## 2. Storage Layout: Identifying the WAL on Disk

### 2.1. Example Data Directory

~~~text
/prometheus-data/
├── 01J...BLOCK_A/
│   ├── chunks/
│   ├── index
│   ├── meta.json
│   └── tombstones
├── 01J...BLOCK_B/
│   ├── chunks/
│   ├── index
│   └── meta.json
├── chunks_head/
│   └── 000001
├── wal/
│   ├── 000000052
│   ├── 000000053
│   ├── 000000054
│   └── checkpoint.00000051/
│       └── 00000000
└── lock
~~~

This is an **illustrative layout**, not a mandatory file list for every version or moment. A newly installed Prometheus might not yet have persisted blocks, checkpoints, or `chunks_head`; lock/segment names and file counts may vary.

According to current Prometheus storage documentation:

- The WAL resides in the `wal` directory inside the TSDB path.
- The WAL is typically split into **128 MB segments**.
- Prometheus keeps **at least three WAL files**, and high-ingestion systems may retain more to cover the required WAL data window.
- Data is organized into base persisted blocks of roughly **2 hours**, which can later be compacted into larger blocks.
- Raw WAL records can occupy **more disk space** than compressed blocks.

These numbers describe common defaults/design traits, **not a fixed per-system capacity contract** or advice to manually alter segment counts.

### 2.2. Series Records and Sample Records

A sample such as:

~~~text
http_requests_total{job="checkout",instance="app-1:8080"} 12345 @T
~~~

cannot be reconstructed from the number 12345 alone: it needs the **series and labelset identity**. The WAL format supports records for series metadata and samples, as well as other records depending on version/features (e.g., exemplars, histograms, and newer record types).

Replay conceptually:

1. Restores the mapping between series references and label identities.
2. Applies samples and records still needed by the head.
3. Respects ordering/validity checks, checkpointed/compacted bounds, and on-disk state.
4. Rebuilds the head's query and append capabilities upon completion.

There is no need to decode the WAL manually during normal operations. Segments use a **binary format**, not CSV or plain text; running `cat wal/000000054` produces no meaningful text and can scramble your terminal.

### 2.3. A Checkpoint Is Not a "Complete TSDB Backup"

When Prometheus creates a checkpoint to clean up older segments no longer needed, data required for replay is saved in condensed form under `checkpoint.*`, and corresponding segments can be truncated.

**A checkpoint does not mean**:

- All retention data is independently backed up.
- You can delete all WAL segments after the checkpoint.
- You can copy a checkpoint alone to spin up a new TSDB with full history.
- You can manually rename a checkpoint or renumber WAL segments to "skip a damaged section".

Prometheus requires **checkpoint + remaining WAL + head chunks + persisted blocks** together, matching the running TSDB format and version. Deleting or moving any piece without understanding dependencies can lose data or prevent the server from starting.

## 3. Restart Process and WAL Replay

### 3.1. Conceptual Phases

~~~mermaid
flowchart TD
  A["Process starts with TSDB path"] --> B{"Storage path usable?<br/>lock / permissions / disk"}
  B -- "No" --> E["Startup error; preserve evidence"]
  B -- "Yes" --> C["Open persisted blocks & metadata"]
  C --> D["Load head snapshot / m-mapped chunks<br/>if present and supported"]
  D --> F["Read checkpoint if applicable"]
  F --> G["Replay needed WAL segments / records"]
  G --> H{"Replay successful?"}
  H -- "No" --> E
  H -- "Yes" --> I["Initialize ingestion, rules & web services"]
  I --> J["Ready; continue scrape & queries"]
~~~

This flow is for learning and does not claim exact goroutine ordering or identical log lines across every version. Some steps may be reordered or conditional depending on implementation.

### 3.2. Opening TSDB at the Same Data Path

Prometheus normally receives its data path via startup flag/config related to `storage.tsdb.path`. If the new run uses a **different path or volume**, the server can start with an empty TSDB without reporting WAL corruption.

Always verify three things:

- Is the process running in **TSDB server mode** or another mode (e.g., Agent mode with different WAL/retention semantics)?
- Does the actual data directory point to the **old persistent volume** or a fresh data area?
- Were UID/GID, ownership, and permissions preserved across the restart/rollout?

"Process ready yet no history visible" does not necessarily mean WAL replay failed; the wrong volume may have been mounted.

### 3.3. Reading Checkpoints and Remaining WAL Segments

Before replaying, Prometheus locates head state already persisted on disk and the appropriate starting point in the WAL. If a valid checkpoint exists, it shortens the work compared to scanning all old segments.

In logs, you may see messages such as:

~~~text
Replaying on-disk memory mappable chunks if any
On-disk memory mappable chunks replay completed
Replaying WAL, this may take a while
WAL checkpoint loaded
WAL segment loaded
WAL replay completed
~~~

**Do not assume all lines always appear** or in identical order across releases. Some systems have no checkpoint; phases can finish very quickly, and wording varies across versions.

### 3.4. Rebuilding Head and Returning to Service

Once replay and subsystem initialization finish, the process reaches readiness and resumes scraping. At that point:

- Recovered samples can be queried over the ranges retained in TSDB.
- Recovered raw Counters **do not necessarily increase monotonically** if the exporter also restarted/reset its Counter.
- Some time series may be stale/absent during the Prometheus downtime gap.
- Rate/alerting rules may need additional new data if windows lack enough samples.
- Remote write may need to drain/resync its queue, which has its own backlog state.

**Replay completion does not automatically mean all targets, dashboards, and alerts are back to normal.** Check the downstream layers as well.

## 4. Observing WAL Replay via HTTP API

### 4.1. Endpoint Available Even Before Ready

Prometheus exposes:

~~~text
GET /api/v1/status/walreplay
~~~

This is a **read-only status endpoint**; it does not trigger replay. According to Prometheus docs, it is served **before the server is marked ready** to track WAL replay progress during startup.

Lab request example:

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/walreplay
~~~

Response uses the standard envelope:

~~~json
{
  "status": "success",
  "data": {
    "state": "in progress"
  }
}
~~~

The JSON above is a **shortened example**, not a claim of every field returned by the server. Official docs also mention the number of segments read, total to replay, and progress; however, **field names between the prose description and JSON examples in the docs are not completely consistent** (some versions mention `read/total/progress` in text while examples show `min/max/current`). Inspect the live response for your specific version before parsing numeric fields in scripts.

### 4.2. Primary States

| `data.state` | Meaning | Operational interpretation |
|---|---|---|
| `waiting` | WAL replay has not started | Process may be in another startup phase |
| `in progress` | WAL replay is running | Do not treat TSDB as fully recovered yet |
| `done` | WAL replay finished | Still verify readiness and scrape/query paths |
| Missing field/endpoint | Unsupported, different schema, proxy error, or process listener not up | Check HTTP status, build version, and logs |

Do not read `waiting` once and conclude replay is stuck. Observe **elapsed time, startup logs, and changes in progress indicators**.

### 4.3. Selective Reading with `curl` and `jq`

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/walreplay \
  | jq -r '.data.state // "unknown"'
~~~

To inspect the actual schema in an authorized lab:

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/walreplay \
  | jq '.data'
~~~

To extract a percentage **only when the schema has that field**:

~~~bash
curl -fsS http://127.0.0.1:9090/api/v1/status/walreplay \
  | jq '.data | {state, progress: (.progress // null)}'
~~~

An output of `progress=null` does not prove replay is at 0%; it may simply mean the server does not emit a `progress` field. **Do not compute `current/max` as a percentage** without knowing the exact field semantics for that version.

### 4.4. PowerShell 5.1

~~~powershell
$base = 'http://127.0.0.1:9090'
$wal = Invoke-RestMethod -Uri "$base/api/v1/status/walreplay" -Method Get
$wal.status
$wal.data.state
$wal.data
~~~

You can check the version:

~~~powershell
$build = Invoke-RestMethod -Uri "$base/api/v1/status/buildinfo" -Method Get
$build.data.version
$build.data.revision
~~~

On Windows PowerShell, `curl` may alias `Invoke-WebRequest`; use `Invoke-RestMethod` or `curl.exe` as appropriate. In production scripts, explicitly handle connection errors, HTTP 4xx/5xx responses, and invalid JSON.

### 4.5. The Endpoint Does Not Replace Prometheus Logs

The replay API shows **current state**, whereas logs reveal:

- Which block or checkpoint is currently opening.
- Which segment was processed last.
- Duration of each mmap chunks/checkpoint/WAL phase.
- Whether checksum/CRC/corruption or disk read errors occurred.
- Whether the process is crash-looping repeatedly.
- Permission errors, disk-full conditions, or I/O timeouts.

When the API is unavailable while the process is starting, logs and orchestrator events are often the primary source for pinpointing where startup failed.

## 5. Healthy, Ready, and "Recovery Complete" Are Three Different Concepts

### 5.1. Two Management Endpoints

~~~bash
curl -i http://127.0.0.1:9090/-/healthy
curl -i http://127.0.0.1:9090/-/ready
~~~

- `/-/healthy`: liveness/health endpoint for the HTTP server; an HTTP 200 mostly means Prometheus can answer health checks.
- `/-/ready`: readiness endpoint; HTTP 200 indicates Prometheus is marked ready to serve queries.
- `/api/v1/status/walreplay`: WAL replay status during startup, even before readiness is reached.

**Important:** Never equate `healthy=200` with "WAL replay is finished" or "all targets are up".

### 5.2. A Typical Timeline

| Illustrative time | Health | Ready | WAL state | Explanation |
|---|---|---|---|---|
| 10:00:00 | May be unreachable | Unreachable | Unreachable | Process still initializing listener |
| 10:00:05 | 200 | 503 | `waiting`/`in progress` | HTTP alive but TSDB not yet query-ready |
| 10:01:40 | 200 | 503 | `done` | Replay done but other startup phases still running |
| 10:01:45 | 200 | 200 | `done` | Process ready; begin checking ingestion |
| 10:02:30 | 200 | 200 | `done` | Only now can post-recovery scrape cycles be verified |

These states and timings are a **hypothetical scenario**; there is no guarantee every release has a visible gap between `done` and `ready`. Observe the live process.

### 5.3. Checks After Readiness

Do not stop at `/-/ready`. Run:

~~~promql
up{job="checkout"}
~~~

~~~promql
prometheus_tsdb_head_series
~~~

~~~promql
rate(http_requests_total{job="checkout"}[5m])
~~~

Immediately after restart:

- `up` may not yet have a new sample if the next scrape tick has not arrived.
- `rate(...[5m])` may be empty due to fewer than two samples in the window, or reflect a window containing the downtime gap.
- `prometheus_tsdb_head_series` requires Prometheus self-scraping to appear in PromQL; if self-scrape is not configured, it will not appear in query results.
- Alerting/recording rules may not yet have enough data to confirm all dependencies recovered.

Do not use an empty PromQL panel right after readiness to conclude WAL replay lost all data; inspect raw counters and timestamps before and after the restart.

### 5.4. Kubernetes Probes and Rollouts

In Kubernetes, readiness probes should reflect actual serving readiness, while liveness/startup probes must avoid **repeatedly killing a process performing valid replay**. Killing the server before WAL replay completes causes a restart loop that prolongs the outage.

Notes:

- Use a `startupProbe` or configure appropriate thresholds allowing longer startup when TSDB is large.
- Do not set overly aggressive `livenessProbe` timeouts when a legitimate restart requires lengthy replay.
- Readiness can use `/-/ready`; liveness can use `/-/healthy` or follow the active chart/operator recommendation.
- Probe settings must be validated against real WAL volume and cardinality, not tiny lab timings.
- Target the right port/path and account for any reverse proxy.

These are general Kubernetes principles; `failureThreshold` and `periodSeconds` must be sized per system, with no single fixed numbers valid everywhere.

## 6. Reading Startup Logs to Identify Slow Phases

### 6.1. Sample Log Lines and Meanings

~~~text
Replaying on-disk memory mappable chunks if any
On-disk memory mappable chunks replay completed
Replaying WAL, this may take a while
WAL checkpoint loaded
WAL segment loaded
WAL replay completed
TSDB started
Server is ready to receive web requests.
~~~

These messages appear in many Prometheus releases, though **exact wording, order, JSON/logfmt fields, and verbosity can vary**. They are investigation milestones, not a stable machine-readable API.

| Log marker | What to verify |
|---|---|
| `Replaying on-disk memory mappable chunks` | Whether `chunks_head` exists to load; how long it takes |
| `WAL checkpoint loaded` | Whether a valid checkpoint was found and recognized |
| `WAL segment loaded` | Segment index/max, progress, and read errors |
| `WAL replay completed` | Total duration and per-phase breakdown if logged |
| `TSDB started` | Whether storage opened at the expected path |
| `Server is ready...` | Indicates startup passed HTTP server readiness |
| `Corruption / repair / error` | Recovery encountered errors, potential data loss, or requires intervention |

### 6.2. Inspecting Logs by Environment

**Systemd:**

~~~bash
journalctl -u prometheus --since '2026-12-06 09:00:00' --no-pager
~~~

**Docker:**

~~~bash
docker logs --since 30m prometheus
~~~

**Kubernetes:**

~~~bash
kubectl logs -n observability deploy/prometheus --since=30m
~~~

Names like `prometheus`, namespace `observability`, and deployment are **examples**. For real StatefulSets/HA pods, select the exact pod/container. If a container just restarted, you may need `kubectl logs --previous` for that container; looking only at current logs can hide the previous startup error.

These commands are **log-reading examples**; they do not imply having been executed in your workspace or on a live cluster.

### 6.3. Analyzing Phase Durations

Suppose:

~~~text
checkpoint_replay_duration = 1.2s
mmap_chunk_replay_duration = 4.0s
wal_replay_duration = 43.0s
total_replay_duration = 48.3s
~~~

These are hypothetical numbers, not benchmarks. If **WAL replay** dominates, investigate record/series counts, storage I/O, and CPU. If mmap chunks are slow, investigate disk reads/corruption and chunk counts. If replay phases are fast yet readiness lags far behind, inspect **other startup phases** such as remote storage, rule manager, or config loading.

Do not conclude "43 seconds is too slow" without a baseline for your dataset size, hardware, cloud volume, and target count.

## 7. Metrics for Tracking Recovery and TSDB Health

### 7.1. Prometheus Self-Metrics

Prometheus exposes metrics via `/metrics`. In **Prometheus server mode** on supporting versions, these names are helpful:

| Metric | Type / Primary meaning | Usage |
|---|---|---|
| `prometheus_tsdb_data_replay_duration_seconds` | Gauge of on-disk data replay duration when opening TSDB | Compare against previous startups |
| `prometheus_tsdb_wal_corruptions_total` | Counter of WAL corruptions detected by the server | Check for corruption signs after startup |
| `prometheus_tsdb_mmap_chunk_corruptions_total` | Counter of memory-mapped head chunk corruptions | Distinguish chunk errors from WAL errors |
| `prometheus_tsdb_head_series` | Gauge of series in head | Assess cardinality pressure post-recovery |
| `prometheus_tsdb_head_chunks` | Gauge of chunks in head | Monitor head data scale |
| `prometheus_tsdb_checkpoint_creations_failed_total` | Counter of checkpoint creation failures | Assess unhealthy truncation/checkpointing risk |
| `prometheus_tsdb_head_truncations_failed_total` | Counter of head truncation failures | Detect cleanup/compaction issues |
| `prometheus_tsdb_wal_truncate_duration_seconds` | Summary of WAL truncation durations | Observe operational checkpoint/truncate cost |

Names are referenced from Prometheus TSDB instrumentation, yet **must be verified on the running version** since additional metrics, types, and labels can change. Agent mode uses differently prefixed metrics in some cases.

### 7.2. Querying After Ready

~~~promql
prometheus_tsdb_data_replay_duration_seconds
~~~

For example, `{instance="prometheus-0:9090"} 48.3` means the latest self-metric reported total replay took about **48.3 seconds**. It is neither WAL speed nor scrape speed.

~~~promql
prometheus_tsdb_wal_corruptions_total
~~~

This is a **counter**, not a boolean health flag. A value of 0 in the current process does not prove no corruption happened in a prior process lifecycle before metrics reset on restart.

To check for checkpoint errors over 24 hours:

~~~promql
increase(prometheus_tsdb_checkpoint_creations_failed_total[24h])
~~~

You cannot rely on `increase` on a counter where **the process itself stopped scraping** during startup to infer everything that happened before or between restarts. Combine logs and metrics from an external monitoring system.

### 7.3. Self-Scraping Cannot Fully Observe Replay

If Prometheus scrapes `localhost:9090/metrics` itself:

- During replay, the HTTP endpoint may already be open, yet Prometheus **is not scraping yet** because it is not ready.
- Another external Prometheus monitoring instance can collect some self-metrics if the endpoint is reachable and networking is ready.
- Metrics computed only after replay finishes are only meaningful once the server exports them.
- If WAL replay traps the process in a restart loop, querying self-metrics on that same TSDB process may never see a new sample to alert on.

Therefore, to monitor **prolonged startup**, prioritize orchestration status, readiness, logs, external synthetic checks, and the HTTP WAL status endpoint from outside.

### 7.4. Alerting Once the Process Is Ready

Reference rule for a Prometheus monitoring **other Prometheus servers**:

~~~yaml
groups:
  - name: prometheus-storage-health
    rules:
      - alert: PrometheusWALCorruptionObserved
        expr: prometheus_tsdb_wal_corruptions_total > 0
        for: 1m
        labels:
          severity: warning
        annotations:
          summary: "Prometheus {{ $labels.instance }} observed WAL corruption"
~~~

Thresholds and routing are illustrative. Distinguish whether the alert is **evaluated on an independent monitoring server** or on the failing process itself. On a Prometheus still replaying, alerts cannot fire while unready.

A dashboard should include panels for: replay duration, WAL corruption count, head series/chunks, process start time, disk usage, I/O latency, scrape/compaction duration, and external health/ready status.

## 8. Why Can WAL Replay Take a Long Time?

WAL replay must read the required records and rebuild data/identities in the head. Duration does not depend solely on the total MB of the `wal` directory.

### 8.1. Common Factors

| Factor | Possible impact | How to check |
|---|---|---|
| Very large series/cardinality count | High CPU/RAM cost rebuilding labels/index/head | `head series`, pre-restart TSDB stats, cardinality dashboard |
| Very high ingestion rate | Many samples/records to replay | Sample ingestion metrics and WAL size |
| Low disk IOPS/throughput | Slow reading of segments/checkpoints/chunks | Disk read latency, `iostat`, cloud volume metrics |
| Insufficient memory or GC pressure | Slow replay, OOM kill, or restart loop | Container memory limit, kernel events, process RSS/heap |
| Large or faulty checkpoint/snapshot | Slow state load or larger replay scope | Checkpoint logs, version-specific fallback behavior |
| Heavy `chunks_head` data | Loading mmap chunks and metadata takes time | Mmap replay duration logs and disk I/O |
| WAL corruption or I/O errors | Can halt/repair causing data loss | Specific log errors and corruption metrics |
| Wrong persistent volume mounted | No old WAL found; server starts empty | Data path/volume identity, directory metadata |
| Multiple instances contending on same data path | Lock/file permission conflicts or corruption risk | Process identity, mounts, lock errors |
| New feature flags/formats | Older binary cannot read newer records on downgrade | Buildinfo, flags, release notes/compatibility |
| Overly aggressive startup probes | Container killed during valid replay | Restart count, startup/liveness probe thresholds |

### 8.2. Cardinality and Replay Duration Are Related, Not Linear

If two systems both have a 10 GB WAL, yet one has a few thousand series while the other has millions of rapidly churning series, the cost of reconstructing **series identities, labels, and postings/head state** can differ dramatically.

Do not take "1 GB WAL = X seconds" from one environment and apply it everywhere. Replay time depends on hardware, cache, compression, record types, checkpoints, disk I/O, version, and GC.

### 8.3. Checking Resources on Linux/Kubernetes (Read-Only)

Illustrative commands, **not** executed in the reader's workspace by this lesson:

~~~bash
# Check disk usage and TSDB path
df -h /prometheus-data
du -sh /prometheus-data/wal /prometheus-data/chunks_head

# List WAL segment sizes
find /prometheus-data/wal -maxdepth 1 -type f -printf '%f %s bytes\n'

# Inspect overall memory/disk I/O
free -h
iostat -xz 1 3
~~~

`iostat` may not be installed and `find -printf` requires GNU find; on macOS/BusyBox use equivalent syntax. `/prometheus-data` is an example; verify the actual `storage.tsdb.path` of the running process before reading.

**In Kubernetes:**

~~~bash
kubectl get pods -n observability
kubectl describe pod -n observability prometheus-0
kubectl logs -n observability prometheus-0 --since=30m
kubectl get pvc -n observability
~~~

Namespace/pod names are hypothetical. For StatefulSet-backed retention/storage, check that the PV/PVC is **Bound** to the right pod and that the container is not `OOMKilled` or `CrashLoopBackOff`.

### 8.4. Avoid Harmful Remediation

- **Do not** delete `wal/*` because "the directory is too big".
- **Do not** delete `chunks_head/*` to "speed up replay".
- **Do not** attach the same TSDB directory to two concurrently writing Prometheus processes.
- **Do not** force startup by disabling locking without understanding the topology.
- **Do not** arbitrarily change versions/downgrade with a volume containing newer record types.
- **Do not** make liveness probes aggressive thinking the process must be ready in 10 seconds.
- **Do not** treat increasing `scrape_interval` as an immediate fix for an already corrupted WAL; that only changes future ingestion load.

If startup is slow yet WAL progress is advancing and storage has sufficient resources, first evaluate **deviation from baseline and startup timeouts** rather than taking destructive action.

## 9. WAL Corruption: Distinguishing Auto-Repair from Data Loss

### 9.1. Symptoms to Record

Logs may show checksum errors, corrupted records, unexpected EOF, invalid record types, unknown series refs, or failed to open segment. Some situations can be **auto-repaired** by Prometheus or skipped to continue; others prevent the process from starting.

Do not assume every `EOF` log is severe corruption: a WAL can have a partially filled final page after a crash, and the implementation handles tail records/torn writes per format rules. Read the **exact error message** and replay outcome.

### 9.2. Different Incident Categories

| Incident | Observable signs | Possible consequences |
|---|---|---|
| Normal restart, valid WAL | Replay completes, ready | Valid records restored, ingestion resumes |
| Power loss mid-write | Tail record may not be durable | Risk of losing uncommitted/unsynced samples |
| WAL corruption detected | Repair/truncate/corrupt logs | Risk of losing records after the corrupt offset |
| Head chunk corruption | Mmap chunk error, fallback replay if WAL suffices | Partial recovery or deeper intervention needed |
| Persisted block corruption | Index/chunks/meta error | Affects that block's range; WAL cannot rebuild old blocks |
| Data directory deleted/volume replaced | Fresh empty TSDB | Old WAL does not exist to replay |
| Unsupported filesystem | Durability/locking/ordering errors | Unrecoverable corruption risk |
| Downgrade after enabling new WAL records | Unknown/new record format | Incompatible; must revert to a readable version |

**WAL is not a backup:** When the disk or volume disappears, the WAL residing on that disk disappears too.

### 9.3. A Warning from the Prometheus Documentation

Official storage documentation allows last-resort removal of **corrupted block or WAL files** when no backup exists, while emphasizing that doing so **loses data for the time range covered by those files**.

Therefore, this is a **last-resort authorized decision**, not a first-line runbook step. Safe sequencing must prioritize preserving evidence and taking backups first.

### 9.4. Signs of Data Loss Are Not Always Visible from `up`

After recovery:

~~~promql
up{job="checkout"}
~~~

may return `1` because new scrapes succeed. However, that **does not prove data from 10 minutes before the crash was recovered**. Check `query_range` at specific historical timestamps and compare against external evidence if available.

Some raw samples will be missing if the exporter failed to send them, Prometheus did not finish appending them, or the WAL suffered loss/corruption. Record such gaps transparently instead of filling them with zeros.

## 10. Incident Runbook for WAL Replay Failures: Prioritize Preventing Further Data Loss

### 10.1. Phase A — Observe and Triage Without Modifying Storage

1. Record the **Prometheus instance**, UTC timestamp, version/revision, and served data scope.
2. Check `/-/healthy`, `/-/ready`, and `/api/v1/status/walreplay` if reachable.
3. Read startup logs; identify the last reached milestone: mount, mmap chunks, checkpoint, WAL segment, TSDB started, ready.
4. Check process restart count, `OOMKilled`, signals, disk I/O, free space, and PVC mount.
5. Verify the exact `storage.tsdb.path` and volume ownership.
6. Check fs/disk health to avoid writing further to a physically failing volume.
7. Never delete, rename, or truncate WAL/checkpoint/chunk files during investigation.

**Triage categories:** valid slow replay; killed by probes; unable to open volume; corrupt WAL; corrupt block; version/record format mismatch; or missing old volume.

### 10.2. Phase B — Preserve Data Before Destructive Actions

When corruption or severe storage I/O issues are suspected:

- Escalate the incident to the storage/Prometheus owner.
- Plan a **controlled process stop** if stopping stabilizes data and policy permits.
- Prioritize a **consistent snapshot/backup** per runbook. Backing up an actively written data directory without snapshot support can produce an inconsistent copy.
- Preserve logs, `buildinfo`, flags, and PV/PVC mappings (avoid leaking secrets).
- Determine **RPO** (acceptable data loss window) and **RTO** (maximum recovery time).
- Choose between restoring from a verified backup or applying a version- and corruption-appropriate repair procedure.

**Never turn `rm -rf wal`, `truncate WAL`, or `delete chunks_head` into an automated step in a playbook.** Deleting files can cause irreversible data loss.

### 10.3. Phase C — Authorized Recovery and Verification

With approval and a backup/rollback plan in place:

1. Select a restore source compatible with the Prometheus version and filesystem.
2. Restore into an **appropriate data directory/volume**, verifying ownership, permissions, and no dual writers.
3. Start the correct Prometheus version supporting the existing TSDB/WAL format.
4. Watch WAL replay status and logs.
5. Declare success only once `/-/ready` succeeds with no serious corruption errors.
6. Verify data before and after incident time T, not just a current query.
7. Verify targets, rules, remote write, and dashboards.
8. Document the exact data gap, recovery completeness, and changes made.

If destructive repair must be used as a last resort, obtain owner authorization and **clearly communicate potential data loss** to consumers; never present it as an intact recovery.

### 10.4. Phase D — Prevent Recurrence

- Choose a local filesystem/volume with proper POSIX guarantees; **do not** use NFS/EFS for local TSDB per Prometheus docs warnings.
- Size disk capacity and headroom for compaction; monitor WAL/block/FS metrics.
- Eliminate unbounded labels such as `request_id`, `user_id`, raw URLs, `session_id`.
- Configure realistic Kubernetes startup probes.
- Control version upgrades/downgrades and feature flags that change record formats.
- Test backup/restore regularly rather than assuming existing snapshots work.
- Use external monitoring to detect stuck startups even when Prometheus self-scraping is down.

## 11. Verifying Data Before and After Restart

### 11.1. Use Incident Timestamp as Reference Point

Suppose Prometheus stopped at 10:05 and became ready again at 10:10 (UTC). Questions to answer:

- Were raw samples before 10:05 recovered from the WAL?
- Is there a **10:05–10:10** gap because Prometheus was not scraping?
- Did the exporter also restart and reset its counter at the same time?
- Are historical persisted blocks from before 10:00 intact?
- How do queries on raw series compare to recorded series saved prior to restart?

Always check the same **source/datasource and an explicit time window**. Do not look at a Grafana panel using relative time and conclude all data survived or vanished.

### 11.2. Querying the Raw Counter Around the Restart Timestamp

~~~promql
http_requests_total{job="checkout",instance="app-1:8080"}
~~~

Use `/api/v1/query_range` to inspect points around the target window:

~~~bash
curl -G -fsS http://127.0.0.1:9090/api/v1/query_range \
  --data-urlencode 'query=http_requests_total{job="checkout",instance="app-1:8080"}' \
  --data-urlencode 'start=2026-12-06T03:00:00Z' \
  --data-urlencode 'end=2026-12-06T03:20:00Z' \
  --data-urlencode 'step=15s'
~~~

ISO 8601 timestamps are **UTC** examples; 03:05 UTC corresponds to 10:05 in Vietnam (UTC+7). Real sources will not necessarily have samples at those exact timestamps. `step=15s` is the query evaluation resolution, **not** proof Prometheus scraped successfully every 15 seconds.

### 11.3. Instant Selectors Can "Hold" an Older Sample

If you query:

~~~promql
http_requests_total{job="checkout"}
~~~

near the restart time, Prometheus may pick the latest sample within the lookback window (typically 5 minutes unless configured otherwise), unless blocked by a staleness marker or other conditions.

Therefore, **seeing a series at T=10:07** does not prove a fresh scrape happened at 10:07. Check the actual sample timestamp:

~~~promql
timestamp(http_requests_total{job="checkout"})
~~~

Here `timestamp()` returns **Unix seconds**, unlike the millisecond timestamps of TSDB status `minTime/maxTime`.

To count raw samples in a window:

~~~promql
count_over_time(http_requests_total{job="checkout"}[10m])
~~~

`count_over_time` counts **samples in the range**, **not** HTTP requests. It helps detect scrape gaps, though a series can also be missing due to relabeling, exporter behavior, or target discovery rather than WAL.

### 11.4. `rate()` After Downtime and Counter Resets

~~~promql
rate(http_requests_total{job="checkout"}[5m])
~~~

After a downtime gap, `rate()` may:

- Be empty for lacking at least two samples in the window.
- Appear low or noisy due to sparse samples/rate extrapolation rules.
- Observe a counter reset if the exporter actually reset and enough samples exist to detect it.
- Yield unexpected values if trailing samples were lost.

**Do not blindly merge old and new series** when the `instance` label changes after a deploy. A new identity is a different time series; changing labels breaks per-instance continuity even when WAL replayed accurately.

To check counter resets over 30 minutes:

~~~promql
resets(http_requests_total{job="checkout"}[30m])
~~~

`resets()` detects resets across visible samples; it cannot know how many resets happened while Prometheus was not scraping.

### 11.5. Exporter Counters Are Not Internal Prometheus Counters

An important scenario:

- Prometheus crashes at 10:05.
- The exporter stays up and the application counter **continues increasing** for 5 minutes.
- Prometheus replays the WAL at 10:10 and scrapes a new sample higher than before the crash.

The raw counter series **jumps upward** by the requests served during downtime. `rate()` over a window spanning samples before and after the gap can estimate the average rate across it, yet **cannot reveal the exact per-second distribution** during the gap.

If the exporter also restarted and reset its counter, the requests missed between scrapes cannot be reconstructed via WAL. The WAL only protects records Prometheus already wrote—not requests Prometheus never observed.

### 11.6. Deliberate Cross-Checking with Logs and Remote Sources

To assess data loss accurately:

- Cross-check raw series against **application logs** or ingress metrics during window T.
- Compare against an independent Prometheus HA replica if present and labels/dedup align.
- Check remote storage **if it received data before the outage**.
- Compare gap duration against real downtime, scrape interval, and readiness time.
- Distinguish data **already sent yet lost locally** from data **never scraped**.

Never fill missing intervals with zeros and claim replay "restored everything intact"; that hides outage evidence.

## 12. Local WAL Replay and Remote Write Are Two Separate Problems

### 12.1. Remote Write Reads the WAL via Its Own Queues

In the Prometheus remote write model, each destination runs sharded queues reading records from the WAL and shipping samples to the remote endpoint.

~~~mermaid
flowchart LR
  A["Prometheus ingest"] --> B["Local TSDB + WAL"]
  B --> C["Local WAL replay<br/>after process restart"]
  B --> D["Remote-write WAL reader"]
  D --> E["Sharded in-memory queues"]
  E --> F["Remote storage endpoint"]
~~~

**Local replay** rebuilds the TSDB head. **Remote write** ships samples to another backend. Both rely on the WAL in distinct ways; local TSDB readiness does not prove the remote endpoint received every sample.

### 12.2. Consequences When a Remote Endpoint Is Down for Hours

Prometheus remote-write tuning docs explain that the remote writer reads from the WAL and retries when a destination fails. If the destination fails to recover before WAL segments holding unsent data are truncated under retention mechanisms (docs note roughly **2 hours** under typical conditions), **data can be lost on the remote side** for the unsent interval.

This can occur even when:

- Local Prometheus holds all raw samples for local queries.
- Local WAL replay finished cleanly after restart.
- HTTP `/-/ready` returns 200.

**Do not treat "WAL keeps at least 2 hours of raw data" as an SLA guaranteeing remote write can always retry for exactly 2 hours.** Actual queue sizing, backpressure, WAL retention/truncation, and backend versions affect the outcome.

### 12.3. Diagnosing Remote Write After Replay

~~~promql
prometheus_remote_storage_samples_pending
~~~

When present, this metric indicates samples still waiting to ship to remote endpoints; inspect per-destination labels, retry/backoff, networking, and queue settings.

Some Prometheus versions expose metrics such as:

~~~promql
rate(prometheus_remote_storage_samples_failed_total[5m])
~~~

Verify exact names and labels in your deployed version. If the remote queue backlog grows, investigate the destination, network, and capacity—never delete the WAL to "clear the backlog".

### 12.4. Distinguishing Scenarios

| Observation | Local TSDB | Remote backend | Investigation path |
|---|---|---|---|
| WAL replay done, local query has data, remote missing | Data recovered | Corresponding gap missing | Queue/remote write backlog, WAL truncation |
| Local query empty due to fresh volume | Local TSDB empty | Remote may still hold sent data | Volume mount/restore, remote source |
| Local query fine, remote shows duplicated samples | Unlikely tied to replay | HA dedup/external labels/receive semantics | Remote backend and topology |
| Replay slow, remote writer not shipping new data | TSDB still starting | Remote data arrives late | Readiness, queue startup, network |
| Exporter down simultaneously | No new samples appended | Also no new samples to ship | Scrape/discovery/exporter, not WAL |

## 13. Agent Mode and Feature Flags: Avoiding Wrong WAL Format Assumptions

### 13.1. Prometheus Agent Is Not Full Server-Mode TSDB

Prometheus offers **Agent mode** for scraping and remote write with local storage/WAL optimized for forwarding. It **does not provide the same full TSDB query capabilities** as server mode. Agent also uses distinct storage flags, retention, and WAL behavior.

Consequently, when this lesson refers to:

~~~text
/prometheus-data/wal
chunks_head/
persisted TSDB blocks
/api/v1/status/walreplay
~~~

the focus is **Prometheus server mode with local TSDB**. Do not apply this entire layout, `prometheus_tsdb_*` metrics, and retention behavior to Agent mode without reading Agent documentation for your version.

### 13.2. WAL Format Can Evolve Across Versions

Some experimental features introduce **new WAL record types** on disk. For example, Prometheus docs on start timestamp storage note that the feature introduces a new record type with replay limitations in older Prometheus versions.

Before upgrading or rolling back:

- Record `/api/v1/status/buildinfo` and startup flags/`--enable-feature`.
- Read release notes regarding TSDB format and experimental features.
- Test recovery on a **volume copy** in staging.
- Prepare a compatible rollback plan: sometimes **downgrading the binary alone is insufficient** if the volume already contains newer record types.
- Avoid changing feature flags simultaneously with storage backend changes without testing.

A WAL reporting "unsupported record" is **not necessarily physical corruption**; it may be a version/feature-flag incompatibility.

### 13.3. Filesystems and Single-Writer Requirement

Prometheus local storage is not a distributed multi-writer system. Official docs emphasize that local TSDB requires a filesystem with proper POSIX semantics; NFS and certain network filesystems are not supported for local storage due to corruption risks.

Two instances **must never open the same data directory for writing**. HA should give each replica independent storage, handling deduplication and long-term retention at the appropriate layer.

Never bypass locking via `--storage.tsdb.no-lockfile` to force two processes to write to one WAL directory; doing so risks data corruption.

## 14. Safe Lab: Observing Replay on Test Data

### 14.1. Prerequisites

Run on an **isolated Prometheus lab** with a test persistent volume, never a production system. Learners need:

- A Prometheus server and an exporter/test app exposing queryable metrics.
- Access to read logs, `/-/ready`, and `status/walreplay`.
- A data directory that persists across container restarts.
- A test copy/snapshot if simulating a crash.
- Enough disk space and permission to tear down the **entire lab environment** afterward without affecting real workloads.

**This lesson does not require intentionally inducing corruption.** Controlled restarts suffice to observe readiness/replay; `kill -9`/crash simulations belong only in an isolated, informed environment with disposable data.

### 14.2. Before Restart: Measure Baseline

In a test environment with Prometheus on `localhost:9090`:

~~~bash
BASE='http://127.0.0.1:9090'

curl -fsS "$BASE/api/v1/status/buildinfo"
curl -fsS "$BASE/api/v1/status/runtimeinfo"
curl -fsS "$BASE/api/v1/status/tsdb" | jq '.data.headStats'
curl -fsS "$BASE/api/v1/status/walreplay" | jq '.data'
~~~

Read baseline data:

~~~promql
prometheus_tsdb_head_series
~~~

~~~promql
up
~~~

Record `startTime`, `numSeries`, raw counter samples, and UTC timestamps. Confirm nothing depends on uninterrupted lab data during the exercise.

### 14.3. Restart Only in Your Owned Lab Environment

If the lab uses Docker Compose with a service named `prometheus`:

~~~bash
docker compose restart prometheus
~~~

This is an **impactful action**: it interrupts Prometheus in the lab. **Never run on production or shared workspaces without authorization.** This Markdown lesson does not execute the command itself.

In another terminal or right as the container starts:

~~~bash
docker compose logs --since=5m prometheus
~~~

Watch for `Replaying WAL`, `WAL replay completed`, and `Server is ready` milestones. In a small lab, WAL replay may finish **too quickly for API polling to catch `in progress`**, making logs critical evidence.

### 14.4. After Restart: Verify

~~~bash
curl -i "$BASE/-/healthy"
curl -i "$BASE/-/ready"
curl -fsS "$BASE/api/v1/status/walreplay" | jq '.data'
curl -fsS "$BASE/api/v1/status/runtimeinfo" \
  | jq '.data | {startTime, serverTime, reloadConfigSuccess}'
~~~

Re-query raw PromQL counters across pre- and post-restart timestamps. Verify:

1. `startTime` updated to match the lab restart.
2. Replay API reports `done` or logs record replay completion.
3. `/-/ready` returns 200.
4. Pre-restart data remains queryable within retention.
5. `up` and self-metrics show fresh samples after scrape cycles.
6. No corruption logs, disk I/O errors, or unexpected data path.
7. Gaps during process downtime are **not misinterpreted as 0**.

### 14.5. Avoid Wrong Expectations in a Small Lab

If WAL replay is nearly instantaneous:

- Do not generate millions of series just to slow the server down.
- Read logs instead of hammering tight `curl` loops.
- Never duplicate targets or inject random labels to grow the WAL for "performance testing"; that creates bad cardinality and can exhaust lab RAM/disk.
- For genuine replay benchmarking, use a dedicated dataset and performance environment designed with capacity and rollback plans.

## 15. Diagnostic Table: Startup, WAL, and Post-Recovery Data

| Symptom | Possible cause | Appropriate check |
|---|---|---|
| HTTP `health=200` yet `ready=503` | Replaying WAL or initializing another subsystem | `status/walreplay`, startup logs, readiness |
| `status/walreplay.state="in progress"` for a long time | Large WAL, slow I/O, CPU/GC, corruption | Track progress, segment logs, disk latency/RAM |
| Replay `state="waiting"` for a long time | Process in another phase or replay not yet started | Logs from startup, TSDB open/lock/filesystem |
| WAL API returns 404 | URL prefix/proxy or unsupported server/version | `status/buildinfo`, version API docs |
| Endpoint unreachable before ready | HTTP listener/proxy not up yet or process crashed | Logs, process/container state |
| WAL replay done yet `ready` still 503 | Config/web/rules/remote storage init failed | Logs after replay marker, config validation |
| Pod restarting repeatedly during replay | Startup/liveness probe killing early or OOM | `kubectl describe pod`, probe thresholds, OOM events |
| Log `"no space left on device"` | Disk full; compaction/head/WAL out of space | Disk free, inodes, volume metrics |
| Log `"permission denied"` | Volume ownership/permissions changed on rollout | UID/GID, mount mode, storage path |
| Log lock conflict | Two processes/permissions sharing storage path | Writer processes, data directory, and lock |
| Ready yet TSDB empty | Wrong volume mounted or `storage.tsdb.path` changed | Flags/config, PV/PVC, persisted blocks |
| Ready, history intact, `rate()` empty | Insufficient post-downtime samples, new labels, or staleness | Raw query, `count_over_time`, lookback |
| `up=1` yet pre-crash data missing | Current scrape success does not prove history | `query_range` around T, block/WAL logs, backups |
| Counter lower after restart | Exporter restarted/reset; not necessarily WAL data loss | Raw timestamps and `resets()` |
| Mmap chunk corruption logged | `chunks_head` damaged, may fall back to WAL | Logs, chunk corruption metrics, WAL availability |
| WAL corrupted/repair warning | Damaged record/torn write or filesystem fault | Back up evidence, identify affected segment/range |
| Process cannot open TSDB after downgrade | Incompatible WAL record type/TSDB format | Build version, feature flags, release notes |
| Memory spike during replay | Many active series/chunks, GC, or tight limits | RSS, memory limits, cardinality/head stats |
| WAL occupying large disk space | High ingest, pending checkpoint/truncation | Checkpoint/truncation logs, disk space, ingest rate |
| Remote query has gap while local has data | Remote write backlog/retention mismatch | Remote queue metrics, receiver, WAL truncation |
| `headStats.numSeries` differs before/after | Head lifecycle, stale series, restart, ingestion | Compare same instance/time, head self-metrics |
| Self-metric monitoring missed slow startup | Self-scrape inactive before ready | External readiness/logs/WAL API |
| Alerts silent after restart | Recording/alerting rules lack samples, no-data | Rule state, raw data, evaluation health |
| NFS or network filesystem for local TSDB | Lacks storage guarantees | Migrate to supported filesystem per runbook |
| Attempted deleting WAL "to start fast" | Destructive action losing unpersisted data | **Do not do this**; authorized backup/restore/repair |

### 15.1. Ten-Step On-Call Procedure

1. Identify the **exact Prometheus process** and data path (including PVC/namespace).
2. Record UTC time, version, restart count, `/-/healthy`, and `/-/ready`.
3. Query `/api/v1/status/walreplay`; verify schema for your version.
4. Read logs from startup start to end, pinpointing the slow or failing phase.
5. Check disk free, inodes, I/O, permissions, lock, and memory/OOM.
6. Check whether WAL replay is **making progress** or stuck repeating errors on the same segment.
7. If corruption appears, **do not edit the WAL**: preserve evidence, back up, and escalate.
8. Once ready, verify `up`, raw time series, counter resets, and historical ranges around T.
9. Verify recording/alerting rules and remote write are active.
10. Document recovered scope, RPO/RTO, and action items to prevent recurrence.

## 16. Common Misconceptions

### 16.1. "The WAL Is Like a Backup System That Always Recovers Everything"

False. The WAL sits on the **same local storage**, helping recover records for the TSDB head after a crash. If the disk/volume vanishes or fails unrecoverably, the WAL is lost too. Verified backups/snapshots, alongside remote durability/HA, are separate problems.

### 16.2. "Having Three WAL Segments Guarantees Exactly Two Hours of Data"

Inaccurate. Documentation describes **at least three segments** and keeping enough raw WAL data to support head/truncation. File count depends on ingestion rate and TSDB lifecycle; it is neither a direct measure of sample duration retained nor a remote-write retry guarantee.

### 16.3. "Once WAL Replay Finishes, No Data Can Be Missing"

Incorrect. Samples may **never have been scraped** during downtime, not flushed before a crash, lost to volume corruption, or written to a different TSDB path. Replay cannot synthesize unrecorded data.

### 16.4. "Head Series Count Dropped After Restart Means the WAL Failed"

Not necessarily. After restart and compaction, Head series count can change due to the head window, stale series, target discovery, feature flags, rules, or data path. Check raw samples/labels and logs rather than treating a count as proof of data loss.

### 16.5. "`up=1` After Restart Proves All History Is Intact"

`up=1` only states that **a specific scrape succeeded**. It does not guarantee pre-crash history, remote write, or alerts have recovered.

### 16.6. "Readiness Not Reached Yet, So Keep Restarting the Process"

Repeated restarts can make WAL replay **start over from the beginning**, causing a startup storm, heavy I/O, and delayed recovery. While replay is progressing, distinguish valid startup duration from deadlock/corruption; never restart merely because a probe timeout was set too low.

### 16.7. "`checkpoint.*` Is a Standalone Restore Point"

Checkpoints reduce replay work and operate alongside remaining segments, head chunks, and blocks. Copying a `checkpoint.*` directory alone cannot reconstruct a complete TSDB.

### 16.8. "Remote Write Reads the WAL, So the Remote Backend Can Never Lose a Sample"

The remote writer has queues/backpressure and depends on receiver/network health. When backlogs outlast WAL lifecycle, unsent data can be lost on the remote path even while local queries still hold the data.

### 16.9. "Downgrading Prometheus Is Just Reverting the Binary"

Newer TSDB/WAL features can write record types incompatible with older versions. Rollback plans must consider **data format + feature flags + volume snapshots**, not just the image tag.

### 16.10. "WAL Corruption Can Be Fixed by Deleting the `wal` Directory"

This is a **potentially data-destroying** action that Prometheus docs treat strictly as a last resort when no backup exists. Production runbooks must protect storage first, use authorized restore/repair, quantify data loss, and never automate WAL deletion.

## 17. Practice Exercises with Answers

### Exercise A — Why Is a WAL Needed?

A sample was just scraped but is not yet in a persisted block. The process loses power. What does TSDB use to attempt recovering that sample?

**Answer:** Durably written WAL records along with supporting head/checkpoint/chunk state. If the sample was not yet durably written or the volume was lost, recovery is not guaranteed.

### Exercise B — Distinguish WAL and Persisted Block

A directory contains `index`, `chunks/`, and `meta.json`. Is it a WAL segment?

**Answer:** No. That is a persisted TSDB block. The WAL consists of binary records inside `wal/` to rebuild head data not yet turned into blocks. They serve different roles.

### Exercise C — Meaning of Three WAL Files

You see `wal/00000012`, `00000013`, and `00000014`. Can you conclude the total data is always 384 MB and covers exactly 2 hours?

**Answer:** No. Segments vary in fullness/size; file counts are also affected by ingestion rate and checkpointing. Three files do not reveal exact duration or sample counts.

### Exercise D — Can a Checkpoint Replace a Backup?

TSDB has `wal/checkpoint.00000010`. Can you copy only the checkpoint and delete all WAL segments and blocks?

**Answer:** No. A checkpoint assists replay alongside other storage components; it is not a full backup of retention data. Deleting them breaks recoverability.

### Exercise E — Health and Readiness

`/-/healthy` returns 200, `/-/ready` returns 503, and `status/walreplay.state="in progress"`. Can you declare Prometheus ready for queries?

**Answer:** No. HTTP liveness is up, yet TSDB is not marked query-ready. Monitor replay, logs, and readiness.

### Exercise F — WAL Replay API Lacks a `progress` Field

`status/walreplay` returns `state="in progress"` without a `progress` field. Is progress 0%?

**Answer:** No. Schema fields can differ by version, and documentation prose vs. JSON examples vary in metric field naming. Never assume 0; inspect the actual response and logs.

### Exercise G — Probe Kills Process Before Replay Completes

The process needs 90 seconds to replay, yet a liveness probe fails after 20 seconds and kubelet restarts the container. What happens?

**Answer:** A restart loop, restarting recovery each time. Set startup/liveness thresholds suited to baseline replay and external monitoring—never reduce WAL by manual deletion.

### Exercise H — `rate()` Empty Right After Ready

Prometheus just became ready, `http_requests_total` has one new sample in `[5m]`, yet `rate()` is empty. Is this proof WAL replay failed?

**Answer:** No. `rate()` needs enough raw samples in the window to estimate a rate; there may currently be only one sample or labels changed. Query raw series, `count_over_time`, and scrape timing.

### Exercise I — Exporter Also Restarted

Prometheus and the exporter restarted simultaneously. The new application Counter starts from 0. Does a lower Counter value mean the WAL lost data?

**Answer:** No. That can be an **exporter counter reset**. `resets()` and raw timestamps help identify it; the WAL restores data Prometheus wrote before crashing, not preventing exporter resets.

### Exercise J — Local Has Data, Remote Is Missing Data

After restart, local raw queries show the full series yet the remote backend has a gap; the remote write destination was down for 3 hours. What should you investigate?

**Answer:** Queue/backpressure/remote-write WAL reading and truncation behavior, receiver logs, and `prometheus_remote_storage_samples_pending`. Successful local WAL replay **does not guarantee** the remote backend received samples backlogged past retention.

### Exercise K — Wrong Data Path Mounted

After a redeploy, `/-/ready` returns 200 quickly yet historical queries are empty. The WAL in the old volume still exists. What could cause this?

**Answer:** The pod may have mounted a new volume or changed `storage.tsdb.path`, starting with an empty TSDB; verify volume identity/path before blaming replay.

### Exercise L — Corruption Reported Yet Process Ready

Logs show a WAL repair warning, and then the server becomes ready. Can you conclude all samples were recovered intact?

**Answer:** No. Repair/truncation can drop corrupted records or data past the corruption point; check timestamps, corruption metrics, and data completeness. Report RPO transparently without hiding gaps.

### Exercise M — Binary Downgrade

An experimental feature wrote a new WAL record type. An older server version fails to parse that record type upon downgrade. What is the right action?

**Answer:** Check release notes/feature flags and either revert to a compatible version or restore an appropriate volume snapshot per runbook; do not delete unknown WAL records to force an older binary to run.

### Exercise N — Two Prometheus Instances Sharing a Volume

Two HA replicas use the same `storage.tsdb.path` on an NFS share. Is that safe because they store the same metrics?

**Answer:** No. Local TSDB requires a supported filesystem and a **single-writer data directory** per process. NFS is not recommended/supported for local Prometheus storage in documentation; give each replica its own volume and handle HA at another layer.

### Exercise O — Most Important Checks After Replay

After `state="done"`, list four checks to run before declaring an incident closed.

**Answer:** At minimum verify `/-/ready`; raw series before/after T; scrape/targets `up` and fresh metrics; and recording/alerting rules plus remote write if used. Cross-check any corruption/repair logs.

### Exercise P — Counting Requests from `count_over_time`?

`count_over_time(http_requests_total[5m])` returns 20. Did the service receive 20 HTTP requests?

**Answer:** No. The function counts **20 counter samples** in the range, usually matching successful scrapes; to estimate request count, use `increase(http_requests_total[5m])` given sufficient samples and valid counters.

### Exercise Q — Does Every Replay Loop Print Steadily?

Logs show WAL segment 55, then 56, then pause with no new log lines for a while; can you conclude deadlock?

**Answer:** Not yet. A single segment/phase can take longer to process; monitor I/O, CPU/GC, logs/errors, and readiness/WAL status over time. Do not treat a few seconds without log lines as definitive proof of a hang.

## 18. WAL Recovery Operations Checklist

### 18.1. Before a Planned Restart

- [ ] Confirm Prometheus is in **server mode**, with exact TSDB path and persistent volume.
- [ ] Verified backup/snapshot exists meeting RPO/RTO.
- [ ] Record build version/revision and any feature flags affecting WAL format.
- [ ] Check disk free, inodes, I/O latency, PVC status, and supported filesystem.
- [ ] Each instance has its **own data directory**, with no multi-process writers.
- [ ] Startup, liveness, and readiness probes match realistic replay baselines.
- [ ] Pre-restart evidence recorded for `head_series`, ingest rate, WAL size, and storage errors.
- [ ] External monitoring exists since self-scraping may not run during replay.
- [ ] Know which dashboards and recording/alerting rules depend on continuous data.
- [ ] Have a compatible rollback plan if changing binaries or TSDB/WAL features.

### 18.2. During Startup

- [ ] Know whether the process HTTP listener is up.
- [ ] Distinguish `/-/healthy` from `/-/ready`.
- [ ] Query `/api/v1/status/walreplay` when supported by the server.
- [ ] Do not hardcode unverified progress field names across versions.
- [ ] Read logs from mmap chunks/checkpoint/WAL through `TSDB started` and ready.
- [ ] Compare phase durations against hardware and dataset baselines.
- [ ] If the process crash-loops, inspect probes, OOM, disk, and permissions before blaming WAL.
- [ ] While replay advances, do not force-restart merely due to slow startup.
- [ ] If corruption appears, **preserve evidence; never delete WAL/chunks/checkpoints**.
- [ ] When the WAL endpoint is unreachable, check build, proxy, and logs instead of assuming "no WAL".

### 18.3. After Replay Completes

- [ ] `/-/ready` returns HTTP 200, logs free of severe startup errors.
- [ ] Process uses the same volume and `storage.tsdb.path` as before restart.
- [ ] Check `prometheus_tsdb_data_replay_duration_seconds` if exported on the server.
- [ ] Check corruption/repair warnings and estimate potentially lost time windows.
- [ ] Query raw series around UTC timestamps before, during, and after restart.
- [ ] Never treat current `up=1` as full proof of historical integrity.
- [ ] Ensure enough samples exist before interpreting `rate()/increase()`.
- [ ] Check exporter counter resets and whether label identities changed.
- [ ] Confirm scrape targets and fresh samples have resumed.
- [ ] Inspect recording/alerting rules, Grafana, and remote write separately.
- [ ] Check remote-write queue backlog if using an external backend.
- [ ] Document what data recovered, what is missing, and actual RPO.

### 18.4. When Replay Cannot Complete

- [ ] Record instance, UTC time, version, volume ID, logs, and last failing phase.
- [ ] Check disk health, permissions, lock, and supported filesystem.
- [ ] Assign an owner authorized to decide storage modifications.
- [ ] Take a consistent snapshot/backup before any repair/restore operations.
- [ ] Never delete WAL, checkpoints, head chunks, or blocks mid-diagnosis.
- [ ] Never force a downgrade on a volume containing newer WAL record types.
- [ ] Treat deleting corrupted files strictly as a **data-losing last resort**.
- [ ] When restoring, test on a volume copy first if feasible.
- [ ] Record downtime, data gap, SLO/alert impact, and recovery extent.
- [ ] Post-incident, improve capacity, cardinality, probes, and backup drills.

**Key takeaway:** The WAL protects recent TSDB head data across process restarts/crashes, yet **does not replace backups**. Replay coordinates checkpoints, segments, head chunks, and blocks according to storage/version rules. When startup is slow, inspect `walreplay`, readiness, logs, and I/O. When suspecting corruption, **avoid losing more data**; recovery is truly complete only after verifying historical data, fresh scrapes, rules, and remote write.

## 19. References

1. [Prometheus — Storage: TSDB head, WAL segments, blocks, backups, and corruption](https://prometheus.io/docs/prometheus/latest/storage/)
2. [Prometheus — HTTP API: WAL Replay Stats and TSDB Status](https://prometheus.io/docs/prometheus/latest/querying/api/)
3. [Prometheus — Management API: health and readiness](https://prometheus.io/docs/prometheus/latest/management_api/)
4. [Prometheus — Querying basics: range selectors, lookback, and staleness](https://prometheus.io/docs/prometheus/latest/querying/basics/)
5. [Prometheus — Query functions: rate, increase, resets, timestamp, and count_over_time](https://prometheus.io/docs/prometheus/latest/querying/functions/)
6. [Prometheus — Data model: time series and identifying labels](https://prometheus.io/docs/concepts/data_model/)
7. [Prometheus — Configuration: scrape, TSDB, and parameters](https://prometheus.io/docs/prometheus/latest/configuration/configuration/)
8. [Prometheus — Binary command-line reference](https://prometheus.io/docs/prometheus/latest/command-line/prometheus/)
9. [Prometheus — Feature flags and storage format compatibility](https://prometheus.io/docs/prometheus/latest/feature_flags/)
10. [Prometheus — Remote write tuning: WAL reader, backlog, and data retention](https://prometheus.io/docs/practices/remote_write/)
11. [Prometheus — TSDB WAL disk format (project docs)](https://github.com/prometheus/prometheus/blob/main/tsdb/docs/format/wal.md)
12. [Prometheus — TSDB head instrumentation (project source)](https://github.com/prometheus/prometheus/blob/main/tsdb/head.go)
13. [Prometheus — Recording rules: evaluation and stored results](https://prometheus.io/docs/prometheus/latest/configuration/recording_rules/)
14. [Prometheus — Alerting rules: states and for duration](https://prometheus.io/docs/prometheus/latest/configuration/alerting_rules/)

**Version note:** Examples focus on **Prometheus server mode with local TSDB**, based on current Prometheus documentation as of 2026-12-06. WAL formats, self-metrics, and HTTP API fields can vary across releases and feature flags. Before operating on live infrastructure, verify **build version, logs, API responses, and matching release notes**; commands in this lesson are educational examples, not actions run on a production system.
