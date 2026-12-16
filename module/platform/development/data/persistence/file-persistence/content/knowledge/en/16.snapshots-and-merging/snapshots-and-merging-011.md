# Evaluating Rewrite Cost and Required Temporary Disk Space

## 1. Why Must Rewrite Cost Be Calculated?

In file-based data stores, snapshots and merges/compaction typically produce a new version of data by reading existing data, filtering or combining live records, and writing the results to other files. This approach yields consistent snapshots, removes obsolete data, or consolidates many segments into fewer files.

In exchange, the system must rewrite an amount of bytes that can be vastly larger than the new business data generated. A full snapshot may rewrite the entire state even if only a tiny fraction changed during the last interval. A merge may read many segments and rewrite almost all live data.

Without upfront estimation, the operation can:

- Increase write amplification and I/O time.
- Increase latency for writers sharing the same device.
- Consume extra disk space because input files and temporary outputs coexist.
- Fail with out-of-space errors mid-way.
- Fill the volume, impacting active logs and other services.
- Prolong recovery time if multiple old generations or segments must be kept.

Cost evaluation must answer two distinct questions: how many bytes must be read/written, and how much extra free disk space is needed at peak usage.

## 2. Distinguishing Logical Data Volume and Physical I/O Volume

Suppose the application receives 100 MiB of business updates. Those bytes are the new logical data volume. Yet to create a snapshot, the system may write an 8 GiB state. To merge, the system may read 12 GiB of input segments and write 9 GiB of output.

Quantities to track:

| Quantity | Meaning |
| --- | --- |
| Logical bytes | New or modified data bytes received by the application |
| Input bytes | Bytes that must be read from source files/segments |
| Output bytes | Bytes of the snapshot or post-merge segments |
| Physical bytes written | Bytes actually written to the storage layer |
| Temporary bytes | Space occupied by temporary files and unpublished outputs |
| Retained bytes | Old data still needing retention after publishing the new version |
| Peak free-space demand | Free space required at peak usage |

Both reads and writes consume I/O, yet only writes increase bytes written to the device. Therefore, report write amplification separately from total I/O amplification.

## 3. What Is Write Amplification?

Write amplification (WA) describes the ratio between bytes written at the measured layer and logical bytes produced by the workload:

\[
WA = \frac{\text{Physical bytes written}}{\text{Logical bytes changed}}
\]

For example, the application receives 1 GiB of logical changes while in the same period writing 5 GiB of logs, 8 GiB of snapshots, and 2 GiB of manifests/indexes. If all are measured at the same layer, total writes are 15 GiB and WA is roughly 15.

Clearly state the measurement layer. You can measure:

- At the application layer: bytes passed to `FileChannel`.
- At the filesystem layer: bytes written by the filesystem.
- At the device layer: bytes reported written by the device, which may include metadata and internal activity.

Layers do not necessarily share identical numbers. Compression, caching, filesystem journaling, copy-on-write, and controllers can cause physical writes to differ from application-requested bytes.

In this lesson, the logical-bytes denominator is the data volume written or modified by the workload at the application boundary over the same measurement window. This is a workload-level ratio for comparing snapshot/merge costs; it is not identical to internal SSD or filesystem write amplification. When measuring at the device level, use host-sent bytes and device-actually-written bytes according to the measurement tool's definitions.

WA is not a standalone quality metric. A large snapshot can raise WA yet drastically cut RTO. Evaluate it together with durability, recovery time, latency, and device endurance.

## 4. Cost of a Full Snapshot

Suppose the current state has size `S` bytes. Each time a full snapshot is taken, the application serializes and writes roughly `S` bytes, plus headers, indexes, and metadata.

If the snapshot interval is `Δ` seconds, the approximate average snapshot write rate is:

\[
SnapshotWriteRate = \frac{S}{\Delta}
\]

Example:

- State size `S = 12 GiB`.
- Snapshot interval `Δ = 30 minutes = 1,800 seconds`.
- On average, the system must write about 6.83 MiB/s solely for snapshots.

This calculation excludes logs, indexes, manifests, retries, and overlapping snapshot runs. Snapshots can create heavy I/O bursts even when the average rate is modest.

