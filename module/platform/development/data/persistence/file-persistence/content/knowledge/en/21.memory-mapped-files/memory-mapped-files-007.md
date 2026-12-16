# Managing Mapping Lifetimes Within Java 21 Scope

Memory-mapped files allow an application to access a file region through a buffer mapped into the process address space. Instead of calling `read` or `write` for each operation, the program uses read/write operations on a `ByteBuffer`; the operating system manages bringing file pages into memory when needed. This approach is useful for random access, reading large binary structures, or sharing file data among multiple processes under a well-designed protocol.

However, memory mappings have a different lifecycle from `FileChannel`. In Java 21, closing `FileChannel` does not mean the mapped region is immediately unmapped. `MappedByteBuffer` can continue holding the mapping until the buffer and related views become unreachable and are processed by the garbage collector. Java 21 does not provide a public, portable API to unmap a mapping at an arbitrary time. Therefore, the design must bound window sizes, control references, avoid truncating or replacing files while mappings exist, and avoid treating `force` as a multi-field transaction.

This lesson focuses on managing mapping lifetimes in Java 21: creating mappings, using map modes, reading/writing by window, coordinating channels and buffers, handling `force`, thread/process synchronization, avoiding errors when files change, and testing behavior on the deployment operating system.

## 1. How Does Memory Mapping Work?

When `FileChannel.map` is called, the JVM asks the operating system to map a file region into the process address space. `MappedByteBuffer` provides the `ByteBuffer` API to read or write that region. Data pages may be loaded when accessed by the application; the entire file is not necessarily read into the heap immediately.

~~~text
Java application
      |
      | FileChannel.map(mode, offset, length)
      v
MappedByteBuffer
      |
      v
Process virtual address range
      |
      v
OS page cache / file-backed pages
      |
      v
File on filesystem
~~~

Memory mapping does not mean the entire file is copied into the Java heap. Mapping typically uses virtual address space and OS-managed pages. Accessing a non-resident page can trigger a page fault and I/O. Therefore, performance depends on access patterns, window sizes, OS caching, and the filesystem.

For certain random-read tasks, mapping can reduce repeated `read` call overhead. For small sequential reads or simple writes, `FileChannel` and ordinary buffers can be more predictable. Benchmark with real data and hardware.

## 2. Mapping API in Java 21

The core API resides on `FileChannel`:

~~~java
MappedByteBuffer map(
        FileChannel.MapMode mode,
        long position,
        long size) throws IOException;
~~~

Parameters:

- `mode`: mapping mode `READ_ONLY`, `READ_WRITE`, or `PRIVATE`.
- `position`: starting offset in the file, in bytes.
- `size`: number of bytes to map.

In Java 21, the result is `MappedByteBuffer`, which extends `ByteBuffer`. `ByteBuffer`'s capacity and indices use `int`, so a single mapping cannot represent a region larger than `Integer.MAX_VALUE` bytes. For large files, divide into multiple windows with `long` offsets and each window's size within `int` limits.

Do not map empty files or size 0 under the application's default path. Validate size, offset, and overflow before calling `map`.

## 3. Three Mapping Modes

| MapMode | Readable | Writable via buffer | Meaning |
|---|---|---|---|
| `READ_ONLY` | Yes | No | Read-only mapping; write operations throw `ReadOnlyBufferException` |
| `READ_WRITE` | Yes | Yes | Buffer changes are written to the mapped file region |
| `PRIVATE` | Yes | Yes | Copy-on-write; changes are process-private and not written back to the file |

`READ_ONLY` fits readers not permitted to modify data. `READ_WRITE` is used when the application needs to update the file region directly and accepts managing synchronization and durability. `PRIVATE` fits when modifying a private copy for computation without altering the source file.

Never confuse `PRIVATE` with a transaction or durable snapshot. `PRIVATE` changes are not committed data and must not be used as a recovery source.

## 4. Creating Range-Checked Mappings

Before mapping, verify that `offset` and `length` are non-negative, addition does not overflow, and the read range lies within file size. Example:

~~~java
import java.io.IOException;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static MappedByteBuffer mapReadOnly(
        Path path, long offset, int length) throws IOException {

    if (offset < 0 || length <= 0) {
        throw new IllegalArgumentException("Invalid mapping range");
    }

    try (FileChannel channel = FileChannel.open(
            path, StandardOpenOption.READ)) {
        long end;
        try {
            end = Math.addExact(offset, (long) length);
        } catch (ArithmeticException e) {
            throw new IllegalArgumentException("Offset overflow", e);
        }

        if (end > channel.size()) {
            throw new IOException("Mapping range exceeds file size");
        }

        return channel.map(
                FileChannel.MapMode.READ_ONLY,
                offset,
                length);
    }
}
~~~

The mapping remains valid after the channel is closed; closing the channel frees the channel, not `MappedByteBuffer` unmapping. The returned buffer still holds the mapping and must be managed as a resource with its own lifecycle.

This function intentionally accepts an `int` `length` to reflect the limit of a Java 21 mapping. If the application receives size from untrusted metadata, validate bounds before narrowing from `long` to `int`.

## 5. Reading Data Using Absolute Access

`ByteBuffer` carries `position`, `limit`, and `mark`. Relative `get`/`put` operations mutate `position`; if multiple functions share a buffer, cursor states can interfere with one another.

For records at fixed offsets, absolute access is usually easier to control:

~~~java
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.MappedByteBuffer;

static long readSequence(MappedByteBuffer mapped, int offset) {
    ByteBuffer view = mapped.duplicate()
            .order(ByteOrder.BIG_ENDIAN);
    return view.getLong(offset);
}
~~~

`duplicate` creates a buffer view with its own `position`/`limit` while sharing the underlying bytes with the original mapping. It does not copy data. If one thread writes via the mapping, another thread reading the view may still observe changes per memory and OS semantics; `duplicate` is not a snapshot.

Pick an explicit byte order in the format. Never rely on the default byte order if the file may be read on another JVM or platform.

## 6. Lifecycle of `FileChannel` and `MappedByteBuffer`

The two objects have separate lifecycles:

~~~text
FileChannel.open
      |
      v
FileChannel.map
      |
      +----> FileChannel can close
      |
      v
MappedByteBuffer still holds mapping
      |
      v
Buffer and views become unreachable
      |
      v
GC/cleaner can release mapping
~~~

Closing `FileChannel` with try-with-resources is necessary to release the channel, but it is not an unmap operation. `MappedByteBuffer` and its mapping remain valid until the buffer is garbage-collected per the API contract.

Java 21 has no public `close` or `unmap` method on `MappedByteBuffer`. Never write an `AutoCloseable` wrapper claiming `close()` unmaps if the wrapper only closes `FileChannel` or clears one reference.

Java 22 adds a `FileChannel.map` overload taking an `Arena` and returning a `MemorySegment`, tying mapping lifetime to `Arena`. That API does not exist in Java 21; do not use `Arena`-based examples when compiling or deploying on JDK 21.

## 7. Why Not Rely on Reflection or `Unsafe` Unmapping?

Some legacy solutions invoke internal APIs such as `Cleaner` or `Unsafe.invokeCleaner` to force unmapping. These are not public, portable APIs guaranteed by Java 21. They can be blocked by module encapsulation, change across JDK releases, or cause faults if a thread is still using the buffer.

If internal mechanisms must be used in a tightly controlled application, that is a JDK-dependent decision requiring dedicated tests. For portable designs:

- Keep the number of concurrent mappings bounded.
- Divide files into appropriately sized windows.
- Do not retain views or slices longer than needed.
- Close channels when channel operations are no longer needed.
- Let buffers become unreachable after all readers finish.
- Do not require deleting or replacing files immediately after dropping references.

Garbage collection has no deterministic execution time. Setting `null` cannot serve as proof that a file mapping has been released.

## 8. Be Careful with `slice` and `duplicate`

`slice` and `duplicate` create new views over the same data region. They have independent cursors yet share content:

~~~java
MappedByteBuffer root = channel.map(
        FileChannel.MapMode.READ_ONLY, offset, length);

