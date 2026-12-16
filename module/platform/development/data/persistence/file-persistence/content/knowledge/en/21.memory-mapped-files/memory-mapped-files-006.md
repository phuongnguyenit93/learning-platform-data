# Coordinating Mappings with File Resizing and Replacement

Memory mapping lets a program access file contents through a memory address region. This is useful when reading records by offset, scanning large segments, or sharing data among multiple processes. However, a mapping is bound to a byte region of fixed size determined at creation time. It does not grow automatically when the file grows, and it does not automatically stay safe when another process truncates or replaces the file.

If a writer changes the size while a reader is still accessing a mapping, the reader may read inconsistent data, access a region no longer belonging to the file, or encounter operating-system-dependent behavior. If a writer replaces a mapped pathname, old and new processes may observe different file objects; some platforms also reject replacement operations while a mapping remains open.

This lesson explains how to coordinate mappings with resizing and replacement in Java. The safe principle is to define mapping lifetimes, prevent resizing while users remain, use immutable generation files to replace active data, publish an active pointer in a controlled manner, and reclaim old generations only after no readers reference them. The lesson also distinguishes the behavior of `MappedByteBuffer` on Java 17 from `MemorySegment` and `Arena` on Java 22 and above.

## 1. A Mapping Is a Fixed-Size Window

Calling `FileChannel.map(mode, offset, size)` creates a mapped region for the byte slice starting at `offset` with length `size`. This region is not a file object capable of automatically resizing itself.

Example:

~~~text
File at map time:        [------------------------------]  1 MiB
Mapping A:               [----------]                     offset 0, size 256 KiB
Mapping B:                          [----------]          offset 256 KiB

After file grows to 2 MiB:
File:                    [------------------------------------------------------------]
Mapping A and B:         [----------] [----------]        still retain old range
New region:                                          [...] not yet covered by old mappings
~~~

Key points to remember:

- Growing the file does not add capacity to existing mappings.
- To access the new region, you must create a new mapping for that region.
- Shrinking the file while old mappings are still in use can make accessing the trailing region unsafe.
- Replacing a pathname does not guarantee existing mappings automatically switch to the new contents.
- The mapping size must lie within the prepared file range; do not rely on implicit file extension by the OS.

Nor is mapping a transaction. It only provides a way to access bytes; the application must still design locks, record framing, checksums, and commit protocols.

## 2. Three Mapping Types in Java NIO

`FileChannel.MapMode` has three primary modes:

| Mode | Meaning | Writes back to file? |
|---|---|---|
| `READ_ONLY` | Read-only view of mapped region | No |
| `READ_WRITE` | Read and modify mapped region | Yes, per mapping semantics |
| `PRIVATE` | Copy-on-write; edits are private to the mapping | Does not write back to source file |

`PRIVATE` fits when a program wants to edit data temporarily in memory without modifying the file. Do not use it for updates that must be visible to other processes or survive restarts.

To create a `READ_WRITE` mapping, the channel must be opened with write permission. Even though the mapping allows writes, that does not automatically coordinate with other writers. If multiple processes modify byte ranges concurrently, a separate synchronization protocol is required.

## 3. Why Resize and Replace Require a Protocol

Suppose file `records.dat` is mapped by reader A:

1. Reader A maps offset 0, length 1 MiB.
2. Writer B truncates the file down to 512 KiB.
3. Reader A continues accessing offset 800 KiB.

The outcome depends on the platform and filesystem. On some POSIX systems, accessing a mapped page beyond EOF can trigger a memory access fault such as `SIGBUS`. On Windows, resizing or deleting/replacing a file can be blocked while mappings or corresponding handles remain open. Java provides no portable guarantee that this operation always succeeds or that the mapping adjusts automatically.

Replacement scenarios also have differences:

- On systems supporting inode-replacing renames, an old mapping may continue referencing the old file object while the pathname points to the new file.
- On systems with stricter file locking, replace/delete operations may fail while a mapping is open.
- A reader opening the pathname after replacement may read the new generation, while an old reader still uses the previous generation.