If each interval sees only `D` bytes of new logical data, full snapshot rewrites relative to logical changes are:

\[
WA_{snapshot} \approx \frac{S}{D}
\]

This is the ratio of snapshot rewrites to logical changes within the interval, not a measurement of internal device write amplification. When `S` far exceeds `D`, full snapshots incur substantial rewrite overhead. In return, full snapshots are self-contained, easy to load, and require no prior delta chain.

## 5. Cost of Incremental Snapshots

Incremental snapshots record only changes since a base snapshot. If changes within the interval total `D` bytes, writes can stay close to `D` plus changed metadata and indexes.

Advantages:

- Reduces bytes written when changes are small compared to total state.
- Reduces output size per interval.
- Enables more frequent snapshots at lower cost.

Limitations:

- Recovery must load the base snapshot and apply multiple deltas.
- Deltas depend on base generation and ordering.
- One missing or corrupted delta can render subsequent generations unusable.
- Retention is more complex because the full dependency chain must be preserved.
- Many small deltas can increase file-open counts and metadata overhead.

Incremental snapshots reduce write amplification at the risk of increasing read amplification and recovery complexity. Cap chain length and periodically create new full snapshots.

## 6. Read and Write Cost of Merge/Compaction

Suppose a group of segments is merged:

- Total input size is `I`.
- After removing tombstones, duplicate records, or expired data, output size is `O`.
- New logical data arriving during the merge interval is `D`.

A merge typically reads roughly `I` bytes and writes roughly `O` bytes. Approximate total I/O:

\[
MergeIO \approx I + O
\]

Write cost alone:

\[
MergeWriteAmplification \approx \frac{O}{D}
\]

Total I/O amplification:

\[
MergeIOAmplification \approx \frac{I + O}{D}
\]

These ratios are meaningful only when `D` is nonzero and measured over the same interval. If the workload generates zero logical changes during the merge, WA under the formula above is undefined; report absolute bytes read and bytes written instead.

For example, merging 10 GiB of input into 7 GiB of output while the application receives only 512 MiB of logical changes:

- Input read: 10 GiB.
- Output write: 7 GiB.
- Total I/O: roughly 17 GiB.
- Relative write amplification: `7 / 0.5 = 14x`.
- Relative I/O amplification: `17 / 0.5 = 34x`.

This is a simplified model; indexes, checksums, compression, and retries can increase costs.

## 7. Output Can Be Larger Than Input

Do not assume `O` is always smaller than `I`. Output can grow larger due to:

- New headers or indexes.
- Alignment and block padding.
- Ineffective compression on already compressed or encrypted data.
- Schema changes lengthening records.
- Added checksums, Bloom filters, or metadata.
- Compaction migrating data into a newer format.
- Merges retaining multiple versions because snapshot readers still reference them.

When budgeting space, use conservative estimates. You can compute:

\[
O_{budget} = I \times expansionFactor
\]

Where `expansionFactor` is measured from the worst-case tested workload. Without empirical numbers, use a safety factor greater than 1 rather than assuming output is guaranteed smaller than input.

## 8. Temporary Disk Space Generated When Creating Snapshots

When creating a new snapshot, the old snapshot must remain until the new one is written, forced, verified, and published. If the new snapshot is written to a temporary file, both occupy space during creation.

~~~text
Before creation:
  snapshot-old.dat        12 GiB
  log segments             4 GiB

During creation:
  snapshot-old.dat        12 GiB
  .snapshot-new.tmp       12 GiB
  log segments             4 GiB

After publish, before retention:
  snapshot-old.dat        12 GiB
  snapshot-new.dat        12 GiB
  log segments             4 GiB

After safe retention:
  snapshot-new.dat        12 GiB
  log segments             4 GiB
~~~

If snapshot output has size `O`, additional free space needed just for writing the temporary file is roughly `O`. The old snapshot is already counted in used space so it is not added again to current free space requirements; however, it must be included when calculating total volume capacity.

If an extra old generation is kept for fallback, that old generation continues occupying space after publish. Do not mistakenly assume an atomic move immediately frees the old copy if the design retains that generation.

