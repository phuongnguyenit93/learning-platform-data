# Verifying Snapshots and Selecting the Log Chain to Replay

When an application starts after a failure, it needs to determine two things before rebuilding state: **which snapshot/checkpoint is complete and trustworthy**, and **which WAL (write-ahead log) chain continues precisely from that snapshot**. Selecting the newest snapshot solely by directory name or file modification time is insufficient. A snapshot may be recent yet only partially written; a WAL segment may exist yet be missing an earlier segment, belong to a different generation, or contain uncommitted records.

A safe recovery procedure verifies the manifest and every file in the snapshot, determines the LSN reflected by the snapshot, and locates contiguous WAL segments starting from the next LSN. Under a redo-only protocol, recovery redoes only records of committed transactions. Under an undo/redo protocol, recovery must process history and undo uncommitted transactions per the corresponding algorithm. If the latest snapshot is invalid or the WAL is missing a segment, the application must try an older snapshot with a complete log chain, or halt and report an error to restore from backup. Never skip over log gaps and continue as if data were still consistent.

This lesson covers verifying snapshots and selecting WAL chains for durable file-based storage in Java. Examples assume monotonically increasing LSNs and snapshots taken at consistent transaction boundaries. If a snapshot is taken while transactions are still running, metadata must retain active transaction information and the log records needed to finish or undo them.

Java examples use `record` and `Stream.toList()`, assuming Java 17 or higher.

## 1. Snapshot and WAL Solve Two Different Parts of Recovery

A snapshot stores data state built up to a specific point. The WAL stores changes occurring after that point or changes not yet fully reflected in the snapshot.

~~~text
WAL:
  LSN 100  UPDATE A
  LSN 101  UPDATE B
  LSN 102  COMMIT txn-7
  LSN 103  UPDATE C
  LSN 104  COMMIT txn-8
  LSN 105  UPDATE D
  LSN 106  COMMIT txn-9

Snapshot:
  snapshot-42
  lastIncludedLsn = 104
  contains state after txn-8

Recovery:
  load snapshot-42
  replay WAL from LSN 105
  result includes txn-9
~~~

If the snapshot already reflects all changes up to LSN 104, replaying records starting from 100 could apply transactions a second time. Starting at 107 would lose the transaction at LSN 105–106. Thus the snapshot's LSN boundary is essential data, not decorative metadata.

### Concepts to Distinguish

| Concept | Meaning |
|---|---|
| Snapshot ID | Identifies a specific snapshot |
| Generation ID | Identifies a data file set belonging to the same version |
| Checkpoint LSN | Log point the snapshot claims to reflect |
| Last included LSN | Last LSN already incorporated into the snapshot state |
| Replay start LSN | First LSN recovery needs to read next |
| Last durable LSN | Last log point confirmed durable per the WAL protocol |
| Segment range | LSN range contained in a WAL segment |
| Store ID | Identifies the data store to prevent mixing snapshots/logs from other stores |

In a simple model, snapshots are created at transaction boundaries and `lastIncludedLsn` is the LSN of the last reflected commit. `replayStartLsn` equals `lastIncludedLsn + 1`. If a snapshot can capture state mid-transaction, this formula is insufficient; you must save an active transaction table and retain earlier log records needed for recovery to resolve those transactions.

### Example of Choosing the Wrong Starting Point

Suppose the snapshot reflects state up to LSN 500:

- Start replay from 500: may reapply the last record in the snapshot.
- Start replay from 501: resumes cleanly right after the snapshot.
- Start replay from 503: loses records 501 and 502.
- Choose a segment just because its filename has the highest number: does not prove the segment contains 501.

Recovery must rely on verified metadata and segment contents, not inferences from filenames.

## 2. Creating a Snapshot at a Consistent Boundary

A snapshot must represent an explainable state. If the application copies files one by one while a writer is updating them, the snapshot may hold file A at the new version and file B at the old version. Each individual file may pass its checksum, yet the set as a whole does not belong to a single transaction boundary.

There are two common ways to create a consistent snapshot.

### Approach A: Pause Writers at a Checkpoint Boundary

1. Prevent new transactions from starting or acquire a checkpoint lock.
2. Wait for in-flight transactions to finish or handle per protocol.
3. Determine the last committed and fully applied LSN.
4. Force the corresponding data files and indexes.
5. Create the snapshot from that exact file/version set.
6. Write the manifest and force it.
7. Publish the snapshot via atomic replacement of the current pointer or manifest.
8. Release the checkpoint lock.

This approach is straightforward and suits small file stores, though writers pause during the checkpoint.

### Approach B: Snapshot from an Immutable Generation

If writers always create new generations rather than mutating files in use by readers, a snapshot can reference an immutable generation:

~~~text
store/
├── generations/
│   ├── gen-0041/
│   │   ├── data-a.bin
│   │   ├── data-b.bin
│   │   └── index.bin
│   └── gen-0042/
│       ├── data-a.bin
│       ├── data-b.bin
│       └── index.bin
├── snapshots/
│   ├── snapshot-0041.manifest
│   └── snapshot-0042.manifest
└── control/
    └── current.manifest
~~~

The snapshot manifest points to the completed generation and records `lastIncludedLsn`. Readers open the manifest once and read all files within that generation. Generations are never modified in place after publication.

