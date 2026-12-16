# Tracking Snapshot, Compaction, and Backup Progress

Snapshots, compaction, and backups typically run much longer than ordinary requests. They can read hundreds of gigabytes, create many new files, wait for locks, verify checksums, and retain both old and new data simultaneously. If logs record only a single “job started” line followed hours later by “job completed”, operators cannot tell whether work is progressing, stalled, running low on space, or finished copying data without publishing the result.

Progress tracking needs to show which stage a job is in, how much work is completed, how much remains, the current rate, estimated remaining time, checkpoints resumable after restart, and whether outputs have been published. For file persistence in Java, this information must connect to generations, sequences/watermarks, file inventories, and the storage commit protocol.

This article explains how to design job states and progress counters for snapshots, compaction, and backups; how to measure throughput and ETA without misleading operators; how to persist durable checkpoints; how to emit metrics, logs, and traces; and includes Java examples for instrumenting a long-running job. A key principle is that processing progress and data publication are two separate milestones: finishing reads/writes does not mean a snapshot, compaction, or backup has become a valid result.

## 1. What should tracking a long-running job answer?

A useful dashboard must quickly help operators answer:

- Which job is running, and for which storage root/generation?
- Which stage is the job in, and how long has it been in that stage?
- What is the work unit: bytes, records, files, partitions, or sequences?
- How much has been processed, and how was the total determined?
- What are the current read, write, verify, and publish rates?
- Has the job made progress recently?
- Is the job waiting on locks, I/O, disk space, KMS, or a remote backup target?
- Where is the latest checkpoint, and can it resume after a crash?
- Have outputs been forced, verified, and published?
- Did a failed job leave temporary/orphan data requiring cleanup?

Do not expose only a single overall percentage. A job may be 100% done copying yet not verified checksums; compaction may have finished writing output yet not swapped the manifest; a backup may have uploaded all files yet not published the backup catalog. Dashboards must display these stages separately.

## 2. Building a lifecycle for snapshots, compaction, and backups

The three job types have different steps, yet can share a common state machine:

| State | Meaning |
|---|---|
| CREATED | Job created and assigned a job ID. |
| QUEUED | Job waiting for a worker or resources. |
| WAITING | Worker running but intentionally waiting on a dependency such as lock, KMS, remote target, or disk capacity. |
| RUNNING | Actively executing a stage. |
| PAUSING | Stopping at a safe checkpoint. |
| PAUSED | Checkpoint saved and ready to resume. |
| VERIFYING | Verifying checksums, sequences, inventory, or invariants. |
| PUBLISHING | Publishing manifest/pointer/catalog. |
| SUCCEEDED | Output published and verified per contract. |
| FAILED | Job cannot continue automatically or exhausted retry policy. |
| CANCELLED | Job cancelled via controlled procedure. |
| NEEDS_ATTENTION | Resumable, but requires operator action on an external condition. |

Never mark `SUCCEEDED` as soon as the copy/merge loop finishes. For snapshots or compaction, a job succeeds only when the new generation is verified and the manifest commit completes. For backups, a job succeeds only when all required files are verified and the backup manifest/catalog is published.

### 2.1. Common stages

| Snapshot | Compaction | Backup |
|---|---|---|
| ACQUIRE_BARRIER | SELECT_INPUTS | PIN_SOURCE |
| PIN_SOURCE | READ_INPUTS | ENUMERATE_FILES |
| SCAN_OR_COPY | MERGE_RECORDS | COPY_OR_UPLOAD |
| WRITE_SNAPSHOT | WRITE_OUTPUT | VERIFY_CHECKSUMS |
| BUILD_INDEX | BUILD_INDEX | WRITE_BACKUP_MANIFEST |
| VERIFY_OUTPUT | VERIFY_OUTPUT | PUBLISH_CATALOG |
| PUBLISH_MANIFEST | PUBLISH_MANIFEST | RELEASE_SOURCE_PIN |
| RELEASE_OLD_SOURCE | CLEANUP_OLD_RUNS | RETENTION_HANDOFF |

Stage names should stay stable across versions so dashboards, alerts, and automation do not break whenever implementations change. New stages may be added, but never repurpose old names with different meanings.

### 2.2. Job state vs. output state

A job can enter `FAILED` while temporary output still exists; a job can enter `SUCCEEDED` while old-file cleanup still waits on another process. Therefore, distinguish:

- **Job state:** execution status of the worker.
- **Artifact state:** status of the snapshot/generation/backup artifact.
- **Storage state:** current active generation and committed watermark.
- **Cleanup state:** whether old/orphan files remain to be processed.

For example, a compaction job may produce output generation G52, verify it, and publish manifest G52. Cleanup of G51 is then delayed by a reader lease. Compaction is `SUCCEEDED`; cleanup backlog remains a separate metric. Do not keep the job in `RUNNING` indefinitely just because old files cannot yet be deleted.