## 9. Temporary Disk Space Generated When Merging Segments

During a merge, source segments must remain until output is completely written, forced, verified, and published. Deleting inputs early and failing mid-merge can lose the recovery path.

~~~text
Before merge:
  input-041.log            3 GiB
  input-042.log            4 GiB
  input-043.log            3 GiB

During merge:
  input-041.log            3 GiB
  input-042.log            4 GiB
  input-043.log            3 GiB
  .merged-044.tmp          7 GiB

After publish, before deleting inputs:
  input-041.log            3 GiB
  input-042.log            4 GiB
  input-043.log            3 GiB
  merged-044.log           7 GiB

Once inputs are no longer referenced by readers/backups:
  merged-044.log           7 GiB
~~~

If `I = 10 GiB` and `O = 7 GiB`, the merge needs roughly 7 GiB of extra free space for output, plus new log data and a safety reserve. It does not need 17 GiB of extra free space because the 10 GiB of input already sits inside currently used space.

If merging multiple groups concurrently, sum temporary outputs across all groups that may run simultaneously. Limiting concurrency directly bounds peak disk usage.

## 10. Formula for Estimating Peak Space

At the start of an operation, source files already occupy space. Additional free space to reserve can be modeled as:

\[
FreeRequired = O + W + X + R
\]

Where:

- `O`: total temporary output size of snapshot/merge.
- `W`: new data that will be written while the operation runs, such as log appends.
- `X`: other temporary files that may coexist simultaneously.
- `R`: operational safety reserve.

Peak total volume usage:

\[
PeakUsed = ExistingUsed + O + W + X
\]

Where `ExistingUsed` already includes source segments, old snapshots, manifests, logs, and other existing data.

If an older generation is retained after publish, that space is already included in `ExistingUsed`. If the operation creates an additional local backup copy, add that copy to `X` or `O`.

Example:

- Temporary merge output `O = 7 GiB`.
- New logs arriving during merge `W = 1.5 GiB`.
- Auxiliary manifests/indexes/temps `X = 0.2 GiB`.
- Safety reserve `R = 5 GiB`.

Minimum free space desired at start is roughly 13.7 GiB. This is an estimate under stated assumptions, not an absolute guarantee.

## 11. Estimating New Logs Written During Merge

If writers keep appending while compaction runs, new logs also consume disk space.

This can be estimated as:

\[
W = WriteRate \times OperationDuration
\]

Example:

- Average log append rate is 8 MiB/s.
- Expected merge runtime is 240 seconds.
- New log data is roughly 1,920 MiB, or 1.875 GiB.

Use peak or high-percentile rates over the merge duration, not just long-term averages. If the merge slows down due to I/O contention, actual duration rises and `W` rises with it.

Set duration caps, pending log size limits, or backpressure when remaining space drops low. If writers cannot pause, reserve dedicated capacity for logs so compaction never consumes the entire volume.

## 12. Safety Reserves and System Limits

Never allocate all remaining free space to temporary outputs. The system needs headroom for:

- Active log writes and forces.
- Manifests or filesystem journals.
- Temporary files created by other processes.
- Directory metadata and inodes.
- Diagnostic logs, crash dumps, or operational files.
- Size variance from compression/indexes.
- Unallocatable space due to quotas or reservations.

The safety reserve can be a fixed value, a percentage of volume capacity, or the greater of the two:

\[
R = \max(R_{min}, \alpha \times VolumeCapacity)
\]

For instance, keep at least 5 GiB or 10% of the volume, whichever is larger. Actual ratios must reflect system scale, peak write rate, and operational policy.

Beyond bytes, consider inode/file entry counts. A merge creating thousands of small files can hit inode limits even when plenty of free bytes remain.

## 13. Estimating via FileStore in Java

Java NIO allows reading filesystem space information:

~~~java
import java.io.IOException;
import java.nio.file.FileStore;
import java.nio.file.Files;
import java.nio.file.Path;

