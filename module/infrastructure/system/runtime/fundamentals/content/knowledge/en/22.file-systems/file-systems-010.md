# Out-of-Space Errors, Missing Files, and Files Modified During Use

## 1. Why can file operations fail partway through?

A file write operation is not always a simple all-or-nothing step from start to finish. Disk space can run out after a program has written part of the data; a user quota may be exceeded; a file may be deleted or renamed while open; another process may modify content concurrently; or the machine may lose power before data is durably persisted.

Three common problem groups:

- **Storage resource exhaustion:** insufficient blocks, inodes, quota, or required resources to finish an operation.
- **Missing or replaced files:** the filename is deleted, renamed, moved, replaced, or the storage object becomes inaccessible.
- **Concurrent modifications:** another process writes, truncates, renames, or replaces the file while the program is reading or writing.

These events can produce partial data, inconsistent states, or outcomes differing from what the program expected. Opening a file successfully does not guarantee subsequent operations will succeed; a write returning success does not always mean data is durable across power loss.

This lesson belongs to the **File Systems** chapter of the **RUNTIME_FUNDAMENTALS — Understanding Language-Independent Runtimes** module. Runtime here refers to the runtime of programs and software in general, not specific to a single programming language. The principles apply to applications, OS processes, runtimes, services, containers, and storage systems; exact error details and APIs depend on the filesystem, OS, hardware, and configuration.

After this lesson, learners will be able to:

- Distinguish running out of space, running out of inodes, and exceeding quotas.
- Identify partial write failures and handle short writes.
- Distinguish data in the page cache from durable data.
- Design safe file updates using temporary files and atomic renames where appropriate.
- Understand the difference between deleting a filename and closing an open handle.
- Analyze races when a file is modified, truncated, renamed, or replaced while in use.
- Choose appropriate locking, snapshots, versioning, or metadata checks.
- Handle errors, recover data, and diagnose storage failures.

## 2. Storage space is not just free bytes

When an application reports "disk full," the cause is not necessarily that the entire device has zero free bytes. File systems and storage stacks manage multiple resource types:

- **Data blocks/extents:** regions storing file contents.
- **Inodes or file records:** metadata describing files, directories, and ownership on certain filesystems.
- **Quotas:** limits on capacity or object counts per user, group, project, or tenant.
- **Metadata space:** space reserved for journals, index trees, allocation metadata, or filesystem structures.
- **Reserved space:** capacity held back for administrative or system operations.
- **Open handles and system limits:** not disk capacity, yet can cause file open/create operations to fail.

Therefore, reported free space does not prove a specific operation will succeed. One user can exceed a quota while the volume still has plenty of space; a filesystem can run out of inodes while data blocks remain; a directory may fail to create files due to permissions or file-count limits.

## 3. Block exhaustion, inode exhaustion, and quota exceeded

| Condition | Meaning | Common Symptoms |
| --- | --- | --- |
| **Block exhaustion** | No suitable data regions remain to allocate. | Appending data or creating large files fails. |
| **Inode exhaustion** | No metadata records remain to create new files/directories on inode-based filesystems. | Cannot create new files despite free bytes remaining. |
| **Quota exceeded** | User/group/project exceeded allocated limit. | One user cannot write while others still can. |
| **Metadata exhaustion** | Required metadata resources are depleted. | Renaming, creating directories, or metadata updates fail. |
| **File/handle limit** | Open handle or object limit reached. | Opening new files fails despite available storage capacity. |

Specific error codes vary across operating systems and APIs. On POSIX systems, ENOSPC typically indicates no space left on the device/filesystem; EDQUOT indicates quota exceeded; EMFILE/ENFILE relate to file descriptor limits. On other platforms, errors may surface via different codes or exceptions.

### 3.1. Creating small files can still fail

An application writing many tiny files can exhaust inodes or metadata before consuming all byte capacity. For example, a cache creating millions of few-byte files may encounter file-creation errors even when disk usage reports ample free space.

When diagnosing, inspect file counts, inodes, quotas, and handle limits—not just disk-usage percentages.

## 4. File writes do not always write all requested bytes

A write call may write fewer bytes than requested. This phenomenon is called a **short write**. It can occur due to signals, API limits, filesystems, devices, sockets, or resource conditions.

