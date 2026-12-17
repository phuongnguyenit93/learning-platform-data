# Full Disk, Growing WAL, Slow Compaction, and Object Storage Errors

> **Chapter:** Troubleshooting  
> **Module:** DATABASE_ENGINE_TIME_SERIES_INFLUXDB  
> **Scope:** Diagnosing disk capacity pressure, WAL backlogs, compaction backlogs, and storage errors across InfluxDB 1.x/2.x using TSM, InfluxDB 3 Core, and InfluxDB 3 Enterprise using the Parquet engine or upgraded storage engine.

## 1. Identify the Four Incident Categories

Alerts for full disk, growing WAL, slow compaction, and object storage errors often appear together. They can be causes or effects of each other, but they are not synonymous:

| Symptom | Meaning | Immediate risk |
| --- | --- | --- |
| Filesystem full or nearly full | Insufficient blocks or inodes for new files, snapshots, temporary outputs, or logs | Writes/flushes/compactions fail; process may fail to restart |
| Continuously growing WAL | Newly written data accumulates faster than snapshot/flush rate or WAL cannot be pruned under engine rules | Consumes space, increases cache/replay size, raises latency and backpressure risk |
| Slow compaction | Compaction jobs are created faster than they are processed | Small file counts/backlogs grow, queries incur higher I/O, temporary space usage increases |
| Object storage errors | InfluxDB cannot read/write/list/delete objects as required | WAL flushes, catalog, snapshots, queries, or compaction may stall |

A common causal chain:

~~~text
Object store slow or rejecting PUTs
          |
          v
WAL flush / snapshot fails to complete
          |
          v
WAL and uncompacted data accumulate
          |
          v
Storage usage or backlog grows
          |
          v
Writes slow down, time out, or get rejected
~~~

In InfluxDB 1.x/2.x, the WAL resides on the filesystem alongside cache and TSM. In InfluxDB 3 using a remote object store, WAL/catalog/data objects are persisted via object storage. You must identify the exact engine and storage backend before concluding which disk is filling up.

## 2. Safety Principles During Remediation

1. Record version, edition, storage engine, node, mount/bucket, and client symptoms before making changes.
2. Identify which filesystem/object store is actually full; never assume logs, WAL, and data share the same volume.
3. Check blocks, inodes, quotas, bucket capacity, and provider request limits.
4. If possible, throttle ingest rates at producers or tune batching/retries to avoid feeding the backlog.
5. Preserve WAL, TSM, Parquet, `.pt`, catalog, and catalog-referenced objects.
6. Use retention policies, volume expansion, or supported admin tools to reclaim space.
7. Change one parameter at a time and observe backlog velocity before and after.

**Never manually delete WAL segments, TSM files, Parquet files, `.pt` files, snapshots, catalog logs, or objects in the bucket to reclaim space.** These files participate in engine consistency state. Deleting files referenced by the catalog or manifest can turn a full-disk incident into data loss or startup failure.

Do not use `kill -9`, delete the WAL, or start a second process concurrently on the same data directory to “clear” a backlog. If a filesystem is at 100%, prioritize adding capacity or cleaning up logs/temporary files outside the data path per host administration procedures.

## 3. Identify the Storage Engine Before Investigating

| Version/engine | Where are WAL and data? | How to observe backlog |
| --- | --- | --- |
| InfluxDB 1.x OSS | WAL, cache snapshots, and TSM on filesystem; each shard has its own storage area | WAL directory size, snapshot/cache, and TSM files |
| InfluxDB 2.x OSS | `engine/wal`, `engine/data`, and state files on filesystem | `/metrics`: WAL size, compactions queued/active/failed, shard bytes |
| InfluxDB 3 Core with `object-store=file` | Object files and catalog under `--data-dir` on filesystem | `data-dir` filesystem usage, flush/snapshot logs, and file count |
| InfluxDB 3 Core with S3/GCS/Azure | WAL, catalog, and Parquet objects persisted in remote object storage | Provider errors, latency, request failures, WAL/snapshot progress |
| InfluxDB 3 Enterprise Parquet engine | Object storage; older un-upgraded clusters continue using the four-level Parquet engine | Compaction logs, compactor state, object-store latency, and node health |
| InfluxDB 3 Enterprise upgraded storage engine | WAL, snapshots, Gen0/run sets, and catalog in object storage | `system.pt_ingest_wal`, Gen0 file count, and compactor metrics/logs |

