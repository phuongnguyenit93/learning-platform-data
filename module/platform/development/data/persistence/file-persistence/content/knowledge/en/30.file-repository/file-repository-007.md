# Creating Snapshots and Recovering via Journal Replay

A file-backed repository often uses an append-only write-ahead log (WAL) as its source of truth and a snapshot as a starting point for fast recovery. The journal preserves changes in order; the snapshot captures state already applied up to a defined sequence. When the application restarts, it loads the snapshot and replays only journal records following that sequence.

The snapshot and the WAL must describe the exact same history. If a snapshot includes partial changes while the manifest declares a lower sequence, recovery applies changes twice. If the manifest declares a sequence higher than the actual state, recovery skips data. If logs are deleted before a snapshot is durably published, the system can lose the means to reconstruct state.

This lesson builds a testable procedure: capture a consistent state at sequence S, save the snapshot and manifest using a safe write protocol, retain the WAL starting at S+1, and then recover into a temporary generation by replaying up to high-watermark H. Only publish the recovered state after thoroughly validating sequences, checksums, and invariants. Examples target Java 17 or later and focus on a repository with one coordinated writer.

## 1. Scenario and Objectives

Suppose an application manages wallet balances. Each change is recorded as an event in the WAL:

- Depositing funds into a wallet.
- Deducting funds on payment.
- Refunding.
- Freezing or unlocking a wallet.

The repository maintains a state projection for fast reads. When the process stops, the in-memory projection is lost. Rather than scanning the entire WAL from the beginning, the application loads the latest snapshot and replays the remaining log tail.

The procedure must ensure:

- The snapshot represents a consistent state at a sequence S.
- The manifest accurately records S and identifies the snapshot generation.
- A snapshot is considered complete only after payload, manifest, and `CURRENT` are published per durability policy.
- WAL segments from S+1 onward remain intact until the new snapshot is durable.
- Replay applies events in contiguous sequence order and verifies checksums.
- Already-applied events are never applied twice when recovery reruns.
- Missing logs, mid-log corruption, or sequence gaps halt recovery safely.
- Recovered state is verified before updating `CURRENT` or starting the writer.

## 2. Distinguishing Four Sequence Milestones

These milestones carry distinct meanings:

| Milestone | Meaning |
|---|---|
| `durableSequence` | While the process runs, the highest sequence for which `force` has returned success |
| `appliedSequence` | Highest sequence contiguously applied to the state projection |
| `snapshotSequence` | Highest sequence covered by a verified snapshot |
| `replayHighWatermark` H | After restart, the highest sequence of the contiguous, complete, valid frame/transaction range accepted by recovery |

Example:

~~~text
WAL durable:       1 ... 1200
State applied:    1 ... 1187
Snapshot contains: 1 ... 1100
~~~

The snapshot at 1100 can be recovered by replaying 1101 through 1200. The current state projection has only applied up to 1187 because the writer may have forced the log without finishing applying events to the projection. A new snapshot taken from the state projection may declare sequence 1187 only after the state truly incorporates every event up to that point. After a process crash, in-memory `durableSequence` is gone; recovery computes H from verified WAL frames and transaction markers. H does not prove callers received ACKs.

Never treat WAL file size or file modification time as a sequence. Sequence is protocol metadata verified inside record contents.

## 3. The WAL Is the Source of Truth

The WAL is an append-only log. Each record represents a serialized logical change:

~~~text
magic
formatVersion
frameLength
sequence
operationId
eventType
payloadLength
payload
crc32c
~~~

These fields let readers determine frame boundaries, versions, ordering, and integrity. `CRC32C` detects truncated writes or accidental corruption; it is not a signature defending against deliberate tampering. When tampering defense is required, use a MAC or signature with separately managed keys.

Frame lengths must be bounded before allocating memory. Readers reject negative lengths, lengths exceeding bounds, unsupported versions, payloads overflowing frames, or invalid sequences. Never allocate byte arrays from unvalidated lengths.

## 4. Order of Append, Force, Apply, and ACK

