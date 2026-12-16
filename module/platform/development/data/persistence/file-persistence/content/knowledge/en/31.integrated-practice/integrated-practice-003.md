# Updating a Record While Preserving the Old Version on Write Failure

## Practice Objective

This lab builds a record update workflow on a filesystem with the following requirement: if preparing the new data fails, readers can still read the old version. Learners integrate techniques covered in the DATA_PERSISTENCE_FILE_PERSISTENCE module: `Path` and `Files`, record envelopes, checksums, `FileChannel.force`, atomic moves, inter-process locking, revisions, crash recovery, backups, and fault-injection testing.

We will store each revision as an immutable file. A `CURRENT` pointer file identifies the active revision. On update, the repository writes the new version file on the same filesystem, forces and verifies its contents, and only then replaces `CURRENT` with a new pointer. Publishing the pointer is the commit point. Old versions are retained for a retention window or while readers still hold pins.

This organization clearly distinguishes two states: new data has been prepared but is not yet active; and new data has been successfully published. If a failure occurs before the commit point, `CURRENT` still points to the old version. If the process crashes after commit but before returning a response, recovery reads `CURRENT` to determine whether the update committed.

The lab covers:

- Designing object directory and version file layouts.
- Defining the record envelope and `CURRENT` pointer.
- Reading the current record and verifying integrity.
- Checking `expectedRevision` under a lock.
- Writing a new version to temp, forcing, and verifying.
- Publishing the version and `CURRENT` in order.
- Preserving the old version when write/verify/publish fails.
- Classifying pre-commit failures, post-commit failures, and indeterminate states.
- Injecting faults at each point and checking recovery.
- Testing concurrency, crashes, and durability.
- Building an operations and scaling checklist.

The Java examples use Java 11 or newer. Some semantics of atomic replacement and directory durability depend on the filesystem provider; they must be verified in the deployment environment.

## 1. The Problem to Solve

Suppose an object has a fixed ID and is currently at revision 12. A request wants to update the payload to revision 13. If code opens the active file with `TRUNCATE_EXISTING` and writes the new data, readers may encounter an empty file or a partially written new payload on disk full, process crash, or I/O error.

Lab requirements:

1. Revision 12 remains readable while revision 13 is being created.
2. Readers never see revision 13 before the new file is complete.
3. If serialization, write, force, or verification fails, revision 12 remains active.
4. Only one writer may decide the next revision at a time.
5. Readers read the pointer once and use the exact selected version.
6. After a crash, the repository can determine whether the update committed.
7. Old revisions are not deleted before readers and rollback policy permit.

## 2. Design with Immutable Versions and a CURRENT Pointer

Layout for one object:

~~~text
repository/
  objects/
    7a/
      7a4c...object-id/
        CURRENT
        versions/
          rev-0000000000000012-<version-id>.rec
          rev-0000000000000013-<version-id>.rec
        temp/
  locks/
    <object-id>.lck
~~~

- `CURRENT` stores the revision, version ID, and digest of the active record.
- `versions` contains complete records, never modified in place.
- `temp` contains files being built; readers never scan this directory.
- `locks` holds stable lock files, separated from version files.
- Old versions are retained for pinned readers and the rollback window.

Object IDs are validated before constructing paths. Version IDs are repository-generated UUIDs, never taken from requests.

## 3. Update Commit Point

~~~text
Read CURRENT revision 12
          |
          v
Validate expectedRevision = 12
          |
          v
Serialize revision 13
          |
          v
Write temp version file
          |
          v
force(true) + verify checksum
          |
          v
Atomic move temp -> immutable version 13
          |
          v
Write temp CURRENT pointing to version 13
          |
          v
force(true) + verify pointer
          |
          v
Atomic replace CURRENT  <--- COMMIT POINT
          |
          v
Return revision 13
~~~

Before the commit point, new readers still select revision 12. After the commit point, new readers select revision 13. Version 12 remains present so existing readers can continue reading and to enable policy-driven rollback.

Atomic replacement of `CURRENT` must be supported and tested on the target provider. If the provider does not satisfy the contract, the repository must refuse deployment or use another explicitly designed publication mechanism; never fall back to copy/delete.

## 4. Why Write the Version Before the Pointer?

If the pointer were published before the version file is complete, a reader could select a nonexistent or partial file. Therefore, the mandatory order is:

1. Write the version file.
2. `force` the version file.
3. Verify the version file.
4. Publish the immutable version filename.
5. Write and `force` the temporary pointer.
6. Atomically replace `CURRENT`.

If a crash occurs after step 4 but before step 6, the new version is an inactive orphan. `CURRENT` still points to the old version. Orphans can be detected and cleaned up after checking task state.

## 5. Failure Boundaries and Update States