### Snapshots Must Align with Transactions

A snapshot must not cut across a multi-file transaction. For example, a transaction updating A and B has WAL records:

~~~text
LSN 200: BEGIN txn-20
LSN 201: UPDATE A
LSN 202: UPDATE B
LSN 203: COMMIT txn-20
~~~

A snapshot capturing state after LSN 201 but before 203 may contain the new A and the old B. Without active transaction metadata and required logs, recovery cannot tell which changes to complete or undo.

A simple policy for file stores is to publish snapshots only after transaction boundaries complete and all changes belonging to prior transactions have been forced. To checkpoint while transactions are active, the manifest must store transaction IDs, states, first LSNs to retain, and the data needed for recovery to process them.

## 3. Snapshot Manifest: Source of Truth for Verification

Do not infer snapshot contents by listing a directory and picking files that look newest. A manifest published last precisely defines which files belong to the snapshot and which checkpoint it represents.

Logical manifest example:

~~~yaml
formatVersion: 2
storeId: file-store-main
logId: wal-main
snapshotId: snapshot-0042
generationId: gen-0042
checkpointLsn: 104
lastIncludedLsn: 104
createdAt: 2026-12-09T03:30:00Z
files:
  - path: data-a.bin
    size: 8192
    sha256: "..."
  - path: data-b.bin
    size: 16384
    sha256: "..."
  - path: index.bin
    size: 4096
    sha256: "..."
manifestChecksum: "..."
~~~

This is a conceptual structure; the actual format can be binary or JSON. Manifests should be versioned so recovery knows how to parse and verify them. In simple models, `checkpointLsn` and `lastIncludedLsn` are equal. If an implementation uses two distinct points, `lastIncludedLsn` must accurately describe which data is already reflected in the snapshot; recovery computes `replayStartLsn` from this point rather than substituting `checkpointLsn`.

### What to Check

| Check | Purpose | On Failure |
|---|---|---|
| Manifest parses | Format is not truncated or malformed | Reject candidate |
| Format version supported | Recovery understands encoding | Try compatible reader or report error |
| Store ID matches | Prevent mixing data from another store | Reject candidate |
| Snapshot/generation ID consistent | Files belong to the same snapshot set | Reject candidate |
| Valid checkpoint LSN | Unambiguous replay boundary | Reject candidate |
| File list complete | Snapshot is not missing mandatory components | Reject candidate |
| File sizes match | Detect truncated or altered files | Reject candidate |
| Per-file checksums match | Detect content corruption | Reject candidate |
| Manifest checksum/signature valid | Metadata was not altered | Reject candidate |
| Paths stay inside snapshot root | Avoid reading unintended external files | Reject candidate |

Checksums should be computed over the exact file bytes. If the manifest is serialized, define canonical encoding or compute the checksum over a deterministic representation so key ordering or whitespace never alters the checksum.

SHA-256 detects accidental content modification with extremely high probability. To defend against an attacker who can modify both files and the manifest, a plain checksum is insufficient; a MAC or digital signature with separately protected keys is needed.

### Do Not Follow Arbitrary Paths in the Manifest

Every relative path in the manifest must be resolved under the snapshot root and verified to remain inside the root after normalization. Disallow path traversal such as `../` or absolute paths pointing outside. File stores may encounter symbolic links; if the threat model includes other users modifying directories, check symlinks and platform access permissions.

## 4. Verifying Snapshots in Java

The following example illustrates verifying size and SHA-256 of snapshot files. `SnapshotFile` is a record describing data parsed from the manifest.

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

record SnapshotFile(String relativePath, long size, String sha256) {}

static String sha256(Path path)
        throws IOException, NoSuchAlgorithmException {

    MessageDigest digest = MessageDigest.getInstance("SHA-256");

    try (InputStream input = Files.newInputStream(path)) {
        byte[] buffer = new byte[64 * 1024];
        int count;

        while ((count = input.read(buffer)) != -1) {
            digest.update(buffer, 0, count);
        }
    }

    return HexFormat.of().formatHex(digest.digest());
}

static Path resolveSnapshotFile(Path snapshotRoot, String relativePath)
        throws IOException {

    Path root = snapshotRoot.toRealPath();
    Path candidate = root.resolve(relativePath).normalize();

    if (!candidate.startsWith(root)) {
        throw new IOException("Snapshot path escapes snapshot root");
    }

    Path realCandidate = candidate.toRealPath();

    if (!realCandidate.startsWith(root)) {
        throw new IOException("Snapshot file points outside snapshot root");
    }

    return realCandidate;
}

static void verifyFile(Path snapshotRoot, SnapshotFile file)
        throws IOException, NoSuchAlgorithmException {

    Path path = resolveSnapshotFile(snapshotRoot, file.relativePath());

    long actualSize = Files.size(path);
    if (actualSize != file.size()) {
        throw new IOException("Snapshot file size mismatch: "
            + file.relativePath());
    }

    String actualHash = sha256(path);
    if (!actualHash.equalsIgnoreCase(file.sha256())) {
        throw new IOException("Snapshot checksum mismatch: "
            + file.relativePath());
    }
}
~~~

