# Verifying Actual State When Rename Results Are Ambiguous

Safe replacement writes typically involve these steps: creating a temporary file, writing new contents, synchronizing data, and renaming the temporary file to the target file. Under normal conditions, the rename call returns normally or throws an exception. However, when the process is terminated, the machine loses connection to a network filesystem, or an error occurs right at publication time, the caller may not know whether the new version has become the target file or not.

In that situation, **do not conclude the rename failed merely because IOException was received**, and do not conclude it succeeded merely because the temporary file disappeared. Inspect the actual state of both the target file and the temporary file, compare them against the identities of the old version and the new version, and only then decide whether to resume, confirm committed, or halt for recovery.

This lesson focuses on designing reconciliation workflows after ambiguous move results in Java. The goal is for the application to restart and re-check state without accidentally overwriting newer data, deleting the sole remaining valid copy, or applying a change twice.

## 1. Why can a rename result be ambiguous?

A replacement operation can encounter failures at multiple moments:

1. Temporary file created, not yet fully written.
2. Temporary file fully written, not yet synchronized.
3. Temporary file forced, move not yet called.
4. Move changed the name in the filesystem, but the process stopped before recording the result.
5. The filesystem or connection returned an error while the application cannot determine how far the operation progressed.
6. Move returned normally, but the machine lost power before directory metadata was durably stored per platform requirements.

The fourth and fifth cases are especially important: the application may lose the response about the outcome while storage state has changed. When the process restarts, it must observe the filesystem rather than relying on in-memory variables or stale exception details.

A typical scenario:

~~~text
Before replacement:
  settings.json          -> old version
  settings.json.op-42    -> completed new version

Application calls move(temp, target).
Caller outcome: IOException or lost response.

Afterward, one may observe:
  A. settings.json          -> new version
     settings.json.op-42    -> gone

  B. settings.json          -> old version
     settings.json.op-42    -> new version

  C. settings.json          -> does not exist
     settings.json.op-42    -> new version

  D. settings.json          -> contents match neither old nor new
     settings.json.op-42    -> any state
~~~

States A, B, C, and D require different handling. Merely checking whether filenames exist is insufficient.

## 2. Distinguishing atomicity, API result, and durability

Three concepts must be kept separate:

- **Move atomicity:** if the provider supports atomic move, the name change is observed as an atomic operation per filesystem semantics. Readers do not see an intermediate state such as half a file copied in the namespace.
- **API result:** the Files.move call returns normally or throws an exception. This result is the feedback of the call within the current process.
- **Durability:** whether the change survives a crash or power loss. This depends on data synchronization, directory metadata, filesystem, device, and storage configuration.

Atomic move does not automatically mean durability. A move returning normally does not prove all related metadata has been durably written against every form of power loss. Conversely, when the caller receives an exception or loses a response, you cannot deduce the final state of both paths from the exception alone.

In Java NIO, if StandardCopyOption.ATOMIC_MOVE is used, other move options are ignored per the API contract. If the target already exists, the provider decides whether the operation replaces or fails. Therefore, do not assume combining ATOMIC_MOVE with REPLACE_EXISTING behaves the same across all providers. Test the deployment filesystem and design post-move state checks.

For non-atomic moves, API documentation warns that the state of the files after an IOException occurs is unspecified. Consequently, do not assume the source remains intact, the target is unchanged, or only one of the two paths exists. Reconciliation must inspect both paths and verify contents.

If atomic move is not supported, Java may throw AtomicMoveNotSupportedException. Applications need an explicit policy: stop and preserve the old version, use a different pre-designed publication protocol, or accept a weaker option after evaluation. Never silently fall back to copy-then-delete and still claim the operation is atomic.

## 3. Recording the identity of the previous and new versions

To know which version a current file is, reference information is required. Before starting replacement, record:

- **operationId:** unique identifier of the replacement, such as a UUID.
- **targetPath:** normalized target path.
- **tempPath:** temporary filename specific to the operationId.
- **oldGeneration:** current generation or version prior to replacement.
- **newGeneration:** expected generation of the new contents.
- **oldDigest:** checksum of the old contents if present.
- **newDigest:** expected checksum of the new contents.
- **expectedTargetState:** whether target existed at the start.

The generation should be written inside the contents or in manifest metadata protected by the same protocol. Checksums verify the actual bytes. Both can be used: generation indicates logical identity, and checksum confirms matching contents.

Do not use the temporary filename alone as evidence. Files may be cleaned up, renamed, recreated, or experience name collisions after another run. Temporary names should include the operationId and be linked to an operation record.

Example operation record structure:

~~~json
{
  "operationId": "op-42",
  "target": "data/settings.json",
  "temporary": "data/.settings.json.op-42.pending",
  "oldGeneration": 41,
  "newGeneration": 42,
  "oldSha256": "digest-of-generation-41",
  "newSha256": "digest-of-generation-42",
  "state": "PREPARED"
}
~~~

This is illustrative data. In a real system, the operation record must have a version, checksum or corruption-detection mechanism, durable write rules, and safe relative paths under the configured root.

## 4. Recoverable replacement sequence

A protocol can be organized by states:

~~~text
NEW
 |
 v
PREPARED  -- intent, operationId, and digests recorded
 |
 v
TEMP_WRITTEN -- temporary file write completed
 |
 v
TEMP_FORCED -- temporary file contents forced
 |
 v
MOVE_ATTEMPTED
 |
 +----> COMMITTED -- target verified as new version
 |
 +----> NEEDS_RECONCILIATION -- cannot conclude yet
                 |
                 +----> COMMITTED
                 +----> RETRYABLE
                 +----> CONFLICT / MANUAL_RECOVERY
~~~

The states in the operation record are suggestions for the application's protocol. Writing the operation record is itself a storage operation and can encounter ambiguous results; it must have framing, generations, checksums, or a scannable and recoverable journal.

Basic sequence:

1. Acquire an exclusive lock for the target resource or operation.
2. Read the current target state and determine oldGeneration/oldDigest.
3. Create a unique temporary filename in the same directory as the target.
4. Write all new contents, including newGeneration and verification checksum or metadata.
5. Call FileChannel.force(true) on the temporary file per durability requirements.
6. Record operation state indicating readiness to publish.
7. Call Files.move with the chosen move policy.
8. Whether move returns normally or throws an error, verify actual state when needed to confirm the outcome.
9. Only mark COMMITTED once target is verified to contain the exact new version.
10. Clean up the temporary file or operation record after commit state is safely recorded per protocol.

Holding the lock throughout inspection, move, and reconciliation prevents another cooperating writer from modifying target between observation and decision. If the process dies, OS locks are typically released when channels close; the recovery process reacquires the lock and inspects state from scratch.

## 5. Do not use Files.exists as sole evidence

Files.exists(path) can return false when the path does not exist or when existence cannot be determined. Thus, false does not always mean the file definitely does not exist. Similarly, calling exists and then moving or opening the file creates a window where the filesystem can change.

During reconciliation, read attributes and clearly distinguish:

- NoSuchFileException: the path was not found at the time of the operation.
- AccessDeniedException: insufficient permissions to determine or read state.
- Other IOException: I/O error; state undetermined.
- Object exists but is not a regular file: unexpected state requiring handling.

Example of reading attributes without following symbolic links:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

static BasicFileAttributes readRegularFileAttributes(Path path)
        throws IOException {
    BasicFileAttributes attrs;
    try {
        attrs = Files.readAttributes(
                path,
                BasicFileAttributes.class,
                LinkOption.NOFOLLOW_LINKS);
    } catch (NoSuchFileException e) {
        return null;
    }

    if (!attrs.isRegularFile()) {
        throw new IOException("Path is not a regular file: " + path);
    }
    return attrs;
}
~~~

The example returns null only for NoSuchFileException. Permission or other I/O errors are propagated so the caller marks state UNKNOWN. Do not turn AccessDeniedException into MISSING, as that could lead to recreating or accidentally deleting data.

Checking attributes and then opening the file can still hit TOCTOU if the object changes between the two steps. Locks only protect when all writers comply; directory permissions and operational policies must also prevent uncontrolled changes.

## 6. Verifying contents using generation and digest

When determining whether target is the new version, check:

1. The object is a regular file, not a symbolic link or directory.
2. Header or manifest contains the exact newGeneration.
3. Size falls within the expected range.
4. Checksum of the entire contents matches newDigest.

Size and timestamps are useful as quick filters, but do not prove contents are right. Two different versions can have the same size; timestamps can be restored or have low resolution.

For large files, computing SHA-256 requires reading all bytes and can incur I/O cost. Cost can be reduced by storing generation in the header and verified checksums in a manifest, though the manifest must be protected by its own commit protocol. When data is critical, verify the full digest before confirming commit.

Example of streaming SHA-256 computation:

~~~java
import java.io.IOException;
import java.io.InputStream;
import java.nio.file.Files;
import java.nio.file.Path;
import java.security.MessageDigest;
import java.security.NoSuchAlgorithmException;

