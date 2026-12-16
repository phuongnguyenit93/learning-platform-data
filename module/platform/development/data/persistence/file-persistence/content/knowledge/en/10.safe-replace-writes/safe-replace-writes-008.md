# Protecting the Old Version When Writing the New Version Fails

When an application updates a data file, writing directly to the target file can destroy the active version before the new version is complete. If the process stops mid-way, the disk runs out of space, or the write operation encounters an error, the target file may be left with only partial contents. The old data has been truncated, while the new data is not yet usable.

To protect the old version, the application must separate the process of **preparing the new contents** from the moment of **publishing the new contents**. The current version continues to exist while writing the temporary file. Only after the new version has been fully written, closed, synchronized as required, and verified successfully does the application replace the target file. If recoverability after a failure or machine crash is needed, a verified backup must be retained prior to publication.

This lesson is within the scope of durable file-based data persistence in Java. Decisions regarding Path, Files, FileChannel, atomic writes, force, inter-process locks, checksums, and recovery must work together as a consistent workflow.

After this lesson, learners will be able to:

- Explain why overwriting directly can lose a valid data copy.
- Organize a workflow for writing a temporary file, verifying, backing up, and publishing.
- Distinguish atomicity, durability, and rollback capability.
- Use FileChannel to write all bytes and request content synchronization.
- Handle limitations of ATOMIC_MOVE and behavior when the target file already exists.
- Design fallback options when the filesystem does not support atomic replacement.
- Recover after write errors, publish errors, or abrupt process termination.
- Test to prove the old version can still be recovered.

## 1. Risks of writing directly to the target file

Suppose the application has customer-001.json containing a valid record. An update calls:

    Files.writeString(
        target,
        newJson,
        StandardOpenOption.CREATE,
        StandardOpenOption.TRUNCATE_EXISTING,
        StandardOpenOption.WRITE
    );

TRUNCATE_EXISTING truncates the old contents to zero length when opening the file for writing. If the write process subsequently fails, the file may be empty or contain only partial JSON. The application no longer has the old version at the primary path to continue serving.

Situations that can cause failure:

- The process is stopped or the machine loses power while writing.
- The storage device runs out of space or raises an I/O error.
- The new data is invalid but is only detected after writing.
- Another process reads the file while contents are changing.
- A temporary file or backup was created but not fully written or synchronized.
- Two writers update the same file and overwrite each other's results.

The core principle is not letting the new-version preparation operation modify the old version. If the old file remains intact throughout the preparation phase, the application retains a valid state to continue or recover.

## 2. Three guarantees to distinguish

A safe replacement workflow typically needs three types of guarantees:

| Guarantee | Question to answer | Common mechanism |
| --- | --- | --- |
| Atomicity | Do readers see the entire old version or the entire new version? | Write to a temporary file then atomically rename |
| Durability | Does data requested to be synchronized survive a crash? | FileChannel.force(true) and platform-specific directory metadata sync |
| Rollback/recovery capability | If the new version is unusable, can we revert to the old version? | Verified backup, journal, or immutable versions |

These three concepts are related but do not substitute for one another:

- An atomic rename does not by itself guarantee file contents have been durably written to the device.
- Calling force(true) does not turn a sequence of multi-file operations into an atomic transaction.
- Having a backup does not automatically guarantee the backup is complete or restorable.

A design must state the required level of guarantee and test on the target filesystem. Never call a workflow "100% safe" merely because a single API was used.

## 3. Safe replacement workflow

For a target file, the general workflow can be divided into stages:

1. Hold a lock so writers do not update concurrently.
2. Create a new temporary file in the same directory or same filesystem as the target file.
3. Write all new contents to the temporary file.
4. Synchronize and close the temporary file.
5. Read or inspect the temporary file to confirm contents are valid.
6. If the target file currently exists, create a backup and verify the backup.
7. Publish the new file via an appropriate replacement mechanism.
8. Verify target state after publishing.
9. Clean up temporary files and old backups only according to retention policy.
10. Release the lock.

If the target file does not yet exist, the old-version backup step can be skipped. However, the temp-write, verification, and publish steps remain necessary to avoid creating a partially written target file.

## 4. Creating a temporary file on the same filesystem

The temporary file should reside in the same directory as the target file or at least on the same filesystem. This increases the likelihood that atomic rename is supported and avoids copying across different filesystems.