This function demonstrates path, size, and hash checks; it does not parse the manifest, verify signatures, or guarantee the file is not modified after verification. In systems with concurrent writers/attackers sharing access, lock immutable snapshots or open file handles and manage their lifecycle to prevent time-of-check/time-of-use races.

## 5. WAL Segments: Identifying the Right Log Stream and LSN Range

WAL is often split into multiple segments to bound file sizes and ease checkpointing, backup, or cleanup. Each segment needs metadata identifying which log stream it belongs to and which LSN range it covers.

Example segment header:

~~~text
storeId       = file-store-main
logId         = wal-main
formatVersion = 3
segmentId     = 000042
firstLsn      = 105
lastLsn       = 208
previousId    = 000041
previousHash  = ...
segmentHash   = ...
sealed        = true
~~~

An open segment may not know its final `lastLsn` until closed or scanned. A sealed segment requires complete metadata and a verified checksum. The segment header must be written and forced per protocol before the writer uses that segment.

### Properties That Must Match

- Store ID and log ID must match the snapshot manifest.
- Format version must be supported by recovery.
- Segment ID and first/last LSN must be valid.
- Segments must chain in proper order.
- If using a hash chain, `previousHash` must match the prior segment's hash.
- Every record must have its own framing and checksum.
- Segments must not be modified after sealing.

Hash chaining detects replaced, missing, or reordered segments if chain metadata is protected. It does not replace per-record checksums and does not authenticate against deliberate tampering if an attacker can rewrite the entire chain. Authentication against tampering requires MACs/signatures.

### LSN Contiguity

In this lesson's examples, a log stream assigns monotonically consecutive LSNs to WAL records. If segment A ends at LSN 104, the next segment must start at LSN 105. A chain might look like:

~~~text
segment-000041: LSN 1   .. 104
segment-000042: LSN 105 .. 208
segment-000043: LSN 209 .. 310
~~~

Never skip segment 000042 just because segment 000043 exists. If an implementation uses byte-offset LSNs or allows valid gaps, define chaining by log position and previous pointers instead of adding 1. What matters is that the chaining rule is explicitly defined and verifiable.

## 6. Verifying WAL Segments Before Replay

Each segment must be inspected independently before joining the chain:

| Check | Expected Result |
|---|---|
| Header parses | Sufficient bytes, valid magic and version |
| Store ID/log ID match | Segment belongs to right store and log |
| Valid Segment ID | No duplicates or conflicts |
| Valid `firstLsn`/`lastLsn` | `first` is not greater than `last` |
| Valid record scan | All complete frames have valid checksums |
| LSN increases per rules | No duplicates or out-of-order jumps |
| Segment hash matches | Contents match metadata |
| Previous segment link matches | Chain is unbroken and un-reordered |
| Valid seal marker | Segment is genuinely closed if marked sealed |

If the final active segment hits EOF mid-record, it may be an incomplete tail caused by a crash. Recovery stops at the last complete record. Under an exclusive recovery lock, the incomplete tail may be truncated and the segment forced. If a sealed segment contains invalid frames or a checksum mismatch, treat it as corruption; never auto-truncate a segment already published as complete.

### Distinguishing Missing Segments from Truncated Segments

- Missing segment ID mid-chain: log gap; halt recovery.
- Segment has header but lacks final record bytes at active tail: incomplete tail recoverable via truncation.
- Sealed segment has wrong size/hash: corruption.
- Duplicate segment IDs with different contents or LSN ranges: conflict/corruption.
- Segments with anomalous overlapping ranges: verify whether duplicate or fork; never pick one arbitrarily.
- Segment with a different `logId`: does not belong to the current chain, skip only when the catalog confirms it belongs to a separate log stream.

Never select WAL segments by sorting filenames and concatenating them all. Filenames are just labels; header and chain metadata are authoritative.

## 7. Determining Replay Start LSN and Durable End LSN

Given a verified transaction-consistent snapshot:

\[
replayStartLsn = lastIncludedLsn + 1
\]

Recovery must determine the durable end LSN from the WAL protocol. Never just take the highest LSN from any file in the directory, as that file could be an orphan segment, an old copy, or unforced log data.

The durable head can be stored in a safely published WAL catalog/manifest. The catalog might contain:

~~~yaml
storeId: file-store-main
logId: wal-main
lastDurableLsn: 310
segments:
  - id: 000042
    firstLsn: 105
    lastLsn: 208
    checksum: "..."
  - id: 000043
    firstLsn: 209
    lastLsn: 310
    checksum: "..."
~~~

The catalog itself must have versioning, checksum, and atomic update rules. Another option is determining the durable end by scanning forced sealed segments plus the active segment and valid commit records per the WAL protocol. In either case, recovery must distinguish last appended, last forced, and last committed LSN.

### Three Milestones Never to Conflate

- **Last appended LSN:** last record written to a buffer or file API, not necessarily durable.
- **Last forced LSN:** last record that passed a successful `force` per protocol.
- **Last committed LSN:** last commit verifiable by recovery as durable.

With multi-record transactions, some UPDATEs may carry higher LSNs than the last commit yet belong to an uncommitted transaction. Recovery must not apply them. If a commit record is forced, the transaction's UPDATEs must precede the commit in the WAL per write-ahead ordering.

### Locating the Required Chain