ByteBuffer header = root.duplicate();
header.position(0);
header.limit(64);
ByteBuffer headerView = header.slice();

ByteBuffer payloadView = root.duplicate();
payloadView.position(64);
payloadView = payloadView.slice();
~~~

While a view remains in use, assume the original mapping is still retained. Never keep views in long-lived caches if the goal is to release the mapping. Also never assume clearing references to `root` frees the mapping while views remain alive.

Do not share the same `ByteBuffer` cursor across multiple threads without synchronization. Even though content is mapped, a buffer's `position`, `limit`, and `mark` fields are not thread-coordination primitives.

## 9. Mapping Large Files Using Windows

Because one `MappedByteBuffer` is bounded by `int` capacity, large files require windowing. For example, using 64 MiB windows:

~~~java
import java.io.IOException;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;

static void scan(FileChannel channel, long fileSize)
        throws IOException {
    final int windowSize = 64 * 1024 * 1024;
    long offset = 0;

    while (offset < fileSize) {
        long remaining = fileSize - offset;
        int length = (int) Math.min(remaining, windowSize);

        MappedByteBuffer window = channel.map(
                FileChannel.MapMode.READ_ONLY,
                offset,
                length);

        processWindow(window, offset);
        offset = Math.addExact(offset, length);
    }
}

static void processWindow(
        MappedByteBuffer window, long fileOffset) {
    // Parse records within the window range.
}
~~~

64 MiB is only an example, not a universally optimal size. Choose based on access pattern, concurrent mapping count, address space, page cache, and operational limits. On 32-bit systems, address space is far tighter; modern production applications generally use 64-bit JVMs.

In real code, ensure records are not split at window boundaries. You can:

- Pick windows along known record boundaries.
- Carry incomplete trailing bytes into the next window.
- Use header lengths to handle records continuing across boundaries.
- Create a small overlap if the format permits and the parser can deduplicate.

Do not discard the tail of a window merely because a record lacks enough bytes; otherwise valid data could be misread as missing.

## 10. Managing Multiple Live Windows

Mapping window after window and retaining all of them in a `List` can grow mapping counts and virtual address usage without bound. A sequential reader should finish processing a window before creating many new ones.

Some policies:

| Policy | When appropriate | Limitations |
|---|---|---|
| One window at a time | Sequential scans | Unsuitable when backward access is needed |
| LRU window cache | Regional random access | Eviction does not mean immediate unmap |
| Bounded mapping count | Long-running services | Must handle cache-full situations |
| Per-request mapping | Small-scope requests | Must avoid keeping buffers in long-lived objects |
| `FileChannel` read/write | Deterministic resource release needed | May have different I/O/copy overhead |

LRU only drops references from the cache. It does not guarantee immediate unmapping. If the application must replace/delete files at exact times, consider avoiding memory mapping on that path.

## 11. Writing Data via `READ_WRITE` Mapping

`READ_WRITE` allows updating bytes in the mapped region:

~~~java
import java.io.IOException;
import java.nio.ByteOrder;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void updateCounter(Path path, long offset, long value)
        throws IOException {
    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.READ,
            StandardOpenOption.WRITE)) {

        if (offset < 0) {
            throw new IOException("Invalid counter offset");
        }
        long end;
        try {
            end = Math.addExact(offset, (long) Long.BYTES);
        } catch (ArithmeticException e) {
            throw new IOException("Counter offset overflow", e);
        }
        if (end > channel.size()) {
            throw new IOException("Invalid counter offset");
        }

        MappedByteBuffer mapped = channel.map(
                FileChannel.MapMode.READ_WRITE,
                offset,
                Long.BYTES);
        mapped.order(ByteOrder.BIG_ENDIAN);
        mapped.putLong(0, value);
        mapped.force();
    }
}
~~~

This example illustrates updating a single field and uses `Math.addExact` to catch offset overflow. Writing a `long` must not be treated as an atomic transaction across every filesystem or architecture. If other processes read/write concurrently, locks and a dedicated record protocol are required.

After `force`, the mapping requests writing changes back to storage per API semantics. That does not automatically make a multi-field update atomic or ensure all readers observe fields at the same time.