Example of creating a temporary file:

    Path target = storeRoot.resolve("records/customer-001.json");
    Path parent = target.toAbsolutePath().normalize().getParent();
    Files.createDirectories(parent);

    Path temp = Files.createTempFile(
        parent,
        ".customer-001.",
        ".tmp"
    );

Files.createTempFile generates a unique name and creates the file immediately. Do not concatenate a fixed temporary name such as customer-001.tmp yourself, as two runs could collide or one run could overwrite another run's temporary file.

The temporary file needs to reside in a directory with controlled permissions. Do not place temporary files in a shared directory where untrusted users could replace or read sensitive contents.

### 4.1. Do not use the target name as a temporary file

Do not open the target file with TRUNCATE_EXISTING to turn it into a temporary write location. The purpose of a temporary file is to keep the old version intact until the new version is complete.

### 4.2. Cleaning up the temporary file on failure

If the write or verification step fails, the application can delete the temporary file since it has not been published:

    try {
        writeAndValidate(temp, newContent);
        publish(temp, target);
    } finally {
        Files.deleteIfExists(temp);
    }

In real deployments, publish state must be recorded before deciding to delete. If the move operation succeeded, the temporary path no longer exists; if the process stopped abruptly, the temporary file may remain for recovery to handle. Do not delete a temporary file that another writer is still using.

## 5. Writing all contents and synchronizing the temporary file

FileChannel.write(ByteBuffer) may write fewer bytes than remain. Loop until the buffer is completely consumed. After writing, call force(true) if durability requirements require synchronizing file contents and metadata.