Suppose snapshot `lastIncludedLsn = 104` and durable end LSN = 310. Recovery must find a contiguous segment chain covering 105..310. Segments covering 1..104 do not need replay; segments covering 105..208 and 209..310 must be verified.

If the first available segment covers 106..208, LSN 105 is missing. Recovery must not start at 106. It must find another snapshot whose boundary fits the surviving chain, or stop and request backup/repair.

## 8. Selecting Snapshot and WAL Chain as a Pair

Do not pick the snapshot and WAL independently. A valid snapshot may lack the WAL needed to reach the durable end; a valid WAL chain may fail to connect to the snapshot due to a mismatched log ID or missing LSNs.

Candidate selection procedure:

1. List published snapshot manifests in the snapshot catalog.
2. Sort candidates by `lastIncludedLsn` descending, trusting none yet.
3. For each candidate, verify manifest, store ID, format version, file list, sizes, checksums, and generation.
4. Compute `replayStartLsn`.
5. Locate a WAL chain with matching store/log ID contiguously covering `replayStartLsn` to durable end.
6. Verify records, checksums, sequences, and commit boundaries across the chain.
7. If both candidate and chain are valid and complete, select that snapshot + WAL pair.
8. If the candidate fails, try an older candidate if sufficient logs remain.
9. If no pair is valid, halt recovery and report an error; never skip gaps.

~~~mermaid
flowchart TD
    A["Read snapshot catalog and WAL catalog"] --> B["Sort snapshots by LSN descending"]
    B --> C["Select candidate snapshot"]
    C --> D{"Manifest and all files valid?"}
    D -->|No| H["Try older snapshot"]
    D -->|Yes| E["Compute replayStartLsn"]
    E --> F["Find WAL chain with matching store/log"]
    F --> G{"Chain contiguous to durable end?"}
    G -->|No| H
    G -->|Yes| I["Select snapshot + WAL chain"]
    H --> J{"More candidates?"}
    J -->|Yes| C
    J -->|No| K["Halt; require backup or repair"]
~~~

### Why Prefer the Latest Candidate with a Valid Chain?

A newer snapshot reduces the number of records that must be replayed. However, preferring the latest applies only after verifying the entire snapshot and chain. A snapshot at LSN 300 missing an index file cannot be used. A snapshot at LSN 250 with valid checksums whose WAL starting at 251 is missing also cannot recover to durable end 310.

If a snapshot at LSN 200 has all files intact and WAL 201..310 is contiguous, it may be the right choice even though it requires more replay. If a newer snapshot at LSN 250 is valid and WAL 251..310 is also contiguous, choose snapshot 250 because it requires less work.

### When Fallback Cannot Solve the Problem

If WAL records are lost from LSN 251 to 280, a snapshot at LSN 250 cannot replay to 310. An older snapshot at LSN 200 needs even more logs and cannot cross that gap either. Recovery must halt at the last provable durable state or restore from another backup/replica. Never lower the durable end to hide lost logs if the system already acknowledged those transactions to callers.

## 9. Transaction Analysis Before Replay

WAL stores records in LSN order, yet records from concurrent transactions may interleave. Recovery must group records by transaction ID to avoid applying part of an uncommitted transaction.

Example:

~~~text
LSN 201: BEGIN txn-A
LSN 202: UPDATE txn-A, file=A.dat
LSN 203: BEGIN txn-B
LSN 204: UPDATE txn-B, file=C.dat
LSN 205: COMMIT txn-B
LSN 206: UPDATE txn-A, file=B.dat
LSN 207: COMMIT txn-A
~~~

Transaction B commits before transaction A despite starting later. Recovery must not assume transactions finish in `BEGIN` order. It must analyze each transaction's commit marker.

### Transaction State Table

| Record | State After Reading | Handling |
|---|---|---|
| BEGIN | Active | Create transaction entry |
| UPDATE/DELETE/PUT | Active | Store or reference record requiring redo/undo |
| COMMIT | Committed | Mark transaction eligible for redo |
| ABORT | Aborted | Do not redo; undo if protocol already applied changes |
| END | Complete/retired per protocol | Can be removed from active table once safe |

A transaction having only `BEGIN` and `UPDATE` without `COMMIT` is uncommitted. Under a redo-only protocol, ignore its changes because data files were not permitted to receive them yet. Under an undo/redo protocol, recovery must undo if uncommitted changes could have been written out to data files.

The committed-only redo rule in the simpler examples here assumes data files receive no changes before `COMMIT`. If the storage engine permits writing uncommitted pages (steal), use a full undo/redo protocol. Algorithms like ARIES redo necessary history and then undo uncommitted transactions; never substitute a committed-only filter for that algorithm.

### Replay Order

Under a redo-only protocol, recovery selects only committed transactions and applies their records in ascending LSN order to preserve write order. Under an undo/redo protocol, the engine may redo necessary history and then undo loser transactions per its own algorithm. Never reorder records solely by transaction ID or file path.

If a transaction has multiple changes requiring atomicity, recovery can apply them into a staging generation and publish that generation once complete. If recovery writes directly to data files, writers must be exclusively locked and all readers blocked until recovery finishes.

### Transactions Started Before the Snapshot