| Failure Point | Expected State |
|---|---|
| Serialization fails | Old `CURRENT` |
| Creating temp fails | Old `CURRENT` |
| Writing temp version fails | Old `CURRENT`; partial temp |
| Forcing version fails | Old `CURRENT`; partial temp |
| Checksum verification fails | Old `CURRENT` |
| Installing version fails | Old `CURRENT`; possible orphan |
| Writing temp pointer fails | Old `CURRENT`; new version inactive |
| Forcing pointer fails | Old `CURRENT`; temp pointer unpublished |
| Atomic replace `CURRENT` succeeds | New revision active |
| Crash after replace, before response | Must read `CURRENT` to determine commit |
| Move outcome indeterminate | Reconcile `CURRENT` under lock; do not guess |

Not every `IOException` proves an operation did not happen. When an error occurs right around the atomic move, state may need to be re-read from durable metadata to classify the outcome.

## 6. Record Envelope

A record needs a header that can be validated before decoding the payload:

~~~text
magic             4 bytes
formatVersion     4 bytes
revision          8 bytes
payloadLength     4 bytes
payload           payloadLength bytes
sha256            32 bytes
~~~

The digest covers magic, format version, revision, payload length, and payload. `CURRENT` also stores the digest of the entire record bytes. These two layers verify both that the pointer references the right version and that the record framing is valid.

The payload limit in this lab is 16 MiB to keep examples simple. Production systems must choose limits based on workload and validate all lengths before allocating.

## 7. Pointer Format

`CURRENT` is a fixed-size binary record:

~~~text
magic             4 bytes
pointerVersion    4 bytes
revision          8 bytes
versionUuid       16 bytes
recordSha256      32 bytes
~~~

Total 64 bytes. The version filename is computed from revision and UUID rather than taking an arbitrary path from the pointer. Example:

~~~text
rev-0000000000000013-8d4b...uuid.rec
~~~

Readers parse the pointer, verify magic/version/revision, construct the filename by rule, open the version file, and verify the digest. If `CURRENT` is invalid, report corruption/recovery-required; never automatically pick the file with the highest revision.

## 8. Object ID and Path Mapping

Use a UUID as the object ID. Strip hyphens to form 32 lowercase hex characters; use the first two characters as a shard:

~~~java
import java.nio.file.Path;
import java.util.UUID;

static Path objectDirectory(Path objectsRoot, UUID id) {
    String hex = id.toString().replace("-", "");
    return objectsRoot.resolve(hex.substring(0, 2)).resolve(hex);
}
~~~

Never accept raw paths from callers. The repository validates the UUID, resolves beneath the configured root, and protects ancestor directories from unauthorized modification. `normalize` only checks lexical paths; it does not eliminate symlink races.

## 9. Creating Object Directories

When creating an object for the first time, create the shard directory, object directory, `versions`, and `temp`. Verify the object directory is not a policy-violating symlink and resides under the repository root. For services running in multi-user environments, parent directory permissions must prevent untrusted users from swapping directories between check and open.

Lock files should be created in a stable `locks` root. Never delete lock files while the repository is active.

## 10. SHA-256 Hashing

~~~java
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

static byte[] sha256(byte[] bytes) {
    try {
        return MessageDigest.getInstance("SHA-256").digest(bytes);
    } catch (NoSuchAlgorithmException e) {
        throw new AssertionError("SHA-256 missing in runtime", e);
    }
}
~~~

SHA-256 detects altered bytes if the reference digest is protected. It does not authenticate the file's creator. If an attacker can modify both the record and `CURRENT`, use a MAC/signature or metadata protected by separate permissions and keys.

## 11. Bounded Record Encoding and Overflow Checking

~~~java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.Arrays;

static final int RECORD_MAGIC = 0x46505231;
static final int RECORD_FORMAT = 1;
static final int MAX_PAYLOAD = 16 * 1024 * 1024;
static final int DIGEST_LENGTH = 32;
static final int RECORD_HEADER = 4 + 4 + 8 + 4;

static byte[] encodeRecord(long revision, byte[] payload) {
    if (revision < 1 || payload == null || payload.length > MAX_PAYLOAD) {
        throw new IllegalArgumentException("Invalid record input");
    }

    final int bodyLength;
    try {
        bodyLength = Math.addExact(RECORD_HEADER, payload.length);
    } catch (ArithmeticException overflow) {
        throw new IllegalArgumentException("Record too large", overflow);
    }

    ByteBuffer body = ByteBuffer.allocate(bodyLength)
        .order(ByteOrder.BIG_ENDIAN);

    body.putInt(RECORD_MAGIC);
    body.putInt(RECORD_FORMAT);
    body.putLong(revision);
    body.putInt(payload.length);
    body.put(payload);

    byte[] bodyBytes = body.array();
    byte[] digest = sha256(bodyBytes);

    ByteBuffer result = ByteBuffer.allocate(
        Math.addExact(bodyBytes.length, digest.length)
    );
    result.put(bodyBytes);
    result.put(digest);
    return result.array();
}
~~~

Never cast a length from an untrusted file to `int` before checking bounds. In production formats, use `long` to validate size, header fields, and payload limits before allocating buffers.

## 12. Decoding and Verifying Records

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.security.MessageDigest;
import java.util.Arrays;

