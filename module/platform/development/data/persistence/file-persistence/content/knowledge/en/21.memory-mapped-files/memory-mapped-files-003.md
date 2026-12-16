# Choosing Between Read-Only, Read-Write, and Private Mapping Modes

A memory-mapped file lets a program map a region of a file into its memory address space. Instead of issuing `read`/`write` calls for every access, the application reads or modifies bytes through the mapped buffer; the operating system manages bringing data pages into memory and synchronizing changes according to the platform's mechanisms.

Java provides three primary mapping modes via `FileChannel.MapMode`: `READ_ONLY`, `READ_WRITE`, and `PRIVATE`. Choosing the wrong mode can cause the program to accidentally write to the file, fail to persist intended changes, or make invalid consistency assumptions when multiple readers/writers operate concurrently.

In the `DATA_PERSISTENCE_FILE_PERSISTENCE` module, memory mapping is a positional data access approach alongside standard `FileChannel` read/write. You must choose the mode according to storage intent, coordinate locks and versions, bound the mapped region, understand `force()` durability, and manage the mapping lifecycle.

## 1. How Does Memory Mapping Work?

When mapping a file region, the program asks the operating system to associate a virtual address range with file contents. Pages may be loaded when the program accesses them; mapping does not mean the entire file is immediately read into the Java heap or kept permanently resident in RAM.

~~~text
Java application
      |
      | FileChannel.map(mode, position, size)
      v
MappedByteBuffer
      |
      v
Virtual memory mapping
      |
      v
Operating system page cache
      |
      v
File on storage
~~~

`get`/`put` operations on `MappedByteBuffer` access the mapped region. The operating system manages page faults, caching, and writing modified pages back to storage. This can be useful for random access, large indexes, or data structures with stable offsets.

Memory mapping does not automatically provide transactions, record locks, checksums, schema validation, or commit mechanisms. Those properties must still be provided by the data format and application protocol.

## 2. The Three Mapping Modes

| Mode | Read from file | Write via buffer | Are changes written to the file? | Purpose |
|---|---|---|---|---|
| READ_ONLY | Yes | No | No | Reading data; protects contents from application `put` operations |
| READ_WRITE | Yes | Yes | May be written back to the file; use `force()` to request sync | Directly updating a shared data region |
| PRIVATE | Yes | Yes | No; changes via the mapping are private copy-on-write | Experimenting or modifying a local view without writing back to the source file |

The mode is chosen when creating the mapping. You cannot convert a `READ_ONLY` mapping into `READ_WRITE` by modifying the `ByteBuffer` or changing channel permissions.

`PRIVATE` is neither a separate file nor a security mechanism. It produces a copy-on-write effect for pages modified through the mapping; the source data does not receive those changes. Changes from another process to the source file may or may not be visible depending on the platform and timing; do not rely on that for data synchronization.

## 3. `READ_ONLY`: Read-Only Mapping

`READ_ONLY` is suitable when the application needs to look up data without permission to modify contents via the mapping. Examples:

- Reading a pre-built lookup table or dictionary.
- Reading an immutable segment after the writer has sealed it.
- Reading an index snapshot by generation.
- Analyzing large files by offset without creating large byte copies on the heap.
- Allowing multiple readers to access immutable data concurrently.

The channel must be opened for reading. `MappedByteBuffer` in this mode is read-only; write operations such as `put` or `putInt` throw `ReadOnlyBufferException`.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static long readLongAt(Path path, long offset) throws IOException {
    try (FileChannel channel =
                 FileChannel.open(path, StandardOpenOption.READ)) {
        long fileSize = channel.size();
        long end = Math.addExact(offset, Long.BYTES);
        if (offset < 0 || end > fileSize) {
            throw new IOException("Read range lies outside file size");
        }

        MappedByteBuffer mapped = channel.map(
                FileChannel.MapMode.READ_ONLY,
                offset,
                Long.BYTES);
        mapped.order(ByteOrder.BIG_ENDIAN);
        return mapped.getLong();
    }
}
~~~

This example maps only the exact 8 bytes to read. For many nearby reads, you can map a larger window to reduce the number of `map` calls; when doing so, you must validate relative offsets and window bounds manually.

Closing `FileChannel` does not immediately invalidate the `MappedByteBuffer`. The mapping has its own lifecycle and continues to exist until the buffer and mapping are released by the runtime mechanism. Therefore, do not treat closing the channel as an immediate unmap.

## 4. `READ_WRITE`: Shared Read-Write Mapping