With a single writer, the protocol for an event can be:

1. Validate command and `operationId`.
2. Assign the next sequence.
3. Serialize the complete frame.
4. Append the entire frame to the WAL.
5. Call `FileChannel.force(true)` per durability policy.
6. Apply the event to the state projection and update `appliedSequence`.
7. Send ACK to the caller.

ACKs are sent only after the WAL has been forced successfully and the operation is recorded per contract. If the process stops after `force` but before ACK, the event may be replayed even though the caller never saw the outcome. Callers must retry using the same `operationId` or query a receipt to reconcile.

A complete frame with a valid CRC proves the bytes are structurally valid; it does not prove the caller received an ACK. Never discard a valid frame merely because no client ACK was recorded. Likewise, never conclude an operation failed simply because the connection dropped before a response arrived.

With group commit, the writer appends multiple frames and forces once. ACK operations in the batch only after `force` succeeds. If the process stops before `force`, some bytes may still sit on storage; any complete valid frame present can still be replayed per protocol. Clients still need `operationId` to resolve ambiguous outcomes. One cannot deduce whether `force` returned or an ACK was sent solely from a frame remaining readable after restart.

## 5. Sequence and `operationId`

`sequence` defines the global order within a WAL. `operationId` identifies a business request so retries do not produce duplicate effects.

Example:

~~~java
import java.util.UUID;

record WalletCredited(
        long sequence,
        UUID operationId,
        String walletId,
        long amountMinor) {}
~~~

The writer must check whether `operationId` already exists. If `operationId` matches with the same request digest, return the prior receipt; if the same ID carries a different payload, reject as a conflict. Snapshots should retain an idempotency index or receipts long enough to recognize already-processed operations.

`sequence` still advances if the WAL contains a valid event that turns out to be a recognized no-op retry by `operationId`. Recovery must record the read sequence to avoid creating a gap even when business state does not change.

## 6. Capturing Consistent State at Sequence S

Snapshots must come from a consistent state view. Do not arbitrarily copy individual maps while the writer mutates them, as the snapshot could capture a new balance while omitting its corresponding event.

Two common strategies:

**Simple approach: brief pause.** Lock the state-application section, wait until all selected events apply contiguously, capture `appliedSequence` as S, and serialize/copy state while the writer pauses. Simple to reason about, though pause times grow with state size.

**Online approach: immutable view or copy-on-write.** Under the apply lock, create an immutable view of state at S and pin required WAL segments. Once the view is captured, the writer resumes; the snapshot serializer reads the immutable view in the background.

Contract example:

~~~java
interface SnapshotOutput extends AutoCloseable {
    void write(byte[] bytes) throws java.io.IOException;
    long bytesWritten();
    String sha256();
    void force() throws java.io.IOException;
    @Override
    void close() throws java.io.IOException;
}

interface StateView extends AutoCloseable {
    long sequence();
    void writeTo(SnapshotOutput output) throws java.io.IOException;
    @Override
    void close();
}

interface StateProjector {
    StateView freezeAtAppliedSequence() throws java.io.IOException;
}
~~~

`freezeAtAppliedSequence` must return an immutable view paired with its sequence. If the implementation lacks MVCC/copy-on-write, it must hold the lock while reading state. Never return a reference to a mutable map while assuming the snapshot stays consistent.

## 7. Pinning the WAL During Snapshot Creation

Suppose a snapshot starts at `S = 1100`. While the serializer writes the snapshot, the writer keeps appending sequences `1101`, `1102`, and onward. The WAL from `S + 1` onward must be preserved until the snapshot publishes successfully.

The log retention manager creates a pin:

~~~text
snapshot job: snap-2026-04
base sequence: 1100
required WAL starts at: 1101
pin state: ACTIVE
~~~

The pin stops cleanup from deleting needed segments. Once the snapshot is verified and the new `CURRENT` is durably published, the job's pin can be released per retention policy. If the snapshot fails, retain the WAL and discard the candidate; never advance the low watermark.