Example:

    static void writeAndForce(Path temp, byte[] content)
            throws IOException {
        try (FileChannel channel = FileChannel.open(
                temp,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {

            ByteBuffer buffer = ByteBuffer.wrap(content);
            while (buffer.hasRemaining()) {
                channel.write(buffer);
            }

            channel.force(true);
        }
    }

The temporary file was created beforehand, so TRUNCATE_EXISTING in the example only applies to the temporary file. If protection against accidentally opening an already-existing path is needed, use a new file created with CREATE_NEW and do not reuse paths.

force(true) requests the system to synchronize file contents along with metadata per the capabilities of the provider and device. It does not guarantee every storage device behaves as expected if hardware or controllers report completion early. Nor does it automatically synchronize the directory entry containing the file.

### 5.1. When should force(false) or force(true) be used?

force(false) requests synchronizing file contents; force(true) requests synchronizing both file contents and metadata. For new files or replacement workflows that need to retain file metadata, force(true) is usually the easier choice to justify. Specific costs and support levels depend on the system.

### 5.2. Closing resources properly

Use try-with-resources so the channel is always closed. If using Channels.newOutputStream(channel), note that closing the wrapper closes the channel. When force is needed, write and flush the wrapper first, call force on the channel, and then let the try block close the channel.

Do not treat a successful close() as the sole proof that data is durable as required. Define an explicit sync policy and check errors from force.

## 6. Verifying the new version before replacing

Do not publish a new file merely because the write operation threw no exceptions. The file may contain schema-invalid data, a bad checksum, or records missing fields.

Verification steps may include:

- Checking that size falls within limits.
- Parsing the file using the exact format reader.
- Checking required fields, data types, and version.
- Checking checksum or hash if specified by the format.
- Re-reading the entire data or at least required structural sections.
- Comparing record ID and metadata against the update request.

Example:

    static void validateRecordFile(Path file) throws IOException {
        long size = Files.size(file);
        if (size == 0 || size > MAX_RECORD_BYTES) {
            throw new IOException("Invalid record size");
        }

        try (InputStream in = Files.newInputStream(file)) {
            Record record = decodeRecord(in);
            validateRecord(record);
        }
    }

decodeRecord and validateRecord represent the application's decoder and business rules. They must reject missing, wrong-version, or invalid data. If verification fails, delete the temporary file and leave the target file untouched.

Re-reading the temporary file verifies the actual bytes saved, rather than only verifying the in-memory object before serialization.

## 7. Creating a backup of the old version before publishing

If the application needs to roll back when an error is detected after the new version is published, an old backup independent of the target file must exist. Do not simply rename the target file to .bak and treat it as the sole backup if subsequent steps could corrupt or delete it.

One approach is creating uniquely named backups by generation or transaction ID:

    backups/
      customer-001/
        customer-001-20261209T030000Z-a81f.json
        customer-001-20261210T091500Z-b2c4.json

Uniquely named backups preserve multiple old versions and avoid overwriting the most recent known-good recovery copy.

### 7.1. Backup creation workflow

1. Confirm the current target file is a regular file and is not being modified by another writer.
2. Copy current bytes to a temporary backup file.
3. Synchronize the backup file.
4. Compare backup size and checksum with the target file.
5. Rename the temporary backup to the final backup name.
6. Only mark the backup ready when all steps succeed.

If creating or verifying the backup fails, abort the update and keep the old target file. Do not proceed to publish if policy requires rollback capability and the backup is not ready.

### 7.2. Example of copying and verifying a backup

    static Path createVerifiedBackup(
            Path target,
            Path backupDirectory,
            String transactionId) throws IOException {

        Files.createDirectories(backupDirectory);
        Path backupTemp = Files.createTempFile(
            backupDirectory,
            ".backup-",
            ".tmp"
        );
        Path backupFinal = backupDirectory.resolve(
            target.getFileName() + "." + transactionId + ".bak"
        );

        try {
            Files.copy(
                target,
                backupTemp,
                StandardCopyOption.REPLACE_EXISTING
            );

            try (FileChannel channel = FileChannel.open(
                    backupTemp,
                    StandardOpenOption.WRITE)) {
                channel.force(true);
            }

            if (Files.size(target) != Files.size(backupTemp)
                    || !sha256(target).equals(sha256(backupTemp))) {
                throw new IOException("Backup does not match original");
            }

            Files.move(
                backupTemp,
                backupFinal,
                StandardCopyOption.ATOMIC_MOVE
            );
            return backupFinal;
        } finally {
            Files.deleteIfExists(backupTemp);
        }
    }

The example uses sha256(Path) as an SHA-256 function already built in the storage layer. In a real system, transactionId must be validated and unique; the final backup should be created anew, not overwrite an existing backup.

Files.copy copies contents by default. Metadata such as permissions, ACLs, owner, or timestamps must be handled separately per application requirements; COPY_ATTRIBUTES is also provider-dependent and does not guarantee all metadata types are preserved. If the target file could be modified concurrently during copying, hold a writer lock or use a consistent snapshot mechanism.

### 7.3. Same-filesystem backups vs. independent backups

Backups close to the target file enable fast rollback, but if the disk or filesystem fails, both the target file and backup can be lost simultaneously. Distinguish:

- **Local rollback backup:** enables quick recovery after an update failure; usually located near the data store.
- **Disaster-recovery backup:** copied to an independent device, machine, or fault domain.

A backup existing solely on the same drive is insufficient protection against drive failure.

## 8. Publishing the new version with atomic move

After the temporary file is written, synchronized, and verified, and the old backup is ready, the application can attempt replacing the target using Files.move with ATOMIC_MOVE:

    Files.move(
        temp,
        target,
        StandardCopyOption.ATOMIC_MOVE
    );

Placing the temporary file in the same directory as the target increases the likelihood that the provider supports an atomic operation. If the operation succeeds per the provider's contract, readers observing the target entry will not see partial contents being incrementally copied from the temporary file.

### 8.1. Behavior when target already exists

This is a detail of Java NIO.2 requiring attention: when ATOMIC_MOVE is passed, other move options are ignored. If the target already exists, whether the provider replaces the target file or rejects the operation is implementation-dependent behavior.

Therefore, you cannot deduce that combining ATOMIC_MOVE with REPLACE_EXISTING will behave identically across every filesystem. Test on the exact deployment provider, operating system, and storage type. If the provider does not support atomic replacement of an existing file, do not delete the old file first and then try moving the new version.

### 8.2. Handling AtomicMoveNotSupportedException

If the provider does not support atomic move, Java may throw AtomicMoveNotSupportedException. When that happens:

- Keep the old target file.
- Keep the verified backup.
- Record the failed publish attempt.
- Choose a pre-designed and tested alternative, or report an error for operations to handle.

Do not automatically fall back by copying new contents directly into target, as that operation can recreate the exact original partial-write risk.

### 8.3. Post-publish verification

After the move, re-read the target file and compare it with the verified new version's hash. If the target file does not match, do not delete the backup. Record the error and transition to recovery.

If the move call throws an exception, inspect the actual state before deciding to roll back. Especially when an I/O error comes from the provider, do not assume everything definitely remained unchanged. Comparing target against the old hash and new hash helps classify the state.

## 9. When atomic replacement is impossible: two options

Not every filesystem supports atomic replacement of an existing file. If the application must run on a provider with that limitation, choose another protocol.

### 9.1. Rename the old version to backup then move the new version in

After having an independent, verified backup:

1. Rename the current target to an old temporary name or backup name.
2. Rename the new file to target.
3. Verify target.
4. If step 2 or 3 fails, restore the backup back to target.
5. Only clean up the old temporary name after commit is recorded.

The advantage is not needing atomic replace on an existing target; the rename operation may only need to create a new entry in an empty slot. The disadvantage is a window during which target does not exist. If the process stops between the two renames, the application needs recovery to restore from backup.

Do not use this option if readers require the path to always exist and have no coordination or retry mechanism. A journal is needed to know which step the transaction was at.

### 9.2. Store immutable versions and swap a pointer

A stronger design is never overwriting an active data file. Each update creates a new version file:

    records/
      customer-001/
        versions/
          v-000041.json
          v-000042.json
        CURRENT

Workflow:

1. Write the new v-000042.json, force, and verify.
2. Keep v-000041.json intact.
3. Write pointer CURRENT.tmp containing the new version name.
4. Force the temporary pointer.
5. Replace CURRENT using an atomic operation verified on the provider.
6. Readers read CURRENT once and open the corresponding immutable version file.

Readers that already opened the old version can continue reading it. If publishing the pointer fails, CURRENT still points to the old version. Retention only deletes old versions once certain no readers or backups still reference them.

This option shifts replacement from a large data file to a small pointer. It still requires atomic replacement of the pointer or an equivalent commit mechanism; however, if the provider supports atomically renaming a new file onto the pointer name, the protocol is easier to control. This is also a suitable model when multiple readers and fast rollback are needed.

## 10. Journal and crash recovery

When a workflow has multiple steps such as creating a backup, moving the old target, and publishing the new target, a process can stop at any point. A journal records intent and progress so the next startup distinguishes completed transactions from incomplete ones.

A minimal journal might contain:

| Field | Meaning |
| --- | --- |
| transactionId | Unique ID of the update |
| target | Validated target path |
| temp | New file under preparation |
| backup | Backup copy of old file |
| oldHash | Hash of old contents |
| newHash | Hash of new contents |
| state | Transaction state |

Reference states:

- PREPARING: writing the temporary file.
- PREPARED: temporary file has been forced and verified.
- BACKUP_READY: old backup has been created and verified.
- PUBLISHING: replacement started.
- COMMITTED: target matches the new hash.
- ROLLED_BACK: target was restored to the old hash.

The journal must also be written via a safe workflow: create a temporary journal file, force, then publish. If the journal is partially written, do not use it as proof of commit.

### 10.1. Recovery decision table

| Observed state | Suggested handling |
| --- | --- |
| Target matches oldHash, temp matches newHash | Publish has not occurred; may resume or abort per policy |
| Target matches newHash | Publish completed; record commit if journal has not updated yet |
| Target does not exist, backup matches oldHash | Restore old version or resume publish per journal state |
| Target matches neither hash, backup valid | Treat target as corrupt; restore backup and report error |
| Both target and backup invalid | Halt automatic writes; require restoration from an independent backup |
| Only unverified temp remains | Do not publish; keep or delete per staging policy |

Do not choose the newest version based solely on timestamps or filenames. Recovery decisions must be based on hashes, a valid journal, and commit state.

### 10.2. Do not delete the backup too early

The backup must remain intact throughout the entire window needed to verify the new version and record the commit. If the application deletes the backup right after the move but before verifying the target, a late-detected error may have no rollback path left.

Retain at least a number of good copies per retention. For critical data, test backup readability periodically rather than checking only file existence.

## 11. Writer locks and avoiding lost updates

Two writers both reading the old version and creating new versions can cause lost updates: the second writer replaces the first writer's result even though it was built from an older state.

FileChannel.lock() can be used to coordinate writers:

    try (FileChannel lockChannel = FileChannel.open(
            lockPath,
            StandardOpenOption.CREATE,
            StandardOpenOption.WRITE);
         FileLock lock = lockChannel.lock()) {
        updateAndReplace();
    }

The lock should span the entire sequence of reading the old version, creating the backup, publishing, and updating the journal. If only the move operation is locked, two writers can still prepare data from the same old version and replace each other.

File locks are typically advisory; all writing processes must follow the protocol. Handle OverlappingFileLockException, I/O errors, and network filesystem behaviors. Do not assume inter-process locks behave identically across all providers.

If updates based on a stale version must be detected, save the oldHash or initial version read and re-compare before publishing. If the target has changed, reject the update or recompute the new version based on the latest state.

## 12. Comprehensive example: replacing a file with backup

The following code shows the core structure of the workflow. Functions createVerifiedBackup, validateRecordFile, and sha256 must be implemented per the contracts in previous sections.

    static void replaceRecord(
            Path target,
            Path backupDirectory,
            String transactionId,
            byte[] newContent) throws IOException {

        Path absoluteTarget = target.toAbsolutePath().normalize();
        Path parent = absoluteTarget.getParent();
        Files.createDirectories(parent);

        Path temp = Files.createTempFile(
            parent,
            "." + absoluteTarget.getFileName() + ".",
            ".tmp"
        );
        boolean published = false;
        boolean preserveTempForRecovery = false;

        try {
            writeAndForce(temp, newContent);
            validateRecordFile(temp);
            String newHash = sha256(temp);

            if (Files.exists(absoluteTarget, LinkOption.NOFOLLOW_LINKS)) {
                if (!Files.isRegularFile(
                        absoluteTarget, LinkOption.NOFOLLOW_LINKS)) {
                    throw new IOException("Target is not a regular file");
                }
                createVerifiedBackup(
                    absoluteTarget,
                    backupDirectory,
                    transactionId
                );
            }

            try {
                Files.move(
                    temp,
                    absoluteTarget,
                    StandardCopyOption.ATOMIC_MOVE
                );
            } catch (AtomicMoveNotSupportedException e) {
                preserveTempForRecovery = true;
                throw new IOException(
                    "Filesystem does not support atomic move; keeping old version",
                    e
                );
            } catch (IOException e) {
                preserveTempForRecovery = true;
                throw e;
            }

            validateRecordFile(absoluteTarget);
            if (!newHash.equals(sha256(absoluteTarget))) {
                throw new IOException("Target after publish does not match new version");
            }
            published = true;
        } finally {
            if (!published && !preserveTempForRecovery) {
                Files.deleteIfExists(temp);
            }
        }
    }

The example assumes the function is called within a writer lock. In a real deployment, write a journal and verify the target against old/new hashes if the provider returns an error during or after publishing. ATOMIC_MOVE behavior when target already exists is provider-dependent; test before selecting this algorithm for a deployment environment.

If the move operation returns an error, the example preserves the temporary file along with the backup so recovery can compare hashes and determine the actual state. Do not automatically delete the temporary file when it is unknown whether the provider executed the move. The code illustrates order and responsibility boundaries, not a complete replacement library. It also does not yet handle durable journals, parent directory metadata synchronization, permissions/ACLs, retention, or race conditions with processes that ignore locks.

## 13. Stage-by-stage error handling

| Stage | Example error | Protective action |
| --- | --- | --- |
| Create temp | Cannot create directory or out of space | Do not touch target; report error |
| Write temp | IOException, out of space, process stopped | Delete or quarantine temp; keep target |
| Force temp | Sync failure | Do not publish; keep target and report error |
| Validate temp | Invalid JSON, bad checksum, invalid schema | Discard temp; keep target |
| Create backup | Copy failed, backup missing bytes, or bad hash | Abort publish; keep target |
| Publish | Atomic move unsupported or target conflict | Keep backup; recover per journal |
| Verify target | Target does not match new hash | Do not delete backup; restore or report error |
| Cleanup | Cannot delete old temp/backup | Record for later cleanup; do not affect verified commit |

Do not catch all IOExceptions, merely log them, and continue as if the update succeeded. The storage layer must return an explicit result: unpublished, published, rolled back, or undetermined state requiring recovery.

If state is undetermined, avoid issuing another write against the same target until recovery determines the active version. Otherwise, the new error may destroy evidence needed for recovery.

## 14. Metadata, permissions, and symbolic links

File contents are not the only metadata. When replacing a file with a new temporary file, attributes such as permissions, owner, ACLs, timestamps, or extended attributes may differ from the old version.

Before publishing, decide:

- Do the read/write permissions of the old version need to be preserved?
- Does the temporary file need to be created with restricted permissions from the start?
- Do ACLs or owner need to be copied per deployment policy?
- Should the new file keep old timestamps or get a new timestamp?
- Does the backup need to preserve metadata for accurate restoration?

Do not assume Files.copy or Files.move preserves all metadata identically across all providers. If metadata is part of the storage contract, copy and verify it separately.

If the target could be a symbolic link, determine whether the application replaces the link or the file the link points to. A normalized path does not automatically eliminate symbolic link risks or race conditions. For an application's private data store, it is usually best to reject symbolic links in data locations and control directory write permissions.

## 15. Testing old-version protection

A replacement workflow is only trustworthy when tests prove the old version remains intact in failure scenarios. Test every possible failure point, not just the success case.

### 15.1. Success tests

- Old file exists and is valid.
- New file is fully written, forced, and verified.
- Backup has the same size and hash as the old file.
- Publish succeeds.
- Final target matches the new version's hash.
- Old backup remains readable.

### 15.2. Pre-publish failure tests

- Temp write fails mid-way.
- Temp force fails.
- Temp validation detects invalid data.
- Backup copy fails or backup checksum mismatches.

In these cases, target must keep its old hash. If temp remains, it must not appear as the active version.

### 15.3. Publish failure and recovery tests

- Provider does not support ATOMIC_MOVE.
- Target already exists but provider rejects atomic replacement.
- Process stops after backup completes but before publish.
- Process stops after target is replaced but before journal records COMMITTED.
- Two-step fallback stops after the old target is moved to backup.
- New target is found to have a mismatched hash after publish.

After recovery, the system must clearly determine whether target is the valid old version or the valid new version. Never return success if state remains undetermined.

### 15.4. Multiple-writer tests

- Two writers update the same target concurrently.
- Second writer starts while first writer is creating backup.
- First writer loses lock or encounters an I/O error.
- Reader opens file during publish.

Verify there are no unintended lost updates, no overwritten backups, and no readers receiving truncated contents. Reader behavior during rename must be tested on each operating system and provider.

### 15.5. Fault injection

Filesystem operations can be wrapped in an interface so a test double intentionally throws IOException at each step. For integration testing, a test filesystem or child process can be used to stop at defined commit points.

Do not simulate power loss solely by throwing exceptions in Java and conclude durability has been tested. Crash durability must be evaluated on the real platform and device according to the level of guarantee the system requires.

## 16. Pre-production checklist

- [ ] Target file is not opened for truncation while preparing the new version.
- [ ] Temporary file has a unique name and resides in a controlled area.
- [ ] Writes loop until the buffer is exhausted; no assumption that a single write writes everything.
- [ ] Temporary file is forced, closed, and verified before publishing.
- [ ] Old backup is created, forced, and verified before replacement if rollback is required.
- [ ] Backups are not overwritten by other transactions.
- [ ] ATOMIC_MOVE behavior when target exists has been tested on the deployment provider.
- [ ] Old target is not deleted before a verified backup/recovery plan is in place.
- [ ] Journal holds enough information to identify the old version, new version, and transaction state.
- [ ] Writer lock covers the entire read-modify-write sequence.
- [ ] Post-publish target is re-read and hash-checked.
- [ ] Backups are only cleaned up per retention after commit is verified.
- [ ] Recovery handles leftover temp, backup, and journal after crash.
- [ ] Metadata and permissions are handled as required.
- [ ] Disaster-recovery backups reside in an independent fault domain and have restore tests.

## 17. Principles to remember

- Do not write new contents directly onto the sole file containing a valid version.
- Prepare the new version in a temporary file; keep the old version intact until publish.
- Write all bytes, force, close, and verify the temporary file before replacing.
- If rollback is needed, create an independent backup and verify it before publish.
- ATOMIC_MOVE has provider-specific limits; when target already exists, replacement behavior is not uniformly guaranteed.
- Do not fall back by deleting target first and then copying the new version in.
- If using a two-step rename workflow, have a journal and recovery for the window where target does not exist.
- Immutable versions with a CURRENT pointer are a suitable choice when multiple readers and clear rollback are needed.
- Hold the writer lock throughout reading the old version, backing up, and publishing.
- After publishing, verify target before marking commit and cleaning up backup.
- Distinguish atomicity, durability, and rollback; test each guarantee separately.
- Keep disaster-recovery backups in an independent fault domain and perform periodic test restores.

Protecting the old version requires the application to publish the new version only after it has been fully prepared and verified. By combining temporary files, verified backups, controlled publication, writer locks, and journal-based recovery, a failed write will not force the system to sacrifice a valid data copy.
