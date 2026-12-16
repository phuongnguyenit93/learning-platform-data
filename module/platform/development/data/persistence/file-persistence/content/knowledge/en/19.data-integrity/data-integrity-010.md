# Designing a Read-Only Validation Tool Before Modifying Files

## Lesson Objective

Before modifying a file-based data store, an application needs to know its current state. A file may be truncated at the end, fail checksum verification, have an index pointing to the wrong offset, have a manifest referencing a missing segment, or contain two files belonging to different generations. Starting repairs immediately can destroy evidence of the initial fault or make recovery harder.

A read-only validation tool gathers evidence about data state without altering store contents. It helps operators decide whether to proceed, take a backup, run recovery, or stop for investigation. Validation results can also serve as a preflight check before risky write operations.

Within the `DATA_PERSISTENCE_FILE_PERSISTENCE` module, this tool operates on `Path`, `Files`, `FileChannel`, record formats, manifests, checksums, indexes, segments, and transaction metadata. Its design must safeguard both check accuracy and the integrity of the inspected data.

This lesson covers:

- Scope and invariants of a read-only tool.
- Path checks, root confinement, and symbolic links.
- Verifying file types, permissions, sizes, and metadata.
- Reading record structure, framing, checksums, and sequences.
- Verifying relationships across manifest, segments, and indexes.
- Maintaining a consistent snapshot while writers remain active.
- Distinguishing errors, warnings, skips, and inconclusive outcomes.
- Designing reports, exit codes, and dry-run modes.
- Java NIO implementation and reading large files safely.
- Testing to prove the tool never modifies data.

Java examples in this lesson require Java 11 or later.

## 1. Why Validate Before Modifying?

Suppose a store contains:

~~~text
store/
  CURRENT
  manifests/
    manifest-0042
  segments/
    segment-0017.data
    segment-0018.data
  indexes/
    segment-0017.idx
    segment-0018.idx
~~~

A recovery operation is about to truncate the tail of `segment-0018.data`. Before modifying it, you need to know:

- Does `CURRENT` point to a valid manifest?
- Does the manifest have a valid generation and checksum?
- Does the segment exist and is it a regular file?
- Is the final frame truly truncated, or is a writer actively appending to it?
- Is the checksum error at the end or in the middle of the file?
- Do index offsets fall within valid data bounds?
- Did the file change mid-inspection?
- Is there a trustworthy backup or snapshot?

If a tool truncates first and inspects afterward, the discarded bytes may be the only evidence explaining the root cause. If a tool auto-fixes a checksum mismatch by dropping records, it can mask corruption or delete valid data.

A read-only preflight produces a reviewable report before any mutation takes place.

## 2. Invariants of a Read-Only Tool

The tool must uphold an explicit contract:

1. Open data files strictly in read-only mode.
2. Never create, modify, rename, truncate, or delete any file in the store.
3. Never update manifests, indexes, checkpoints, statuses, or lock metadata.
4. Never auto-repair, quarantine, or clean up files.
5. Never execute commands or scripts extracted from file contents.
6. Never follow symbolic links outside the allowed root.
7. Bound bytes read, file counts, runtime, and memory consumed.
8. Record enough detail for operators to understand results and re-verify.

A read-only tool may still write reports to stdout or an operator-specified report directory. If strict requirements forbid writing any files at all, output reports solely to stdout. Never place report output inside the store being inspected.

Opening with `READ` permission is one protection layer. For stronger assurance that the process cannot write data, run the tool under a read-only OS account or against a read-only snapshot/mount. Java code alone cannot prove the entire process lacks OS-level write capability.

## 3. Distinguishing Validate, Dry-Run, and Repair

Three modes are frequently confused:

| Mode | Purpose | Modifies Store? |
|---|---|---|
| Validate | Reads and checks structure, checksums, metadata, and file relationships | No |
| Dry-run | Computes planned changes a repair operation would make | No |
| Repair | Executes approved modifications | Yes |

Validate answers: does the data satisfy known invariants?

Dry-run answers: if repair ran under current policy, what changes does the tool intend to make?

Repair answers: which changes are actually applied?

Dry-run is not automatically read-only if the implementation still creates temp files, lock files, journals, or progress markers. Inspect every side effect in the code path, not merely the command-line flag name.

