# Handling File Modification Risks Between Check Time and Use Time

A dangerous storage bug can occur even when every Java call looks valid: the application checks a path, yet before using it, another process alters the name entry or directory. When the application opens the file, it may access a different object than the one it just inspected. This is a **TOCTOU** (*time of check to time of use*) vulnerability.

For example, an application verifies `uploads/report.json` lies inside a permitted directory and then opens the path for writing. If a process with directory modification rights replaces `report.json` with a symbolic link pointing outside, the write can update a file outside the intended area. Similarly, a subdirectory can be renamed or replaced with a symbolic link after the check.

TOCTOU is not solved merely by `normalize()`, `toRealPath()`, `Files.exists()`, or a one-time attribute check. The proper approach is to minimize check-then-use steps, perform create/open operations atomically where possible, hold references to opened directories or files, restrict directory modification permissions, and clearly design locking, replacement, and recovery workflows.

## How Does TOCTOU Occur?

TOCTOU arises when a decision is made based on the state at check time, while the actual operation executes against a changed state.

```text
Process A                           Process B
-----------                         -----------
1. Check target lies inside root
                                    2. Delete or rename target
                                    3. Create symbolic link target -> outside
4. Open target for writing
5. Write data to target outside root
```

The interval from check step to use step is the *race window*. The wider the window and the more easily another process can modify the directory, the greater the risk.

Problematic code often looks like:

```java
if (Files.exists(target)) {
    // Assumes target is still the entry just checked.
    try (OutputStream out = Files.newOutputStream(target)) {
        out.write(data);
    }
}
```

`Files.exists()` only reports the state observed at the moment of the call. It holds no lock, retains no handle to the checked entry, and does not prevent another process from changing the name before `newOutputStream()` opens the file. Moreover, `Files.exists()` can return `false` when existence cannot be determined due to access errors; never interpret every `false` result as certainty that the entry does not exist.

## Common TOCTOU Scenarios

### Replacing a File with a Symbolic Link

The application checks that a path is a regular file. Afterward, an attacker or racing process deletes the file and creates a symbolic link with the same name. Opening the file by path can follow the link and access a different target.

### Replacing a Parent Directory

The application checks `data/users/42.json`. Meanwhile, the `data/users` directory is renamed and replaced with a symbolic link to another directory. Even if the final file name has not changed, resolving the path on the subsequent open can traverse the new directory.

### Checking Permissions or File Type Before Operating

The application reads `BasicFileAttributes`, confirms the entry is a regular file or checks permissions, and only then opens it. If the entry is swapped between those two steps, the check results no longer describe the entry being opened.

### Checking That a Path Lies Within the Root

The application calls `normalize()` and `startsWith(root)` to block `../`. Yet a component inside the root may be a symbolic link pointing outside. Syntactic checks do not control link and directory state at use time.

### Locking the Wrong Object

The application locks a file with `FileLock`, while another process replaces the file name with a new object. The held lock may remain attached to the already-opened object while the other process opens the new object via the same name. File locks do not lock directory name entries.

## Mitigation Principles

A design that reduces TOCTOU risk typically combines the following principles:

1. **Avoid pre-checking when a direct operation is possible.** Instead of `exists()` then create, use an atomic conditional operation such as `CREATE_NEW`.
2. **Open once and operate through the handle.** After opening succeeds, read/write through the retained channel or stream; avoid closing and reopening by the same path string after checking.
3. **Do not follow symbolic links when disallowed by business rules.** Use `NOFOLLOW_LINKS` in supporting APIs and inspect link entries per policy.
4. **Keep the root directory stable.** Restrict permissions to create, delete, and rename entries in the data tree; do not let untrusted users modify parent directories.
5. **Use operations relative to an already-open directory when high protection is needed.** `SecureDirectoryStream` can reduce path-change risks during processing if supported by the provider.
6. **Coordinate concurrent writers.** Use an inter-process locking protocol and a clear lock-file convention; remember that locks do not stop non-cooperating processes from replacing name entries.
7. **Design replacement and recovery.** Write to a temporary file, verify contents, perform atomic replacement when supported, and have a recovery mechanism if the application stops mid-way.

No single path check replaces all of these principles. The right level of protection depends on who has directory write permissions, the provider, the operating system, and the file system in use.

## Using Atomic Operations Instead of Check-Then-Create

