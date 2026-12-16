# Reconciling Record Counts and Control Digests

A file-based data store may still open after an incident yet have lost, duplicated, or altered some records. Checking whether every file exists and whether each frame's checksum is valid is not enough to confirm that the entire dataset is consistent. The system also needs to reconcile record counts and a control digest computed over the dataset according to deterministic rules.

Count and control-digest reconciliation answers two different questions: **are there the exact right number of records**, and **does the content of the record set match the expected state**. The two checks complement each other. Counts detect missing or extra records; an overall digest detects content changes, substitutions, or wrong ordering that counts miss.

This lesson falls within **DATA_PERSISTENCE_FILE_PERSISTENCE**: designing durable file storage in Java with `Path`, `Files`, record formats, and directory organization. For a file store, you need to define counting units, canonical encoding, expected summary sources, checksum/digest computation, consistent snapshots, and reconciliation mismatch procedures. The goal is to detect discrepancies with reproducible evidence rather than altering data based solely on a summary number.

The examples use APIs available in Java 11 or later; `record` syntax requires Java 16 and `HexFormat` requires Java 17. On Java 11, replace `record` with an immutable class and use a byte-to-hex helper.

## 1. Why Reconcile Both Counts and Control Digests?

Suppose a snapshot contains 10,000 customer records. After a crash or copy error, some records might be dropped or duplicated.

- If you only count, two records with modified content while keeping the count at 10,000 will go undetected.
- If you only check individual frames, all remaining frames may be valid while one frame was completely lost.
- If you only check file sizes, two different record sets can have the exact same total byte count.
- If you only compare timestamps, clock skew or copy operations can mislead results.

Combining counts and digests creates a stronger control:

| Outcome | Possible Indication | Investigation Needed |
|---|---|---|
| Count matches, digest matches | Dataset appears to match expectation | Verify snapshot consistency and independent expected source |
| Count differs, digest differs | Missing, extra, or altered records | Identify affected partitions and sequences |
| Count matches, digest differs | Altered content, substituted records, or changed order | Compare by partition/record ID |
| Count differs, digest matches | Digest computation may omit count or have an implementation bug | Check canonicalization and hash scope |
| Digest cannot be computed | I/O error, parser failure, or unsupported version | Mark `UNKNOWN`; do not treat as a match |

Counts and digests are meaningful only when computed over the same data scope, the same generation, and the same normalization rules.

## 2. Define Exactly What Is Being Counted

Before writing code, define what "one record" means. A file store may have multiple units:

- **Physical frame:** a byte frame in the log.
- **Logical record:** a business entity represented by one or more frames.
- **Active record:** a record currently effective after applying tombstones or updates.
- **Committed record:** a record belonging to a committed transaction.
- **Unique key:** count of unique entity keys.
- **Event:** an event in an append-only log; multiple events may update the same logical record.

Do not mix these numbers. For example, a log may have 50,000 events that yield only 8,000 active logical records. If the manifest records logical count while the scanner counts physical frames, results will mismatch even when the data is completely valid.

A summary should state count types explicitly:

~~~text
snapshotGeneration: 84
physicalFrameCount: 52000
committedEventCount: 50000
activeRecordCount: 8000
tombstoneCount: 1200
uniqueKeyCount: 8000
~~~

Relationships among counts can also serve as business invariants. For example, if every logical record is either active or a tombstone, the sum of active records and tombstones must equal the logical key count under the chosen rule. Do not apply that formula if the format permits multiple versions or multiple tombstones for the same key.

### 2.1. Define Data Scope

Each reconciliation needs a scope:

- Which store or tenant.
- Which partition, shard, or segment.
- Which generation/snapshot.
- Which sequence range.
- Which record types are counted.
- Whether tombstones, aborted records, or uncommitted records are included.
- Whether records are filtered by business status.

For example, "count = 500" lacks context. "500 committed events in partition P3, generation 84, sequences 1001 to 1500" is a verifiable statement.