New Enterprise clusters default to the upgraded storage engine as of 3.11. Clusters initialized on 3.10 or earlier remain on the Parquet engine unless a storage engine upgrade has been run. Upgrading the binary does not automatically migrate the old engine to the new one. Compaction indicators and tuning parameters across the two engines are not interchangeable.

## 4. Diagnose a Full or Nearly Full Filesystem

### 4.1. Check Blocks, Inodes, and Mounts

On Linux:

~~~bash
df -hT
df -i
findmnt
lsblk -f
~~~

`df -h` shows used blocks; `df -i` shows inodes. A filesystem with free GBs remaining but zero free inodes still cannot create new files. Check each mount holding data, WAL, logs, temporary directories, and Docker volumes separately.

Find large directories without crossing into other filesystems:

~~~bash
sudo du -xhd1 /var/lib 2>/dev/null | sort -h
sudo du -xhd1 /var/log 2>/dev/null | sort -h
sudo du -xhd1 /srv 2>/dev/null | sort -h
~~~

Substitute the actual mount paths. Do not run `du` over wide object mounts or NFS during peak hours if the scan adds significant load.

### 4.2. Check Deleted Files Still Held Open by Processes

On Linux, unlinked log files still consume blocks as long as a process holds an open file descriptor:

~~~bash
sudo lsof +L1
~~~

If deleted-but-open log files appear, use log rotation/reopen or a graceful service restart to release file descriptors. Never abruptly kill the process just to free space.

### 4.3. Identify Why Storage Usage Grew

Common causes:

- Unlimited retention or retention longer than storage needs.
- High-resolution log/event data kept indefinitely.
- Increased ingest rate without expanding volumes.
- Rising cardinality inflating indexes and metadata.
- Growing shard/file counts due to data scattered across time and tags.
- Slow or failing compaction leaving old files unmerged/unreclaimed.
- Snapshots/temporary outputs needing extra headroom during compaction.
- Growing WAL because snapshots/flushes fail to complete.
- Logs, core dumps, container images, or backup files sharing the same filesystem as data.

Do not assume all growth comes from the WAL. Compare growth rates of data, WAL, meta/catalog, logs, and filesystems over time to find the fastest-growing component.

### 4.4. How to Reclaim Space Safely

Order of priority:

1. Expand the filesystem/volume or provision additional bucket capacity per plan.
2. Delete/rotate expired logs via logrotate or platform log management; operate only outside the data directory.
3. Move old backups to a dedicated backup store after verifying copies and retention.
4. Temporarily reduce ingest so the engine can catch up.
5. Review retention policies / bucket retention and downsampling to curb future growth.
6. Use supported APIs/CLIs to delete expired or unneeded data.

Never aggressively shorten retention as a firefighting measure before assessing business impact. Retention enforcement deletes shards/data per policy; confirm permitted retention windows before making changes.

## 5. Growing WAL in InfluxDB 1.x and 2.x (TSM)

### 5.1. WAL and Cache Snapshot Mechanics

In the TSM engine, writes append to the WAL and enter an in-memory cache. Once cache crosses the snapshot threshold, the engine flushes the cache into TSM files. Only after the TSM snapshot is successfully written and installed into the FileStore can the corresponding WAL segments be pruned.

Consequently, sustained WAL growth usually signals one of these conditions:

- Cache snapshots are not running or not completing.
- TSM compaction/snapshots fail with I/O, out-of-space, or permission errors.
- Disk latency is too high, making snapshots slower than incoming writes.
- Sustained ingest rate exceeds persistence capacity.
- Cache hits its limit and begins applying backpressure to writes.

When cache hits `cache-max-memory-size`, InfluxDB 1.x can reject new writes to keep cache from growing further. Raising cache limits does not fix a full filesystem or failing snapshots; it only delays backpressure and increases RAM demand.

### 5.2. Inspect WAL and Cache on the Filesystem

Check the data/WAL path in your actual configuration. In Linux packages, this is commonly under `/var/lib/influxdb/` in v1 and `/var/lib/influxdb/engine/` in v2; paths vary by configuration and image.