## 8. Directory Structure

A store can be organized as:

~~~text
store/
  CURRENT
  CURRENT.previous
  snapshots/
    snap-0001000/
      state.bin
      manifest.yml
    snap-0001100/
      state.bin
      manifest.yml
  wal/
    wal-index
    segment-0001001-0002000.log
    segment-0002001-0003000.log
  recovery/
    restore-2026-04.tmp/
  locks/
    writer.lock
    snapshot.lock
~~~

`CURRENT` points to the active snapshot generation used as the recovery base. The manifest holds `snapshotSequence` and digests. The WAL index lists segments and sequence ranges. Filenames are illustrative; readers must verify internal metadata rather than trusting filenames.

Never let a new snapshot overwrite the active snapshot. Each snapshot creates a unique generation ID. `CURRENT` updates only after the new generation completes.

## 9. Snapshot Manifest

The manifest must provide enough information to identify the snapshot and the WAL range to replay:

~~~yaml
manifestVersion: 1
storeId: wallet-store-01
snapshotId: snap-0001100
schemaVersion: 3
snapshotSequence: 1100
recordCount: 25000
payloadFile: state.bin
payloadBytes: 824192
payloadSha256: 4f...
walStartSequence: 1101
createdAt: 2026-04-12T10:30:00Z
state: COMPLETE
~~~

Real manifests may reference multiple payload files, each with relative path, size, and checksum. Paths must be validated not to escape the snapshot root. Never accept absolute paths or `..` segments from untrusted manifests.

`storeId` prevents accidentally loading a snapshot from another environment. When restoring to create a clone, operators must assign a new `storeId` per cloning procedure; never alter identity during in-place recovery.

## 10. Writing Snapshots Using Temp Files

For a single-file snapshot:

1. Create a unique generation directory.
2. Sync the parent directory per policy if generation creation must survive crashes.
3. Create `state.bin.tmp` using `CREATE_NEW`.
4. Serialize the state view in a deterministic format.
5. Write the entire `ByteBuffer`, handling short writes.
6. Compute the digest over the exact bytes written.
7. Call `force(true)` on the temp file.
8. Close the channel.
9. Read back and validate header, record count, length, and digest.
10. Atomically move temp to `state.bin`.
11. Sync the generation directory per platform capability/policy.

Never write directly to `state.bin` of a published snapshot. If the process stops while writing the temp file, the old snapshot remains intact and the temp file can be identified during recovery.

For multi-file snapshots, force every payload before writing the `COMPLETE` manifest. Then sync directories holding payloads and manifests in the dependency order required by the filesystem/provider. Java NIO provides no portable directory sync across all platforms; use a tested adapter. `FileChannel.force` asks the provider to flush contents/metadata per API semantics, yet is not universal proof that every physical device or network storage has committed bytes to physical media.

## 11. Publishing the Manifest and `CURRENT`

Once payloads are durable:

1. Write a temporary manifest.
2. Force the manifest file.
3. Atomically move it to `manifest.yml`.
4. Sync the snapshot generation directory.
5. Save a copy of the current `CURRENT` to `CURRENT.previous.<snapshotId>`, force it, and sync the root directory.
6. Write `CURRENT.next.<snapshotId>` containing `snapshotId` and manifest digest.
7. Force the temporary pointer.
8. Atomically replace `CURRENT` using tested semantics.
9. Sync the root directory per policy.
10. Only now report the snapshot published.

If directory sync is unsupported while required by policy, never claim the snapshot is durable. If an error occurs after `CURRENT` has been swapped, the outcome is published-but-unconfirmed; re-read `CURRENT` and reconcile rather than assuming the old snapshot remains active.

`ATOMIC_MOVE` guarantees atomic behavior per the provider contract, while existing-target semantics depend on the implementation. Test `CURRENT` replacement on the real filesystem. Temp pointers must reside on the same filesystem as `CURRENT`. If `CURRENT.next.<snapshotId>` exists after a crash, read and verify its contents; reuse it only if `snapshotId` and manifest digest match.