## 3. Where Do Expected Figures Come From?

Reconciliation is valuable only if expected figures are stored or generated independently from the data being verified.

Expected sources can include:

- Committed snapshot manifest.
- Journal/transaction log with sequences and commit state.
- Checkpoints created after prior verification.
- Independent backups or replicas.
- Authoritative source systems, if data was synchronized from another system.

Do not compute expected count by scanning the exact same files and assigning it to both sides. Then the comparison will always match because the same error exists in both expected and observed figures.

A manifest might store:

~~~text
snapshotGeneration: 84
partition: customers-03
recordType: CUSTOMER
expectedCount: 12500
canonicalDigestAlgorithm: SHA-256
canonicalDigest: 6f...
firstSequence: 400001
lastSequence: 412500
~~~

The manifest must be committed and protected according to the storage protocol. If a manifest was partially written or uncommitted, it cannot serve as a trustworthy expected source.

## 4. Distinguishing Checksums, Hashes, and MACs

Verification mechanisms serve different goals:

| Mechanism | Example | Suited For | Does Not Guarantee |
|---|---|---|---|
| Error-detecting checksum | CRC32C | Detecting bit flips or accidental frame corruption | Does not resist intentional tampering |
| Cryptographic hash | SHA-256 | Content fingerprinting, comparing artifacts and snapshots | Does not authenticate who created the data |
| MAC | HMAC-SHA-256 | Detecting changes when a secret key is protected | Does not authenticate if the key is leaked |
| Digital signature | Ed25519, ECDSA | Verifying data signed by a private-key holder | Requires key management and trust policies |

In a file store, CRC32C can protect individual frames against routine read/write errors, while SHA-256 computes digests of record sets or artifacts. If you need to detect an actor capable of altering both content and checksums, use HMAC or digital signatures with keys kept outside the data directory.

Never call CRC32C authentication proof. Anyone can alter a payload and recompute a new CRC32C.

## 5. Why Canonicalize Data Before Hashing?

Two Java objects with identical business meaning can still serialize to different bytes:

- Field order in JSON varies.
- Whitespace or string escaping differs.
- Locale changes decimal formatting or dates.
- Maps iterate in non-deterministic order.
- Charsets differ.
- `null` values vs. omitted fields are represented differently.
- Non-business timestamps or metadata change.

Hashing display strings or `toString()` output directly can cause digests to differ even when logical records are identical.

**Canonical encoding** defines a single deterministic conversion from a record to a byte sequence. Rules must be fixed:

1. Charset, usually UTF-8.
2. Byte order, e.g. big-endian.
3. Field order.
4. Representation of `null`, empty, and default values.
5. Representation of integers, decimals, and timestamps.
6. Length encoding for strings/byte arrays.
7. Which fields are included in the digest and which are excluded.
8. Version of the canonical format.

Do not hash data that was parsed and re-serialized using a library whose default settings can vary across versions.

### 5.1. Length-Prefix Encoding to Avoid Ambiguity

Avoid naive string concatenation:

~~~text
record 1: "AB" + "C"
record 2: "A" + "BC"
~~~

Both concatenations produce bytes equivalent to `ABC` without field boundaries. Prefix each field with its length or use a format with explicit framing:

~~~text
[length key][key bytes][length value][value bytes]
~~~

If fields have types, include a type tag or version so two distinct types cannot produce the same byte representation.

## 6. Overall Digests Require Deterministic Ordering

The SHA-256 of a byte stream depends on byte order. If a scanner traverses files in an unstable order, the same set of records can produce different digests on different runs.

Choose a canonical ordering, such as:

- Ascending sequence in an append-only log.
- Record ID sorted by UTF-8 byte order.
- Composite keys ordered by defined components.
- Partition order followed by sequence within each partition.

Never rely on the iteration order returned by `Files.list` or `Files.walkFileTree`. Filesystems do not guarantee stable enumeration order.