Therefore, never treat in-place resize or replace as a harmless operation. Identify which readers hold mappings, who is allowed to change files, and when old generations can be reclaimed.

## 4. Do Not Map Beyond EOF

Before mapping a region, check the file size and ensure the requested range lies within the prepared bounds:

~~~java
long fileSize = channel.size();
long end = Math.addExact(offset, length);
if (offset < 0 || length < 0 || end > fileSize) {
    throw new IOException("Mapping range is outside the prepared file");
}
~~~

This check must use checked arithmetic to avoid overflow when adding `offset` and `length`. If a larger region is needed, extend or create a new file first, `force` per the durability contract, and only then map.

Do not rely on an assumption that `FileChannel.map` will automatically extend the file if the map range exceeds EOF. Behavior in that case is not specified uniformly enough to serve as the basis of a portable storage protocol.

## 5. Mapping Lifecycle on Java 17

On Java 17, `FileChannel.map` returns `MappedByteBuffer`:

~~~java
import java.io.IOException;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static MappedByteBuffer mapReadOnly(Path path, long offset, long length)
        throws IOException {
    try (FileChannel channel = FileChannel.open(
            path, StandardOpenOption.READ)) {
        if (offset < 0 || length < 0
                || Math.addExact(offset, length) > channel.size()) {
            throw new IOException("Invalid mapping range");
        }
        return channel.map(FileChannel.MapMode.READ_ONLY, offset, length);
    } catch (ArithmeticException overflow) {
        throw new IOException("Mapping range overflow", overflow);
    }
}
~~~

Closing `FileChannel` does not mean the mapping has been unmapped. `MappedByteBuffer` has no portable close/unmap method for an application to call deterministically on every Java 17 runtime. Mappings are typically freed when the buffer and related views are no longer referenced and the runtime collects them.

Without deterministic unmapping, avoid workflows requiring immediate truncation or replacement right after discarding a buffer variable. Setting `buffer = null` does not prove the mapping has been released. Nor should you rely on internal APIs like `Unsafe` to force unmapping; that is non-portable and can break across JDK versions.

If frequent replacements are needed on Java 17, prefer creating new generation files and deferring cleanup of old files until mappings are freed per the application and OS lifecycle. On Windows, exercise extra caution because old files may remain un-deletable/un-replaceable while mappings stay open.

## 6. Deterministic Lifetimes with `MemorySegment` on Java 22+

Starting in Java 22, `FileChannel` has a `map` overload returning `MemorySegment` and accepting an `Arena`. The mapping's lifetime is bound to the arena; closing the arena invalidates the segment and releases mapping resources per the API:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;

static void inspectMappedRegion(Path path, long offset, long length)
        throws IOException {
    try (Arena arena = Arena.ofShared();
         FileChannel channel = FileChannel.open(
             path, StandardOpenOption.READ)) {
        if (offset < 0 || length < 0
                || Math.addExact(offset, length) > channel.size()) {
            throw new IOException("Invalid mapping range");
        }

        MemorySegment mapped = channel.map(
            FileChannel.MapMode.READ_ONLY, offset, length, arena);

        long mappedSize = mapped.byteSize();
        // Read data through MemorySegment while arena remains open.
        // Do not let other threads use mapped after arena closes.
    } catch (ArithmeticException overflow) {
        throw new IOException("Mapping range overflow", overflow);
    }
}
~~~

`Arena.ofShared()` allows the segment to be accessed from multiple threads; that does not mean threads are automatically synchronized when writing concurrently. Callers must still protect data with locks or an appropriate protocol. Close the arena only after all threads have stopped accessing the segment.

The Foreign Function & Memory API requires JDK 22 or later. If the project runs Java 17, this example cannot be used without upgrading the JDK; in that case, manage mappings via buffer lifetimes and avoid requiring immediate unmapping.

## 7. `MappedByteBuffer` Has a Size Limit