~~~bash
sudo du -sh /var/lib/influxdb/wal
sudo find /var/lib/influxdb/wal -type f | wc -l

# InfluxDB 2.x example
sudo du -sh /var/lib/influxdb/engine/wal
sudo find /var/lib/influxdb/engine/wal -type f | wc -l
~~~

Do not use example paths if the server overrides `wal-dir`/`engine-path`. Check server logs around the same time for snapshot, compaction, `no space left on device`, `input/output error`, permission, or timeout messages.

### 5.3. InfluxDB 1.x Metrics

InfluxDB 1.x provides the `_internal` database with engine-tracking measurements. `tsm1_cache` tracks cache, snapshots, and WAL compaction; `tsm1_engine` tracks compaction stats and engine errors.

Example checking recent measurements:

~~~sql
SHOW MEASUREMENTS ON "_internal" WITH MEASUREMENT =~ /tsm1_/
~~~

Common fields in `monitor.tsm1_cache` include `cachedBytes`, `diskBytes`, `cacheAgeMs`, `snapshotCount`, `WALCompactionTimeMs`, `writeDropped`, and `writeErr`. Verify exact field/measurement names on your running version.

~~~sql
SELECT
  max(cacheAgeMs) / 1000 AS cache_age_seconds,
  max(cachedBytes) AS cached_bytes,
  max(diskBytes) AS snapshot_disk_bytes,
  max(snapshotCount) AS active_snapshots,
  max(writeDropped) AS writes_dropped,
  max(writeErr) AS write_errors
FROM "_internal"."monitor"."tsm1_cache"
WHERE time > now() - 15m
GROUP BY time(1m)
~~~

If `cacheAgeMs` grows, the latest snapshot gets progressively older, or `snapshotCount` climbs persistently, correlate with logs and disk I/O. An active snapshot over a short interval can be normal; a steady upward trend warrants attention.

### 5.4. InfluxDB 2.x Metrics

InfluxDB 2.x OSS exposes Prometheus metrics at:

~~~bash
curl -sS http://127.0.0.1:8086/metrics \
  | grep -E 'storage_wal_size|storage_compactions_(queued|active|failed)|storage_tsm_files_disk_bytes|storage_cache_inuse_bytes'
~~~

| Metric | Meaning | Interpretation |
| --- | --- | --- |
| `storage_wal_size` | WAL size per shard | Sustained growth points to snapshot/persistence issues |
| `storage_compactions_queued` | Queued compactions by level | Persistently growing queue means engine is falling behind |
| `storage_compactions_active` | Running compactions | Brief zeros are normal; correlate with queue and logs |
| `storage_compactions_failed` | Failed compaction count | Watch delta via rate/increase, not raw total |
| `storage_tsm_files_disk_bytes` | TSM bytes on disk per shard | Helps identify which shards consume space |
| `storage_cache_inuse_bytes` | Cache memory in use | Approaching limit can trigger write pressure |

For counter metrics like `storage_compactions_failed`, inspect the rate of increase via `rate()`/`increase()` in Prometheus rather than alerting simply because the historical cumulative total is non-zero.

## 6. Slow Compaction in TSM 1.x/2.x

### 6.1. Signs and Causes

- `storage_compactions_queued` grows continuously while `storage_compactions_active` stays low or flat.
- `storage_compactions_failed` increases.
- TSM file count climbs rapidly, disk I/O utilization is high, and write latency rises.
- WAL/cache snapshots age past normal thresholds.

Causes can include slow disks, nearly full filesystems, throttled compaction throughput, CPU starvation, heavy concurrent writes, large shard/file counts, or write workloads exceeding hardware capacity.

### 6.2. Check Host Resources

~~~bash
iostat -xz 1
vmstat 1
free -h
top
~~~

Watch `%util`, `await`, queue depth, CPU `iowait`, memory, and swap. If the disk is near saturation, raising concurrency can worsen writes and queries rather than speed them up.

### 6.3. Tune Compaction Throughput in InfluxDB 2.x

InfluxDB 2.x provides `storage-compact-throughput` and `storage-compact-throughput-burst`. In 2.10 and later, the burst limit is independent of the sustained limit; in earlier versions, burst also affected sustained throughput.

