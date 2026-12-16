# Rebuilding Indexes from Verified Source Files

An index is normally derived data: it maps business keys to record IDs, segments, byte offsets, or snapshot positions. When an index is missing, stale, corrupted, or no longer matches the data generation, the application can rebuild it by scanning source files. However, a rebuild is trustworthy only when those source files have been verified and form a consistent view.

Scanning a half-written journal by mistake, pairing a snapshot from one generation with segments from another, or ignoring tombstones can yield a new index with a valid checksum that still returns wrong results. The proper workflow establishes the source view first, verifies the manifest and every file, scans committed records, applies all business rules, builds the index in a new generation, validates it independently, and then publishes it.

## 1. Identify the Source of Truth Before Rebuilding

An index may only be built from authoritative source data. Depending on architecture, the source of truth may consist of:

- A published snapshot at a checkpoint.
- Journal segments continuing from the snapshot and containing committed transactions.
- A manifest defining the file set, generation, sequences, and checksums forming a single view.
- Tombstones or metadata needed to identify deleted or superseded records.

Never rebuild from an arbitrary directory by grabbing every `.dat` or `.log` file. Directories may contain temporary files, uncommitted generations, old backups, crash orphans, or files retained for investigation.

### 1.1. The Manifest Defines the Source Set

The manifest should describe the source generation and the files in the published view:

```json
{
  "sourceGeneration": "layout-0043",
  "checkpoint": 1200,
  "snapshot": {
    "file": "snapshot-0043.snap",
    "length": 8192,
    "sha256": "..."
  },
  "segments": [
    {
      "file": "journal-0043-a.log",
      "firstSequence": 1201,
      "lastSequence": 1250,
      "length": 65536,
      "sha256": "..."
    }
  ],
  "committedSequence": 1250
}
```

This example is illustrative. Real manifests need format versions, segment ordering rules, transaction boundaries, and confirmation that the manifest itself committed. If an index spans multiple partitions, the manifest needs per-partition watermarks instead of assuming a single global sequence.

### 1.2. Never Select Sources by Filename or Modification Time

The highest generation name, newest `lastModifiedTime`, or largest file does not prove a file committed. A newer file might simply be temporary output from an earlier rebuild or a half-built generation left by a crash.

Use the manifest/commit record as the authority. Only files referenced by the active manifest belong to the source view used for rebuilding. Unreferenced files must be classified separately as backups, temps, orphans, or artifacts for investigation.

## 2. Verifying the Manifest and Every Source File

Before scanning, verify sources in an explicit sequence:

1. Read the manifest consistently: hold an appropriate shared lock or pin an immutable manifest generation.
2. Verify manifest magic, format version, and checksum/commit marker.
3. Verify `sourceGeneration`, checkpoint, and committed watermark.
4. For each file, confirm its name is within the allowed namespace and its path does not escape the storage root.
5. Verify the file exists, has the expected file type, stays within size limits, and matches the declared generation.
6. Compute checksums over actual bytes read and compare against the manifest or committed metadata.
7. Parse snapshot/segment headers and verify format version, sequence range, and record framing.
8. Verify segments chain contiguously without unexpected sequence gaps or overlaps.
9. Construct a `VerifiedSourceView` only after every mandatory condition passes.

Checksums must be computed from actual bytes read. Do not merely compare metadata self-declared by a source file against metadata inside that same file. If the manifest itself is not protected by a commit protocol, file checksums alone do not prove the manifest was the published version.

### 2.1. Checking Paths and File Types

Filenames in a manifest are untrusted input requiring validation. Never resolve an arbitrary path without checking containment:

```java
Path root = configuredRoot.toAbsolutePath().normalize();
Path candidate = root.resolve(fileName).normalize();
if (!candidate.startsWith(root)) {
    throw new IOException("Source path escapes storage root");
}
```

This is a lexical check. If directories can be modified by untrusted processes, symbolic links could point real paths outside root. In that case, restrict directory permissions, check real paths appropriately, or use `SecureDirectoryStream` where supported by the provider.

