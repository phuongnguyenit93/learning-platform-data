# Creating Snapshots, Merging Journals, and Verifying the Active Generation

A file store typically holds two kinds of data: a snapshot containing the aggregated state up to a sequence watermark, and an append-only journal containing changes occurring after that mark. Snapshots keep startup from having to replay the entire history; journals preserve the latest changes and provide crash-recovery evidence.

Taking a snapshot is not merely copying a file that is actively being written. If the snapshot captures state at one point in time while the watermark is recorded at another, the system can skip or double-apply a record. Similarly, when merging a journal into a snapshot, old logs cannot be deleted immediately after writing the candidate. The new generation must be built, verified, published, and validated under a commit protocol.

This integrated lab builds the complete workflow: capturing a consistent state at watermark `W`, pinning the needed journal segments, replaying committed records from `W+1` through `T` exactly once, creating a new immutable generation, publishing `CURRENT`, and verifying the active generation. Learners will handle concurrent appends, sequence gaps, duplicate replay, phase-level crashes, reader pinning, journal retention, and garbage collection.

## 1. Practice Scenario

An inventory management application stores state in snapshots and changes in a journal:

~~~text
store/
  generations/
    gen-000041/
      snapshot.bin
      manifest.json
    gen-000042/
      snapshot.bin
      manifest.json
  journal/
    segment-000101.log
    segment-000102.log
    segment-000103.log
  CURRENT
  locks/
    writer.lock
    snapshot.lock
~~~

Generation 41 holds a snapshot at sequence 120. The journal contains committed records from 121 onward:

~~~text
snapshot gen-41:
  watermark = 120
  item-A quantity = 50

journal:
  121: item-A -2       COMMITTED
  122: item-B +10      COMMITTED
  123: item-A +5       COMMITTED
  124: item-C -1       INCOMPLETE
~~~

Valid state through sequence 123 is:

- `item-A = 53`
- `item-B = 10`

Record 124 is uncommitted and must not be applied. In this lab's protocol, sequences are allocated only upon successful commit; after recovery discards the uncommitted tail, the next committed record will use sequence 124. If a system allocates sequences before commit, it must have explicit abort/skip sequence rules and the manifest must reflect them accurately.

## 2. Objectives and Completion Criteria

After this lab, learners should be able to:

- Determine the snapshot watermark and committed journal watermark.
- Create a snapshot reflecting the exact state at a sequence `W`.
- Retain journal segments needed during snapshot/replay.
- Merge committed records after `W` in order and exactly once.
- Detect gaps, duplicates, checksum mismatches, and uncommitted tails.
- Build an immutable generation and a manifest describing its artifacts.
- Publish the generation via a checksummed `CURRENT` pointer.
- Verify the active generation before opening readiness.
- Delete old journals/generations only after the new commit and retention conditions are satisfied.
- Test crashes, concurrent appends, snapshot builds, and recovery.

## 3. Distinguishing Snapshot, Journal, and Generation

| Component | Role | Rule |
|---|---|---|
| Snapshot | Aggregated state at watermark `W` | Immutable after publication |
| Journal | Ordered changes after snapshot | Append-only; only committed records are replayed |
| Generation | A set of snapshot, indexes, and metadata at one watermark | Immutable artifact with manifest |
| Manifest | Describes generation and checksums/inventory | Published only when artifacts are complete |
| `CURRENT` | Commit pointer to the active generation | Read once per operation |
| Reader pin/lease | Prevents GC from deleting a generation in use | Released when operation finishes |

Never pick the newest snapshot file by timestamp and pair it with the newest journal segment. All artifacts must belong to a single generation with explicit watermark relationships.

## 4. Sequence as the Store Timeline

Each committed change has a monotonic sequence:

~~~text
120 -> 121 -> 122 -> 123 -> 124 -> 125
~~~

Sequences must be assigned in deterministic commit order. Never use timestamps as ordering because clocks can skew or two records can share a timestamp.

For multi-record transactions, the watermark must align with a committed transaction boundary, never mid-transaction. For example:

~~~text
TX-9 BEGIN
  seq 121: debit account-A
  seq 122: credit account-B
TX-9 COMMIT at seq 123
~~~

A snapshot watermark of 122 is invalid if the transaction requires both changes atomically. Choose watermark 120 or 123.

## 5. Watermark Must Represent Commit, Not EOF

Never use file size or end-of-file position as the committed watermark. A journal may contain:

- Complete committed records.
- Partially written records.
- Full record payloads missing a commit marker.
- Transaction begin/event records without a commit.
- Segment padding or metadata.

`lastCommittedSequence` must come from the journal protocol after verifying commit markers and ordering. Bytes past the watermark are not automatically committed data.

In the sample protocol, the writer writes the full records and checksum, writes the commit marker, forces the journal per durability policy, and then publishes the transaction to in-memory state and acknowledges the caller. `lastCommittedSequence` advances only after the commit marker is verified and `force` succeeds. If `force` returns an error with an unknown outcome, the writer must reconcile the transaction before allocating further sequences or confirming commits.

## 6. Overall Workflow

One snapshot/merge cycle:

~~~text
READ CURRENT GENERATION G
          |
          v
CAPTURE CONSISTENT STATE AT W
          |
          v
PIN JOURNAL RANGE AFTER W
          |
          v
WRITE SNAPSHOT CANDIDATE
          |
          v
FORCE + VERIFY SNAPSHOT
          |
          v
CAPTURE COMMITTED TARGET WATERMARK T
          |
          v
REPLAY COMMITTED RECORDS W+1 .. T
          |
          v
VERIFY STATE AND INDEXES
          |
          v
WRITE + FORCE MANIFEST
          |
          v
PUBLISH IMMUTABLE GENERATION
          |
          v