For example, a program attempts to write 10,000 bytes, yet the API reports only 4,096 bytes written. The remainder has not been written; the program must continue from the appropriate offset or handle the error.

~~~text
offset = 0
while offset < buffer.length:
    n = write(handle, buffer[offset:])

    if n is error:
        handle_error
        stop_or_retry_by_error_type

    if n == 0:
        handle_no_progress

    offset += n
~~~

This is pseudocode. Actual APIs may return byte counts, status codes, exceptions, or require dedicated handling for interrupted operations.

### 4.1. Never assume a single write completes everything

If a program calls write once and marks the file complete, data can silently be truncated or missing. Check the actual bytes written, handle errors, and publish the file as complete only after all content has been written per contract.

### 4.2. Partial writes before failure

When disk space runs out mid-way, part of the content may already be written. The destination file may exist yet be truncated or hold incomplete data. Never treat a file's mere existence as proof of valid data.

## 5. Errors can surface at write, flush, or close

The data path usually spans multiple layers:

1. The application hands data to the library/runtime.
2. Data may sit in application or library buffers.
3. The operating system receives data and may hold it in the page cache.
4. The filesystem allocates blocks/metadata and schedules writes.
5. The storage device executes writes via its own mechanisms.

Due to buffering and delayed allocation, out-of-space or device errors may only be reported at a subsequent flush, fsync, or close call, depending on the API/filesystem.

~~~mermaid
flowchart TD
    A["Application"]
    B["Library/runtime buffer"]
    C["Kernel / page cache"]
    D["Filesystem / metadata"]
    E["Storage device"]
    A --> B --> C --> D --> E
    E -.->|"write errors may be reported late"| C
~~~

Do not ignore errors on flush or close if data must be stored completely. Some APIs report errors at write; other errors appear only when buffers are pushed down to lower layers.

## 6. Flush, fsync, and durability

The terms flush and sync are used across multiple layers:

- **Flush application buffer:** pushes data out of library/runtime-managed buffers into OS APIs.
- **fsync or equivalent API:** asks the OS to sync file data and required metadata to the storage tier per platform contract.
- **Directory sync:** on some systems, syncing the parent directory is required to strengthen durability of file creation, rename, or deletion.
- **Device cache flush/barrier:** may be required to ensure the device completes writing through internal caches per hardware capabilities and semantics.

Flushing application buffers does not guarantee data reached the device. Conversely, fsync does not necessarily guarantee all directory metadata or hardware cache layers are durable without required steps/hardware support.

**Durability** is the ability of data to survive process, operating system, or power failures per the guarantees of the entire storage stack. Define the exact durability level required by the application.

### 6.1. Write success does not equal durability

Write may mean only that the kernel accepted the data. If power fails before data is durably persisted, updates can be lost. For critical data, use appropriate sync APIs and verify errors at every step.

### 6.2. fsync is not an absolute promise across all devices

Guarantees also depend on the filesystem, mount options, drivers, devices, controllers, and whether caches have power-loss protection. For distributed or network filesystems, semantics also depend on the protocol and server. Applications must understand the specific storage contract rather than treating a sync call as a universal guarantee.

## 7. Safe file updates with temporary files

If writing directly to critical configuration or data files, readers can see partially written content when the process fails. A common pattern is writing to a temporary file and replacing the target file once content is complete.

General workflow:

1. Create a temporary file on the same filesystem/volume as the target file.
2. Write the complete new content, handling short writes.
3. Flush buffers and sync data per durability requirements.
4. Close or finalize the handle per API.
5. Rename/replace the temporary file to the target name using an atomic replacement operation if supported by the platform.
6. Sync the directory if durability of the name change is required.

~~~mermaid
flowchart TD
    A["Create temporary file"]
    B["Write complete content"]
    C["Flush / sync data"]
    D{"Write complete?"}
    E["Keep old target file"]
    F["Atomic rename / replace"]
    G["Sync directory metadata if needed"]
    H["Update complete"]
    A --> B --> C --> D
    D -->|"No"| E
    D -->|"Yes"| F --> G --> H
~~~

If writing fails before the replace step, the old target file can remain intact. Temporary files must be cleaned up per policy, and cleanup must also handle process crash scenarios.