Earlier examples assumed snapshots occur at transaction boundaries with no active transactions. If a snapshot is taken while `txn-A` has logged `BEGIN/UPDATE` without `COMMIT`, the snapshot manifest must record the active transaction table and the first LSN to retain for `txn-A`. Recovery must read back far enough in `txn-A`'s log to decide whether to redo or undo.

Never take `lastIncludedLsn + 1` and delete all older records if a transaction began before the checkpoint and ended after it. A non-transaction-consistent checkpoint requires extra metadata so recovery can handle open transactions.

## 10. Recovery Workflow from Startup to Publish

A recovery workflow can be broken into sequential steps:

1. **Acquire recovery lock:** prevent other writers from appending or modifying snapshots/WAL while scanning.
2. **Read catalogs:** read snapshot catalog and WAL catalog; verify store ID, log ID, and format version.
3. **Validate snapshots:** check manifest, generation, file list, sizes, and checksums.
4. **Validate WAL metadata:** verify segment headers, ranges, chain links, and seal states.
5. **Select recovery plan:** choose the latest snapshot having a contiguous WAL chain to the durable end.
6. **Scan WAL records:** verify framing, checksums, LSNs, and transaction boundaries.
7. **Analyze transactions:** identify committed, aborted, and active transactions.
8. **Restore snapshot:** load or copy the snapshot into a staging directory/generation.
9. **Redo:** apply records per LSN and recovery protocol; for redo-only, replay only committed transactions.
10. **Undo if required by protocol:** revert uncommitted transactions that wrote data out, in engine undo order.
11. **Validate recovered state:** check file count, checksums, indexes, sequences, and required invariants.
12. **Publish recovered generation:** write/force manifest, publish current pointer via an appropriate atomic mechanism.
13. **Checkpoint:** record new recovery point and reclaim WAL only when retention allows.
14. **Release lock:** reopen writers and readers.

~~~mermaid
flowchart TD
    A["Acquire recovery lock"] --> B["Validate snapshot candidates"]
    B --> C["Validate WAL segments and chain"]
    C --> D["Select snapshot + WAL plan"]
    D --> E["Scan records and analyze transactions"]
    E --> F["Restore snapshot to staging"]
    F --> G["Redo per recovery protocol"]
    G --> H["Undo incomplete transactions if required"]
    H --> I["Verify files, indexes and invariants"]
    I --> J{"Recovered state valid?"}
    J -->|No| K["Keep staging and evidence; report failure"]
    J -->|Yes| L["Force manifest and publish generation"]
    L --> M["Checkpoint and apply retention"]
    M --> N["Release recovery lock"]
~~~

### Why Use a Staging Generation?

If recovery overwrites the snapshot or current data files in place and fails halfway through, the original recovery source can be damaged further. A staging generation preserves the source snapshot and WAL; if redo fails, staging can be removed after investigation and another candidate tried.

For small file stores, staging consumes extra space due to copying data. Hard links or copy-on-write can be used if supported by filesystem and permissions, provided files shared with the source snapshot are never mutated. If staging is not used, a sufficiently strong backup/rollback protocol is needed before modifying original data.

## 11. Java Example: Selecting a Contiguous WAL Chain

The following example illustrates selecting segments matching store/log and verifying the chain covers from `replayStartLsn` to `durableEndLsn`. It assumes segment metadata is already parsed and each segment's checksum/hash has been verified separately.

~~~java
import java.io.IOException;
import java.util.ArrayList;
import java.util.Comparator;
import java.util.List;
import java.util.Objects;

record WalSegment(
    String storeId,
    String logId,
    String segmentId,
    long firstLsn,
    long lastLsn
) {
    WalSegment {
        Objects.requireNonNull(storeId);
        Objects.requireNonNull(logId);
        Objects.requireNonNull(segmentId);

        if (firstLsn < 0 || lastLsn < firstLsn) {
            throw new IllegalArgumentException("Invalid LSN range");
        }
    }
}

static List<WalSegment> selectWalChain(
        List<WalSegment> available,
        String expectedStoreId,
        String expectedLogId,
        long replayStartLsn,
        long durableEndLsn) throws IOException {

    if (replayStartLsn > durableEndLsn) {
        return List.of();
    }

    List<WalSegment> candidates = available.stream()
        .filter(segment ->
            segment.storeId().equals(expectedStoreId)
                && segment.logId().equals(expectedLogId)
                && segment.lastLsn() >= replayStartLsn
                && segment.firstLsn() <= durableEndLsn)
        .sorted(Comparator.comparingLong(WalSegment::firstLsn))
        .toList();

    for (int i = 1; i < candidates.size(); i++) {
        WalSegment previous = candidates.get(i - 1);
        WalSegment current = candidates.get(i);
        if (current.firstLsn() <= previous.lastLsn()) {
            throw new IOException(
                "WAL segment ranges overlap: " + previous.segmentId()
                    + " and " + current.segmentId()
            );
        }
    }

    List<WalSegment> selected = new ArrayList<>();
    long expectedLsn = replayStartLsn;

    while (expectedLsn <= durableEndLsn) {
        WalSegment match = null;

        for (WalSegment segment : candidates) {
            if (segment.firstLsn() <= expectedLsn
                    && segment.lastLsn() >= expectedLsn) {
                if (match != null) {
                    throw new IOException(
                        "WAL segment overlap at LSN " + expectedLsn
                    );
                }
                match = segment;
            }
        }

        if (match == null) {
            throw new IOException(
                "Missing WAL segment covering LSN " + expectedLsn
            );
        }

        if (!selected.isEmpty()) {
            WalSegment previous = selected.get(selected.size() - 1);
            long nextExpected = Math.addExact(previous.lastLsn(), 1);

            if (match.firstLsn() != nextExpected) {
                throw new IOException(
                    "Discontiguous WAL chain before segment "
                        + match.segmentId()
                );
            }
        }

        selected.add(match);
        expectedLsn = Math.addExact(match.lastLsn(), 1);
    }

    return List.copyOf(selected);
}
~~~