`MappedByteBuffer` extends `ByteBuffer`, so capacity and access positions are represented as 32-bit integers. In JDKs prior to Java 22, a single mapping is limited to roughly 2 GiB. For larger files:

- Split the file into smaller mapping windows.
- Use `long` offsets to select windows.
- Control window transitions so too many mappings are not held at once.
- On Java 22+, consider `MemorySegment` with `long` sizes, while still accounting for address space and platform limits.

Never assume a multi-dozen-GiB file can be mapped into a single `MappedByteBuffer`.

## 8. Rules Before Shrinking a File

Truncating can lose data and render existing mappings unsafe. A minimal in-place protocol requires:

1. Block new writers and acquire an exclusive lock.
2. Prevent new readers from creating mappings to the changing generation/file.
3. Wait for readers holding mappings to finish or close leases.
4. `force` changes that must be preserved.
5. Ensure no mappings remain that access the truncated region.
6. Call `truncate` to the new size.
7. Force file and directory metadata if durability requirements call for it.
8. Create new mappings for the new size.
9. Re-enable reader/writer access.

If you cannot prove all old mappings have been freed, do not truncate in place. On Java 17, the lack of portable unmap makes this condition difficult to guarantee within the same process. Use a new generation file instead.

## 9. Rules Before Growing a File

Growing a file generally carries less data-loss risk than truncating, yet still requires coordination:

- Readers with active mappings still see only the old region.
- New mappings must be created for the extended portion.
- Headers/manifests must be updated so readers know which region has been initialized.
- Never publish new capacity before the new bytes are prepared.
- If writers and readers share the file, locking is needed to avoid reading new regions while the writer is initializing them.

`FileChannel.truncate(newSize)` only shrinks the file if the current size is larger than `newSize`; it is not an API to extend files. To extend, writers typically write at least one byte at the desired final position or use a suitable system allocation mechanism. After extending, `force` the file before publishing metadata that grants readers access to the new region.

## 10. Example: Growing or Shrinking When No Mappings Remain

The following function must only be called once the caller has guaranteed no mappings or reader leases remain using the file:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void resizeUnmappedFile(Path path, long newSize)
        throws IOException {
    if (newSize < 0) {
        throw new IllegalArgumentException("newSize must not be negative");
    }

    try (FileChannel channel = FileChannel.open(
            path, StandardOpenOption.READ, StandardOpenOption.WRITE)) {
        long oldSize = channel.size();
        if (newSize < oldSize) {
            channel.truncate(newSize);
        } else if (newSize > oldSize) {
            channel.position(newSize - 1);
            ByteBuffer lastByte = ByteBuffer.wrap(new byte[] { 0 });
            while (lastByte.hasRemaining()) {
                int written = channel.write(lastByte);
                if (written == 0) {
                    throw new IOException("File extension made no progress");
                }
            }
        }
        channel.force(true);
    }
}
~~~

This function does not acquire locks itself and does not verify mappings in other processes; those are preconditions of the caller. Writing the final byte can create sparse extents depending on the filesystem. If the application needs guaranteed physical space allocation, platform-specific APIs or adapters are required and must be tested on the target filesystem.

After resizing, never reuse old mappings for the new region. Create new mappings after validating file size and committed headers/manifests.

## 11. Do Not Replace a Mapped File at a Fixed Pathname

A typical safe-replace workflow writes a temporary file and atomically moves it onto the target pathname. With mapped files, handle-lifetime issues arise as well:

- Old readers may continue reading the mapping of the old file.
- New readers opening the pathname may receive the new file's contents.
- On some platforms, rename/delete/replace may fail while the file is mapped.
- Swapping the pathname does not automatically synchronize state in application caches or indexes.

Therefore, do not use the same fixed pathname as the sole identity of content. Place each content version under its own generation name, for example:

~~~text
store/
  generations/
    data-000120.bin
    data-000121.bin
  CURRENT
  publish.lock
  leases/
    data-000120.lock
    data-000121.lock