### 7.1. Why should the temporary file be on the same filesystem?

Rename is generally atomic only within the same filesystem/volume per platform semantics. If the temporary file sits on another filesystem, a move may degrade into copy-then-delete, losing atomic replacement. When atomic replace is needed, create the temporary file in the same directory or at least on the same filesystem as the destination.

### 7.2. Atomic visibility and durability are two distinct properties

Atomic rename lets readers observe the target name pointing to either the old version or the new version per system semantics, instead of seeing a copy in progress. However, atomic visibility does not guarantee contents and directory changes survive power loss. Durability may require syncing data before and syncing the directory after rename.

## 8. Deleting filenames and open handles

A file can be opened by a process and then have its name deleted or renamed. Outcomes depend on the operating system and filesystem.

On many POSIX systems, unlink removes a directory entry name. If open file descriptors or other hard links remain, the object and its data can continue existing until the final references are closed/deleted. Processes holding descriptors can keep reading/writing the open object even though the original name is gone.

On Windows, deleting or replacing a file may be constrained by sharing modes and open handles. Outcomes depend on how handles were opened and share/delete flags; deletion may fail or be deferred per system semantics.

### 8.1. Paths and handles are two different things

A path is a name resolved at a point in time. A handle/file descriptor represents the opened object. If the name is replaced after opening, existing handles usually remain attached to the old object, whereas a fresh open with the same path may receive the new object.

Thus, two threads using the same string /data/current.db yet opening at different times may operate on two different objects if the file was replaced between opens.

## 9. Files deleted or renamed while in use

Possible scenarios:

- One process deletes a filename while another has it open.
- One process renames the file to another name.
- One process creates a new file with the same name after the old name was deleted.
- One process replaces the file via rename/replace.
- A parent directory is renamed or a mount changes.

Never deduce handle state from whether the path still exists. If you need to know which version you are working on, store identifying metadata or a version inside the content/handle as supported by the platform.

### 9.1. Losing the name does not mean immediate data loss

On systems supporting unlink while open, data can remain accessible via descriptors. Once the final handle closes, data may be reclaimed and can no longer be reopened via the old name. Applications should not rely on this behavior as a long-term storage mechanism.

### 9.2. Rename and replace can change which object gets opened

If a writer creates a new file and renames it onto the target name, readers holding old handles may continue reading the old version; readers opening after replacement receive the new version. This can be desirable for versioned immutable configurations, yet must be well understood when hot reloads are expected.

## 10. Files truncated or overwritten during reads

One process can truncate a file to length 0 or overwrite contents while another process is reading. A reader may:

- Read the initial part before truncation and hit early EOF.
- Read data from the old version in one portion and the new version in another.
- Observe file size changing between two stat calls.
- Receive I/O errors if the filesystem or device encounters a failure.

There is no general guarantee that a sequence of multiple reads forms a consistent snapshot if a writer can mutate the file concurrently.

### 10.1. Early EOF does not always mean the original file ended

If a file is truncated after a reader opens it, the next read may return EOF at an earlier position than the size the reader observed beforehand. If an application needs the full content of one version, use snapshots, locks, or version validation.

## 11. In-place overwrites and reading mixed content

Suppose a writer updates a large file directly from start to finish while a reader reads. The reader may receive the beginning from the new version and the end from the old version, or vice versa, depending on timing and buffering. That combined result does not correspond to any complete version.

For formats with headers, indexes, or checksums, mixed data can cause parsers to misread sizes, offsets, or structures.

One solution is immutable versions: the writer creates a complete new file and swaps the target name. Another is using locks/snapshots or storing data in versioned transactions.

## 12. File locking: advisory and mandatory

Locking can coordinate multiple processes accessing the same file:

- **Advisory locks:** processes must voluntarily follow the locking protocol. A process ignoring locks can still read/write if system permissions allow.
- **Mandatory locks:** the system may enforce blocking conflicting accesses when locks exist, if supported and configured by the filesystem/OS.

File lock semantics vary widely across platforms. Locks may bind to file descriptors, processes, open-file descriptions, or byte ranges. There are shared/exclusive locks, blocking/non-blocking locks, and automatic release rules when handles/processes terminate.

### 12.1. Locking works only when all parties comply