static byte[] decodeRecord(byte[] encoded, long expectedRevision)
        throws IOException {

    if (encoded == null
            || encoded.length < RECORD_HEADER + DIGEST_LENGTH
            || encoded.length > RECORD_HEADER + MAX_PAYLOAD + DIGEST_LENGTH) {
        throw new IOException("Invalid record size");
    }

    int bodyLength = encoded.length - DIGEST_LENGTH;
    byte[] body = Arrays.copyOfRange(encoded, 0, bodyLength);
    byte[] storedDigest = Arrays.copyOfRange(
        encoded, bodyLength, encoded.length
    );

    if (!MessageDigest.isEqual(storedDigest, sha256(body))) {
        throw new IOException("Record checksum mismatch");
    }

    ByteBuffer input = ByteBuffer.wrap(body).order(ByteOrder.BIG_ENDIAN);
    int magic = input.getInt();
    int format = input.getInt();
    long revision = input.getLong();
    int payloadLength = input.getInt();

    if (magic != RECORD_MAGIC || format != RECORD_FORMAT) {
        throw new IOException("Unsupported record format");
    }
    if (revision != expectedRevision || revision < 1) {
        throw new IOException("Record revision mismatch");
    }
    if (payloadLength < 0 || payloadLength > MAX_PAYLOAD
            || payloadLength != input.remaining()) {
        throw new IOException("Invalid payload length");
    }

    byte[] payload = new byte[payloadLength];
    input.get(payload);
    return payload;
}
~~~

The parser verifies the checksum before returning the payload, then validates format, revision, and length. Production code should separate `CorruptRecord` and `UnsupportedVersion` so operators know whether repair or a reader upgrade is needed.

## 13. Pointer Data Structure

~~~java
import java.util.UUID;

final class CurrentPointer {
    final long revision;
    final UUID versionId;
    private final byte[] recordDigest;

    CurrentPointer(long revision, UUID versionId, byte[] recordDigest) {
        if (revision < 1 || versionId == null
                || recordDigest == null || recordDigest.length != 32) {
            throw new IllegalArgumentException("Invalid pointer");
        }
        this.revision = revision;
        this.versionId = versionId;
        this.recordDigest = recordDigest.clone();
    }

    byte[] recordDigest() {
        return recordDigest.clone();
    }
}
~~~

Clone the digest so callers cannot mutate pointer contents after construction. When comparing pointers, compare revision, version ID, and digest; do not compare revision alone.

## 14. Fixed 64-Byte Pointer Encoding

~~~java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.util.UUID;

static final int POINTER_MAGIC = 0x46504331;
static final int POINTER_FORMAT = 1;
static final int POINTER_BYTES = 64;

static byte[] encodePointer(CurrentPointer pointer) {
    ByteBuffer output = ByteBuffer.allocate(POINTER_BYTES)
        .order(ByteOrder.BIG_ENDIAN);

    output.putInt(POINTER_MAGIC);
    output.putInt(POINTER_FORMAT);
    output.putLong(pointer.revision);
    output.putLong(pointer.versionId.getMostSignificantBits());
    output.putLong(pointer.versionId.getLeastSignificantBits());
    output.put(pointer.recordDigest());
    return output.array();
}

static CurrentPointer decodePointer(byte[] bytes) throws IOException {
    if (bytes == null || bytes.length != POINTER_BYTES) {
        throw new IOException("Invalid CURRENT length");
    }

    ByteBuffer input = ByteBuffer.wrap(bytes).order(ByteOrder.BIG_ENDIAN);
    if (input.getInt() != POINTER_MAGIC
            || input.getInt() != POINTER_FORMAT) {
        throw new IOException("Invalid CURRENT format");
    }

    long revision = input.getLong();
    UUID versionId = new UUID(input.getLong(), input.getLong());
    byte[] digest = new byte[32];
    input.get(digest);

    if (revision < 1) {
        throw new IOException("Invalid CURRENT revision");
    }
    return new CurrentPointer(revision, versionId, digest);
}
~~~

This is a fixed sample format. If the layout changes, increment the pointer format version and keep a compatible reader during migration.

## 15. Deriving the Version Filename from Validated Metadata

~~~java
import java.util.Locale;

static String versionFileName(CurrentPointer pointer) {
    return String.format(
        Locale.ROOT,
        "rev-%020d-%s.rec",
        pointer.revision,
        pointer.versionId
    );
}
~~~

The filename is built from a positive `long` revision and a `UUID`. Readers never take arbitrary path strings from `CURRENT`. If another pointer format includes a filename field, enforce a strict grammar and forbid separators, absolute paths, dot components, and reserved names.

## 16. Bounded File Reads

~~~java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.LinkOption;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static byte[] readBounded(Path path, int maxBytes) throws IOException {
    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.READ,
            LinkOption.NOFOLLOW_LINKS)) {

        long size = channel.size();
        if (size < 0 || size > maxBytes) {
            throw new IOException("File exceeds read limit");
        }

        ByteBuffer buffer = ByteBuffer.allocate((int) size);
        while (buffer.hasRemaining()) {
            int count = channel.read(buffer);
            if (count < 0) {
                throw new EOFException("Unexpected early EOF");
            }
            if (count == 0) {
                throw new IOException("File read made no progress");
            }
        }
        return buffer.array();
    }
}
~~~