## 12. Snapshot Coordinator API Example

~~~java
import java.io.IOException;

record SnapshotResult(
        String snapshotId,
        long snapshotSequence,
        String manifestDigest) {}

interface SnapshotRepository {
    SnapshotResult createSnapshot(StateView view) throws IOException;
    SnapshotManifest loadAndVerify(String snapshotId) throws IOException;
}

record SnapshotManifest(
        String storeId,
        String snapshotId,
        int schemaVersion,
        long snapshotSequence,
        long recordCount,
        String payloadSha256,
        long payloadBytes) {}
~~~

`SnapshotRepository` handles serialization, forcing, manifests, and publication. `SnapshotCoordinator` handles freezing state, pinning the WAL, tracking jobs, and releasing pins after commit. Never allow `StateProjector` to update `CURRENT` directly.

## 13. WAL Segments and Rotation

The WAL is typically split into size-bounded segments. Each segment has a header with `storeId`, `segmentId`, `firstSequence`, and `formatVersion`. An index or log manifest tracks segment ranges and checksums.

On rotation:

1. Stop appending to the current segment under the writer lock.
2. Force the old segment and finalize `lastSequence`.
3. Create the new segment with the next `firstSequence`.
4. Write header, force the file, and sync the WAL directory.
5. Update the WAL index via atomic replace.
6. Resume appending to the new segment.

If a crash occurs mid-rotation, recovery reads the index and actual segment headers to identify valid segments. Never delete the old segment merely because a new file was created.

## 14. Determining the High-Watermark H

When restoring, recovery needs to know how far to replay. H is the highest sequence of the contiguous, complete, valid frame/transaction range accepted by recovery. It is the post-restart replay high-watermark, not proof that callers received ACKs or that `force` returned before the crash.

During startup recovery, the writer lock must be held. The reader scans the WAL, verifying segment indexes, frames, and sequences to determine H. During live restore, pause the writer, drain in-flight operations, force the WAL, and finalize H. For single-frame events, a complete frame with a valid CRC can be replayed even if the caller never received an ACK. For multi-frame transactions, include a transaction in H only after a valid `COMMIT` marker. If H is less than `snapshotSequence` S, the source snapshot and WAL range mismatch; recovery must halt.

Never derive H from file size, modification time, or the highest sequence in a segment filename. H must come from validated frames and verified segment metadata.

## 15. End-to-End Recovery Procedure

Recovery never overwrites the source snapshot. Build a separate recovery generation:

1. Close the write gate and acquire the recovery/writer lock.
2. Read `CURRENT` and select a valid snapshot manifest.
3. Verify `storeId`, `schemaVersion`, payload size, and checksum.
4. Load the snapshot into empty state for the recovery generation.
5. Determine H from the verified WAL.
6. Replay sequentially from S+1 through H.
7. Verify sequence continuity, CRCs, `operationId`s, and invariants.
8. Persist recovered state as a new generation with manifest sequence H.
9. Verify the new generation and publish `CURRENT`.
10. Open the writer only after directory sync and commit metadata complete.

If the recovery process stops midway, discard the unpublished recovery generation and rerun from snapshot S. If fast resumable replay is desired, checkpoints must pair with a durably persisted state projection; saving `lastSequence` alone in a separate file is insufficient.

## 16. Sequence Replay

Suppose `snapshotSequence` S = 1100 and H = 1187. Recovery must read exact frames 1101 through 1187 in order.

~~~text
Snapshot state at 1100
       |
       v
WAL frame 1101
       |
       v
WAL frame 1102
       |
      ...
       |
       v
WAL frame 1187
       |
       v
Recovered state at 1187
~~~

Rules:

- `sequence == lastApplied + 1`: apply the event.
- `sequence > lastApplied + 1`: gap detected; halt recovery.
- `sequence <= lastApplied`: skip only when the protocol identifies a duplicate replay whose identity/digest matches; otherwise report corruption.
- Same `operationId` with different request digest: halt due to conflict.
- Invalid CRC mid-log: halt; never skip past the frame.
- Log ends before H: report missing data; do not start the writer.

