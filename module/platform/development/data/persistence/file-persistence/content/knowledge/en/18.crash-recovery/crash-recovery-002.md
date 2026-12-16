# Distinguishing Missing, Empty, Corrupted, and Partially Written Files

When a Java application starts up or recovers from a failure, seeing a path is not enough to conclude the data is usable. A file may not exist, may exist with a size of 0 bytes, may contain corrupted data, or may have been only partially written before the process stopped. These four situations have different meanings and require different handling.

For example, a missing data file may indicate a first run that needs initialization, or it may mean data was accidentally deleted. An empty file may be the valid state of an empty store with no records yet, whereas if the format mandates a header, 0 bytes indicates an incomplete write. A file with enough bytes can still have a bad checksum or schema mismatch. An append-only log may end with a truncated record while earlier records remain valid.

Therefore, recovery must separate **filesystem state** from **data-format validity**. First determine whether the path exists, whether it is a regular file, and whether it is readable. Next read its contents according to framing, checking version, length, sequence, checksum, and invariants. Only once the state is understood should you decide to initialize, replay, truncate, restore from backup, or quarantine the file.

This lesson focuses on Java's Path/Files APIs, file classification, detecting partial writes, distinguishing a truncated tail from mid-file corruption, and safe recovery procedures. The material applies to file persistence using record formats, data directories, append-only logs, snapshots, and indexes.

## 1. Four Commonly Confused States

| State | Initial Observation | Possible Meaning | Initial Action |
|---|---|---|---|
| Missing | Cannot open because path has no entry | Uninitialized, deleted, wrong path, or mount not ready | Check storage root, manifest, and backups before creating new |
| Empty | File exists with size 0 | Valid empty store or write stopped before header | Check against format contract |
| Corrupted | Bytes exist but violate structure or checksum | Write error, device failure, external modification, or bug | Stop using file, preserve evidence, recover per policy |
| Partially written | Final record/header/payload lacks bytes | Process stopped mid-append or mid-truncate | Replay valid prefix; modify tail only when protocol allows |

You cannot classify solely by filename or size. A large size does not prove valid contents; size 0 does not prove data loss; and an error opening a file does not always mean the file does not exist.

## 2. Distinguishing Non-Existent Paths from Access Errors

Java NIO provides `Files.exists()`, `Files.notExists()`, `Files.readAttributes()`, and channel-opening methods. Understand each API's limits:

- `Files.exists(path)` returns `false` if the path does not exist **or** its existence cannot be determined due to access or filesystem errors.
- `Files.notExists(path)` returns `true` when non-existence can be determined. It can also return `false` when status cannot be determined.
- Therefore, both `exists()` and `notExists()` returning `false` does not prove a special state; it indicates an indeterminate state.
- When performing the actual operation, `NoSuchFileException` typically indicates a required path component does not exist.
- `AccessDeniedException` indicates the application lacks permission; do not convert this into "missing file."
- `FileSystemException` can reflect many other filesystem errors such as device not ready, sharing violation, or mount failure.

Avoid writing logic like:

~~~java
if (!Files.exists(path)) {
    Files.createFile(path);
}
~~~

This snippet has a race between checking and creating. Another process could create, delete, or replace the path in between. Perform the intended operation directly, catch the specific exception, and handle it according to the operation's semantics.

For example, to create a file only if absent:

~~~java
try {
    Files.createFile(path);
} catch (FileAlreadyExistsException alreadyExists) {
    // Another process created it; open and verify the existing file.
}
~~~

If a file is mandatory, open it for reading and handle `NoSuchFileException` explicitly. Never silently create an empty file to mask the loss of a critical snapshot or manifest.

## 3. Checking Filesystem Entry Type

A path can point to a regular file, directory, symbolic link, device, or another entry type depending on the filesystem. An existing directory does not mean it is a data file. Check `BasicFileAttributes`.

~~~java
import java.io.IOException;
import java.nio.file.AccessDeniedException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

