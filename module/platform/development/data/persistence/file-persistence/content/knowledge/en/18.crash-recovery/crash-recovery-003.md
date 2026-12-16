# Scanning and Identifying Usable Valid Data

After an application encounters a failure, the storage directory can contain many kinds of data: committed files, partially written temp files, old copies, a log/journal truncated at the tail, artifacts from incomplete transactions, or corrupted files. Startup recovery must scan and classify these artifacts before allowing the application to resume serving requests.

Recovery scanning is more than listing filenames. A file may exist yet violate format rules; a record may have a valid checksum yet remain uncommitted; a snapshot may have all files present yet belong to mixed generations. The application must inspect across multiple layers and select only data backed by sufficiently strong proof under the storage protocol.

This lesson falls under **DATA_PERSISTENCE_FILE_PERSISTENCE**: designing durable file-based storage in Java using Path, Files, record formats, and directory organization. In crash recovery, scanning must combine safe discovery, resource bounds, format parsing, integrity verification, cross-file relationship checks, and commit-state verification. Scan results must be explainable, repeatable, and testable.

Examples use Java 11 or higher; examples declaring `record` types require Java 16 or higher. For Java 11, replace `record` with an immutable class with corresponding constructor and accessors.

## 1. Goals of a Recovery Scan

A scan must answer:

1. Which files belong to the data store and are permitted to be inspected?
2. Which files are structurally valid and readable in full?
3. Which records pass checksum, version, and formatting checks?
4. Which records or artifacts are committed according to the journal/manifest?
5. Which generation forms a consistent snapshot?
6. Which portion of data is usable, and which portion can only be quarantined or requires restoring from backup?
7. Did any access errors or resource limits leave the scan incomplete?

Do not collapse everything into a single boolean like `isValid`. A good scan report should indicate which files were accepted, which were rejected, why they were rejected, and the last valid data boundary.

The initial scan should be **read-only**. Only after obtaining a report and an exclusive lock should recovery perform mutations such as truncating tails, rebuilding indexes, publishing manifests, or quarantining files. Separating scan from repair avoids mutating data while still discovering its state.

## 2. Distinguishing Exists, Valid, and Usable

Three concepts must be kept separate:

- **Exists:** the filesystem has a corresponding directory entry.
- **Structurally and integrity valid:** contents parse cleanly and match version, length, and checksum.
- **Usable:** data is valid, committed, belongs to the selected generation, satisfies business invariants, and has not been superseded by a newer state.

For instance, a file `record-TX42.tmp` may contain a complete frame and a valid checksum. However, if the journal has only `BEGIN` without `PREPARED` or `COMMIT`, that file is not committed data. Similarly, a manifest with a valid checksum that references a missing artifact cannot provide a usable snapshot.

A scan process should produce detailed states:

| State | Meaning | Handling |
|---|---|---|
| DISCOVERED | File found per naming/directory rules | Proceed to inspection |
| STRUCTURALLY_VALID | Header, version, length, and structure parse | Verify integrity |
| INTEGRITY_VALID | Checksum/hash valid | Verify commit and relationships |
| COMMITTED | Valid commit proof exists | Verify generation and business rules |
| USABLE | All application conditions met | Eligible for recovery snapshot |
| INCOMPLETE_TAIL | Trailing bytes truncated or missing | Consider prefix recovery |
| CORRUPT | Invalid structure, checksum, or critical invariant | Quarantine/report error |
| UNCOMMITTED | Valid data not yet committed | Do not expose to readers |
| UNKNOWN | Insufficient evidence or scan error leaving outcome indeterminate | Preserve and investigate |

Do not promote `INTEGRITY_VALID` to `USABLE` without checking commit status. A checksum proves only that bytes match the stored checksum, not that the business logic decided to commit them.

## 3. Multi-Layer Scanning

A pipeline can be divided into layers:

~~~text
Store directory
    |
    v
1. Safe path discovery
    |
    v