The code above assumes segments have non-overlapping ranges and contiguous LSNs. If the first segment starts before `replayStartLsn`, it can still be selected because it holds the LSN to start reading; the reader skips records before `replayStartLsn` in that segment. If a subsequent segment overlaps or two copies cover the same LSN, the code stops instead of picking one arbitrarily.

In production, also verify `previousSegmentId`/hash, segment seal markers, record checksums, and log generations. Selecting the chain does not by itself prove the records inside the segments are valid.

## 12. Selecting a Snapshot Candidate with a Valid WAL Chain

Selecting snapshot and log can be expressed as a candidate loop. Candidates are ordered by `lastIncludedLsn` descending to favor newer snapshots, but selected only after both snapshot and WAL chain pass verification.

~~~text
candidates = snapshots sorted by lastIncludedLsn descending

for snapshot in candidates:
    if not verifyManifest(snapshot):
        continue

    if not verifyAllSnapshotFiles(snapshot):
        continue

    replayStart = snapshot.lastIncludedLsn + 1

    try:
        chain = selectWalChain(
            storeId,
            logId,
            replayStart,
            durableEndLsn
        )
        verifyAllSegmentsAndRecords(chain)
        return RecoveryPlan(snapshot, chain)
    catch MissingSegment or CorruptChain:
        continue

fail recovery: no valid snapshot + WAL chain
~~~

In production code, do not catch every `IOException` and skip the candidate. Classify errors clearly:

- Invalid snapshot candidate: may try an older candidate.
- WAL chain missing segment or discontiguous: may try another candidate if another chain can cover it.
- Permission denied, disk I/O error, or device failure: do not treat as a simple rejected candidate; this may be an environmental failure requiring a halt.
- Corruption in a segment marked sealed: preserve evidence and report error, do not auto-repair.
- No candidate reaches the confirmed durable end: halt recovery and require backup/replica/repair.

### Do Not Use Timestamps as the Primary Criterion

File timestamps can change during copying, restoration, or synchronization. A snapshot copied today can hold state older than a snapshot created yesterday. Selecting by `lastIncludedLsn`, generation, store ID, and checksum is far more reliable than timestamps.

If two snapshots share the same `lastIncludedLsn` yet differ in generation or checksum, do not assume they are identical. They may represent two branches/forks of data. Compare parent generation, log ID, and manifest lineage; if the relationship cannot be proven, halt and investigate.

### Can a Snapshot Be Newer Than the Durable WAL?

No. A snapshot cannot claim to reflect an LSN greater than the last durable LSN of the same log stream without a protocol proving those changes were committed and the snapshot data is durable. If metadata shows a checkpoint past the durable WAL head, the snapshot and WAL catalog may belong to different generations or metadata may be corrupted.

## 13. Safe Replay and Updating Recovery State

After selecting a `RecoveryPlan`, recovery scans the WAL chain by LSN. For each record:

1. Verify record framing and checksum.
2. Check that the LSN falls within the replay range.
3. Parse transaction ID and record type.
4. Update the transaction analysis table.
5. Under a redo-only protocol, enqueue only changes of committed transactions for redo; under an undo/redo protocol, process both history and loser transactions per the chosen algorithm.
6. Apply redo in ascending LSN order.
7. Write `applied LSN` or version marker per protocol.
8. Force staging data before publishing the generation.

### Applied LSN

A data page or record may store the last applied LSN. When replaying a record whose LSN is less than or equal to the applied LSN, recovery can skip it if the applied LSN is stored safely alongside the data.

Never store applied LSN separately in an unrelated file if a crash could write data bytes without the marker, or vice versa. If the marker becomes inconsistent with the data, recovery may skip needed changes or apply them out of order. Use page checksums/versions, idempotent WAL after-images, or generation manifests to establish applied state.

### Redo via After-Images

Writing target values is usually idempotent:

~~~java
static void applyBalance(Map<String, Long> balances,
                         String accountId,
                         long newBalance) {
    balances.put(accountId, newBalance);
}
~~~

Re-running an instruction that sets balance to 80 still yields 80. A command adding -20 is not idempotent without an applied marker; replaying it twice subtracts 40. If the WAL carries relative operations, transaction ID/LSN and once-only enforcement are required.

### Do Not Publish While Redo Is Incomplete

Readers must not read the staging generation while recovery is still applying records. Publish only after:

- All committed transactions requiring replay have been processed.
- Data files and indexes have been forced.
- The new manifest records the exact generation and applied LSN.
- Necessary checksum and invariant checks have passed.