## 3. Choosing the right progress units

Progress is meaningful only when both denominator and unit are known. Using the wrong unit can make a dashboard stay at 99% for hours or report 100% while crucial work remains.

### 3.1. Snapshot

Measurable quantities:

- Partitions/shards scanned.
- Source bytes read.
- Snapshot output bytes written.
- Records encoded.
- Files forced and verified.
- Index segments built.
- Committed sequences covered.

If a snapshot scans mutating data while running, the denominator must be frozen at the pinned source generation/watermark. Do not compute percentages against total current storage size while it continues to grow.

### 3.2. Compaction

Measurable quantities:

- Input runs/segments selected.
- Input bytes read.
- Records examined.
- Live records retained.
- Tombstones/old versions dropped.
- Output bytes written.
- Output files verified.
- Key ranges/partitions completed.

Do not divide output bytes by input bytes as a completion percentage. Compression, tombstone elimination, and duplicate version removal shrink output relative to input; output bytes may remain much smaller even when the job is nearly finished. Conversely, poorly compressible data can make output larger than input.

### 3.3. Backup

Measurable quantities:

- Files enumerated.
- Files copied/uploaded.
- Source and destination bytes.
- Files/bytes checksum-verified.
- Journal segments and sequence ranges saved.
- Dependencies/key references verified.
- Whether the backup manifest is published.

Small files and large files carry different costs. Report both file count and byte count. Percentage by file count can mislead if one file holds 90% of the bytes; percentage by bytes can hide many small files still awaiting verification. Dashboards should show both metrics.

## 4. Defining progress so it does not mislead

A minimal progress event should include:

| Field | Meaning |
|---|---|
| jobId | Unique ID for a single run. |
| jobType | `SNAPSHOT`, `COMPACTION`, or `BACKUP`. |
| state | Current lifecycle state. |
| stage | Specific stage currently running. |
| sourceGeneration | Pinned generation/manifest. |
| sourceWatermark | Source view sequence/checkpoint. |
| completedUnits | Units processed in the stage. |
| totalUnits | Known total units; null if undetermined. |
| bytesRead/bytesWritten | I/O performed. |
| filesCompleted/filesTotal | File inventory progress if applicable. |
| startedAt/updatedAt | Start time and latest update time. |
| checkpointId | Latest resumable checkpoint. |
| attempt | Attempt or resume count. |
| workerEpoch | Fencing token/epoch of the worker owning the job. |

Stage percentage:

\[
progress = \frac{completedUnits}{totalUnits} \times 100
\]

Display this only when `totalUnits` is known and greater than 0. If the total is unknown, display “determining” or the bytes/records processed so far—never fabricate a percentage.

### 4.1. Do not let the denominator shift arbitrarily

If a job keeps discovering more files or partitions while scanning, `totalUnits` increases and percentage can drop. There are two options:

- Freeze the inventory/source view before starting processing.
- Display a provisional total marked as an estimate; once the inventory locks, begin a progress phase with a stable denominator.

For backups, enumerate from a pinned manifest and freeze the file list. For compaction, lock the input run set before calculating totals. For snapshots, the committed watermark and source generation define the input dataset.

### 4.2. Weighted overall progress

An overall percentage can be derived across stages:

\[
P = \sum_{i=1}^{n} w_i p_i
\]

Where \(p_i\) is stage \(i\) progress from 0 to 1, \(w_i\) is the stage weight, and weights sum to 1. Weights must be grounded in empirical measurements or explicitly marked as estimates.

For example, backup stages include enumerate, copy, verify, and publish. If copying takes most of the time, copy weight can be higher. Nevertheless, overall progress never replaces state: when copy reaches 100% but verify is unfinished, the job remains in `VERIFYING`. Until the manifest is published, the backup is not a valid restore point.

Do not apply one fixed set of weights across all sizes/workloads if per-stage times vary widely. Display stage progress as the primary indicator and overall percentage as a secondary estimate.

## 5. Tracking snapshots from barrier to publish

A snapshot usually begins by establishing a consistent source view. This may be a pinned manifest generation and committed sequence C, or a snapshot barrier granted by the storage protocol.

### 5.1. Milestones to record

1. Job created and queued.
2. Writer barrier/sequence C acquired.
3. Source generation pinned.
4. Input inventory/partition list locked.
5. Scan/copy/serialization started.
6. Snapshot data files written.
7. Auxiliary indexes or metadata built.
8. Output forced and checksum-verified.
9. Snapshot manifest written and published.
10. Source pin released; old cleanup scheduled if applicable.

These timestamps separate barrier wait time from I/O time. If a snapshot takes 40 minutes and 35 minutes were spent in `ACQUIRE_BARRIER`, optimizing serialization speed will not fix the main problem.