If the goal is to create a new file without overwriting an existing file, there is no need to call `Files.exists()` first. Ask the file system to create it atomically:

```java
Path target = dataDirectory.resolve(fileName);

try (FileChannel channel = FileChannel.open(
        target,
        StandardOpenOption.CREATE_NEW,
        StandardOpenOption.WRITE,
        LinkOption.NOFOLLOW_LINKS)) {

    ByteBuffer buffer = ByteBuffer.wrap(data);
    while (buffer.hasRemaining()) {
        channel.write(buffer);
    }
    channel.force(true);
}
```

`CREATE_NEW` requires creating a new entry and fails if the name already exists. Checking whether the name exists and creating the new entry occur as an atomic operation with respect to file system operations that can affect the directory. If another process creates the name first, the operation fails rather than writing to that entry.

`NOFOLLOW_LINKS` requests not following symbolic links per the provider's contract. With `CREATE_NEW`, an existing name—even a symbolic link—also causes creation to fail; this option makes the no-follow-link policy explicit to the file-opening API. The provider must support the corresponding options; the application must handle errors if unsupported.

This example assumes `dataDirectory` is already established and parent directories cannot be replaced by untrusted parties. `fileName` must also be validated per business rules rather than accepting an arbitrary path. `force(true)` requests flushing file contents and metadata to the storage device, though ultimate durability guarantees still depend on the OS, hardware, and file system.

If business logic requires updating an existing file, `CREATE_NEW` is unsuitable. In that case, a separate update workflow is required, such as writing a new temporary file and publishing via an atomic move operation.

## Open Once and Use the Open Handle

Once opened successfully, perform the needed operations through the same `FileChannel` or `SeekableByteChannel` instead of checking the path and reopening multiple times.

```java
try (FileChannel channel = FileChannel.open(
        target,
        StandardOpenOption.READ,
        LinkOption.NOFOLLOW_LINKS)) {

    ByteBuffer buffer = ByteBuffer.allocate(4096);
    while (channel.read(buffer) >= 0) {
        if (buffer.position() == buffer.capacity()) {
            buffer.flip();
            consume(buffer);
            buffer.clear();
        }
    }

    buffer.flip();
    consume(buffer);
}
```

An open handle represents the resource selected by the open operation per provider and OS semantics. If the path name is renamed afterward, the channel does not simply switch to the new object just because the name changed. However, handling of open, deleted, or renamed file names varies across platforms; do not rely on a Unix- or Windows-specific detail as a portable guarantee.

Opening once does not prevent others from writing to the same object. If a consistent snapshot is needed, the application still requires locking, data versioning, copy-on-write, or an appropriate read/write protocol.

Java NIO does not provide a portable `fstat` API directly on every `FileChannel` to retrieve full `BasicFileAttributes` of the open handle itself. If identity/attribute verification is needed in an environment with competing path changes, prefer relative operations via `SecureDirectoryStream` when supported and control directory permissions. Reading `fileKey()` by path before or after opening does not eliminate race conditions.

## Using `NOFOLLOW_LINKS` Appropriately

Many `Files` methods follow symbolic links by default. If policy requires operating on the name entry without following links, choose APIs supporting `LinkOption.NOFOLLOW_LINKS`.

Example checking the name entry itself:

```java
BasicFileAttributes entry = Files.readAttributes(
    target,
    BasicFileAttributes.class,
    LinkOption.NOFOLLOW_LINKS
);

if (entry.isSymbolicLink()) {
    throw new SecurityException("Symbolic links are not permitted");
}
```

This snippet only describes state at the time attributes were read. If another process can swap the entry right afterward, the result does not protect a subsequent open. Combine it with directory permissions and a no-follow open operation or safe relative operations.

When opening an existing file, you can request not following symbolic links:

```java
try (SeekableByteChannel channel = Files.newByteChannel(
        target,
        Set.<OpenOption>of(StandardOpenOption.READ,
                           LinkOption.NOFOLLOW_LINKS))) {
    // Read through the open channel.
}
```

If the final entry is a symbolic link, the operation fails per the option's contract. However, handling of parent directory components and option support still depend on the provider. `NOFOLLOW_LINKS` on the final entry does not automatically protect intermediate components from being replaced.

## `SecureDirectoryStream`: Operations Relative to an Open Directory