~~~

The writer creates `data-000121.bin` while old readers continue mapping `data-000120.bin`. Once the new file is written, forced, and verified, the writer updates `CURRENT` so new readers select generation 121. The old file is retained until all old mappings finish.

## 12. Active Pointer Creates a Single Publication Point

`CURRENT` can store the generation ID and manifest checksum:

~~~text
generation=121
file=generations/data-000121.bin
manifestSha256=...
~~~

Readers perform:

1. Read `CURRENT` exactly once per snapshot handle.
2. Parse generation and file ID; accept only relative paths matching a strict grammar.
3. Acquire a lease for the selected generation.
4. Open the generation file and create mappings within file size.
5. Use the same generation for the reader's entire operation.
6. Hold the lease until the mapping is no longer used.

Writers perform:

1. Create a new generation with a unique name.
2. Write and `force` file contents.
3. Verify checksum, length, and record structure.
4. Write a manifest describing the new generation.
5. Acquire the publish lock and re-read `CURRENT` to check the base generation.
6. Write the temporary pointer, `force`, and atomically move to `CURRENT`.
7. Sync directory metadata per platform requirements.
8. Release the publish lock; retain the old generation per leases/retention.

Readers must never re-read `CURRENT` midway and open segments from another generation. A single snapshot handle must stay pinned to one exact generation.

## 13. Writing the Active Pointer via Safe Replace

The following example illustrates writing the pointer. The caller must hold an exclusive publish lock and verify the base generation before calling:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Files;
import java.nio.file.Path;
import java.nio.file.StandardCopyOption;
import java.nio.file.StandardOpenOption;

@FunctionalInterface
interface DirectorySync {
    void sync(Path directory) throws IOException;
}

static void publishCurrent(
        Path storeRoot,
        Path pointerTemp,
        Path current,
        byte[] pointerBytes,
        DirectorySync directorySync) throws IOException {
    Path root = storeRoot.toAbsolutePath().normalize();
    Path target = current.toAbsolutePath().normalize();
    Path temp = pointerTemp.toAbsolutePath().normalize();

    if (!root.equals(target.getParent())
            || !root.equals(temp.getParent())) {
        throw new IOException("Pointer files must be directly inside store root");
    }

    try (FileChannel channel = FileChannel.open(
            temp,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.WRITE)) {
        ByteBuffer buffer = ByteBuffer.wrap(pointerBytes);
        while (buffer.hasRemaining()) {
            int count = channel.write(buffer);
            if (count == 0) {
                throw new IOException("Pointer write made no progress");
            }
        }
        channel.force(true);
    }

    Files.move(
        temp,
        target,
        StandardCopyOption.ATOMIC_MOVE,
        StandardCopyOption.REPLACE_EXISTING);

    directorySync.sync(root);
}
~~~

Per the NIO contract, when using `ATOMIC_MOVE`, other options may be ignored; if the target already exists, whether it replaces or throws an error depends on the provider. Because `CURRENT` typically already exists, test atomic replacement on the deployment JDK, OS, and filesystem. If the provider does not support atomic replacement of an existing target, use a tested platform adapter or a different pointer design. Never fall back to copy/delete and claim the operation remains atomic.

`DirectorySync` is a platform adapter. Java NIO does not provide a portable way to sync directories across all providers. If power-loss durability requirements cover `CURRENT`'s directory entry, implement and test an adapter for the actual OS/filesystem.

## 14. Coordinating Reader Leases and Reclaiming Old Generations

Simply publishing a new generation does not mean old files can be deleted immediately. A reader may still hold a mapping of the previous generation.

A lease protocol can use a stable lock file per generation:

- Readers acquire a shared lease before opening and mapping the generation file.
- Readers hold the lease for the entire duration the mapping might be accessed.
- When finished, readers close mapping resources per JDK capabilities and release the lease.
- The cleaner acquires an exclusive lease; it deletes a generation only when it holds the lock and the generation is neither active nor referenced by backups/jobs.