### 5.2. Snapshot metrics

| Metric | Type | Purpose |
|---|---|---|
| snapshot_jobs_active | Gauge | Number of currently running jobs. |
| snapshot_stage_duration_seconds | Histogram | Duration per stage. |
| snapshot_bytes_scanned_total | Counter | Total bytes scanned. |
| snapshot_bytes_written_total | Counter | Total snapshot bytes written. |
| snapshot_records_written_total | Counter | Records encoded. |
| snapshot_partitions_completed_total | Counter | Total partitions completed across jobs. |
| snapshot_last_success_timestamp | Gauge | Timestamp of latest successful snapshot. |
| snapshot_source_watermark | Gauge | Sequence covered by snapshot. |
| snapshot_oldest_pending_age_seconds | Gauge | Age of oldest pending snapshot request. |

Counters should increase monotonically within a process lifetime. On process restart, exporter counters may reset; durable job progress must come from the checkpoint store rather than being inferred from reset metric counters.

### 5.3. Checking snapshot freshness

A snapshot can succeed technically yet already be stale relative to update rates. Track:

\[
snapshot\_lag = currentCommittedSequence - snapshotSequence
\]

If sequences are not in the same domain or belong to separate partitions, compute lag per partition or corresponding time/commit watermark. Do not subtract two sequences from different generations without a mapping.

Track both elapsed time since the last successful snapshot and sequence distance. Under low workload, small sequence lag does not imply a recent backup/snapshot; conversely, heavy workload can build huge sequence lag within minutes.

## 6. Tracking compaction and merge

Compaction has two progress groups: reading/merging inputs and publishing outputs. This area is commonly mismeasured because output bytes depend on compression, tombstones, and version elimination.

### 6.1. Locking the input set

Before merging, the job should record:

- Input run/segment IDs.
- Source manifest generation.
- Sequence range/watermark.
- Key range or partition.
- Expected input size.
- Reader/snapshot low watermark used for retention.

Freezing the input set gives progress a stable denominator. If writers create new runs after compaction starts, those new runs belong to a subsequent job or a separate delta tail; never silently add them to the active total.

### 6.2. Compaction metrics

| Metric | Meaning |
|---|---|
| compaction_input_bytes_total | Bytes read from input runs. |
| compaction_output_bytes_total | Bytes written to output. |
| compaction_records_examined_total | Records examined. |
| compaction_records_retained_total | Records retained. |
| compaction_tombstones_dropped_total | Tombstones eligible for removal. |
| compaction_runs_pending | Runs awaiting compaction. |
| compaction_backlog_bytes | Estimated bytes awaiting merge. |
| compaction_oldest_run_age_seconds | Age of oldest run. |
| compaction_publish_duration_seconds | Verification and publish duration. |
| compaction_last_success_timestamp | Timestamp of most recent successful compaction. |

Counters for retained/dropped records may only be finalized after scanning all inputs. While running, display current counts and mark them as non-final.

### 6.3. Measuring processing rate and backlog

Compaction throughput:

\[
throughput_{read} = \frac{\Delta inputBytes}{\Delta time}
\]

Backlog decreases only when compaction processes faster than ingestion creates new runs. Track:

- Input bytes/second.
- Output bytes/second.
- Ingest bytes/second.
- Backlog bytes and run count.
- Oldest run age.
- Lookup read amplification.
- Disk free space and compaction temporary space.

If backlog climbs continuously even though individual jobs report steady progress, compaction capacity is lower than data creation rate. That is a capacity issue, not just a single stuck job.

### 6.4. Publish progress differs from merge progress

Once record merging finishes, compaction still must:

1. Force output files.
2. Verify checksums, key ranges, sequences, and transaction boundaries.
3. Build/verify indexes.
4. Create the new generation manifest.
5. Force the manifest and publish the current pointer.
6. Wait for old readers to exit the previous generation before source cleanup.

Dashboards should display `MERGING 100%`, `VERIFYING`, `PUBLISHING`, or `CLEANUP_PENDING` per state. Never report the job complete at the end of the merge loop.

## 7. Tracking backups and recoverability

Backup progress must reflect both transferred data and restore capability. Completed uploads do not prove a backup is usable.

### 7.1. Backup stages

1. `PIN_SOURCE`: pin manifest/generation and committed watermark.
2. `ENUMERATE_FILES`: build inventory from manifest.
3. `COPY_OR_UPLOAD`: transfer files to backup target.
4. `VERIFY_CHECKSUMS`: verify size/checksums and sequence range.
5. `WRITE_BACKUP_MANIFEST`: write manifest artifact.
6. `PUBLISH_CATALOG`: publish backup ID/restore point.
7. `RELEASE_SOURCE_PIN`: release pinned source.

If backups use an incremental chain, verify that parent backups still exist and the sequence chain has no gaps. A new backup may finish uploading all files yet be unrestorable standalone if a parent was deleted.