`READ_WRITE` allows the application to read and modify bytes in the mapped region. Changes made through the buffer can be propagated to the file; call `MappedByteBuffer.force()` to request writing mapping changes to storage per the API contract and platform capabilities.

This mode is suitable when:

- A fixed-layout structure needs updating at a known offset.
- A locking protocol protects the regions being modified.
- The application manages versions, checksums, and commit state.
- Readers can be controlled so they do not observe partially updated state.

The channel must be opened for both `READ` and `WRITE`. The following example updates a `long` in an existing region:

~~~java
import java.io.IOException;
import java.nio.ByteOrder;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static void writeLongAt(
        Path path,
        long offset,
        long value) throws IOException {

    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.READ,
            StandardOpenOption.WRITE)) {

        long end = Math.addExact(offset, Long.BYTES);
        if (offset < 0 || end > channel.size()) {
            throw new IOException("Write range must lie within the existing file");
        }

        MappedByteBuffer mapped = channel.map(
                FileChannel.MapMode.READ_WRITE,
                offset,
                Long.BYTES);
        mapped.order(ByteOrder.BIG_ENDIAN);
        mapped.putLong(value);
        mapped.force();
    }
}
~~~

This example assumes the 8-byte region is already allocated and no other reader/writer accesses it concurrently in conflict. It is not yet a transaction: if the process stops mid-update on a multi-field structure, the file may contain partial state.

## 5. `PRIVATE`: Private Copy-on-Write Mapping

`PRIVATE` allows reading the initial file contents and modifying the buffer via copy-on-write. Bytes written through a private mapping are not propagated back to the source file and are not shared changes visible to other processes.

This mode is useful for:

- Testing edits to a binary structure during an analysis session.
- Creating a mutable working view without writing back to the original file.
- Running algorithms on mapped data where all changes should be discarded upon completion.
- Testing parsers or transformations on sample files.

The channel only needs to be opened for reading. Example:

~~~java
import java.io.IOException;
import java.nio.ByteOrder;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static int previewPrivateEdit(Path path, long offset)
        throws IOException {
    try (FileChannel channel =
                 FileChannel.open(path, StandardOpenOption.READ)) {
        long end = Math.addExact(offset, Integer.BYTES);
        if (offset < 0 || end > channel.size()) {
            throw new IOException("Mapped range lies outside the file");
        }

        MappedByteBuffer mapped = channel.map(
                FileChannel.MapMode.PRIVATE,
                offset,
                Integer.BYTES);
        mapped.order(ByteOrder.BIG_ENDIAN);

        int original = mapped.getInt();
        mapped.putInt(original + 1);
        return mapped.getInt();
    }
}
~~~

The returned value reflects the change in the private mapping. The source file is not updated by this `putInt`. Do not call `force()` expecting `PRIVATE` changes to be written to the file; this mode is designed so changes are not propagated back to the file.

## 6. Choosing a Mode Based on Intent

| Need | Usually appropriate mode | Reason |
|---|---|---|
| Reading an immutable segment | `READ_ONLY` | Prevents code from accidentally modifying bytes via the buffer |
| Updating a file region directly | `READ_WRITE` | Mapping changes can be written to the file |
| Testing changes while keeping original file intact | `PRIVATE` | Copy-on-write; does not write back to the source file |
| Single sequential read and process | `FileChannel` read or stream may be better | No need to hold mappings and manage lifetimes |
| Appending framed records | `FileChannel` write is usually better | Needs control over append, partial writes, `force`, and commit |
| Replacing an entire snapshot | Temp file + `force` + atomic publish | Easier to define commit boundaries than mutating a mapping in place |

Do not choose memory mapping merely assuming it is always faster than read/write. Results depend on file size, access patterns, page faults, filesystem, reader count, memory, and storage device. Measure the actual workload.

## 7. Channel Open Permissions Must Match the Mode

Different modes require different channel permissions:

| Map mode | Minimum channel permissions |
|---|---|
| `READ_ONLY` | `READ` |
| `PRIVATE` | `READ` |
| `READ_WRITE` | `READ` and `WRITE` |

If the channel is opened without sufficient permissions, `map` can fail with `NonReadableChannelException` or `NonWritableChannelException`. The process's filesystem permissions must also permit the corresponding operations.

Do not open with `WRITE` just to read a file with `READ_ONLY`. Least-privilege permissions catch design errors early and reduce the risk of unintended writes.

## 8. Validating `position`, `size`, and Mapped Region Bounds