For datasets too large to sort in heap, physically store data in a stable order or use external sort. Never load the entire store into memory solely to compute a digest.

## 7. Computing Count and SHA-256 Over Canonical Records

The example below illustrates an accumulator for a list of records already sorted by canonical key. Each record is encoded in fixed field order and fed into `MessageDigest`.

~~~java
import java.io.DataOutputStream;
import java.io.IOException;
import java.io.OutputStream;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.nio.charset.StandardCharsets;
import java.util.HexFormat;
import java.util.List;

record CustomerRecord(String id, long version, String name) {}

record DataSummary(long count, String sha256) {}

static DataSummary summarize(List<CustomerRecord> records)
        throws IOException {
    final MessageDigest digest;
    try {
        digest = MessageDigest.getInstance("SHA-256");
    } catch (NoSuchAlgorithmException ex) {
        throw new IllegalStateException("SHA-256 is unavailable", ex);
    }

    try (DataOutputStream out = new DataOutputStream(
            new java.security.DigestOutputStream(
                OutputStream.nullOutputStream(), digest))) {

        out.writeInt(0x43555354); // Domain tag for CUSTOMER
        out.writeInt(2);          // Canonical format version
        long count = 0;

        for (CustomerRecord record : records) {
            byte[] id = record.id().getBytes(StandardCharsets.UTF_8);
            byte[] name = record.name().getBytes(StandardCharsets.UTF_8);

            out.writeInt(id.length);
            out.write(id);
            out.writeLong(record.version());
            out.writeInt(name.length);
            out.write(name);

            count++;
        }

        out.writeLong(count);
        out.flush();
        return new DataSummary(
            count,
            HexFormat.of().formatHex(digest.digest())
        );
    }
}
~~~

This example uses `record` (Java 16+) and `HexFormat` (Java 17+). If the project targets Java 11, replace `record` with an immutable class and use a byte-to-hex helper; canonical encoding remains identical.

The example assumes the list is already stably sorted and `id`/`name` are non-null. In production implementations, encode `null` with an explicit marker or reject records missing required fields. Also check for duplicate IDs if identifiers must be unique.

### 7.1. Why Use `DataOutputStream`?

`DataOutputStream` writes integers in big-endian order and makes explicit length-prefixed encoding straightforward. It does not automatically make arbitrary objects canonical; the application must still specify fields, ordering, and null semantics precisely.

If the schema changes, bump the canonical format version and store that version in the manifest. Never silently change hashing rules between application versions.

## 8. CRC32C per Frame and SHA-256 for Whole Snapshots

The two checking levels serve distinct purposes:

- Per-frame CRC32C pinpoints which specific record/frame is corrupted.
- Aggregate SHA-256 compares the entire record set against the expected summary.

CRC32C example for a payload:

~~~java
import java.util.zip.CRC32C;

static long crc32c(byte[] bytes) {
    CRC32C crc = new CRC32C();
    crc.update(bytes, 0, bytes.length);
    return crc.getValue();
}
~~~

`CRC32C` returns a 32-bit value represented as a `long`. When storing into a frame, specify byte order and checksum field width explicitly. For a frame checksum, pass the helper all protected bytes (header and payload per format), excluding the stored checksum field itself.

If the overall digest mismatches, individual frame CRC32Cs can still all be valid. That usually points to missing/extra records, changed order, or a record set differing from the manifest. Conversely, if one frame's CRC fails, the overall digest usually differs too, yet the scanner should report the specific faulty frame first.

## 9. Reconciling Expected and Observed Summaries

Expected and observed summaries must share the same schema:

~~~text
Expected:
  generation = 84
  partition = customers-03
  recordType = CUSTOMER
  count = 12500
  digestAlgorithm = SHA-256
  canonicalVersion = 2
  digest = 6f...

