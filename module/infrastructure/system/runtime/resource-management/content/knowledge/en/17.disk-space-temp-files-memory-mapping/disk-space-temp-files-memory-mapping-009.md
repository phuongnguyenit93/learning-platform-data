# OS-Specific Behavior When Deleting or Replacing Open Files

## 1. Why Does Deleting an Open File Differ Across Operating Systems?

An application may open a file for reading, writing, or memory mapping. While one thread still holds a stream, channel, or mapping, another thread may attempt to delete the file, rename it, or replace the contents at the same path. The outcome depends on the operating system, filesystem, how the handle was opened, and the API used.

On Unix/Linux, a filename inside a directory and the underlying file object opened by a process are two distinct concepts. `unlink()` can remove the name from the directory while open descriptors or memory mappings keep the file object alive. Processes holding descriptors continue accessing the contents; disk space is reclaimed only when no hard links, descriptors, or mappings continue referencing the file.

On Windows, delete and rename operations are governed by the share modes of open handles. If an open handle does not permit delete sharing, deleting or renaming can fail with a sharing violation or access error. When deletion is accepted while another handle remains open, the file may enter a delete-pending state until related references close. Memory mappings can also affect deletion or replacement.

In the **RUNTIME_RESOURCE_MANAGEMENT** module, this behavior intersects file descriptors, disk space, temporary files, memory mapping, and I/O lifecycles. This lesson explains:

- Differences between directory entries, file objects, and open handles.
- `unlink`, `rename`, and replacement on POSIX.
- Delete sharing, delete-pending, and handles on Windows.
- Behavior of Java's `Files.delete()`, `Files.move()`, and `FileChannel`.
- Effects of memory-mapped files and unlinked files on space reclamation.
- Safe file replacement patterns using temporary files.
- Portable testing and diagnosing files still occupying disk space.

## 2. Separating Filenames from File Objects

A path like `/var/data/config.json` is a name used to locate a directory entry. When a process opens the file, the kernel creates or references open file state and returns a descriptor/handle to the process.

Visualize this as:

    Directory entry
      "config.json"
            |
            v
       File object
       / inode
            ^
            |
    Open descriptor / handle
            |
            v
       Application

The name in the directory can be renamed or removed while a process retains a reference to the file object. Therefore, three distinct questions must be answered separately:

1. Does the path still exist for a new process to open?
2. Does an existing process still hold a descriptor/handle or mapping to the file object?
3. Have the data blocks on disk been freed?

A successful delete call typically answers the first question. It does not automatically prove that the second and third questions have also transitioned to closed/freed.

### 2.1. Hard links and symbolic links

A file can have multiple hard links pointing to the same inode on a POSIX filesystem. Deleting one name merely decrements the hard-link count; data persists while another hard link or open reference remains.

A symbolic link is a directory entry containing a target path. On POSIX, unlinking a symbolic link removes the link itself, not the target file. Java's `Files.delete(path)` likewise deletes the object at `path`, deleting the link itself rather than traversing to the target.

Cleanup tests must distinguish regular files from symbolic links. If an application accidentally resolves links before deleting, it can delete unintended targets outside the intended temp directory.

### 2.2. A path can point to a new file after replacement

When a file is replaced by another file at the same path, older descriptors can continue pointing to the old file object while new opens receive the new file object. Thus, two readers using the name `config.json` can read two different versions if one opened before replacement and the other opened after.

This behavior enables atomic configuration or artifact replacement, provided you track which readers still hold old versions and when old versions are reclaimed.

## 3. POSIX unlink: Removing the Name While Keeping the File Open

On POSIX, `unlink()` removes a directory entry. If that was the last name for the file yet a process still holds an open descriptor, the file object and its contents persist until the final reference closes.

Example on Linux:

    int fd = open("report.tmp", O_RDONLY);
    unlink("report.tmp");

After `unlink()`:

- The name `report.tmp` disappears from the directory.
- The process holding `fd` can still read the file.
- Other processes cannot open the file by its deleted name.
- Data continues occupying filesystem blocks while the descriptor holds the file.
- Only when the final descriptor and all remaining hard links close/are removed can the filesystem reclaim the inode and data blocks.

This explains how a process can fill a disk even though no large files appear in directory listings.

### 3.1. Deleted-but-open files

On Linux, `/proc/<pid>/fd` can show descriptors pointing to paths suffixed with `(deleted)`. The `lsof` utility can list unlinked files that remain open.

A log file rotated via rename/unlink while the JVM keeps writing to the old stream is a classic case. The JVM continues writing to the old file object while the current log path points to a new file. Unless the logger reopens properly, data keeps flowing into the unlinked file and disk space is not reclaimed.

### 3.2. Space is reclaimed only when the final reference disappears

For data blocks to be freed, no hard links and no descriptors, mappings, or kernel references can remain on the file object. Closing one descriptor is insufficient if another descriptor created via `dup()`, inherited by a child process, or held by a memory mapping still exists.

Therefore, when investigating disk space, check both open FDs and mappings—not only directory filenames.

## 4. POSIX rename and Replacing Open Files

On POSIX, `rename()` updates a directory entry. When replacing an existing target file with a source file on the same filesystem, `rename()` is generally atomic with respect to path lookups: processes inspecting the path observe either the old file or the new file, never an intermediate missing-path state.

Example:

    write("config.json.tmp");
    fsync(temp_fd);
    rename("config.json.tmp", "config.json");

After `rename` succeeds:

- The path `config.json` points to the new file.
- Descriptors that opened `config.json` earlier still reference the old file.
- Readers opening `config.json` after the rename receive the new file.
- The old file is reclaimed once no descriptors, mappings, or hard links retain it.

Atomic rename does not automatically switch active readers onto the new file. Existing readers continue reading the old file object.

### 4.1. Same filesystem is a critical requirement

POSIX atomic rename generally requires source and target to reside on the same filesystem. If the temp file lives on a different filesystem, `rename` can fail with `EXDEV`. The application must then copy to the target filesystem and publish via another protocol; copying does not share rename's atomicity.

Therefore, when atomic replacement is needed, create temp files in the same directory or at least on the same filesystem as the target.

### 4.2. Atomic visibility differs from crash durability

Atomic rename prevents readers from seeing a partially written destination file. It does not by itself guarantee data survives power loss or kernel crashes.

When strict durability is required on POSIX, workflows typically flush temp file contents to storage before renaming, and synchronize directory metadata as required by the filesystem/platform. `FileChannel.force(true)` or `fsync()` serves its specific role; directory synchronization lacks a uniform portable API across all runtimes.

Never conflate atomic visibility with durable commit.

## 5. Windows: Share Modes and Delete-Pending

On Windows, when opening a file, the caller specifies sharing permissions for other handles—typically combinations of `FILE_SHARE_READ`, `FILE_SHARE_WRITE`, and `FILE_SHARE_DELETE`. If an open handle does not permit delete sharing, delete or rename attempts from another handle/process can fail with sharing violation or access denied errors.

This differs from POSIX, where unlinking an open file is normally allowed.

### 5.1. FILE_SHARE_DELETE

When all relevant handles are opened with delete sharing enabled, the OS can accept a delete request while handles remain open. Actual removal may be deferred until related handles and mappings close.

Exact details depend on APIs, filesystems, sharing flags, and existing handles. Never assume all open files on Windows can be deleted immediately or that all open files are undeletable.

### 5.2. Delete-pending

A file can enter a delete-pending state. In this state, the path can no longer be opened normally by new callers, while the object persists for already-open handles until deletion conditions finish.

If an application hits errors deleting an open file on Windows, check:
- Which handle holds the file?
- Does that handle permit `FILE_SHARE_DELETE`?
- Do memory-mapped views or section objects remain active?
- Is an antivirus, indexer, or external process holding the file open?
- Does the API require closing handles before renaming/deleting?