To prevent races between reading `CURRENT` and acquiring a lease, a shared publish lock can be used: readers acquire a shared publish lock, read `CURRENT` and acquire the generation lease, then release the publish lock. Cleaners/publishers acquire an exclusive publish lock when swapping the pointer or starting reclamation. All threads in the JVM still need a corresponding JVM lock because `FileLock` does not replace thread synchronization within the same process.

Lease files must remain stable and never be deleted and recreated while the store is running. If a process dies, the OS releases its file locks; the cleaner can proceed. If using record/heartbeat leases instead of OS locks, define timeout rules and handle clock skew.

Within the same JVM, multiple reader threads should not independently open overlapping shared `FileLock`s on the same lease file; NIO may throw `OverlappingFileLockException`. Use a process-level lease managed by a JVM lock and reference count: the first thread acquires the shared process lock, subsequent threads increment the reference count, and the last thread releases the lock. The cleaner acquires the exclusive lock only after no leases remain in-process or in other processes.

## 15. Locking During In-Place Resize

If architecture forces resizing the same file, a stable lock must protect the entire operation lifecycle:

~~~mermaid
sequenceDiagram
    participant W as Writer
    participant L as Resize lock
    participant R as Reader
    participant F as File
    W->>L: Acquire exclusive lock
    W->>R: Stop issuing new mappings
    R->>L: Old readers release leases
    W->>F: Force data to keep
    W->>F: Resize file
    W->>F: Force file metadata
    W->>F: Create new mappings
    W->>L: Re-enable readers and release lock
~~~

Rules:

- The lock must be acquired before checking the active reader count.
- Do not allow new readers to map during the resize.
- Do not hold the lock only during the `truncate` call and release immediately; old mappings must be handled first.
- All processes and tools accessing the file must follow the same protocol.
- If you cannot prove all old mappings have finished, abort the resize.

`FileLock` usually carries advisory semantics and depends on the filesystem. A non-compliant process can still modify the file. Therefore, file permissions and operational conventions must also restrict writers.

## 16. In-JVM and Inter-Process Locking

A coordination layer typically requires both a JVM lock and a file lock:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.concurrent.locks.ReentrantLock;

@FunctionalInterface
interface LockedAction {
    void run() throws IOException;
}

final class StoreGate {
    private final Path lockPath;
    private final ReentrantLock jvmLock = new ReentrantLock();

    StoreGate(Path lockPath) {
        this.lockPath = lockPath;
    }

    void withExclusiveLock(LockedAction action) throws IOException {
        jvmLock.lock();
        try (FileChannel channel = FileChannel.open(
                lockPath,
                StandardOpenOption.CREATE,
                StandardOpenOption.READ,
                StandardOpenOption.WRITE);
             FileLock lock = channel.lock()) {
            if (!lock.isValid() || lock.isShared()) {
                throw new IOException("Exclusive store lock unavailable");
            }
            action.run();
        } finally {
            jvmLock.unlock();
        }
    }
}
~~~

All threads in the JVM must use the same coordinator for the same lock key; separate instances can encounter `OverlappingFileLockException`. For reader leases, implement a corresponding shared-lock design and test the provider. Never delete or replace the lock file while other processes might have it open.

## 17. Forcing Mappings and Durability

With `MappedByteBuffer`, `force()` requests writing mapping changes to the storage device. It does not turn a sequence of multi-field updates into an atomic transaction.

Distinguish:

- `MappedByteBuffer.force()`: forces changes made via the mapping.
- `FileChannel.force(true)`: forces file content and metadata made via the channel.
- Directory sync: synchronizes directory entry changes such as create, rename, or replace; requires a platform-specific adapter.

Do not assume a single `force` call protects records, indexes, manifests, and the active pointer altogether. If crash consistency depends on ordering, `force` in protocol order.

Example for a record with payload and commit marker:

1. Write payload and checksum.
2. `force` the mapping/file.
3. Write the commit marker or sequence confirming a complete record.
4. `force` again.
5. Only then update the index/pointer per protocol.