The default `storage-compact-throughput-burst` is `50,331,648` bytes/second (approx. 48 MiB/s). If machine and storage were upgraded, you can raise it incrementally after measuring I/O headroom. Example configuration:

~~~toml
[storage]
  # Example only: 96 MiB/s burst limit
  storage-compact-throughput-burst = 100663296
~~~

Do not copy this value blindly to every system. Setting it too high makes compaction contend for I/O with writes and queries; setting it too low lets queues build up. Evaluate with `compactions_queued`, `compactions_active`, disk utilization, and latency before/after.

### 6.4. Reduce Data Pressure

- Use finite retention for logs/events with clear lifecycles.
- Downsample older data before expiration if long-term trends are needed.
- Avoid unbounded tag cardinality, especially random IDs or per-event changing values.
- Batch writes appropriately instead of sending millions of tiny requests.
- Provision volumes with suitable IOPS/throughput and leave headroom for snapshots/compaction.

Never manually delete TSM files to shrink the queue. Let the engine complete compaction and retention through its own mechanisms.

## 7. WAL and Snapshots in InfluxDB 3 Core

### 7.1. Core's WAL Differs from TSM WAL

InfluxDB 3 Core writes data through a write buffer, then flushes the WAL to the object store. By default, the WAL flushes every second; with `no_sync=false` (default), the server acknowledges writes only after WAL persistence finishes. Data is then snapshotted and persisted as Parquet on engine schedules.

This implies:

- With `object-store=file`, capacity on the local filesystem holding `--data-dir` can directly cause WAL/snapshot failures.
- With S3/GCS/Azure, check object store health, network, credentials, and quotas; the host filesystem does not store all Parquet data.
- WAL objects are retained under snapshot/WAL retention policies; do not delete objects just because their names look old.
- If object storage responds slowly or errors, slow flushes build up the WAL/buffer backlog and increase write latency.

### 7.2. Key WAL Settings

| Option | Default/meaning | Notes |
| --- | --- | --- |
| `--wal-flush-interval` | `1s`; interval to flush buffer to WAL | Shorter intervals raise I/O frequency; longer intervals reduce flush count but delay write acknowledgments |
| `--wal-files-per-snapshot` | `600`; number of WAL files grouped into one snapshot | Named `--wal-snapshot-size` prior to 3.11 |
| `--wal-max-buffered-writes` | `100000`; max write requests queued waiting for WAL flush | Enforced in 3.12+; hitting limit returns HTTP 429 |
| `--snapshotted-wal-files-to-keep` | `300`; snapshotted WAL files retained in object store | Flushed WALs are not deleted immediately; kept per snapshot retention |
| `--force-snapshot-max-age` | `1h`; max age of unsnapshotted WAL data | Prevents low-write data from lingering in WAL |

In 3.12+, if the buffer reaches `--wal-max-buffered-writes`, new writes can receive `429 Too Many Requests` with `wal buffer is full; writes are temporarily rejected, retry shortly`. This is intentional backpressure; inspect flushes and object storage before raising the buffer cap.

### 7.3. Diagnose WAL Backlog

1. Confirm Core version and object store type.
2. If using `file`, check `df -h`, `df -i`, and `du` on `--data-dir`.
3. If using a remote store, check object-store latency, errors, quotas, permissions, and network.
4. Read server logs to distinguish flush failures, snapshot failures, permission errors, and throttling.
5. Track write latency and HTTP 429/5xx rates.
6. Verify `--wal-flush-interval`, `--wal-files-per-snapshot`, and `--wal-max-buffered-writes` use the exact flag names for your version.

Never raise `--wal-max-buffered-writes` to mask prolonged storage failures. That grows the backlog, consumes RAM, and lengthens recovery.

## 8. WAL and Compaction in InfluxDB 3 Enterprise

### 8.1. Distinguish Parquet Engine vs Upgraded Storage Engine

The Enterprise Parquet engine (older un-upgraded clusters) organizes compaction in four levels L1–L4; data flows from WAL/snapshots into Parquet files merged over time by the compactor. The upgraded storage engine (default for new clusters from 3.11+) has WAL, snapshots, Gen0, and run sets; compaction defaults to a two-level time-disjoint layout.