enum PathState {
    MISSING,
    EMPTY,
    NON_EMPTY,
    SYMBOLIC_LINK,
    NOT_REGULAR_FILE,
    UNREADABLE
}

record PathInspection(PathState state, long size, Object fileKey) {}

static PathInspection inspectPath(Path path) throws IOException {
    final BasicFileAttributes attrs;
    try {
        attrs = Files.readAttributes(
                path, BasicFileAttributes.class, LinkOption.NOFOLLOW_LINKS);
    } catch (NoSuchFileException missing) {
        return new PathInspection(PathState.MISSING, -1, null);
    } catch (AccessDeniedException denied) {
        return new PathInspection(PathState.UNREADABLE, -1, null);
    }

    if (attrs.isSymbolicLink()) {
        return new PathInspection(PathState.SYMBOLIC_LINK,
                attrs.size(), attrs.fileKey());
    }
    if (!attrs.isRegularFile()) {
        return new PathInspection(PathState.NOT_REGULAR_FILE,
                attrs.size(), attrs.fileKey());
    }
    if (attrs.size() == 0) {
        return new PathInspection(PathState.EMPTY, 0, attrs.fileKey());
    }
    return new PathInspection(PathState.NON_EMPTY,
            attrs.size(), attrs.fileKey());
}
~~~

The example intentionally passes `NOFOLLOW_LINKS` to detect symbolic links instead of silently following them. The application must choose a consistent policy: reject symlinks inside the storage root, or resolve links and verify targets stay within allowed storage boundaries. Never mix two approaches between writer and recovery.

To follow symbolic links, read attributes without `NOFOLLOW_LINKS`. A broken symbolic link can cause link-following operations to throw `NoSuchFileException` even though the link entry itself exists. When needing to distinguish them, first read attributes of the link with `NOFOLLOW_LINKS`, then inspect the target per policy.

`fileKey()` can help identify a file object on some providers, but it can return `null` and has no portable format across filesystems. Do not use it as a durable ID across backup/restore or as a substitute for a generation ID in a manifest.

Being able to read attributes does not prove the application can open the file to read bytes. When opening a `FileChannel` or reading bytes, still handle `AccessDeniedException` and `IOException` appropriately; mark a file readable only after the required operation succeeds.

## 4. Empty Files May Be Valid or Invalid

A size of 0 bytes only indicates there are currently no bytes in the file. Its meaning depends on the format contract:

| Format | 0-Byte File |
|---|---|
| Data file whose schema defines 0 records as valid | May be a valid empty dataset |
| Binary format requiring magic, version, and header | Missing header; usually incomplete or invalid |
| Append-only log allowing zero records and no header | May be valid if explicitly specified by format |
| Snapshot requiring metadata, generation, and checksum | Not a valid snapshot |
| Manifest CURRENT | Cannot determine generation; must report error and recover manifest |
| Index with mandatory header and root page | Invalid if 0 bytes |

Therefore, never write a blanket rule that empty files must always be deleted or always reinitialized. Define in the format specification whether an empty file is valid, whether a header is mandatory, and who is permitted to create the initial file.

Even when an empty file is valid, the application must distinguish it from a missing file. Missing may trigger bootstrap; empty may represent an initialized store with zero records yet. The two states can lead to different metadata and backup policies.

## 5. Do Not Use Size as an Integrity Check

Size can detect some anomalies, but it never proves data validity:

- A file with the expected size can still contain bit flips.
- A file larger than expected may contain a partially written final record or trailing garbage.
- A file smaller than minimum size may be truncated.
- An empty file may be valid according to the schema.
- Two files of the same size can belong to different generations.

Validation must rely on structure and metadata: magic, version, length, checksum, sequence, transaction marker, generation ID, and business invariants. If the format has a footer or summary index, verify both the footer and relationships across parts.

## 6. Framing Enables Detecting Partially Written Records

A reader can detect an incomplete record only if the format defines record boundaries. Common approaches:

| Framing | How Boundaries Are Determined | Signs of Partial Write |
|---|---|---|
| Length-prefix | Header contains payload byte count | Missing header, payload, or trailer per length |
| Fixed-size | Every record has fixed size R | Tail has fewer than R bytes |
| Newline-delimited | Every record ends with LF | EOF before final delimiter if format requires delimiter |
| Magic + length + checksum | Header identifies record, length defines payload, checksum verifies | Missing trailing bytes or checksum mismatch |

Binary record example:

~~~text
+----------------+----------------+------------------+----------+
| Header (16 B)  | Payload (N B)  | CRC32 (4 B)      |          |
+----------------+----------------+------------------+----------+
| magic (4 B)    | length (4 B)   | sequence (8 B)   |          |
+----------------+----------------+------------------+----------+
~~~

The reader must bound `length` before allocating payload memory. If a header claims a 2 GB payload while the format allows at most 1 MB, that header is invalid; do not allocate based on an unchecked value.

The checksum must cover the exact specified bytes, usually including both header and payload. CRC detects accidental errors, not intentional tampering. If authentication is needed, use an appropriate MAC or signature.

## 7. Distinguishing a Partial Tail from Mid-File Corruption

For an append-only log, recovery typically reads sequentially and tracks the offset of the last valid record:

- EOF right at a record boundary: complete log.
- Final header missing bytes: partial header.
- Valid header but insufficient payload/trailer: partial tail.
- Final checksum invalid: suspect tail; could be a cut-off write or corruption, requiring a dedicated policy.
- Invalid magic, length, version, or sequence mid-log: corruption.
- Checksum error on a non-final record: mid-log corruption; do not skip automatically.

Example:

~~~text
| Valid Record A  | Valid Record B  | Partial Header C / Missing Payload |
0                 100               200                                 EOF
                                    ^
                                    lastGoodOffset

Replay: [0, lastGoodOffset)
Suspect tail: [lastGoodOffset, fileSize)
~~~

Do not scan ahead for the next magic bytes and resume replay as default recovery. Valid payloads can contain magic patterns; random bytes can also form fake headers. Records after a damaged region may depend on the lost record. Forensic tools may attempt resynchronization to salvage data, but skipped regions must be clearly flagged and never treated automatically as a consistent state.

## 8. Handle Bad Checksums at EOF Conservatively

If the final record has enough bytes yet fails its checksum, you cannot prove with certainty that it was a partial write. The process might have stopped mid-write, or the device returned corrupted data, or another program modified the file.

Some policies:

| Policy | Action |
|---|---|
| Strict | Halt startup, preserve file untouched, report corruption |
| Conditional tail repair | Allowed only for append-only format, writer lock, and defined failure model; quarantine tail then truncate to valid prefix |
| Quarantine | Copy suspect region to a separate file for investigation before modifying main log |
| Restore backup | Restore a verified backup and replay valid log records after backup watermark |

Never automatically truncate every checksum mismatch. In particular, a checksum error in the middle of a log must halt recovery; never silently delete subsequent records or continue replaying.

## 9. Example Scanner Checking Length-Prefix and CRC32

The following example assumes a log using a 16-byte header containing magic, payload length, and sequence; a 4-byte checksum follows the payload. The scanner runs on a stable snapshot of the file: the writer is blocked by a coordinator/lock or the reader reads an immutable segment. It does not replace the application's format specification.

~~~java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.FileChannel;
import java.util.zip.CRC32;

final class LogInspector {
    private static final int MAGIC = 0x4C4F4731; // LOG1
    private static final int HEADER_SIZE = 16;
    private static final int CHECKSUM_SIZE = Integer.BYTES;
    private static final int MAX_PAYLOAD = 1024 * 1024;

    enum State {
        EMPTY,
        COMPLETE,
        PARTIAL_HEADER,
        PARTIAL_PAYLOAD_OR_CHECKSUM,
        TAIL_CHECKSUM_SUSPECT,
        CORRUPT
    }