PUBLISH CURRENT POINTER
          |
          v
VERIFY ACTIVE GENERATION
          |
          v
RELEASE PINS / GC WHEN SAFE
~~~

While building the candidate, the writer can keep appending records past `T` if pinning and watermark protocols are implemented properly. The new generation covers only up to `T`; records after `T` remain in the journal tail.

## 7. Creating a Consistent Cut

A snapshot must reflect state and watermark at the exact same logical point. Two common approaches:

**Simple lab approach**

- Acquire the exclusive writer lock.
- Finish any in-flight transaction.
- Record `W` as the last committed sequence.
- Copy state into an immutable snapshot object or serialize the snapshot.
- Record `W` alongside the snapshot candidate.
- Release the writer lock once snapshot state is isolated from mutable state.

**Production-optimized approach**

- Use copy-on-write, immutable data structures, or MVCC to capture a state view quickly under the lock.
- Capture `W` in the same atomic step.
- Keep the snapshot view stable while serializing outside the lock.
- Pin journal segments needed for replay starting at `W+1`.

Never read state piecemeal while a writer mutates it without snapshot isolation. Copying state without a lock/version barrier allows some objects to reflect pre-transaction state and others post-transaction state.

If the application maintains in-memory state from the journal, commit and apply order must be consistent: never let a snapshot capture a mutation applied to memory whose journal transaction has not committed yet. Either `force` the journal first and apply state under the same writer barrier, or use state version/watermark tracking to capture only state applied up to `W`.

## 8. Snapshot Capture and Watermark Must Move Together

A snapshot candidate must record:

~~~text
generationId
snapshotWatermark = W
schemaVersion
recordCount
payloadLength
checksum
~~~

Never compute the watermark after serialization completes by reading whatever the current sequence happens to be. The writer may have appended more records during serialization, causing the snapshot to hold state at `W` while metadata claims `T > W`.

If the snapshot source is an immutable view at `W`, serialization can take arbitrary time without compromising accuracy. All journal records after `W` must be retained for merging.

## 9. Pinning Journal Segments Throughout Snapshot Build

Suppose a snapshot is taken at `W=120` while serialization takes a while. The writer continues appending and journal rotation creates new segments. If a retention job deletes the segment holding 121–130 before merge, the snapshot candidate can no longer catch up.

When starting a snapshot:

1. Identify the journal segment containing sequence `W+1`.
2. Register a snapshot job pin protecting the required segments.
3. Persist pins in coordination metadata or locks/leases respected by cleanup.
4. Once target watermark `T` is fixed, identify the exact segments needed up through `T`.
5. Release pins only after the new generation is published and verification succeeds.

Do not rely merely on keeping an open file handle and assuming GC will not delete the path. On some filesystems, files can be unlinked while open handles exist; retention protocols must be enforced at the application layer.

## 10. Determining Target Watermark T

Once the snapshot at `W` is ready, pick a cutoff `T` to end the merge. A simple approach:

1. Briefly acquire the writer/commit barrier.
2. Wait for any committing transaction to complete.
3. Read `lastCommittedSequence = T`.
4. Mark journal range `W+1..T` immutable/pinned.
5. Release the barrier.

The writer can subsequently append sequences greater than `T`. The snapshot candidate only replays through `T`.

If journal segments could be modified or truncated after releasing the barrier, enforce pinning/segment sealing or an immutable segment protocol so bytes `W+1..T` never change during replay.

All journal writers must obey the same commit barrier when appending/committing and updating `lastCommittedSequence`. The writer barrier used to capture state `W` must coordinate with where committed records are applied to memory; the commit barrier used to lock `T` must coordinate with where commit markers are confirmed. If the two barriers are separate locks, define a strict acquisition order and prove there is no window where state is applied without updating the watermark (or vice versa).

## 11. Merging the Journal After the Snapshot

Starting from snapshot state at `W`, replay committed records in sequence order:

~~~text
state = snapshot(W)

for record in journal:
    if record.sequence <= W:
        skip (already included)
    else if record.sequence <= T:
        verify(record)
        require(record.sequence == expected)
        apply(record)
        expected++
    else:
        stop (belongs to journal tail after T)
~~~

For multi-record transactions, apply only when the commit marker confirms the transaction is complete. If records 121–123 belong to one transaction, apply all of them or none.

## 12. Checking Sequence Continuity

If snapshot watermark `W=120`, the next committed record must start at sequence 121. If sequence 122 appears without 121, never skip silently:

~~~text
expected = 121
actual   = 122
result   = COMMITTED_SEQUENCE_GAP
~~~

Gaps can result from missing segments, bad manifest inventories, premature retention deletion, or corruption. Halt the merge and leave the candidate in staging.

Duplicate sequences must also be classified:

- Same sequence and same transaction/digest due to segment overlap may be a duplicate artifact; handle per deterministic protocol.
- Same sequence with differing payload/digest is a conflict/corruption.
- Records with `sequence <= W` already absorbed in the snapshot are skipped when replaying a broader range, though journal identity checks may still be required by protocol.

## 13. Idempotent Replay and Transaction Identity

Replay can run again after a crash. Therefore, the reducer must obey idempotent rules:

- Each record has a stable sequence.
- Each transaction has a transaction ID.
- Commit markers identify complete transactions.
- Snapshot watermark defines which records have been absorbed.
- Deduplication metadata is snapshotted alongside state if operation retries must be handled.

Do not rely solely on checking sequence before applying a record if transactions can be replayed from multiple sources. If two different records share a sequence, fail closed.

## 14. Concrete Merge Example

Snapshot `gen-41`:

~~~json
{
  "generation": "gen-41",
  "watermark": 120,
  "items": {
    "item-A": 50,
    "item-B": 0,
    "item-C": 4
  }
}
~~~