If validation fails, preserve source snapshot/WAL and staging for investigation. Do not switch the current pointer.

## 14. Crash Matrix for Snapshot and WAL Selection

| Failure Point | Observable State | Recovery Action |
|---|---|---|
| During snapshot creation, before writing manifest | Stray snapshot files without manifest commit | Ignore unpublished candidate |
| While writing a snapshot file | Size/checksum mismatch | Reject candidate |
| After writing all files, before publishing manifest | Snapshot may be complete yet uncommitted | Use only if catalog/commit marker confirms publish |
| After publishing manifest, before updating current pointer | Candidate may be valid yet not active | Verify catalog/lineage; do not guess by name |
| Active WAL segment truncated mid-last-record | Incomplete tail | Stop at last valid record; truncate under exclusive lock if policy allows |
| Sealed WAL segment has bad checksum | Corruption | Stop chain and preserve evidence |
| Missing segment mid-chain | LSN gap | Try another snapshot with complete chain; otherwise halt |
| Two overlapping segments with different contents | Fork/conflict | Halt and investigate |
| Valid snapshot with different store ID from WAL | Wrong log lineage | Reject candidate pair |
| Snapshot LSN exceeds durable WAL head | Contradictory metadata | Halt and inspect catalog/backup |
| Crash mid-redo across multiple files | Incomplete staging | Discard incomplete staging or resume idempotent redo from snapshot/WAL |
| Crash after publishing new generation | Current pointer may have switched | Re-read pointer and verify published generation |
| Crash during new checkpoint | Checkpoint metadata may be uncommitted | Use previous checkpoint |
| Crash during cleanup of old WAL | Some segments deleted | Continue only if checkpoint/retention proves remaining logs suffice |

This table assumes manifests/current pointers have their own commit protocol. A finished manifest file is not necessarily durably published; recovery must distinguish temporary candidates, committed candidates, and active candidates.

## 15. Testing Snapshot and WAL Selection

Recovery tests should use temporary directories populated with multiple snapshots and WAL segments constructed as fixtures. Each fixture must have a known store ID, generation, LSN range, checksum, and transaction records.

Cases to test:

- Latest snapshot has all files and contiguous WAL chain: select latest snapshot.
- Latest snapshot missing one file: fall back to older snapshot.
- Latest snapshot valid yet missing segment after checkpoint: try another candidate; if no chain reaches durable end, fail.
- Two snapshots with same LSN but different generations: do not automatically merge metadata.
- WAL chain has a gap: recovery halts.
- WAL chain has an overlap: recovery halts.
- Segment belongs to a different `storeId`/`logId`: excluded from chain.
- Active segment has incomplete tail: replay only complete records.
- Sealed segment has bad checksum: report corruption.
- Transaction has UPDATE without COMMIT: do not redo under redo-only protocol.
- Transaction has COMMIT: redo all changes in LSN order.
- Crash mid-redo between file A and B: subsequent recovery completes from snapshot/WAL.
- Snapshot at transaction boundary: replay starts from `lastIncludedLsn + 1`.
- Snapshot with active transaction: requires active transaction metadata and appropriate log retention.

### Testing Chain Contiguity

With a fixture having snapshot `lastIncludedLsn = 104`, a valid chain must cover 105..310. You can construct:

~~~text
segment-41: 1..104
segment-42: 105..208
segment-43: 209..310
~~~

Failure fixtures:

~~~text
Gap:
  segment-42: 106..208
  segment-43: 209..310

Overlap:
  segment-42: 105..210
  segment-43: 209..310

Wrong log:
  segment-42: logId=wal-other, 105..208
~~~

Tests must verify the valid chain is chosen and all three failure fixtures are rejected. Do not assert only the returned segment count; assert first LSN, last LSN, store ID, log ID, and segment order.

### Testing Snapshot Fallback

Create three candidates:

- `snapshot-10` at LSN 100 with an invalid checksum.
- `snapshot-20` at LSN 200 valid, belonging to `logId wal-branch-B`; this branch's chain is missing the segment covering LSN 201.
- `snapshot-15` at LSN 150 valid, belonging to `logId wal-main`; the WAL catalog confirms `wal-main` chain from 151..300 is contiguous to the durable end.

Recovery must skip `snapshot-20` because its branch lacks a complete log chain, skip `snapshot-10` because of its bad checksum, and then choose `snapshot-15` if the catalog confirms `wal-main` is a valid lineage to the durable end. If no candidate is valid, recovery must fail instead of starting up in a state missing transactions.

## 16. Common Design Pitfalls