Version files are immutable after publication, so their size does not change under the protocol. Directories and files must be protected from untrusted processes; `NOFOLLOW_LINKS` does not protect all ancestor path components from TOCTOU races.

## 17. Reading CURRENT and the Active Version

Readers:

1. Read `CURRENT` once.
2. Decode the pointer and validate revision/version ID.
3. Derive the version filename from the pointer.
4. Read the version file with a size bound.
5. Compare the whole-file SHA-256 against the pointer digest.
6. Decode the record and verify the revision matches.
7. Return the payload along with the revision.

Never re-read `CURRENT` midway through a request. Old versions must be preserved for readers that selected an older pointer. This lab does not implement garbage collection; do not delete old versions while readers may still be using them.

## 18. Verifying the Whole-Record Digest

~~~java
static void verifyPointerRecord(
        CurrentPointer pointer,
        byte[] encodedRecord) throws IOException {

    byte[] actual = sha256(encodedRecord);
    if (!MessageDigest.isEqual(pointer.recordDigest(), actual)) {
        throw new IOException("CURRENT points to a record with an invalid digest");
    }

    decodeRecord(encodedRecord, pointer.revision);
}
~~~

The pointer digest and internal record checksum serve complementary purposes. The pointer digest confirms the pointer references the exact bytes; the record checksum verifies the record's framing and payload.

## 19. Writing and Forcing Temp Files

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeForced(Path temp, byte[] bytes) throws IOException {
    try (FileChannel channel = FileChannel.open(
            temp,
            StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING)) {

        ByteBuffer buffer = ByteBuffer.wrap(bytes);
        while (buffer.hasRemaining()) {
            int written = channel.write(buffer);
            if (written <= 0) {
                throw new IOException("File write made no progress");
            }
        }
        channel.force(true);
    }
}
~~~

The temp file is pre-created via `Files.createTempFile` in the target directory. After `force`, close the channel before moving. `force(true)` requests forcing file contents and metadata per provider capabilities; it does not guarantee by itself that the directory entry after rename is durable on all filesystems.

## 20. Installing the Immutable Version File

The version target has a fresh UUID and must not exist. Create temp in the `versions` directory, write/force/verify, then atomically move to the final version name.

~~~java
import java.io.IOException;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

static void installVersion(Path temp, Path versionTarget)
        throws IOException {
    try {
        Files.move(temp, versionTarget, StandardCopyOption.ATOMIC_MOVE);
    } catch (AtomicMoveNotSupportedException e) {
        throw new IOException("Atomic version install is not supported", e);
    }
}
~~~

Do not use `REPLACE_EXISTING` for a unique version target. If the target already exists, treat it as a collision or a state requiring reconciliation; never silently overwrite an immutable version.

## 21. Publishing CURRENT

The pointer temp file must reside in the same directory as `CURRENT` to enable atomic replacement on the same filesystem:

~~~java
static void publishCurrent(
        Path objectDirectory,
        Path currentPath,
        byte[] pointerBytes) throws IOException {

    Path temp = Files.createTempFile(
        objectDirectory, ".CURRENT-", ".tmp"
    );
    boolean moved = false;

    try {
        writeForced(temp, pointerBytes);
        decodePointer(readBounded(temp, POINTER_BYTES));

        try {
            Files.move(
                temp,
                currentPath,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING
            );
        } catch (AtomicMoveNotSupportedException e) {
            throw new IOException("Atomic CURRENT replacement is not supported", e);
        }

        moved = true;
    } finally {
        if (!moved) {
            Files.deleteIfExists(temp);
        }
    }
}
~~~

The behavior of `ATOMIC_MOVE` when the target already exists depends on the provider; some providers may not perform replacement as desired. You must run integration tests on the target filesystem. If the provider does not meet the contract, do not claim the update is safe based solely on this code.

## 22. Preparing a New Update

When starting an update from revision 12 to 13:

1. Acquire the object lock.
2. Read `CURRENT`.
3. Read and verify the current version.
4. Compare `expectedRevision` with the pointer revision.
5. Compute the next revision with `Math.addExact`.
6. Serialize payload and record envelope.
7. Generate a new version UUID.
8. Compute the whole-record digest.
9. Prepare the version target and candidate pointer.

If `expectedRevision` does not match, return Conflict without creating new files. The revision check must happen inside the lock.

## 23. Writing the New Version Before Replacing CURRENT

Write the record bytes into a temp file in `versions`. After write, force, and close, read back the temp file and verify its checksum and revision. If verification fails, do not install the version.

After verification, move temp to the immutable version target. From this point, the new version exists on disk but is inactive. If a crash occurs, `CURRENT` still points to the old version.

Never write the new version directly at its final name using `CREATE`/`TRUNCATE`. Readers or recovery could observe a final filename containing incomplete bytes.

## 24. Creating the Candidate Pointer

Create `CurrentPointer` with:

- The new revision.
- The new version UUID.
- SHA-256 of the entire record bytes.

Encode the pointer, write to a temp file in the object directory, `force`, and decode it back to verify. Only after the temp pointer is valid should you attempt the atomic replacement of `CURRENT`.

If writing the temp pointer fails, the new version is inactive. Preserve the old `CURRENT` and let the orphan version be cleaned up later by an identity-tracked cleanup task.

## 25. Commit and Return Outcome

Atomically replacing `CURRENT` is the visibility commit point. Once the move returns success, the update is published. New readers reading `CURRENT` select the new version; readers that already read the old pointer continue reading the old version.

Do not delete old versions in the update path. Cleanup is a separate task that must respect reader pins, backups, rollbacks, and retention.

If an error occurs after the commit point but before returning a response, the client may not know whether the update succeeded. Use an operation ID/idempotency key or let the client read back the revision to resolve the outcome.

## 26. Reconciling When Atomic Move Throws IOException

An `IOException` around the pointer move does not always prove `CURRENT` remained unchanged. Under the same object lock:

1. Re-read `CURRENT`.
2. If the pointer matches the new candidate, treat the update as committed.
3. If the pointer still matches the old pointer, treat the update as uncommitted and return the original error.
4. If `CURRENT` is unreadable or points to another state, transition to `RecoveryRequired`.
5. Retain both old and new versions until reconciliation finishes.

Never delete the new version immediately in the `catch` block. If the move actually committed despite an exception being reported, deleting the version would leave `CURRENT` pointing to a missing file.

## 27. Update Orchestration Skeleton

~~~java
interface FailureInjector {
    void hit(String point) throws IOException;
}

static void updateUnderLock(
        Path objectDirectory,
        Path versionsDirectory,
        Path currentPath,
        long expectedRevision,
        byte[] newPayload,
        FailureInjector faults) throws IOException {

    CurrentPointer oldPointer = decodePointer(
        readBounded(currentPath, POINTER_BYTES)
    );

    byte[] oldBytes = readBounded(
        versionsDirectory.resolve(versionFileName(oldPointer)),
        RECORD_HEADER + MAX_PAYLOAD + DIGEST_LENGTH
    );
    verifyPointerRecord(oldPointer, oldBytes);

    if (oldPointer.revision != expectedRevision) {
        throw new IOException("Revision conflict");
    }

    final long nextRevision;
    try {
        nextRevision = Math.addExact(oldPointer.revision, 1L);
    } catch (ArithmeticException overflow) {
        throw new IOException("Revision exhausted", overflow);
    }

    byte[] newRecord = encodeRecord(nextRevision, newPayload);
    byte[] newDigest = sha256(newRecord);
    UUID versionId = UUID.randomUUID();

    CurrentPointer candidate =
        new CurrentPointer(nextRevision, versionId, newDigest);

    String versionName = versionFileName(candidate);
    Path versionTarget = versionsDirectory.resolve(versionName);
    Path versionTemp = Files.createTempFile(
        versionsDirectory, ".version-", ".tmp"
    );
    Path pointerTemp = null;

    try {
        writeForced(versionTemp, newRecord);
        faults.hit("AFTER_VERSION_FORCE");

        byte[] verified = readBounded(
            versionTemp,
            RECORD_HEADER + MAX_PAYLOAD + DIGEST_LENGTH
        );
        verifyPointerRecord(candidate, verified);
        faults.hit("AFTER_VERSION_VERIFY");

        installVersion(versionTemp, versionTarget);
        faults.hit("AFTER_VERSION_INSTALL");

        pointerTemp = Files.createTempFile(
            objectDirectory, ".CURRENT-", ".tmp"
        );
        writeForced(pointerTemp, encodePointer(candidate));
        decodePointer(readBounded(pointerTemp, POINTER_BYTES));
        faults.hit("AFTER_POINTER_FORCE");

        try {
            Files.move(
                pointerTemp,
                currentPath,
                StandardCopyOption.ATOMIC_MOVE,
                StandardCopyOption.REPLACE_EXISTING
            );
        } catch (IOException moveFailure) {
            CurrentPointer observed;
            try {
                observed = decodePointer(
                    readBounded(currentPath, POINTER_BYTES)
                );
            } catch (IOException readFailure) {
                moveFailure.addSuppressed(readFailure);
                throw new IOException(
                    "RecoveryRequired: unable to determine CURRENT",
                    moveFailure
                );
            }

            if (samePointer(observed, candidate)) {
                return; // Commit already happened; response may have been delayed/lost.
            }
            if (samePointer(observed, oldPointer)) {
                throw moveFailure; // Commit did not happen; old version remains active.
            }

            throw new IOException(
                "RecoveryRequired: CURRENT matches neither old nor candidate",
                moveFailure
            );
        }

        faults.hit("AFTER_CURRENT_COMMIT");
    } finally {
        deleteTempBestEffort(versionTemp);
        if (pointerTemp != null) {
            deleteTempBestEffort(pointerTemp);
        }
    }
}
~~~

