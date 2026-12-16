# Testing Missing Files, Access Permissions, and Insufficient Storage

A file-based storage application must handle everyday environmental failures: missing files, deleted parent directories, lack of read or write permissions, out-of-space volumes, exceeded account quotas, or writes that complete only partially before failing. These errors can occur during startup, reads, record writes, snapshot publication, backups, or cleanup.

Reliability cannot be proved by testing only the happy path. Tests must actively inject failures at I/O boundaries and verify post-failure invariants: old data remains valid, temporary files are never treated as committed, the application returns classifiable errors, retries do not duplicate data, and recovery can determine the final state.

This lesson belongs to the `DATA_PERSISTENCE_FILE_PERSISTENCE` module: designing durable file storage in Java via `Path`, `Files`, record formats, and directory layouts. Testing missing files, access permissions, and storage capacity must tie into atomic writes, `force`, inter-process locks, integrity checks, backups, and recovery so filesystem errors do not turn into silent data loss.

After this lesson, learners can:

- Build a fault model for missing files, access denied, and storage full.
- Distinguish a non-existent file from one that cannot be checked due to missing permissions.
- Test read, write, create, delete, and directory traversal permissions.
- Understand differences among POSIX permissions, Windows ACLs, and effective process privileges.
- Test `ENOSPC`, `EDQUOT`, and errors raised after partial writes.
- Distinguish pre-write free-space checks from actual allocation capability.
- Use test doubles or fault injection to simulate repeatable I/O failures.
- Verify that atomic writes preserve old files when preparation fails.
- Verify `force`, `close`, `move`, and cleanup under errors.
- Organize safe integration tests in CI and on deployment filesystems.

## 1. Build a fault model before writing tests

Enumerate file operations and possible failures:

| Operation | Possible failures | Behavior to verify |
| --- | --- | --- |
| Open for read | File missing, access denied, parent path missing | Distinguish not-found from permission |
| Create new file | Parent missing, read-only directory, quota | Incomplete files are never considered valid |
| Write file | `ENOSPC`, `EDQUOT`, I/O error, partial write | Never publish incomplete data |
| Force/flush | I/O error, storage failure | Never acknowledge commit when durability is unreached |
| Close | Delayed write error on stream/channel close | Never ignore close errors |
| Atomic move | Insufficient permissions, cross-filesystem, unsupported | Current active file remains in a deterministic state |
| Delete | Access denied, file open, directory not empty | No mistaken deletions and retryable |
| Read metadata | Parent inaccessible, permission denied | Do not interpret access errors as file absent |

The fault model should identify which errors are transient, which require operator intervention, which operations are retryable, and which invariants must hold after each failure.

## 2. Distinguish missing files from inaccessible files

A common bug is calling `Files.exists()` and treating `false` as proof that the file does not exist. In Java NIO, `exists()` can return `false` when the status cannot be determined, such as on an access error. Nor can `notExists()` prove non-existence in every case.

Instead of:

    if (!Files.exists(path)) {
        createDefaultStore();
    }

Perform the intended operation and classify the resulting exception:

    try {
        return Files.readAllBytes(path);
    } catch (NoSuchFileException e) {
        return handleMissingRequiredFile(path);
    } catch (AccessDeniedException e) {
        throw new StorageAccessException(path, e);
    }

This example illustrates the concept. If a file is optional, the caller may choose to initialize a default value; if the file is required data, report an error or trigger recovery. Never use a single default-initialization branch for every file.

## 3. Forms of missing paths to test

Missing paths go beyond just the final file being absent:

- File was never created.
- File was deleted after the application started.
- Parent directory does not exist.
- A path component is a regular file instead of a directory.
- A symbolic link points to a non-existent target.
- A mount point or network share is unavailable.
- A file is renamed between checking and opening.

These cases may raise different exceptions depending on the provider. Tests should assert application behavior and the primary error category rather than relying strictly on OS-specific error message strings.

## 4. Required files and optional files have different semantics

Explicitly define the role of each file:

| File type | When missing | Appropriate behavior |
| --- | --- | --- |
| Required store header | Store cannot be interpreted | Halt opening store or run recovery |
| Required `CURRENT`/manifest | Active generation cannot be determined | Locate journal/recovery metadata per protocol |
| Rebuildable index | Can be reconstructed from source records | Rebuild and log duration |
| Derived cache | No source data loss | Re-create cache |
| Optional config | Defined default exists | Use explicitly versioned/schema-checked default |
| WAL segment in required range | Recovery chain is broken | Reject that recovery point |