## 17. Replay Engine

The example below illustrates the algorithm, not a complete WAL decoder:

~~~java
interface EventFrame {
    long sequence();
    String operationId();
    String requestDigest();
    boolean checksumValid();
}

interface EventReader {
    EventFrame next() throws java.io.IOException;
}

interface ReplayState {
    long lastAppliedSequence();
    void applyIdempotently(EventFrame frame)
            throws java.io.IOException;
}

static void replay(
        EventReader reader,
        ReplayState state,
        long highWatermark) throws java.io.IOException {

    while (state.lastAppliedSequence() < highWatermark) {
        EventFrame frame = reader.next();
        if (frame == null) {
            throw new java.io.IOException("WAL ended before high-watermark");
        }
        if (!frame.checksumValid()) {
            throw new java.io.IOException("WAL checksum mismatch");
        }

        long expected = state.lastAppliedSequence() + 1;
        if (frame.sequence() != expected) {
            throw new java.io.IOException(
                    "WAL sequence gap or duplicate at " + frame.sequence());
        }

        state.applyIdempotently(frame);
    }
}
~~~

`ReplayState` must update business state, operation receipts, and `lastAppliedSequence` as one logically consistent unit in the recovery generation. If state spans multiple files, the implementation needs a dedicated transaction/staging protocol so crashes cannot advance the sequence ahead of the projection.

## 18. Idempotency During Replay

There are two levels of deduplication:

**Sequence.** A recovery generation applies only the next expected sequence. Once state reaches 1101, frame 1101 is never applied again.

**OperationId.** If a client retries the same command and the writer already recorded the event earlier, the repository returns the existing receipt instead of creating a new event. Receipts must retain the request digest and result. Same `operationId` with a different payload must raise a conflict.

Snapshots must retain the idempotency index long enough to cover the retry window. Pruning receipts too early lets an old client retry trigger a second side effect under a new sequence.

## 19. Multi-Frame Transactions

When a business transaction spans multiple frames, never treat individual data frames as complete transactions. Use markers:

~~~text
BEGIN txn-42
DATA txn-42 part-1
DATA txn-42 part-2
COMMIT txn-42
~~~

Replay applies `DATA` frames only after encountering a valid `COMMIT` for that transaction and verifying every frame. If a crash happens before `COMMIT`, the transaction is not applied. If `COMMIT` exists while the client missed the ACK, recovery can still apply the transaction; callers reconcile via `operationId`.

Never let a transaction span across segments without explicit recovery rules. If permitted, segment manifests and parsers must recognize transaction continuations.

## 20. Partial Tails and Torn Writes

Crashes can occur while writing the final frame. Readers must distinguish:

- EOF cleanly on a frame boundary: no partial tail.
- Insufficient header/prefix bytes: `PARTIAL_PREFIX_UNVERIFIED`; not enough bytes to check prefix CRC.
- Complete prefix with invalid length: malformed frame.
- Complete header with incomplete payload/trailer: partial frame.
- Complete frame with bad CRC: corruption; do not replay.

Check prefix CRC only after reading every byte covered by that CRC. Never report a CRC error when part of the prefix is missing.

A partial tail may be truncated only when proven to be an uncommitted/un-ACKed final write per protocol with no receipt showing the operation was ACKed. If ACK status is unknown or logs show evidence of commit, preserve the file untouched and mark it `NEEDS_REVIEW`. Never truncate a valid frame merely because a caller claims not to have received a response.

## 21. Valid Frame When ACK Was Lost

Suppose the writer appends frame 1188, forces successfully, and halts before sending the ACK. After restart, frame 1188 is valid and replayed. The client does not know whether the operation succeeded.

This is an unknown client outcome, not a reason to discard the frame. The client retries with the original `operationId`; the repository finds the receipt in replayed state and returns the result. If the client generates a new `operationId`, it risks executing the business action twice.