Committed journal:

~~~text
121: item-A -= 2
122: item-B += 10
123: item-A += 5
~~~

Replay:

| Sequence | Transformation | `item-A` | `item-B` | `item-C` |
|---:|---|---:|---:|---:|
| 120 | Initial snapshot | 50 | 0 | 4 |
| 121 | `item-A -= 2` | 48 | 0 | 4 |
| 122 | `item-B += 10` | 48 | 10 | 4 |
| 123 | `item-A += 5` | 53 | 10 | 4 |

New generation:

~~~json
{
  "generation": "gen-42",
  "watermark": 123,
  "items": {
    "item-A": 53,
    "item-B": 10,
    "item-C": 4
  }
}
~~~

After `gen-42` is published, the journal must continue from sequence 124 per protocol. If 124 is uncommitted, it is not treated as part of the committed tail.

## 15. Building an Immutable Generation

Never overwrite the active generation. Create a new staging directory:

~~~text
generations/
  gen-000041/
  .staging-gen-000042-7f3a/
~~~

Inside staging:

- `snapshot.bin`
- index files if applicable
- `manifest.json`
- checksum metadata

Write each complete artifact, `force` per durability policy, and re-verify checksums and record counts. Then rename staging to the immutable generation name or publish the manifest per filesystem protocol.

Published generations must never be edited in place. If changes are needed, create a new generation.

## 16. Manifest Describing the Full Generation

A manifest needs at least:

~~~json
{
  "formatVersion": 1,
  "generationId": "gen-000042",
  "parentGenerationId": "gen-000041",
  "snapshotWatermark": 123,
  "schemaVersion": 3,
  "snapshot": {
    "file": "snapshot.bin",
    "size": 4096,
    "sha256": "..."
  },
  "indexes": [],
  "journalStartSequence": 124,
  "createdAt": "2026-12-09T05:00:00Z"
}
~~~

In real systems, manifests can also include record counts, transaction watermarks, dedup watermarks, journal segment inventories, encryption/compression metadata, and digests for each index. Artifact paths must be validated relative paths with no path traversal outside the generation directory.

The manifest must match actual bytes on disk. Never generate a manifest from projected numbers before files are written and verified.

## 17. Publishing the CURRENT Pointer

`CURRENT` is the commit point telling readers which generation is active:

~~~text
CURRENT.tmp:
  formatVersion = 1
  generationId = gen-000042
  manifestSha256 = ...
  pointerChecksum = ...
~~~

Workflow:

1. Write `CURRENT.tmp` in the same directory as `CURRENT`.
2. `force` `CURRENT.tmp`.
3. Atomically move `CURRENT.tmp` to `CURRENT` per tested semantics.
4. `force` the parent directory if supported by platform and required by the durability contract.
5. Read back `CURRENT` and verify generation/manifest.

Never delete `CURRENT` first and then move the new file in. Never let readers locate manifests by guessing the newest generation from timestamps.

## 18. Atomic Publication and Durability

Atomic move prevents readers from seeing `CURRENT` mid-write if supported by the provider. It does not automatically guarantee directory metadata survives power loss.

A commit protocol must check:

- Was the snapshot file forced?
- Were indexes forced?
- Was the manifest forced?
- Was the generation directory entry published?
- Was `CURRENT` atomically replaced?
- Was directory metadata forced per platform capabilities?

Java NIO has no portable API to `force` directories across all providers. Test on the actual OS/filesystem/volume. If directory `force` is unsupported, document durability limits and rely on an appropriate recovery protocol/backend guarantee; never claim power-loss guarantees beyond your evidence.

## 19. Locking Base Generation Before Publication

Suppose a snapshot job started from `gen-41`. While building, another snapshot job published `gen-42`. The first job's candidate may be based on older state.

Before publishing:

1. Acquire the publication lock.
2. Re-read `CURRENT`.
3. Verify base generation is still `gen-41` or verify the candidate covers a newer watermark.
4. If `CURRENT` changed and the candidate is no longer a valid descendant, refuse to publish the stale candidate.
5. Rebase/replay missing journal entries or discard the candidate and rerun.
6. Publish the new generation according to generation/commit protocol order.

Atomic replacement of a `CURRENT` pointer alone does not prevent a stale snapshot builder from overwriting a newer builder's result. You need a publication lock, version check, or fencing token.

## 20. Writer Appends While Snapshot Is Running

Writers and snapshot builders can run concurrently if the protocol is clear:

~~~text
Writer                         Snapshot job
------                         ------------
append seq 121
commit 121
                               capture state at W=121
append seq 122
commit 122
                               serialize snapshot(W=121)
append seq 123
commit 123
                               capture target T=123
                               replay 122..123
                               publish snapshot at T=123
append seq 124
commit 124
~~~

The example above assumes the snapshot captured state at `W=121`, so replay starts at `122`. Sequence 121 must not be replayed again. If `W` was captured at 120, replay 121–123. Every range must derive from the watermark recorded in the snapshot candidate.

## 21. Journal Rotation and Segment Sealing

Journals can be split into segments:

~~~text
segment-101: 1..100
segment-102: 101..200
segment-103: 201..300
~~~

When a segment fills:

- The writer closes the current segment per protocol.
- Writes/forces segment-closing metadata.
- Publishes a new segment.
- Record sequences continue contiguously.

Snapshot pins must retain segments containing records after `W` through `T`. Segments may be deleted only once the new generation is committed and retention/reader/backup policies permit.

If an actively appended segment cannot be read stably, the writer can seal the segment at `T` or establish an immutable segment boundary. Never replay a mutating file without an upper watermark and framing protocol.

## 22. Readers Must Pin the Generation

Readers execute:

1. Acquire the generation registry lock shared with GC.
2. Read `CURRENT` once and verify basic syntax/checksum.
3. Register a reader pin/lease for that exact generation before releasing the registry lock.
4. Release the registry lock.
5. Read the manifest, verify digests, and open snapshot/indexes/journal tail from the pinned generation.
6. Complete the operation.
7. Release the pin.

GC must acquire the registry lock exclusively before marking a generation as retiring and checking leases. This eliminates any race between reading `CURRENT` and registering a pin. If a generation was already marked retiring before the reader pinned it, the reader re-reads `CURRENT` per protocol instead of opening that generation.

Never re-read `CURRENT` mid-operation to fetch an index or snapshot from a different generation. Doing so lets a reader combine `gen-41`'s snapshot with `gen-42`'s index.

Reader pins must be honored by GC. Leases with expiration and heartbeats can be used; if a process dies, its lease expires. Leases must avoid deleting a generation still in use due to clock skew or long GC pauses.

## 23. Verifying the Active Generation

Verifying the active generation follows the pointer chain:

~~~text
CURRENT
  |
  v
generationId + manifestDigest
  |
  v
manifest.json
  |
  +--> generationId matches
  +--> snapshot watermark
  +--> snapshot checksum/size
  +--> index generation/checksum
  +--> journal start and segment inventory
  |
  v
ACTIVE GENERATION VERIFIED
~~~

Never check merely that a generation directory exists. A directory can be left behind by an unpublished candidate or an older generation.

## 24. Invariants When Verifying the Active Generation

At minimum, verify:

- `CURRENT` parses and has a valid checksum.
- Generation ID is valid with no path traversal.
- Manifest digest matches `CURRENT`.
- Manifest generation ID matches `CURRENT`.
- Snapshot file exists with matching size and checksum.
- Snapshot watermark is valid and does not exceed committed watermark.
- Mandatory indexes belong to the same generation/watermark.
- Journal tail starts at the exact next sequence.
- Segment inventory is contiguous with no missing committed ranges.
- Schema/format version is supported by this binary.
- Dedup/transaction metadata has a consistent watermark.

If any mandatory invariant fails, do not open readiness with that generation.

## 25. Journal Tail After Snapshot

Suppose snapshot watermark `T=123`. The active journal tail begins at 124:

~~~text
snapshot: 1..123
journal tail: 124..lastCommitted
~~~

Startup loads the snapshot and replays the tail from 124. If the journal has an uncommitted physical tail at sequence 124, recovery must truncate/discard the tail per framing protocol before the writer resumes; the next committed sequence remains 124 under this lab's sequence-allocation rules. If manifest/commit metadata proves sequence 124 committed yet the segment begins at 125, that is a gap and recovery must fail.

The manifest can record `journalStartSequence=124` alongside the segment list and start/end sequences. Verification must not rely solely on segment filenames.

## 26. Merging and Dedup Metadata

If the application supports idempotency keys, the snapshot must carry dedup state up to the same watermark:

~~~text
snapshot watermark = 123
dedup watermark = 123
~~~

If state already includes the operation at sequence 123 while dedup receipts reach only 120, a caller retrying operation 122 could reapply it. If dedup metadata leads the snapshot, the server might reject an operation not yet reflected in state.

The manifest must record the watermark or generation of the dedup index. When merging the journal, update state and dedup metadata within the same transaction boundary.

## 27. Java: Models for Snapshots and Generations

Example using Java 17:

~~~java
import java.nio.file.Path;
import java.util.List;

record SnapshotImage(
        long watermark,
        Path stagedFile,
        long recordCount,
        String sha256) {
}

record JournalRange(
        long fromSequenceInclusive,
        long toSequenceInclusive,
        List<Path> immutableSegments) {
}

record GenerationManifest(
        String generationId,
        String parentGenerationId,
        long snapshotWatermark,
        long journalStartSequence,
        String snapshotSha256,
        long snapshotSize,
        int schemaVersion) {
}

record CurrentPointer(
        String generationId,
        String manifestSha256) {
}
~~~

These records are illustrative models; production manifests must serialize under a versioned, checksummed format with a size-bounded parser.

## 28. Java: Snapshot Merge Orchestration

Separate protocol orchestration from codecs, journal parsers, and storage providers:

~~~java
import java.io.IOException;

final class SnapshotCoordinator {

    private final SnapshotStore snapshots;
    private final JournalStore journal;
    private final GenerationPublisher publisher;
    private final StoreLocks locks;

    SnapshotCoordinator(
            SnapshotStore snapshots,
            JournalStore journal,
            GenerationPublisher publisher,
            StoreLocks locks) {
        this.snapshots = snapshots;
        this.journal = journal;
        this.publisher = publisher;
        this.locks = locks;
    }

    String createAndPublish() throws IOException {
        try (LockHandle snapshotJobLock =
                     locks.acquireSnapshotJobLock()) {
            return createAndPublishUnderJobLock();
        }
    }