## 4. Designing a Clear Command Interface

A CLI might expose commands such as:

~~~text
store-check validate --root D:/data/store
store-check validate --root D:/data/store --full-hash
store-check validate --root D:/data/store --json
store-check preflight-repair --root D:/data/store --plan repair-plan.json
~~~

Where:

- `validate` only reads and returns findings.
- `--full-hash` requests reading entire files to compute digests.
- `--json` outputs a structured report.
- `preflight-repair` describes intended repair steps without executing them.

Do not use an ambiguous flag like `--fix=false` to represent read-only mode. Command names should make behavior unambiguous. If a separate `repair` command exists, it requires a distinct approval and input-validation workflow.

## 5. Selecting the Root and Bounding Scope

The root is the base directory the tool is authorized to inspect. Every path from manifests or CLI arguments must remain inside this scope.

Example:

~~~text
Allowed root:
  D:/data/store

Allowed:
  D:/data/store/segments/segment-001.data

Rejected:
  D:/data/other/secrets.txt
  D:/data/store/../../outside.txt
  D:/data/store/link-to-outside/secret.txt
~~~

`Path.normalize()` resolves relative dot and dot-dot segments, yet does not resolve symbolic links. Plain string prefix checks are also insufficient: `D:/data/store` could match `D:/data/store-backup` if path boundaries are not respected.

Use `Path.startsWith` on normalized `Path` objects for lexical containment checks. Then inspect symbolic links and real paths per policy. For untrusted data directories, also guard against races where a path component changes between checking and opening.

## 6. Blocking Path Traversal and Symbolic Links

A manifest file may contain an entry like:

~~~text
../../outside/important.dat
~~~

Never concatenate `root + filename` and open it directly. A safer workflow:

1. Parse the name into a relative `Path`.
2. Reject absolute paths.
3. Reject `..` segments unless explicitly permitted by format.
4. Resolve under the normalized root.
5. Verify `Path.startsWith(root)`.
6. Inspect path components per symbolic-link policy.
7. Open files with `NOFOLLOW_LINKS` if supported by the provider.
8. Re-verify file attributes after opening when possible.

A symbolic link in a parent directory can redirect outside the root even when the final filename looks harmless. Do not inspect only the final file.

Java NIO offers `LinkOption.NOFOLLOW_LINKS` for several operations. For stronger race protection, consider `SecureDirectoryStream` where supported by the provider; it allows relative operations from an open directory handle. Not all providers support `SecureDirectoryStream`.

## 7. Validating Each Path Component

The following example enforces lexical containment and rejects symbolic links on existing path components. It is a useful validation layer, though not a substitute for TOCTOU-safe opening when concurrent actors can mutate directories.

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;

static Path resolveInsideRoot(Path root, Path relative)
        throws IOException {

    // Root is chosen by the operator; canonicalize it once before resolving input.
    Path normalizedRoot = root.toRealPath();
    if (!Files.isDirectory(normalizedRoot, LinkOption.NOFOLLOW_LINKS)) {
        throw new IOException("Root is not a valid directory");
    }

    if (relative.isAbsolute()) {
        throw new IOException("Only relative paths are accepted");
    }

    for (Path part : relative) {
        if (part.toString().equals("..")) {
            throw new IOException("Path traversal is not permitted");
        }
    }

    Path candidate = normalizedRoot.resolve(relative).normalize();

    if (!candidate.startsWith(normalizedRoot)) {
        throw new IOException("Path escapes root");
    }

    Path current = normalizedRoot;
    for (Path part : normalizedRoot.relativize(candidate)) {
        current = current.resolve(part);
        if (Files.isSymbolicLink(current)) {
            throw new IOException("Symbolic links are not permitted: " + current);
        }
    }

    return candidate;
}
~~~

In multi-user environments or directories subject to concurrent modification, checking then opening still has a race window. Use directory handles/secure traversal where available, restricted directory permissions, or immutable filesystem snapshots.

## 8. Checking File Type Before Reading

The tool should generally accept only regular files and directories at expected locations.

Do not blindly open arbitrary filesystem entries. FIFOs, sockets, devices, or symbolic links can cause unexpected blocking or behavior.