Do not follow symbolic links by default when naming policy requires source files to be regular files. Use `LinkOption.NOFOLLOW_LINKS` when checking file types per design. Perform all path checks inside a protected access scope to minimize TOCTOU races between validation and opening.

### 2.2. Checking Sizes and Checksums

Before allocating buffers or collections:

- Cross-check file size against manifest length.
- Enforce maximum limits on snapshots, segments, records, and payloads.
- Verify `offset + length` does not overflow.
- Reject negative lengths or lengths exceeding remaining size.
- Stream-compute checksums to avoid loading entire files into RAM.

Checksums detect unintended byte modifications, yet do not prove data is semantically valid. After checksums pass, parse structures and verify invariants.

## 3. Pinning a Consistent Source View During Scans

A common bug is validating files and then letting a writer mutate the source before the rebuild completes. The index may then mix records from old and new generations.

Two common models apply:

**Immutable generations:** published snapshots and segments are never modified in place. The rebuilder reads the manifest once and pins those generation files until the build finishes. Writers build a new generation independently.

**Lock-based view:** the rebuilder acquires a shared/exclusive lock on a stable lock file throughout source verification and scanning; writers require a matching exclusive lock before modifying source data. This is simple to reason about, though it can block writers for a long time.

If the journal continues appending, the manifest must specify a committed watermark `C`. The rebuilder scans the prefix up to `C` and ignores bytes beyond it. Clear framing/commit boundaries are still required to locate the valid ending offset; never infer the watermark from `Files.size()`.

### 3.1. Immutable Sources Do Not Stay Around Forever

Immutable generations are safe only while files are not altered during reads. Cleanup must wait until no readers or rebuilders reference the old generation. Use reference counts, leases, epochs, or verified retention windows. Never delete segments immediately when the manifest switches to a new generation if an active rebuild still references the old manifest.

### 3.2. Multiple Partitions Need a Consistent Snapshot

If an index combines multiple partitions, pin watermarks/generations for all partitions at a single snapshot point or via a defined consistency protocol. Reading partition A at sequence 80 and partition B at sequence 95 can produce an invalid view if a business transaction touched both.

When no global transaction boundary exists, the index must explicitly record a watermark vector and serve only queries that accept that consistency level. Never combine independent watermarks and label them a global snapshot.

## 4. Determining Exactly Which Records Enter the Index

Not every parseable byte in a journal belongs in the index. The rebuilder must process only records inside the committed source view that remain valid under business semantics.

Rules to define:

- Apply only transactions with valid commit markers/boundaries.
- Skip or properly handle aborted transactions per format.
- Verify sequences advance according to journal rules.
- Detect duplicate transaction IDs and payload conflicts.
- Apply updates in commit order.
- Apply tombstones to remove deleted records.
- Handle key renames and key schema changes.
- Retain historical versions/record IDs if business queries require them.

For example, suppose a journal contains:

```text
seq=10 CustomerCreated(id=7, name="An")
seq=11 CustomerRenamed(id=7, name="Bình")
seq=12 CustomerDeleted(id=7)
```

If the index serves current-customer lookups, the final result must not include `id=7`. If the index serves historical queries, historical entries may be kept with status flags and validity intervals. Rebuilders must know which query semantics the index serves.

### 4.1. Updates and Tombstones

If the same key appears multiple times, a current-state index must normally point to the latest valid version by sequence. A tombstone is a meaningful change: it clears the current mapping or marks the key deleted.

Never simply insert new entries into a map while ignoring deletes. Ignoring tombstones brings back deleted records. If a record is later restored, the reducer must apply delete and restore events in exact sequence order.

### 4.2. Multi-Record Transactions

If a transaction spans multiple events, index them only once the transaction commits completely. For example, `BEGIN`, `EVENT`, `EVENT`, `COMMIT`: hitting EOF before `COMMIT` means the transaction was never published. Never index half a transaction.

If the index maps transaction IDs, create the entry only after verifying the transaction ID and commit boundary. If the index serves individual record lookups, determine which records inside the transaction become visible on commit.

## 5. Choosing Which Data Gets Indexed

Before scanning, define index keys and values:

| Component | Design Questions |
|---|---|
| Key | Which field is queried? Is it unique? Is it case-sensitive? |
| Normalization | How are Unicode, whitespace, case folding, and locales normalized? |
| Value | Store record ID, segment + byte offset, page ID, or primary key? |
| Version | Can the key schema evolve over time? |
| Duplicates | With multiple records per key, keep latest, all, or raise an error? |
| Deletes | Do tombstones remove entries or retain history? |
| Scope | Index per tenant, partition, record type, or full store? |

Key normalization rules must stay deterministic across rebuilds. Previously calling `toLowerCase()` with the default locale can make results depend on the host machine's locale. For case-insensitive identifiers, explicitly define the normalization algorithm, such as `Locale.ROOT`, Unicode normalization form, and rule version.

Never alter key normalization silently. When rules change, increment `keySchemaVersion`, build a new index generation, and publish under a migration protocol.

## 6. Byte Offsets Must Come from the Byte Stream

If the index stores offsets to reopen records in files, offsets must be byte positions. Never use character counts or Java string lengths as byte offsets in UTF-8; a single character can span multiple bytes.

For instance, text records containing Vietnamese characters can require more UTF-8 bytes than UTF-16 code units in a `String`. Using character counts as offsets will read the wrong position after any multi-byte record.

Principles:

- Capture offsets from `FileChannel.position()` or byte positions tracked by a binary parser.
- Use identical framing/encoding rules during both build and lookup.
- Bind offsets to a specific source generation/segment ID.
- Verify offsets are non-negative, do not overflow, and fit within file size.
- Whenever compaction replaces segments or rewrites files, rebuild the index since old offsets are invalid.

For indexes storing only logical record IDs, byte offsets are unnecessary; lookups go through another mapping layer. Choose representations according to query needs and cost.

## 7. Streaming, Bounded Source Scans

Avoid `Files.readAllBytes` or loading all records into a `HashMap` if the source can exceed available memory. Rebuilders should read sequentially, validate each record, and feed entries into a bounded builder.

A scanner should:

1. Open the source file in read-only mode.
2. Record the starting byte offset of the record.
3. Read the fixed header and verify magic/version/length.
4. Check length bounds before allocating payload buffers.
5. Read full payload/checksum, handling partial reads.
6. Verify checksum and commit boundary.
7. Parse the event and verify sequence/schema.
8. Feed the change into the index builder.
9. Advance to the verified next byte offset.

Avoid `Files.lines()` for binary journals or length-framed formats. For text formats, enforce explicit charsets and a parser supporting escaping/multiline; if byte offsets are needed, the parser must track exact byte positions separately.

### 7.1. Example: Reading Headers and Payloads with FileChannel

The following snippet is a skeleton for a binary format whose header has `int magic`, `int payloadLength`, and payload. Production formats additionally require version, sequence, transaction boundaries, and checksums:

```java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void readFully(FileChannel channel, ByteBuffer buffer, long position)
        throws IOException {
    long cursor = position;
    while (buffer.hasRemaining()) {
        int count = channel.read(buffer, cursor);
        if (count < 0) {
            throw new EOFException("Incomplete record");
        }
        if (count == 0) {
            throw new IOException("File read made no progress");
        }
        cursor += count;
    }
    buffer.flip();
}

static void scan(Path source, RecordConsumer consumer) throws IOException {
    final int MAGIC = 0x46505231;
    final int MAX_PAYLOAD = 16 * 1024 * 1024;

    try (FileChannel channel = FileChannel.open(
            source, StandardOpenOption.READ)) {
        long fileSize = channel.size();
        long offset = 0L;

        while (offset < fileSize) {
            long recordOffset = offset;
            ByteBuffer header = ByteBuffer.allocate(Integer.BYTES * 2)
                    .order(ByteOrder.BIG_ENDIAN);
            readFully(channel, header, offset);

            int magic = header.getInt();
            int payloadLength = header.getInt();
            if (magic != MAGIC) {
                throw new IOException("Invalid record magic at " + offset);
            }
            if (payloadLength < 0 || payloadLength > MAX_PAYLOAD) {
                throw new IOException("Invalid payload length at " + offset);
            }

            long payloadOffset = Math.addExact(offset, header.capacity());
            long recordEnd = Math.addExact(payloadOffset, payloadLength);
            if (recordEnd > fileSize) {
                throw new EOFException("Truncated payload at " + offset);
            }

            ByteBuffer payload = ByteBuffer.allocate(payloadLength);
            readFully(channel, payload, payloadOffset);
            consumer.accept(recordOffset, payload.asReadOnlyBuffer());
            offset = recordEnd;
        }
    }
}

@FunctionalInterface
interface RecordConsumer {
    void accept(long byteOffset, ByteBuffer payload) throws IOException;
}
```