Never use infinite retries to mask sharing violations. Close application-owned resources, apply bounded retries only if errors are confirmed transient, and log remaining open handles.

### 5.3. Never apply POSIX semantics to Windows

A design relying on unlinking an open file and continuing to read via an open descriptor may work on Linux yet fail on Windows. For portable applications, structure lifecycles to close handles before deletion/replacement or implement platform-specific strategies.

## 6. Behavior of Java Files.delete() and deleteIfExists()

Java NIO provides:

    Files.delete(path);
    boolean deleted = Files.deleteIfExists(path);

`delete()` throws `IOException` if deletion fails. `deleteIfExists()` returns `false` when the path does not exist, yet still throws `IOException` if the operation fails.

Java does not guarantee identical behavior across all filesystem providers for open files. Behavior depends on OS and provider. On POSIX, deletion can remove the name while descriptors stay open. On Windows, deletion can fail if open handles omit delete sharing.

### 6.1. File.delete() vs. Files.delete()

`File.delete()` returns a `boolean`, providing minimal diagnostic detail on failure. `Files.delete()` throws exceptions allowing differentiation among `NoSuchFileException`, `DirectoryNotEmptyException`, `AccessDeniedException`, or other I/O errors.

For production error handling, prefer the NIO API and log specific causes. Never flatten every `IOException` into "file does not exist."

### 6.2. Deleting directories differs from deleting regular files

Directories are generally deletable only when empty under API/filesystem semantics. If entries remain inside, `Files.delete()` throws `DirectoryNotEmptyException`. Recursive deletion must establish symlink semantics so it never follows links outside the temporary directory tree.

### 6.3. deleteOnExit is not production cleanup

`File.deleteOnExit()` schedules deletion for normal JVM shutdown. It fails to clean up on process kills, crashes, or host power loss; registrations also accumulate in long-lived processes. Never use `deleteOnExit` as the temp file management mechanism for continuous-load servers.

Prefer try-with-resources, cleanup in `finally`, and a controlled startup or scheduled orphan sweeper.

## 7. Java Files.move() and Atomic Replacement

Java NIO uses `Files.move()` to rename or relocate files:

    Files.move(source, target, StandardCopyOption.REPLACE_EXISTING);

`REPLACE_EXISTING` requests replacing `target` if it exists, within provider capabilities. On Windows, this can fail if `target` or `source` is held open without sharing modes permitting replacement.

You can request an atomic move:

    Files.move(
        temporary,
        target,
        StandardCopyOption.ATOMIC_MOVE,
        StandardCopyOption.REPLACE_EXISTING
    );

### 7.1. Portability limits of ATOMIC_MOVE

If the provider does not support atomic moves, Java throws `AtomicMoveNotSupportedException`. When `ATOMIC_MOVE` is specified, other copy options are ignored per the API contract, and behavior when `target` already exists is implementation-dependent: a provider may replace `target` or reject the move.

Therefore, never assume combining `ATOMIC_MOVE` and `REPLACE_EXISTING` replaces existing targets identically across all providers. Test on your deployment filesystem and define explicit fallbacks.

### 7.2. Fallbacks must not silently break atomicity

If atomic move is unsupported, falling back to copy-then-delete can expose partially written target files to readers. When correctness requires atomic visibility, fail explicitly or adopt another publishing protocol with acceptable semantics; never silently downgrade guarantees.

### 7.3. Metadata of the replacement file

When replacing `target` with a temp file, the new file may have different permissions, owner, ACLs, timestamps, or metadata from the old file. If preserving metadata is required, copy/apply it per policy before publishing.

Also account for file watchers, backup agents, and processes reading the old file. Atomic replacement swaps only the directory entry; it does not update existing caches or open handles.

## 8. Memory-Mapped Files and Deletion/Replacement

Memory mapping maps file contents into the process's address space. In Java, `FileChannel.map()` returns a `MappedByteBuffer`.

A key characteristic of `FileChannel` mappings is that once established, the mapping does not depend on the creating `FileChannel`; closing the channel does not invalidate the mapping. Mappings have independent lifetimes, and buffers can retain file mappings after channels close.