    record Result(State state, long lastGoodOffset,
                  long recordCount, String detail) {}

    static Result inspect(FileChannel channel) throws IOException {
        long size = channel.size();
        if (size == 0) {
            return new Result(State.EMPTY, 0, 0, "Zero-byte file");
        }

        long offset = 0;
        long lastGood = 0;
        long count = 0;
        long previousSequence = -1;

        while (offset < size) {
            long remaining = size - offset;
            if (remaining < HEADER_SIZE) {
                return new Result(State.PARTIAL_HEADER, lastGood, count,
                        "Incomplete final header");
            }

            byte[] headerBytes = new byte[HEADER_SIZE];
            readFullyAt(channel, ByteBuffer.wrap(headerBytes), offset);
            ByteBuffer header = ByteBuffer.wrap(headerBytes)
                    .order(ByteOrder.BIG_ENDIAN);

            int magic = header.getInt();
            int payloadLength = header.getInt();
            long sequence = header.getLong();

            if (magic != MAGIC) {
                return new Result(State.CORRUPT, lastGood, count,
                        "Invalid magic at offset " + offset);
            }
            if (payloadLength < 0 || payloadLength > MAX_PAYLOAD) {
                return new Result(State.CORRUPT, lastGood, count,
                        "Invalid payload length at offset " + offset);
            }
            if (previousSequence >= 0
                    && sequence != Math.addExact(previousSequence, 1)) {
                return new Result(State.CORRUPT, lastGood, count,
                        "Unexpected sequence at offset " + offset);
            }

            long recordSize = Math.addExact(
                    Math.addExact((long) HEADER_SIZE, payloadLength),
                    CHECKSUM_SIZE);
            if (recordSize > remaining) {
                return new Result(State.PARTIAL_PAYLOAD_OR_CHECKSUM,
                        lastGood, count, "Incomplete final record");
            }

            byte[] payload = new byte[payloadLength];
            readFullyAt(channel, ByteBuffer.wrap(payload),
                    offset + HEADER_SIZE);

            byte[] checksumBytes = new byte[CHECKSUM_SIZE];
            long checksumOffset = offset + HEADER_SIZE + payloadLength;
            readFullyAt(channel, ByteBuffer.wrap(checksumBytes), checksumOffset);

            CRC32 crc = new CRC32();
            crc.update(headerBytes);
            crc.update(payload);
            int actual = (int) crc.getValue();
            int stored = ByteBuffer.wrap(checksumBytes)
                    .order(ByteOrder.BIG_ENDIAN).getInt();

            long recordEnd = offset + recordSize;
            if (actual != stored) {
                if (recordEnd == size) {
                    return new Result(State.TAIL_CHECKSUM_SUSPECT,
                            lastGood, count, "Checksum mismatch at EOF");
                }
                return new Result(State.CORRUPT, lastGood, count,
                        "Checksum mismatch before EOF at offset " + offset);
            }

            previousSequence = sequence;
            count++;
            offset = recordEnd;
            lastGood = offset;
        }

        return new Result(State.COMPLETE, lastGood, count, "All records valid");
    }

    private static void readFullyAt(FileChannel channel, ByteBuffer target,
                                    long position) throws IOException {
        int zeroReads = 0;
        while (target.hasRemaining()) {
            int read = channel.read(target, position);
            if (read < 0) {
                throw new EOFException("File changed or record was truncated");
            }
            if (read == 0) {
                if (++zeroReads > 16) {
                    throw new IOException("Read made no progress");
                }
                Thread.yield();
                continue;
            }
            zeroReads = 0;
            position += read;
        }
    }
}
~~~

The scanner returns `EMPTY` on a 0-byte file, which is not yet a conclusion that empty is valid. The caller must consult the schema: does this log permit having no header? If a header is mandatory, `EMPTY` must be classified as invalid/incomplete per the format contract.