    private String createAndPublishUnderJobLock() throws IOException {
        SnapshotImage base;
        long baseWatermark;
        String baseGenerationId;
        JournalPin pin;
        String snapshotJobId = createSnapshotJobId();

        try (LockHandle writerBarrier = locks.acquireWriterBarrier()) {
            baseGenerationId = publisher.currentGenerationId();
            baseWatermark = journal.lastCommittedSequence();
            base = snapshots.captureImmutableState(
                    snapshotJobId, baseGenerationId, baseWatermark);
            if (base.watermark() != baseWatermark) {
                throw new IOException("Snapshot watermark mismatch");
            }
            pin = journal.pinAfter(snapshotJobId, baseWatermark);
        }

        boolean publishedAndVerified = false;
        String candidateGenerationId = null;
        try {
            snapshots.writeAndForce(snapshotJobId, base);

            long targetWatermark;
            try (LockHandle commitBarrier = locks.acquireCommitBarrier()) {
                targetWatermark = journal.lastCommittedSequence();
            }
            if (targetWatermark < baseWatermark) {
                throw new IOException("Committed watermark moved backwards");
            }
            JournalRange range = pin.rangeThrough(targetWatermark);

            SnapshotImage merged = journal.replayInto(
                    base, range, targetWatermark);
            if (merged.watermark() != targetWatermark) {
                throw new IOException("Merged snapshot watermark mismatch");
            }
            snapshots.verify(merged);

            candidateGenerationId =
                    publisher.buildGeneration(
                            merged, targetWatermark, baseGenerationId);
            publisher.verifyGeneration(candidateGenerationId);

            try (LockHandle publishLock = locks.acquirePublicationLock()) {
                publisher.verifyBaseStillCurrent(baseGenerationId);
                publisher.publishCurrent(candidateGenerationId);
                publisher.verifyCurrent(candidateGenerationId);
            }

            publishedAndVerified = true;
            return candidateGenerationId;
        } finally {
            if (publishedAndVerified) {
                try {
                    pin.release();
                } catch (IOException releaseFailure) {
                    journal.recordPinReleaseFailure(
                            snapshotJobId, releaseFailure);
                }
            } else {
                pin.retainForRecovery(snapshotJobId);
                snapshots.retainOrCleanupCandidate(snapshotJobId, base);
                publisher.retainOrCleanupJobArtifacts(
                        snapshotJobId, candidateGenerationId);
            }
        }
    }

    private static String createSnapshotJobId() {
        return java.util.UUID.randomUUID().toString();
    }

    interface SnapshotStore {
        SnapshotImage captureImmutableState(
                String jobId, String baseGenerationId, long watermark)
                throws IOException;
        void writeAndForce(String jobId, SnapshotImage image)
                throws IOException;
        void verify(SnapshotImage image) throws IOException;
        void retainOrCleanupCandidate(String jobId, SnapshotImage image)
                throws IOException;
    }

    interface JournalStore {
        long lastCommittedSequence() throws IOException;
        JournalPin pinAfter(String jobId, long watermark)
                throws IOException;
        SnapshotImage replayInto(
                SnapshotImage base,
                JournalRange range,
                long targetWatermark) throws IOException;
        void recordPinReleaseFailure(
                String jobId, IOException failure);
    }

    interface GenerationPublisher {
        String currentGenerationId() throws IOException;
        String buildGeneration(
                SnapshotImage merged,
                long watermark,
                String parentGenerationId) throws IOException;
        void verifyGeneration(String generationId) throws IOException;
        void verifyBaseStillCurrent(String expectedBaseGenerationId)
                throws IOException;
        void publishCurrent(String generationId) throws IOException;
        void verifyCurrent(String generationId) throws IOException;
        void retainOrCleanupJobArtifacts(
                String jobId, String candidateGenerationId)
                throws IOException;
    }

    interface StoreLocks {
        LockHandle acquireSnapshotJobLock() throws IOException;
        LockHandle acquireWriterBarrier() throws IOException;
        LockHandle acquireCommitBarrier() throws IOException;
        LockHandle acquirePublicationLock() throws IOException;
    }

    interface LockHandle extends AutoCloseable {
        @Override
        void close() throws IOException;
    }

    interface JournalPin {
        JournalRange rangeThrough(long targetWatermark) throws IOException;
        void release() throws IOException;
        void retainForRecovery(String jobId) throws IOException;
    }
}
~~~

This skeleton illustrates execution order rather than a complete implementation. `LockHandle` narrows `close` to `IOException` so `try-with-resources` works cleanly in this method. Snapshot jobs persist base generation, watermark, and job ID in metadata; `JournalPin` is a job-scoped token that must be durably persisted and protect the entire range `W+1..T`. The publication lock verifies `CURRENT` still matches the captured base generation; if another builder published a newer generation, the stale candidate must be rejected and rebased/retried. Release the token only after the new `CURRENT` is published and verified; if the publish outcome is unclear, `retainForRecovery` keeps the pin for reconciliation. If releasing the pin fails after commit, record a metric/event for the cleanup failure and let the lease continue blocking GC; never turn a verified commit into a write failure for the caller. Never release the pin merely because the base snapshot finished writing.

To avoid ambiguity, the exercise requires implementing explicit pin tokens instead of watermark-based pinning APIs in production. `retainOrCleanupJobArtifacts` runs keyed by `snapshotJobId` even when `buildGeneration` fails before returning a generation ID; it must re-read `CURRENT` and never delete a generation referenced by the pointer. If any post-publish phase throws an error, `CURRENT` state must be re-read before deciding whether the candidate committed.

## 29. Java: Verifying CURRENT and Manifest

The verifier should take a pointer snapshot and verify all artifacts from that same generation:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

final class ActiveGenerationVerifier {

    private final Path generationsRoot;
    private final PointerCodec pointerCodec;
    private final ManifestCodec manifestCodec;
    private final ArtifactVerifier artifacts;

    ActiveGenerationVerifier(
            Path storeRoot,
            PointerCodec pointerCodec,
            ManifestCodec manifestCodec,
            ArtifactVerifier artifacts) {
        this.generationsRoot = storeRoot.toAbsolutePath()
                .normalize().resolve("generations").normalize();
        this.pointerCodec = pointerCodec;
        this.manifestCodec = manifestCodec;
        this.artifacts = artifacts;
    }

    VerifiedGeneration verify(Path currentFile) throws IOException {
        CurrentPointer pointer =
                pointerCodec.readAndVerify(readBounded(currentFile, 4096));
        return verify(pointer);
    }