2. File type and size-bound checks
    |
    v
3. Header / frame / manifest parsing
    |
    v
4. Checksum and integrity verification
    |
    v
5. Journal / commit / generation reconciliation
    |
    v
6. Business invariant verification
    |
    v
7. Usable dataset selection
    |
    v
Scan report + recovery recommendation
~~~

Each layer can eliminate a candidate with a specific reason. If the discovery layer fails to read a directory, the scan report must record that the result is incomplete. Never declare a store completely valid when part of its directory tree could not be inspected.

## 4. Determining the Root and Permitted Scan Scope

Start with an explicitly configured root directory. Normalize the path and verify it is a genuine directory per application policy.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;

static Path validateStoreRoot(Path configuredRoot) throws IOException {
    Path root = configuredRoot.toAbsolutePath().normalize();

    if (Files.isSymbolicLink(root)) {
        throw new IOException("Root directory must not be a symbolic link");
    }

    if (!Files.isDirectory(root, LinkOption.NOFOLLOW_LINKS)) {
        throw new IOException("Storage directory does not exist or is invalid");
    }

    return root;
}
~~~

Normalizing with `toAbsolutePath().normalize()` removes syntactic `.` and `..` segments. It does not resolve all filesystem aliases, junctions, mount points, or symbolic links. For critical stores, control ownership and write permissions on the root directory.

Never scan an entire drive or arbitrary parent directories. Bounding scope reduces the risk of reading unrelated data outside the store, speeds up startup, and prevents collecting irrelevant files.

## 5. Discovering Files with `Files.walkFileTree`

Java NIO.2 provides `Files.walkFileTree` to traverse directory trees. By default, it does not follow symbolic links unless `FOLLOW_LINKS` is passed. For data stores, generally keep the default behavior and reject any detected symlinks.

~~~java
import java.io.IOException;
import java.nio.file.FileVisitResult;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.SimpleFileVisitor;
import java.nio.file.attribute.BasicFileAttributes;
import java.util.ArrayList;
import java.util.List;

final class CandidateScanner extends SimpleFileVisitor<Path> {
    private final Path root;
    private final List<Path> candidates = new ArrayList<>();
    private final List<String> errors = new ArrayList<>();

    CandidateScanner(Path root) {
        this.root = root;
    }

    @Override
    public FileVisitResult visitFile(
            Path file, BasicFileAttributes attrs) {
        if (attrs.isSymbolicLink() || !attrs.isRegularFile()) {
            return FileVisitResult.CONTINUE;
        }

        Path relative = root.relativize(file);
        if (isExpectedDataPath(relative)) {
            candidates.add(file);
        }
        return FileVisitResult.CONTINUE;
    }

    @Override
    public FileVisitResult visitFileFailed(
            Path file, IOException error) {
        errors.add(file + ": " + error.getClass().getSimpleName());
        return FileVisitResult.CONTINUE;
    }

    List<Path> candidates() {
        return List.copyOf(candidates);
    }

    List<String> errors() {
        return List.copyOf(errors);
    }

    private boolean isExpectedDataPath(Path relative) {
        String name = relative.getFileName().toString();
        return name.endsWith(".dat")
            || name.endsWith(".log")
            || name.endsWith(".manifest");
    }
}
~~~

Usage:

~~~java
CandidateScanner scanner = new CandidateScanner(root);
Files.walkFileTree(root, scanner);

List<Path> files = new ArrayList<>(scanner.candidates());
files.sort(Comparator.comparing(
    path -> root.relativize(path).toString()
));
~~~

This snippet is an illustrative skeleton; the application must import `Comparator` and invoke the scanner after acquiring an appropriate lock or scanning an immutable snapshot.

In a real implementation, pass a `maxDepth` limit to `walkFileTree` and add counters for total files and bytes. If the scan budget is exceeded, stop in a controlled way and mark the report incomplete; never silently ignore unscanned parts of the tree.