The example uses contiguous sequences for illustration. If the protocol allows intentional gaps, replace the sequence check with rules involving skip markers or corresponding metadata. If magic/length is corrupted on the last record, the example classifies it as `CORRUPT` rather than assuming a partial tail; this is a conservative choice because there is no firm proof the record was merely truncated.

## 10. Detecting File Changes During Inspection

Reading attributes once and opening a channel once do not create a snapshot. Between those two steps, the file may be replaced, truncated, or appended to. Even after opening the channel, another writer can still modify the same file.

Protections:

- Use a writer/read coordinator to block modifications during scanning.
- Use a stable lock file and `FileLock` under an inter-process protocol; all writers must obey the advisory lock.
- Read sealed immutable segments.
- Pin generations/manifests and prevent deletion while readers are active.
- Record size/file identity at the start and re-check at the end; if changed, return `UNSTABLE` and rescan.

Never rely on calling `Files.size()` first and reading afterward without synchronization. File size can change between the two steps. With `FileChannel`, positional reads avoid mutating a shared channel position across threads, but do not stop writers from modifying bytes.

In the illustrative scanner, an `EOFException` while reading a record already calculated to have enough bytes indicates the file was truncated after reading the initial size. The caller should re-check size/generation under the same protocol; if the source changed, return `UNSTABLE` and rescan rather than concluding it is a partial tail of a stable snapshot.

If a channel is already open to an old file object and the path is atomically replaced, the channel may continue reading the old file object while the path points to the new file. This is why generation pinning and a stable lock file matter during snapshots or compaction.

## 11. Distinguishing Missing Files from Broken Symbolic Links

Symbolic links introduce another easily confused case:

- Link entry does not exist: path is genuinely missing.
- Link entry exists but target does not exist: broken symlink.
- Link entry exists and target is a valid file.
- Link points outside the storage root or to a disallowed location.

If policy forbids symbolic links, read attributes with `NOFOLLOW_LINKS` and reject link entries. If policy allows them, resolve the target in a controlled manner and verify the target stays inside the root without traversing outside the data area.

Do not merely check whether the path string starts with the storage root and conclude it is safe. Path traversal and symbolic links can cause the actual target to reside outside the root. For existing files, `toRealPath()` can help resolve the path; for non-existent files, resolve the existing parent portion per policy. Canonicalization does not replace permission checks and file-identity checks under races.

## 12. Recovery for Missing Files

When a required file does not exist, first determine its role:

| Missing File Type | Question to Answer | Possible Appropriate Action |
|---|---|---|
| New data file on first init | Does the module allow bootstrapping? | Create initial structure per format |
| Current snapshot | Does a previous generation/backup exist? | Restore a verified snapshot |
| Manifest CURRENT | Is there a backup manifest or commit journal? | Select generation per recovery protocol |
| Derived index | Can it be rebuilt from the data log? | Rebuild index and verify watermark |
| Lock file | Is this a stable lock file or a data file? | Create per protocol if no process holds it; never delete/replace arbitrarily |
| Segment belonging to manifest | Is the missing segment backed up/archived? | Stop serving that generation and restore/rebuild |

Never automatically create an empty file on every `NoSuchFileException`. If the manifest points to a required segment that is missing, creating an empty file with that name makes storage look complete while data has actually been lost.

## 13. Recovery for Empty Files

When file size is 0:

1. Check whether the format permits a zero-byte representation.
2. Check whether the file is a manifest, snapshot, index, or log requiring a header.
3. Check generation metadata and bootstrap state.
4. If empty is valid, open according to format semantics.
5. If empty is invalid, preserve the file untouched, record its size and timestamp, then quarantine/restore per policy.

Never overwrite an empty file with a new header without knowing whether it is empty from initialization or from a crash between truncate and rewrite. With safe replacement, the current file should be replaced by a completed temp file; never truncate the live file first and then write new content.

## 14. Recovery for Partially Written Files

For framed append-only logs, the typical procedure is:

1. Acquire an exclusive recovery lock and prevent writers from appending.
2. Snapshot the file size or pin an immutable segment.
3. Scan from the beginning, verifying each record.
4. Advance `lastGoodOffset` only after a record is complete and its checksum is valid.
5. If a partial header/payload/checksum is encountered at EOF, stop at the valid prefix.
6. If policy permits, copy the suspect tail to quarantine.
7. Truncate to `lastGoodOffset`.
8. Call `force(true)` and re-inspect the log.
9. Determine the last committed sequence before allowing the writer to resume.

Do not truncate if corruption appears mid-log. Do not discard the suspect tail before preserving evidence if audit policy requires it. If the log supports multi-record transactions, use `lastCommittedOffset` rather than only `lastGoodOffset` so half a transaction is never replayed.

## 15. Recovery for Corrupted Files

Corruption can include:

- Unsupported magic or version.
- Negative, out-of-bounds, or overflowing length.
- Checksum mismatch.
- Duplicate, regressive, or disallowed gap in sequence.
- Index pointer past EOF or pointing to the wrong key.
- Manifest referencing a non-existent generation/segment.
- Snapshot with valid checksum yet broken business invariants.

Conservative procedure:

1. Stop writers and prevent readers from using untrusted data.
2. Keep the original untouched; if needed, copy to quarantine.
3. Record path, generation, size, file identity if available, error offset, and error type.
4. Inspect backups and authoritative data sources.
5. Restore a verified backup or rebuild derived data.
6. Replay logs after the backup watermark if protocol permits.
7. Verify checksums, sequences, indexes, and invariants before serving.

Never repair bad bytes by guessing values. If data salvage is needed, use a dedicated forensic tool and mark the recovered portion as incomplete.

## 16. Safe File Writing to Reduce Partial Writes

For snapshots, manifests, or indexes replaced as a whole, the common pattern is writing to a temp file in the same directory, forcing, and then publishing:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