This is an orchestration skeleton, not a complete class. The caller must hold the object lock throughout; imports, `samePointer`, and repository exception types are added per project. `FailureInjector` is for tests only. If a fault is injected after `CURRENT` commit, the task has committed even though the method may throw; callers must reconcile via `CURRENT` before retrying.

`deleteTempBestEffort` below must log/record cleanup failures in metrics, but must never turn a committed update into a failed outcome. If cleanup fails, leave the artifact for the janitor to handle later; never delete the candidate version target in an ambiguous branch.

~~~java
static void deleteTempBestEffort(Path path) {
    try {
        Files.deleteIfExists(path);
    } catch (IOException cleanupFailure) {
        System.getLogger("FileRepository").log(
            System.Logger.Level.WARNING,
            "Failed to clean up temp artifact: " + path.getFileName(),
            cleanupFailure
        );
    }
}
~~~

## 28. Comparing Pointers

~~~java
import java.security.MessageDigest;

static boolean samePointer(CurrentPointer left, CurrentPointer right) {
    return left.revision == right.revision
        && left.versionId.equals(right.versionId)
        && MessageDigest.isEqual(
            left.recordDigest(),
            right.recordDigest()
        );
}
~~~

Comparing both the UUID and digest prevents mistaking another candidate with the same revision for this one. Revision alone is insufficient if recovery or migration can produce multiple candidates.

## 29. Locking Updates Per Object

Every update to the same object must pass through a shared lock manager in the JVM and a process lock if the deployment has multiple processes.

Locking order:

1. JVM striped lock.
2. OS `FileLock` on a stable lock file.
3. Read `CURRENT` and check revision.
4. Execute the full commit protocol.
5. Release `FileLock`.
6. Release JVM lock.

All repository instances in the same JVM must share the same lock registry. If each instance creates its own `ReentrantLock`, `FileChannel.lock` can throw `OverlappingFileLockException` when two threads in the same JVM lock the same file.

## 30. FileLock and Provider Limits

`FileLock` depends on the OS/filesystem and may be advisory. NFS/SMB, container volumes, and shared storage require dedicated testing. Never delete/recreate lock files while the repository is running, because processes may end up locking two different file objects.

If multiple hosts update the same object, verify lock semantics on the exact backend or use a coordinator with fencing tokens. Never rely solely on lease timestamps to prevent stale workers from committing.

## 31. Old Readers and New Readers

Readers must read `CURRENT` once and then open the immutable version referenced by the pointer. An old reader holding pointer revision 12 can continue reading version 12. New readers after commit read revision 13.

Never delete version 12 immediately after commit. You need reader pins/leases, reference tracking, or a bounded retention window with a clear policy. This lab keeps all versions; garbage collection is separated into an operational exercise.

## 32. Why Is the Old Version Never Overwritten?

In this protocol, revision 12 is an immutable file. Updates do not open revision 12 with `WRITE` or `TRUNCATE`. They create a separate revision 13 file. If writing revision 13 fails, revision 12 remains untouched.

`CURRENT` is the only file replaced. It is completely built in temp, forced, and published via atomic replacement. Thus readers see either the old pointer or the new pointer under the provider contract, never a partially written pointer.

## 33. Failure Injection

`FailureInjector` allows stopping an update at these points:

- Before creating the temp version.
- After writing part of the temp version.
- After forcing the version.
- After verifying the version.
- After installing the version.
- After writing the temp pointer.
- After forcing the pointer.
- Right before `CURRENT` replacement.
- Right after `CURRENT` replacement.

Each point must have specific assertions on `CURRENT`, version files, temp files, and read results. Do not just assert that the method throws an exception.

## 34. Testing Write Failure Before Commit

Test simulating a failed version write or force:

1. Create an object at revision 12.
2. Read and save version 12's digest.
3. Inject `IOException` after a partial write or during `force`.
4. Call update with `expectedRevision` 12.
5. Verify the update fails.
6. Read `CURRENT` and confirm revision is still 12.
7. Read the active record and confirm the old payload.
8. Verify version 12's digest is unchanged.
9. Verify the partial temp file is never selected by readers.
10. Clean up temp by job identity.

This is the core test of the lab: failures while preparing a new version never lose the active version.

## 35. Testing Verification Failure

Inject corruption into the temp file after writing or flip a byte before verification. Checksum verification must fail; the version target must not be installed and `CURRENT` must still point to the old version.

Never continue publishing the pointer on checksum mismatch. Never recompute the checksum to match corrupted bytes; that merely masks corruption.

## 36. Testing Version Install Failure

Inject `AtomicMoveNotSupportedException` or a permission failure when moving the temp version to its final name. `CURRENT` remains the old version. The temp file may remain or be cleaned up; the version target must not be treated as active.

If the provider does not support atomic install, the repository should fail startup/preflight for this mode. Never fall back to copying the file into the version target because readers/recovery could observe a partial file.

## 37. Testing Temp Pointer Failure

After version 13 has been installed, inject a failure while writing or forcing the temp pointer. `CURRENT` remains at revision 12. Version 13 is an orphan, though complete and inactive.