`SecureDirectoryStream` is a form of `DirectoryStream` that supports operations on child entries relative to an already-open directory. When supported by the provider, an application can open the root directory once and then create, open, delete, or move child entries via that directory handle.

The benefit is that operations are anchored to the open directory, reducing reliance on re-resolving the entire path chain from the file system root. If an outer path name is renamed or another directory is placed at the same location, the open stream still refers to the directory it opened, per provider capabilities.

Example opening a child file without following symbolic links:

```java
Path directory = Path.of("data");
Path name = directory.getFileSystem().getPath("report.json");

try (DirectoryStream<Path> stream = Files.newDirectoryStream(directory)) {
    if (!(stream instanceof SecureDirectoryStream<?>)) {
        throw new UnsupportedOperationException(
            "FileSystemProvider does not support SecureDirectoryStream"
        );
    }

    @SuppressWarnings("unchecked")
    SecureDirectoryStream<Path> secure =
        (SecureDirectoryStream<Path>) stream;

    try (SeekableByteChannel channel = secure.newByteChannel(
            name,
            Set.<OpenOption>of(StandardOpenOption.READ,
                               LinkOption.NOFOLLOW_LINKS))) {
        // Read through the handle opened relative to the anchored directory.
    }
}
```

`name` must be a relative path valid for the open directory. Do not pass an absolute path or a path that can escape the anchored directory. For nested directories, open each level via `secure.newDirectoryStream(relativeName, NOFOLLOW_LINKS)` and operate inside the child stream.

Not every provider supports `SecureDirectoryStream`. When unavailable, the application must rely on strict file system permissions, directories managed by trusted processes, and input validation. Never silently assume ordinary `Path` operations share the same race-free guarantees.

## Inter-Process Locking and `FileLock` Limits

When multiple processes write data concurrently, a stable lock file and `FileChannel.lock()` can be used so cooperating processes exclude one another:

```java
Path lockPath = dataDirectory.resolve("store.lock");

// Create once in a trusted directory before writers operate.
try {
    Files.createFile(lockPath);
} catch (FileAlreadyExistsException alreadyCreated) {
    // Reopen the existing lock file below.
}

try (FileChannel lockChannel = FileChannel.open(
        lockPath,
        StandardOpenOption.WRITE,
        LinkOption.NOFOLLOW_LINKS);
     FileLock lock = lockChannel.lock()) {

    updateStore();
}
```

All processes must follow the same protocol: open the exact same lock file, acquire the lock before reading/updating, and release the lock when done. The lock file must reside inside a protected directory, have a stable name, and never be deleted or replaced while processes are using it.

`FileLock` has important limitations:

- Locks are held on behalf of the entire JVM, not as synchronization between threads within the same JVM; add `synchronized`, `Lock`, or in-process synchronization when needed.
- Overlapping lock regions within the same JVM can trigger `OverlappingFileLockException` instead of blocking like a normal thread lock.
- File locks are advisory on many systems; non-cooperating processes can still modify data.
- Locking behavior on network drives, containers, and special file systems can vary.
- Locking a file handle does not lock the path name in the directory. If the lock file is replaced, two processes can accidentally lock two different objects via the same name.

Hence, `FileLock` helps coordinate cooperating writers; it does not replace directory permissions, atomic operations, or symbolic link controls.

## Updating Existing Files Using a Temporary File

To prevent readers from seeing partially written content, a common pattern is creating a temporary file in the same directory, writing completely, calling `force(true)`, and then moving the temporary file to replace the target name if the file system supports atomic moves.

```java
Path parent = target.getParent();
Path temp = Files.createTempFile(parent, ".record-", ".tmp");
boolean published = false;

try {
    try (FileChannel channel = FileChannel.open(
            temp, StandardOpenOption.WRITE,
            StandardOpenOption.TRUNCATE_EXISTING)) {
        ByteBuffer buffer = ByteBuffer.wrap(data);
        while (buffer.hasRemaining()) {
            channel.write(buffer);
        }
        channel.force(true);
    }

    Files.move(temp, target,
        StandardCopyOption.ATOMIC_MOVE,
        StandardCopyOption.REPLACE_EXISTING);
    published = true;
} finally {
    if (!published) {
        Files.deleteIfExists(temp);
    }
}
```