static byte[] sha256(Path path) throws IOException {
    final MessageDigest digest;
    try {
        digest = MessageDigest.getInstance("SHA-256");
    } catch (NoSuchAlgorithmException e) {
        throw new AssertionError("JDK lacks SHA-256", e);
    }

    byte[] buffer = new byte[64 * 1024];
    try (InputStream input = Files.newInputStream(path)) {
        int count;
        while ((count = input.read(buffer)) != -1) {
            digest.update(buffer, 0, count);
        }
    }
    return digest.digest();
}
~~~

When comparing byte-array digests, use MessageDigest.isEqual:

~~~java
boolean matches = MessageDigest.isEqual(
        sha256(target),
        expectedNewDigest);
~~~

This comparison is only meaningful if target is not modified during hashing or after verification before the application publishes state. Hold locks, use immutable files, or re-check generation within a controlled workflow.

## 7. Decision table when move has an ambiguous result

After acquiring the recovery lock, read the state of target and temp, and compare against oldDigest and newDigest saved in the operation record:

| Target | Temp | Interpretation | Action |
|---|---|---|---|
| Matches newDigest | Does not exist | New version is at target | Confirm COMMITTED |
| Matches newDigest | Matches newDigest | New target published, redundant temp remains | Confirm COMMITTED; clean up temp after recording commit |
| Matches oldDigest | Matches newDigest | Move was not observed as committed | May retry after verifying operation is still current |
| Matches oldDigest | Does not exist | Old version still at target, temp gone | Do not mark success; recreate temp if reliable source remains |
| Does not exist | Matches newDigest, target previously did not exist | Can proceed with initial publication | Retry under lock after verifying operation |
| Does not exist | Matches newDigest, target previously had oldDigest | Abnormal state; old version lost from path | Restore from backup or defined recovery procedure |
| Matches neither oldDigest nor newDigest | Any | Another writer, wrong target, or corrupt data | Halt, preserve evidence, and report conflict |
| Cannot read state | Any | UNKNOWN due to permissions or I/O | Do not retry, do not clean up; retry per policy or request intervention |

This table assumes digests are fully verified and locks prevent other cooperating writers from altering either path during inspection. If multiple sequential operations exist, also compare generations so an operation already superseded by a newer one is not retried.

Do not decide based on existence alone:

- Target existing could be the old version, the new version, or a different file.
- Temp disappearing could be due to move, cleanup, accidental deletion, or another operation.
- Both target and temp coexisting could be a copy, a conflict, or the result of a non-atomic move.
- Both missing is a condition requiring recovery, not proof that the data never existed.

## 8. Encoding observed results into explicit states

A reconciliation layer should represent observed state separately from operation state:

~~~java
enum ProbeKind {
    MISSING,
    REGULAR_FILE,
    OTHER
}

enum ReconcileOutcome {
    COMMITTED,
    READY_TO_RETRY,
    READY_TO_PUBLISH,
    TEMPORARY_MISSING,
    CONFLICT
}

final class FileProbe {
    final ProbeKind kind;
    final byte[] digest;

    FileProbe(ProbeKind kind, byte[] digest) {
        this.kind = kind;
        this.digest = digest;
    }
}
~~~

Probing must return MISSING only when catching NoSuchFileException. Permission errors, device errors, or network errors must propagate as UNKNOWN state to the calling layer, never coerced into MISSING.

A FileProbe can be constructed by reading attributes without following symbolic links, and only then computing the digest for regular files:

~~~java
import java.io.IOException;
import java.nio.file.Files;
import java.nio.file.LinkOption;
import java.nio.file.NoSuchFileException;
import java.nio.file.Path;
import java.nio.file.attribute.BasicFileAttributes;

static FileProbe probe(Path path) throws IOException {
    final BasicFileAttributes attrs;
    try {
        attrs = Files.readAttributes(
                path,
                BasicFileAttributes.class,
                LinkOption.NOFOLLOW_LINKS);
    } catch (NoSuchFileException e) {
        return new FileProbe(ProbeKind.MISSING, null);
    }

    if (!attrs.isRegularFile()) {
        return new FileProbe(ProbeKind.OTHER, null);
    }
    return new FileProbe(ProbeKind.REGULAR_FILE, sha256(path));
}
~~~

This function converts only NoSuchFileException into MISSING. AccessDeniedException and other I/O errors are propagated so the caller marks UNKNOWN. Because the digest is read after reading attributes, hold locks and restrict directory write permissions to reduce the risk of the object changing between the two steps.

Digest comparison function:

~~~java
import java.security.MessageDigest;

static boolean matches(FileProbe probe, byte[] expectedDigest) {
    return probe.kind == ProbeKind.REGULAR_FILE
            && expectedDigest != null
            && MessageDigest.isEqual(probe.digest, expectedDigest);
}
~~~

