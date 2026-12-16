# Using MappedByteBuffer for Data Access

When binary data must be read at many positions in a file, a Java application can use `FileChannel.map()` to map a file region into the process's address space. The result is a `MappedByteBuffer`, allowing bytes and primitive data types to be read using operations similar to `ByteBuffer`. The operating system loads data pages when they are accessed; the application does not need to write block-reading loops just to reach an offset.

Memory mapping is useful for large indexes, fixed lookup tables, data files with offset-addressable records, and random-read workloads. It does not automatically create transactions, does not guarantee multi-field writes are atomic, and does not replace checksum verification, locking, or recovery procedures. You must clearly understand mapping modes, mapping lifecycle, size limits, data synchronization, and behavior when a file changes while mapped.

This lesson belongs to the `DATA_PERSISTENCE_FILE_PERSISTENCE` module, focusing on durable data storage using Java `Path`, `Files`, record formats, and directory organization. Learners practice atomic writes, fsync, inter-process locking, integrity checks, crash recovery, backups, and testing to protect data when applications fail. The primary examples target Java 11 and above.

## Objectives

After this lesson, you can:

- Explain memory mapping and the role of `MappedByteBuffer`.
- Choose `READ_ONLY`, `READ_WRITE`, or `PRIVATE` for the right purpose.
- Map a whole small file or a file region by offset.
- Read headers and records using absolute access and explicit byte order.
- Validate size, offset, and limits before mapping.
- Update mapped data regions and call `force()` at the right time.
- Distinguish visibility, durability, and atomicity.
- Coordinate readers and writers using immutable generations and file locks.
- Handle the 2 GB limit, memory pressure, and mapping lifecycle.
- Test data corruption, crashes, and concurrent access.

## 1. What Is Memory Mapping?

With standard reading, the application asks the operating system to read bytes into an application-managed buffer. With memory mapping, the application maps a file region into the virtual address space. When code accesses a position in the buffer, the operating system handles a page fault if the corresponding page is not yet in memory and loads the required data.

~~~text
Java application
      |
      | FileChannel.map(position, size)
      v
MappedByteBuffer
      |
      | get(index), getLong(offset), ...
      v
Process virtual address space
      |
      | page fault / page cache
      v
File system and storage device
~~~

Mapping does not mean the entire file is immediately read into RAM. Pages are usually loaded on demand and can be evicted from memory by the operating system. Nor does mapping turn a file into a Java object with unlimited access: the buffer still has finite capacity and indices, and each access has its own page fault, page cache, and I/O costs.

### When Is Mapping Useful?

- Random reads of many records by offset.
- Lookup in indexes or mapping tables with a stable binary layout.
- Multiple components needing access to the same file region without managing repeated read buffers manually.
- Reading large files in windows, where each window fits within the buffer limit.
- Accessing read-mostly data that changes infrequently while readers are active.

### When Should Mapping Be Avoided?

- Very small files read sequentially once; buffered streams may be simpler.
- Data requiring multi-file transactions or rollback-capable updates.
- Files frequently resized, truncated, or replaced while readers are using them.
- Applications needing immediate mapping release at a deterministic point while still using Java 11 APIs.
- Small, random write workloads requiring complex synchronization/locking; mapping benefits may not outweigh management overhead.

There is no rule that memory mapping is always faster than standard I/O. Benchmark with realistic file sizes, access patterns, filesystems, operating systems, and concurrency.

## 2. Mapping Modes

`FileChannel.map()` takes a `MapMode`:

| Mode | Read | Write via buffer | Changes to underlying file |
|---|---|---|---|
| `READ_ONLY` | Yes | No; `put` operations throw `ReadOnlyBufferException` | No. |
| `READ_WRITE` | Yes | Yes | Changes are written to the file per mapping semantics; use `force()` to request synchronization. |
| `PRIVATE` | Yes | Yes | Copy-on-write; buffer changes are not written to the underlying file. |

Choose the mode based on data ownership:

- Use `READ_ONLY` for readers, parsers, index scans, and validation.
- Use `READ_WRITE` when the application genuinely needs in-place file region edits and already has a synchronization/locking protocol.
- Use `PRIVATE` when you need a private mutable view in memory, such as testing transformations or analysis without writing back to the file.

`PRIVATE` is not a transaction or durable rollback mechanism. It only creates mapping-private modifications; when the mapping ends, those changes do not become file contents.

## 3. Mapping a Read-Only File

The following example opens a file read-only, handles an empty file separately, and rejects sizes exceeding `MappedByteBuffer` limits in Java 11:

~~~java
import java.io.IOException;
import java.nio.ByteOrder;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

void inspectMappedFile(Path path) throws IOException {
    try (FileChannel channel = FileChannel.open(
            path, StandardOpenOption.READ)) {
        long size = channel.size();
        if (size == 0) {
            System.out.println("File is empty");
            return;
        }
        if (size > Integer.MAX_VALUE) {
            throw new IOException(
                    "Use windowed mapping for files larger than 2 GB");
        }

        MappedByteBuffer mapped = channel.map(
                FileChannel.MapMode.READ_ONLY, 0, size);
        mapped.order(ByteOrder.BIG_ENDIAN);

        byte firstByte = mapped.get(0);
        int firstUnsigned = Byte.toUnsignedInt(firstByte);
        System.out.println("First byte = " + firstUnsigned);
    }
}
~~~

`FileChannel.map()` takes `long` offset and size, but the result in Java 11 is a `MappedByteBuffer` with `int` capacity. Therefore, a single mapping cannot represent an arbitrarily large file beyond the `ByteBuffer` limit. A later section covers windowed mapping.

Closing `FileChannel` does not immediately unmap the mapping. A mapping has its own lifecycle and is typically released when the buffer is no longer referenced and a cleaner processes it. Therefore, the example above only closes the channel; do not assume the mapped region is guaranteed to be released as soon as execution exits the try-with-resources block.

## 4. Validating the Header Before Reading Records

Never access the payload immediately upon mapping success. A file is still input data that may be corrupted or created by another version. Verify:

1. File size is large enough to hold the minimum header.
2. Magic bytes match the file type.
3. Format major/minor versions are supported by the reader.
4. Header length is within bounds.
5. Header checksum is valid.
6. Byte order, flags, and record framing are understood.
7. Generation in the header matches the open manifest or snapshot.

Example 32-byte header layout:

| Offset | Size | Field |
|---:|---:|---|
| 0 | 8 | ASCII magic. |
| 8 | 2 | Format major. |
| 10 | 2 | Format minor. |
| 12 | 4 | Header length. |
| 16 | 8 | Generation. |
| 24 | 4 | Record count. |
| 28 | 4 | CRC32C of the preceding 28 bytes. |

This is an illustrative layout. A real format must define signedness, endianness, checksum range, and extension rules upfront.

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.charset.StandardCharsets;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;
import java.util.Arrays;
import java.util.zip.CRC32C;

final class MappedHeader {
    static final int SIZE = 32;
    static final byte[] MAGIC =
            "ORDIDX01".getBytes(StandardCharsets.US_ASCII);

    final int major;
    final int minor;
    final int headerLength;
    final long generation;
    final long recordCount;

    MappedHeader(int major, int minor, int headerLength,
                 long generation, long recordCount) {
        this.major = major;
        this.minor = minor;
        this.headerLength = headerLength;
        this.generation = generation;
        this.recordCount = recordCount;
    }
}