Do not use TSM file counts or TSM metrics to evaluate Enterprise backlogs. Nor should you treat L1 run sets with temporarily overlapping time ranges under load in the upgraded engine as corruption; that can be a query-safe state while the compactor reconciles.

### 8.2. High WAL File Count in the Upgraded Engine

Enterprise documentation uses `system.pt_ingest_wal` to observe accumulated WAL files. Rising WAL counts can stem from:

- Merge operations falling behind the write rate.
- Insufficient flush concurrency.
- High object storage latency or failed requests.

Initial monitoring thresholds cited in performance tuning docs for the upgraded engine:

| Indicator | Healthy | Warning |
| --- | ---: | ---: |
| WAL file count | Under 50 | Over 100 |
| Gen0 file count | Under 100 | Over 200 |

These are reference baselines, not hard limits or guarantees for every cluster. Look at trends, ingest rates, file sizes, compactor capacity, and object-store latency.

### 8.3. Inspect WAL Flush and Tuning

Current upgraded engine options:

~~~bash
influxdb3 serve \
  --wal-flush-concurrency=8 \
  --wal-flush-interval=5s \
  --wal-buffer-size=30MB
~~~

These are tuning examples requiring benchmarking, not defaults to apply blindly. Raising concurrency enables parallel flushes but increases request volume to the object store. Larger intervals/buffers produce fewer, larger files at the cost of higher memory usage and potentially longer write acknowledgment waits. Test one change at a time and track WAL count, write latency, memory, and object-store throttling.

### 8.4. Slow Compaction and Growing Gen0

In the upgraded engine, steadily climbing Gen0 file counts signal compaction is falling behind. Common causes:

- `--compactor-input-size-budget` is too low for the write volume.
- Ingest rate exceeds merge capacity.
- `--snapshot-size` is too large, producing oversized or hard-to-process Gen0 files.
- Compactor lacks memory/CPU/I/O or object-store latency is high.

Remediation levers suggested by Enterprise docs:

~~~bash
influxdb3 serve \
  --compactor-input-size-budget=12GB \
  --snapshot-size=125MB
~~~

In distributed deployments, you can add dedicated compactor nodes via `--mode=compact` if topology and licensing permit. Only raise the budget when hosts have RAM headroom; the compaction budget limits input sizes of active jobs, not disk allocation.

### 8.5. Legacy Parquet Engine

For un-upgraded Enterprise Parquet engine clusters:

- Inspect compactor nodes, compaction logs, and object-store errors.
- Check file backlogs by table/time window and incomplete cycles.
- Confirm the compactor node is running, has read/write object-store permissions, and adequate resources.
- Do not apply upgraded engine `system.pt_ingest_wal`/Gen0 thresholds to legacy clusters.

In newer Enterprise versions, compaction logs may report cycle duration, planned/succeeded/failed plan counts, and input/output file counts. If a backlog stops growing after a table ceases receiving writes, it may simply be a steady backlog; prioritize backlog growth rate and job age over raw file counts.

## 9. Object Storage Errors in InfluxDB 3

### 9.1. Distinguish Local File Store vs Remote Object Store

InfluxDB 3 supports local filesystem (`file`), S3/S3-compatible (such as MinIO), Google Cloud Storage, and Azure Blob Storage. `memory`/`memory-throttled` do not persist data across shutdowns and are strictly for testing/development.

With `file`, inspect the filesystem containing `--data-dir`. With remote stores, investigate provider/network/API. Do not confuse local caches with authoritative data storage.

### 9.2. Common Error Matrix

| Log/signal | Possible cause | What to check |
| --- | --- | --- |
| `AccessDenied`, HTTP 403 | IAM/service account lacks permissions or policy denies | Read/write/list/delete object permissions, bucket policy, active process credentials |
| `NoSuchBucket`, HTTP 404 | Wrong bucket/container, region, endpoint, or prefix | Bucket name, region, endpoint, and path configuration |
| HTTP 429, `SlowDown`, throttling | Request rate/concurrency exceeds provider limit | Provider metrics/quotas, retry rate, concurrency, and connection pool |
| HTTP 500/502/503/504 | Transient provider/service/network failure or timeout | Provider status, DNS, routes, proxies, latency, and request timeouts |
| TLS handshake/certificate error | Invalid CA, certificate, hostname, or clock | Trust chain, endpoint hostname, SNI, CA config, and NTP |
| Signature mismatch | Wrong credentials, region, endpoint, or request signing | Secret/access keys, region, endpoint, clock, and proxy |
| Object PUT succeeds yet GET/LIST misses it | Backend lacks required consistency semantics | Strong read-after-write, strong list-after-write, and conditional PUT |
| Abnormal catalog/node state after object errors | Inconsistent catalog writes or deleted/missing objects | Preserve bucket, inspect catalog and object references, follow recovery procedures |