### 8.1. POSIX mapping after unlink

On Unix/Linux, an unlinked file remains accessible via existing memory mappings. The filename disappears while the mapping retains the underlying pages/file object. Disk blocks are reclaimed only when the mapping and all other references disappear.

Consequently, closing `FileChannel` while holding a `MappedByteBuffer` does not ensure disk space is freed.

### 8.2. Windows mapping and delete/replace

On Windows, active file mappings/sections and open handles can block deleting or replacing a file depending on share modes and APIs. All related views and handles may need to close before delete/rename succeeds.

Portable applications should manage mappings as independent resources: define owners, determine when all threads stop accessing them, unmap/close via APIs supported by the runtime, and enforce ordering before deleting files.

### 8.3. Releasing MappedByteBuffer

Traditional JDKs offer no public, portable API to unmap a `MappedByteBuffer` immediately. Mappings are typically released when the buffer and related references become unreachable and are reclaimed by the runtime; timing is non-deterministic.

Newer JDKs provide mapping APIs bound to `Arena`/`MemorySegment` in the Foreign Function & Memory API, allowing lifetime management scoped to an arena. Exact availability depends on JDK version; use only when supported by the target runtime.

Never rely on reflection into internal JDK cleaners as a portable solution. If immediate file deletion/replacement is required on Windows, design mapping lifecycles and unmap APIs compatible with your supported JDK.

## 9. Temporary Files and Safe Publishing Strategies

A common update pattern creates a temp file, writes complete contents, closes/flushes, and replaces the target.

    Path temporary = Files.createTempFile(
        target.getParent(),
        "config-",
        ".tmp"
    );

    boolean published = false;
    try {
        try (FileChannel channel = FileChannel.open(
                temporary,
                StandardOpenOption.WRITE,
                StandardOpenOption.TRUNCATE_EXISTING)) {
            writeContent(channel, data);
            channel.force(true);
        }

        Files.move(
            temporary,
            target,
            StandardCopyOption.ATOMIC_MOVE,
            StandardCopyOption.REPLACE_EXISTING
        );
        published = true;
    } finally {
        if (!published) {
            Files.deleteIfExists(temporary);
        }
    }

This is a skeleton; adjust creation options, permissions, provider choices, and durability settings to match your environment. If atomic move is unsupported, handle it explicitly rather than silently falling back to non-atomic copy.

### 9.1. Create temp files on the same filesystem

Placing the temp file in the same directory as the target maximizes the chance that source and target share a filesystem—the typical prerequisite for atomic rename. Never create temp files on a different system filesystem and expect atomic renames.

### 9.2. Close the writer before moving

Closing streams/channels before publishing flushes wrapper buffers and prevents the writer's own handle from blocking replacement on certain platforms. If durability is required, force/sync prior to moving per your storage contract.

### 9.3. Cleanup on publish failure

If writing or moving fails, delete the temp file. Yet cleanup itself can fail due to sharing violations, permissions, or disk/filesystem errors. Log cleanup failures and keep a path to sweep orphaned files later.

Never delete temp files solely by filename prefix if another process could be using them. Scavengers must verify owners, age thresholds, locks/leases, or metadata to avoid deleting active temp files.

## 10. Log Rotation and Files Being Written

Log rotation is a real-world example of open files being renamed or replaced.

On Linux, a process can keep writing to a renamed or unlinked file via its old FD. Creating a new file at the same path does not switch the logger to a new FD. Unless the logger is signaled or configured to reopen, logs continue writing into the old file and disk usage may not drop.

On Windows, renaming/deleting logs can fail if the logger holds handles without delete sharing. Logging frameworks normally provide built-in rolling policies; rely on the framework's lifecycle and policies instead of externally deleting open files.

After rotation, verify:
- The logger switched to the new file.
- Old FDs/handles closed.
- No deleted-but-open files consume disk space.
- Retention policies do not delete files currently read by consumers or backup agents.
- Retries when files are locked are bounded and instrumented.