Do not accept any file merely because of a `.dat` or `.log` extension. Name filtering is only the initial discovery step. Every candidate must still be verified against schema, magic, version, and contents.

## 6. Avoid Following Symbolic Links and Prevent Path Traversal

Manifest or journal metadata may contain relative paths to artifacts. Never concatenate an unverified string onto root and open the file directly.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;

static Path resolveArtifact(Path root, String relativeName)
        throws IOException {
    Path normalizedRoot = root.toAbsolutePath().normalize();
    Path relative = Path.of(relativeName);

    if (relative.isAbsolute()) {
        throw new IOException("Artifact path must be relative");
    }

    Path target = normalizedRoot.resolve(relative).normalize();
    if (!target.startsWith(normalizedRoot)) {
        throw new IOException("Artifact path escapes store root");
    }

    Path current = normalizedRoot;
    for (Path part : normalizedRoot.relativize(target)) {
        current = current.resolve(part);
        if (Files.isSymbolicLink(current)) {
            throw new IOException("Symbolic links are not allowed in artifact path");
        }
    }

    if (!Files.isRegularFile(target, LinkOption.NOFOLLOW_LINKS)) {
        throw new IOException("Artifact is not a regular file");
    }

    return target;
}
~~~

This check is necessary but does not completely eliminate race conditions if another process has permission to modify directories between checking and opening the file. For untrusted directories, restrict write permissions, lock directories, and use safe relative opening mechanisms such as `SecureDirectoryStream` when supported by the provider.

Do not allow manifests to specify absolute paths, UNC paths, different drives, or paths with components escaping root. Never use a filename taken from payload data directly to delete or overwrite data.

## 7. Bounding Candidate Size and Count

A corrupted file may declare a huge length or cause the scanner to read millions of records. Recovery scanning must enforce resource limits:

- Maximum size per artifact.
- Maximum size for headers and metadata.
- Maximum size for a single record.
- Maximum number of records or artifacts in a batch.
- Maximum directory depth.
- Total number of files scanned.
- Time or I/O budget per scan run.
- Memory limits when computing checksums and parsing payloads.

Check sizes before allocating arrays. For large files, read in blocks and compute streaming digests. Never call `Files.readAllBytes` on a file of unbounded size.

Size read from the filesystem can change after checking if a writer remains active. Therefore, size bounds must be combined with locks, snapshots, or re-checking metadata after reading.

## 8. Verifying Whether Files Changed During Scanning

If a writer continues appending while the scanner reads, the scanner may see size change mid-read. If a file is replaced via rename, the path may point to a different object after the initial check.

One approach is recording attributes before and after inspection:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

record FileStamp(Object fileKey, long size, long modifiedMillis) {}

static FileStamp stamp(Path file) throws IOException {
    BasicFileAttributes attrs = Files.readAttributes(
        file,
        BasicFileAttributes.class,
        LinkOption.NOFOLLOW_LINKS
    );

    return new FileStamp(
        attrs.fileKey(),
        attrs.size(),
        attrs.lastModifiedTime().toMillis()
    );
}

static void requireUnchanged(
        FileStamp before, FileStamp after) throws IOException {
    if (before.size() != after.size()
            || before.modifiedMillis() != after.modifiedMillis()
            || (before.fileKey() != null
                && !before.fileKey().equals(after.fileKey()))) {
        throw new IOException("File changed during scan");
    }
}
~~~

File keys may be unsupported by some providers, and timestamps have varying resolution. Comparing stamps is a change-detection signal, not a locking mechanism. A stronger approach is scanning an immutable snapshot or coordinating locks with all writers.

For an active append-only log, you can capture the ending size at a point synchronized with the writer and scan only up to that offset. Never scan past a finalized high-water mark.

## 9. Bounded Header and Frame Parsing

After selecting candidates, the scanner parses the format against the known schema. A log frame typically has:

~~~text
+---------+---------+----------+----------+----------+
| Magic   | Version | Length   | Sequence | Payload  |
+---------+---------+----------+----------+----------+
| 4 bytes | 2 bytes | 4 bytes  | 8 bytes  | N bytes  |
+---------+---------+----------+----------+----------+
| Checksum                                           |
+----------------------------------------------------+
~~~

The reader must:

1. Check that enough header bytes exist before reading.
2. Verify magic and version.
3. Verify length is non-negative and within bounds.
4. Verify `offset + header + payload + checksum` does not overflow.
5. Verify enough bytes remain in the file.
6. Read the entire payload.
7. Recompute the checksum over the exact defined byte range.
8. Verify sequence and record rules.
9. Advance offset only after the frame is complete.

Never allocate based on `length` before checking bounds. When adding offsets, use overflow checks or comparisons based on `fileSize - offset` to avoid integer overflow.

## 10. Distinguishing a Truncated Tail from Mid-File Corruption

An append-only log may stop while writing its final frame. The scanner must distinguish two cases:

- **Incomplete tail:** EOF occurs mid-header, mid-payload, or mid-checksum of the final frame.
- **Mid-file corruption:** a frame followed by additional frames has invalid magic, version, length, or checksum.

For an incomplete tail, preceding frames may remain valid. Recovery can keep the valid prefix and consider truncating the tail under an exclusive lock.

A valid prefix proves only that frames in the prefix pass structural and integrity checks. It does not guarantee a committed prefix: sequences must be reconciled with the journal or commit metadata before exposing those records to business logic.

For mid-file corruption, never automatically skip the corrupted frame and continue reading subsequent frames as if the sequence remained contiguous. Later records may depend on the lost record. Isolate the log, restore from backup, or apply explicitly designed repair rules.

| Situation | Classification | Decision |
|---|---|---|
| EOF right at frame boundary | CLEAN_END | Use valid frames |
| EOF inside final header | INCOMPLETE_TAIL | Keep prefix, plan repair |
| EOF inside final payload | INCOMPLETE_TAIL | Keep prefix, plan repair |
| EOF before final checksum | INCOMPLETE_TAIL | Keep prefix, plan repair |
| Bad checksum on final frame with enough bytes | CORRUPT_TAIL | Do not assume truncated tail; check policy |
| Bad checksum on middle frame | CORRUPT_MIDDLE | Stop trusting scan and recover from another source |
| Length out of bounds | INVALID_FORMAT | Reject frame; do not allocate payload |
| Duplicate or unexpected sequence jump | SEMANTIC_CORRUPTION | Quarantine or recover per journal |

A bad checksum on the final frame does not by itself prove a crash mid-write. It could also be a storage error or external data modification. Never blindly truncate merely because the bad frame sits at the end of the file.

## 11. Example: Reading an Exact Byte Range

`FileChannel` supports positional reads so the scanner does not mutate a shared channel position. The helper below reads the exact requested byte count or signals EOF:

~~~java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;

static ByteBuffer readExactly(
        FileChannel channel, long position, int length)
        throws IOException {
    if (length < 0) {
        throw new IllegalArgumentException("Invalid length");
    }

    ByteBuffer buffer = ByteBuffer.allocate(length);
    long cursor = position;

    while (buffer.hasRemaining()) {
        int count = channel.read(buffer, cursor);

        if (count < 0) {
            throw new EOFException("Frame truncated");
        }
        if (count == 0) {
            throw new IOException("Read made no progress");
        }

        cursor += count;
    }

    buffer.flip();
    return buffer;
}
~~~

Before calling this helper with payload length, the scanner must validate `length` and ensure it falls within bounds. The function allocates on the heap and suits small bounded regions. For large payloads, use a fixed-size buffer and streaming digest.

Do not share a single `ByteBuffer` across threads without locking. Each scanner or read operation should own its own buffer.

## 12. Checking Checksums and Hashes