Observed:
  generation = 84
  partition = customers-03
  recordType = CUSTOMER
  count = 12498
  digestAlgorithm = SHA-256
  canonicalVersion = 2
  digest = 91...
~~~

When comparing, check metadata first:

1. Are the generations identical?
2. Are the partition and record type identical?
3. Are canonical versions compatible?
4. Are digest algorithms identical?
5. Are sequence ranges identical?
6. Only then compare count and digest.

Never compare digests produced under two different canonical versions and conclude the data was modified. The result must be `INCOMPARABLE_FORMAT` until a standard conversion exists.

### 9.1. Classifying Discrepancies

| Count | Digest | Suggested Classification | Investigation |
|---|---|---|---|
| Match | Match | `MATCH` | Also verify commit metadata |
| Differ | Differ | `COUNT_AND_DIGEST_MISMATCH` | Missing/extra records or modified set |
| Match | Differ | `CONTENT_OR_ORDER_MISMATCH` | Content, ordering, or canonicalization |
| Differ | Match | `SUMMARY_SCOPE_OR_IMPLEMENTATION_ERROR` | Digest may not cover records/count |
| Uncomputable | Any | `SCAN_INCOMPLETE` | I/O, parser, or unsupported version |
| Generation mismatch | Any | `SNAPSHOT_MISMATCH` | Re-capture against the same snapshot |

Count and digest must be compared over the exact same snapshot. Do not take expected count from generation 84 and observed digest from generation 85.

## 10. Reconciling by Partition or Segment

A store-wide digest tells you a discrepancy exists, not where it is. You can split data into partitions, segments, or buckets and store summaries for each unit.

Example:

| Partition | Expected Count | Observed Count | Expected Digest | Observed Digest |
|---|---:|---:|---|---|
| P0 | 10,000 | 10,000 | a1... | a1... |
| P1 | 10,000 | 9,998 | b2... | c3... |
| P2 | 8,500 | 8,500 | d4... | d4... |

The results show P1 needs investigation. The scanner can further subdivide P1 into smaller segments to isolate the divergent region.

Partition keys must be stable with deterministic distribution rules. If hashing keys to choose partitions, fix the hash algorithm, seed, and partition count in metadata. Changing the partition count moves records across buckets and prevents direct comparison against older summaries.

## 11. Merkle Trees for Pinpointing Differences

For large stores, a Merkle tree can be built from partition or segment digests:

~~~text
                 Root hash
                /         \
           Hash A          Hash B
           /   \           /   \
         A0     A1       B0     B1
~~~

Each leaf represents a segment summary. Parent nodes are computed from their two child digests using an encoding with an explicit domain tag and length.

When roots differ, compare child nodes to locate the divergent branch without transferring all records to one place just to find differing partitions.

Merkle rules must be fixed:

- How leaf hashes are computed.
- Domain separation between leaf and internal nodes.
- Left/right node ordering.
- Handling odd numbers of leaves.
- Representation of an empty tree.
- Algorithm version and partition layout.

Example: `leafHash = SHA-256(byte 0x00 || canonicalPartitionSummary)`; `internalHash = SHA-256(byte 0x01 || leftHash || rightHash)`. Different domain tags prevent leaf bytes from being confused with internal node bytes.

Merkle trees help localize discrepancies, yet do not by themselves prove source data is authentic. The expected root hash must still come from a manifest or trusted independent source.

## 12. Counts by Record Type and State

A single total count can hide classification errors. For instance, total count remains 1,000 while 20 `CUSTOMER` records were replaced by 20 `ORDER` records.

Summaries can break down counts by dimensions:

- Record type.
- Partition.
- Active/deleted/tombstone status.
- Tenant or namespace.
- Generation.
- Sequence range.

Example:

~~~text
generation: 84
counts:
  CUSTOMER:
    active: 12000
    tombstone: 300
  ORDER:
    active: 54000
    tombstone: 120
  PAYMENT:
    committed: 80000
    rejected: 4