## 11. Impact of Open Handles on Disk Space

A file that has been unlinked or marked for deletion can still consume disk space while handles or mappings remain alive. On Linux, this causes:

- `du` to omit the file because its name no longer exists in the directory tree.
- `df` to still report those blocks as used on the filesystem.
- `lsof` to display deleted-but-open files.
- `/proc/<pid>/fd` to show symlinks pointing to `(deleted)` files.

This is a frequent cause of discrepancies between `df` and `du`.

### 11.1. Investigating on Linux

Useful commands:

    lsof +L1
    lsof -p <pid>
    ls -l /proc/<pid>/fd
    df -h
    du -xhd1 /var

`lsof +L1` locates files with low link counts/unlinked yet open according to tool support. Inspect owning processes, FDs, sizes, and open durations. Close the owning resource or perform a controlled restart after identifying the root cause.

### 11.2. Disk space does not always drop immediately after close

Filesystems may use delayed allocation, journals, or snapshots. Reported free space may update via background mechanisms. Other hard links, snapshots, or filesystem features can also retain blocks. Verify the underlying cause before concluding a descriptor leaked.

### 11.3. Containers and volumes

In containers, temp files may live on the writable layer, `tmpfs`, or mounted volumes. Limits and space accounting differ across them. Deleting a file inside a container does not guarantee immediate host space reclamation if volumes, overlay layers, or snapshots hold references.

Monitor container, mount, and node filesystems together. Enforce quotas/ephemeral-storage budgets for temp files so upload or mapping tasks cannot create unbounded files.

## 12. Testing Behavior Across Operating Systems

Never write a single test assuming Linux and Windows share identical deletion semantics. Split tests into two suites:

- **Portable contract tests:** verify the application closes resources by ownership, handles `IOException`, and cleans up temp files per Java API contracts.
- **Platform behavior tests:** verify whether open files can be deleted/renamed, how mappings retain files, and which errors providers return on each specific OS.

### 12.1. Testing POSIX unlink

On Linux, tests can:
1. Create a file and open a `FileChannel`.
2. Delete the path with `Files.delete()`.
3. Confirm the path no longer exists.
4. Continue reading through the open channel.
5. Close the channel.
6. Verify descriptor/file-object release via process-level instrumentation where appropriate.

Do not use `Files.exists(path)` to infer a descriptor is closed; the path may be absent while the channel remains active.

### 12.2. Testing Windows sharing behavior

On Windows, open handles with specific share modes and test delete/rename. Java's `Files` API does not expose all sharing flags portably, so tests may need native helpers or provider/runtime-specific setups.

Never hard-assert that every open `FileChannel` blocks deletion, because providers may open handles with varying sharing flags. Tests should fix the open mechanism and environment.

### 12.3. Testing memory mappings

Mapping tests should verify:
- Mappings remain usable after `FileChannel` closes per contract.
- File deletion/replacement behavior is verified per OS.
- Mappings are released when owners close/unmap using available APIs.
- No tests rely on GC running immediately to release mappings.
- Temp directories are not deleted before mappings are cleaned up on platforms that prohibit it.

### 12.4. Testing atomic replacement

Run reader threads continuously opening the path while a writer builds temp files and replaces it. Readers should observe only complete old or complete new versions when the provider genuinely supports atomic moves under the tested contract.

Run tests on the actual deployment filesystem; network filesystems, container volumes, and other providers can differ significantly from local filesystems.

## 13. Races Between Readers, Writers, and Deletes

Design explicitly for these races:

- Reader opens file right before replacement: reader keeps the old version.
- Reader opens file right after replacement: reader gets the new version.
- Delete runs while writer is open: outcome depends on OS/share mode.
- Temp cleanup runs while async writer is still writing: deletion may fail or corrupt the operation.
- Two writers publish concurrently: requires application-level versioning, locking, or atomic compare-and-swap.