This example only illustrates preserving byte offsets and reading complete bytes; it is not a production parser since it lacks checksums, sequences, transaction markers, versions, tail recovery, or total record limits. `readFully` also assumes a stable source file; when used on mutable sources, pin generation/locks and watermarks before scanning.

If a file terminates mid-header or mid-payload, do not blindly treat it as a valid record. For append-only journals, recovery can classify the incomplete tail and truncate to `validEnd` per commit protocol. For immutable snapshots/segments already verified by a manifest, a truncated record indicates corruption and must halt the rebuild.

## 8. Building Indexes In-Memory or Out-of-Core?

The build strategy depends on source and index sizes:

| Build Strategy | When Suitable | Limits |
|---|---|---|
| In-RAM `HashMap` | Small datasets with clear size limits. | Can exhaust heap on large sources. |
| In-RAM sort then sequential write | Index needs key order and fits in memory. | Must have enough RAM for entries/sort buffers. |
| External sort | Datasets larger than RAM. | Needs temporary runs, multi-way merge, and cleanup. |
| Partition/shard build | Sources with independent partitions. | Requires merge and cross-partition consistency rules. |
| B-tree/page builder | Indexes needing range lookups and paged updates. | Requires validating page links, root, and free lists. |

### 8.1. In-RAM HashMap

For small indexes, `Map<Key, IndexEntry>` can collect entries. Cap entry counts and estimate memory usage; Java object overhead often exceeds raw payload byte size.

If duplicate keys resolve to the latest record, the reducer must compare sequences and replace entries by rule. Never rely on file ordering or `HashMap` iteration order to decide the winning entry.

### 8.2. External Sort

For large datasets, write size-bounded temporary sorted runs and merge multiple runs into the final index. Every run needs a format, checksum, source generation, and cleanup policy. If a process crashes, unpublished runs are temps/orphans; never treat them as the active index.

Merging must handle duplicate keys, sequences, tombstones, and transaction visibility using the exact same reducer as an in-RAM build. When two runs share a key, deciding which entry wins must depend on sequence/semantics, never run filename.

### 8.3. Bounded Memory and Backpressure

Builders should enforce limits for:

- Record and key sizes.
- Entries per batch/run.
- Total retained buffers.
- Concurrent temporary files.
- Open files during merging.
- Queue depth between scanner and writer.

If the index writer is slower than the scanner, apply backpressure or run sequentially. Never create unbounded queues that grow the heap uncontrollably.

## 9. Java: Rebuild Pipeline with an Explicit Source View

A rebuild service should accept a `VerifiedSourceView` constructed only after validating the manifest and files. Never let the rebuild function discover arbitrary files in a directory on its own.

```java
import java.io.IOException;
import java.nio.file.Path;
import java.util.List;

final class VerifiedSourceView {
    final String layoutGeneration;
    final long committedSequence;
    final List<Path> immutableSegments;
    final String manifestFingerprint;

    VerifiedSourceView(String layoutGeneration,
                       long committedSequence,
                       List<Path> immutableSegments,
                       String manifestFingerprint) {
        this.layoutGeneration = layoutGeneration;
        this.committedSequence = committedSequence;
        this.immutableSegments = List.copyOf(immutableSegments);
        this.manifestFingerprint = manifestFingerprint;
    }
}

IndexHandle rebuild(VerifiedSourceView source, Path indexDirectory)
        throws IOException {
    IndexBuilder builder = IndexBuilder.create(source);
    for (Path segment : source.immutableSegments) {
        scanVerifiedSegment(segment, source.committedSequence, builder);
    }
    return builder.finish(indexDirectory);
}
```