~~~

These totals need clearly defined relationships. For example, `active + tombstone` equals total logical keys only if each key has exactly one latest state in the snapshot. In an event log, event count does not equal final-state count.

## 13. Incremental Counts and Checksums

For append-only logs, counts and digests can be updated as records are appended, reducing the cost of scanning the entire store every time.

However, incremental summaries are trustworthy only if summary updates and record commits are coordinated. If a record is written before the summary updates, or the summary updates before the record commits, the two can diverge after a crash.

Options include:

1. Summary updates are written inside the same journal transaction as the record.
2. Summaries are derived data and can be rebuilt from the committed log.
3. Checkpoints record the last covered sequence; on restart, replay records after the checkpoint.
4. Each immutable segment has its own summary; the manifest commits segments and summaries for the same generation.

When summaries are derived data, the committed records are the source of truth. Upon mismatch, rebuild the summary from the log rather than altering records to force counts to match.

Never update a separate counter file via read-modify-write without locking and journaling. Two writers can overwrite each other's increments; crashing between the two files leaves counts out of sync with records.

## 14. Consistent Snapshots During Scanning

A reconciliation run is meaningful only if expected and observed values represent the same logical state.

If a writer keeps appending while a scanner counts:

- Count may be captured before an append.
- Digest may be computed after that append.
- Some partitions may belong to a new generation while others belong to an old one.

Results can report false mismatches.

Ways to obtain a consistent snapshot:

- Pause writers while latching a high-water mark.
- Acquire read/write locks per protocol.
- Use manifests pointing to generation-scoped immutable artifacts.
- Capture the last committed sequence and scan only up to that sequence.
- Use filesystem snapshots if supported and tested in the environment.

Across multiple processes, in-JVM locks do not suffice. Use `FileLock` or inter-process coordination on a stable sidecar file. With immutable artifacts, readers can scan an older generation while the writer prepares the next generation.

## 15. Computing Digests via Streaming Instead of Loading Whole Files

Never use `Files.readAllBytes` for large files. Compute digests in blocks:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;
import java.util.HexFormat;

static String sha256File(Path path) throws IOException {
    final MessageDigest digest;
    try {
        digest = MessageDigest.getInstance("SHA-256");
    } catch (NoSuchAlgorithmException ex) {
        throw new IllegalStateException("SHA-256 is unavailable", ex);
    }

    byte[] buffer = new byte[64 * 1024];

    try (InputStream in = Files.newInputStream(path)) {
        int count;
        while ((count = in.read(buffer)) != -1) {
            digest.update(buffer, 0, count);
        }
    }

    return HexFormat.of().formatHex(digest.digest());
}
~~~

This example uses `HexFormat` (Java 17+). On Java 11, use a helper converting each byte to two hex characters or an approved library.

Hashing raw file bytes differs from hashing canonical records. Both serve distinct purposes:

- Raw file-byte hashing detects any physical change in the file, including padding or embedded metadata.
- Canonical record hashing compares logical content per schema regardless of physical packing if the format permits variation.

The manifest must state clearly whether a digest represents raw file bytes or a logical record stream.

## 16. Avoid Weak Aggregation Schemes

Simple aggregation shortcuts can produce false matches or miss modifications:

- Summing IDs or checksums: swaps or offsetting changes preserve the sum.
- XORing record checksums: two identical records cancel each other out.
- Summing only file sizes: many different payloads share the same byte size.
- Hashing records in filesystem listing order: non-deterministic ordering.
- Hashing concatenated strings without length prefixes: ambiguous field boundaries.
- Hashing payloads while omitting ID/type/version: records can be reassigned identities while keeping the same digest.
- Using CRC32C as tamper-proof authentication: checksums can be recomputed.

Use SHA-256 or a policy-approved cryptographic algorithm for aggregate digests. Use CRC32C at the frame layer when the goal is fast accidental-error detection.