MappedHeader readMappedHeader(FileChannel channel) throws IOException {
    long size = channel.size();
    if (size < MappedHeader.SIZE) {
        throw new IOException("Truncated header");
    }

    MappedByteBuffer header = channel.map(
            FileChannel.MapMode.READ_ONLY, 0, MappedHeader.SIZE);
    header.order(ByteOrder.BIG_ENDIAN);

    byte[] magic = new byte[MappedHeader.MAGIC.length];
    ByteBuffer magicView = header.duplicate();
    magicView.position(0);
    magicView.get(magic);
    if (!Arrays.equals(magic, MappedHeader.MAGIC)) {
        throw new IOException("Invalid file magic");
    }

    int major = Short.toUnsignedInt(header.getShort(8));
    int minor = Short.toUnsignedInt(header.getShort(10));
    long headerLengthValue = Integer.toUnsignedLong(header.getInt(12));
    long generation = header.getLong(16);
    long recordCount = Integer.toUnsignedLong(header.getInt(24));
    long expectedCrc = Integer.toUnsignedLong(header.getInt(28));

    if (headerLengthValue != MappedHeader.SIZE) {
        throw new IOException("Unsupported header length");
    }
    if (generation < 0) {
        throw new IOException("Invalid generation");
    }

    byte[] checked = new byte[28];
    ByteBuffer checkedView = header.duplicate();
    checkedView.position(0);
    checkedView.limit(checked.length);
    checkedView.get(checked);
    CRC32C crc = new CRC32C();
    crc.update(checked, 0, checked.length);
    if (crc.getValue() != expectedCrc) {
        throw new IOException("Header CRC32C mismatch");
    }

    if (major != 1 || minor > 0) {
        throw new IOException("Unsupported file format version");
    }

    return new MappedHeader(major, minor,
            Math.toIntExact(headerLengthValue), generation, recordCount);
}
~~~

The example intentionally uses a fixed header length to focus on mapping reads. If the format supports extensions, map the fixed prefix first, verify the header length, and then map/read the extension within a maximum bound. Do not allocate or map a large region solely based on an unverified length.

## 5. Accessing Records by Offset

An advantage of mapping is jumping directly to a record if the format allows computing its offset. Suppose a file has a 32-byte header and fixed 32-byte records:

~~~text
record:
  id        : 8 bytes
  status    : 1 byte
  flags     : 1 byte
  reserved  : 6 bytes
  amount    : 8 bytes
  updatedAt : 8 bytes
~~~

Offset of the $n$-th record:

\[
offset(n) = HEADER\_SIZE + n \times RECORD\_SIZE
\]

Always check for overflow and file bounds before mapping:

~~~java
long recordOffset(long index, long headerSize, long recordSize)
        throws IOException {
    if (index < 0 || headerSize < 0 || recordSize <= 0) {
        throw new IOException("Invalid record coordinates");
    }
    try {
        return Math.addExact(headerSize,
                Math.multiplyExact(index, recordSize));
    } catch (ArithmeticException overflow) {
        throw new IOException("Record offset overflow", overflow);
    }
}

void readOrder(FileChannel channel, long index) throws IOException {
    long offset = recordOffset(index, 32, 32);
    long end;
    try {
        end = Math.addExact(offset, 32);
    } catch (ArithmeticException overflow) {
        throw new IOException("Record end overflow", overflow);
    }
    if (end > channel.size()) {
        throw new IOException("Record is outside the file");
    }

    MappedByteBuffer record = channel.map(
            FileChannel.MapMode.READ_ONLY, offset, 32);
    record.order(ByteOrder.BIG_ENDIAN);

    long id = record.getLong(0);
    byte status = record.get(8);
    long amountMinorUnits = record.getLong(16);
    long updatedAtEpochMillis = record.getLong(24);

    System.out.printf("id=%d status=%d amount=%d updatedAt=%d%n",
            id, Byte.toUnsignedInt(status),
            amountMinorUnits, updatedAtEpochMillis);
}
~~~

Absolute access such as `getLong(offset)` and `get(offset)` does not modify the buffer's position. It is useful when multiple code paths read fields at fixed offsets. However, `MappedByteBuffer`/`ByteBuffer` is not a thread-safe structure; absolute access does not automatically provide locking, atomicity, or memory ordering across multiple writers.

If records have variable lengths, do not multiply the index by a record size. Read the offset from a verified index or scan record framing using length prefixes. Check the offset and record length before mapping the record region.

## 6. Mapping a File Region Instead of the Whole File

`map(mode, position, size)` maps a region starting at byte `position` with length `size`. This is appropriate for reading a single record or a small partition.

Procedure:

1. Open the channel with matching permissions.
2. Read the file size.
3. Calculate the offset using overflow-checked arithmetic.
4. Verify `position + size` does not exceed the file size.
5. Map only the needed region.
6. Read/write using relative offsets within the buffer.
7. Keep the mapping within a short operation scope and prevent the file from being truncated while in use.

The offset passed to the API does not need manual alignment to the operating system's page size. The provider handles underlying alignment details. The application must still compute the logical record offset accurately.

Mapping small regions reduces address space footprint and avoids creating an enormous buffer. However, continuously creating too many small mappings also adds overhead and complicates lifecycle management. Neighboring records can be grouped into a window to amortize mapping cost.

## 7. Reading Large Files in Windows

In Java 11, a `ByteBuffer`'s capacity is an `int`. Therefore, for large files, divide the file into windows smaller than the buffer limit:

~~~text
File: 12 GB
  window 0: [0, 256 MB)
  window 1: [256 MB, 512 MB)
  window 2: [512 MB, 768 MB)
  ...
  window N: final region
~~~

Example sequential scan in 256 MiB windows:

~~~java
import java.io.IOException;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

void scanInWindows(Path path) throws IOException {
    final long windowSize = 256L * 1024 * 1024;

    try (FileChannel channel = FileChannel.open(
            path, StandardOpenOption.READ)) {
        long fileSize = channel.size();
        long position = 0;

        while (position < fileSize) {
            long remaining = fileSize - position;
            long length = Math.min(windowSize, remaining);

            MappedByteBuffer window = channel.map(
                    FileChannel.MapMode.READ_ONLY, position, length);
            processWindow(window, position);

            position = Math.addExact(position, length);
        }
    }
}

void processWindow(MappedByteBuffer window, long fileOffset)
        throws IOException {
    // Parse complete records within the window.
    // If a record crosses a window boundary, retain the needed tail
    // or map a larger region for that record.
}
~~~

This snippet illustrates partitioning regions; it does not automatically handle records crossing boundaries. A production parser needs one of the following approaches:

- Align window boundaries with record boundaries if an offset index exists.
- Retain the incomplete trailing bytes and prepend them to bytes from the next window.
- Once record length is known, map a dedicated region for the boundary-crossing record.
- Use a block/segment format so records never cross block boundaries.

Do not advance `position` with unchecked addition; use `Math.addExact` or prove bounds from verified limits. If the file changes size during scanning, snapshot consistency is no longer guaranteed.

## 8. Random Reads and Locality

Memory mapping is suitable when the program knows the offsets to access, but performance depends on locality:

- Accessing nearby records can reuse the same page.
- Jumping randomly across a large file can cause many page faults and small I/O operations.
- Sequential scanning can benefit from OS readahead.
- Multiple processes accessing the same region can share the OS page cache, though not all costs should be assumed freely shared.
- A large mapping does not mean all pages are pinned in RAM.

Index designs should group lookups with locality, avoid overly frequent map/unmap cycles, and measure page faults, throughput, p95/p99 latency, and memory pressure. If data is only read sequentially, a buffered channel/stream may be faster and easier to manage.

## 9. Using `READ_WRITE` to Update a Record

A writable mapping allows modifying bytes within the mapped region. The following example illustrates updating the status of a fixed record. Assumptions:

- The file is already created and fully sized.
- Record layout/version has already been verified.
- All writers follow the same file-lock protocol.
- The status byte does not require updating multiple fields as a transaction.

~~~java
import java.io.IOException;
import java.nio.ByteOrder;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.channels.FileLock;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