`VerifiedSourceView`, `IndexBuilder`, and `scanVerifiedSegment` are application abstractions. Only a trusted verifier should invoke the constructor; never let arbitrary callers assemble views from unverified paths. `List.copyOf` requires Java 10 or later; for Java 8, use an appropriate unmodifiable copy.

`scanVerifiedSegment` must skip records past the committed watermark if the file is appendable and enforce transaction boundaries before calling the builder. If source segments are immutable and the manifest verified whole-file lengths/checksums, scanning the exact full segments can be enforced.

## 10. Independently Verifying the Built Index

Do not blindly trust the builder that just wrote the file. Once finished, reopen the index with an independent reader and verify:

- Header, format version, source generation, and fingerprint.
- Source sequence/watermark embedded in the index.
- Payload length and checksum.
- Entry count and page/bucket structures.
- Key ordering or uniqueness if required by the format.
- Offsets/record IDs reference existing records in the source view.
- Keys inside records at offsets match index entry keys.
- Tombstones and updates are reflected accurately.
- A verification query set matches a full scan.

For critical indexes, apply two levels of validation:

1. **Structural validation:** read the entire structure and verify links, bounds, and checksums.
2. **Semantic validation:** cross-check keys/offsets against sources or run business invariants over the built index.

Sampling reduces startup time yet does not prove the full index is right. When correctness is mandatory, full semantic validation should run during builds or in pre-publish verification jobs.

### 10.1. Comparing Against a Full Scan

A strong verification method builds a key set from a source scan and compares it against index lookups:

- Keys present in the source must be found.
- Deleted keys must not appear in a current-state index.
- Duplicate keys must obey defined rules.
- Lookups must point to the exact record/version.
- Range queries must return accurate ordering if the index is ordered.

For large datasets, compare counts, checksums of canonicalized entry lists, and run strategic sampling. Explicitly document the actual validation depth; never call sampling a full verification.

## 11. Publishing a New Index Without Exposing Partial Files

Never write directly over an index currently used by readers. Create a new generation or temporary file:

```text
indexes/
  customer-index-gen-0042.idx
  customer-index-gen-0043.tmp
  manifest.current
```

Typical publication sequence:

1. Create a unique temporary file on the same filesystem as the target index.
2. Write headers and entries, finalizing checksum/length.
3. Call `FileChannel.force(true)` per durability policy.
4. Close the file and reopen it for structural/semantic validation.
5. Publish to an immutable generation name using `ATOMIC_MOVE` if supported by the provider.
6. Create a new manifest referencing the source view and new index generation.
7. Force the temporary manifest and publish it per commit protocol.
8. Only after the new manifest commits is the index considered current.
9. Retain old generations until readers finish using them.

If `ATOMIC_MOVE` is unsupported and atomicity is required, fail closed or use another designed commit protocol. Never silently overwrite the active index. If an index file is published while the manifest has not committed, that file is an uncommitted orphan and readers must ignore it.

### 11.1. Index Publish and Manifest Commit Are Two Distinct Steps

An index generation may exist on disk without yet being the active index. The manifest is the single point publishing the pairing between source generation and index generation. Readers open only the index referenced by the committed manifest.

If a crash happens after index publication but before manifest commit, recovery preserves the old manifest and can clean up the new index after confirming no process uses it. If a crash happens after manifest commit, new readers use the new index; old generations remain per retention/reference policy.

### 11.2. Never Clean Up Old Generations Too Early

A reader may have read manifest generation 42 right before the manifest switched to 43 and still hold index 42 open. Deleting file 42 right after publication can make the reader fail mid-lookup.

Use an explicit lifetime mechanism: open file handles, per-process reference counts, leases, epoch grace periods, or retention windows long enough for request limits. Across multiple processes, an in-RAM counter in one JVM cannot prove no other process still holds a reader.

## 12. Handling Concurrency When Multiple Processes Rebuild

Two processes discovering a missing index may concurrently scan and write two distinct generations. This will not necessarily corrupt data if generation files are immutable and uniquely named, yet only one result should publish for a given source view.