If an ACK was sent yet recovery subsequently cannot find the corresponding frame, that violates the durability contract. Stop the writer, preserve WAL artifacts, collect evidence, and restore from backup/replica; never forge or patch sequences to proceed.

## 22. Replay Checkpoints

With very long WALs, replaying from snapshot S on every failure can be slow. You can write replay checkpoints at C, provided the checkpoint includes persisted state:

~~~text
snapshot S
   |
   v
replay S+1 ... C
   |
   v
persist recovery-state-C + manifest
   |
   v
publish recovery checkpoint C
   |
   v
resume replay C+1
~~~

Never save `lastAppliedSequence = C` alone while the state projection is only durable up to C-1. On crash, the cursor claims progress while state lacks events. State generations and checkpoint pointers must publish as a single consistent unit.

A simpler alternative is discarding an incomplete recovery generation on crash and replaying again from snapshot S. Choose this if the WAL is short and RTO permits.

## 23. Snapshot and WAL Retention

Once the snapshot at S is verified and `CURRENT` durably points to it, segments with `lastSequence <= S` are no longer needed for recovery from this snapshot. However, they may still be required for historical backups, point-in-time restores, audits, or lagging replicas.

Retention workflow:

1. Verify the new snapshot manifest and `CURRENT`.
2. Verify all required backups/replicas have compatible watermarks.
3. Write the new retention low-watermark via atomic replacement and force.
4. Sync the WAL directory per policy.
5. Delete expired segments.
6. Sync the directory after deletion if required by the contract.

Never delete segments containing S+1 onward. If the snapshot job fails or `CURRENT` has not committed, keep all pinned segments. Cleanup runs post-commit, never as a prerequisite for publishing a snapshot.

## 24. Consistent Backups Combining Snapshot and Log Tail

A backup recoverable to H must contain:

- Snapshot generation at S and its manifest.
- Complete WAL from S+1 through H.
- WAL segment index or manifest.
- Store ID, schema version, and high-watermark H.
- Digests/checksums of every file.

Pin the WAL during backup copies. If the writer keeps running, fix H before finalizing the backup and ensure every segment needed up to H is copied. A backup containing only snapshot S without the log tail cannot recover state beyond S.

After copying, verify inventory, byte lengths, digests, and run a trial replay in an isolated root. An untested backup is not proof of recoverability.

## 25. Recovering from a Corrupted Snapshot

If `CURRENT` points to an unreadable snapshot:

1. Do not overwrite the corrupted snapshot.
2. Preserve `CURRENT` and artifacts for investigation.
3. Inspect manifest digest, payload size, and checksums.
4. Try the previous pointer if it references a verified snapshot.
5. If no valid local snapshot exists, pick a verified backup and corresponding WAL tail.
6. Restore into a new generation, replay to H, and verify.
7. Publish `CURRENT` only after the recovered state is complete.

Never pick the snapshot with the latest modification time. Timestamps are not commit records. Use only verified manifests/pointers.

## 26. Recovery Generation Cutover

After replaying to H:

1. Verify `lastAppliedSequence == H`.
2. Verify record counts, checksums, and business invariants.
3. Persist projection into a new recovery generation.
4. Force payloads, manifests, and directory metadata per policy.
5. Save `CURRENT.previous`.
6. Write `CURRENT.next` with the new generation and sequence H.
7. Force the temporary pointer.
8. Atomically replace `CURRENT`.
9. Sync the root directory.
10. Open the writer at sequence H+1.

If a crash hits after moving `CURRENT` but before syncing the directory, startup must re-read `CURRENT` and verify the generation. If `CURRENT` points to the new generation, rerun directory sync per policy before opening the writer. If the old pointer remains active, re-attempt cutover after verifying the target.

## 27. Multiple Files and Secondary Indexes

Snapshots may store primary records, indexes, and metadata. Two options:

- Snapshot only authoritative data; rebuild indexes from records after loading.
- Snapshot indexes too; verify indexes by reconciling against authoritative records.