### 7.2. Backup metrics

| Metric | Type | Meaning |
|---|---|---|
| backup_jobs_active | Gauge | Active backup jobs. |
| backup_files_total | Gauge | Total files in frozen inventories of active jobs. |
| backup_file_transfer_completions_total | Counter | File transfer completion events across jobs; retries may generate additional completion events. |
| backup_bytes_total | Gauge | Total expected bytes in inventories of active jobs. |
| backup_bytes_copied_total | Counter | Total bytes copied/uploaded across attempts. |
| backup_bytes_verified_total | Counter | Total bytes checksum-verified across attempts. |
| backup_transfer_bytes_per_second | Gauge | Current transfer throughput. |
| backup_verify_duration_seconds | Histogram | Verification duration. |
| backup_last_success_timestamp | Gauge | Timestamp of latest valid backup. |
| backup_committed_sequence | Gauge | Watermark of latest restore point. |
| backup_chain_depth | Gauge | Number of incrementals depending on a full backup. |
| backup_oldest_unarchived_segment_age_seconds | Gauge | Age of unarchived journal segments. |
| backup_restore_test_last_success_timestamp | Gauge | Most recent successful restore drill. |

Always separate bytes copied from bytes verified. If copy reaches 100% while verify is only 20%, the backup cannot be considered complete. A backup becomes a restore point only after its backup manifest/catalog is published.

### 7.3. RPO and RTO from operational metrics

Observed RPO can be estimated as the distance from the current committed watermark to the watermark of the latest valid backup. RTO is measured through restore drills:

- Artifact retrieval time.
- Checksum verification time.
- Key decryption/recovery time.
- Snapshot restore time.
- Journal replay time.
- Index rebuild time.
- Restored generation validation and publish time.

Do not infer RTO solely from backup speed. A backup created quickly can still restore slowly due to long journals, index rebuilds, or KMS access.

## 8. Estimating throughput and remaining time

For a stage with fixed total work:

\[
rate = \frac{completedUnits(t_2)-completedUnits(t_1)}{t_2-t_1}
\]

If `remainingUnits` is known:

\[
ETA = \frac{remainingUnits}{rate}
\]

Do not show an ETA when `rate` is 0, negative, or lacks sufficient samples. If a job is waiting on locks/KMS/remote endpoints, display `WAITING` with the reason instead of an infinite ETA.

### 8.1. Using measurement windows or smoothing

I/O speeds fluctuate due to page cache, competing compaction, network congestion, and varying file sizes. Computing rates over a short window can make ETA jump wildly. You can apply an exponential moving average:

\[
R_t = \alpha r_t + (1-\alpha)R_{t-1}
\]

Where \(r_t\) is the newly measured rate and \(\alpha\) tunes responsiveness. Present ETA as an estimate, update it periodically, and never promise an exact completion time.

### 8.2. Do not compute ETA across different stages

Copying, checksum verification, and manifest publishing have different throughputs. When transitioning stages, reset the rate window and ETA for the new stage. Total ETA can sum remaining stage estimates if a reliable historical model exists; otherwise, show “insufficient data”.

### 8.3. Detecting stalled jobs

A job may not increment bytes yet still be actively waiting on a barrier, lock, remote upload retry, or verifying a very large file. Track:

- `lastProgressAt`: last time counters advanced.
- `lastStateChangeAt`: last time state/stage changed.
- `lastHeartbeatAt`: whether the worker is alive.
- `waitReason`: reason for waiting.
- `retryCount` and `lastErrorClass`.

Distinguish `STALLED` from `WAITING`. `STALLED` means no heartbeat or no progress beyond threshold without a valid reason. `WAITING` is a known state governed by timeout/retry policies.

## 9. Metrics, logs, and traces complement each other

No single telemetry type answers every question.

| Type | Answers | Examples |
|---|---|---|
| Metrics | How many jobs, how big is the backlog, how fast? | Bytes/sec, queue depth, duration, last success. |
| Structured logs | Which stage did a specific job enter, what failed? | jobId, generation, checkpointId, errorCode. |
| Traces | Which component spent the time? | Acquire lock, read file, upload object, KMS call. |
| Durable job state | Where can a restart resume from? | Stage, input IDs, watermark, cursor, output IDs. |

### 9.1. Metrics should not use job ID as a label

Job IDs change continuously. Placing `jobId`, file paths, or entity keys in metric labels can cause unbounded time-series growth. Use low-cardinality labels:

- `job_type`: snapshot/compaction/backup.
- `stage`: bounded set of stages.
- `result`: success/failure/cancelled.
- `storage_tier` or `target_class` if values are bounded.

Put `jobId`, file paths, and transaction IDs into structured logs/traces to investigate individual runs.

### 9.2. Structured logs for stage transitions