`FileChannel.map` accepts `long` `position` and `size`, while `MappedByteBuffer` belongs to the `ByteBuffer` family with `int` capacity and indices. Traditional mapping with `MappedByteBuffer` is therefore suited for regions not exceeding the `ByteBuffer` limit, rather than mapping an arbitrarily large file beyond that limit into a single buffer.

Before mapping:

1. Confirm `position` is non-negative.
2. Confirm `size` is positive, or handle empty files separately.
3. Use overflow-checked addition for `position + size`.
4. Verify the region lies within file size when the operation requires an existing region.
5. Limit `size` per memory budget and window design.
6. Verify the record/region does not cross allocated boundaries.

Example region-checking helper:

~~~java
static long checkedEnd(long position, long size) throws IOException {
    if (position < 0 || size <= 0) {
        throw new IOException("Invalid position/size");
    }
    try {
        return Math.addExact(position, size);
    } catch (ArithmeticException exception) {
        throw new IOException("Position + size overflowed", exception);
    }
}
~~~

If the file is empty, do not attempt to map a region of size 0 and assume all providers behave identically. Handle it separately by skipping mapping or creating a file with a valid layout first.

With `READ_WRITE`, requesting to map past EOF may extend the file depending on API/provider semantics. If capacity needs to be allocated, perform an explicit file extension step under a writer lock, verify the new size, and `force` per the durability policy before mapping. Never let a buggy offset or length unintentionally grow the file.

## 9. Mapping Large Files in Windows

For large files, mapping one window at a time keeps address space and buffer usage bounded:

~~~text
Large file
0                    1 GiB                 2 GiB
|---------------------|---------------------|
       Window 0              Window 1
       map/read              map/read
~~~

When reading a record at an arbitrary offset:

1. Compute `windowStart` based on window size.
2. Compute the relative offset inside the window.
3. Verify the record does not exceed the window; if it does, use a larger window or read via `FileChannel`.
4. Map the window region.
5. Read the record and verify length/checksum.
6. Move to the next window according to the chosen lifetime rules.

Do not keep thousands of mappings alive simultaneously without reason. Every mapping consumes OS resources and can hold file handles/page mappings longer than expected.

Since Java 22, `FileChannel` has a `map` overload accepting an `Arena` and returning a `MemorySegment`. This Foreign Function & Memory API lets you manage the mapped region's lifetime through the `Arena`, which is useful when deterministic mapping closure is needed. It has a different access model from `MappedByteBuffer`; consult the target JDK documentation and do not mix `MemorySegment` examples into code running on older JDKs.

## 10. `READ_WRITE` Does Not Mean Immediate Durability

When calling `put` on a `READ_WRITE` mapping, data is modified in the mapped region and the operating system manages writeback. When changes reach the storage device does not necessarily coincide with when `put` returns.

`MappedByteBuffer.force()` requests writing the mapping's changes to storage. For mappings on local storage devices, the API provides write guarantees per the platform contract; for remote storage, guarantees can be weaker. Do not assume every filesystem, controller, and device shares identical power-loss behavior.

Distinguish:

- `put()`: modifies bytes through the mapping.
- `force()`: requests synchronizing changes in the mapped region.
- `FileChannel.force()`: requests synchronizing changes made through the channel.
- Directory sync: handles durability of filename entries after create/rename/delete; `force` on a mapping does not solve this automatically.

If the application needs to confirm a transaction has committed, forcing the mapping is only one step in the protocol. Commit markers, sequences, checksums, or journals are required to identify which records are valid after a crash.

## 11. `READ_ONLY` and Data Modified by Another Process

`READ_ONLY` prevents the application from writing through its own buffer, but does not guarantee the file is immutable to all processes. Another process can update the file via a `READ_WRITE` mapping, `FileChannel`, or filesystem operations.

Whether external changes are visible in the current mapping and when they become visible depend on the operating system and filesystem. Do not treat `READ_ONLY` as a consistent snapshot of the entire file.

If a reader needs a stable view:

- Use immutable segments after sealing.
- Use generation snapshots and a manifest pointer.
- Hold a lock or lease per protocol when reading potentially mutable data.
- Read and verify generation/version before and after reading the region if the design permits.
- Use checksums or version markers to detect records modified mid-read.

## 12. `PRIVATE` Is Not a Transaction Snapshot

`PRIVATE` preserves changes made by the mapping itself as copy-on-write, but does not freeze all external modifications to the file. If another process modifies the source file, contents not yet copied-on-write in the mapping may exhibit platform-dependent semantics.