static void requireFreeSpace(
        Path existingDirectory,
        long temporaryOutputBytes,
        long concurrentWriteBytes,
        long otherTemporaryBytes,
        long safetyReserveBytes) throws IOException {

    if (temporaryOutputBytes < 0
            || concurrentWriteBytes < 0
            || otherTemporaryBytes < 0
            || safetyReserveBytes < 0) {
        throw new IllegalArgumentException("Estimated space cannot be negative");
    }

    long required;
    try {
        required = Math.addExact(temporaryOutputBytes, concurrentWriteBytes);
        required = Math.addExact(required, otherTemporaryBytes);
        required = Math.addExact(required, safetyReserveBytes);
    } catch (ArithmeticException e) {
        throw new IOException("Total reserved space overflow", e);
    }

    FileStore store = Files.getFileStore(existingDirectory);
    long usable = store.getUsableSpace();

    if (usable < required) {
        throw new IOException(
                "Insufficient free space: need " + required
                + " bytes, available " + usable + " bytes");
    }
}
~~~

Pass an existing directory on the exact filesystem hosting temporary files. If outputs write to another volume, check the `FileStore` of that target volume.

`getUsableSpace()` is a point-in-time snapshot at invocation. It does not reserve space and cannot prevent other processes from consuming space immediately afterward. User, container, or filesystem quotas can make usable space lower than total volume space. Always handle `IOException` or actual out-of-space errors during writes.

## 14. Space Checks Alone Do Not Reserve Space

A common design mistake:

1. Check and see 20 GiB free.
2. Two compaction tasks both see 20 GiB.
3. Each task plans to write 12 GiB of output.
4. Both start.
5. Combined output needs 24 GiB; the volume runs out of space mid-way.

Checking space and starting writes is not an atomic operation. Capacity budgeting must be coordinated:

- Allow only one large compaction at a time.
- Use a semaphore or scheduler limiting total allocated temporary output.
- Enforce application-layer quotas/reservations for internal tasks.
- Keep dedicated space for log appends and essential metadata.
- Update reservations as actual output grows.

An internal reservation only coordinates cooperating processes. It does not stop external processes or the OS from consuming space. A safety reserve and `ENOSPC` handling remain mandatory.

## 15. Copy-on-Write, Reflinks, and Hard Links

Some filesystems support clones/reflinks or copy-on-write. Creating a logical copy can be fast and initially share physical blocks with the source file.

This can save I/O and space at clone time, yet it does not make copies free:

- When either side is modified, the filesystem may allocate new blocks.
- Snapshots can grow in space over time as source data mutates.
- Metadata and journals still incur writes.
- Quotas may account for shared blocks differently.
- Reflink support depends on the filesystem/provider.

A hard link is another name pointing to the same file object, not an independent copy. Writing contents through one name changes contents at the other name as well. Never use hard links as immutable snapshots unless the design guarantees files are never modified in place and every update is replaced by a new generation.

When budgeting, never assume clones or hard links produce independent snapshots at zero disk cost. Measure real filesystem behavior and account for blocks diverging via copy-on-write.

## 16. Compression and Its Impact on Disk Space

Compression can reduce `O`, though compression ratios vary with data:

- JSON, text, and repetitive data usually compress well.
- Already compressed, encrypted, or random data may barely shrink.
- Headers, indexes, and block padding add overhead to output.
- Compression consumes CPU and can prolong compaction duration.

If input `I = 10 GiB` and data typically compresses to 40%, expected output is roughly 4 GiB. Yet when budgeting peak space, do not rely on a 40% average if incompressible data can arrive. Use a measured upper bound, or budget enough room for uncompressed output.

If compressing and encrypting, the order is usually compress first, then encrypt. Encrypted data is virtually incompressible. Store codec, key version, and metadata for recovery.

## 17. Readers Holding Old Data and When Inputs Are Deleted

Once merge output is published, inputs cannot always be deleted right away. Readers may still hold open channels or snapshot views onto old segments. Backup jobs may also be copying them.

Policies include:

- Application reference counts tracking which segments readers still hold.
- Epochs or generation pins allowing readers to announce the version being read.
- Shared/exclusive locks per protocol.
- Grace periods before deletion.
- Backup coordinator marking segments in use.