Recovery can identify versions not referenced by any `CURRENT`. Clean them up only after verifying no ongoing task, active backup pin, or other operation references them.

## 38. Testing CURRENT Replacement Failure

Simulate a provider rejecting atomic replacement when `CURRENT` already exists. Re-read `CURRENT` under the lock:

- If the old pointer remains, the update did not commit; return error and keep the old revision.
- If the candidate pointer appeared, the update committed; return committed or a queryable status.
- If `CURRENT` is invalid, report `RecoveryRequired` and retain all versions.

Never catch any `IOException` and assume "the old record is definitely still active." Reconciliation is mandatory when the commit outcome is ambiguous.

## 39. Testing Crash After Version Install

Terminate the process after version 13 is installed but before `CURRENT` changes. After restart:

- `CURRENT` still points to revision 12.
- Version 12 is readable.
- Version 13 exists but is inactive.
- Recovery classifies version 13 as an orphan candidate.
- Never automatically pick the highest revision as active.

This test proves a new version file can exist without having been committed.

## 40. Testing Crash After CURRENT Commit

Terminate the process immediately after atomically replacing `CURRENT` but before returning a response or writing an audit success record. After restart:

- `CURRENT` points to revision 13.
- Version 13 exists with a valid checksum.
- Revision 13 is treated as committed.
- Retrying with the operation ID must recognize that the update completed or return revision conflict.
- Never write another revision simply because the client did not receive a response.

This is why the commit marker must be inspectable durable metadata after a crash.

## 41. Testing Concurrent Readers

Use `CountDownLatch` to coordinate:

1. Reader A reads `CURRENT` revision 12 and retains the pointer.
2. Writer creates and publishes revision 13.
3. Reader B reads `CURRENT` after commit.
4. Reader A opens version 12.
5. Reader B opens version 13.
6. Both verify digest and revision.

Valid outcome: A reads the old payload, B reads the new payload. Neither reader observes a partial file or a payload mismatched with its pointer.

## 42. Testing Two Writers with the Same Expected Revision

Two writers concurrently submit `expectedRevision` 12:

- Writer A acquires the lock and commits revision 13.
- Writer B acquires the lock afterward and reads `CURRENT` revision 13.
- Writer B sees `expectedRevision` 12 no longer matches and returns Conflict.
- Never publish two different versions as revision 13.

The revision check must execute under the lock. If checked outside the lock, both writers could observe revision 12 and race to publish.

## 43. Testing Disk Full and Permission Errors

Disk full can occur when writing the temp version or temp pointer. Permissions can change between create and move. Test on a real filesystem or quota-constrained test volume:

- Partial temp write.
- `force` returning an error.
- Move hitting `AccessDeniedException`.
- Read-only volume.
- Parent directory lacking create/delete permissions.
- Inode or quota exhaustion if supported by the filesystem.

After each failure, verify `CURRENT` and the old version. Never rely solely on mocks to draw conclusions about disk/filesystem behavior.

## 44. Durability Testing vs. Process Crash Testing

Process kill tests verify recovery when a process stops abruptly. They do not fully simulate power loss, controller caches, or filesystem journal replay.

If power-loss resilience is required:

- `force` the version file before install.
- `force` the temp pointer before replacement.
- Determine how directory entries are synced on the target OS/provider.
- Inspect mount options and storage cache policies.
- Use power-failure tests or an appropriate fault-injection environment.
- Document actual durability guarantees.

Never claim `force(true)` on a file automatically guarantees a rename is durable on all filesystems.

## 45. Handling Temp Files and Orphans

Temp files may remain after a crash. Orphan versions are complete versions not referenced by `CURRENT`.

Cleanup must:

- Run under a separate maintenance task.
- Identify object ID and operation ID.
- Check task state/lease.
- Read `CURRENT` and all metadata references.
- Retain versions pinned by readers/backups.
- Apply a retention/rollback window.
- Record an audit entry before deletion.

Never delete files based solely on a `.tmp` suffix or a revision lower than `CURRENT`. An older reader may still need the previous version.

## 46. Backup and Restore

Backups must capture `CURRENT`, the version referenced by the pointer, and necessary metadata artifacts. When backing up multiple objects, use snapshots/pins or a journal high-water mark to establish a consistent point.

Restore into staging, verify pointers, version files, digests, record envelopes, and object identities. Publish staging only after validation passes. Never restore directly over an active directory.

## 47. Indexes and Outbox After Update

If an object has secondary indexes, record commit and index update may not be atomic together. Write an outbox event or journal entry tagged with the new revision so indexers update idempotently.

Index entries should carry the revision. Readers verify revision when consistency requires it. If an index update fails after `CURRENT` commit, the object update is still committed; the index is rebuilt/replayed from the outbox. Never report "old record restored" merely because a post-commit index update failed.

## 48. API Results and Client Retries

The update API should distinguish:

- `Committed`: `CURRENT` now points to the candidate.
- `NotCommitted`: `CURRENT` still holds the old pointer.
- `Conflict`: expected revision is stale.
- `Rejected`: validation/permission/resource policy.
- `RecoveryRequired`: commit outcome cannot be determined.