Checksums detect accidental errors during writing or storage. Strong hashes like SHA-256 identify content and compare artifacts. HMAC or digital signatures are required when authenticating data against intentional tampering.

A record checksum typically covers:

- Magic and version.
- Length.
- Sequence or transaction ID.
- Payload.

If a checksum covers only the payload, an attacker or write error could alter the header while the checksum still matches. Checksum scope must be defined in the format and never silently changed between versions.

Do not compare arbitrary string checksums without normalizing encoding and length. When using HMAC for authentication, manage keys separately from the data directory; never store secrets next to the data being authenticated.

## 13. Verifying Manifests and Cross-Artifact Relationships

A multi-file snapshot is valid only if every artifact referenced by the manifest is valid and belongs to the same generation.

Logical manifest example:

~~~text
snapshotGeneration: 84
transactionId: TX-84
artifacts:
  - path: objects/user-g84.dat
    generation: 84
    length: 1024
    checksum: ...
  - path: objects/roles-g84.dat
    generation: 84
    length: 512
    checksum: ...
  - path: objects/index-g84.dat
    generation: 84
    length: 256
    checksum: ...
~~~

The scanner must verify:

- The manifest parses completely and has a supported version.
- Generation and transaction ID are valid.
- Every path stays within the root.
- Every artifact exists and has the right file type.
- Lengths and checksums match.
- Internal generation inside each artifact matches the manifest.
- No two entries point to the same path in a way disallowed by the format.
- Business relationships across artifacts remain valid.

If one artifact is missing, never choose that snapshot merely because the other two artifacts are valid. You may use an earlier snapshot generation if all of its artifacts remain present and verified.

## 14. Verifying Commit State

A file that is valid structurally and by checksum may still be uncommitted. The scanner must reconcile against the journal or commit manifest per store protocol.

| Journal | Artifact | Conclusion |
|---|---|---|
| BEGIN, no PREPARED | Partial staging | Incomplete transaction |
| PREPARED, no COMMIT | Complete artifacts, valid checksums | Prepared but not committed |
| Valid COMMIT | Complete artifacts, valid checksums | Committed candidate |
| Valid COMMIT | Missing artifact | Committed data corruption |
| Valid ABORT | Leftover staging | Do not use; eligible for cleanup |
| Incomplete journal tail | Final COMMIT may be truncated | No valid commit proof |

Never infer commit merely because artifacts have been renamed into the `objects` directory. Use only protocol-defined commit points, such as a forced `COMMIT` record or a valid immutable commit manifest.

If the journal cannot be read due to permission or I/O errors, the transaction state is `UNKNOWN`. Never turn an access error into a conclusion that the transaction did not commit.

## 15. Selecting a Usable Generation

Multiple structurally valid snapshots may exist. The scanner must select a generation based on commit rules and parent-child lineage:

1. Read the journal or commit manifest.
2. Identify committed generations.
3. Sort by the protocol-defined sequence/generation.
4. Check artifacts of each generation.
5. Verify base generation or parent generation.
6. Choose the latest generation with sufficient proof and all artifacts valid.
7. If the latest generation is corrupted, apply the defined recovery policy rather than silently downgrading without alerting.

Never select a generation merely by sorting filenames or timestamps. A name like `snapshot-999` may exist without being committed. A newer generation may also be experimental or staging data.

If the latest generation has a valid `COMMIT` yet an artifact is missing, that is post-commit corruption. Falling back to an older snapshot can allow the service to start in degraded mode, but it must explicitly report the lost recent data and record the chosen recovery point.

## 16. Checking Business Invariants

Successful parsing and checksums do not prove business meaningfulness. The scanner may need to check:

- IDs inside records match keys in filenames or manifests.
- Foreign keys reference existing records.
- Entry count in indexes matches record count.
- Generations of related files match.
- Sequences do not duplicate or regress outside rules.
- Transaction states contain no illegal transitions.
- Totals or aggregate checksums of snapshots match the manifest.
- Values fall within valid schema domains.