In multi-file systems, a PREPARE/COMMIT journal or immutable generations are usually clearer than building transactions solely out of mapped-byte writes.

## 18. Synchronization Across Threads and Processes

Mapping does not automatically provide transaction isolation. When multiple threads or processes read/write concurrently:

- Do not use the same `ByteBuffer`/`MappedByteBuffer` from multiple threads without synchronization.
- Use JVM locks to protect in-process accesses.
- Use `FileLock` or a coordinator to protect against other processes.
- Define a fixed lock ordering if an operation involves multiple files.
- Use record revisions, sequences, checksums, or a seqlock-like protocol to detect when a reader observes an in-flight update.
- Never mix mapped writes with `FileChannel.write` or other writers without sharing the same lock/protocol.

Visibility between mappings and other processes is also governed by memory-mapping semantics and the operating system. When guaranteeing a reader never sees a half-updated record, use locks or a record protocol with commit markers; never rely on bytes "usually appearing immediately."

## 19. Mapping and Record Crash Consistency

Writes through a mapping can be flushed in page units and in an order that does not match business record boundaries. Therefore:

- Never assume a multi-byte record is written atomically.
- Never assume payload and checksum are persisted together.
- Never assume a commit marker is persisted after the payload merely because the program called `put` in that order.
- When durable ordering is needed, `force` at protocol boundaries.
- When transaction recovery is needed, use a journal or copy-on-write generations.

A record format should include length, version, sequence, and checksum. Readers skip uncommitted records or records with checksum mismatches per recovery policy; never interpret trailing bytes as valid records.

## 20. Creating a New Generation Instead of In-Place Resize/Replace

This is usually the easiest strategy to verify:

1. Read the current generation.
2. Create a new generation file with an unused name.
3. Write contents and target size.
4. `force` the file.
5. Re-map the new file to verify records/indexes or run a validator.
6. Write the manifest and `force`.
7. Publish `CURRENT` via safe replace.
8. Retain old files for readers holding leases.
9. Reclaim old files once reader leases and retention expire.

If the new file fails before publication, `CURRENT` still points to the old generation. If the process crashes after a COMMIT decision but before publication, recovery can finish publishing from the journal. If the process crashes after publication, new readers pick the new generation while old readers continue using old mappings per their leases.

## 21. Handling File Replacement Across Operating Systems

| Scenario | Behavior to anticipate |
|---|---|
| Linux/Unix, renaming a mapped pathname | Old mapping usually continues referencing the old file object; pathname can point to the new object |
| Windows, replacing/deleting a mapped file | Can fail due to open handles or mappings; do not rely on replacement succeeding |
| Network filesystems | Locking, cache coherence, atomic move, and `force` can have different semantics than local disks |
| Containers/volume mounts | Behavior depends on the underlying filesystem, not just the container runtime |

This table describes common tendencies, not guarantees across all providers. Always test on the deployment OS, JDK, and filesystem. Never rely on POSIX differences to build a protocol expected to run uniformly on Windows.

## 22. Bounds and Management of Mapping Windows

For large files, split into windows:

~~~text
File offset:
0                 64 MiB             128 MiB            192 MiB
|-----------------|------------------|------------------|
   Window 0            Window 1           Window 2
~~~

A window manager must:

- Compute offsets and lengths as `long`, checking for overflow.
- Map only regions inside the verified file size.
- Limit the number of open mappings to avoid exhausting address space/native resources.
- Never evict a window while another thread holds a view or lease.
- Never resize a file while window mappings point to it.
- Close `Arena` when using `MemorySegment`; with `MappedByteBuffer`, understand release depends on GC.

If a record crosses a window boundary, readers may need two windows or a small copy buffer. Never assume every record fits inside a single mapping unless the format guarantees it.

