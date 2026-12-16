# Handling Leftover Temporary Files and Determining the Active Version

## Lesson objectives

When an application updates a file by writing a temporary file and replacing the old file, the process can stop at any step. Temporary files may be left behind, a new generation may have been created without being published, or metadata may point to an incomplete version. Upon restart, the application must determine which data is committed and currently active before continuing to serve requests.

In the DATA_PERSISTENCE_FILE_PERSISTENCE module, safe replacement writes are part of protecting data against crashes, power loss, I/O errors, and concurrent access. A file with a newer name or a newer timestamp does not mean it has become the official version. Active status must be determined through a verifiable and recoverable commit protocol.

This lesson focuses on:

- Distinguishing temporary files, prepared generations, committed generations, and the active version.
- Understanding points where crashes can occur during the replacement workflow.
- Using atomic move and version-publication metadata.
- Determining the active version via a versioned pointer or manifest.
- Classifying leftover temporary files and orphaned generations on startup.
- Cleaning up leftover data without accidentally deleting active data.
- Coordinating writers, readers, and cleanup using locks or leases.
- Designing recovery, backups, observability, and testing.

Java examples in this lesson use Java 11 or later.

## 1. Why can temporary files be left behind?

A replacement write workflow typically has the following steps:

1. Create a temporary file.
2. Write new contents to the temporary file.
3. Synchronize data as required.
4. Verify contents.
5. Move the temporary file to the target location.
6. Clean up old versions or metadata no longer needed.

If the process stops between steps, on-disk state may differ from the state the application held in memory.

Example:

~~~text
records/
  customer-42.json
  .pending-8f2a.tmp
~~~

The file .pending-8f2a.tmp could be:

- A file currently being used by an active writer.
- A file completely written but not yet published.
- A partially written file due to process termination.
- A file left behind after a failed attempt.
- A file belonging to an older version of the application or a canceled operation.

Looking only at filename or modification time is insufficient to know which case applies. It must be cross-checked against locks, journals, manifests, generation pointers, and commit rules.

## 2. Distinguishing data states

A clear design should use the following concepts:

| State | Meaning | May serve readers? |
|---|---|---|
| Temporary | File being created or written | No |
| Prepared | Contents written and verified, awaiting publication | Not yet |
| Published | Commit metadata points to the new version | Yes, if verification succeeds |
| Active | Version selected by the protocol as the current version | Yes |
| Retired | Previous version retained for rollback or for old readers to finish | Does not accept new requests |
| Orphan | File or generation no longer referenced by commit metadata | No |
| Quarantined | Data with unknown state or integrity errors | No |

Do not use filenames like latest.json, new.json, or timestamps to implicitly represent all states. Establish a rule for determining the active version that every component in the application understands identically.

### A temporary file is not a backup

Temporary files are usually created to prepare a write operation. They may lack bytes, lack checksums, be unsynchronized, or be uncommitted. Never treat a temporary file as a valid backup unless the format and manifest confirm it is complete.

### A complete generation is not necessarily active

A generation directory may contain all valid files and a valid manifest yet still not be published by the pointer. It remains merely a prepared candidate. If the process stops before the commit step, the old version remains the active version.

## 3. Separating the staging area and the published area

A directory tree can be organized as follows:

~~~text
data/
  staging/
    gen-7c2a.tmp/
    .pending-1f9d.tmp
  generations/
    gen-0041/
    gen-0042/
  control/
    CURRENT.A
    CURRENT.B
  quarantine/
  backup/
~~~

Meaning:

- staging/: contents being created or checked.
- generations/: immutable versions placed into the storage area.
- control/: metadata determining which generation is active.
- quarantine/: corrupted data or data lacking enough evidence to classify.
- backup/: backup copies per retention policy.

Generation directory names should contain a unique ID, such as a UUID, rather than only using the name latest. The generation name is a physical identifier; the pointer in control/ decides which generation is active.

Staging and generations must reside on the same filesystem if the workflow uses atomic move to bring a generation from the preparation area into the published area. If located on different filesystems, the move operation may fail or lose atomic guarantees.

## 4. Safe replacement workflow for a single file

For a standalone file, the basic workflow is:

1. Create a unique temporary file in the same directory as the target file.
2. Write all bytes, handling short writes.
3. Call force(true) if synchronization of file data and metadata is required.
4. Re-read or verify checksum if needed.
5. Close the channel.
6. Move the temporary file to the target location with ATOMIC_MOVE if supported by the provider.
7. Only after publication succeeds treat the new contents as the current version.

Diagram:

~~~text
           Write new contents
                  |
                  v
          +---------------+
          | Temp file     |
          +---------------+
                  |
          force + verify
                  |
                  v
          +---------------+
          | Prepared      |
          +---------------+
                  |
             atomic move
                  |
                  v
          +---------------+
          | New target    |
          +---------------+
                  |
           commit complete
~~~

The temporary file must have a name that does not collide with other operations. Files.createTempFile can generate a unique name within the specified directory.

### Writing completely and synchronizing the temporary file

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static Path writeForcedTemp(
        Path parent,
        String prefix,
        byte[] content) throws IOException {

    if (content == null) {
        throw new IllegalArgumentException("Content cannot be null");
    }

    Files.createDirectories(parent);
    Path temporary = Files.createTempFile(parent, prefix, ".tmp");

    try {
        try (FileChannel channel = FileChannel.open(
                temporary,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {

            ByteBuffer buffer = ByteBuffer.wrap(content);
            while (buffer.hasRemaining()) {
                int written = channel.write(buffer);
                if (written == 0) {
                    throw new IOException("Temporary file write made no progress");
                }
            }

            channel.force(true);
        }

        return temporary;
    } catch (IOException | RuntimeException failure) {
        try {
            Files.deleteIfExists(temporary);
        } catch (IOException cleanupFailure) {
            failure.addSuppressed(cleanupFailure);
        }
        throw failure;
    }
}
~~~

The function returns the temporary file path after fully writing and closing the channel. If writing fails, the function tries to delete the temporary file; if deletion also fails, the cleanup error is attached to the original error as a suppressed exception. The file may still remain, so recovery must be able to recognize it by prefix and metadata.

force(true) requests synchronizing file contents and metadata per the provider's capability. It is not a universal guarantee that directory entries have been synchronized or that every hardware cache layer guarantees power-loss safety. Durability levels must be tested on the target operating system and filesystem.

### Publishing with atomic move

~~~java
import java.io.IOException;
import java.nio.file.AtomicMoveNotSupportedException;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;

static void publishTemp(Path temporary, Path target)
        throws IOException {

    try {
        Files.move(
            temporary,
            target,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING
        );
    } catch (AtomicMoveNotSupportedException e) {
        throw new IOException(
            "Provider does not support atomic move for this location", e
        );
    }
}
~~~

Do not automatically switch to a regular move and treat it as atomically equivalent. If atomic move is unsupported, the application needs a different designed and tested strategy.

When using ATOMIC_MOVE, behavior if target already exists can be implementation-dependent; other options might not apply as they do in a regular move. Test replacing an existing file on the target provider. For critical data or when rollback must be preserved, the immutable-generation model with a pointer typically makes state easier to determine than overwriting a single file directly.

## 5. Why isn't a single rename operation enough for multiple files?

Suppose a data version consists of three files:

~~~text
database/
  users.json
  orders.json
  settings.json
~~~

If the application replaces them one by one, a crash can leave a mixed state:

- users.json is already the new version.
- orders.json is still the old version.
- settings.json has not been replaced yet.

Each rename may be individually atomic, yet all three renames do not form a transaction. Readers could observe an inconsistent dataset.

When multiple files must be published as a single unit, write to a new generation and use a metadata pointer as the commit point. Published generations should be immutable so readers never see contents modified mid-read.

## 6. The immutable generation model

A generation is a complete dataset created together. Once published, never modify files inside that generation directly. Every update creates a new generation.

Example:

~~~text
data/
  generations/
    gen-000041/
      users.json
      orders.json
      settings.json
      MANIFEST
    gen-000042/
      users.json
      orders.json
      settings.json
      MANIFEST
  control/
    CURRENT.A
    CURRENT.B
~~~

Generation 000041 can continue existing for rollback or for old readers to finish. Generation 000042 only takes effect once control metadata points to it.

Advantages:

- Readers always read a dataset belonging to the same generation.
- A crash while creating a new generation does not alter the active generation.
- All contents can be verified before committing.
- The previous generation can be retained for rollback.
- Backups can copy an immutable generation.

The cost is needing extra space while retaining multiple generations and a cleanup workflow when no readers or backups still need old versions.

## 7. Manifest describing a generation

Each generation should have a manifest recording the structure and contents created.

Example:

~~~text
formatVersion=1
generationId=gen-000042
createdByOperation=8f9a6a7e
fileCount=3
users.json|1280|sha256:...
orders.json|4096|sha256:...
settings.json|512|sha256:...
~~~

A manifest can contain:

- Format version.
- Generation ID.
- ID of the operation that created the generation.
- File count.
- Relative path of each file.
- Byte size.
- Checksum or digest.
- Required business metadata.

Paths in the manifest must be relative paths adhering to the specified format. Readers must reject absolute paths, `..` components, symbolic links outside the generation area, and invalid names. Never concatenate manifest strings directly onto the root without checking.

The manifest should be written after file contents are complete. Then synchronize and verify the manifest before creating the commit pointer.

## 8. Determining the active version via a pointer

Do not select the generation with the newest timestamp or largest name. Modification times can change during copy/restore, machine clocks can skew, and a new generation might not be committed yet.

Use an explicit pointer to represent the active version:

~~~text
formatVersion=1
sequence=42
generationId=gen-000042
manifestSha256=<digest>
pointerSha256=<digest-of-fields-excluding-pointerSha256>
~~~

The pointer can store:

- Version of the pointer structure.
- Monotonically increasing commit sequence.
- Generation ID.
- Digest of the manifest.
- Checksum of the pointer itself to detect unexpected pointer corruption.

The manifest digest verifies the manifest referenced by the pointer. The manifest in turn holds digests of the files in the generation. This verification chain helps detect altered metadata or payloads.

SHA-256 does not authenticate against intentional tampering if an attacker can replace both the data and the digest. If protection against tampering is needed, the pointer or manifest requires HMAC or a digital signature with separately managed keys.

## 9. Using two pointer slots to keep the previous version

A simple way to organize control is having two slots:

~~~text
control/
  CURRENT.A
  CURRENT.B
~~~

Each slot holds sequence, generation ID, and manifest digest. When committing a new version:

1. Read and verify existing slots.
2. Identify the slot with the highest valid sequence.
3. Create a new pointer with sequence incremented by one.
4. Write the pointer to a temporary file in the same control directory.
5. Synchronize and verify the temporary file.
6. Atomically move the temporary file to replace the other slot.
7. Retain the previously active slot as a fallback copy.

The sequence must increase monotonically and never wrap around. When computing the next sequence, use overflow-checked addition such as Math.addExact; if the limit is reached, a controlled version upgrade or store re-initialization procedure is required.

Example state:

~~~text
CURRENT.A -> sequence 41 -> gen-000041
CURRENT.B -> sequence 42 -> gen-000042
~~~

If CURRENT.B is valid and generation 000042 is verified, sequence 42 is the active version. Slot A still preserves the previous pointer for recovery if slot B or generation 000042 becomes invalid.

The next commit writes sequence 43 to slot A, after slot B sequence 42 has been verified. Never overwrite the sole slot holding the latest valid pointer before the next pointer has been prepared.

### Slot selection rules

On startup:

- Read each slot if it exists.
- Strictly parse version, sequence, generation ID, and digest.
- Verify the pointer checksum.
- Check that the referenced generation exists.
- Verify the manifest matches the digest in the pointer.
- Per policy, verify checksums of all files or perform full verification before serving.
- Select the valid slot with the highest sequence.

If two slots have the same sequence yet point to two different generations, state is conflicting. Do not auto-select by filename or timestamp; transition the store to a recovery-required state.

If the highest-sequence slot is invalid, the lower slot can be used if both that slot and its referenced generation pass verification. If both slots are invalid, halt starting the data store and switch to restoration or investigation.

Two slots help retain a previous pointer, but do not replace independent backups. If both slots corrupt or both point to lost generations, another recovery source is needed.

## 10. Commit point and write ordering

With immutable generations and two pointer slots, the commit workflow can be:

1. Acquire the writer lock or store lock per protocol.
2. Create a staging directory with a unique operation ID.
3. Write each data file into staging.
4. Call force per durability requirements for each file.
5. Compute checksums, verify sizes and contents.
6. Write the final manifest, synchronize, and verify.
7. Promote staging to a fixed-name generation via atomic move if supported by the provider.
8. Create the new pointer referencing the generation.
9. Write and synchronize the temporary pointer.
10. Atomically replace the older pointer slot.
11. Only after the new pointer is published return a successful commit result.
12. Retain the previous generation for rollback and active readers.

The logical commit point is the moment the new pointer slot is successfully published. A generation existing prior to that without being referenced by a pointer is merely prepared data.

If power-loss resilience is required, consider synchronizing directory metadata after renames. Java does not provide a portable guarantee for directory fsync across all providers. Platform-specific APIs or mechanisms may be needed; do not claim force(true) on a file automatically makes all directory entry changes durable.

## 11. Illustration of states in a commit

~~~text
               Start update
                     |
                     v
              staging/gen-X.tmp
                     |
            Write + force + verify
                     |
                     v
             Generation prepared
                     |
              atomic move directory
                     |
                     v
              generations/gen-X
                     |
              write temp pointer
                     |
               force + verify
                     |
                     v
             atomic replace slot
                     |
                     v
                 COMMITTED
                     |
                     v
             Reader selects gen-X
~~~

Crash before the pointer-slot publication step: the old generation remains the active version. Crash after the new pointer is published: the new generation is the active candidate, though on startup the pointer and generation must still be verified according to established rules.

## 12. Startup recovery

Recovery must run before allowing new writers or cleanup to modify the store. Typically, the application acquires an exclusive recovery lock to prevent two processes from classifying and cleaning up files concurrently.

A reference sequence:

1. Open and acquire the recovery lock.
2. Read the pointer slots.
3. Verify pointers and generations in descending sequence order.
4. Select the highest valid pointer.
5. Mark the selected generation as active in runtime state.
6. Scan staging and classify temporary files.
7. Scan generations to detect generations referenced by no pointer.
8. Move ambiguous data to quarantine or keep it for investigation.
9. Only clean up data proven to be no longer in use.
10. Log recovery results and release the lock.

### Do not automatically pick the newest generation on disk

Suppose the directory contains:

~~~text
generations/
  gen-000041/
  gen-000042/
  gen-000043/
control/
  CURRENT.A -> gen-000041
  CURRENT.B -> gen-000042
~~~

If gen-000043 exists yet is referenced by no pointer, it may be a generation created before a crash without committing. Picking gen-000043 solely because of the largest number could cause the application to publish uncommitted data.

Only a verified pointer is proof of commit. Unreferenced generations are candidates or orphans that must be classified according to the journal and recovery policy.

## 13. Recovery table by crash point

| Crash point | Observable state | Recovery action |
|---|---|---|
| Before creating staging | Only old generations | Use old pointer |
| While writing payload | Staging missing or partial | Do not publish; quarantine or clean up after confirming |
| After writing payload, before manifest | Staging has payload but lacks manifest | Do not treat as a complete generation |
| While writing manifest | Manifest missing or checksum wrong | Do not publish |
| After valid manifest, before moving generation | Staging complete | Still uncommitted; keep or clean up per journal |
| After moving generation, before pointer | New generation exists but unreferenced | Keep as orphan candidate; do not auto-activate |
| While writing temp pointer | Temp pointer file may be missing | Ignore temp pointer; use previous valid slot |
| After atomic replace pointer | New slot may point to new generation | Verify slot and generation; pick highest valid sequence |
| After commit, before cleanup | Both old and new generations remain | Use new pointer; clean up later |
| During cleanup | Some old generations deleted | No effect on active if retention/reader rules followed |

This table describes process-level crashes and filesystem states observed on startup. Power loss or device failures may exhibit additional behaviors involving caches and directory metadata; durability must be tested in a real environment.

## 14. Classifying leftover temporary files

Temporary files must be classified using multiple sources of evidence:

- Do the filename and format match staging rules?
- Does the operation ID exist in the journal or metadata?
- Is any writer holding the corresponding lock?
- Does the file have a complete manifest?
- Do checksums match?
- Is the generation referenced by any pointer slot?
- Is the file still referenced by readers or backups?

Examples:

| Situation | Classification | Handling |
|---|---|---|
| .pending-*.tmp belonging to writer holding lock | Active | Leave untouched |
| Temp file missing bytes, operation no longer exists | Incomplete orphan | Quarantine or delete per retention |
| Staging has valid manifest but uncommitted | Prepared orphan | Do not auto-activate; keep or clean up per policy |
| Generation has full data but no referencing pointer | Uncommitted generation | Keep for investigation or clean up after safe window |
| Generation referenced by valid pointer | Committed generation | Do not delete |
| File has wrong checksum | Corrupt | Quarantine, alert, and recover |
| State cannot be determined | Unknown | Leave intact, do not auto-delete |

Do not use mtime as sole evidence. Timestamps can change during copies or restores, machine clocks can skew, and filesystems have varying timestamp resolutions.

## 15. Safe staging cleanup rules

Cleanup only runs after confirming no writer is using that staging area. A workflow can be:

1. Acquire recovery/cleanup lock at store or bucket scope.
2. Check operation ID and journal state.
3. Verify writer lock or lease has expired per protocol.
4. Verify staging is not referenced by any valid generation or pointer.
5. If data does not need retention, move to quarantine area or delete per retention.
6. Log operation ID, path, size, and reason.
7. Release the lock.

An old mtime alone without locks, leases, or a journal cannot prove a writer died. In multi-process environments, a writer may pause longer than the cleanup threshold. Use file age as a candidate filter, never as the sole deletion condition.

### When to quarantine instead of deleting

Quarantine is appropriate when:

- The manifest fails to parse.
- Checksums mismatch.
- The operation ID is missing from the journal.
- The pointer points to an incomplete generation.
- Two candidates share the same sequence yet have different contents.
- It cannot be determined whether the file is still in use.

Quarantine preserves evidence for investigation. It needs its own quota and retention so it does not become an unbounded storage area.

## 16. Do not delete old generations while readers still use them

A reader may read the pointer, pick generation 41, and begin opening multiple files. Meanwhile, the writer commits generation 42. If cleanup deletes generation 41 immediately, the old reader may fail mid-way.

Protection approaches:

- Readers hold a shared lock throughout generation usage.
- Readers create a time-limited lease and renew it while active.
- The application keeps old generations for a grace period exceeding the maximum read duration.
- Use in-process reference tracking if all readers live inside the same JVM.

With multiple processes, an in-memory reference count is insufficient. Leases need expiration rules and handling for clock skew or process pauses. If it cannot be proven a generation has no remaining readers, keep it rather than deleting prematurely.

When using leases, avoid a race between the reader picking the pointer and creating the lease. A protocol can require readers to hold a shared metadata lock while reading the pointer and creating the lease; cleanup acquires an exclusive metadata lock before checking leases and deleting generations. This prevents cleanup from deleting a generation in the window where a reader selected it but has not yet registered usage.

Cleanup must also account for both pointer slots. A generation referenced by a valid slot can still serve as fallback if the newer slot fails. Only delete a generation after no slot needs it, no reader leases remain, and rollback policy permits it. If freeing an old generation is necessary, publish a new pointer sequence to replace the old reference before cleaning up data.

## 17. Writer, recovery, and cleanup locks

Commit, recovery, and cleanup can conflict. For example, cleanup sees a staging directory without a pointer and deletes it right while the writer is preparing the manifest.

A unified locking protocol is required:

| Operation | Suggested lock |
|---|---|
| Create generation | Writer lock per store or partition |
| Commit pointer | Exclusive lock for control metadata |
| Startup recovery | Exclusive recovery lock |
| Staging cleanup | Cleanup lock coordinated with writer lock |
| Old generation cleanup | Metadata lock plus reader lease check |
| Reader selects pointer | Short shared lock or atomic pointer snapshot read |

FileLock is advisory on many platforms. All participating processes must follow the protocol. Within the same JVM, additional thread synchronization is needed because FileLock does not automatically queue threads like a ReentrantLock.

Do not delete a lock file when processes may still hold the lock. Deleting and recreating can cause processes to lock two different file objects on some systems.

## 18. Writing a journal to explain operation state

For multi-step workflows, a journal helps track how far an operation got. A journal record might include:

~~~text
operationId=8f9a6a7e
sequence=42
generationId=gen-000042
state=PREPARED
manifestSha256=...
~~~

Possible states include:

- STARTED: operation begun.
- PREPARED: payload and manifest completed.
- PUBLISHED: generation moved into generations area.
- COMMITTED: pointer published.
- ABORTED: operation canceled per workflow.

The journal also needs framing, sequence numbers, and checksums to detect truncated records. If the journal is append-only, treat only complete and verified records as valid. A PREPARED state does not prove the generation committed.

The pointer should remain the authoritative source deciding the active version. The journal explains history and assists recovery, but there must never be two conflicting sources of truth without a precedence rule.

## 19. Verifying a generation before serving

Before selecting a generation, at minimum check:

- Does the pointer have the right format version?
- Is the sequence valid and free of conflicting duplicates?
- Does the generation ID match the allowed pattern?
- Does the generation directory reside under the data root?
- Does the manifest have the right version and generation ID?
- Does the manifest digest match the pointer?
- Are listed files contained within the generation root?
- Do file sizes and checksums match the manifest?

Verification can be performed at multiple levels:

| Level | Checks | Timing |
|---|---|---|
| Structural | Pointer, manifest, paths, and file existence | On startup |
| Metadata integrity | Manifest digest, counts, and sizes | When selecting generation |
| Full integrity | Checksums of all files | Before serving if needed or during periodic scrubs |
| Semantic validation | Parsing and business rules | When loading records or running store-wide checks |

Not every system needs to read massive amounts of data on every startup. Metadata can be verified first, then individual records verified before use alongside periodic integrity scrubs. Policy must clearly state which level is a precondition for serving.

## 20. Backups and rollback

Retaining the previous generation enables fast rollback, but does not replace independent backups. If the storage device fails or the entire directory tree is deleted, all generations on that same device can be lost together.

A policy can include:

- Keep at least one verified previous generation.
- Back up manifest and pointer together with the generation.
- Store backups in an independent fault domain or device.
- Verify checksums after backing up.
- Perform periodic test restores to another directory.
- Only publish a restored generation after verifying its contents.
- Retain the current generation until the rollback window closes.

Rollback should not merely rename directories. Create a new commit pointer with a higher sequence pointing back to the verified old generation. That keeps commit history monotonic and lets readers apply the same active-selection rules.

## 21. Securing temporary files and control metadata

Temporary files and pointers can directly affect what data is served. Protect:

- Only the application process is allowed to write to staging, generations, and control.
- Temporary filenames are created via unique-name generation APIs.
- Generation IDs are validated against a narrow pattern.
- Manifests are forbidden from referencing outside the generation root.
- Do not follow symbolic links without an explicit policy.
- Do not trust pointers or manifests merely because they sit in the control directory.
- Use HMAC or digital signatures if protection against intentional tampering is needed.
- Do not put secrets or sensitive data into filenames and logs.

If an attacker has write access to both payloads and SHA-256 checksums, they can recompute new digests. Use HMAC or digital signatures if origin authentication is required, and keep keys outside the data area.

## 22. Observing recovery and cleanup

A durable storage system must log recovery status so operations can explain why a generation was selected or a file retained.

Useful metrics:

- Number of existing staging directories.
- Number of temporary files by age and state.
- Number of committed, retired, and orphaned generations.
- Sequence of the active pointer.
- Count of fallbacks to the previous slot.
- Count of invalid pointers or manifests.
- Count of checksum errors.
- Disk usage of staging, quarantine, and old generations.
- Recovery duration.
- Number of generations currently referenced by reader leases.
- Number of times cleanup was deferred due to active writers or readers.

Logs should contain operation ID, generation ID, sequence, decision reason, and verification results. Avoid logging entire payloads or secret keys.

## 23. Crash and recovery test matrix

| Test group | Scenario | Expected outcome |
|---|---|---|
| Temp write | Stop mid-write of payload | Old generation stays active |
| Temp verify | Staging checksum wrong | Not published |
| Manifest | Manifest missing or bad digest | Generation invalid |
| Generation move | Stop after move but before pointer commit | New generation is orphan, not active |
| Pointer temp | Stop mid-write of temp pointer | Old slot still selected |
| Pointer replace | New slot atomically replaced | New sequence selected if generation passes verification |
| Slot corruption | One slot corrupted | Remaining slot used if valid |
| Both slots invalid | Both pointers invalid | Halt and require controlled restore/recovery |
| Sequence conflict | Two slots with same sequence but different generations | Report conflicting state |
| Newest generation corrupt | New pointer points to generation missing a file | Fall back to previous slot if policy allows |
| Orphan temp | Old temp file with no writer | Classified then quarantined/cleaned |
| Active temp | Writer holding lock | Cleanup leaves untouched |
| Reader retention | Reader still using old generation | Cleanup does not delete that generation |
| Rollback | Commit new pointer pointing to previous generation | Sequence increments, contents verified |
| Restore | Restore backup to new location | Manifest, digest, and records all valid |
| Symbolic link | Manifest references outside generation | Rejected |
| Power-loss simulation | Simulate power loss or filesystem crash in test environment | Result matches published durability contract |

Beyond unit tests, fault injection is needed to stop the process after each commit step. A test that merely throws simulated exceptions does not fully substitute for process crash testing or real filesystem testing.

## 24. Implementation sequence

When building temporary-file handling and active-version determination, follow this sequence:

1. Identify which data is replaced singly and which requires generation-level commits.
2. Define temporary, prepared, committed, active, retired, and orphan states.
3. Separate staging, generations, control, quarantine, and backup.
4. Choose unique generation IDs and format version.
5. Define a manifest containing file list, sizes, and checksums.
6. Choose single-slot or dual-slot versioned pointers.
7. Write data and manifest before publishing the pointer.
8. Use force and atomic move per provider capabilities without silently downgrading guarantees.
9. Build startup recovery running under a recovery lock.
10. Classify leftover temporary files and unreferenced generations.
11. Retain old generations for readers, rollback, and backups.
12. Only clean up once proven no writers or readers are using them.
13. Test crashes at every boundary and test independent restores.
14. Log, emit metrics, and alert on every fallback or integrity failure.

## Design checklist

Before putting a safe replacement workflow into use, confirm:

- Are temporary files created on the same filesystem as targets needing atomic move?
- Are temporary filenames unique and identifiable by operation ID?
- Does the writer handle short writes and synchronize contents as required?
- Are staging contents verified before publication?
- Is the commit point clearly defined?
- Is the active version determined by pointer/manifest rather than timestamps alone?
- Does the pointer include sequence, version, and digest?
- Is a previous pointer retained for fallback?
- Are generations not referenced by a pointer prevented from being mistaken as active?
- Does recovery run before writers and cleanup?
- Are temporary files checked against locks, journals, and state before deletion?
- Can old readers continue using their chosen generation?
- Does cleanup preserve generations referenced by readers or backups?
- Have atomic move and force been tested on the target filesystem?
- Are quarantine, backup, rollback, and restore procedures in place?
- Is there fault injection at every commit step?

## Conclusion

Leftover temporary files are a normal state that can appear after a crash; what matters is that the application never mistakes them for committed data. Filenames, timestamps, or the existence of a new generation are insufficient to prove that version is active.

For a single file, write to a temporary file, synchronize, verify, and publish via atomic move when supported by the provider. For multiple files that must remain mutually consistent, use immutable generations and a versioned pointer/manifest as the commit point. On startup, verify pointers and generations, select the valid version per explicit rules, and only then classify and clean up orphaned data.

Cleanup must coordinate with writers, readers, and backups. If you cannot prove a file is no longer in use, keep it or move it to quarantine instead of deleting by file age. Combining journals, checksums, locks, backups, and crash tests keeps the replacement workflow recoverable and explainable after failures.