Business checks should be separated from the byte parser. The parser returns structured objects; the validator verifies relationships and invariants. Thus format errors and logic errors receive distinct classification codes.

Never fix a business invariant by guessing values. If an index does not match source data, rebuild the index if the index is derived; if two files are both primary sources, apply a pre-designed conflict-resolution rule.

## 17. Scan Reports Must Explain Decisions

Scan results should be recorded in a structured report object or operational log.

A report may include:

| Field | Content |
|---|---|
| scanId | Identifier of the scan run |
| startedAt / completedAt | Start and completion timestamps |
| storeGeneration | Captured generation or high-water mark |
| filesDiscovered | Number of discovered files |
| filesValidated | Number of files fully inspected |
| recordsValid | Number of valid records |
| recordsRejected | Number of rejected records |
| incompleteTailOffset | Starting offset of incomplete tail |
| committedGeneration | Latest committed generation found |
| selectedGeneration | Generation chosen for use |
| warnings | Warnings and limits encountered |
| errors | Errors rendering the scan incomplete |
| decision | READY, DEGRADED, RECOVERY_REQUIRED, or STOP |

Do not log sensitive payloads in the scan report. Relative paths, transaction IDs, sequences, offsets, and error codes are sufficient for investigation.

If a permission or I/O error occurs while traversing an important directory, the scan report must mark the scan incomplete. Never return `READY` merely because the files that were read happened to be valid.

## 18. Distinguishing Errors and Warnings

An explicit policy helps startup decide whether the service can serve:

| Result | Severity | Suggested Action |
|---|---|---|
| Leftover temp files from ABORTED transaction | Warning | Clean up after confirming unreferenced |
| Incomplete final tail, valid prefix | Recovery required | Schedule truncate under exclusive lock |
| Unreferenced old files | Informational | Keep per retention or clean up |
| Older snapshot valid, latest uncommitted | Warning/Recovery | Use most recent committed snapshot per policy |
| Artifact of COMMITTED snapshot missing | Critical | Do not publish snapshot; restore from backup/replica |
| Mid-journal corruption | Critical | Halt automatic recovery or use authoritative source |
| Permission error on critical directory | Critical/Unknown | Do not declare scan complete |
| Symlink pointing outside root | Security finding | Reject artifact and log |
| Format version newer than supported | Unsupported | Do not overwrite or auto-convert data |

Not every warning forces stopping the service. However, errors that destroy commit proof or snapshot integrity must be treated as critical errors.

## 19. Quarantining Suspect Data

When a damaged file needs to be preserved for investigation, move it to a quarantine directory. Perform this under a lock and store metadata recording reason, scan ID, original path, checksum if readable, and quarantine time.

Never automatically delete a file just because the parser reported an error. That data may be needed for incident analysis or manual recovery.

Quarantine must not sit inside the path set that the scanner treats as active data. Name and structure it clearly so subsequent scans do not repeatedly fail on the same artifact.

If the data may contain sensitive information, quarantine permissions must be at least as restrictive as the primary store.

## 20. When Is Truncation or Data Repair Allowed?

Scanning only identifies what is valid and recommends actions. Repair is a separate step.

Truncating an append-only log tail is permitted when:

- The parser precisely identifies the ending offset of the last complete frame.
- The journal/format allows discarding an incomplete tail.
- An exclusive writer lock has been acquired.
- A scan report has been recorded and backups/evidence-preservation rules are followed per policy.
- No valid committed records exist past that offset.
- After truncation, `force` is called per durability requirements.

Do not truncate when:

- A checksum error occurs mid-log.
- Journal state is indeterminate.
- Another writer is actively appending.
- Record boundary offsets are unknown.
- The file belongs to a `COMMITTED` snapshot without another recovery source.

When repairing derived indexes or caches, rebuilding from verified source data is usually safer than patching individual entries by guesswork.