If you cannot confirm readers have released inputs, keep inputs longer and include that space in retention. Deleting too early can break readers or produce inconsistent backups.

Required capacity is not merely temporary output. It also depends on how long old inputs must be retained after publication. If readers hold segments for 30 minutes, you may need room for nearly 30 minutes of old data alongside new outputs and incoming logs.

## 18. Handling Out-of-Space Mid-Operation

Out-of-space errors can happen even after preflight passes. When write or force fails:

1. Never delete inputs that remain valid data sources.
2. Never update the manifest to point to incomplete output.
3. Mark the merge/snapshot task as failed.
4. Keep or quarantine temporary files for recovery inspection.
5. Ensure writer logs still have space to continue or halt writes cleanly.
6. After freeing space, reverify inputs and retry with a new generation/temporary name.
7. Delete temporary output only once sure no reader or recovery needs it.

Never treat a successful `close()` or `force()` after a failed write as proof of complete output. Readers must check framing, length, checksums, and commit markers.

If a temporary file was completely written yet `force` failed, durability state is unknown. Recovery can inspect contents but must not confirm commit based solely on file presence.

## 19. Tuning Concurrency and Merge Speed

Running multiple merges concurrently can shorten completion time, at the cost of scaling peak space and I/O roughly with total active outputs.

Example:

| Concurrent Merges | Temp Output per Merge | Total Temp Output Space |
| ---: | ---: | ---: |
| 1 | 8 GiB | 8 GiB |
| 2 | 8 GiB | 16 GiB |
| 3 | 8 GiB | 24 GiB |
| 4 | 8 GiB | 32 GiB |

This excludes new logs, input retention, and safety reserves.

The scheduler can limit both task count and allocated bytes:

- At most `N` concurrent merges.
- Total output reservations not exceeding `X` GiB.
- Do not start new merges when usable space falls below threshold.
- Throttle merge speed when writer latency breaches SLA.
- Prioritize smaller merges to reclaim segments faster if strategy permits.

Byte-based limits are usually more reliable than task-count limits alone, because merge sizes can vary dramatically.

## 20. Disk Space Budgeting Example

Suppose the volume dedicated to the data store has 200 GiB capacity:

| Current Component | Space |
| --- | ---: |
| Retained log segments | 60 GiB |
| Active snapshot | 40 GiB |
| Fallback snapshot | 35 GiB |
| Indexes and manifests | 5 GiB |
| Other data | 20 GiB |
| Total currently used | 160 GiB |
| Current free space | 40 GiB |

Planned merge run:

- Input segments already sit inside the current 60 GiB.
- Maximum temporary output 22 GiB.
- New logs during merge 4 GiB.
- Auxiliary indexes/manifests/temps 1 GiB.
- Safety reserve 8 GiB.

`FreeRequired = 22 + 4 + 1 + 8 = 35 GiB`.

The volume currently has 40 GiB free, passing preflight under these assumptions with roughly 5 GiB above reserve. If actual output could exceed 22 GiB or the merge could run longer, raise the budget or lower concurrency.

After publish, if the 60 GiB of inputs are completely freed, the 22 GiB output replaces them. However, if inputs are retained for readers/backups or fallback is needed, space remains occupied. Never count future reclamation upfront when deciding whether enough space exists to start the merge.

## 21. Monitoring Write Amplification and Peak Space

Recommended metrics:

| Metric | Meaning |
| --- | --- |
| logical_bytes_ingested_total | Logical bytes received by application |
| bytes_read_for_snapshot | Bytes read during snapshot creation |
| bytes_written_for_snapshot | Bytes written for snapshots |
| bytes_read_for_merge | Bytes read from source segments |
| bytes_written_for_merge | Bytes written to merge output |
| write_amplification | Bytes written divided by logical bytes |
| merge_io_amplification | Total bytes read/written divided by logical bytes |
| temp_space_reserved_bytes | Temporary space allocated |
| temp_space_actual_bytes | Actual temporary space used |
| filesystem_usable_bytes | Usable filesystem space |
| merge_duration_seconds | Merge duration |
| snapshot_duration_seconds | Snapshot duration |
| enospc_errors_total | Out-of-space error count |
| retained_input_bytes | Inputs not yet deletable due to readers/backups |