## 17. Checking Uniqueness and Duplicate Records

Counts can match while keys are no longer unique. For instance, one record was duplicated and another record was lost; the total count stays unchanged.

If the schema requires unique IDs, the scanner should check:

- Physical record count.
- Unique key count.
- Duplicate key count.
- Missing or empty key count.
- Handling rules for older versions and tombstones.
- Consistency between index and source data.

For large datasets, keeping all IDs in heap is unnecessary. Use key sorting, hash partitioning, external sorting, or bounded verification structures. If using a Bloom filter, a "possibly seen" result is purely probabilistic; an exact check is required before rejecting a record.

Never automatically delete duplicates based on file read order. Choose versions according to sequence or transaction commit rules and record the decision.

## 18. When Counts Match Yet Digests Differ

This is a critical scenario. It usually means the number of records is identical, yet content or ordering differs.

How to investigate:

1. Confirm expected and observed summaries use the same generation.
2. Confirm the same canonical version and digest algorithm.
3. Compare counts and digests per partition.
4. Subdivide the divergent partition into smaller segments.
5. Compare records by stable ID and version.
6. Check for duplicate IDs, missing IDs, and unexpected IDs.
7. Inspect altered fields and canonicalization logic.
8. Check the journal to identify which transaction introduced the change.

Do not overwrite an entire partition just because the root digest differs. Narrow down the smallest divergent scope and preserve evidence before repairing.

## 19. When Counts Differ Yet Digests Match

If the digest is computed over all records with length prefixes and a strong algorithm, differing counts alongside matching digests signal an issue in summary implementation.

Possible causes:

- Count and digest used different record filters.
- The digest omitted record boundaries or record count.
- Digest was computed on an old file while count was computed on a new file.
- A code path forgot to increment count.
- Summary manifest was partially written or mixed generations.
- A digest was stored or copied to the wrong entry.

To reduce bugs, store count in independently checked metadata and consider including count in the canonical summary root. However, never use count as a substitute for the digest.

## 20. Safe Reconciliation Workflow

A reconciliation workflow can proceed as follows:

1. Acquire lock or pin snapshot generation.
2. Read expected manifest and verify the manifest is committed.
3. Explicitly scope partition, record type, and sequence range.
4. Scan artifacts belonging to the snapshot.
5. Parse and verify every frame.
6. Skip uncommitted records per protocol, while recording their count separately.
7. Verify duplicate keys and business invariants.
8. Compute observed count strictly per definition.
9. Compute digest over a canonical record stream in stable order.
10. Compare metadata, count, and digest against expected summary.
11. If matched, record `MATCH` with scan ID/generation.
12. On mismatch, generate a mismatch report while preserving source data untouched.
13. Repair only when an authoritative trusted source and approved procedure exist.
14. After repair, re-scan and compute new summaries.
15. Write an audit trail with before/after results and transaction IDs.

Never update the expected summary just to "make it match" observed data before confirming observed data is valid. Doing so can legitimize corruption.

## 21. Example: Reconciling Two Summaries

~~~java
import java.security.MessageDigest;

record Summary(
    long generation,
    String partition,
    String recordType,
    long count,
    long firstSequence,
    long lastSequence,
    String canonicalVersion,
    String digestAlgorithm,
    byte[] digest
) {}

enum ReconciliationStatus {
    MATCH,
    COUNT_MISMATCH,
    DIGEST_MISMATCH,
    COUNT_AND_DIGEST_MISMATCH,
    SNAPSHOT_MISMATCH,
    INCOMPARABLE_FORMAT
}