Each stage transition event should contain:

- `timestamp`.
- `job_id`.
- `job_type`.
- before/after `state` and `stage`.
- `source_generation` and `watermark`.
- `checkpoint_id`.
- `attempt` and `worker_epoch`.
- `completed_units`/`total_units` if known.
- `bytes_read`/`bytes_written`.
- `duration_ms`.
- `reason`/`error_code` if applicable.

Never log business payloads, encryption keys, secrets, paths containing sensitive data, or full records. Use controlled relative file IDs or segment IDs.

### 9.3. Traces for long-running jobs

You can create a trace for a job with spans per stage. Jobs lasting hours may exceed tracing backend retention/limits; in that case, split traces by stage or checkpoint and link via `jobId` in logs. Do not hold a single span open indefinitely if the backend does not support it.

Useful spans:

- `acquire-writer-barrier`.
- `pin-source-generation`.
- `scan-input`.
- `write-output`.
- `force-output`.
- `verify-checksums`.
- `publish-manifest`.
- `release-reader-pin`.
- `cleanup-old-generation`.

Traces locate slow stages, metrics show overall trends, and durable job state enables resumption.

## 10. Persisting durable progress checkpoints

In-memory metrics vanish on process restart. To resume, a job needs durable checkpoints accurately describing completed work and which source is being processed.

A checkpoint should include:

| Field | Meaning |
|---|---|
| jobId/jobType | Identifies the job. |
| checkpointVersion | Checkpoint format version. |
| state/stage | Workflow position. |
| sourceGeneration | Pinned source. |
| sourceManifestHash | Proves the source manifest has not changed. |
| sourceWatermark | Selected sequence/checkpoint. |
| inputSetHash | Fingerprint of the locked input list. |
| cursor/partition | Next scan/merge position. |
| completedUnits | Committed progress. |
| outputFileIds | Created and verified outputs. |
| outputChecksums | Checksums of completed outputs. |
| workerEpoch | Worker fencing token. |
| updatedAt/attempt | Timestamp and attempt count. |

### 10.1. Checkpoint only at safe boundaries

If a checkpoint claims 10,000 records were processed while output forced only 9,500 records, resumption may skip 500 records. The safe order is usually:

1. Write output batch.
2. Force output or commit batch per durability contract.
3. Write checkpoint describing the completed batch.
4. Force and atomically replace checkpoint.

If a crash occurs between steps 2 and 3, resumption can reprocess the batch; outputs must support deduplication or be written into temporary segments with identity. If the checkpoint is written before outputs become durable, the job may skip unpersisted data.

### 10.2. Checkpoints need not be updated on every record

Checkpointing after every record can cause heavy write amplification. Choose checkpoint intervals based on:

- Batch size.
- Maximum acceptable reprocessing time.
- Cost of writing/forcing checkpoints.
- Size of buffered output.
- Retry/duplicate risk and idempotency support.

You can checkpoint per partition, per segment, or per sufficiently large batch. For jobs that cannot resume cleanly, explicitly state that restarts begin from scratch and clean up temporary outputs before rerunning.

### 10.3. Resume must verify source identity

Never resume using an old cursor if the source generation has changed or input runs have been cleaned up. Compare `sourceGeneration`, manifest hash, watermark, and `inputSetHash`. On mismatch, the job must transition to `NEEDS_ATTENTION` or restart from a fresh input set per policy; never continue with a meaningless cursor.

### 10.4. Job lease and fencing

When a worker dies, another worker can take over the job. Each claim must increment `workerEpoch`/fencing token. Every checkpoint/output publication must verify the current epoch. An old worker reviving after a pause must not be allowed to keep writing with a stale token.

Do not rely solely on heartbeats to decide ownership. Heartbeats show a worker appears alive; fencing tokens protect storage when two workers both believe they own the job.

## 11. Java: stage-based progress instrumentation

The example below uses Java 17 and does not depend on any specific metrics library. `ProgressSink` is an adapter that sends events to JMX, Micrometer, OpenTelemetry, or structured logs depending on the system.

~~~java
import java.time.Instant;
import java.util.concurrent.atomic.AtomicLong;

record JobProgress(
        String jobId,
        String jobType,
        String state,
        String stage,
        String sourceGeneration,
        long sourceWatermark,
        long completedUnits,
        long totalUnits,
        long bytesRead,
        long bytesWritten,
        Instant updatedAt) {

    boolean hasKnownTotal() {
        return totalUnits > 0;
    }

    double stagePercent() {
        if (!hasKnownTotal()) {
            return Double.NaN;
        }
        double ratio = (double) completedUnits / totalUnits;
        return Math.max(0.0, Math.min(100.0, ratio * 100.0));
    }
}

interface ProgressSink {
    void publish(JobProgress progress);
}