Use `BasicFileAttributes` with `NOFOLLOW_LINKS`:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

static BasicFileAttributes requireRegularFile(Path path)
        throws IOException {

    BasicFileAttributes attrs = Files.readAttributes(
        path,
        BasicFileAttributes.class,
        LinkOption.NOFOLLOW_LINKS
    );

    if (!attrs.isRegularFile()) {
        throw new IOException("Target is not a regular file: " + path);
    }

    if (attrs.isSymbolicLink()) {
        throw new IOException("Symbolic links are not permitted: " + path);
    }

    return attrs;
}
~~~

For directories, verify `isDirectory()` and `!isSymbolicLink()`. Never follow links merely because a file carries a `.dat` or `.idx` extension.

## 9. Checking Metadata and Permissions

Metadata can surface warning signs:

- File size is 0 when the format requires a header.
- File size is smaller than the minimum header size.
- Last modified time changes mid-scan.
- File key changes between two `stat` calls.
- Owner or permissions violate policy.
- File size exceeds configured limits.

Metadata does not prove content is valid. A file with the expected size can still fail checksums; a recent timestamp does not prove it committed.

Never modify permissions, ownership, or timestamps. A read-only tool simply notes them in its report when helpful.

## 10. Enforcing Size and Resource Limits

Never call `Files.readAllBytes` on unbounded files. A corrupted file can declare a massive length and exhaust heap.

Set limits:

| Limit | Purpose |
|---|---|
| Max file count | Prevents unbounded scanning |
| Max file bytes | Avoids processing files beyond policy |
| Max record length | Blocks abnormal length fields |
| Max manifest entries | Bounds input metadata |
| Max scan duration | Prevents runaway execution |
| Max issue count | Prevents oversized reports |
| Buffer size | Controls memory footprint |
| Max recursion depth | Prevents excessively deep directory trees |

When hitting a limit, report `INCOMPLETE` or `LIMIT_EXCEEDED`. Never report `PASS` unless the full requested scope was checked.

## 11. Validating Record Framing

A binary record may use framing like:

~~~text
+---------+---------+----------+-----------+---------+
| Magic   | Version | Length   | Payload   | CRC32C  |
+---------+---------+----------+-----------+---------+
~~~

The validator checks in order:

1. Are enough bytes left for the header?
2. Does magic match?
3. Is version supported?
4. Is length non-negative and within bounds?
5. Does computing frame length overflow?
6. Do enough bytes remain in the file for payload and trailer?
7. Does CRC32C match?
8. Does payload conform to schema?
9. Do LSN/sequence numbers follow protocol rules?

Never allocate buffers from `length` before checking limits. Use overflow-checked arithmetic or `long` calculations.

## 12. Distinguishing Incomplete Tails from Corruption

When scanning an append-only log:

- EOF inside the final header may be a partial append.
- EOF inside the final payload/trailer may be a partial append.
- A CRC mismatch inside a full-length frame indicates corruption or content error.
- Bad magic mid-file is a framing error.
- Over-limit length indicates format error or corrupted data.

The validator only reports locations and error classes. It never truncates tails, skips frames, repairs checksums, or rewrites headers.

A policy might classify findings as:

| Finding | Severity | Conclusion |
|---|---|---|
| EOF inside final frame | Warning or recoverable finding | Incomplete tail |
| Bad CRC in full-byte frame | Error | Corruption requiring investigation |
| Bad magic mid-log | Error | Framing desynchronization |
| Unsupported version | Unsupported | Insufficient knowledge to verify |
| Length exceeds max | Error | Invalid record |
| File changed mid-scan | Inconclusive | Re-run on stable snapshot |

Do not collapse all failures into one `INVALID` status. Operators need to know whether tail truncation applies or restore/investigation is required.

## 13. Checksums and Hashes Have Different Purposes

CRC32C is fast and effective for catching random record errors. SHA-256 or cryptographic digests suit verifying whole files against reference values.

However, hashes are meaningful only when expected digests come from a trusted source. If a file and its checksum sit in the same mutable location, an attacker can alter both.

Trusted reference sources include:

- Signed or write-protected manifests.
- Independent backup catalogs.
- Metadata stored in another system.
- Digests supplied over a trusted channel.
- Authenticated Merkle roots.