If one process uses advisory locks while another writes directly without acquiring a lock, data can still be modified mid-read. Thus, file locking protects only protocols joined by all participating writers/readers.

### 12.2. Whole-file vs. range locking

Whole-file locking is simpler yet can lower concurrency. Byte-range locking lets multiple processes work on independent regions, though it complicates managing offsets, overlaps, ordering, and deadlocks.

## 13. Snapshots and immutable files

If readers require a consistent version throughout processing, use snapshots or immutable files:

- Writer writes the new version under a separate name.
- Writer completes data and metadata.
- Writer publishes the new version via rename or manifest/pointer.
- Readers open a specific version and continue using that handle.
- Old versions are cleaned up only when no readers still need them.

~~~text
data-v17.bin  <- reader A is using
data-v18.tmp  <- writer is creating

writer finishes and publishes:
data-v18.bin  <- new version
current       -> data-v18.bin

reader A still uses handle to v17
reader B opens current and uses v18
~~~

This model avoids in-place overwrites. It is especially useful for configurations, indexes, assets, and hot-updated data. Implement policies to clean up old versions, handle mid-step crashes, and ensure manifests never point to incomplete files.

## 14. Versioning and change detection

If locking throughout processing is not feasible, applications can use version numbers, generations, ETags, checksums, or other metadata to detect changed content.

Optimistic validation pattern:

1. Read initial version or metadata.
2. Read/process content.
3. Re-check version/metadata.
4. If changed, discard result and retry or report conflict.

However, comparing size and modification time does not always detect every change: timestamp resolution may be coarse, metadata can be preserved, or changes can occur between checks. Content checksums are stronger yet cost I/O/CPU; writer-managed version tokens can be efficient when the protocol is respected.

### 14.1. File-level compare-and-swap

A system can condition updates on the current version: publish the new version only if the version still matches what the writer read. If another writer updated first, the operation fails with a conflict instead of silently overwriting data.

Ordinary filesystems do not always offer compare-and-swap on file content. Applications may need locks, conditional atomic renames, databases, synchronized manifests, or storage services supporting conditional writes.

## 15. File watchers and change events

Some platforms provide file watchers to notify when files or directories change. Watchers are useful for config reloads, build systems, and data synchronization, yet should not be treated as an exhaustive log of every mutation.

Watchers may:

- Coalesce multiple changes into one event.
- Report a rename as one or multiple events.
- Drop events when queues overflow or watchers are interrupted.
- Report directory changes without detailing full contents.
- Behave differently between local filesystems and network filesystems.

### 15.1. Events are signals to re-inspect

A robust design:

1. Receive event.
2. Debounce/coalesce if bursts of events arrive close together.
3. Re-read metadata and contents from the filesystem.
4. Validate version/checksum.
5. Atomically update application state.
6. Periodically rescan if the watcher reports overflow or lost sync.

Never rely on events alone to reconstruct full change history unless the API explicitly guarantees it.

## 16. Memory-mapped files and concurrent changes

Memory-mapped files map file content into a process's address space. Reading/writing via mappings can be convenient and fast, yet does not automatically create snapshots or synchronization with other processes.

If one process truncates a file while another accesses the mapped region, behavior varies by OS and filesystem; on some systems, accessing removed regions raises signals or exceptions. When a writer modifies content, readers may observe changes per mapping/cache rules.

### 16.1. Synchronizing mappings

APIs like msync or equivalents can request syncing mapping changes to the backing file per platform semantics. This does not replace inter-process locking/versioning. If multiple parties write to the same region, a protocol is still needed to prevent overwrites and protect invariants.

Never assume writes through a mapping are immediately durable. Account for page caches, flush APIs, filesystems, and devices.

## 17. Network filesystems and remote storage

With NFS, SMB, object gateways, or distributed filesystems, file operations traverse networks or servers. Additional factors include:

- Network partitions or timeouts.
- Server restarts or failovers.
- Client-side metadata/content caching.
- Consistency models and leases.
- Lock lease expiration or disconnects.
- Retries after the server executed an operation whose response was lost.

A write call timing out does not clarify whether the server wrote the data. Retrying can duplicate content or overwrite if operations are not idempotent. Use operation IDs, versions, conditional writes, or storage protocols with appropriate semantics.

### 17.1. Remote locks can expire