## 21. Scanning Concurrently with Writers

A scanner can observe changing data if not coordinated with writers.

Options:

- **Stop writers:** used for startup recovery before accepting requests.
- **Read/write lock:** the scanner takes a read lock or store lock per protocol; writers require a write lock.
- **FileLock:** coordinates processes on the same filesystem.
- **Immutable snapshots:** writers create new generations; scanners read only committed, immutable generations.
- **High-water mark:** for append logs, the writer pins the last written/committed offset and the scanner reads only up to that offset.

A JVM lock does not stop another process. A `FileLock` does not automatically create a multi-file snapshot. Across multiple processes, use a stable sidecar lock and ensure all components follow the same protocol.

If a scanner runs while files may be replaced, verify file identity or use an already-opened snapshot manifest. Never rely on a single `Files.exists` call before opening a file.

## 22. Example Candidate Verification Pipeline

A pipeline can be structured as separate steps:

~~~java
enum ValidationState {
    DISCOVERED,
    STRUCTURALLY_VALID,
    INTEGRITY_VALID,
    COMMITTED,
    USABLE,
    INCOMPLETE_TAIL,
    CORRUPT,
    UNCOMMITTED,
    UNKNOWN
}

record ValidationResult(
    Path relativePath,
    ValidationState state,
    long validBytes,
    String reason
) {}

static ValidationResult validateCandidate(
        Path root, Path candidate) {
    try {
        Path relative = root.relativize(candidate);

        if (!Files.isRegularFile(
                candidate, LinkOption.NOFOLLOW_LINKS)) {
            return new ValidationResult(
                relative, ValidationState.CORRUPT, 0,
                "Not a regular file"
            );
        }

        long size = Files.size(candidate);
        if (size > MAX_ARTIFACT_BYTES) {
            return new ValidationResult(
                relative, ValidationState.CORRUPT, 0,
                "Exceeds size limit"
            );
        }

        ParsedArtifact parsed = parseAndVerify(candidate);

        if (!parsed.structureValid()) {
            return new ValidationResult(
                relative, ValidationState.CORRUPT,
                parsed.validBytes(), parsed.reason()
            );
        }

        if (!parsed.checksumValid()) {
            return new ValidationResult(
                relative, ValidationState.CORRUPT,
                parsed.validBytes(), "Checksum mismatch"
            );
        }

        return new ValidationResult(
            relative, ValidationState.INTEGRITY_VALID,
            parsed.validBytes(), "Awaiting commit metadata reconciliation"
        );
    } catch (IOException ex) {
        return new ValidationResult(
            root.relativize(candidate),
            ValidationState.UNKNOWN,
            0,
            ex.getClass().getSimpleName()
        );
    }
}
~~~

This is Java-like pseudocode; `ParsedArtifact` and `MAX_ARTIFACT_BYTES` are application-defined components. `INTEGRITY_VALID` is not yet `USABLE`. A subsequent step must reconcile transaction ID, generation, and commit records, then check business invariants.

Do not expose exception details that could leak sensitive paths or system information to external callers. Log internally in a controlled way and place stable error codes into the scan report.

## 23. Testing Scanner and Recovery

Testing must cover both valid data and malformed shapes.