void updateStatus(Path path, long recordIndex, byte newStatus)
        throws IOException {
    final int headerSize = 32;
    final int recordSize = 32;
    final int statusOffset = 8;

    try (FileChannel channel = FileChannel.open(path,
            StandardOpenOption.READ, StandardOpenOption.WRITE)) {
        long offset = recordOffset(recordIndex, headerSize, recordSize);
        long end;
        try {
            end = Math.addExact(offset, recordSize);
        } catch (ArithmeticException overflow) {
            throw new IOException("Record end overflow", overflow);
        }
        if (end > channel.size()) {
            throw new IOException("Record is outside the file");
        }

        try (FileLock ignored = channel.lock(offset, recordSize, false)) {
            MappedByteBuffer record = channel.map(
                    FileChannel.MapMode.READ_WRITE, offset, recordSize);
            record.order(ByteOrder.BIG_ENDIAN);

            validateRecordBeforeUpdate(record);
            record.put(statusOffset, newStatus);
            record.force();
        }
    }
}
~~~

`validateRecordBeforeUpdate` must check record type/schema, valid state, and checksum according to the actual format. The example demonstrates mapping a record and requesting synchronization; it does not automatically make record mutation an atomic transaction.

If a record has a CRC/checksum, the checksum must be recomputed across all protected bytes. On a crash between writing the status and the checksum, the record may become invalid. To protect critical data, use a WAL/undo record or write a new record/generation and publish via a pointer. Do not rely on a single byte typically being written atomically on a CPU architecture as a portable guarantee for filesystems.

## 10. `READ_ONLY`, `READ_WRITE`, and `PRIVATE` in Practice

### `READ_ONLY`

- Readers cannot modify the file via the buffer.
- Suitable for parsers, scans, and multiple readers.
- The file can still be modified/truncated by another process if the protocol does not prevent it; a read-only mapping does not create an automatic snapshot.

### `READ_WRITE`

- Writing through the buffer modifies the mapped file region.
- `force()` is needed to request writing mapping changes to storage.
- Requires locks and a transaction protocol if there are concurrent writers or multi-field records.
- Does not automatically synchronize other metadata such as manifests, directory entries, or related indexes.

### `PRIVATE`

- Writing to the mapping creates private copy-on-write changes.
- The underlying file does not receive these changes.
- Used for experimentation or temporary transformations; not used to persist durable results.

Do not pick `PRIVATE` expecting `force()` to write private data back to the file. Do not pick `READ_WRITE` merely to avoid file write code; this mode increases responsibility for concurrency and durability.

## 11. `force()`: Visibility and Durability

After modifying a `READ_WRITE` region, call `MappedByteBuffer.force()` to request synchronizing the mapping's changes to the storage device per the provider/OS contract.

~~~java
MappedByteBuffer mapped = channel.map(
        FileChannel.MapMode.READ_WRITE, offset, length);

mapped.putLong(0, newValue);
mapped.force();
~~~

Distinguish three concepts:

| Concept | Question |
|---|---|
| Visibility | When can other readers observe the new bytes? |
| Durability | Have the changes been requested to synchronize to storage? |
| Atomicity | Can readers/crashes see a partial update? |

`force()` pertains to durability of the mapped region. It does not create a transaction, does not guarantee a group of fields changes atomically, and does not synchronize related files. Visibility across threads/processes requires a separate synchronization protocol; do not infer it from calling `force`.

Actual durability also depends on the filesystem, OS, storage device, controller, and cache configuration. For critical data, crash testing on the deployment environment and designing recovery from journals/backups are necessary.

### `force()` vs. `FileChannel.force()`

- `MappedByteBuffer.force()` requests writing changes of the mapped buffer region.
- `FileChannel.force(boolean metaData)` requests synchronizing changes made via the channel; the metadata parameter controls synchronizing file metadata per the API.
- Do not treat the two calls as transactions or interchangeable in every scenario.
- File creation/renaming and directory entry durability have separate requirements; Java NIO does not provide a portable contract to force all directory entries across every filesystem.

## 12. Mapping Does Not Create Atomic Updates

Suppose a record contains:

~~~text
balance | status | checksum
~~~

The writer updates `balance`, `status`, and `checksum` using three `put` calls. If the process or machine stops between calls, the file may contain:

- New balance, old status.
- New balance, new status, but old checksum.
- Partial bytes of a multi-byte field.

Calling `force()` after each field still does not turn the entire record into a transaction; readers can observe intermediate states. For data requiring consistency:

1. Use locks to prevent writers/readers from violating the protocol.
2. Write intent/undo information to a WAL before in-place modification.
3. Write and `force` bytes in the order recovery requires.
4. Verify checksums and invariants.
5. Write a durable commit marker.
6. Recovery must be able to undo or replay.

An often simpler design is writing a new immutable generation, forcing and validating it completely, and then atomically publishing a pointer. Mapping remains useful for reading that generation.

## 13. Locking When Accessing a Mapping

`MappedByteBuffer` does not lock automatically. If multiple threads or processes write to the same region concurrently, operations can interleave and corrupt data.

Options:

- In-JVM locks such as `ReentrantReadWriteLock` to coordinate threads.
- `FileLock` to coordinate processes following the same protocol.
- Partition/record ownership so writers never edit the same region concurrently.
- Immutable generations so readers only read published data.

Region locking example:

~~~java
try (FileLock lock = channel.lock(offset, length, false)) {
    MappedByteBuffer mapped = channel.map(
            FileChannel.MapMode.READ_WRITE, offset, length);
    updateAndValidate(mapped);
    mapped.force();
}
~~~

`FileLock` is typically advisory: processes that do not acquire the lock can still access the file. Channels within the same JVM attempting to acquire overlapping lock regions can receive `OverlappingFileLockException` rather than blocking like a standard thread mutex. Separate JVM locking layers and timeout/retry rules are required.

Shared locks are appropriate only when supported by the provider and the channel is opened for reading. Do not assume all network filesystems have the same locking semantics as local filesystems. All writers, recovery paths, and maintenance tools must use the same protocol.

## 14. Reader Consistency When a File Can Change

A read-only mapping does not mean immutable data. If another process writes to the file, changes may be observed depending on the operating system and filesystem; a specific visibility behavior should not be relied upon as a portable contract.

If the file is truncated while mapped, accessing the no-longer-backed region has platform-dependent behavior and can cause severe errors. Avoid truncating or resizing files while mappings remain active.

Safe pattern for snapshot data:

1. Writer creates a new generation in a separate directory.
2. Writes, forces, and validates the generation.
3. Publishes a pointer to the new generation.
4. Reader reads the pointer once and pins that generation.
5. Reader only maps files inside the pinned generation.
6. Garbage collector retains old generations until readers are no longer using them.

Do not overwrite/truncate files currently mapped by readers. Atomically replacing a path can behave differently across OSes while a file is mapped; design the generation lifecycle and test on the target platform.

## 15. `MappedByteBuffer` Lifecycle

In Java 11, `MappedByteBuffer` has no public `close()` or `unmap()` method. Closing the channel does not release the mapping immediately. Mappings are typically reclaimed when the buffer is no longer reachable and a cleaner executes unmapping, at a non-deterministic time.

Consequences:

- Do not create unbounded small mappings in long-running loops.
- Do not retain mappings in unbounded caches.
- Limit mapping count and reference retention duration.
- Avoid relying on immediately deleting/renaming still-mapped files; Windows typically has different file-sharing constraints than Unix.
- Do not use internal APIs such as `Unsafe.invokeCleaner` as a portable solution.

If deterministic lifetimes and access beyond `ByteBuffer` limits are needed, newer JDKs provide the Foreign Function & Memory API with `MemorySegment` and `Arena`. That is a different API from the Java 11 examples in this lesson; choose based on the target JDK and verify compatibility before adopting it.

## 16. `load()`, `isLoaded()`, and Page Residency

`MappedByteBuffer.load()` requests loading the mapping's pages into memory. It can be helpful when the application knows it is about to access a region and wants to proactively pre-touch it, though it can trigger heavy I/O and increase memory pressure.

`isLoaded()` is only a hint that pages are resident; the result is no guarantee that the next read will not page-fault. Pages can be evicted from RAM immediately after checking.

Do not use `isLoaded()` as a business correctness condition. It is performance information, not data state.

## 17. File Size, Resizing, and Sparse Files

Before mapping:

- Check that the file exists, has the expected type, and has proper permissions.
- Check that the `position + size` range does not overflow.
- Check that the region to map lies within the prepared file.
- Do not rely on implicit file extension when mapping past EOF.
- Do not truncate/resize the file while mappings are in use.

If you need to create a sufficiently large file, open a writable channel and explicitly write/extend the file under a clear protocol before mapping. File extension and metadata synchronization must complete before readers use the mapping.

Sparse files can have regions that read back as zero bytes without occupying corresponding physical storage. Do not confuse logical size with allocated storage capacity. If guaranteed allocation is required, use filesystem/OS-specific mechanisms and verify in the deployment environment.

## 18. The 2 GB Limit and Windowed Mapping

In Java 11, a single `MappedByteBuffer` cannot represent a region with capacity exceeding `Integer.MAX_VALUE`. For large files:

- Map small windows.
- Keep global offsets as `long`.
- Convert global offsets to relative offsets within the window using checked arithmetic.
- Do not let records span windows unhandled by the parser.
- Limit the number of live mappings.

Window size does not have to be 2 GB. Choose smaller sizes to reduce address-space pressure and aid cleanup. Benchmark based on page size, locality, and actual reader counts.

## 19. Writing and Forcing a Mapping: File Initialization Example

Example creating a fixed-record file first, forcing the initial file, and then mapping a record to edit:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

void createOrderFile(Path path, int recordCount) throws IOException {
    final int headerSize = 32;
    final int recordSize = 32;
    if (recordCount < 0) {
        throw new IllegalArgumentException("recordCount must be non-negative");
    }

    long totalSize;
    try {
        totalSize = Math.addExact(headerSize,
                Math.multiplyExact((long) recordCount, recordSize));
    } catch (ArithmeticException overflow) {
        throw new IOException("File size overflow", overflow);
    }

    try (FileChannel channel = FileChannel.open(path,
            StandardOpenOption.CREATE_NEW,
            StandardOpenOption.READ,
            StandardOpenOption.WRITE)) {
        ByteBuffer zeros = ByteBuffer.allocate(64 * 1024);
        long remaining = totalSize;
        while (remaining > 0) {
            zeros.clear();
            zeros.limit((int) Math.min(zeros.capacity(), remaining));
            while (zeros.hasRemaining()) {
                channel.write(zeros);
            }
            remaining -= zeros.limit();
        }
        channel.force(true);
    }
}
~~~

This snippet initializes a zeroed region to demonstrate preparing the size before mapping; it does not yet write a valid header/records. In a real application, the writer must write the header and each record in the proper format, compute checksums, `force`, and only then allow readers to map. Do not treat this zeroed file as valid business data.

## 20. Checksums and Record Validation When Mapping

Mapping only provides a way to access bytes. It does not verify:

- Whether the record matches the expected type/schema.
- Whether the checksum matches.
- Whether the offset lies within the published generation.
- Whether field values are valid.
- Whether references point to existing records.

For fixed records, bytes can be read into a small region to compute CRC32C. For large records, compute the checksum chunk by chunk to avoid allocating an additional large byte array. Validate header and length before mapping payloads.

If a file is mutable, the checksum can change while the reader is computing it. Use locks, immutable generations, or a snapshot protocol to ensure the checker reads a stable state.

## 21. Error and Crash Handling

Scenarios to distinguish:

| Scenario | Handling approach |
|---|---|
| Empty file or shorter than header | Do not map payload; report missing/truncated file. |
| Unsupported magic/version | Reject parsing and preserve file for appropriate migration. |
| Record length exceeds limit | Reject before mapping/allocating. |
| Checksum mismatch | Quarantine record/generation per recovery policy. |
| Crash after mapped `put` but before `force` | Contents after restart cannot be assumed; verify checksum/journal and recover. |
| Crash after `force` but before commit marker | Data may be written while transaction is uncommitted; apply WAL protocol. |
| File truncated while mapping is alive | Platform-dependent behavior; avoid via immutable generations and locks. |
| Mapping still holds file after channel closes | Manage references/lifecycle; do not assume immediate unmap. |