## 23. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Truncating while readers map | Readers can access past EOF | Block readers, wait for leases and deterministic unmap, or create a new generation |
| Mapping past EOF | Behavior not guaranteed | Prepare size before mapping |
| Thinking mappings grow with the file | Cannot read new region or reads wrong range | Create new mappings for new regions |
| Closing channel then thinking mapping closed | Mapping stays alive | Manage buffer/arena lifetimes properly |
| Using `PRIVATE` for data that must persist | Changes are not written to source file | Use `READ_WRITE` if persistence is needed |
| Replacing mapped pathnames | OS differences, replacement errors, or readers split across two generations | Use immutable generation names and an active pointer |
| Deleting old generation immediately after publish | Old readers lose file or mapping | Use leases and retention |
| Calling `force` and thinking transaction committed | Only part of data may be durable | Use journal/commit protocol and `force` in order |
| Using only `FileLock` inside the same JVM | Threads can hit overlapping locks or lack sync | Combine JVM locks and process locks |
| Using internal unmap APIs | Non-portable, JDK-dependent | Use `MemorySegment`/`Arena` or defer cleanup |

## 24. Testing Resize, Replace, and Mapping Lifecycle

Tests must run on real supported filesystems:

| Scenario | Expected outcome |
|---|---|
| Reader maps file, writer requests truncate | Writer waits for lease or rejects resize |
| Reader maps old generation, writer publishes new generation | Old reader reads old generation; new reader reads new generation |
| Old mapping alive on Windows | Old generation cleanup deferred if replace/delete is blocked |
| File grows in size | Old mapping keeps old capacity; new mapping covers new region |
| Map offset/length overflow | Rejected before mapping |
| Map region past EOF | Rejected before calling `map` |
| Crash while writing new generation | `CURRENT` still points to old generation |
| Crash after publishing pointer | Recovery verifies `CURRENT` and manifest |
| `force` fails | Durability success is not reported |
| Reader dies abnormally | OS releases file lock; cleaner can reclaim after checks |
| Two publishers with same base generation | Only one publisher wins; the other rechecks and stops/rebases |
| Cleaner runs concurrently with reader opening generation | Lease prevents deletion while mapping is in use |
| Java 17 buffer still referenced | Do not assume immediate unmap |
| Java 22 `Arena` closes after worker stops | Segment invalidated; mapping resources closed per scope |

Unit tests for offset/length and state machines do not replace integration tests for atomic move, locking, unmapping, and `force`. Killing a process only tests process crashes; confirming power-loss durability requires testing on a representative environment with dedicated verification methods.

## 25. Checklist Before Resizing or Replacing

- Do you know the exact JDK and mapping API in use?
- Have you identified which mappings are alive and which threads/processes hold them?
- Is the file size prepared before mapping?
- Are `offset + length` checked for overflow and within EOF?
- Are new readers blocked before resizing?
- Are all old leases awaited before truncating?
- Is it understood that Java 17 `MappedByteBuffer` lacks portable unmapping?
- Is `Arena` used to manage `MemorySegment` lifetimes on JDK 22+?
- Are immutable generation files used instead of replacing mapped pathnames?
- Do readers read `CURRENT` once and keep the same generation?
- Are old generations retained until all readers/backups/jobs drop references?
- Are JVM locks and process locks coordinated?
- Are files, manifests, and directory metadata forced per the durability contract?
- Has `ATOMIC_MOVE` with an existing target been tested on the real provider?
- Are there separate tests on Windows, POSIX, and network filesystems if supported?

## Conclusion

A mapping is a fixed-size byte window with its own lifecycle. Never truncate or replace a mapped file without coordinating with all readers; never assume old mappings grow automatically or unmap when the channel closes. On Java 17, `MappedByteBuffer` lacks portable unmapping, so old generation files may need to be retained. Java 22+ provides `MemorySegment` tied to `Arena` for more deterministic lifetime management. Whenever possible, write a new generation under an immutable name, `force` and validate it, publish via an active pointer, hold leases for old readers, and only then reclaim. This establishes a clean boundary between old and new contents while reducing reliance on resize/rename differences across operating systems.