Never auto-create an empty manifest or WAL file merely to let the application start. A missing file may indicate deleted data or an uncommitted transaction; creating a new file can mask the root cause.

## 5. Test the operation directly instead of only checking state

Status-check APIs such as `Files.exists()`, `Files.isReadable()`, and `Files.isWritable()` are useful for diagnostics, but do not replace the actual operation:

- State can change immediately after the check.
- Effective permissions depend on user/group/ACL, mount options, and security policies.
- The process may lose permissions or the volume may unmount between two operations.
- The provider may fail to determine state and return `false`.

The most important test is attempting open/read/write/create/delete under the exact account conditions that run the application. Metadata checks provide supplemental information, not proof that the subsequent operation will succeed.

## 6. Access permissions belong to the executing process

A test running under an administrator/root account can write to directories where a production service lacks access. Such tests create false confidence.

Record:

- User and group running the test.
- Permissions on the file and every parent directory.
- Windows ACLs where applicable.
- POSIX mode bits and ownership on Unix-like OSes.
- Mount options such as read-only or quotas.
- Security manager/container policies if used by the runtime.

Run permission integration tests under an unprivileged account matching the service account. Do not rely on results from a developer machine running with higher privileges than production.

## 7. File read permission vs. directory traverse permission

On POSIX, reading file contents generally requires read permission on the file and execute/search permission on every directory component along the path. Having read permission on the file alone does not guarantee opening it if a parent directory disallows traversal.

Separate tests for:

- Missing read permission on the file.
- Read permission on the file, but missing search permission on the parent directory.
- Parent directory permissions changed after the application already opened the file.
- Readable file whose symlink or target violates policy.

Do not assume Windows ACLs follow the same interpretation as POSIX mode bits. On Windows, effective permissions are evaluated from ACLs, tokens, inheritance, and sharing modes.

## 8. Write, create, and delete permissions differ

On POSIX:

- Writing file contents typically requires write permission on the file.
- Creating a new file in a directory requires write and execute/search permission on the directory.
- Deleting or renaming an entry typically depends on permissions on the parent directory, not merely write permission on the file.

On Windows, ACLs and sharing modes can cause delete/rename operations to fail when a file is open without delete sharing enabled.

Therefore, test separately:

1. File exists but is read-only.
2. Parent directory disallows creating files.
3. File is writable, but its directory entry cannot be deleted.
4. Temp file can be created, but the target directory disallows rename.
5. File is held open by another process with a sharing mode blocking replace/delete.

Do not lump all cases into a single "read-only directory" test.

## 9. Writing permission tests on POSIX

Java provides `PosixFilePermissions` when the filesystem supports POSIX attributes:

    Path dir = Files.createTempDirectory("permission-test");
    Path file = dir.resolve("record.bin");
    Files.write(file, new byte[] {1, 2, 3});

    Files.setPosixFilePermissions(
        file,
        PosixFilePermissions.fromString("r--------")
    );

The test then attempts reads/writes under an appropriate account. However, if the test runs as `root` or a user with special capabilities, operations may still succeed. Consequently, execute it in an unprivileged process or a dedicated integration environment.

Before calling POSIX APIs, check whether the `FileStore` supports the corresponding view. If unsupported, skip the test with an explicit reason or run an appropriate ACL test on that platform.

## 10. Testing permissions on Windows and other filesystems

Windows typically uses ACLs rather than POSIX mode bits. Java offers `AclFileAttributeView` on supporting providers, though constructing test ACLs may require specific account/group SIDs and depend on machine policy.

Practices:

- Run tests under an unprivileged service account.
- Use a dedicated test directory with pre-configured ACLs.
- Verify create/read/write/delete via real operations.
- Close handles before testing rename/delete when sharing mode requires it.
- Do not assume `setWritable(false)` fully models ACL behavior.

If CI cannot configure exact ACLs, use unit tests with a `FileOperations` abstraction to verify error-handling branches and supplement them with integration tests on a properly configured Windows runner.

## 11. Never test permissions by altering shared directories

Never alter permissions on a project folder, home directory, or real data directory during tests. A failed test could leave broken permissions behind or disrupt other processes.

Always:

- Create a separate temp directory for each test.
- Alter permissions only on files/directories created by the test.
- Restore permissions in `finally` if the test still needs to access or clean up the directory.
- Clean up in teardown and report clearly if cleanup fails.
- Never run destructive permission tests against production directories.

On Windows, modifying ACLs can leave inherited ACEs or unexpected owners; use a dedicated sandbox directory and remove the sandbox once the test completes.