    VerifiedGeneration verify(CurrentPointer pointer) throws IOException {
        validateGenerationId(pointer.generationId());
        Path generation = generationsRoot.resolve(
                pointer.generationId()).normalize();
        if (!generation.startsWith(generationsRoot.normalize())) {
            throw new IOException("Generation path escapes storage root");
        }
        if (Files.isSymbolicLink(generation)) {
            throw new IOException("Generation directory must not be a symbolic link");
        }

        Path manifestPath = generation.resolve("manifest.json");
        if (Files.isSymbolicLink(manifestPath)) {
            throw new IOException("Manifest must not be a symbolic link");
        }
        byte[] manifestBytes = readBounded(manifestPath, 1024 * 1024);
        GenerationManifest manifest =
                manifestCodec.decodeAndVerify(
                        manifestBytes, pointer.manifestSha256());

        if (!manifest.generationId().equals(pointer.generationId())) {
            throw new IOException("CURRENT and manifest generation differ");
        }

        artifacts.verifySnapshot(generation, manifest);
        artifacts.verifyIndexes(generation, manifest);
        artifacts.verifyJournalTail(manifest);

        return new VerifiedGeneration(pointer, manifest, generation);
    }

    private static void validateGenerationId(String id)
            throws IOException {
        if (id == null || !id.matches("gen-[0-9]{1,12}")) {
            throw new IOException("Invalid generation ID");
        }
    }

    private static byte[] readBounded(Path path, long maximumBytes)
            throws IOException {
        if (Files.isSymbolicLink(path)) {
            throw new IOException("Metadata file must not be a symbolic link");
        }
        try (FileChannel channel = FileChannel.open(
                path, StandardOpenOption.READ)) {
            long size = channel.size();
            if (size < 1 || size > maximumBytes
                    || size > Integer.MAX_VALUE) {
                throw new IOException(
                        "Metadata size is outside allowed bounds");
            }
            ByteBuffer buffer = ByteBuffer.allocate((int) size);
            while (buffer.hasRemaining()) {
                int count = channel.read(buffer);
                if (count < 0) {
                    throw new IOException("Metadata file was truncated");
                }
                if (count == 0) {
                    throw new IOException("Metadata read made no progress");
                }
            }
            return buffer.array();
        }
    }

    interface PointerCodec {
        CurrentPointer readAndVerify(byte[] bytes) throws IOException;
    }

    interface ManifestCodec {
        GenerationManifest decodeAndVerify(
                byte[] bytes, String expectedSha256) throws IOException;
    }

    interface ArtifactVerifier {
        void verifySnapshot(Path generation, GenerationManifest manifest)
                throws IOException;
        void verifyIndexes(Path generation, GenerationManifest manifest)
                throws IOException;
        void verifyJournalTail(GenerationManifest manifest)
                throws IOException;
    }

    record VerifiedGeneration(
            CurrentPointer pointer,
            GenerationManifest manifest,
            Path directory) {
    }
}
~~~

This example focuses on the verification flow. In production, bound `CURRENT`/manifest sizes before reading all bytes, validate all relative paths inside the manifest, enforce symlink policies, verify schema/sequence continuity, and retain reader pins before GC can delete generations.

## 30. One Operation Uses One VerifiedGeneration

The verifier result should be an immutable object passed throughout the operation:

~~~java
try (GenerationLease lease = generationRegistry.pinCurrent()) {
    VerifiedGeneration active =
            verifier.verify(lease.pointerSnapshot());
    Snapshot snapshot = snapshotReader.open(active);
    Index index = indexReader.open(active);
    serveRequest(snapshot, index);
}
~~~

Never verify separately for the snapshot and then re-read `CURRENT` to find the index. Both must open from the same active reference. `GenerationLease` holds the pin until the request finishes; `pointerSnapshot` returns the `CurrentPointer` read while the registry lock protected the pin operation. If verification fails, `try-with-resources` still releases the lease. If using `verify(Path)`, the caller must guarantee the generation is already pinned before GC can remove it.

## 31. Garbage Collecting Old Generations

Never delete old generations right after `CURRENT` changes. There may still be:

- Readers using the old generation.
- Backup jobs copying the generation.
- Other snapshot/merge jobs using segments.
- An unexpired rollback window.
- Recovery needing a fallback generation.

GC preconditions:

1. The generation is no longer `CURRENT`.
2. No valid reader leases remain.
3. No backup/replication pins remain.
4. No recovery or snapshot jobs reference it.
5. The retention window has elapsed.
6. At least one verified generation/backup exists for recovery per policy.

GC should be idempotent and support dry-run/audit modes. Never delete a generation solely because its sequence name is lower than `CURRENT`.

## 32. Journal Retention After Merge

Once generation 42 at watermark 123 is published, journal entries through 123 have been absorbed into the snapshot. However, do not delete immediately:

- New `CURRENT` must be verified.
- Directory/manifest commits must satisfy the durability policy.
- Backups needing older journal segments may still be in progress.
- Reader/recovery pins may still reference them.
- Retention policy may require keeping a history window.

Journal segments may be garbage-collected only when all retention conditions are met. Until the new generation is verified, old journals remain critical recovery sources.

## 33. Crash Matrix for Snapshot/Merge

| Crash Point | Possible Remaining State | Recovery |
|---|---|---|
| Before capturing `W` | Old generation and journal | Use old `CURRENT` |
| After capturing `W`, before snapshot write | Temporary snapshot view | Discard candidate; journal remains source |
| Mid-snapshot write | Partial temp file | Do not publish; clean up by job ownership |
| After snapshot `force`, before replay | Snapshot candidate at `W` | Can resume if metadata/pins remain valid; otherwise rebuild |
| During replay `W+1..T` | Partial candidate state | Do not publish; replay again from snapshot `W` |
| After replay, before manifest | Merged candidate state | Verify/rebuild manifest; uncommitted |
| After manifest `force`, before `CURRENT` | Complete but inactive candidate generation | Keep or clean up; old `CURRENT` remains active |
| During `CURRENT` publication | Outcome may be indeterminate | Re-read `CURRENT` and verify digest |
| After `CURRENT` publication, before directory `force` | New generation may be visible; power-loss durability unclear | Reconcile `CURRENT` and backend |
| After `CURRENT` verification | New generation active per contract | Can begin retention/GC per policy |
| During GC | Some old artifacts may already be deleted | GC must be idempotent; never delete pinned artifacts |