static ReconciliationStatus compare(
        Summary expected, Summary observed) {

    if (expected.generation() != observed.generation()
            || !expected.partition().equals(observed.partition())
            || !expected.recordType().equals(observed.recordType())
            || expected.firstSequence() != observed.firstSequence()
            || expected.lastSequence() != observed.lastSequence()) {
        return ReconciliationStatus.SNAPSHOT_MISMATCH;
    }

    if (!expected.canonicalVersion().equals(observed.canonicalVersion())
            || !expected.digestAlgorithm().equals(observed.digestAlgorithm())) {
        return ReconciliationStatus.INCOMPARABLE_FORMAT;
    }

    boolean countMatches = expected.count() == observed.count();
    boolean digestMatches = MessageDigest.isEqual(
        expected.digest(), observed.digest()
    );

    if (!countMatches && !digestMatches) {
        return ReconciliationStatus.COUNT_AND_DIGEST_MISMATCH;
    }
    if (!countMatches) return ReconciliationStatus.COUNT_MISMATCH;
    if (!digestMatches) return ReconciliationStatus.DIGEST_MISMATCH;

    return ReconciliationStatus.MATCH;
}
~~~

This example uses `record` (Java 16+). In Java 11, replace with an immutable class. Comparing byte arrays with `MessageDigest.isEqual` avoids reference-equality bugs; for non-secret digests, constant-time comparison is not strictly required yet remains good practice.

In production implementations, return a richer mismatch object instead of stopping at the first mismatch condition. For example, both count and digest can differ; the report should record both to aid investigation.

Because `Summary` holds a byte array, storage classes holding summaries in an application should copy the array on construction and on access so callers cannot mutate the digest after reconciliation.

## 22. Handling Mismatches and Deciding on Repair

A mismatch can arise from many causes:

- Lost records due to tail truncation.
- Duplicate records due to non-idempotent retries.
- An altered or corrupted frame.
- An incompletely copied partition.
- Expected manifest belonging to a different generation.
- Corrupted index or count cache.
- Canonicalization differences across versions.
- Writer not paused during scan.
- Journal and artifacts not synchronized under the same commit protocol.

Repair depends on the source of truth:

| Faulty Component | Authoritative Source for Rebuild | Action |
|---|---|---|
| Derived index | Committed log/snapshot | Rebuild index |
| Count cache | Scan of committed records | Recompute count |
| Partition digest cache | Canonical records | Recompute digest |
| Missing artifact of committed snapshot | Verified backup/replica | Restore per transaction/generation |
| Duplicate record | Journal, sequence, idempotency key | Select record per commit rules |
| Canonical version mismatch | Defined schema migration | Recompute digest with matching version |

Never alter source files solely to make counts and digests match. When no trustworthy source exists to determine the valid copy, keep the store in `NEEDS_REVIEW` or `RECOVERY_REQUIRED` state.

## 23. Persisting Summaries Durably

Summaries may be stored inside the manifest or in a separate file. They should include:

- Format version.
- Snapshot generation.
- Partition and record type.
- Count per explicit definition.
- Canonical version.
- Digest algorithm and digest bytes.
- Sequence range or high-water mark.
- Transaction ID/commit sequence.
- Checksum of the summary record itself.

If written as part of a snapshot transaction, the summary must be forced and committed with the same generation. If the summary is a derived cache, mark clearly that it is rebuildable and must not serve as a source of truth.

Use atomic replacement for summary files when updating a single file: write to a temporary file, force, verify, and move if supported by the filesystem. When updating multiple partition summaries, use a manifest generation to publish the summary set consistently.

## 24. Testing Reconciliation

Tests should verify both computation accuracy and discrepancy detection workflows.