## 12. Insufficient capacity: ENOSPC and EDQUOT

Two errors often need to be distinguished:

- `ENOSPC`: the filesystem lacks sufficient blocks or metadata resources for the operation.
- `EDQUOT`: the quota assigned to the user/project is exhausted even though the filesystem still has overall free space.

Java usually surfaces I/O errors as `IOException` or `FileSystemException` depending on the provider. The reason/message may include an OS error code, but there is no portable Java API to classify every `ENOSPC` and `EDQUOT` reliably across platforms.

Therefore:

- Abstraction tests can inject distinct simulated exceptions per failure category.
- Integration tests must verify behavior on real filesystems/quotas in the test environment.
- Never assert exact English error messages or native codes across all OSes.
- Log the path, operation, file size, observed free space, and exception chain.

## 13. Why checking free space before writing is insufficient

`FileStore.getUsableSpace()` can estimate available capacity:

    FileStore store = Files.getFileStore(existingDirectory);
    long usable = store.getUsableSpace();

However, the result is only a snapshot at the moment of inspection:

- Other processes may consume space immediately afterward.
- Quotas may impose tighter per-user/project limits.
- Metadata allocation may fail even when free bytes remain.
- Compression, sparse allocation, and copy-on-write make physical byte usage diverge from predictions.
- Network filesystems may return delayed or incomplete figures.

Never write logic assuming "`usable >= expectedBytes`, so the write is guaranteed to succeed." Use this check only for early rejection or warnings; you must still handle `IOException` during `write`, `force`, and `close`.

## 14. Block capacity and metadata capacity

A filesystem can have free bytes remaining while running out of inodes or metadata resources. In that state, creating even a tiny file can fail. Conversely, a sparse file has a large logical size without consuming all physical blocks yet.

Capacity tests should consider:

- Data block exhaustion.
- Inode or directory entry exhaustion.
- User/project quota limits.
- Running out of space in a volume/container.
- Running out of space in a temp directory located on a different volume.
- Metadata update failures during rename or directory entry creation.

Do not infer capacity solely from total drive space. Check where files are actually created: the staging directory, target directory, and backup mount may reside on different `FileStore` instances.

## 15. Never fill a real disk to test capacity

Never run a loop writing data until a production disk or developer machine runs out of space. Doing so can:

- Break the development environment.
- Prevent databases, logs, or the OS from writing.
- Render a CI runner unusable.
- Leave giant files behind if a test is aborted.
- Produce non-reproducible results because other processes share the disk.

Prefer test doubles/fault injection for unit tests and isolated quotas/volumes for integration tests. If testing real `ENOSPC` is required, use a dedicated VM or volume with bounded capacity and an independent cleanup procedure.

## 16. Fault injection at the I/O boundary

Route file operations through a small interface so tests can inject errors deterministically:

    interface StorageFiles {
        FileChannel openForWrite(Path path) throws IOException;
        void moveAtomically(Path source, Path target) throws IOException;
        void deleteIfExists(Path path) throws IOException;
        void forceDirectory(Path directory) throws IOException;
    }

The production implementation delegates to Java NIO. The test implementation can:

- Throw `AccessDeniedException` on open.
- Return a channel wrapper that writes partially and then throws `IOException`.
- Throw `IOException` on `force()`.
- Throw an error on `close()`.
- Throw `AtomicMoveNotSupportedException`.
- Throw `AccessDeniedException` on delete.

The interface should reflect the critical operations of the storage protocol rather than becoming an overly broad framework. Test doubles must accurately model failure timing and bytes written, otherwise partial-write recovery will not be properly tested.

## 17. Testing partial writes

`FileChannel.write(ByteBuffer)` does not guarantee draining the entire buffer in a single call. Correct code must loop until the buffer is exhausted:

    int zeroProgress = 0;
    while (buffer.hasRemaining()) {
        int written = channel.write(buffer);
        if (written == 0) {
            if (++zeroProgress > 16) {
                throw new IOException("FileChannel made no write progress");
            }
            Thread.yield();
        } else {
            zeroProgress = 0;
        }
    }

With regular file channels, operations usually make progress, but abstractions/test providers can return 0 or throw errors. The example limits consecutive zero-progress calls to 16; tune the retry policy to match the provider and application timeout.

Tests should cover:

- Full write in a single call.
- Write split into multiple short chunks.
- Partial write followed by `IOException`.
- Full bytes written, then `force` fails.
- `force` succeeds, then `close` fails.