Never select a new candidate merely because a staging directory has the newest timestamp. Only `CURRENT`/commit metadata defines the active generation.

## 34. Distinguishing Candidate Errors from Active Generation Errors

| Corrupt Artifact | Does Active `CURRENT` Point to It? | Action |
|---|---|---|
| Staging snapshot bad checksum | No | Discard candidate, keep old `CURRENT` |
| Candidate manifest missing | No | Do not publish; clean up later |
| Candidate generation verification fails | No | Halt job, keep journal pins and old `CURRENT` |
| `CURRENT` pointer bad checksum | Unknown | Do not open readiness; recover pointer per policy |
| Active snapshot bad checksum | Yes | Integrity incident; do not serve generation |
| Old unreferenced generation bad checksum | No | Log incident/retention audit; does not affect current if isolation is proven |

Proper classification prevents taking the store down over an uncommitted candidate while also preventing silently ignoring corruption in the serving generation.

## 35. Testing Sequence Gaps and Duplicates

Create fixtures for:

- Snapshot `W=120`, journal starts at 121: valid.
- Snapshot `W=120`, journal starts at 122: gap if 121 committed.
- Snapshot `W=120`, journal has two 121 records with same digest: handle per defined overlap protocol.
- Snapshot `W=120`, two 121 records with different digests: conflict/corruption.
- Record 121 full payload without commit marker: uncommitted.
- Transaction 121–123 missing commit marker: do not apply transaction.
- Snapshot `W=123` yet manifest states `W=122`: metadata mismatch.

Assertion: no candidate generation is ever published when the committed range is non-contiguous or transaction boundaries are invalid.

## 36. Testing Concurrent Appends and Snapshots

While a snapshot job runs:

1. Writer appends and commits multiple records.
2. Snapshot captures state at `W`.
3. Writer keeps appending through `T` and past `T`.
4. Snapshot job replays `W+1..T`.
5. Snapshot job publishes generation at `T`.
6. Startup/reloading the new generation replays the journal tail after `T`.

Verify:

- No records lost in `W+1..T`.
- Records `<= W` are never reapplied.
- Records `> T` remain in the journal tail.
- Snapshot watermark and manifest watermark match.
- Journal start sequence matches `T+1` or the protocol tail boundary.
- Final total state equals replaying the entire journal from the initial generation.

Use latches/barriers for deterministic scheduling; never rely on `Thread.sleep`.

## 37. Testing Crashes at Every Phase

Fault injection points:

~~~text
after capture W
after journal pin
after snapshot partial write
after snapshot force
after target watermark T
after replay record N
after merged snapshot verify
after manifest force
after generation publish
after CURRENT publish
after CURRENT verify
before journal GC
during generation GC
~~~

After each crash:

- Restart from `CURRENT`.
- Verify the active generation.
- Replay the journal tail.
- Compare state against expected results.
- Verify no duplicate/lost records.
- Verify journal pins were not released prematurely.
- Verify GC did not delete referenced artifacts.

Process kills do not fully simulate power loss. Power-loss durability requires an appropriate storage-stack test environment.

## 38. Testing Active Generation Verifier

Cases:

- Valid `CURRENT`, manifest, and snapshot.
- `CURRENT` pointing to a nonexistent generation.
- Bad `CURRENT` checksum.
- Manifest digest mismatch with pointer.
- Manifest generation ID differs from `CURRENT`.
- Bad snapshot size/checksum.
- Index belonging to an old generation.
- Journal tail missing sequences.
- Unsupported schema version.
- Manifest path containing `../`.
- `CURRENT` changing while a reader uses a generation.
- GC running while a reader holds a lease.

The verifier must fail closed on invalid required artifacts. Readers holding a pin on an older generation may finish their operation against that snapshot if policy allows.

## 39. Testing Journal Retention and Garbage Collection

Tests:

- Old generation retained while reader pin held.
- Old generation retained while backup pin held.
- Journal segments `W+1..T` not deleted while snapshot job replays.
- GC deletes only segments covered by the active snapshot and permitted by retention.
- GC crashing mid-batch and re-running remains safe.
- Expired leases after process death are handled properly.
- A stale lease does not retain the entire journal indefinitely.

GC is part of storage correctness. Deleting too early breaks recovery; keeping everything forever fills the volume.

## 40. Observability for Snapshots and Merges

Suggested metrics:

| Metric | Meaning |
|---|---|
| `snapshot_jobs_total` | Snapshot jobs started |
| `snapshot_jobs_failed_total` | Failed snapshot jobs |
| `snapshot_duration_seconds` | Capture/serialization duration |
| `snapshot_bytes_written` | Snapshot bytes |
| `snapshot_watermark` | Watermark of candidate/active snapshot |
| `journal_records_replayed_total` | Records replayed |
| `journal_replay_failures_total` | Replay errors |
| `journal_gap_detected_total` | Sequence gaps |
| `journal_pinned_segments` | Currently pinned segments |
| `generation_publish_failures_total` | Generation/`CURRENT` publish failures |
| `active_generation_verified` | 1 if active generation is verified |
| `active_generation_watermark` | Watermark of the active generation |
| `generation_gc_bytes_total` | Bytes garbage-collected |
| `generation_gc_blocked_total` | GC blocked by pins/retention |