| Scenario | How to Reproduce | Expected Outcome |
|---|---|---|
| Valid record set | Build snapshot and expected summary | Count/digest match |
| Missing one record | Drop one committed frame in test copy | Both count and digest mismatch |
| Extra duplicate record | Append same ID twice | Count may increase; duplicate check detects it |
| Modified payload, same count | Edit content and update frame CRC | Count matches, overall digest mismatches |
| Reordered records | Sort stream differently | Digest mismatches if order is part of canonical format |
| Different generations | Expected g84, observed g85 | `SNAPSHOT_MISMATCH` |
| Different canonical versions | Expected v1, observed v2 | `INCOMPARABLE_FORMAT` |
| Bad frame CRC | Flip byte without updating CRC | Frame rejected |
| Intentional tampering | Modify payload and recompute CRC32C | Frame CRC passes, expected SHA-256 differs |
| Null/empty encoding | Use records with `null` and empty fields | Canonical encoding distinguishes them clearly |
| Duplicate keys | Create two records with same ID | Unique count and duplicate check detect it |
| Active writer | Append while scanning | Snapshot/lock prevents it or scan reports inconsistency |
| Stale summary cache | Use checkpoint from lower generation | Sequence/high-water mismatch detected |
| Repair then re-scan | Rebuild index/count/digest | New summary matches verified source |

Use synthetic data and test directories. Never mutate a production store directly to test checksums or counts.

## 25. Operational Monitoring

Useful metrics:

- Expected count and observed count per generation/partition.
- Expected digest version and observed digest version.
- `MATCH` and `MISMATCH` partition counts.
- Duplicate key count.
- Failed frame CRC count.
- Missing or unreadable artifact count.
- Scan duration and digest computation duration.
- Total bytes read.
- Mismatches caused by inconsistent generations.
- Summary/index rebuild counts.
- Unresolved mismatch count.

Logs should include scan ID, generation, partition, and mismatch code. Never write payloads or secrets to logs.

If reconciliation runs periodically, select a cadence aligned with store size and I/O cost. Segment summaries can be checked frequently, with full scans scheduled periodically or after incidents. Incremental summaries never fully replace periodic independent verification.

## 26. Checklist Before Declaring Data Usable

- Clearly define logical record, frame, event, active record, and tombstone.
- Lock down scope: partition, generation, sequence, and record type.
- Obtain expected summaries from committed manifests/journals or independent sources.
- Use versioned canonical encoding with fixed charset, byte order, and length prefixes.
- Choose deterministic record ordering before hashing.
- Use CRC32C for frames and SHA-256 or suitable mechanisms for summaries.
- Never use weak checksums as tamper-resistance authentication.
- Compute counts and digests over the same consistent snapshot.
- Check duplicate keys and business invariants.
- Compare generation and canonical version before comparing digests.
- Classify mismatches in detail rather than collapsing to a single boolean.
- Preserve source data on mismatch; repair only from trusted sources.
- Rebuild derived summaries rather than altering source data to force a match.
- Re-scan after repair and retain audit trails.
- Test missing records, duplicates, payload edits, version mismatches, and concurrent writers.

## 27. Core Principles to Keep in Code

- Counts must have explicit definitions and scopes.
- Physical, logical, committed, active, and unique counts must never be interchanged.
- Expected summaries must originate from a control source independent of the scanned data.
- Per-frame checksums and whole-snapshot digests serve different purposes.
- Canonical encoding must remain stable across runs and compatible versions.
- Overall digests must cover record boundaries, IDs, types, versions, and required payloads.
- Record order during hashing must be deterministic.
- Never rely on arithmetic sums or XOR checksums as sole proof.
- Compare summaries only across matching generation, partition, range, and canonical version.
- Snapshots must be stabilized via locks, immutable manifests, or high-water marks.
- Duplicate keys must be checked separately from record counts.
- Mismatches require reports and evidence, never guesswork auto-fixes.
- Derived summaries can be rebuilt from committed sources.
- Always recompute counts and digests after repair to verify results.
- Record scan IDs, generations, and reconciliation results for auditing.

Reconciling record counts and control digests provides a dataset-level integrity layer. Counts catch quantity discrepancies; canonical digests catch content or ordering changes; partition summaries and Merkle trees pinpoint divergent regions. When expected summaries come from independent sources, scans read consistent snapshots, and every mismatch is classified before repair, the system can determine which portion of data is genuinely trustworthy after an incident.