A lease-based distributed lock can expire when a client pauses or loses connectivity. A stale client could continue writing after the lease passed to a new client. Systems requiring strong consistency need fencing tokens or monotonically increasing versions so storage rejects operations from stale owners.

Do not assume "acquired distributed lock" is sufficient unless the storage layer verifies current ownership per protocol.

## 18. Crash consistency and journals

When a process or machine crashes mid-update, the filesystem may need to recover metadata. Journals or copy-on-write help preserve filesystem structural integrity, yet do not automatically keep application-level logic consistent.

For example, an application updates two files A and B:

1. Writes the new version of A.
2. Crashes before writing B.
3. After restart, A is new while B is old.

The filesystem can still mount cleanly; however, the application invariant between A and B is broken. Multi-file consistency requires transactions, manifests/versions, or commit protocols.

### 18.1. Manifests or commit markers

One approach is writing all data into new versions, syncing as required, and then updating a small manifest to publish the version. Readers only use the version confirmed by the manifest. If a crash happens before the commit marker, new data is not active and can be cleaned up later.

The design must ensure the manifest is never published before the referenced files meet required durability levels.

## 19. Recovering from out-of-space errors

When writes hit ENOSPC, quota exceeded, or similar errors:

1. Stop writing new parts if no progress can be made.
2. Record written byte count and file state.
3. Do not publish temporary files as complete versions.
4. Close/flush handles as possible and handle resulting errors.
5. Retain or delete partial files according to an explicit policy.
6. Free unnecessary cache/temp data if safe.
7. Inspect blocks, inodes, quotas, metadata, and handle limits.
8. Retry only when the underlying cause is likely resolved.

Never delete user data arbitrarily to reclaim space. When cleaning caches or temp files, verify ownership and lifetime to avoid deleting files currently in use.

### 19.1. Avoid infinite retries

If the filesystem stays full, continuous retries waste CPU and flood logs. Use backoff, retry caps, and explicit error states. For quotas, wait for quota adjustments or switch to authorized storage; longer waits alone will not lift quota limits.

## 20. Designing resilient write operations

An important file update workflow should define:

- Must the old target file be preserved until the new version finishes?
- Where do temporary files live and who owns them?
- How are short writes and sync errors handled?
- On crash, how are temporary files identified and cleaned up?
- Is replacement atomic on that filesystem?
- Do parent directories or manifests need syncing?
- How do readers with open handles to the old version behave?
- Can multiple writers update concurrently; who wins conflicts?
- Are checksums/versions used to verify contents?

~~~text
write_new_version():
    temp = create_temp_in_target_filesystem()
    try:
        write_all(temp, content)
        flush_application_buffers(temp)
        sync_file_if_required(temp)
        close_or_finalize(temp)
        atomic_replace_if_supported(temp, destination)
        sync_parent_directory_if_required(destination)
    on_error:
        preserve_old_destination()
        cleanup_temp_if_safe()
        report_failure()
~~~

This is a logical skeleton, not portable code callable identically across every OS. Check semantics of replacement APIs, file sharing, syncing, and directory handles on the deployment platform.

## 21. Diagnosing file failures

When a file goes missing, ends up half-written, or changes unexpectedly, collect:

| Information | Question to Answer |
| --- | --- |
| Path and namespace | Are you accessing the right volume, mount, or container? |
| File identity / handle | Are processes using the same object or two different versions? |
| File size and offset | How many bytes were written/read? Did truncation or short writes occur? |
| Error code | ENOSPC, quota, permission, I/O error, or handle limit? |
| Free blocks/inodes/quota | Which resource is actually exhausted? |
| Open handles | Is a process holding the file or blocking replace/delete? |
| Timestamps/version/checksum | Did content change between reads? |
| Lock owner/wait | Is another writer active or holding a lock long? |
| Flush/sync result | Was data synchronized per contract? |
| Filesystem/device health | Are there device, network, or filesystem errors? |

### 21.1. Symptoms and investigation directions