General classification function:

~~~java
static ReconcileOutcome classify(
        FileProbe target,
        FileProbe temp,
        byte[] expectedOldDigest,
        byte[] expectedNewDigest) {

    if (matches(target, expectedNewDigest)) {
        return ReconcileOutcome.COMMITTED;
    }

    boolean targetIsOld = matches(target, expectedOldDigest);
    boolean tempIsNew = matches(temp, expectedNewDigest);

    if (targetIsOld && tempIsNew) {
        return ReconcileOutcome.READY_TO_RETRY;
    }

    if (target.kind == ProbeKind.MISSING
            && expectedOldDigest == null
            && tempIsNew) {
        return ReconcileOutcome.READY_TO_PUBLISH;
    }

    if (targetIsOld && temp.kind == ProbeKind.MISSING) {
        return ReconcileOutcome.TEMPORARY_MISSING;
    }

    return ReconcileOutcome.CONFLICT;
}
~~~

This is an illustrative classification core. Before calling it, the application must construct FileProbes by reading attributes and computing digests, while mapping IOException to UNKNOWN at a higher layer. If temp has an unexpected object type or wrong digest, do not treat it as a valid temp. If target is OTHER or matches neither digest, halt.

## 9. When is retrying the move permitted?

Retrying is only safe when the application proves all conditions:

- The operation record is still active and has not been superseded by a newer operation.
- Target is still in the expected old state or initially did not exist.
- Temp contains the exact new contents per newGeneration and newDigest.
- The exclusive lock is still held.
- The move policy on the provider has been determined and tested.
- No business side effects have already been applied twice.

If target already matches newDigest, do not retry; confirm commit. If target differs from both the old and new versions, do not retry because that could overwrite a valid update from another writer.

An operation needs to be idempotent. You can use operationId and generation so that when recovery runs multiple times, the same operation is recorded as committed only once. Post-commit tasks such as updating a catalog, emitting events, or deleting backups must also have idempotency keys or dedicated states.

## 10. Holding the lock during reconciliation

Reading target, reading temp, comparing digests, and retrying form a decision chain. If another writer alters target between steps, the conclusion can immediately become stale.

FileLock on a separate lock file can be used:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void withExclusiveOperationLock(
        Path lockPath, IOAction action) throws IOException {
    try (FileChannel channel = FileChannel.open(
            lockPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE);
         FileLock lock = channel.lock()) {
        action.run();
    }
}

@FunctionalInterface
interface IOAction {
    void run() throws IOException;
}
~~~

The lock file should reside in a protected directory and have a stable name for the resource or operation. Do not delete the lock file while another process may be opening or locking it; deleting and recreating can cause processes to lock different file objects.

FileLock coordinates processes that obey the same protocol. On many platforms locks are advisory; network filesystems may have different semantics. Within the same JVM, overlapping locks can raise OverlappingFileLockException instead of waiting like a mutex. Also use a ReentrantLock or internal synchronization mechanism if multiple threads operate concurrently.

Locks are only effective if all writers and recovery workers use the same rules. If an external program modifies files directly, control directory permissions or detect conflicts using generation/digest.

## 11. Journals and operation records also need recovery

If an operation record is used to decide recovery, it must itself be trustworthy. A directly overwritten JSON file could also suffer partial writes or ambiguous rename results. Options include:

- Append-only journal with sequence, length, checksum, and commit markers.
- Two alternating manifests, each with generation and checksum.
- Per-operationId operation file, written to a temporary file and then published; contents must be verified when read.
- Metadata embedded in the header of data files and a manifest referencing the generation.

Do not let an undurably written PREPARED state become the sole proof that an operation started. Nor write COMMITTED before target is verified to be the new version.

A journal can describe:

| State | Meaning |
|---|---|
| PREPARED | Intent, old/new generation, and digest recorded |
| TEMP_READY | Temporary file written and verified |
| MOVE_REQUESTED | Move request started |
| COMMITTED | Target verified as newGeneration |
| CLEANED | Temporary file and temporary data processed |
| CONFLICT | Actual state does not match expectations |

Recovery must tolerate a journal stopping at any intermediate state. For example, a journal with MOVE_REQUESTED without COMMITTED must inspect target/temp; it must never automatically be assumed failed or succeeded.

## 12. Temporary files, backups, and cleanup

Temporary files must have unique names and reside in the same directory as target when the workflow relies on atomic rename within the same filesystem. Do not reuse a fixed .tmp name across multiple operations, as an older process might leave a file behind and a newer process could overwrite it.

Backups of the old version can aid recovery if target state is lost or mismatched. However, backups must be created from a consistent version, have verified checksums, and be retained until the new version is confirmed per durability policy.