This is a conceptual pattern; verify behavior on the target provider and file system. `ATOMIC_MOVE` may be unsupported, in which case `AtomicMoveNotSupportedException` is thrown. With `ATOMIC_MOVE`, behavior when the target already exists is implementation-dependent; do not assume all providers replace in the same way. If required guarantees cannot be met, the application must abort or use a designed and tested fallback workflow rather than silently treating copy-then-delete as atomic.

The temporary file should reside in the same directory or same file system as the target to increase the chance of an atomic move. Even so, this pattern does not by itself solve TOCTOU if an untrusted process can replace the parent directory between temporary file creation and the move. Restrict directory permissions or use relative operations via `SecureDirectoryStream` when supported by the provider.

`force(true)` requests flushing file content and metadata to the storage device. Ensuring the name entry after a rename also survives power loss may require syncing directory metadata; Java NIO does not provide a portable way to guarantee this across all platforms. Define durability requirements and test in the actual deployment environment.

## Controlling Permissions and Storage Areas

Reducing the ability of untrusted processes to modify paths is usually more effective than trying to detect every race after it occurs.

- Place data directories under ownership of the service account; grant write permissions only to necessary processes.
- Do not store sensitive data in shared directories where other users can create symbolic links or rename entries.
- Separate data directories, temporary directories, and upload directories by access permissions and lifecycle.
- Use application-generated file names or a narrowly formatted ID allowlist; never concatenate arbitrary path strings directly.
- When creating new files, prefer `CREATE_NEW` to avoid overwrites from name races.
- When recursively deleting or traversing trees, specify whether symbolic links are followed; default to not following links unless explicitly required.
- Log errors and operation states for investigation, without unnecessarily logging secrets or sensitive paths.

## Testing for TOCTOU Bugs

Ordinary sequential single-threaded tests rarely uncover race conditions. Create controlled contention scenarios:

1. One thread repeatedly checks and opens a file while another renames, deletes, and recreates entries with the same name.
2. Replace a regular file with a symbolic link during the interval between check and open.
3. Replace a subdirectory with a symbolic link pointing outside the root.
4. Run two processes creating the same name with `CREATE_NEW`; only one process must succeed.
5. Run multiple writers updating through a lock file; verify the locking protocol prevents overlapping writes when all writers cooperate.
6. Test on providers lacking `SecureDirectoryStream` or `ATOMIC_MOVE` support to verify fallback/abort behavior follows policy.
7. Kill the process between writing the temp file, `force`, move, and cleanup; verify state after restart.
8. Verify data outside the root is not read, written, or deleted when the target is swapped with a link.

Tests should verify both sides: valid operations still succeed, while racing or unsafe paths are rejected or handled by recovery workflows. Testing only that no exception is thrown can miss cases where data was written to the wrong location.

## Workflow for Selecting Mitigations

Before implementing file operations, answer these questions:

1. **Who can modify the directory?** If only trusted processes have write access, risk is much lower than in a shared upload directory.
2. **Is the application creating new files or updating existing ones?** Use `CREATE_NEW` for non-overwriting creation; use temporary files and atomic publishing for snapshot updates.
3. **Are symbolic links allowed?** If not, use `NOFOLLOW_LINKS` in supporting APIs and control parent directory components.
4. **Are operations anchored to an open directory needed?** If the environment may be modified concurrently, check `SecureDirectoryStream` and use relative operations when supported.
5. **Are multiple processes writing?** Design a stable lock file, `FileLock` protocol, and in-JVM synchronization; do not rely on locks to stop uncooperating actors.
6. **What happens if the application stops mid-operation?** Define temporary files, manifests, logs, commit points, and recovery procedures.
7. **Has it been tested on the target file system?** Verify atomic move, force, locks, and symbolic links on the real platform.

## Conclusion

TOCTOU occurs when a path or name entry changes between check time and use time. Replace pre-checks with atomic operations such as `CREATE_NEW` where appropriate, open once and use the handle, avoid following symbolic links per policy, keep directories secure, and use `SecureDirectoryStream` when supported by the provider. For data updates, combine temporary files, `force`, atomic replacement, inter-process locking, and recovery procedures. No single `exists()`, `toRealPath()`, or `isSameFile()` check prevents concurrent modification on its own; safety comes from how permissions, operations, and storage protocols are structured end-to-end.