static void writeReplace(Path target, byte[] bytes) throws IOException {
    Path parent = target.toAbsolutePath().getParent();
    Files.createDirectories(parent);
    Path temp = Files.createTempFile(parent, target.getFileName().toString(),
            ".tmp");

    boolean published = false;
    try {
        try (FileChannel channel = FileChannel.open(
                temp, StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            ByteBuffer buffer = ByteBuffer.wrap(bytes);
            while (buffer.hasRemaining()) {
                channel.write(buffer);
            }
            channel.force(true);
        }

        try {
            Files.move(temp, target,
                    StandardCopyOption.ATOMIC_MOVE,
                    StandardCopyOption.REPLACE_EXISTING);
        } catch (AtomicMoveNotSupportedException unsupported) {
            throw new IOException(
                    "Atomic replacement is required by this storage policy",
                    unsupported);
        }
        published = true;
    } finally {
        if (!published) {
            Files.deleteIfExists(temp);
        }
    }
}
~~~

The example requires atomic move; if the provider does not support it, it fails so the caller can take a designed fallback instead of silently falling back to a non-atomic operation. When `ATOMIC_MOVE` is specified, other options are ignored per the API contract; if `target` already exists, whether the provider replaces or fails is implementation-dependent. Therefore, replacement semantics must be tested on the target filesystem, especially for manifest `CURRENT`. The temp file should reside on the same filesystem/directory as the target to maximize atomic move support. After publication, directory entry durability still depends on filesystem and platform; Java provides no portable directory fsync across all systems.

For append-only logs, the entire file cannot be replaced on every append. The writer needs framing, partial-write loops, checksums, locks, and force at commit boundaries. If a record is cut off at the tail, recovery can identify it from the format.

## 17. Flush Does Not Equal Durability

The following operations have distinct meanings:

- Writing to a `ByteBuffer` or stream buffer updates only application memory.
- `flush()` pushes data out of application buffers to the underlying I/O layer, without guaranteeing persistence on durable media.
- `FileChannel.force(true)` requests syncing file contents and metadata per the Java/provider contract.
- `FileDescriptor.sync()` provides a similar sync request for a descriptor.
- Atomic move replaces a name/entry in one atomic step if supported by the filesystem, but does not by itself ensure directory metadata is durable across power loss.

Force policy must match the commit contract: force per record, per batch, or periodically. If a caller receives an ACK before data reaches the promised durability level, a crash can lose a record even though the application previously reported success.

## 18. Checking Header, Version, and Schema

A file can have sufficient bytes yet be unreadable due to an incompatible format version. Readers should check:

1. Magic or file signature.
2. Format version.
3. Header length and byte order.
4. Payload schema version.
5. Length and record count bounds.
6. Checksum/header checksum.
7. Generation ID, log ID, or partition ID.
8. Sequence and transaction boundaries.

If the version is newer and unrecognized by the application, do not automatically treat it as corruption and do not rewrite it to an older version. It may be a valid file created by a newer release. Return an unsupported-format error and require a compatible application version or a supported migration.

## 19. Checking Business Invariants

A valid checksum only proves bytes match the stored checksum; it does not prove business validity. For example:

- Account balances must not be negative per system invariants.
- Two records share a primary key with invalid sequences.
- Manifest points to an index of a different generation than the data segment.
- Snapshot checkpoint is ahead of the log watermark without compaction metadata.
- A transaction has a BEGIN without a COMMIT.
- An index entry points to a record with a different key.

After parsing succeeds, recovery must verify critical invariants before publishing state. Not every invariant can be checked in full on every startup; you can combine page/checksum validation, periodic audit scans, and rebuild tests.

## 20. Quarantine and Preserving Evidence

Quarantine preserves suspicious files or byte regions for investigation. A procedure should record:

- Original filename and generation.
- Size and time of discovery.
- Error starting offset and `lastGoodOffset`.
- Error type: missing, empty, partial tail, checksum mismatch, invalid header, or schema error.
- Quarantine copy and the copy's checksum.
- Recovery action taken.

Do not overwrite the original before preserving evidence if the data is important or requires auditing. Quarantine must reside on storage with adequate capacity and appropriate permissions. If copying fails, do not report that data has been preserved.

## 21. Backup and Restore

Backups must be verified by reading metadata and checksums, not merely checking file existence. A usable backup must contain all components:

- Required snapshot/data files.
- Manifest or generation metadata.
- Index if non-rebuildable, or source data to rebuild it.
- Sequence/checkpoint to know where replay begins.
- Compatible schema/version.
- Required log segments after the snapshot watermark.

Restore must select a consistent point: snapshot at sequence S plus committed logs after S up to the target watermark. Never mix a snapshot from one generation with an index or manifest from another.

Periodically run restore drills on an isolated copy. An untested backup is merely a collection of files not yet proven restorable.

## 22. Recovery Decision Matrix

| Inspection Result | Auto-Initialize? | Auto-Truncate? | Action |
|---|---|---|---|
| MISSING, optional file | Possible, per schema | N/A | Log and create when permitted |
| MISSING, mandatory manifest/snapshot | No | No | Restore/rebuild from authoritative source |
| EMPTY, schema allows empty | Not needed | No | Open as valid empty state |
| EMPTY, header mandatory | No | No | Quarantine/restore or report incomplete |
| PARTIAL tail in append log | Do not create new file | Only per policy and lock | Replay valid prefix, retain suspect tail |
| Bad checksum at EOF | No | Only if policy permits | Quarantine/strict failure |
| Mid-file corruption | No | Never automatic | Halt, preserve evidence, restore/rebuild |
| UNREADABLE/permission denied | No | No | Fix permissions/mount/config, do not alter data |
| Unsupported version | No | No | Use compatible reader version or migration |

Final decisions must be based on file role and format contract. Log files, snapshots, indexes, and manifests do not share the same recovery policy.

## 23. Testing File Classification

Create fixtures for all cases:

| Fixture | Expected Result |
|---|---|
| Non-existent path | MISSING |
| Non-existent parent directory | MISSING or path error per API; do not auto-bootstrap mandatory files |
| 0-byte regular file | EMPTY, then check format |
| Directory at file path | NOT_REGULAR_FILE |
| Valid symlink | SYMBOLIC_LINK or valid target per policy |
| Broken symlink | Distinguish link entry vs missing target |
| No read permission | UNREADABLE/AccessDeniedException |
| Final header missing 1 byte | PARTIAL_HEADER |
| Complete header, incomplete payload | PARTIAL_PAYLOAD |
| Complete payload, incomplete checksum | PARTIAL_CHECKSUM |
| Bad checksum on final record | TAIL_CHECKSUM_SUSPECT |
| Bad checksum on middle record | CORRUPT |
| Invalid magic or length | CORRUPT |
| Disallowed sequence gap | CORRUPT or gap per policy |
| Unsupported version | UNSUPPORTED_FORMAT |
| File modified during scan | UNSTABLE, rescan under snapshot/lock |

For small records, generate fixtures by writing a complete record and truncating at each offset within header, payload, and checksum. Write separate tests for append logs and snapshots since the two formats may define different semantics for empty files.

## 24. Practical Crash Testing

A child JVM can be terminated abruptly mid-write to test process crash and recovery logic. However, killing a process does not flush away kernel page cache; it does not represent an OS crash or power loss.

To test higher levels of durability, use a VM or test environment capable of abrupt reset. Test on the target filesystem/provider because force, atomic move, file lock, and caching behaviors vary.

After restart, verify:

- Files are classified accurately.
- Only the valid prefix is replayed.
- Uncommitted records do not mutate state.
- Checkpoints do not advance ahead of forced data.
- Manifest and generation match.
- Re-running recovery neither loses nor duplicates data.
- Writers resume only after recovery finishes.

## 25. Observability and Operations

Every recovery run should log:

- Path or logical file ID.
- File kind: missing, empty, non-empty, non-regular, or symbolic link.
- File size and `fileKey` if provided by the provider.
- Generation, format version, and last valid sequence.
- Error offset and `lastGoodOffset`.
- Number of verified records.
- Recovery action: bootstrap, replay, quarantine, truncate, restore, or rebuild.
- Force/publish outcome and any errors raised.
- Recovery duration.

Do not log sensitive payloads in operational logs. If missing/empty/partial errors occur frequently, investigate shutdown paths, force policy, writer concurrency, volume mounts, and disk capacity rather than merely auto-repairing files.

## 26. Design Checklist

Before taking recovery to production, confirm:

- Missing and unreadable are distinguished via appropriate exceptions.
- Symbolic links have an explicit policy.
- Empty files are evaluated against the format contract.
- File size is never used as sole proof of integrity.
- Every record has unambiguous framing.
- Lengths are bounded before allocation.
- Checksums cover exact specified bytes.
- Readers distinguish partial tails from mid-file corruption.
- `lastGoodOffset` advances only after a record is verified.
- Multi-record transactions have `lastCommittedOffset`/commit markers.
- Recovery scans run under a lock or stable snapshot.
- Truncation occurs only under an exclusive recovery protocol.
- Mid-file corruption is preserved and reported as an error.
- Snapshots/manifests are written via temp, force, and provider-appropriate publish.
- Backups have generation, sequence, and metadata sufficient to restore.
- Restore drills and crash tests exist on the target filesystem.

Distinguishing missing, empty, corrupted, and partially written files is the first step toward reliable recovery. Path metadata and exceptions reveal what object the filesystem presents; framing, checksums, sequences, and invariants establish how far contents can be trusted. Missing files require checking authoritative sources before bootstrapping, empty files must follow the format contract, partial tails may be repaired only under append-only protocol rules, and mid-file corruption requires halting and preserving evidence. When writers and readers share locks, generations, and durability rules, applications recover in a controlled way without turning access errors into data loss or silently ignoring corruption.