Never let a secondary index dictate correctness when primary records remain unverified. If index rebuilding fails, keep the recovery generation unpublished.

Manifests must list each payload file, relative path, byte length, and digest. Readers must reject symlinks or paths escaping the snapshot root if the threat model guards against file substitution.

## 28. Periodic Snapshots and Cadence Selection

Too-infrequent snapshots lengthen the WAL, increasing recovery time and disk usage. Too-frequent snapshots increase I/O, force latency, and writer interference.

Monitor:

- WAL bytes since the last snapshot.
- Event count since the last snapshot.
- Actual replay duration.
- Snapshot duration and bytes written.
- Force and directory sync latencies.
- Free space and log growth rate.
- Target RTO and measured restore times.

Choose cadence based on RTO/RPO and workload. Trigger snapshots when the WAL exceeds byte/event thresholds or estimated replay time exceeds budget, while bounding concurrent snapshot jobs.

## 29. Locking and Writer/Snapshot Coordination

A single writer simplifies sequence assignment and log ordering. Use a `ReentrantLock` inside the JVM for critical sections and `FileLock` on a stable lock file to coordinate processes on verified filesystems.

`FileLock` is not a portable distributed lock. If multiple hosts write to one store, use a writer service or coordinator with leases/fencing. Snapshot workers must never delete lock files or assume advisory locks automatically block every other program.

Snapshot views and WAL pins must have explicit lifecycles. If a snapshot process dies, startup cleanup may release expired pins only after confirming the owner is dead and no recovery job needs those segments.

## 30. Fault Injection

Inject faults at boundaries:

| Fault Point | State to Verify |
|---|---|
| While freezing state | Snapshot has no manifest yet |
| After creating generation directory | Old snapshot remains active |
| Mid-payload write | Partial temp is never published |
| After forcing payload, before manifest | Candidate is not active |
| After manifest, before `CURRENT` | New snapshot is not active |
| After `CURRENT` move, before directory sync | Unconfirmed outcome; recovery reconciles pointer |
| During WAL append | Partial tail classified; ACKed frames never dropped |
| After WAL force, before ACK | Event replayed; `operationId` retry returns receipt |
| Mid-replay | Incomplete recovery generation never activated |
| After replaying H, before `CURRENT` | Source snapshot remains active |
| After `CURRENT` move, before opening writer | Startup verifies generation before opening |
| During WAL cleanup | Segments inside retention pins are never deleted |

Fault injection should run only in dedicated tests. Never expose production endpoints allowing users to pick crash points.

## 31. Minimum Test Suite

- Snapshot at S matches exact state after applying all events through S.
- Concurrent writer appends do not cause half-written states inside snapshots.
- Snapshot manifest sequence matches payload.
- Corrupted payload checksum fails snapshot verification.
- Replaying S+1 through H produces exact reference state.
- Sequence gaps cause recovery to fail closed.
- Invalid CRC mid-WAL is never skipped.
- Partial prefixes are not CRC-checked before full bytes arrive.
- Partial tails are truncated only when policy confirms uncommitted/un-ACKed.
- Valid frames with lost ACKs are replayed and reconciled by `operationId`.
- Retrying with the same `operationId` creates no duplicate event.
- Failed snapshot publication does not delete pinned WAL segments.
- Old `CURRENT` remains usable if candidate fails to publish.
- Recovery generations activate only after verification and directory sync.
- Cleanup never deletes logs needed by backups or replicas.

## 32. Example: Verifying Snapshot/Replay with an Oracle

Create a simple test-only reference model:

1. Generate a list of commands with sequences and `operationId`s.
2. Apply commands to the in-memory reference model.
3. Write the WAL via the real writer.
4. Take a snapshot at a chosen sequence S.
5. Write additional events up to H.
6. Run recovery from snapshot and WAL.
7. Compare full state against the reference model at H.

Repeat with crashes injected at every failpoint. The oracle must check balances, wallet statuses, receipts, sequences, and business invariants. Comparing file counts alone misses replay bugs.

## 33. Recovery Runbook