- **Writing small files fails despite free bytes:** inspect inodes, file-count quotas, and metadata.
- **Write succeeds yet close/flush fails:** inspect delayed allocation, page cache, and device errors.
- **Target file is smaller than expected:** inspect short writes, truncation, mid-way failures, and cleanup.
- **One process reads an old version:** check handles opened prior to atomic replace.
- **Reader receives mixed content:** check in-place writer overwrites and missing snapshots/locks.
- **Deleting file reports in-use:** check handles and platform sharing modes.
- **Watcher misses updates:** check queue overflows, network filesystems, and rescans.
- **Data lost after crash:** check sync ordering, directory durability, and commit protocols.
- **Retries create duplicate data:** check indeterminate timeouts and missing idempotency/version checks.

## 22. Common misconceptions

**"If the disk has free space, creating a file will always succeed."** No. Inodes, quotas, metadata, or handles can be exhausted.

**"A single write always writes the entire buffer."** No. APIs can short write or error after partial writes.

**"Write returning success means data is durable."** No. Data may still sit in buffers or page caches.

**"Close cannot fail because data was already written."** No. Deferred write errors may surface only at flush/close or sync.

**"Unlinking a file invalidates all handles immediately."** No. On many POSIX systems, open descriptors continue referencing the object; Windows has distinct sharing/deletion semantics.

**"Atomic rename means data is guaranteed to survive power loss."** No. Atomic visibility and durability are separate properties.

**"Opening a file once lets readers see unchanging content."** No. Writers can truncate or mutate the open object.

**"File watchers are a complete log of all changes."** No. Events can be coalesced, dropped, or reported incompletely.

**"File locks protect against processes that do not use locks."** No. Advisory locks require all parties to comply.

**"A write timeout on a network filesystem means the server never wrote."** No. The server may have executed the operation while the response was lost.

## 23. Self-check scenarios

**Scenario A — Inode exhaustion.** A filesystem has many GB free yet cannot create new files. What should be checked? **Inodes, file-count quotas, and metadata**, not just byte capacity.

**Scenario B — Short write.** An application requests writing 8 KB, and the API reports 3 KB written. Can the file be marked complete? **No.** Write the remaining bytes or handle the error while keeping partial status clear.

**Scenario C — Error on close.** Write returns no errors, yet flush/close fails. Can saving be reported as successful? **No.** Handle deferred write errors and verify required durability levels.

**Scenario D — Atomic replace.** A writer creates a temp file and renames it onto the target name. Do readers holding old handles automatically switch to the new content? **No.** Old handles usually continue referencing the old object; fresh opens receive the new version.

**Scenario E — Unlink.** A POSIX process holds a file open; another process unlinks the filename. Can data still be read via the descriptor? **Yes**, while the descriptor retains the object per system semantics.

**Scenario F — Concurrent truncate.** A reader stats a file at 10 MB; a writer truncates it to 1 MB. Can the reader hit premature EOF? **Yes.** Previously observed metadata does not create a content snapshot.

**Scenario G — Atomic and durable.** Replace rename succeeds, and the machine loses power immediately afterward. Can you assume the new name and new content are guaranteed durable? **No.** Account for data and directory syncing per filesystem/device.

**Scenario H — Advisory lock.** Process A acquires an advisory lock, while process B ignores it and writes directly. Is the data protected? **No.** Advisory locks only coordinate parties adhering to the protocol.

**Scenario I — Network timeout.** A client writes to a server and times out before receiving a response. Can you conclude the server did not write? **No.** Operation IDs, versions, or conditional/idempotent writes are needed to determine outcomes.

**Scenario J — File watcher.** An application reloads configuration only on events. The watcher queue overflows. What should be done? **Rescan the filesystem and verify version/content**, rather than assuming the event stream remains complete.

## 24. Key takeaways

Storage failures can stem from exhausted blocks, inodes, quotas, metadata, or handle limits. Writes may complete only partially; errors can surface late at flush, close, or sync. Consequently, check actual byte counts, handle errors at every layer, and distinguish kernel-accepted data from durable data.

Pathnames and open handles have distinct lifetimes. Files can be unlinked, renamed, replaced, truncated, or overwritten while in use by a process. When a consistent version is needed, use protocol-backed locks, snapshots, immutable versions, or version/checksum validation. For critical updates, same-filesystem temporary files, required syncs, and atomic replacement can preserve old files when new writes fail; atomic visibility must still be distinguished from durability. These principles apply to program and software runtimes in general, independent of programming language.