After every failure, verify that the temp file is never published as a complete file and that the old target file remains valid.

## 18. Testing atomic writes under out-of-space conditions

A safe-replace procedure typically does:

1. Create a new temp file in the same directory/filesystem as the target.
2. Write the entire payload.
3. Force the temp file per the durability contract.
4. Re-read and validate checksum/format.
5. Atomically move temp to target.
6. Sync directory metadata if required and supported by the platform protocol.

Fault points to inject:

| Fault point | Required outcome |
| --- | --- |
| Temp creation | Old target unchanged |
| Mid-payload write | Incomplete temp is never published |
| Force temp | Commit is not acknowledged |
| Validate temp | Old target preserved |
| Atomic move | Old target or protocol-defined recoverable state |
| Directory sync | Do not claim durability beyond verified semantics |
| Temp cleanup | Record orphan for later cleanup without masking primary error |

Temp files should be on the same filesystem as the target when atomic move is needed. Never silently fall back to copy-and-delete while still claiming atomicity.

## 19. Force and close can surface delayed errors

Some write errors are reported only on `flush`, `force`, or `close`. Thus, testing only that `write()` returned normally is insufficient.

For example:

    try (FileChannel channel = FileChannel.open(
            temp,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE)) {
        writeFully(channel, payload);
        channel.force(true);
    }

Test wrappers should simulate errors in:

- `write()`.
- `force()`.
- `close()`.

With try-with-resources, an exception in `close()` becomes a suppressed exception if the body already threw. Tests should verify that the original exception is preserved and the suppressed exception is recorded, rather than replacing an initial `ENOSPC` error with an unrelated cleanup failure.

## 20. Preserving the old file when temp write fails

This is the core invariant of safe replace:

    old target: valid generation A
    write temp: generation B
    failure: ENOSPC
    expected: target remains generation A

Tests should:

1. Write initial target with payload A.
2. Inject an error after N bytes while writing payload B.
3. Call `safeReplace`.
4. Verify `safeReplace` throws an error.
5. Read the target and verify its checksum still matches A.
6. Verify the incomplete temp file is not referenced by `CURRENT`/manifest.
7. Run cleanup/recovery and verify A remains usable.

Do not merely assert that an exception was thrown. Inspect the post-failure state of files and metadata.

## 21. Testing atomic move across filesystems

`Files.move(source, target, ATOMIC_MOVE)` may throw `AtomicMoveNotSupportedException` if the provider lacks support. Moves across two different filesystems generally cannot be guaranteed atomic.

Tests must verify:

- Temp files are created on the expected filesystem.
- `ATOMIC_MOVE` is requested when the contract requires atomicity.
- If unsupported, the application halts or uses a designed fallback protocol.
- The old target is not deleted before the new commit.
- Recovery can identify temp, target, and manifest files after a crash.

Do not test by assuming every local machine shares identical semantics. Run integration tests on the deployment filesystem, especially when using network shares or container volumes.

## 22. Testing missing files during recovery

Recovery typically depends on multiple interdependent files:

- `CURRENT`/manifest.
- Snapshot.
- WAL segments.
- Checkpoint metadata.
- Checksum/manifest backups.

Build fixtures missing one file at a time:

| Missing file | Expected outcome |
| --- | --- |
| Optional cache | Rebuild cache |
| Required manifest | Run metadata recovery or halt safely |
| Snapshot referenced by manifest | Do not pretend another snapshot substitutes if sequence differs |
| WAL in middle of replay range | Reject recovery points past the gap |
| Checksum sidecar | Re-verify per protocol or reject |
| Encryption key | Report missing dependency; do not create empty data |

Recovery must distinguish "no data" from "unable to read data." Never synthesize defaults to hide missing required files.

## 23. Testing permission changes at runtime

Access permissions can change while the application is running:

1. The application opens the store successfully.
2. An operator modifies ACLs or remounts the volume read-only.
3. The next request attempts to create a temp file or append to the WAL.
4. I/O fails.

Tests must verify the application:

- Stops acknowledging commits when durable writes fail.
- Does not lose existing files.
- Switches to read-only/degraded mode if policy permits.
- Emits alerts logging the exact operation and path.
- Retries with backoff rather than hot-looping.
- Resumes writes without duplicates once permissions are restored.

An already-open channel may continue working or fail depending on the OS, handle, and operation. Never assume ACL changes take effect uniformly across all platforms.

## 24. Testing disk full during backup or snapshot

Backup/snapshot workflows often create multiple temp files and may need to retain both source and output until commit. When space runs out:

- Output files may be partially written.
- The new manifest must not be published.
- Temp files may remain behind.
- Cleanup itself may fail because the filesystem is full.
- Immediate retries may repeatedly hit the same error.

Tests must verify:

- The existing backup remains valid.
- The manifest does not point to an incomplete backup.
- Operation state clearly records `FAILED`/`RETRYABLE` or equivalent.
- Temp artifacts are recorded for later cleanup.
- Old backups are never deleted to "make room" before the new backup is verified.
- Disk space and quota alerts are emitted.

## 25. Testing with quotas or size-limited volumes

Integration tests can use:

- Dedicated size-limited volumes/partitions inside a VM.
- Loopback filesystems created specifically for testing on supporting platforms.
- User/project quotas on a test filesystem.
- Container volumes with controlled quotas.

Procedure:

1. Create a test volume with a small size limit.
2. Verify the observed `FileStore` and quota.
3. Write data near the limit inside the sandbox.
4. Execute the target operation to trigger `ENOSPC`/`EDQUOT`.
5. Verify invariants and error classification.
6. Stop test processes, unmount if needed, and delete the sandbox volume.

Do not use an ordinary temp directory and assume it has an isolated quota. The test filesystem must genuinely constrain allocation; otherwise the test only checks application logic, not kernel `ENOSPC` behavior.

## 26. Testing space checks and race conditions

An important test:

1. Process A calls `getUsableSpace()` and sees enough room.
2. Process B writes data, nearly filling the volume.
3. Process A starts writing and receives an error.

Expected result: the application still handles `IOException` cleanly even though the preflight space check passed. This proves the code does not treat free-space estimates as reservations.

If the system must guarantee capacity for critical commits, use storage-layer quotas/reservations or a reserve file managed under a verified protocol. Never create a reserve file and delete it right before writing without understanding the race and filesystem semantics.

## 27. Verifying error messages and retry classification

Classify errors at the application layer:

| Category | Examples | Behavior |
| --- | --- | --- |
| Not found | `NoSuchFileException` | Recreate only if optional or bootstrapping |
| Permission | `AccessDeniedException` | Alert operator; no hot retry |
| Capacity | `IOException`/`FileSystemException` due to `ENOSPC`/`EDQUOT` | Stop writes, preserve old data, alert, conditional retry |
| Transient I/O | Temporary device/network failure | Bounded retry if operation is idempotent |
| Format/integrity | Checksum mismatch, invalid header | Quarantine/restore; never retry identical bytes endlessly |
| Unsupported operation | Atomic move unsupported | Use designed fallback or halt |

Do not rely solely on error message strings for classification. Use exception types where provided by the provider, reason/path, operation context, and environmental details. Avoid retrying every `IOException` because permission errors or out-of-space failures rarely resolve without external intervention.

## 28. Testing retries and idempotency

A write may fail after partial side effects have occurred. Retries must determine whether the previous attempt already committed.

Test:

- Failure before creating temp.
- Failure after creating temp.
- Failure after partial write.
- Failure after force but before publish.
- Failure after move but before caller response.
- Caller retrying with the same operation ID.

Results must ensure no duplicate logical records are created, no other generation is overwritten, and no committed file is deleted. Use transaction IDs, sequences, manifest commit points, or journals to determine state.

## 29. Cleaning up after errors without masking the primary error

Temp cleanup can fail for the exact same `ENOSPC` or `AccessDenied` reason. Never replace the primary exception with a cleanup exception.

Example:

    IOException primary = null;
    try {
        writeAndPublish(temp, target);
    } catch (IOException e) {
        primary = e;
        throw e;
    } finally {
        try {
            Files.deleteIfExists(temp);
        } catch (IOException cleanupError) {
            if (primary != null) {
                primary.addSuppressed(cleanupError);
            } else {
                throw cleanupError;
            }
        }
    }

This illustrates suppressed exceptions; production code must handle the case where `temp` has already been moved to `target` and avoid mistakenly deleting the target file. Usually, manage temp/published state explicitly and clean up only the staging path owned by the operation.

If cleanup fails, record the orphan for a cleaner to handle later. Never retry deletion infinitely inside `finally`.

## 30. Organizing tests with temporary directories

Each test should create its own root:

    Path testRoot = Files.createTempDirectory("file-store-test");
    Path dataDir = testRoot.resolve("data");
    Files.createDirectories(dataDir);

After the test:

- Close every stream/channel before deletion.
- Delete the tree in bottom-up order.
- Do not follow symbolic links unintentionally.
- Retain logs and fixtures on test failure if needed for investigation.
- Ensure teardown never deletes directories outside `testRoot`.

Never share a fixed directory across parallel tests. Random/unique names prevent tests from overwriting one another.

## 31. Unit tests, integration tests, and system tests

| Test type | Used to verify | Examples |
| --- | --- | --- |
| Unit/fault injection | Error branches and invariant logic | Channel wrapper throwing after N bytes |
| Filesystem integration | Real provider semantics | ACLs, rename, quotas, `ENOSPC` |
| Multi-process test | Cross-process locks and races | Two JVMs writing the same store |
| Crash/restart test | Recovery after failure points | Halting process after force before publish |
| System/recovery drill | End-to-end procedure | Restoring a backup onto a new volume |

Unit tests are fast and repeatable. Integration tests are slower but essential to verify real permissions, quotas, and atomic moves. Neither try to mock all kernel semantics nor use slow integration tests for every simple exception branch.

## 32. Test matrix by operating system and filesystem

A multi-platform application should maintain a matrix:

| Environment | Focus |
| --- | --- |
| Linux local filesystem | POSIX modes, `ENOSPC`, inodes, rename, `fsync` behavior |
| Windows NTFS | ACLs, sharing modes, deleting/renaming open files |
| macOS filesystem | Permissions and atomic replacement semantics |
| NFS/SMB | Network interruptions, lock semantics, stale metadata |
| Container volume | Quotas, read-only mounts, cgroup/storage limits |

You do not need to run the full matrix on every commit if cost is prohibitive. Run unit tests frequently and schedule integration/system tests on dedicated runners. Document which platforms have been verified; never extrapolate results from one filesystem to all others.

## 33. Safe and repeatable CI

CI should:

- Run inside isolated workspace/volume sandboxes.
- Use size-limited volumes for capacity tests.
- Never alter permissions on shared directories.
- Avoid running as administrator/root when testing permission denials.
- Clean up volumes/temp directories after tests even when jobs fail.
- Bound test execution time and disk consumption.
- Save exception-chain logs and test seeds for reproduction.
- Run multi-process tests with timeouts to detect deadlocks.

If a runner lacks support for required quotas or permissions, mark integration tests as skipped with an explicit reason and execute them on an appropriate runner. Never convert skipped tests into passing ones.

## 34. Critical post-failure assertions

Do not verify only the exception:

- Old target remains readable with a valid checksum.
- Manifest/`CURRENT` does not point to an incomplete file.
- No record was acknowledged as committed when `force` failed.
- Partial temp files are never read as valid records.
- Recovery selects the right generation and log range.
- Retries create no duplicates.
- Cleanup never deletes files outside the sandbox or files still referenced.
- Error metrics/logs include the operation ID and category.
- Application enters read-only/degraded mode if policy requires it.

Reliability tests must verify post-failure state, not merely that an error occurred.

## 35. Checklist for testing missing files, permissions, and capacity

- [ ] Classify files as required, optional, rebuildable, and recovery-critical.
- [ ] Test missing file, missing parent, and wrong path-component type.
- [ ] Do not treat `exists()`/`isWritable()` as guarantees for subsequent operations.
- [ ] Test read, write, create, rename, and delete permissions separately.
- [ ] Run permission tests under an appropriately unprivileged account.
- [ ] Test POSIX mode bits and Windows ACLs on matching runners.
- [ ] Test directory traversal/search permissions.
- [ ] Test `ENOSPC`, `EDQUOT`, block exhaustion, and metadata exhaustion.
- [ ] Never fill shared or production volumes.
- [ ] Inject partial writes, `force` failures, and `close` failures.
- [ ] Test unsupported atomic move and target preservation.
- [ ] Verify temp files are never published when preparation fails.
- [ ] Test free-space race after preflight checks.
- [ ] Test retries/idempotency and cleanup errors.
- [ ] Test recovery when snapshots, WAL segments, or manifests are missing.
- [ ] Run integration tests on the deployment filesystem.
- [ ] Verify checksums, manifests, and invariants after every failure.

Testing missing files, access permissions, and insufficient storage requires simulating both immediate failures and delayed failures surfaced after partial writes, `force`, or `close`. Combine fault-injected unit tests with integration tests against real accounts, quotas, and filesystems; always verify old files, manifests, commit points, and recovery state after errors. When these invariants are verified, the application can reject unsafe operations, preserve committed data, and recover deterministically instead of silently creating empty files or returning false successes.