final class ProgressTracker {
    private final String jobId;
    private final String jobType;
    private final String sourceGeneration;
    private final long sourceWatermark;
    private final ProgressSink sink;
    private final AtomicLong completedUnits = new AtomicLong();
    private final AtomicLong bytesRead = new AtomicLong();
    private final AtomicLong bytesWritten = new AtomicLong();

    private volatile String state = "RUNNING";
    private volatile String stage = "INITIALIZING";
    private volatile long totalUnits = -1;

    ProgressTracker(String jobId, String jobType,
                    String sourceGeneration, long sourceWatermark,
                    ProgressSink sink) {
        this.jobId = jobId;
        this.jobType = jobType;
        this.sourceGeneration = sourceGeneration;
        this.sourceWatermark = sourceWatermark;
        this.sink = sink;
    }

    synchronized void beginStage(String nextStage, long expectedUnits) {
        stage = nextStage;
        totalUnits = expectedUnits > 0 ? expectedUnits : -1;
        completedUnits.set(0);
        publish();
    }

    void addWork(long units, long readBytes, long writtenBytes) {
        if (units < 0 || readBytes < 0 || writtenBytes < 0) {
            throw new IllegalArgumentException("Progress values must be non-negative");
        }
        completedUnits.addAndGet(units);
        bytesRead.addAndGet(readBytes);
        bytesWritten.addAndGet(writtenBytes);
        publish();
    }

    synchronized void changeState(String nextState) {
        state = nextState;
        publish();
    }

    private void publish() {
        sink.publish(new JobProgress(
                jobId,
                jobType,
                state,
                stage,
                sourceGeneration,
                sourceWatermark,
                completedUnits.get(),
                totalUnits,
                bytesRead.get(),
                bytesWritten.get(),
                Instant.now()));
    }
}
~~~

This is an in-process counter to illustrate instrumentation. Real implementations should emit events in batches or at intervals rather than sending telemetry for every single record. `ProgressSink` should enqueue events into a bounded queue without blocking the storage thread; exporter failures must be handled inside the adapter and increment a telemetry-error counter rather than failing storage transactions. If the queue fills up, intermediate progress events can be coalesced/dropped because durable checkpoints are the source of truth for resumption. If multiple threads call `addWork`, `AtomicLong` protects the counters; however, stage transitions must be coordinated so work from an old stage is not added to the new stage. You can use a single worker per job or attach a stage epoch to events.

A `totalUnits` value of `-1` means the total is unknown; adapters must not convert it into 0% or 100%. For a stage whose total is 0 because there is no input, complete the stage via an explicit state transition instead of dividing by 0. In this example, `bytesRead` and `bytesWritten` are cumulative counters across the entire job, whereas `completedUnits` resets per stage. Job state and stage must be persisted separately if resumption across process restarts is needed.

## 12. Java: writing checkpoints atomically

Checkpoints are operational data yet affect correctness on resume. Write them using a temporary file in the same directory, force the contents, and perform an atomic replace verified for the filesystem/provider. The example below illustrates writing pre-serialized bytes:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;
import java.util.UUID;

static void writeCheckpoint(Path checkpointPath, byte[] encoded)
        throws IOException {
    Path parent = checkpointPath.toAbsolutePath().getParent();
    Files.createDirectories(parent);
    Path temporary = parent.resolve(
            checkpointPath.getFileName() + ".tmp-" + UUID.randomUUID());

    try {
        try (FileChannel channel = FileChannel.open(
                temporary,
                StandardOpenOption.CREATE_NEW,
                StandardOpenOption.WRITE)) {
            ByteBuffer buffer = ByteBuffer.wrap(encoded);
            while (buffer.hasRemaining()) {
                int written = channel.write(buffer);
                if (written <= 0) {
                    throw new IOException("Checkpoint write made no progress");
                }
            }
            channel.force(true);
        }

        Files.move(temporary, checkpointPath,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING);
        // Directory metadata durability must be handled per platform.
    } catch (IOException failure) {
        try {
            Files.deleteIfExists(temporary);
        } catch (IOException cleanupFailure) {
            failure.addSuppressed(cleanupFailure);
        }
        throw failure;
    }
}
~~~

This snippet assumes `checkpointPath` resides in a controlled storage directory and all checkpoint writers are serialized by lock/epoch. It does not perform directory sync because Java NIO does not support that operation portably across providers. If atomic move is unsupported, a tested alternative protocol is required; never silently fall back to overwriting the live file in place while claiming atomicity.

Checkpoints must carry a version, checksum, and source identity. When reading, validate before resuming. If a checkpoint is corrupted, fall back to a prior checkpoint or restart the stage per policy; never guess cursors from file sizes.

## 13. Alerting: detecting slowdowns, stalls, and space exhaustion risks

Alerts should reflect operational impact instead of simply firing whenever a counter sits idle.