CRC is neither a MAC nor a digital signature. It does not defend against intentional tampering.

## 14. Streaming Hash Computation

For large files, compute SHA-256 using a fixed buffer:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

static byte[] sha256(FileChannel channel) throws IOException {
    final MessageDigest digest;
    try {
        digest = MessageDigest.getInstance("SHA-256");
    } catch (NoSuchAlgorithmException e) {
        throw new AssertionError("SHA-256 unavailable in runtime", e);
    }

    ByteBuffer buffer = ByteBuffer.allocate(1024 * 1024);
    long position = 0;

    while (true) {
        buffer.clear();
        int read = channel.read(buffer, position);

        if (read < 0) {
            break;
        }
        if (read == 0) {
            throw new IOException("No progress reading file");
        }

        position += read;
        buffer.flip();
        digest.update(buffer);
    }

    return digest.digest();
}
~~~

This function uses positional reads so it does not rely on a shared channel position. The caller must open the channel in `READ` mode and ensure the file is not mutated during hashing. Concurrent changes can cause the digest to mix bytes from different points in time.

For very large files, report byte progress and support cancellation. Never hold full contents in heap.

## 15. Checking Reference Digests

After computing a digest, compare it with the digest inside a verified manifest.

Never treat a self-declared checksum inside the same file as independent proof. Verify the manifest first, then verify digests of segments referenced by that manifest.

If the manifest is unsigned or unprotected, state clearly that results verify only internal consistency, not origin authenticity.

## 16. Verifying Manifest-to-Segment Relationships

A manifest might contain:

~~~text
generation=42
segments=seg-017,seg-018
firstSequence=700001
lastSequence=820000
~~~

The validator must check:

- Manifest parses and uses a supported version.
- Generation is valid.
- Segment list has no duplicate IDs.
- Every segment exists inside the root.
- Segment IDs and internal headers match.
- Sequence ranges are contiguous per policy.
- Digests match.
- No mandatory segments are missing.
- `CURRENT` points to the right manifest generation.

Do not scan the directory and auto-adopt segments unreferenced by the manifest. An orphan file may be an uncommitted candidate left behind by a previous crash.

## 17. Verifying Indexes and Offsets

An index might store:

~~~text
key=customer-42
segment=seg-018
offset=1048576
length=128
recordVersion=820
~~~

The validator checks:

- Is the segment ID listed in the manifest?
- Is the offset non-negative?
- Is the length within reasonable bounds?
- Does `offset + length` overflow?
- Does the byte region fall within valid data bounds?
- Does the record at that offset carry the matching key/version?
- Does the record checksum match?
- Does the index generation match the segment generation?

An index can parse cleanly yet point to the wrong record. Structural checks must be complemented by actual target verification.

## 18. Checking Cross-File Invariants

Many errors appear only when reconciling across files:

- `CURRENT` points to a missing manifest.
- Manifest points to a missing segment.
- Index references an offset past EOF.
- Bloom filter generation differs from data segment generation.
- Checkpoint LSN exceeds durable log end.
- `PageLSN` exceeds durable WAL LSN.
- Sequence ranges contain disallowed gaps or overlaps.
- Transaction commit marker references a missing update record.
- Backup manifest omits a file referenced by the snapshot.

The validator needs an in-memory metadata model or compact streaming index to verify these relationships. Never modify files just to make relationships appear valid.

## 19. Maintaining Consistency While Writers Are Active

If writers remain active, file sizes and checksums can change mid-scan. A validator might read an old header, a new payload, and an unwritten trailer.

Three options exist:

1. **Filesystem snapshot:** inspect an immutable snapshot.
2. **Store read lock:** acquire a shared lock per existing protocol so writers/rotations do not alter the affected files.
3. **Best-effort scan:** stat before and after, detect changes, and report `INCONCLUSIVE`.

Never create a new lock file in read-only mode. Use only existing lock artifacts per protocol. `FileLock` is typically advisory; non-cooperating writers can still write.

Without a guaranteed consistent snapshot, never conclude corruption from a single pass over a mutating file.

## 20. Checking Metadata Before and After Scanning

Attributes can be captured before and after reading:

~~~java
BasicFileAttributes before = Files.readAttributes(
    path,
    BasicFileAttributes.class,
    LinkOption.NOFOLLOW_LINKS
);

// Open READ and scan the file.

BasicFileAttributes after = Files.readAttributes(
    path,
    BasicFileAttributes.class,
    LinkOption.NOFOLLOW_LINKS
);

boolean changed =
    before.size() != after.size()
    || !before.lastModifiedTime().equals(after.lastModifiedTime())
    || !java.util.Objects.equals(before.fileKey(), after.fileKey());
~~~

If `changed` is `true`, mark the file unstable and withhold any `PASS` verdict on its contents.

This is a heuristic. Timestamps have finite granularity; some providers omit `fileKey`; contents can change and revert metadata. Snapshots or lock protocols provide stronger guarantees.

## 21. Do Not Create Lock Files in a Validator

Some programs open lock files with `CREATE` before requesting a shared lock. In a read-only validator, `CREATE` is a side effect because it can create new files.

If the store already maintains a stable metadata lock file, opening it `READ`/`WRITE` per protocol can still alter metadata or lack shared-lock support on some filesystems. Design an explicit read-only reader lock mechanism where appropriate.

If no pre-existing lock artifact exists, use snapshots or explicitly report that the scan lacks snapshot guarantees. Never create a lock file and still label the tool read-only.

## 22. Structured Reporting

A good report contains a summary and individual findings:

~~~json
{
  "toolVersion": "1.2",
  "mode": "READ_ONLY",
  "root": "D:/data/store",
  "startedAt": "2026-12-09T04:00:00Z",
  "completedAt": "2026-12-09T04:00:03Z",
  "snapshot": {
    "generation": 42,
    "consistent": true
  },
  "summary": {
    "filesScanned": 18,
    "bytesScanned": 104857600,
    "errors": 0,
    "warnings": 1,
    "inconclusive": 0
  },
  "findings": [
    {
      "code": "TAIL_INCOMPLETE",
      "severity": "WARNING",
      "fileId": "seg-018",
      "offset": 1048576,
      "message": "EOF occurred inside final frame",
      "repairSuggested": "REVIEW_TRUNCATE_TO_LAST_VALID_OFFSET"
    }
  ]
}
~~~

The report must never execute `repairSuggested` automatically. It describes candidate remediations for operator review in a separate workflow.

Avoid placing sensitive payloads in reports. Use file IDs, offsets, LSNs, digests, and error codes rather than raw record contents.

## 23. Distinguishing `ERROR`, `WARNING`, and `INCONCLUSIVE`

A validator should classify outcomes clearly:

| Status | Meaning | Example |
|---|---|---|
| `PASS` | All required checks completed and passed | Manifest, segments, and indexes are all valid |
| `WARNING` | Anomaly permitted by policy for further review | Incomplete trailing tail |
| `ERROR` | Invariant violation detected | Bad CRC mid-log |
| `INCONCLUSIVE` | Insufficient stability/conditions to conclude | File changed mid-scan |
| `UNSUPPORTED` | Format or feature not understood by validator | Newer version |
| `TOOL_FAILURE` | Tool itself could not complete | Permission denied, I/O error |

Never turn `UNSUPPORTED` into `PASS`. Never turn `INCONCLUSIVE` into `ERROR` when the cause was simply an active writer.

## 24. Exit Codes for Automation

A usable convention:

| Exit Code | Meaning |
|---:|---|
| 0 | `PASS`, no findings |
| 1 | `ERROR` present |
| 2 | `WARNING` present, no `ERROR` |
| 3 | `INCONCLUSIVE` or `UNSUPPORTED` |
| 4 | `TOOL_FAILURE` or configuration error |

If scripts need richer distinction, use the JSON report for details and exit codes as a coarse signal. Document exit codes so CI or operators do not mistake warnings for clean success.

Never return code 0 when the tool skipped files due to permission denied or could not read a mandatory manifest.

## 25. Java: Opening Files Read-Only

Use `FileChannel` with `READ` and `NOFOLLOW_LINKS`:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static FileChannel openReadOnly(Path path) throws IOException {
    return FileChannel.open(
        path,
        StandardOpenOption.READ,
        LinkOption.NOFOLLOW_LINKS
    );
}
~~~