Options:

- Use an exclusive rebuild lock keyed by index name/source generation so only one builder runs.
- Allow parallel builds with compare-and-publish: before committing the manifest, confirm the source generation matches what was built from and the manifest was not already updated by another builder.
- If another process already published a valid index for the same source fingerprint, discard the duplicate build and adopt the published generation.

Lock files used for coordination must remain stable—never deleted or recreated while processes may hold locks. Within a single JVM, coordinate threads with `ReentrantLock` before requesting `FileLock` to avoid `OverlappingFileLockException`.

Avoid holding an exclusive lock on the entire storage if only rebuilding an independent partition and the architecture allows per-partition locking. However, if the index is global or spans multiple partitions, lock scope must cover the entire source view used.

## 13. Recovering from an Interrupted Rebuild

Crashes can strike at any step:

| Crash Point | Possible Remaining State | Recovery Action |
|---|---|---|
| Mid source scan | No new index, or temp runs present. | Keep old manifest; verify, then clean up temps/orphans. |
| Mid temp index write | Incomplete temp file. | Do not use; delete/quarantine after confirming no builder is running. |
| After index force, before publish | Complete temp, unreferenced by manifest. | Can revalidate and resume or rebuild; never treat automatically as current. |
| After index publish, before manifest commit | New index generation exists, unpublished. | Readers keep using old manifest. |
| After manifest commit | New index is current per manifest. | Verify source/index pair and retain old generation per retention. |
| Mid old-generation cleanup | Leftover files may remain. | Repeat idempotent cleanup after checking reader lifetimes. |

Recovery must be idempotent: running repeatedly must never delete a referenced index or publish an unvalidated generation. Never pick the largest filename to determine post-crash state.

## 14. Policy When the Source Cannot Be Verified

If the manifest fails its checksum, a snapshot is corrupted, sequence ranges conflict, or the journal has corruption in the middle, never rebuild the index from remaining readable portions and return results as if complete.

Policy should distinguish:

- **Faulty index, valid source:** index can be rebuilt.
- **Source missing a mandatory segment:** restore backup or repair source first.
- **Source checksum failure:** halt and handle corruption.
- **Incomplete journal tail:** handle per commit/framing protocol under recovery lock; drop the tail only when proven uncommitted.
- **Unsupported source schema:** use a tested migration/upcaster or reject.
- **Manifest fails to establish a committed view:** fail closed; never pick files by name or timestamp.

Because indexes are derived data, they can usually be rebuilt, yet only when the source of truth is complete and trustworthy. Rebuilding is not a cure for source corruption.

## 15. Testing Rebuilds

A test suite should cover:

| Scenario | Verification Criterion |
|---|---|
| Valid source manifest and checksums | Rebuilder accepts the exact source view. |
| Manifest references missing file | Rebuild halts; never scans arbitrary files instead. |
| Source path has `..` or forbidden symlink | Rejects paths outside root. |
| Source file checksum mismatch | Does not publish index. |
| Record length exceeds bound | Parser rejects before oversized allocation. |
| EOF mid-snapshot record | Source corruption; does not publish index. |
| EOF at journal tail | Recovery applies tail policy; uncommitted records are not indexed. |
| Duplicate keys and updates | Final entry obeys sequence/business rules. |
| Tombstone/delete | Current-state index does not return deleted records. |
| Multi-byte UTF-8 | Byte-offset lookups read exact records. |
| Compaction shifts segment/offset | New index references exact source generation. |
| Build exceeds expected RAM | Builder spills/applies backpressure or stops cleanly. |
| Crash prior to manifest commit | Readers continue using old index. |
| Two concurrent builders | Only an index matching the source view commits to manifest. |
| Source mutates mid-build | Compare-and-publish rejects stale index. |
| Cleanup while old reader runs | Referenced generation is not deleted. |

Include property-based tests: generate valid event streams, construct reference state via reducer, produce snapshots/segments, rebuild the index, and compare every lookup against a full scan. Exercise inserts, updates, deletes, tombstones, compaction, and restores to check generations/fingerprints.