If mapping is used to update critical data, a WAL must durably record intent or before-images prior to editing. Recovery reads the journal, determines commit/abort decisions, and verifies checksums/file state. Never infer a commit just because new bytes appear in the mapping.

## 22. Performance and Operational Limits

Measure metrics:

- Throughput and latency for sequential/random access patterns.
- Page faults and I/O wait time.
- Concurrent mapping count and mapping hold duration.
- Resident memory/page cache pressure.
- `force` count and `force` duration.
- Lock contention and writer wait time.
- Index cache hit ratio.

Points to consider:

- Large mappings can occupy address space even when not all pages are resident.
- Random access can produce heavy page faults.
- Many small mappings increase management overhead.
- Overly frequent `force` calls can degrade throughput.
- Insufficient `force` calls can violate the durability contract.
- Multiple writers on the same page can cause false sharing and contention.

Optimize only after defining durability, consistency, and recovery semantics. Never drop `force` or locks just to get better benchmark numbers.

## 23. Common Mistakes

### Assuming `map` Means Reading the Entire File into RAM

Mapping uses virtual address space and page faults. Pages are loaded on demand; memory pressure can still happen.

### Mapping an Empty File

There is no byte range to access. Handle size 0 before calling `map`.

### Mapping a File Larger Than the `ByteBuffer` Limit

In Java 11, use windowed mapping with `long` offsets and each window's capacity within `int` limits.

### Not Validating Offset/Length

Arithmetic overflow or regions past EOF can cause readers to access invalid data. Use `Math.addExact`, `Math.multiplyExact`, and file size checks.

### Thinking Closing `FileChannel` Unmaps the Buffer

Mappings have their own lifecycle. Do not rely on immediate unmapping upon channel closure.

### Calling `force` and Thinking You Have a Transaction

`force` addresses durability of the mapped region, not multi-field/file atomicity. Use a WAL or immutable generations.

### Letting Multiple Writers Update the Same Buffer

`ByteBuffer` is not thread-safe. Use JVM locks, `FileLock`, and a single-writer-per-region protocol.

### Truncating a File While Readers Have Mappings

Behavior is platform-dependent and can cause severe errors. Use immutable generations and retain files until readers complete.

### Using `PRIVATE` to Persist Changes

`PRIVATE` is private copy-on-write; changes are not written back to the underlying file.

## 24. Procedure for Using `MappedByteBuffer`

1. Confirm the workload benefits from random access or large data regions.
2. Define the file format, header, record framing, endianness, and checksums.
3. Open `FileChannel` with the minimum required permissions.
4. Validate file size, offset, length, and version before mapping.
5. Choose `READ_ONLY`, `READ_WRITE`, or `PRIVATE` according to intent.
6. Set byte order and use absolute access when appropriate.
7. Verify checksums/invariants before trusting payloads.
8. For writes, acquire locks and call `force` per the durability contract.
9. Do not resize/truncate the file while mappings are in use.
10. Limit mapping lifetime/count and use windows for large files.
11. Test crashes, concurrency, and behavior on the target filesystem.
12. Optimize only after measuring latency, page faults, memory, and `force` cost.

## Practice Exercise

Create a binary index file with a header containing magic, format version, header length, generation, record count, and CRC32C. Each fixed-size record has an ID, status, amount, and timestamp. Use big-endian and clearly define the offset of each field.

Write a Java program using `FileChannel.map(READ_ONLY, ...)` to read the header, verify the checksum, and access records by index. Test negative record indices, offset overflow, truncated files, invalid magic, and generation mismatches. The program must reject corrupted data before reading payloads.

Next, use `READ_WRITE` to update a status byte on a test file. Acquire a `FileLock` for the record region, validate the record, update it, recompute the checksum, and call `force()`. Inject stops before/after `put` and `force`; restart to observe why mapping does not replace a WAL/transaction.

Finally, create a file larger than 2 GB in a test environment and read it in small windows. Handle records at window boundaries, limit the number of live mappings, and measure sequential scans vs. random lookups. Record throughput, latency, page faults, memory pressure, and `force` duration on the deployment filesystem.