Therefore:

- `PRIVATE` does not replace a filesystem snapshot.
- `PRIVATE` does not create transaction rollback for the source file.
- `PRIVATE` does not guarantee a consistent view if the source file is being modified concurrently.
- `PRIVATE` is not a mechanism to hide data from other processes.

If a consistent snapshot is needed, create an immutable generation or use a snapshot/copy protocol with an explicit commit.

## 13. Avoid Truncating or Replacing a File While Mapped

A mapping can outlive the `FileChannel` that created it. Thus closing the channel does not mean the mapping has disappeared.

Do not truncate, reuse offsets, or replace a file while a mapping may still be accessed. When a file is truncated underneath an existing mapping, accessing the truncated region has non-uniform behavior across platforms; it can trigger memory access faults or unexpected behavior.

Some operating systems also restrict deleting/renaming files that are currently mapped or open. Do not rely on one platform allowing unlink to conclude all platforms permit it.

A safe procedure is typically:

1. Stop issuing new mappings for the old generation.
2. Wait for reader leases/references to the old generation to be released.
3. Ensure no code still accesses the `MappedByteBuffer`.
4. Only then truncate, replace, or delete the file per the GC protocol.

## 14. Mapping Lifecycle and Resource Release

`MappedByteBuffer` has no portable, public unmap API to close a mapping immediately. A mapping is typically reclaimed when the buffer and related views become unreachable and the runtime collects them. Therefore:

- Keep buffer references only for the scope needed.
- Do not cache `MappedByteBuffer` instances indefinitely.
- Do not create new mappings continuously without tracking the mapping count.
- Do not assume `channel.close()` releases the mapping.
- Design windows and generations so files do not need deletion immediately after closing the channel.

Duplicates, slices, or other views can still keep the mapped region alive. Before designing a cleanup mechanism, understand which objects still retain references.

If deterministic lifetimes are needed, consider the `MemorySegment` API with `Arena` on JDK 22 and above. Closing the `Arena` ends the lifetime of segments allocated from that arena; accessing the segment after the arena closes fails per the API. This is a different option from `MappedByteBuffer` and must be chosen according to the application's JDK baseline.

## 15. Synchronizing Multiple Threads and Processes

Memory mapping does not automatically provide locking. `ByteBuffer` and `MappedByteBuffer` are not safe for multiple threads modifying the same region without coordination.

If two threads update the same record concurrently:

- One thread may write the first half, the other the second half.
- A reader may observe a mix of bytes from two states.
- A counter or length may be updated before the payload.
- A checksum may match a different state than the one the reader interprets.

Coordination options:

- In-JVM locks for threads in the same process.
- `FileLock` or a custom locking protocol for other processes.
- Partition locking by region/record.
- Immutable records + pointer/version publication.
- A well-designed sequence lock or atomic protocol with proper memory ordering.

`FileLock` is advisory on many platforms and is effective only when all processes follow the protocol. It does not turn multiple `put` operations into a transaction and does not automatically synchronize mapping changes.

## 16. Do Not Update Multi-Field Records Ad Hoc

Suppose a record has:

~~~text
version : 8 bytes
balance : 8 bytes
flags   : 4 bytes
checksum: 4 bytes
~~~

If the writer updates `balance`, then `checksum`, then `version`, a reader can observe an intermediate state. Byte write order and `force` do not guarantee a multi-field record is published atomically.

One protocol can use two slots:

1. Select the inactive slot.
2. Write the new payload and checksum into that slot.
3. Force the data region.
4. Write the commit marker or active generation per the protocol.
5. Force the marker.
6. Readers only use the slot with a valid marker/version/checksum.

Another option is appending a new record to a log and updating an index/pointer after commit. Whichever approach is used, define a crash matrix and handle partially written markers.

## 17. `FileLock` and Map Mode Are Different Concepts

Map mode defines how the mapped buffer interacts with the file. `FileLock` defines coordination rights among processes obeying a locking protocol. The two do not replace each other:

| Mechanism | Addresses |
|---|---|
| `READ_ONLY` | Prevents writes through this mapping buffer |
| `READ_WRITE` | Allows modifying the shared mapping |
| `PRIVATE` | Copy-on-write; does not write mapping changes back to the file |
| `FileLock` | Coordinates access across processes per lock region and provider semantics |
| `ReentrantLock` | Coordinates threads within the same JVM |
| Version/checksum/commit marker | Detects and publishes valid record states |