Do not clean up immediately after an IOException. Before deleting temp:

1. Acquire the lock.
2. Read the operation record.
3. Verify target has the exact newGeneration or the operation was concluded uncommitted.
4. Check that temp belongs to the exact operationId.
5. Confirm no recovery task or reader still needs that file.
6. Record cleanup state so the next startup does not misinterpret it.

If state cannot be read due to AccessDeniedException or I/O errors, keep both temp and the operation record. Cleaning up a temporary file prematurely can erase the sole remaining copy holding the new contents.

## 13. Limits of force and renaming

FileChannel.force(true) requests synchronizing file contents and metadata. It is useful before publishing a temporary file. However, Java NIO does not provide a portable, uniform API to synchronize directory metadata after a rename operation across all operating systems and providers.

Therefore:

- Forcing the temporary file before moving helps reduce the risk of new contents not yet reaching the device.
- Atomic move changes the namespace without exposing partial-copy states if supported by the provider.
- Force does not prove directory metadata is durable after power loss.
- A successful rename does not replace post-restart verification if high durability is required.
- Behavior on NFS, SMB, container volumes, or virtual filesystems must be tested separately.

If the application requires strict durability, define the filesystem, mount options, device, and actual synchronization policy. When file API guarantees are insufficient, consider a storage engine or database with transactions and recovery workflows designed for that guarantee level.

## 14. Recovery after application restart

A general recovery workflow:

1. Prevent new writers from processing target until recovery finishes.
2. Acquire the exclusive lock of the operation or resource.
3. Read and verify the operation record/journal.
4. Check target and temp using attributes without following symbolic links.
5. Verify generation and digest of readable files.
6. Classify state according to the decision table.
7. If target is the new version, record COMMITTED and then clean up temp if safe.
8. If target is the old version and temp is the new version, decide whether to retry per the operation record and move policy.
9. If target is missing, temp is missing, or state mismatches, switch to backup/specialized recovery or request intervention.
10. Only reopen writers after catalog and target are consistent.

Recovery must be repeatable. If the process stops again mid-recovery, the next startup must read actual state and resume without duplicating side effects.

## 15. Scenarios that must be tested

Testing must not only check the happy path. Inject faults at every boundary:

- Stop before creating temp, mid-write of temp, and after write completes.
- Stop after force but before move.
- Move returns normally, yet process stops before recording COMMITTED.
- Move throws IOException; inspect target and temp afterward.
- New target already exists before move and providers behave differently with ATOMIC_MOVE.
- Provider does not support atomic move.
- Target is a symbolic link, directory, or unreadable file.
- Target matches oldDigest, newDigest, or neither.
- Temp missing, corrupted, wrong digest, or belonging to a different operationId.
- Two recovery workers or writers compete for the lock.
- File modified outside the protocol between inspection and move.
- Machine restarts after rename but before metadata/journal is confirmed.
- Failure occurs while cleaning up temp or backup.

For each scenario, verify that the application never falsely reports COMMITTED, never retries overwriting a newer version, and never deletes the sole remaining recoverable copy.

## 16. Suggested implementation architecture

An implementation can divide responsibilities into components:

| Component | Responsibility |
|---|---|
| ReplaceWriter | Creates temp, writes contents, forces, and requests move |
| OperationJournal | Stores operationId, generation, digest, and state |
| StateProbe | Reads attributes, determines file type, and computes digest |
| Reconciler | Classifies target/temp and decides commit, retry, or conflict |
| LockManager | Coordinates writers and recovery workers |
| CleanupWorker | Cleans up temp/backups after operation concludes |

Do not let ReplaceWriter conclude commit on its own solely based on whether Files.move threw an exception or not. It should return an outcome such as COMMITTED, NEEDS_RECONCILIATION, or FAILED_BEFORE_MOVE; ambiguous post-move states must be handed over to Reconciler.

An operation is only complete once target is verified to be newGeneration, the journal records commit per protocol, and post-commit tasks can safely run idempotently. If state cannot be determined, preserve data and mark CONFLICT instead of guessing.

## Conclusion

When a rename result is ambiguous, the application must inspect the actual state of target and temp. Identify old and new versions using operationId, generation, and digest; distinguish MISSING from permission/I/O errors; hold locks during reconciliation; and only retry when target remains in the expected old state, temp holds the exact new contents, and the operation has not been superseded. Atomic move protects namespace atomicity when supported by the provider, while force and durability must be evaluated separately. An idempotent, journaled, crash-tested recovery workflow enables the application to make accurate decisions without accidentally overwriting data or deleting the sole remaining valid copy.