`NOFOLLOW_LINKS` applies to opening the final path component. Parent directories and TOCTOU races still require checks. Never include `CREATE`, `WRITE`, `APPEND`, or `TRUNCATE_EXISTING` in validator open options.

## 26. Java: Checking File Stability Before and After

A helper can capture file attributes:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

static BasicFileAttributes readAttributes(Path path)
        throws IOException {
    return Files.readAttributes(
        path,
        BasicFileAttributes.class,
        LinkOption.NOFOLLOW_LINKS
    );
}

static boolean sameObservedFile(
        BasicFileAttributes before,
        BasicFileAttributes after) {

    return before.isRegularFile()
        && after.isRegularFile()
        && before.size() == after.size()
        && before.lastModifiedTime().equals(after.lastModifiedTime())
        && java.util.Objects.equals(before.fileKey(), after.fileKey());
}
~~~

This detects common concurrent changes, yet does not create a snapshot or eliminate all races. When deterministic verdicts are required, use snapshots or locks honored by writers.

## 27. Java: Reading a Frame Without Modifying the File

The following example validates the header and length bounds before allocating payload storage. The illustrative format has a 4-byte magic, 4-byte length, payload, and 4-byte CRC32C.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.FileChannel;

static FrameReadResult readFrame(
        FileChannel channel,
        long offset,
        long fileSize,
        int maxPayloadBytes) throws IOException {

    final int headerBytes = 8;
    final int trailerBytes = 4;

    if (offset < 0 || offset > fileSize) {
        throw new IOException("Offset outside file bounds");
    }

    long remaining = fileSize - offset;
    if (remaining < headerBytes) {
        return FrameReadResult.incomplete(offset);
    }

    ByteBuffer header = ByteBuffer.allocate(headerBytes)
        .order(ByteOrder.BIG_ENDIAN);

    if (!readFully(channel, header, offset)) {
        return FrameReadResult.incomplete(offset);
    }

    header.flip();
    int magic = header.getInt();
    int length = header.getInt();

    if (magic != EXPECTED_MAGIC) {
        return FrameReadResult.invalid(offset, "BAD_MAGIC");
    }

    if (length < 0 || length > maxPayloadBytes) {
        return FrameReadResult.invalid(offset, "INVALID_LENGTH");
    }

    long frameBytes = (long) headerBytes + length + trailerBytes;
    if (frameBytes > Integer.MAX_VALUE) {
        return FrameReadResult.invalid(offset, "FRAME_TOO_LARGE");
    }
    if (remaining < frameBytes) {
        return FrameReadResult.incomplete(offset);
    }

    ByteBuffer frame = ByteBuffer.allocate((int) frameBytes);
    if (!readFully(channel, frame, offset)) {
        return FrameReadResult.incomplete(offset);
    }

    frame.flip();
    return verifyFrame(frame, offset);
}
~~~

`readFully` and `verifyFrame` are format-specific helpers. This method only returns a result; it never truncates tails, writes new checksums, or mutates a shared channel position.

## 28. Java: Full Positional Read

~~~java
static boolean readFully(
        FileChannel channel,
        ByteBuffer buffer,
        long offset) throws IOException {

    long position = offset;

    while (buffer.hasRemaining()) {
        int read = channel.read(buffer, position);

        if (read < 0) {
            return false;
        }
        if (read == 0) {
            throw new IOException("No progress while reading");
        }

        position += read;
    }

    return true;
}
~~~

Positional reads let multiple validator workers share a channel without contending on channel position. Even so, concurrent file mutation can still yield inconsistent views.

For large files, sequential scanning is usually faster than random seeks per record. Index validation may require random lookups; bound lookup counts and sort offsets before issuing reads to reduce I/O.

## 29. Never Let the Parser Become an Execution Point

Manifests, indexes, and metadata are untrusted inputs. The validator must parse only data conforming to a defined schema.

Do not:

- Deserialize arbitrary Java objects from files.
- Execute scripts or commands recorded in metadata.
- Load classes by name from file values.
- Follow URLs or paths outside the root.
- Auto-download schemas/plugins from addresses inside the manifest.
- Trust unchecked lengths, counts, or nesting depths.