When the application fails to start:

1. Keep the write gate closed and acquire the recovery lock.
2. Back up `CURRENT`, snapshots, manifests, and WAL intact before modifying anything.
3. Verify `storeId` and `schemaVersion`.
4. Verify the current snapshot and backup candidates.
5. Select a snapshot with a valid manifest per recovery policy.
6. Determine the contiguous WAL range starting from S+1.
7. Replay through H, logging any sequence or checksum errors.
8. On mid-log gaps/corruption, halt and restore from backup/replica; never skip frames.
9. Persist the recovery generation and verify business invariants.
10. Publish `CURRENT`, sync directory, and open the writer at H+1.
11. Save the recovery report, replay duration, and segments used.

Never edit `CURRENT` or delete logs with a text editor in production. Use a recovery tool with validation, backups, and audit logs.

## 34. Hands-On Exercise

Perform in a test store:

1. Populate a WAL with 500 events with contiguous sequences.
2. Create a snapshot after sequence 200.
3. Append events 201 through 500.
4. Halt the process while writing a candidate snapshot and verify old `CURRENT` stays valid.
5. Re-create a snapshot at a consistent sequence.
6. Restore the snapshot and replay 201 through 500 into a recovery generation.
7. Inject a crash after replaying sequence 350 and rerun recovery.
8. Corrupt the CRC of a frame mid-log; verify recovery halts.
9. Create a partial tail at the end of a segment; verify the parser reports incomplete status and applies the tail policy.
10. Simulate a valid frame with a lost ACK; retry with the same `operationId` and verify no duplication.
11. Publish the recovery generation via `CURRENT` and verify sequence 500.
12. Create a snapshot + WAL tail backup and test restoring into a new root.

Deliverables should include the snapshot manifest, `CURRENT`, WAL range, recovery report, before/after state digests, and logs of tested failpoints.

## 35. Evaluation Criteria

| Criterion | Passing Condition |
|---|---|
| Snapshot consistency | Snapshot state and `snapshotSequence` match |
| WAL ordering | Sequences contiguous; frames validated |
| Durability | Payloads, manifests, and pointers obey sync policy |
| Replay | Loads S then applies exact S+1 through H |
| Idempotency | Retrying `operationId` causes no duplicate effects |
| Tail recovery | Distinguishes partial prefixes, partial frames, and corruption |
| Retention | Never deletes WAL before snapshot commit |
| Cutover | `CURRENT` points only to verified generations |
| Backups | Snapshot and WAL tail restore cleanly |
| Recovery safety | Never opens writer with unresolved gaps or corruption |

## 36. Operational Checklist

- Writer appends to WAL in an explicit sequence order.
- WAL is forced before ACK.
- State projection tracks `appliedSequence` separately.
- Snapshots freeze an immutable view at S.
- WAL from S+1 is pinned throughout snapshot jobs.
- Payload files are forced and verified.
- Manifests record accurate `snapshotSequence`, `storeId`, and digest.
- `CURRENT` updates only after the generation is complete.
- Directory sync runs per tested capabilities/policy.
- Recovery loads the snapshot and replays sequentially through H.
- Mid-log gaps and corruption cause recovery to fail closed.
- Partial tails are truncated only under defined safety conditions.
- `operationId` and receipts resolve lost ACKs.
- Replay checkpoints always pair with persisted state projections.
- WAL retention preserves segments required by recovery, backups, and replicas.
- Recovery generations are verified before opening the writer.

Snapshots provide the recovery starting point, while the WAL supplies changes after the snapshot. Both must link by exact sequence: the snapshot captures state through S, and recovery replays contiguously from S+1 through H. Preserve necessary WAL segments until snapshots and `CURRENT` are durable, distinguish valid frames from delivered ACKs, and use `operationId` to resolve ambiguous outcomes. When logs have gaps or corruption that cannot be proven safe, halt recovery and preserve artifacts to restore from backup/replica. This keeps snapshotting, replay, retention, and cutover aligned under one testable durability contract.