Avoid putting high-cardinality generation IDs, segment IDs, or full paths into metric labels. Use structured logs for detailed references.

## 41. Structured Log for a Snapshot Cycle

Example:

~~~json
{
  "event": "snapshot_merge_completed",
  "snapshotJobId": "snapshot-2026-12-09-004",
  "baseGeneration": "gen-000041",
  "newGeneration": "gen-000042",
  "baseWatermark": 120,
  "targetWatermark": 123,
  "recordsReplayed": 3,
  "snapshotSha256": "sha256:...",
  "manifestSha256": "sha256:...",
  "currentPublished": true,
  "activeGenerationVerified": true
}
~~~

Failure logs must include phase, base generation, `W`, `T` if determined, pin token/reference, exception class, and commit state. Never log business payloads.

## 42. Runbook When Snapshot Merge Fails

1. Identify `snapshotJobId` and phase.
2. Read `CURRENT` to determine the currently active generation.
3. Verify the active generation before deciding how to proceed.
4. Check base generation, `W`, and target `T`.
5. Verify journal segments `W+1..T` are intact and unmodified.
6. Verify checksums/sequences/transaction commit markers.
7. Retain pins if the candidate is resumable; otherwise preserve evidence and start a new job.
8. Never publish an unverified candidate.
9. Never delete journal segments before the new generation is active and retention conditions are satisfied.
10. After publication, verify `CURRENT` and the active generation before opening readiness or running GC.

If `CURRENT` is unreadable or the active generation fails verification, transition to not-ready and invoke the dedicated recovery policy.

## 43. Common Pitfalls

- **Copying the snapshot file while a writer modifies it:** snapshot can be inconsistent. Capture an immutable state at a watermark.
- **Taking the watermark after serialization:** metadata can race ahead of bytes. Capture `W` alongside the snapshot view.
- **Replaying from the start of the journal:** records already in the snapshot get reapplied. Replay after `W`.
- **Replaying to EOF:** may apply uncommitted records or records appended after the target cut. Lock `T`.
- **Skipping sequence gaps:** produces state with missing data. Halt the merge.
- **Deleting the journal immediately after writing the snapshot:** crashing before publish loses recovery sources. Wait for `CURRENT` verification and retention.
- **Overwriting the old generation:** readers may still be using it. Use immutable generations.
- **Publishing `CURRENT` before manifest/snapshot:** readers see a generation missing artifacts. Verify candidate before publish.
- **Selecting generations by timestamp:** timestamps are not commit points. Use `CURRENT`.
- **Reading `CURRENT` multiple times in one request:** snapshot/index can span mismatched generations. Pin a single pointer.
- **GC unaware of reader/backup pins:** deletes artifacts still in use. Use leases/retention.
- **Two snapshot builders publishing without coordination:** stale builder can overwrite `CURRENT`. Use a publication lock/base check.
- **Treating atomic move as power-loss durability:** requires `force` and provider/backend semantics.

## 44. Complete Practice Workflow

Execute in order:

1. Create a store with generation 41, snapshot watermark 120, and journal committed through 123.
2. Build a parser verifying framing, length, checksum, and commit markers.
3. Build a state reducer applying records by sequence.
4. Capture immutable snapshot state at `W=120`.
5. Pin journal segments starting after `W`.
6. Write the snapshot candidate, `force`, and verify checksum.
7. Fix target watermark `T=123` under the commit barrier.
8. Replay records 121–123 in order and verify continuity.
9. Verify final state and dedup/transaction metadata.
10. Write immutable generation 42 and its manifest.
11. `force` artifacts and manifest per durability policy.
12. Acquire the publication lock and confirm base `CURRENT` is unchanged.
13. Publish `CURRENT` pointing to `gen-42`.
14. Re-read `CURRENT` and verify the active generation.
15. Open a reader pin on `gen-42`, then attempt snapshot `gen-43` to confirm old readers remain consistent.
16. Release journal pins and GC old segments only once retention/reader/backup conditions are met.
17. Add crash injection at every boundary and run recovery.

## 45. Acceptance Criteria

| Criterion | Expected Result |
|---|---|
| Snapshot capture | State and watermark `W` belong to the same consistent cut |
| Journal pin | Segments after `W` are never GC'd during snapshot job |
| Replay | Applies only committed records `W+1..T` |
| Sequences | No unresolved gaps or duplicates |
| Transactions | Never snapshot/replay mid-uncommitted transaction |
| Snapshot artifact | Valid checksum and record count |
| Manifest | Consistent generation, watermark, and inventory |
| `CURRENT` | Points to published and verified generation |
| Readers | Use a single generation throughout an operation |
| Journal tail | Records after `T` remain and start at the exact boundary |
| Crash before `CURRENT` | Old generation stays active |
| Crash around `CURRENT` | Recovery verifies pointer and candidate |
| GC | Never deletes pinned generations/segments |
| Concurrent snapshot jobs | Stale candidates cannot overwrite newer generations |
| Startup | Opens readiness only after active generation verification |

## Conclusion

Snapshots and journals can be merged safely only when the snapshot reflects a consistent cut at watermark `W`, required journals are pinned, and committed records from `W+1` through target watermark `T` are replayed in order, exactly once. The candidate must become an immutable generation with a verified manifest and checksums before `CURRENT` is published. Readers read `CURRENT` once and pin the generation for the duration of the operation; GC deletes artifacts only when no readers, backups, recovery jobs, or snapshot jobs reference them. If a crash occurs around publication, re-read the commit point and verify the generation instead of picking files by timestamp. The complete workflow must validate sequence continuity, transaction boundaries, journal tail, active generation, and retention before the service resumes serving.