Prefer simple, versioned, size-bounded formats parsed without code execution. When using JSON/YAML, enforce library limits on nesting depth, aliases, element counts, and scalar sizes.

## 30. Distinguishing Corruption from Newer Format Versions

A validator can encounter a format version it does not yet support. That is not necessarily corruption.

Examples:

- Wrong magic: possibly wrong file or corruption.
- Version 99 when validator understands up to 3: `UNSUPPORTED`.
- Valid version 2 missing a required field: `INVALID_FORMAT`.
- Checksum mismatch: `INTEGRITY_ERROR`.
- Unknown feature flag: `UNSUPPORTED_FEATURE`.

Never interpret a newer version with an older parser. You risk missing critical fields or drawing false conclusions about integrity.

## 31. Full Scan vs. Sampling

Full validation reads every byte and verifies checksums across the file. It costs I/O, making it suited for pre-repair checks or periodic audits.

Sample validation reads a portion of the file or selected records. It is faster, yet cannot prove the entire file is intact.

| Method | Advantage | Limitation |
|---|---|---|
| Header-only | Fast | Misses payload corruption |
| Sample records | Low overhead | Can miss localized corruption |
| Full structural scan | Verifies framing/sequence everywhere | Takes time |
| Full checksum | Verifies all bytes against reference digest | High I/O cost |
| Cross-file validation | Checks relationships across files | Needs a consistent snapshot |

The report must state the validation scope explicitly. Never report "store healthy" when only headers or samples were checked.

## 32. Reproducible Validation

To compare two runs reliably:

- Record tool version and format versions.
- Record root ID or store ID, not only directory path.
- Record manifest generation.
- Record start and completion timestamps.
- Record file count and byte count.
- Record digests of the manifest and scanned files.
- Record policy/limits applied.
- Record snapshot consistency status.
- Record stable finding codes and offsets.

Never use scan timestamp as the sole identifier. If the store mutates between two runs, results may legitimately differ.

## 33. Preflight Report Before Modifications

An operational workflow might look like:

~~~text
1. Stop or snapshot writer according to store protocol
2. Run read-only validate
3. Review ERROR/WARNING/INCONCLUSIVE findings
4. Capture backup or immutable snapshot
5. Generate a separate repair plan
6. Review the exact target files and offsets
7. Run repair under exclusive lock
8. Validate again in read-only mode
9. Compare before/after reports and checksums
~~~

The validator does not decide for the operator whether to repair. It provides evidence to pick the right recovery procedure. Repairs need a target list, expected generation, preconditions, and a rollback/backup strategy.

If the outcome is `INCONCLUSIVE` due to an active writer, capture a snapshot or re-run during a maintenance window. Never base truncation or replacement on an unstable validation run.

## 34. Testing to Prove the Tool Never Writes

Checking that code omits write method calls is insufficient. Verify bytes and metadata before and after execution:

1. Create a fixture store containing both valid and faulty files.
2. Compute SHA-256 hashes of every file in the fixture.
3. Record file counts, sizes, `mtime`, and directory entries.
4. Run the validator.
5. Recompute hashes and metadata.
6. Compare every single value.
7. Confirm no temp files, new lock files, journals, or new directories were created.
8. Run tests under read-only permissions to catch any accidental write paths.

Before/after hashes verify contents did not change; file counts and directory listings catch newly created or deleted files. Timestamps can change due to filesystem access-time policies; do not require immutable `atime` if the OS updates `atime` on reads, and document this as an environment boundary.

## 35. Testing Fault Detection

Fixtures should include:

| Fixture | Expected Outcome |
|---|---|
| Valid manifest | `PASS` |
| Bad manifest checksum | `ERROR` |
| Missing segment | `ERROR` |
| Symlink pointing outside root | `ERROR` or `REJECTED` |
| Path traversal in manifest | `ERROR` |
| Truncated final frame | `WARNING`/`INCOMPLETE_TAIL` |
| Bad CRC mid-file | `ERROR` |
| Negative or over-limit length | `ERROR` |
| Index offset past EOF | `ERROR` |
| `PageLSN` exceeds durable WAL LSN | `ERROR` |
| Newer format version | `UNSUPPORTED` |
| File changed mid-scan | `INCONCLUSIVE` |
| Permission denied | `TOOL_FAILURE` or `INCOMPLETE` |
| File exceeds max size | `LIMIT_EXCEEDED` |