### 9.3. Object Store Consistency Requirements

InfluxDB 3 relies on the object store as the source of truth for catalog state. Backends must guarantee:

- **Strong read-after-write:** a GET immediately after a successful PUT must read the newly created object.
- **Strong list-after-write:** a LIST immediately after a PUT must see the new key.
- **Conditional PUT:** concurrent creations of the same key must serialize; one succeeds while competing requests receive `AlreadyExists`.

Backends lacking these semantics can cause catalog split-brain, stale reads on node startup, and node-state warnings. Never adopt an S3-compatible store solely because its API matches; verify actual semantics and deployment configuration.

### 9.4. Verify Credentials, Quotas, and Connectivity

For S3/S3-compatible:

- Confirm bucket, region, endpoint, and access role/keys.
- Verify policies cover all operations InfluxDB requires; read-only is insufficient for ingest/compaction.
- Check quotas, request rates, object counts, and provider throttling.
- Check proxies/firewalls/DNS directly from the InfluxDB host/container.

For GCS/Azure, check service accounts/storage accounts, credential mounts, containers/buckets, endpoints, and corresponding permissions. Never paste secrets into terminal transcripts, logs, or incident reports.

### 9.5. Retries and Connection Limits

InfluxDB 3 Enterprise exposes object-store flags such as `--object-store-connection-limit`, `--object-store-request-timeout`, `--object-store-max-retries`, and `--object-store-retry-timeout`. These govern concurrency, timeouts, and retries; they cannot fix broken IAM, bucket policies, DNS, or provider outages.

If the provider is throttling, raising retries/concurrency without limits can worsen the storm. Monitor error trends, latency, retry counts, and quotas; adjust one setting carefully within provider limits.

## 10. Quick Troubleshooting Decision Tree

~~~text
Disk usage or WAL growing?
        |
        +-- Filesystem 100% / inode 100%?
        |       |
        |       +-- Yes --> Identify mount, find large/log/deleted-open files,
        |       |           expand volume or safely clean outside data path.
        |       |
        |       +-- No --> Check WAL/compaction backlog and object store.
        |
        +-- InfluxDB 1.x/2.x TSM?
        |       |
        |       +-- Growing WAL + aging cache snapshot --> check tsm1_cache,
        |       |   storage_wal_size, compaction queue/failures, disk I/O.
        |       |
        |       +-- Growing compaction queue --> check disk/CPU/throughput,
        |           raise throughput carefully if I/O headroom exists.
        |
        +-- InfluxDB 3?
                |
                +-- object-store=file --> check data-dir filesystem.
                |
                +-- remote store --> check PUT/GET/LIST, IAM, quota,
                |   latency, throttling, TLS, and consistency.
                |
                +-- Enterprise upgraded engine --> check pt_ingest_wal,
                    Gen0 count, compactor health, and WAL flush concurrency.
~~~

## 11. Controlled Incident Workflow

1. **Record state:** edition/version, storage engine, node mode, object-store type, data/WAL path or bucket, start time, and write rate.
2. **Scope capacity exhaustion:** measure blocks/inodes per mount; check quotas and provider capacity.
3. **Measure backlog:** TSM checks WAL directory, cache snapshot age, queued/active/failed compactions; Core checks WAL flush/snapshot logs and object-store errors; Enterprise upgraded checks `system.pt_ingest_wal`, Gen0, and compactor metrics; Enterprise Parquet checks legacy compactor cycles/backlogs.
4. **Shed load if needed:** lower Telegraf polling rates, batch rates, or temporarily pause producers; use retries with exponential backoff and jitter.
5. **Fix storage bottleneck:** expand disk/bucket, resolve quota/credential/network/provider issues, restore compactor/flushes, or tune throughput/concurrency.
6. **Wait for backlog to drain:** watch WAL file count/bytes, compaction queues, Gen0 counts, free disk, and write latency.
7. **Verify data:** confirm new writes succeed, recent time ranges query cleanly, and older data remains readable.
8. **Document post-incident:** root cause, affected ingest window, potential data gaps, config changes, and time for backlog to return to baseline.