`READ_ONLY` does not stop another process from writing to the file. `READ_WRITE` does not automatically lock out other writers. `PRIVATE` does not stop another process from changing the source file.

## 18. Validating Records Inside a Mapped Region

When mapping a segment containing multiple records, each record still needs framing:

~~~text
recordLength | sequence | schemaVersion | payload | checksum
~~~

Readers must verify:

- The offset lies within the mapped region.
- The header has enough bytes.
- Length is non-negative and within limits.
- `offset + header + payload + checksum` does not overflow.
- The record does not exceed the window capacity.
- Checksum and sequence are valid.
- The schema version is supported.

Never trust a length from the file to allocate buffers arbitrarily. Validate bounds before slicing or reading payloads. If a record exceeds the window, use an appropriate window or read via `FileChannel`.

## 19. Example Reading Multiple Records in a Mapping

The following example uses simple framing of a 4-byte length and payload; the code illustrates boundary checks and does not yet include checksum/schema validation:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.MappedByteBuffer;

static byte[] readPayload(MappedByteBuffer mapped, int offset)
        throws IOException {
    if (offset < 0 || offset > mapped.limit() - Integer.BYTES) {
        throw new IOException("Not enough bytes for record header");
    }

    ByteBuffer view = mapped.asReadOnlyBuffer();
    view.order(ByteOrder.BIG_ENDIAN);
    view.position(offset);

    int length = view.getInt();
    if (length < 0 || length > 1_048_576) {
        throw new IOException("Record length exceeds limit");
    }
    if (length > view.remaining()) {
        throw new IOException("Payload exceeds mapped region");
    }

    byte[] payload = new byte[length];
    view.get(payload);
    return payload;
}
~~~

The method uses a read-only view to avoid altering the original buffer's position. In a real application, also validate checksums/headers and avoid copying payloads if the workload requires zero-copy; however, zero-copy also extends the lifetime of the mapping and views.

## 20. When to Use `FileChannel` Instead of Memory Mapping

Memory mapping typically suits repeated random access to data with a stable layout. `FileChannel` or streams may be better when:

- Data is read sequentially once.
- Records are small and processed then discarded immediately.
- Files are frequently appended or rotated.
- Explicit control over partial reads/writes and backpressure is needed.
- Deterministic resource closing is desired.
- File sizes are small and mapping yields no measurable benefit.
- The deployment environment has tight limits on address space or mapping counts.

Do not turn an entire store into memory-mapped files just to avoid a few `read` calls. Benchmark on real file sizes, access patterns, concurrency, and storage.

## 21. Durability and Crash Recovery

`MappedByteBuffer.force()` can be used to request synchronizing mapping changes, but it is not a transaction commit. An application must define:

- Which bytes are written first.
- When the checksum is computed and written.
- Which commit marker or sequence identifies a valid record.
- On which region and at what point `force` is called.
- Which metadata/manifests need updating.
- Whether directory entries require syncing per platform.
- How recovery handles partially written records.

If a crash occurs while modifying a record in place, the checksum may be wrong. Recovery must halt or quarantine the record per framing rules; never assume either old or new values are valid automatically.

For critical data, immutable generations or append-only logs are usually easier to recover than overwriting multiple fields in a mapping. Memory mapping can still be used to read those immutable generations.

## 22. Truncated or Resized Files

Changing a file's size while a mapping is still alive is a risky scenario. A reader can access a region no longer backed by the file. Behavior can vary across operating systems and providers.

Operational rules:

- Do not truncate a segment currently mapped by readers.
- Do not reuse a segment ID for a new file while old mappings still exist.
- Use immutable generation IDs for each file.
- Wait for reader leases to expire before reclaiming.
- If resizing is needed, create a new file/generation, copy/verify, and then publish the pointer.

## 23. Monitoring Memory Mapping

Operations must observe:

- Number of live mappings and total mapped bytes.
- Number of mappings per file/generation.
- Page faults and access latency.
- Cache hit ratio if provided by the platform.
- `force` count and `force` duration.
- Mapping errors due to permissions, size, or address space.
- Number of generations awaiting reader release.
- Checksum/framing error counts when reading mappings.

Mapped bytes do not equal resident memory. Large mapped regions can occupy virtual address space while only a fraction of pages are resident. Use appropriate metrics instead of treating total mapping size as actual RAM used.

## 24. Testing the Three Modes

Tests should cover:

1. `READ_ONLY` reads the exact bytes and `put` throws `ReadOnlyBufferException`.
2. `READ_WRITE` updates bytes and calls `force`; reopening the file verifies contents.
3. `PRIVATE` updates the buffer while the source file does not receive those changes.
4. Each mode opens with the exact minimum required channel permissions.
5. Negative `position`, negative `size`, overflow, and regions past EOF are rejected.
6. Empty files are handled separately.
7. Large mapping windows and window-crossing records are handled properly.
8. Concurrent readers and writers obey the lock/version protocol.
9. Process crashes between payload and checksum are detected.
10. Truncate/replace is deferred until mappings/leases are released.
11. Channel closes while mapping remains in use; lifetime is properly understood.
12. Multiple threads accessing the same buffer use proper synchronization.
13. `FileLock` contention between two processes on the target filesystem.
14. `READ_ONLY` mappings when another process edits the file are not assumed to have instant visibility.
15. `PRIVATE` mappings are not mistaken for consistent snapshots.

Durability tests should run on the target filesystem and hardware. A unit test in RAM or a temporary filesystem does not prove power-loss behavior.

## 25. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Using `READ_WRITE` when only reads are needed | Increases risk of accidental file corruption | Choose `READ_ONLY` |
| Thinking `PRIVATE` writes changes to the file | Desired data is not persisted | Use `READ_WRITE` or a writer protocol |
| Thinking `READ_ONLY` is an immutable snapshot | Reads unexpectedly modified data | Use immutable generations/leases |
| Calling `put` and assuming data is durable | Crash can lose updates | `force` and a commit protocol |
| Thinking `force` creates a multi-field transaction | Readers can observe partial records | Version/marker/checksum or append-only |
| Closing channel then deleting file immediately | Mapping may still be alive | Manage mapping lifetime and reader leases |
| Mapping a large file into a single buffer | Exceeds `ByteBuffer`/address space limits | Windowed mapping or `MemorySegment` |
| Truncating a file while mapped | Accesses invalid region | Immutable generations and grace period |
| Using `FileLock` as a memory barrier | Does not ensure thread visibility or record atomicity | Combine synchronization and protocol |
| Not validating length before reading | Buffer underflow or oversized allocation | Bounds checks and payload limits |

## 26. Selection and Implementation Checklist

- [ ] Clearly identify the goal: reading, shared writing, or private copy-on-write.
- [ ] Choose `READ_ONLY`, `READ_WRITE`, or `PRIVATE` matching required semantics.
- [ ] Open `FileChannel` with the minimum permissions for the mode.
- [ ] Validate `position`, `size`, overflow, and file size before mapping.
- [ ] Use windows for large files exceeding traditional buffer limits.
- [ ] Verify framing, length, sequence, schema, and checksum.
- [ ] Use `force()` per durability policy for `READ_WRITE` mappings.
- [ ] Do not treat `force()` as a transaction commit or directory sync.
- [ ] Coordinate threads/processes via locks and version protocols.
- [ ] Do not truncate/replace while mappings or reader leases are alive.
- [ ] Understand that mappings can outlive `channel.close()`.
- [ ] Have a strategy to release mappings and limit mapping counts.
- [ ] Use immutable generations when stable reader views are needed.
- [ ] Benchmark against `FileChannel` read/write on real workloads.
- [ ] Test on the deployment filesystem and JDK.

## 27. Self-Check

1. How does `READ_ONLY` differ from `READ_WRITE` in permission to modify mapped contents?
2. What does `PRIVATE` copy-on-write mean, and why is it not a transaction snapshot?
3. Why does `READ_ONLY` not guarantee the file cannot be modified by another process?
4. In what cases does `READ_WRITE` need to call `force()`?
5. How does `force()` differ from commit markers and directory sync?
6. Why does `MappedByteBuffer` have a different size limit than the `long` parameters of `map`?
7. Why does closing `FileChannel` not mean the mapping has already been unmapped?
8. Does `FileLock` automatically make multi-field writes atomic?
9. Why should a segment not be truncated while readers still hold mappings?
10. When is `FileChannel` read/write a simpler and more suitable choice than memory mapping?

Choose the mode by storage semantics: `READ_ONLY` to read through a mapping, `READ_WRITE` to modify a shared file region and `force` per the durability policy, and `PRIVATE` to test copy-on-write edits without writing back to the source file. No mode automatically provides transactions, locks, or consistent snapshots. Combine framing, versions, checksums, locks, generations, and lifetime management so readers never see partial data and files are never reclaimed while mappings remain in use.