Test parsers with fuzzing or property-based tests to uncover length overflows, malformed UTF-8, excessive record counts, and abnormal nested metadata.

## 36. Common Design Mistakes

| Mistake | Consequence | Remedy |
|---|---|---|
| Calling a tool a validator yet auto-truncating tails | Tool destroys evidence | Separate validate from repair |
| Relying on `normalize` to block all symlinks | Paths can escape root | Inspect components and use secure traversal |
| Plain string prefix checks | Accepts sibling paths outside root | Use `Path.startsWith` |
| Using `readAllBytes` on large files | Exhausts heap | Stream with bounded buffers |
| Trusting checksums stored next to data | Actor editing file can edit checksum too | Use digests from trusted sources |
| Scanning mutating files and returning `PASS` | Inconsistent conclusions | Snapshot/lock or `INCONCLUSIVE` |
| Opening lock files with `CREATE` | Violates read-only invariant | Use existing lock artifacts or snapshots |
| Silently skipping unreadable files | False `PASS` | Explicit `ERROR`/`TOOL_FAILURE` |
| Treating unsupported versions as corruption | Misdiagnosis | Dedicated `UNSUPPORTED` status |
| Folding warnings into success | Operators miss abnormal tails | Clear exit codes and severities |
| Parser executes metadata | Command/code injection risk | Pure data parser with bounded schema |
| Writing reports inside the store | Validator creates side effects | Stdout or separate report root |

## 37. Implementation Workflow

When building a read-only validation tool:

1. Define root, file allowlists, and invariants to verify.
2. Define the read-only contract and output destination.
3. Normalize paths and block traversal and symbolic links.
4. Open only regular files with `READ` and `NOFOLLOW_LINKS`.
5. Enforce bounds on file counts, sizes, record lengths, memory, and runtime.
6. Read framing, check lengths before allocation, and verify checksums.
7. Reconcile digests against trusted manifests/references.
8. Verify cross-file references, sequences, indexes, and checkpoints.
9. Use snapshots/locks or detect mid-scan mutations.
10. Classify `PASS`, `WARNING`, `ERROR`, `INCONCLUSIVE`, and `UNSUPPORTED`.
11. Emit structured reports and stable exit codes.
12. Test bytes/hashes/metadata before and after to prove zero store mutations.
13. Proceed to repair only through a separate workflow with backups, locks, and approvals.

## Design Checklist

Before using a validator as a preflight check for modifications, confirm:

- Are root and file scope clearly defined?
- Are path traversal and symbolic links blocked?
- Are only regular files opened?
- Are `FileChannel` handles opened strictly with `READ`?
- Are `CREATE`, `WRITE`, `APPEND`, `TRUNCATE`, or `DELETE` absent from all code paths?
- Does the tool avoid creating lock, temp, journal, or report files inside the store?
- Are lengths and counts validated before allocation?
- Are I/O, memory, file count, and runtime bounded?
- Are checksums compared against trusted sources?
- Are manifests, segments, indexes, and WAL cross-checked?
- Are mid-scan file mutations detected?
- Are results lacking snapshot guarantees marked `INCONCLUSIVE`?
- Are unsupported versions distinguished from corruption?
- Does the report state clearly whether a full scan or sample scan ran?
- Are tests verifying hashes and directory entries stay unchanged after validation?
- Is repair isolated in a separate workflow?

## Conclusion

A read-only validation tool gathers evidence about a store's condition before any modification occurs. It must verify paths, file types, framing, checksums, manifests, indexes, and cross-generation relationships without creating or modifying any file inside the store. A trustworthy report must also disclose scan scope and snapshot consistency.

Crucially, never return `PASS` when files mutated mid-read, when part of the data was skipped, or when the format is unsupported. Use appropriate snapshots or lock protocols, bound resource usage, classify findings cleanly, and keep report output independent of the store.

After preflight validation, operators can review backups and a separate repair plan. The validator never truncates tails, rebuilds indexes, replaces manifests, or deletes files itself. Separating inspection from repair preserves evidence, reduces unintended edits, and keeps recovery auditable.