## 12. Symptom and Remediation Table

| Symptom | First checks | Safe action |
| --- | --- | --- |
| `no space left on device` on write | Mount holding WAL/data, inodes, quotas | Add capacity or clean logs outside data path; then check WAL/compaction |
| Growing WAL directory, high TSM compaction queue | Cache snapshots, failed compactions, disk I/O | Fix disk/permissions, temporarily throttle ingest, tune throughput after benchmarking |
| Rising `storage_compactions_failed` | Shard/level error logs, filesystem, permissions | Fix I/O root cause; never delete TSM files |
| Core returns `429 wal buffer is full` | WAL flushes and object-store latency | Restore object store/flush throughput; retry clients with backoff |
| Enterprise `system.pt_ingest_wal` growing | Flush concurrency, merge rate, object-store latency | Measure load, carefully tune flush concurrency/interval/buffer |
| Gen0 count climbing steadily | Compaction budget, snapshot size, compactor capacity | Tune budget/snapshot size, add compactors if architecture permits |
| S3/MinIO returns 403 | IAM, bucket policy, secret rotation | Fix exact permissions/credentials; avoid overly broad admin grants |
| S3 returns 429/503 | Quotas/throttling/provider status | Lower concurrency or write bursts, check provider and retry policies |
| Startup/query reports missing object | Deleted object, wrong prefix/region, or consistency | Halt cleanup, preserve bucket and catalog, follow integrity/restore procedures |
| Disk shows free space yet writes fail | Inodes, read-only mount, permissions, quotas, I/O errors | Check `df -i`, mount flags, ACLs, kernel logs, and filesystem health |

## 13. Actions Never to Use as Quick Fixes

- Never `rm` WAL segments to free space.
- Never delete TSM/Parquet/`.pt` objects based on file age or filename.
- Never delete catalogs, checkpoints, snapshot manifests, or compactor metadata.
- Never disable compaction long-term just to ease writes temporarily without a capacity plan.
- Never raise WAL buffers/caches/budgets unboundedly to mask an I/O bottleneck.
- Never change bucket/prefix/region or node identity mid-incident without a migration/recovery plan.
- Never run cleanup/orphan deletion without verifying object references and backups.
- Never restart the entire cluster simultaneously to reset backlogs.

If missing or corrupted objects are suspected, preserve the remainder of the object store and logs. Use the reference-checking or backup-restore tools for your exact edition/engine, or escalate to storage owners before running cleanup.

## 14. Lab: Simulating WAL Backlog and Object-Store Failure

Run labs in a test environment. Never fill a production filesystem, delete live WAL/objects, or modify user-facing buckets.

### Step 1 — Identify the Engine

Record version, edition, storage engine, and WAL path or object-store provider. On InfluxDB 3 Enterprise, confirm Parquet engine vs upgraded storage engine.

### Step 2 — Collect Baselines

Record disk usage, inodes, WAL bytes/file counts, queued/active/failed compactions or engine-specific WAL/Gen0 counts. Record ingest rates and disk/object-store latency.

### Step 3 — Simulate TSM Pressure

In a v1/v2 lab, raise write rates carefully or use a dedicated small volume. Observe WAL/cache/compaction metrics and logs. Never drive the filesystem to 100%; halt testing before reaching unsafe thresholds.

### Step 4 — Simulate Object-Store Failure

In a dedicated lab bucket/MinIO instance, use test credentials lacking write permission or temporarily point to an unreachable test endpoint. Observe logs and WAL flush/write latency. Restore credentials/endpoint after testing.

### Step 5 — Verify Recovery

Restore connectivity/permissions, throttle ingest, and watch the backlog drain. Confirm queries on old data and new writes succeed.

### Step 6 — Test Controlled Tuning

Adjust a single flush concurrency, interval, or compaction budget parameter in test. Record before/after: WAL count, Gen0 count, write latency, memory, CPU, and object-store requests.