Place fault injection at: manifest verification, mid-scan, post-temp write, post-force, post-validation, post-index publish, pre/post-manifest commit, and during cleanup. After every restart, confirm readers select only the generation referenced by the committed manifest.

## 16. Monitoring and Operating Rebuilds

Diagnostic logs/metrics can record:

- Source generation, manifest fingerprint, and watermark.
- List of verified segments (using log-safe IDs or names).
- Records scanned, records skipped per commit policy, and tombstones applied.
- Entries generated, duplicate keys, bytes read, and temporary storage used.
- Durations of checksums, scanning, sorting/merging, validation, and publication.
- Generated index generation and committed manifest generation.
- Rebuild reason: missing, stale, wrong source, corrupt, or incompatible.
- Remaining orphans/temps and cleanup outcome.

Never log full payloads or sensitive keys. For correlation, use internal IDs or truncated fingerprints. Metrics must separate build time from validation time to distinguish slow source scans from bottlenecked index builders.

## 17. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Scanning every file in directory | Mixes backups, temps, and uncommitted generations. | Obtain source list from verified manifest. |
| Checking only index checksums | New index may still be built from wrong source. | Verify manifest and source before building. |
| Scanning a changing source | Index mixes multiple generations/watermarks. | Pin immutable view or hold appropriate lock. |
| Using character counts as byte offsets | Lookups fail on multi-byte UTF-8. | Capture offsets from byte channel/parser. |
| Ignoring tombstones | Deleted records reappear in the index. | Replay all deletes/updates in sequence order. |
| Indexing pre-commit transactions | Lookups expose uncommitted transactions. | Index only committed transactions. |
| Loading full source into RAM | Exhausts heap as data grows. | Stream, batch, external sort, and apply backpressure. |
| Overwriting active index | Readers see half-written indexes. | Immutable generations and manifest commits. |
| Publishing index before validation | Corrupt file becomes current. | Reopen and validate independently prior to manifest commit. |
| Deleting old generations right after publish | Active readers on old generations fail. | Reference/lease/retention coordination. |
| Rebuilding index on corrupt source | Produces structurally valid index over bad data. | Recover source first. |

## 18. Checklist for Rebuilding Indexes from Verified Sources

- [ ] Manifest/commit metadata is verified and establishes a single source view.
- [ ] Only snapshots/segments referenced by the manifest are scanned.
- [ ] Paths stay inside storage root and obey symlink policy.
- [ ] File sizes, format versions, checksums, and sequence ranges are verified.
- [ ] Source generation/fingerprint and committed watermark are pinned.
- [ ] Journal tails and transaction boundaries follow the commit protocol.
- [ ] Updates, duplicate keys, renames, and tombstones apply in exact order.
- [ ] Key normalization and schema version are pinned.
- [ ] Byte offsets come from the byte stream and bind to source generation.
- [ ] Scanners bound record length, entry count, buffers, and file handles.
- [ ] Builders use bounded-memory or external sort strategies when needed.
- [ ] New temp/generation indexes are forced and independently validated.
- [ ] Manifest references the new index only after publish/commit succeeds.
- [ ] Compare-and-publish confirms source did not change mid-build.
- [ ] Readers maintain consistent source/index views during lookups.
- [ ] Old generations are cleaned up only when no readers or rebuilders reference them.
- [ ] Crash recovery ignores uncommitted temps/orphans.
- [ ] Corruption, tails, duplicates, tombstones, compaction, concurrency, and fault injection are tested.

## Conclusion

Rebuilding an index must start from a verifiable source view. The manifest specifies snapshots, segments, generations, and watermarks; each file must be verified for path, length, format, checksum, and sequence prior to scanning. Rebuilders apply only committed records, handle duplicates/updates/tombstones per business rules, and capture byte offsets from the byte stream.

For large sources, use streaming, batching, or external sorting to bound memory. Write the index to a new generation, force it, reopen to perform structural validation and semantic cross-checks, and then update the manifest through a commit protocol. Keep the source view stable throughout the build and retain old generations until readers finish. If the source cannot be verified, halt and recover the source first; an index built from bad data only makes lookup bugs harder to detect.