If a response is lost after commit, the client queries the operation ID or reads the current revision. Never retry blindly with a new payload and the old expected revision.

## 49. Observability

Record metrics/logs:

- Opaque object ID.
- Old revision and new revision.
- Operation ID.
- Bytes written.
- Temp write/force duration.
- Version install outcome.
- `CURRENT` publish duration.
- Commit outcome.
- Checksum failures.
- Conflict count.
- Orphan/temp count.
- Lock wait/hold time.
- `RecoveryRequired` count.
- Disk free space and quota.

Do not log sensitive payloads. Alert specifically on corruption, unsupported atomic moves, repeated force failures, and indeterminate commit states.

## 50. Common Design Pitfalls

| Pitfall | Consequence | Mitigation |
|---|---|---|
| Truncating the active file and writing anew | Old version lost before new version is complete | Immutable version files |
| Writing `CURRENT` before the version | Readers point to missing/partial files | Install version first |
| Skipping `force` on temp | Data may not be durable per policy | `force` before publish |
| Skipping temp verification | Publishes corrupt record | Decode/checksum before commit |
| Deleting old versions immediately | Older readers or rollbacks fail | Pinning and retention |
| Checking revision outside lock | Lost updates | Check under lock |
| Catching move error and assuming uncommitted | Retries can cause duplicates | Reconcile `CURRENT` |
| Retrying without operation ID | Clients create duplicate updates | Idempotency/query result |
| Using input-supplied version names | Path traversal/collisions | Repository-generated UUIDs |
| Falling back to copy/delete | Readers may see partial files | Fail if atomic contract unmet |
| Cleaning up by `mtime` | Deletes referenced versions | Reference/lease-aware cleanup |
| Treating file `force` as directory durability | Lost entry after power loss | Provider-specific directory sync |
| Rolling back object on index error | False rollback after commit | Outbox and index rebuild |

## 51. Complete Implementation Workflow

1. Validate object ID and resolve the object directory.
2. Acquire the JVM lock and stable process lock.
3. Read `CURRENT` exactly once.
4. Read the old version, verify pointer digest and record checksum.
5. Compare `expectedRevision`; halt on conflict.
6. Compute the new revision with overflow checks.
7. Serialize the record envelope and compute the digest.
8. Create a temp version in the same `versions` directory.
9. Write all bytes, `force(true)`, close, and readback-verify.
10. Atomically install to the immutable UUID version name.
11. Build the candidate pointer containing revision, version UUID, and digest.
12. Write temp `CURRENT`, `force`, and verify.
13. Atomically replace `CURRENT`; this is the commit point.
14. If move fails, re-read `CURRENT` to reconcile.
15. Only after commit, emit outbox/index events and return committed.
16. Retain the old version for reader pins/rollback.
17. Clean up temp/orphans via a policy-driven maintenance task.
18. Test failure injection at all boundaries and measure durability on the target provider.

## Practice Checklist

- Does the object ID have a strict grammar so it cannot become an arbitrary path?
- Do version files have unique, immutable names?
- Does the `CURRENT` pointer have a fixed format, version, and length?
- Does the record envelope include magic, revision, payload length, and checksum?
- Is payload length bounded before allocation?
- Is `expectedRevision` checked under the lock?
- Is the JVM lock registry shared across repository instances?
- Has `FileLock` been tested on the deployment filesystem?
- Is the temp version on the same filesystem as the version target?
- Is temp forced and verified before install?
- Is the version installed before writing/publishing `CURRENT`?
- Is the temp pointer forced and verified?
- Has atomic replacement of `CURRENT` been tested when the target exists?
- Do errors around move reconcile by re-reading `CURRENT`?
- Are old versions retained for readers and rollback?
- Have crashes after version install and after pointer commit been tested?
- Have disk full, permission denied, and unsupported atomic move been tested?
- Does temp/orphan cleanup check tasks, leases, and references?
- Do backup/restore preserve `CURRENT` together with referenced versions?
- Do post-commit index updates have an outbox/rebuild protocol?
- Does the API distinguish committed, not committed, conflict, and recovery required?

## Conclusion

The safe way to update a record is to create an independent new version, write it completely, force it, and verify it before changing the active reference. The `CURRENT` pointer establishes a clear commit point: before commit, the old version remains active; after commit, new readers select the new version. Old versions are preserved for pinned readers to finish and for policy-driven rollback.

If write, force, or verification fails before commit, the repository keeps the old `CURRENT` intact. If an error occurs around the atomic move, re-read the pointer to determine the outcome rather than guessing from exceptions. After a crash, recovery uses the pointer and digests to distinguish committed versions from inactive orphans.

Atomic replacement, `FileLock`, and directory durability depend on the provider/OS/filesystem. Test on the actual deployment volume, retain old versions long enough, and clean up only once all readers, backups, and references have released. When commit points, failure boundaries, and recovery protocols are clearly defined, a repository can update records while preserving the old version on write failure.