### 13.1. Stalled jobs

Alertable conditions:

- Missing heartbeats past deadline.
- `completedUnits` and byte counters unchanged beyond threshold while the job is not `WAITING`.
- `RUNNING` stage exceeds historical p95/p99.
- Retry count climbing continuously.
- Job stuck in `PUBLISHING` for too long.

Thresholds must reflect workload and stage type. Checksum verification of a huge file may take time without updating record counts; meanwhile, verified bytes or heartbeats must continue advancing.

### 13.2. Stale snapshots

Alert when:

- Time since last successful snapshot exceeds policy.
- Sequence/time lag exceeds threshold.
- Snapshot queue age climbs.
- Snapshots repeatedly fail at the same stage.

Snapshot freshness is a separate signal from job duration. A fast snapshot job that runs only weekly still violates a daily policy.

### 13.3. Compaction backlog

Alert when:

- Backlog bytes or run counts grow continuously.
- Oldest run age exceeds retention/latency budget.
- Compaction throughput lags ingest throughput over a sustained period.
- Read amplification or lookup p99 rises.
- Disk free space is insufficient for compaction output and source coexistence.

Do not alert solely on active compaction job counts. One large job can drain backlog effectively; many small jobs can contend on I/O and slow down the system.

### 13.4. Backup freshness and integrity

Alert when:

- No backup has `SUCCEEDED` within the policy interval.
- Backup committed watermark falls far behind the current watermark.
- Journal archive has gaps or unuploaded segments sit too long.
- Copy finished but verification failed.
- Backup manifest remains unpublished.
- KMS/key version is inaccessible.
- Restore drill is overdue or failed.

A backup that succeeds in uploading without periodic restore testing still leaves unverified risk.

### 13.5. Disk headroom

Snapshots and compaction typically require source and output to coexist. Track:

- Disk free bytes.
- Snapshot temporary bytes.
- Pending compaction output bytes.
- Backup staging bytes.
- Orphan/temp bytes.
- Retained old generation bytes waiting on reader release.

Alert before free space drops below what is needed to complete publication. If space runs short, the job should transition to `NEEDS_ATTENTION`/`PAUSED` with a checkpoint; never delete the source to free space before commit.

## 14. Operational dashboards and runbooks

A dashboard can be split into four areas:

### 14.1. Active jobs

Display job ID, job type, state, stage, source generation, watermark, elapsed time, last progress time, bytes/units completed, and ETA. Job IDs can link to logs/traces instead of acting as metric labels.

### 14.2. Freshness and backlog

Display:

- Snapshot age and sequence lag.
- Backup age and committed watermark.
- Oldest unarchived journal segment.
- Compaction backlog bytes/run count.
- Oldest run age.
- Reader-pinned generations blocking cleanup.

### 14.3. Resource pressure

Display disk free space, I/O throughput, queue bytes, worker concurrency, remote upload throughput, KMS latency, and retry counts. Place resource dashboards alongside job progress so operators see whether slowness stems from storage or external dependencies.

### 14.4. Recent outcomes

List recent job successes/failures, per-stage durations, error classes, artifact IDs, committed watermarks, and checkpoints. Avoid logging payloads or secrets.

### 14.5. Runbook when a job stalls

1. Check heartbeat and `workerEpoch` to confirm the worker still owns the job.
2. Check stage and `waitReason`: lock, disk, remote target, KMS, or I/O.
3. Inspect `lastProgressAt` and counters over time windows.
4. Check disk free space and staging usage.
5. Check reader leases/manifest pins if publishing or cleanup is blocked.
6. Review recent errors and retry counts.
7. If the worker died, verify leases/fencing and resume from a valid checkpoint.
8. After resuming, verify source generation/input hash before continuing.
9. Clean up orphans only after inspecting manifests, backup catalogs, and reader references.

Do not manually delete temporary files or lock files simply because a dashboard shows an old job. First determine job ownership, checkpoints, and file references.

## 15. Testing progress monitoring

Monitoring requires testing as well. Incorrect counters can lead operators into dangerous decisions even when storage data itself is intact.

| Scenario | Expected verification |
|---|---|
| Job starts | Has job ID, state, stage, and source watermark. |
| Total unknown | UI shows indeterminate; no division by 0. |
| Stage changes | Stage progress resets to new denominator; overall job does not report success. |
| Job restarts | Progress loads from checkpoint; attempt increments and counters are not double-counted. |
| Stale worker revives | Old fencing token cannot write checkpoints/outputs. |
| Copy finishes, verify unfinished | Job in `VERIFYING`; backup not `SUCCEEDED`. |
| Merge finishes, publish unfinished | Job in `PUBLISHING`; old manifest remains current. |
| Publish finishes, cleanup pending | Artifact succeeded; cleanup backlog shown separately. |
| Exporter counter resets | Durable job progress is preserved. |
| ETA rate is 0 | No bogus ETA shown; indicates `WAITING`/`STALLED`. |
| Files added after pinning source | Does not alter input set of the running job. |
| Corrupted checkpoint | Does not resume from an unverified cursor. |
| Metrics with many jobs | Does not create unbounded label cardinality from jobId/path. |
| Backup chain missing parent | Does not publish a valid restore point. |