| Pitfall | Consequence | Fix |
|---|---|---|
| Choosing snapshot by file modification time | May pick an old or incomplete snapshot | Use manifest, LSN, generation, and checksum |
| Choosing WAL segments by filename | Miss segments or splice wrong logs | Verify header, log ID, and LSN chain |
| Replaying from `lastIncludedLsn` instead of next LSN | Double-apply snapshot's final record | Use defined `replayStartLsn` |
| Replaying from LSN greater than `replayStartLsn` | Lose committed transactions | Verify contiguous chain coverage |
| Verifying only manifest, not child files | Snapshot contains truncated or corrupted files | Check size and checksum of every file |
| Using mid-transaction snapshot without active table | Multi-file state inconsistent | Snapshot at transaction boundaries or retain active transaction metadata |
| Checking only `lastLsn` of final segment | Miss mid-chain gaps | Verify entire segment chain |
| Skipping segments with bad checksums | Replay untrusted data | Halt and recover from another candidate/backup |
| Treating last appended as last durable | May accept unforced transactions | Track appended, forced, and committed LSN separately |
| Replaying every UPDATE regardless of COMMIT | Apply uncommitted transactions | Analyze transactions before redo |
| Deleting old WAL right after creating snapshot | Lose needed recovery logs if snapshot isn't durable | Publish and force snapshot first; apply retention |
| Writing recovery directly onto source snapshot | Another crash can destroy recovery source | Use staging generation or rollback protocol |
| Publishing before validating | Readers see broken generation | Validate and force before switching current pointer |

## 17. Operations, Retention, and Protecting Recovery Sources

Recovery is not only a startup algorithm. The system must keep sufficient snapshots and WAL so a valid candidate remains recoverable throughout the data lifecycle.

Milestones to monitor:

| Metric | Meaning |
|---|---|
| Latest published snapshot LSN | Most recent published snapshot |
| Latest verified snapshot LSN | Most recent snapshot that passed verification |
| Last appended LSN | Last record appended |
| Last forced LSN | Last record forced successfully |
| Last committed LSN | Last verified commit |
| Earliest retained LSN | Earliest LSN remaining in WAL |
| Active reader/snapshot watermark | Oldest point still needed by readers |
| Recovery target LSN | Data point to recover up to |
| Recovery duration | Time spent choosing snapshot, scanning, and replaying |
| WAL gap/corruption count | Incidents of missing or corrupted logs |

Never reclaim WAL merely because a new snapshot appeared. Delete segments only once the snapshot/manifest is durably published, all necessary transactions are applied, no reader/replica/backup still needs old logs, and retention policy allows it.

### Intentionally Retaining Multiple Snapshots

Keep at least one verified snapshot prior to the current snapshot to allow fallback if a new candidate becomes corrupted. For critical stores, retain multiple generations by time or capacity, and test periodically by running test restores.

A backup is not valid merely because files were copied. Verify checksums, manifests, WAL range, and restorability from that backup set. Snapshot and WAL backups must belong to the same recovery lineage; never pair one store's snapshot with another store's WAL.

### Protecting Catalogs and Manifests

The snapshot catalog, WAL catalog, and current pointer govern which data recovery trusts. They require:

- Format version and store ID.
- Checksums or signatures appropriate to the threat model.
- Write temp file, force, then atomic replace.
- Retain previous version until the new one is verified.
- Prevent unauthorized processes from mutating metadata.
- Rules for handling temp files and orphan manifests after crashes.

Checksums detect accidental modifications; MACs/signatures are needed to authenticate origin against intentional tampering.

## 18. Key Principles to Remember

- Snapshots must represent a consistent state and record `lastIncludedLsn`.
- Multi-file snapshots require a manifest listing every file, size, checksum, store ID, and generation.
- Replay starts at the LSN following what the snapshot already reflects, never inferred from filenames.
- WAL segments must belong to the same store/log and chain contiguously by LSN or log position.
- Never ignore gaps, overlaps, or corruption in the WAL chain.
- Distinguish last appended, last forced, and last committed LSN.
- With redo-only, replay only transactions with valid COMMITs; with undo/redo, process both history and loser transactions per the chosen algorithm.
- Mid-transaction snapshots require active transaction metadata and keeping enough old logs.
- Choose snapshot and WAL chain as a pair; prefer the newest candidate only after verifying both.
- Use a staging generation to preserve source snapshot/WAL during recovery.
- Publish only after redo, force, and validation complete.
- Reclaim WAL only when checkpoints, transactions, readers, replicas, and backup retention all permit.
- Test bad snapshots, WAL gaps, overlaps, incomplete tails, missing commits, and mid-replay crashes.
- Periodically test backup restores to prove recoverability.

## Self-Check Exercises

1. Why can a snapshot not be selected solely by file modification time?
2. How do `lastIncludedLsn` and `replayStartLsn` differ?
3. Why does a multi-file snapshot need a manifest and per-file checksums?
4. What errors can arise from a snapshot taken in the middle of a multi-file transaction?
5. When is an active transaction table needed inside a checkpoint?
6. What metadata does a WAL segment header need to verify lineage?
7. Why must both gaps and overlaps be checked in a segment chain?
8. How do last appended, last forced, and last committed LSN differ?
9. Why must not every UPDATE record be replayed?
10. If the latest snapshot is valid yet WAL records after the checkpoint are missing, what should recovery do?
11. Why should the durable end LSN never be lowered to hide lost logs?
12. How does a staging generation protect the source snapshot?
13. When is recovery permitted to truncate an incomplete tail?
14. Why must a checksum mismatch on a sealed segment be treated as corruption?
15. Which conditions must be met before reclaiming old WAL?
16. Which crash points should be tested across snapshotting, replay, and publication?

Reliable recovery starts by proving that snapshot and WAL belong to the same lineage, carry clear LSN boundaries, and contain no gaps. When a complete data chain cannot be proven, halting recovery and preserving evidence is safer than starting from a state that looks valid yet has lost transactions.