| Scenario | How to Construct | Expected Verification |
|---|---|---|
| Valid file | Create artifact per schema | STRUCTURALLY_VALID and INTEGRITY_VALID |
| Wrong magic | Alter initial bytes | CORRUPT |
| Unsupported version | Write newer version | UNSUPPORTED, no overwrite |
| Negative or oversized length | Modify header | Rejected before allocation |
| Truncated final frame | Truncate file mid-payload | INCOMPLETE_TAIL with accurate offset |
| Bad checksum in middle | Alter bytes of a middle frame | Stop trusting or quarantine |
| Bad checksum on complete-length tail | Alter bytes of final frame | CORRUPT_TAIL, no auto-truncate |
| Symlink | Create link inside store | Do not follow link, record security finding |
| Path traversal | Manifest contains `../` outside root | Reject path |
| File modified during scan | Writer alters file during test | Stamp change detected or lock prevents modification |
| Permission denied | Revoke permissions on test directory | Scan report marked incomplete |
| Snapshot missing artifact | Delete a file referenced by manifest | Do not select that snapshot |
| Generation mismatch | Mix artifacts from multiple generations | Reject snapshot |
| Valid but uncommitted record | Omit COMMIT record | UNCOMMITTED |
| Journal corruption | Alter frame mid-journal | Halt automatic recovery |
| Too many files | Create count exceeding limit | Scan stops cleanly and reports limit |
| Very large file | Create file exceeding max size | Rejected before loading onto heap |

Use dedicated test directories and synthetic data. Never run truncate, delete, or repair tests on production stores. Use fault injection to generate reproducible partial writes and metadata changes.

## 24. Operations and Observability

Useful metrics:

- Number of files discovered.
- Number of files parsed and verified.
- Number of valid records.
- Number of rejected records by reason.
- Number of incomplete tails and starting offsets.
- Number of missing artifacts or checksum mismatches.
- Latest committed generation and selected generation.
- Number of orphan staging and quarantined files.
- Scan duration per directory and total duration.
- Count of permission, I/O, and unsupported-version errors.
- Final status READY, DEGRADED, RECOVERY_REQUIRED, or STOP.

Scan reports should carry a scan ID and generation/high-water mark for comparison across runs. Never include payload content or secrets in metrics.

If the scanner selects a generation older than the latest committed generation, clearly log the reason and alert on missing data or corruption. Never bury downgrades in routine logs.

## 25. Recommended Startup Procedure

A startup procedure can follow these steps:

1. Open root and verify permissions, file types, and configuration.
2. Acquire exclusive startup/recovery lock.
3. Pin snapshot or high-water mark to scan.
4. Discover candidate files with depth and count limits.
5. Parse headers, frames, manifests, and journals.
6. Check lengths, checksums, hashes, and versions.
7. Reconstruct transaction states and verify commits.
8. Verify generation relationships and business invariants.
9. Produce a scan report with classifications and reasons.
10. Select a usable snapshot per policy.
11. Perform repair separately if authorized and backed by sufficient evidence.
12. Force required repair changes.
13. Open the store for readers/writers per the selected manifest.
14. Release startup lock once state is stable.

If there is severe corruption, missing committed artifacts, or an unverifiable journal, do not open the store in normal read-write mode. A read-only or degraded mode may be offered if business policy permits and the state is explicitly advertised.

## 26. Principles to Maintain in Code

- Separate discovery, parsing, integrity checks, commit checks, and business checks.
- Scan within a defined root, never following unintended symbolic links.
- Check for path traversal before opening artifacts from a manifest.
- Bound file counts, depth, sizes, lengths, and memory.
- Read exact byte counts and handle EOF mid-frame.
- Distinguish incomplete tails from mid-log corruption.
- Never treat a valid checksum as proof of commit.
- Never select a snapshot if any referenced artifact is missing.
- Never use timestamps or filename ordering as the commit source of truth.
- Scan read-only first; repair later under an exclusive lock.
- Use generations or high-water marks for a consistent scan scope.
- Report incomplete scans upon access errors.
- Preserve data of unknown state; never clean up by guesswork.
- Record scan reports with reasons, offsets, and transaction IDs.
- Test with malformed data, partial writes, and simulated crashes.
- Publish only data that has passed every required verification layer.

Recovery scanning is the process of gathering evidence to decide which data remains usable. Files must pass structural and integrity checks; records must belong to committed transactions; artifacts must form a consistent generation and satisfy business invariants. When a scanner separates these layers, logs reasons for every decision, and performs repairs only after pinning state under an appropriate lock, the application recovers cleanly instead of trusting data merely because it sits on disk.