## 12. `force` and Durability Semantics

`MappedByteBuffer.force()` requests writing changes made in the mapping out to the storage device. Java 21 also has a `force(index, length)` overload to request forcing a range:

~~~java
mapped.force();
mapped.force(0, 4096);
~~~

When using the ranged overload, `index` and `length` must lie within capacity. Use the no-arg overload when the entire modified mapping region needs forcing.

`force` has limitations:

- Does not create a transaction across multiple fields or records.
- Does not guarantee a multi-byte write cannot tear on power loss.
- Does not replace checksums or commit markers.
- Does not automatically sync directory entries after rename/create.
- Does not guarantee other processes observe changes immediately on all filesystems.
- Does not make a `PRIVATE` mapping durable data.

With `READ_ONLY`, there are no changes to write. With `PRIVATE`, copy-on-write edits are not written back to the underlying file.

## 13. Distinguishing Mapping `force` from Channel `force`

`FileChannel.force(boolean metaData)` applies to changes made via the channel. `MappedByteBuffer.force` applies to contents modified via the mapping. If an application mixes both write paths, clearly identify which data region is updated by which API and call the corresponding `force`.

Example:

~~~text
FileChannel.write(...)  -> FileChannel.force(...)
MappedByteBuffer.put()  -> MappedByteBuffer.force(...)
~~~

Do not assume `FileChannel.force(true)` automatically substitutes for `MappedByteBuffer.force` on every live mapping, or vice versa. Designs should keep a single consistent write path per data region.

Even when `force` returns successfully, guarantees across power loss still depend on the filesystem, device, cache controller, and platform. For strong durability requirements, test in the deployment environment and document exact limits.

## 14. `MappedByteBuffer` Is Not a Transaction

A multi-field record:

~~~text
balance
version
checksum
commit marker
~~~

If the writer updates `balance`, `version`, `checksum`, and `marker` sequentially, the process may stop between operations. Readers may observe a mix of old/new state or records with invalid checksums.

Memory mapping only provides byte access. It provides no transactions, rollbacks, write-ahead logs, or commit protocols. For critical data, use:

- Append-only records with lengths and checksums.
- Double-slot records with generations and checksums.
- Journal/redo logs with commit records.
- Immutable generations and manifest pointers.
- Locks or atomic protocols for multiple writers.

Readers only accept a record when framing, version, checksum, and commit state are all valid.

## 15. Record Pattern with Checksum and Commit Marker

An illustrative format:

~~~text
+-----------+----------+----------+----------+--------------+
| generation| length   | payload  | checksum | commit marker|
+-----------+----------+----------+----------+--------------+
~~~

Rules:

1. Write payload and metadata.
2. Write checksum computed from actual bytes.
3. Force the record region per protocol.
4. Write the commit marker last.
5. Force the marker.
6. Readers accept the record only if the marker is valid and the checksum matches.

This protocol must be designed around alignment, atomicity, and platform semantics. Never assume a single marker byte is always written atomically on all devices. If stronger guarantees are needed, use two slots or a journal with sequences and checksums, and crash-test at every step.

## 16. Double-Slot for Small Metadata

One way to avoid overwriting active metadata is keeping two slots:

~~~text
slot A: generation 41, valid checksum
slot B: generation 42, valid checksum
active pointer: B
~~~

When updating:

1. Identify the inactive slot.
2. Write the new generation into that slot.
3. Write the checksum.
4. Force the slot.
5. Publish the sequence/active marker per protocol.
6. Readers verify both slot and marker before selecting.

If the process stops before publication, the old active slot stays valid. If it stops after publication, readers verify the new slot. Specify clearly how to handle two slots having the same sequence but differing contents.

Double-slotting narrows the update window but does not create absolute atomicity on its own. Choose commit marker fields, alignment, and force ordering suitable for the actual environment.

## 17. Synchronizing Multiple Threads

`MappedByteBuffer` does not automatically protect data from race conditions. `ByteBuffer` `position`/`limit` are not thread-safe; two threads can write to the same region concurrently, or one thread can read while another is updating.

Coordination approaches:

- A single writer thread owns the mapping.
- `ReentrantLock` wraps the entire record update and validation.
- Partition file regions so each thread owns non-overlapping regions.
- Use a sequence/version protocol so readers detect records being updated.
- Use immutable records and publish pointers after writing completes.

Do not lock only individual `put` calls when a record spans multiple fields. Locks must cover the entire logical operation that readers must see as one unit.

## 18. Synchronizing Across Multiple Processes

Two JVMs mapping the same file can access the data region concurrently. `FileLock` can coordinate processes:

~~~java
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void withExclusiveLock(Path lockPath, IOAction action)
        throws IOException {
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

The lock file must have a stable path and must not be replaced while processes hold locks. Within the same JVM, a local mutex is required to prevent threads from attempting to acquire overlapping locks on the same file region.

`FileLock` does not automatically stop a non-protocol-compliant process from writing to a mapped region. On many platforms, locks are advisory. All participating readers/writers must follow the same rules, and the filesystem must be tested. Never treat `FileLock` as protection against hostile processes.

## 19. File Truncation While Mapped

Truncating a file while its region is mapped is dangerous. `MappedByteBuffer` can become partially or wholly inaccessible. Exact behavior and error type depend on the OS; some environments throw exceptions on access while others fault at the process level.

Operational rules:

- Do not truncate a file while readers/writers hold mappings.
- Do not shrink sealed segments.
- Use a new generation instead of resizing an active file.
- Stop writers and reclaim all reader leases before truncating.
- If you cannot prove mappings have been released, do not rely on immediate truncation in Java 21.

Specifically, never shrink a file below the mapped region size and keep using the old buffer.

## 20. Replacing, Renaming, and Deleting Mapped Files

Behavior when renaming or deleting mapped files varies across operating systems. On some platforms, mappings continue working after the filename is replaced; on others, open file handles or mappings block deletion/replacement. Never rely on one specific behavior if the application runs cross-platform.

Safer design:

1. Write data into a new file/generation.
2. `force` and verify.
3. Publish the new pointer or manifest.
4. Wait for old readers to finish per leases/pins.
5. Clean up old generations only when no related mappings remain and retention permits.

If immediate deletion is required, Java 21 has no portable API to demand immediate unmapping. You may need to redesign around `FileChannel` read/write or move to a suitable API on a newer JDK after evaluating migration.

## 21. Files Growing After Mapping

A mapping covers only the requested offset and size. If bytes are appended to the file afterward, the existing mapping does not automatically expand capacity. To access the new region, create a new mapping for the new range.

If another process appends to the file while readers hold mappings:

- Readers need a watermark or committed length to know which region is committed.
- Do not read regions currently being extended by the writer unless the protocol permits.
- Never treat `channel.size()` at an arbitrary instant as proof all bytes up to that point are committed.
- New readers map windows after verifying the manifest/journal.

For append-only logs, writers should publish committed length or sequence after records are complete and forced per policy. Readers scan only up to the published watermark.

## 22. `load` and `isLoaded`

`MappedByteBuffer` provides `load()` and `isLoaded()`:

- `load()` requests loading pages into main memory.
- `isLoaded()` is an approximate check of whether pages are currently resident.

This is not a permanent page-pinning mechanism. The OS can still evict pages afterward. Never use `isLoaded()` as a correctness or durability condition. `load()` can trigger I/O and take time; use it only when benchmarks show preloading helps.

## 23. Memory Limits and Page Cache

Mapped files do not reside inside the Java heap, yet still consume resources:

- Process virtual address space.
- Page table entries.
- Page cache and physical memory as pages are accessed.
- Kernel bookkeeping for mappings.
- File descriptors/channels while open.
- Mapping count and page fault costs.

Thus an application may show zero heap growth yet still hit memory or address space pressure. Monitor RSS, virtual size, page faults, mapping counts, file descriptors, and I/O latency.

Do not map thousands of small files or hundreds of large windows without bounds. Choose window and cache strategies based on measurements.

## 24. Choosing Between Memory Mapping and `FileChannel`

| Need | Typically suitable choice |
|---|---|
| Random reads on large, stable files | Memory mapping may fit |
| Sequential batch reads/writes | `FileChannel` with `ByteBuffer` |
| Deterministic resource closing needed | `FileChannel` read/write |
| Atomic multi-field updates needed | Transaction/journal protocol, not mapping alone |
| Fast cross-OS file replacement/deletion needed | Avoid long-lived mappings |
| Accessing files larger than 2 GiB | Multiple mapping windows in Java 21 |
| Temporary copy-on-write needed | `MapMode.PRIVATE` |
| Strong verified durability needed | `force`/commit protocol and real-filesystem testing |

Never pick memory mapping simply because the API looks like array access. Measure performance and account for lifecycle costs.

## 25. Managing Lifetimes per Request

A request should keep mappings short-scoped:

~~~text
Request begins
    |
    v
Acquire reader lease / snapshot handle
    |
    v
Open FileChannel
    |
    v
Map bounded window
    |
    v
Read and validate records
    |
    v
Drop all buffer views
    |
    v
Close FileChannel
    |
    v
Release reader lease
~~~

Dropping references in Java only makes the buffer eligible for GC; it does not prove the mapping unmapped before the request ends. Reader leases tell the system which generation is still in use at the application level, though leases do not replace the JVM's mapping release mechanism either.

If cleanup requires certainty that an old file has no mappings, Java 21 portable APIs offer no direct proof. You can use process lifecycle boundaries, wait for GC under non-immediate policies, or avoid memory mapping for files requiring timely replacement/deletion.

## 26. Avoid Keeping Mappings in Static Caches

Static fields, singletons, `ThreadLocal`s, unbounded caches, or lambdas capturing buffers can extend mapping lifetimes:

~~~java
import java.nio.MappedByteBuffer;
import java.util.Map;

final class MappingCache {
    private static final Map<String, MappedByteBuffer> CACHE =
            new java.util.concurrent.ConcurrentHashMap<>();
}
~~~

This example retains buffers until entries are removed and no other references exist. If keys grow without bound, mappings can accumulate long-term.

If caching is needed:

- Bound entry count and total mapping size.
- Do not retain duplicates/slices outside the cache without tracking.
- Maintain reader leases or reference counts for application logic.
- Evict buffers once no readers remain.
- Never assume eviction means immediate unmapping.
- Monitor mapping count and native/virtual memory.

## 27. Checking Alignment and Binary Structure

`FileChannel.map` takes byte offsets. Not every record format starts on a boundary aligned for every access type. For binary structures:

- Specify byte order.
- Specify alignment of multi-byte fields.
- Validate offsets before `get`/`put`.
- Do not let records exceed window capacity.
- Use `duplicate`/`slice` for independent cursors.
- Validate version and length before reading payloads.

If using `VarHandle` or atomic operations over a `ByteBuffer`, verify alignment and memory ordering per the specific API. Never assume ordinary `putLong` is atomic across threads or processes.

## 28. Mapped Files and Memory Visibility

When one process alters file or mapping contents, when another process observes changes can depend on the OS and filesystem. Java offers no portable guarantee that all changes appear immediately across every other mapping.

To share data across processes:

1. Define record format and commit markers.
2. Use locks/sequencers or proven lock-free protocols.
3. Writers finish records and then publish a watermark.
4. Readers read the watermark and accept only committed records.
5. Check checksums and versions.
6. Test on the target filesystem and OS.

Never use `sleep` or fixed-interval polling instead of a visibility protocol.

## 29. Safety When Files Can Be Modified Externally

`MappedByteBuffer` assumes the managed file region is stable. If another process truncates, overwrites, or replaces the file outside the protocol, the mapping may read inconsistent contents or become inaccessible.

For critical data stores:

- Restrict directory write permissions.
- Permit only one writer protocol to modify files.
- Use immutable generations for published data.
- Use stable lock files for coordination.
- Attach checksums and generations to metadata.
- Never trust file paths or lengths from unverified manifests.
- Block startup if files were altered outside the commit protocol.

Locks only protect cooperative processes. If external tools modify files directly, filesystem permissions and operational procedures must prevent it.

## 30. Testing Mapping Lifecycle

Tests should cover:

- Map `READ_ONLY` and verify `put` is rejected.
- Map `READ_WRITE`, write, `force`, close channel, and read back with a new channel.
- Map `PRIVATE`, write, and verify the source file is unchanged.
- Map start, middle, and end file ranges.
- Reject negative offsets, zero length, and range overflow.
- Reject mappings past EOF per reader policy.
- Scan large files across multiple windows.
- Records crossing window boundaries.
- Keep a slice after dropping the root reference and verify application-level lifecycle.
- Close channel while continuing to read a still-reachable mapping.
- Simulate live reader leases while a publisher creates a new generation.
- Prevent truncation while reader mappings remain active.
- Test replace/delete on deployment Windows and Linux systems.
- Test `force` and reopen after normal process exit.
- Run crash tests mid-record-update and verify checksums/commit markers.
- Two threads updating a record region with and without locks.
- Two processes accessing a file under a lock protocol.

Never use a unit test on one OS to conclude mappings behave identically on all platforms. Truncation, renaming, deletion, and visibility require integration tests on each supported environment.

## 31. Common Mistakes

- **Thinking closing `FileChannel` unmaps:** the mapping persists until the buffer is garbage-collected.
- **Thinking setting `null` releases the mapping:** GC does not run deterministically.
- **Using internal unmap APIs without risk assessment:** can break across JDK upgrades or module policies.
- **Mapping an entire large file:** exceeds capacity limits or creates address-space pressure. Use windows.
- **Retaining all windows in unbounded caches:** mappings accumulate even if heap barely grows.
- **Truncating a mapped file:** the mapped region can become inaccessible with OS-dependent behavior.
- **Treating `force` as a transaction:** multiple fields can still be partially updated. Use a journal/commit protocol.
- **Using `PRIVATE` as durable data:** changes are not written to the source file.
- **Sharing a buffer cursor across threads:** `position`/`limit` can race. Use separate views and synchronize content.
- **Assuming `FileLock` blocks all mapped writes:** non-protocol processes can still edit data.
- **Using `isLoaded` as a correctness condition:** it is only approximate residency info.
- **Assuming all OSes handle delete/rename identically:** test on the deployment platform.

## 32. Recommended Operational Workflow

A workflow for managing mappings in Java 21:

1. Determine whether the file stays stable throughout mapping duration.
2. Choose `READ_ONLY`, `READ_WRITE`, or `PRIVATE` per intent.
3. Open `FileChannel` with minimum required permissions.
4. Validate file size, offset, length, and overflow.
5. Partition the file into windows smaller than or equal to the `ByteBuffer` limit.
6. Map one window and set byte order explicitly.
7. Read/write using absolute access or buffer views with separate cursors.
8. Verify framing, version, checksum, and commit state.
9. Synchronize threads/processes using verified locks or protocols.
10. Call `force` when the protocol requires flushing mapping edits to storage.
11. Finish all operations, drop unused views, and close `FileChannel`.
12. Keep generations untruncated/unreplaced until reader leases end.
13. Monitor mappings, page faults, RSS, virtual size, and file descriptors.
14. Clean up per retention; do not rely on immediate unmapping in Java 21.
15. Run integration tests on actual OSes/filesystems.

If a strict requirement is unmapping at a deterministic time, Java 21 provides no portable public API to satisfy it. Choose `FileChannel` read/write or adjust architecture so files do not need replacing while mappings exist.

## Conclusion

In Java 21, `MappedByteBuffer` is a view over file-backed memory with a separate lifecycle from `FileChannel`. Closing the channel does not unmap the mapping; the mapping is freed when the buffer becomes unreachable and GC processes it, at a non-deterministic time. Applications should therefore map bounded windows, manage all views, avoid truncating or replacing mapped files, and use locks/leases to coordinate readers and writers. `force` requests writing mapping edits to storage but does not create transactions or guarantee multi-field atomicity. For critical data, combine checksums, generations, manifests, and commit protocols; test behavior on the actual deployment OS/filesystem and avoid relying on immediate unmapping.