Atomic rename does not resolve logical conflicts between concurrent writers. If both write temp files and replace, the second writer to finish can overwrite newer data with older data. Enforce versioning, locks, or serialization.

### 13.1. Never use path existence as a lock

Checking `Files.exists()` before creating or deleting a file is non-atomic and racy. Use `CREATE_NEW`, file locks, or proper coordination mechanisms when exclusive creation is needed.

File locks vary across OSes and filesystems; never rely on advisory locks as a guarantee unless every participant obeys them.

## 14. Operational Runbook When Delete/Replace Fails

When deleting or replacing an open file fails:

1. Record path, operation, OS, filesystem/provider, and exception/error code.
2. Identify the process/handle holding the file.
3. Check for active mappings, streams, channels, log writers, or backup readers.
4. Check handle sharing modes on Windows.
5. Close application-owned resources per lifecycle rules.
6. If the operation is retryable, use bounded retries with backoff and deadlines.
7. If unlinked on Linux yet disk usage does not drop, hunt for open FDs/mappings.
8. If temp files remain after crashes, confirm no other process uses them before deleting.
9. Emit metrics for temp file counts, temp bytes, delete failures, and cleanup latency.
10. Expand disk quotas or change policies only after understanding root causes.

Never force-close handles in unrelated processes or wipe entire temp directories without establishing ownership. Doing so can corrupt running jobs or in-flight publishes.

## 15. Common Mistakes

1. Assuming deleting a path immediately frees the file object and disk space.
2. Applying POSIX unlink assumptions to Windows.
3. Thinking closing `FileChannel` unmaps `MappedByteBuffer`.
4. Using `deleteOnExit` as primary cleanup for long-running servers.
5. Putting temp files on a different filesystem and expecting atomic renames.
6. Assuming `ATOMIC_MOVE` always replaces existing targets across all providers.
7. Falling back to copy/delete while still claiming atomic visibility.
8. Forgetting to close writers before moving/replacing.
9. Deleting temp files still in use by async tasks.
10. Ignoring suppressed exceptions when cleanup fails.
11. Using `Files.exists()` as a synchronization lock.
12. Overlooking hard links, duplicated descriptors, or child processes.
13. Seeing `df` and `du` diverge and immediately resizing disks without checking deleted-open files.
14. Retrying sharing violations infinitely.
15. Forgetting permissions/ACLs on the replacement file after atomic replacement.
16. Assuming file watchers and existing readers switch to the new file automatically after rename.

## 16. Review and Testing Checklist

Before shipping file deletion or replacement logic, confirm:

- Owners of streams, channels, and mappings are explicitly defined.
- All success/error/cancel paths close resources per contract.
- Code distinguishes paths, directory entries, and file objects.
- POSIX behavior is tested separately from Windows behavior.
- Hard links, symbolic links, and descriptor duplication are accounted for.
- `FileChannel` close is never confused with mapping release.
- Temp files are created on the same filesystem when atomic moves are required.
- Unsupported `ATOMIC_MOVE` and target-exists behavior have explicit policies.
- Metadata, permissions, and ACLs on replacement files are properly applied.
- Writers are flushed/forced and closed before publishing.
- Temp cleanup includes `finally` and a safe scavenger.
- Async operations terminate before channels/mappings close.
- Log rotation reopens new files and closes old FDs.
- Linux runbooks cover `/proc`, `lsof`, and `df`/`du` for deleted-but-open files.
- Windows runbooks cover sharing violations and open handles/mappings.
- Tests use latches/barriers to exercise races among reads, writes, cancels, and deletes.
- Metrics cover temp disk usage, open handles, delete failures, and cleanup latency.

Deletion and replacement behavior on open files depends on how the operating system manages filenames, handles, and mappings. POSIX normally permits removing names while descriptors keep files alive; Windows can reject or defer deletion depending on share modes and mappings. Design clear ownership, place temp files on the same filesystem when atomic replacement is required, and test directly on your target deployment platform to avoid FD leaks, trapped disk space, and corrupted publishes.