### 15.1. Fault injection

Place breakpoints:

- After writing an output batch but before checkpointing.
- After checkpointing but before publishing stage state.
- After verification but before manifest/catalog publish.
- After publishing but before writing job `SUCCEEDED`.
- After job state succeeds but before releasing the source pin.

After restart, the job manager must determine state from durable artifacts/manifests and checkpoints. Do not trust a “success” log line if manifest commit did not happen; conversely, do not blindly rerun the entire job if the artifact was published while the status file was not yet updated.

## 16. Common mistakes

| Mistake | Consequence | Correct approach |
|---|---|---|
| Logging only start and finish | Unknown what the job is doing. | State, stage, counters, and heartbeats. |
| Using file size as committed progress | Includes uncommitted bytes or mutating files. | Use source watermark and completed work units. |
| Output bytes/input bytes as compaction percent | Compression/tombstones distort denominator. | Measure input records/bytes processed and stages separately. |
| 100% copy means backup done | Unverified and manifest unpublished. | Mark `SUCCEEDED` only after verify and catalog commit. |
| Writing checkpoint before output is durable | Resume may skip unwritten data. | Force output before checkpointing. |
| Checkpointing every record | High write amplification and latency. | Checkpoint at safe batch/segment boundaries. |
| Always displaying an ETA | Zero rates or stage transitions make estimates meaningless. | Per-stage ETA with smoothing and unknown state. |
| Job ID as metric label | Unbounded cardinality growth. | Job ID in logs/traces, bounded metric labels. |
| Heartbeat equated with ownership | Old worker can revive and write concurrently. | Lease combined with fencing epoch. |
| Job `FAILED` assumed to mean no output | Output may have published before status update. | Recovery reconciles manifests/artifacts and job state. |
| Cleanup rolled into compaction success | An old reader can hold files open for long. | Track cleanup backlog separately. |

## 17. Snapshot, compaction, and backup monitoring checklist

- [ ] Every job has a stable `jobId`, `jobType`, `attempt`, and `workerEpoch`.
- [ ] Lifecycle states and stages are clearly defined, including `WAITING`/`PAUSED`/`VERIFYING`/`PUBLISHING`.
- [ ] Source generation, manifest hash, and committed watermark are recorded.
- [ ] Input set is pinned/frozen before computing totals.
- [ ] Progress uses appropriate units: bytes, records, files, partitions, or sequences.
- [ ] Unknown totals are represented as unknown, never creating fake percentages.
- [ ] Snapshot progress separates barrier, scan/write, verify, and publish.
- [ ] Compaction measures input bytes/records, output bytes, backlog, and oldest run age.
- [ ] Backup separates copied bytes from verified bytes and catalog publication.
- [ ] Jobs reach `SUCCEEDED` only after commit/publish per durability contract.
- [ ] Throughput/ETA use measurement windows and reset per stage.
- [ ] Heartbeats, `lastProgressAt`, `waitReason`, and retry counts are tracked.
- [ ] Checkpoints store source identity, cursor, outputs, and fencing epoch.
- [ ] Outputs are forced/committed before checkpoints confirm completion.
- [ ] Resumption verifies source generation and input set hash.
- [ ] Metrics use low-cardinality labels; job IDs belong in logs/traces.
- [ ] Structured logs include stage transitions and error classes without secrets/payloads.
- [ ] Alerts exist for snapshot freshness, compaction backlog, backup freshness, and disk headroom.
- [ ] Cleanup backlog and reader-pinned generations are displayed separately.
- [ ] Tests cover restarts, stale workers, checkpoint corruption, and crashes during verify/publish.
- [ ] Restore drills are tracked as a backup reliability indicator.

## Conclusion

Tracking snapshot, compaction, and backup progress requires combining lifecycle state, stage, work units, watermarks, throughput, checkpoints, and publish status. Snapshots must identify which source view was captured; compaction must separate merged inputs from verified/published outputs; backups must distinguish copied bytes from verified bytes and published restore points.

Metrics reveal trends and backlogs, structured logs/traces explain specific jobs, and durable checkpoints enable restarts to resume. Freeze the input set before calculating progress, avoid using file sizes or output bytes as arbitrary denominators, and mark `SUCCEEDED` only after the commit point. When a job stops making progress, dashboards should distinguish a dead worker from waiting on resources, being blocked by a reader lease, or executing verification/publication. That way, operators can intervene accurately without corrupting data or deleting files that are still referenced.