### Step 7 — Report

Document symptom, engine, metric/log evidence, root cause, configuration changes, backlog recovery time, and test stop conditions.

## 15. Production Checklist

- [ ] Accurately identified version, edition, and storage engine.
- [ ] Separated data/WAL/meta mounts from remote object storage.
- [ ] Checked blocks, inodes, quotas, mount flags, and disk I/O.
- [ ] Tracked growth rates of data, WAL, logs, and file counts over time.
- [ ] For TSM, monitored cache snapshot age, WAL size, and compaction queues/failures.
- [ ] For InfluxDB 2.x, scraped `storage_wal_size`, `storage_compactions_queued`, `storage_compactions_active`, `storage_compactions_failed`, and shard bytes.
- [ ] For Core, verified file vs remote object store and monitored WAL flush/snapshot errors.
- [ ] For Enterprise upgraded engine, monitored `system.pt_ingest_wal`, Gen0 count, and compactor health.
- [ ] For Enterprise Parquet engine, checked legacy compactor cycles/backlogs.
- [ ] Checked IAM/service accounts, buckets/containers, regions, endpoints, quotas, TLS, and provider status.
- [ ] Verified object store meets strong read-after-write, strong list-after-write, and conditional PUT.
- [ ] Throttled ingest or applied client backoff when needed.
- [ ] Never manually deleted WAL, TSM, Parquet, `.pt`, catalogs, or referenced objects.
- [ ] Aligned retention/downsampling changes with business requirements and tested impact.
- [ ] Changed one tuning knob at a time and benchmarked against representative load.
- [ ] Confirmed backlog drained to baseline; verified writes, queries, and historical data.
- [ ] Maintained independent backups and recovery runbooks matching edition/engine.

## 16. Official Documentation for Verification

1. [InfluxDB 1 OSS — TSM storage engine](https://docs.influxdata.com/influxdb/v1/concepts/storage_engine/): WAL, cache, snapshots, TSM files, and compactor.
2. [InfluxDB 1 OSS — Internal monitoring measurements](https://docs.influxdata.com/influxdb/v1/administration/monitor/measurements-internal/): `tsm1_cache`, `tsm1_engine`, and write/compaction statistics.
3. [InfluxDB 2 OSS — Metrics](https://docs.influxdata.com/influxdb/v2/reference/internals/metrics/): WAL size, cache, TSM file bytes, and compaction queue/active/failed.
4. [InfluxDB 2 OSS — Configuration options](https://docs.influxdata.com/influxdb/v2/reference/config-options/): compaction throughput and burst limits.
5. [InfluxDB 3 Core — Durability internals](https://docs.influxdata.com/influxdb3/core/reference/internals/durability/): write buffer, WAL persistence, snapshots, and Parquet storage.
6. [InfluxDB 3 Core — Configuration options](https://docs.influxdata.com/influxdb3/core/reference/config-options/): WAL flush, snapshots, WAL retention, and buffered write limits.
7. [InfluxDB 3 Core — Object storage requirements](https://docs.influxdata.com/influxdb3/core/object-storage/): provider semantics and consistency requirements.
8. [InfluxDB 3 Enterprise — Performance tuning](https://docs.influxdata.com/influxdb3/enterprise/admin/performance-tuning/): WAL/Gen0 thresholds, slow compaction, and tuning.
9. [InfluxDB 3 Enterprise — Storage engine configuration](https://docs.influxdata.com/influxdb3/enterprise/reference/storage-engine-config-options/): WAL flush, snapshots, compactor budgets, and object-store options.
10. [InfluxDB 3 Enterprise — Backup and restore](https://docs.influxdata.com/influxdb3/enterprise/admin/backup-restore/): engine-specific backup/restore for recovering object state.

**Key takeaway:** TSM 1.x/2.x prunes WAL files after snapshots successfully convert to TSM; InfluxDB 3 persists WAL/catalog/data via object storage and must be diagnosed per backend; Enterprise's upgraded engine uses dedicated WAL/Gen0/compactor backlogs. When disks fill up or object storage fails, preserve files and objects, fix the underlying bottleneck, and wait for backlogs to drain before restoring normal ingest loads.