Track both averages and peaks. A task may have low average temporary usage yet a sharp peak while output is complete and inputs are not yet deleted.

Alert when:

- Usable space falls below total reservations plus safety reserve.
- Actual temp space exceeds estimates.
- Write amplification spikes unexpectedly.
- Merge duration grows, driving up `W`.
- Retained input bytes grow continuously.
- `ENOSPC` errors occur.
- Log appends run low on reserved headroom.

## 22. Testing Rewrite Cost and Temporary Disk Space

| Scenario | What to Verify |
| --- | --- |
| Full snapshot | Output closely matches formatted state size |
| Incremental snapshot | Writes only changes and required metadata |
| Merge removes no records | Output is not assumed smaller than input |
| Merge drops tombstones | Output size and live ratio measured |
| Incompressible data | Estimates use a safe upper bound |
| Two concurrent merges | Reservations stay within budget |
| Writer keeps appending | `W` accounts for merge duration |
| Reader holds old inputs | Inputs are not deleted early |
| `ENOSPC` mid-output | Old inputs and manifest stay valid |
| Force fails | Output is not published as durable data |
| Clone/reflink | Physical space measured after copy-on-write |
| Quota lower than volume free space | Preflight recognizes true limit |
| Multiple temporary files | Orphans cleaned without deleting active files |
| Restore after compaction | Output replays cleanly with contiguous sequences |

Fault-inject write, force, move, and delete failures. Test on actual filesystems because free-space reporting, quotas, reflinks, and atomic moves can differ across providers.

## 23. Space-Controlled Operational Workflow

A safe snapshot/merge workflow can follow these steps:

1. Identify the input set and estimate output using empirical data.
2. Estimate operation duration and new log volume generated.
3. Sum temporary output, auxiliary files, and safety reserve.
4. Read usable space from the exact target filesystem.
5. Acquire a reservation under a scheduler/lock so multiple tasks do not share the same space budget.
6. Create temporary output on the same filesystem as the target if atomic moves are needed.
7. Read inputs, build output, and track actual temp bytes.
8. Force output and verify checksums/sequences.
9. Publish the new manifest or generation.
10. Wait for readers/backups to release old inputs.
11. Delete inputs per retention policy and sync directory metadata if required.
12. Release the reservation and update metrics.

If any step fails before publish, preserve old sources and recover according to recorded state. If errors occur after publish yet before deleting inputs, redundant old data may remain for later cleanup.

## 24. Pre-Deployment Checklist

| Question | Required Outcome |
| --- | --- |
| Are logical bytes distinguished from physical writes? | Explicit measurement layers and definitions exist |
| Are input bytes and output bytes measured? | Merge estimates grounded in real data |
| How much does a full snapshot write per interval? | Snapshot write rate known |
| Do incrementals form dependency chains? | Chain limits and full checkpoints exist |
| Do output estimates allow for expansion? | Never assume output is always smaller than input |
| Does `FreeRequired` include `W` and `X`? | Accounts for new logs and auxiliary temps |
| Is there a safety reserve? | Never exhausts the volume |
| Are inodes/quotas accounted for? | Limits checked beyond free bytes |
| Do concurrent merges share reservations? | No disk capacity overcommit |
| How long are old inputs retained? | Readers and backups are unaffected |
| How is `ENOSPC` handled? | Old inputs/manifest remain usable |
| Is copy-on-write measured? | Clones are not treated as free |
| Do compression estimates have an upper bound? | Tolerates hard-to-compress data |
| Are peak temp usage and WA monitored? | Real costs are tracked |
| Have crashes mid-publish been tested? | Recovery identifies the valid generation |

Rewrite cost must be evaluated alongside logical change volume, snapshot/merge sizes, operation duration, and the I/O load writers can tolerate. Temporary capacity must cover new output, logs generated mid-run, auxiliary files, and safety reserves while old inputs remain until the new version is verified and published. By measuring empirical data, issuing reservations, and deleting sources only after publish, applications can control write amplification and prevent a snapshot or merge from filling the storage volume.
