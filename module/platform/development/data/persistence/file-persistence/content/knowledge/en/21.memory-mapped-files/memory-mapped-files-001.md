# Mechanism for Mapping a File Region into a Process Address Space

Memory mapping allows a process to work with a region of a file through addresses in its own virtual address space. Instead of reading the entire file into an application-managed byte array, the program asks the operating system to map a byte range of the file into an address range. When the program accesses bytes in this region, the operating system coordinates with virtual memory and the paging mechanism to provide the corresponding content.

In Java, the traditional API is `FileChannel.map()`, which returns a `MappedByteBuffer`. `MappedByteBuffer` is still a `ByteBuffer`, so it supports `get()`, `put()`, `slice()`, and positional read/write operations. This mechanism is useful when working with large files, random access, indexes, or record structures with stable offsets. However, memory mapping does not automatically create transactions, does not automatically protect data from concurrent writers, and does not guarantee that every change is durable as soon as `put()` returns.

This lesson belongs to the `DATA_PERSISTENCE_FILE_PERSISTENCE` module: designing durable file-based data storage in Java via `Path`, `Files`, record formats, and directory organization. Memory mapping must be understood alongside page faults, address space limits, mapping lifecycle, concurrent synchronization, `force`, checksums, WAL, recovery, and testing on the deployment filesystem.

After this lesson, learners can:

- Describe how a file region is mapped into a process's virtual address space.
- Explain the roles of the page table, page faults, and page cache at a conceptual level.
- Use `FileChannel.map()` and `MappedByteBuffer` to read or update a file region.
- Distinguish between `READ_ONLY`, `READ_WRITE`, and `PRIVATE` mappings.
- Calculate offsets, region sizes, and safe record boundaries.
- Understand that `load()`, `isLoaded()`, and `force()` do not serve the same purpose.
- Coordinate mapping with locks, versions, checksums, and durable write protocols.
- Identify size limits, memory pressure, and unmap lifecycle behavior.
- Evaluate when memory mapping is more suitable than standard read/write.
- Test crashes, concurrent writers, and differences across operating systems.

## 1. Virtual Address Space of a Process

Each process has its own virtual address space. The addresses a program uses are not necessarily physical RAM addresses. The operating system and hardware manage mapping virtual addresses to physical memory pages or other data sources.

When a file is memory-mapped, the operating system establishes a virtual address region associated with a byte range of the file. The application operates on that address region as if operating on memory. When the corresponding page is not yet in RAM, an access can trigger a page fault; the operating system handles the fault, fetches the data from storage or the page cache, updates the mapping, and resumes execution.

This does not mean the entire file is loaded into RAM immediately when `map()` is called. Mapping primarily establishes the relationship between the address region and the file. Pages are typically brought into memory on demand according to access patterns and operating system policies.

## 2. Conceptual Model from File to Bytes in Java

Conceptual flow:

    File on filesystem
          |
          v
    FileChannel.map(mode, position, size)
          |
          v
    Process virtual address region
          |
          v
    MappedByteBuffer.get()/put() access
          |
          v
    Page fault if page is not yet resident
          |
          v
    OS provides page from file/page cache

When writing through a `READ_WRITE` mapping, pages can become dirty pages. The operating system may write them back to storage according to its writeback policy. The application can request synchronization with `force()`, but must accurately understand the API's scope and limitations.

This is a conceptual model. Details of the page cache, I/O scheduler, page size, readahead, and writeback depend on the operating system, filesystem, device, and provider. Do not design an application based on the assumption that all systems have the same page size or flush pages to disk at the same time.

## 3. How Memory Mapping Differs from Reading the Entire File into `byte[]`

With the standard reading approach:

    byte[] bytes = Files.readAllBytes(path);

The application requests creating a byte array on the Java heap containing the file contents. If the file is large, this array can cause heap pressure, data copying, and significant allocation time.

With memory mapping:

    MappedByteBuffer mapped = channel.map(
        FileChannel.MapMode.READ_ONLY,
        position,
        size
    );

The application receives a buffer attached to the mapped file region. The contents are not necessarily copied in full into a `byte[]` on the Java heap. Page access is coordinated through the operating system's virtual memory mechanism.

Memory mapping still consumes resources: virtual address space, page tables, page cache, resident memory when pages are accessed, and mapping management resources. Therefore, it is neither a free nor an unlimited way to read.

## 4. Role of Pages and Page Faults

The operating system manages memory in units of pages. Page size depends on system architecture and configuration; a hard-coded page size should not be assumed in the data format.

When a program accesses an unloaded region for the first time, the CPU may raise a page fault. The operating system identifies which mapping the page belongs to, fetches the required content from the page cache or storage, updates the page table, and continues.

Some page faults are handled quickly because the data is already in RAM; others require I/O and incur higher latency. Consequently:

- Sequential access can take advantage of readahead.
- Random access can cause many scattered faults.
- Repeated access can be faster if pages remain in the cache.
- A working set larger than RAM can cause eviction and repeated page faults.

Do not infer performance solely from file size. Access patterns, locality, cache state, process count, and storage conditions have a major impact.

## 5. Mapping a Region, Not Necessarily the Whole File

`FileChannel.map()` takes three main arguments:

    map(mode, position, size)

- `mode`: mapping mode.
- `position`: starting byte offset in the file.
- `size`: number of bytes to map.

The requested region is the byte range starting at `position` with length `size`. You can map part of a file to work with a segment or a data window.

For example, a file contains fixed 128-byte records. The 1000th record starts at:

    offset = 1000 * 128

If using 64-bit integers, compute with `Math.multiplyExact` to detect overflow. Always verify that `offset` is non-negative and the range `offset + size` lies within the verified file size.

## 6. MapMode: `READ_ONLY`, `READ_WRITE`, and `PRIVATE`

Java provides three common mapping modes:

| MapMode | Read | Write via buffer | Effect on file |
| --- | --- | --- | --- |
| READ_ONLY | Yes | No; writing throws `ReadOnlyBufferException` | Does not write to file |
| READ_WRITE | Yes | Yes | Changes are written to the file according to mapping and OS semantics |
| PRIVATE | Yes | Yes, copy-on-write | Mapping-private changes are not written back to the file |

### 6.1. `READ_ONLY`

Use when the application only looks up data and must not modify the file through the mapping:

    MappedByteBuffer data = channel.map(
        FileChannel.MapMode.READ_ONLY,
        0,
        fileSize
    );

The buffer is in read-only mode. `put()` methods will throw `ReadOnlyBufferException`.

### 6.2. `READ_WRITE`

Use when the application needs to update a file region via the mapping:

    MappedByteBuffer data = channel.map(
        FileChannel.MapMode.READ_WRITE,
        0,
        fileSize
    );

Changes made via `put()` affect the file contents according to mapping semantics. This does not mean every `put()` call is immediately durable on the device. Use `force()` according to the durability protocol when synchronization must be requested.

### 6.3. `PRIVATE`

`PRIVATE` is a copy-on-write mapping. Writing to the buffer creates changes private to the mapping/process; those changes are not written back to the underlying file. Use it when you need to modify data in a temporary workspace without altering the file.

Do not use `PRIVATE` if the goal is to persist changes to the file. Also do not treat `PRIVATE` data as a durable snapshot; it is only the in-memory state of the mapping.

## 7. Requirements for Opening `FileChannel`

The mapping mode must be compatible with the channel's open permissions:

- `READ_ONLY` requires a channel opened with read permission.
- `READ_WRITE` requires a channel opened with read and write permissions.
- `PRIVATE` requires read permission; changes are copy-on-write and are not written back to the file.

Example of opening a read-only channel:

    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.READ)) {
        long size = channel.size();
        MappedByteBuffer mapped = channel.map(
            FileChannel.MapMode.READ_ONLY,
            0,
            size
        );
        inspect(mapped);
    }

The channel can be closed after the mapping has been created; the mapping can continue to exist and be accessed for the lifetime of the buffer. This has important consequences for releasing mappings and deleting/renaming files, which will be covered in the lifecycle section.

## 8. Java Example: Reading a Header and Record from a Mapping

Suppose a file has a 16-byte header followed by fixed 32-byte records. This example only illustrates offset access; a real format still needs to verify magic, version, checksum, and size before use.

    static int readRecordType(
            MappedByteBuffer mapped,
            int recordIndex) {

        final int HEADER_SIZE = 16;
        final int RECORD_SIZE = 32;
        final int TYPE_OFFSET = 0;

        int recordOffset = Math.addExact(
            HEADER_SIZE,
            Math.multiplyExact(recordIndex, RECORD_SIZE)
        );
        if (recordIndex < 0 ||
                recordOffset < 0 ||
                recordOffset > mapped.limit() - RECORD_SIZE) {
            throw new IndexOutOfBoundsException("Record lies outside mapping");
        }
        int typePosition = Math.addExact(recordOffset, TYPE_OFFSET);

        return Byte.toUnsignedInt(mapped.get(typePosition));
    }

Because `MappedByteBuffer` has `int` capacity and indexing, the example uses `int` for offsets within the buffer. For files larger than the buffer limit, split the file into multiple mapping windows or use the `MemorySegment` API appropriate for the JDK.

## 9. Byte Order and Record Interpretation

`ByteBuffer` defaults to `BIG_ENDIAN`. The file format must specify the byte order explicitly, and the code must set it explicitly:

    mapped.order(ByteOrder.BIG_ENDIAN);

Example reading a 64-bit field:

    long sequence = mapped.getLong(offset);

If the writer uses little-endian while the reader leaves the default big-endian, the value can be wrong without throwing an exception.

Do not rely on the native byte order of the host machine. A file format is a contract across versions and platforms, so byte order must be stored or fixed in the specification.

## 10. Mapping Windows for Large Files

`MappedByteBuffer` has `int` indices and capacity. The traditional `map` API limits the mapped region size to the buffer limit, so a single `MappedByteBuffer` cannot serve as a view over an arbitrarily large file exceeding 2 GiB.

One approach is windowed mapping:

    long windowStart = 0;
    long windowSize = 1024L * 1024 * 1024;

    MappedByteBuffer window = channel.map(
        FileChannel.MapMode.READ_ONLY,
        windowStart,
        windowSize
    );

When the next region is needed, create a new mapping with the corresponding `position`. Records that straddle the boundary between two windows must be handled: either align window boundaries to record boundaries, or copy the partial record through a small intermediate buffer to parse.

Do not add offsets using `int` when computing file-wide positions. Use `long` for file offsets and convert to `int` only after confirming the offset lies within the current window.

## 11. Calculating Size and Validating the Map Range

Before mapping:

1. Verify `position` is non-negative.
2. Verify `size` is non-negative and within API/provider limits.
3. Obtain the file size through the channel.
4. Compute `end = position + size` using `Math.addExact`.
5. Verify `end` does not exceed the file size per format.
6. Verify the header format and record boundaries.

Example:

    long end;
    try {
        end = Math.addExact(position, size);
    } catch (ArithmeticException e) {
        throw new IOException("Mapping range overflow", e);
    }

    if (position < 0 || size < 0 || end > channel.size()) {
        throw new IOException("Mapping range exceeds file size");
    }

Do not rely on behavior when mapping a region past EOF. Behavior for regions outside the file should not be used as a portable way to extend a file. If extension is needed, perform an explicit write/extend operation through the channel, `force` according to the protocol, and only then map the existing region.

## 12. Mapping Does Not Mean Loading the Entire File

Calling `map()` does not mean every byte in the region has been read from storage. Depending on the provider and operating system, `map` may primarily establish the mapping and return the buffer; pages are brought into RAM as needed.

Therefore:

- Timing `map()` does not fully measure the cost of reading data.
- The first access may incur page faults.
- A benchmark must distinguish between cold-cache and warm-cache runs.
- `load()` can request bringing pages into memory, but it is not a guarantee that all data will remain resident.
- `isLoaded()` is only a hint about residency status at the time of inspection.

Do not use `isLoaded()` as a business correctness condition or to prove that data is durable.

## 13. Differences Between `load()`, `isLoaded()`, and `force()`

| API | Purpose | Does not mean |
| --- | --- | --- |
| load() | Requests loading mapping pages into memory | Committing data to storage |
| isLoaded() | Hints whether pages are currently resident | Guaranteeing pages will stay resident |
| force() | Requests writing mapping changes to storage | Atomic transaction or fsync of all directory metadata |

`load()` and `isLoaded()` relate primarily to residency/performance. `force()` relates to synchronizing changes. The three operations cannot substitute for one another.

## 14. Writing Through a Mapping and Dirty Pages

With `READ_WRITE`, the operation:

    mapped.putLong(offset, sequence);

can make the page containing `offset` dirty. The operating system may write dirty pages to storage according to its writeback policy. The actual write time does not necessarily coincide with when `put()` returns.

The application must determine:

- When is an update considered committed?
- When must `force()` be called?
- What checksum or commit marker is needed?
- How do other writers/readers access data during an update?
- How will recovery work if a crash occurs between multiple `put()` calls?

A multi-field record can suffer a process crash after only part of its bytes have been updated. Memory mapping does not automatically turn multiple `put()` calls into an atomic operation.

## 15. `force()` and Durability

`MappedByteBuffer.force()` requests writing changes made to the mapping out to storage according to the provider's semantics. This is an operation to consider when updating a file via `READ_WRITE`.

Example:

    mapped.putInt(statusOffset, newStatus);
    mapped.putLong(updatedAtOffset, timestamp);
    mapped.force();

`force()` does not guarantee:

- That multiple fields are updated as an atomic transaction.
- That another file in the same transaction has been forced.
- That the directory entry of a new file is durable.
- That remote storage has the same durability semantics as a local disk.
- That the application can omit WAL, checksums, or a recovery protocol.

If crash consistency is required, design write ordering, a commit marker, or a WAL. Publish a record only after the necessary data has been forced according to the protocol. For power-loss durability requirements, verify semantics on the actual operating system, filesystem, and hardware device.

## 16. Memory Mapping Is Not a Transaction

Suppose a record consists of:

    status
    amount
    checksum

The writer updates `amount` first, `status` next, and `checksum` last. If the process crashes between `put()` calls, a reader may see a record with the new `amount` but old `status` or a mismatched `checksum`.

A safer design can use:

- A WAL recording intent and new data first.
- A version/sequence or commit marker to identify a complete record.
- A checksum to detect partial writes or corruption.
- Double-buffering or immutable generations.
- Reader/writer locking under a shared protocol.

Memory mapping is a way to access bytes; transaction semantics must be provided by the format and application protocol.

## 17. Synchronization Across Threads Within the Same JVM

`MappedByteBuffer` does not automatically provide thread-safe transactions across multiple fields. If multiple threads read/write the same record, you must use in-JVM synchronization such as `synchronized`, `ReentrantReadWriteLock`, or a well-designed atomic protocol.

Example:

    private final ReentrantReadWriteLock lock =
        new ReentrantReadWriteLock();

    void updateRecord(MappedByteBuffer mapped, int offset, long value) {
        lock.writeLock().lock();
        try {
            mapped.putLong(offset, value);
            mapped.putLong(offset + 8, checksumFor(value));
            mapped.force();
        } finally {
            lock.writeLock().unlock();
        }
    }

This lock only coordinates threads using the same lock object inside the JVM. It does not automatically prevent another process or native program from modifying the same file.

## 18. Synchronization Across Multiple Processes

If multiple JVMs map the same file, an inter-process protocol is needed:

- The same stable lock file or an agreed-upon locking mechanism.
- The same byte range and lock acquisition order.
- Writers acquiring an exclusive lock before updating a record.
- Readers using a shared lock if supported by the protocol and provider, or reading via immutable generations.
- Version/sequence and checksum to detect inconsistent states.

`FileLock` does not automatically lock all memory accesses across all processes the way a Java mutex does. Behavior with respect to mapped I/O and non-protocol-compliant programs depends on the operating system/filesystem. Do not assume an advisory lock can stop an arbitrary writer from modifying the file.

## 19. Resizing the File While Mapped

Do not truncate or resize a file while a mapping is still in use. If a mapped region references part of the file that was cut off, access behavior can vary across operating systems and providers; on some platforms it can trigger a memory access fault instead of a normal Java `IOException`.

Safety rules:

- Determine the required mapping region size in advance.
- Keep the file stable throughout the mapping's lifetime.
- Do not truncate the file to reuse a currently mapped region.
- If resizing is required, create a new generation/file and switch the pointer.
- Ensure old readers finish before cleaning up old files.

Do not use a mapping to observe a file that is continuously replaced or truncated without a clear protocol.

## 20. Mapping and Changes from Other Processes

When one process maps a file, another process can modify the file via a channel or another mapping. Java provides no portable guarantee that all content/size changes from another process will be uniformly visible in the current mapping.

Therefore:

- Do not rely on assumed cache coherence across all mappings.
- Use locks/versions/commit markers to coordinate.
- Prefer immutable generations if readers need a stable snapshot.
- Upon detecting a version change, readers can close the current read pass and open the new generation per protocol.

A mapping can continue referencing the opened file object even when the path is renamed or replaced. Deletion/renaming behavior for a mapped file varies by operating system and sharing mode.

## 21. Mapping Lifecycle and Closing `FileChannel`

Closing a `FileChannel` does not mean the mapping is immediately unmapped. The `MappedByteBuffer` and mapped region can remain alive after the channel closes; the mapping is retained until the buffer and related references are no longer in use and are reclaimed by the runtime mechanism.

Consequences:

- The file may still be held open or difficult to delete/rename on some operating systems.
- Large mappings can hold address space resources longer than expected.
- Do not rely on `System.gc()` to release mappings on schedule.
- Do not use reflection/internal `Cleaner` APIs as a guaranteed portable solution.

With the traditional `MappedByteBuffer` API, Java does not provide a public, portable unmap method equivalent to `close()` for mappings. Designs should limit the number of simultaneously live mappings and have a clear lifecycle management strategy.

## 22. Scoped Mapping with `MemorySegment` on Newer JDKs

Since Java 22, the Foreign Function & Memory API has been standardized and `FileChannel` has a `map` overload accepting an `Arena` and returning a `MemorySegment`. The `Arena` manages the memory region's lifetime; when the arena closes, the segment can no longer be accessed.

Illustrative pattern:

    try (Arena arena = Arena.ofConfined()) {
        MemorySegment segment = channel.map(
            FileChannel.MapMode.READ_ONLY,
            0,
            size,
            arena
        );
        long value = segment.get(
            ValueLayout.JAVA_LONG_UNALIGNED,
            offset
        );
    }

This API requires JDK 22 or later and imports from `java.lang.foreign`. The read/write layout must match the file format's byte order and alignment. On older JDKs, use `FileChannel.map()` and `MappedByteBuffer`; do not mix the two lifecycle models.

## 23. Mapping and Memory Limits

Mapping a large file does not guarantee the application can access every byte without encountering resource errors. You may encounter:

- Insufficient contiguous virtual address space.
- OS limits on the number of mappings or VM regions.
- Native memory/address-space pressure.
- Heavy page faults due to an oversized working set.
- Slow storage or I/O errors when pages are faulted in.
- Fragmentation from creating many small mappings.

Heap limits do not fully describe mapping capacity. A process with free heap can still run out of address space or native resources. Monitor heap, native memory, RSS, page faults, and mapping count.

## 24. When Is Memory Mapping Appropriate?

Potentially suitable cases:

- Large indexes with a fixed-offset structure.
- Immutable data files queried by multiple readers.
- Random access to known record regions.
- Datasets larger than heap but with a small working set.
- Multiple processes needing access to the same file under a tested protocol.

Typically unsuitable cases:

- Small files read sequentially once.
- Data requiring multi-file transactions.
- Files that frequently change size.
- Variable-length records that shift continuously.
- Applications requiring immediate mapping release on older JDKs.
- Remote filesystems with unverified mapping or cache semantics.
- Workloads bottlenecked by random I/O or page faults rather than copying into the heap.

Do not choose memory mapping merely because a file is large. Benchmark on the actual access pattern and deployment environment.

## 25. Comparison with `FileChannel` Read/Write

| Criterion | Memory mapping | `FileChannel` read/write |
| --- | --- | --- |
| Access | `ByteBuffer` view of file region | Explicit read/write through buffers |
| Data loading | Typically via page faults and OS policy | Via explicit `read`/`write` calls |
| Random access | Can be convenient with offsets | Needs positioned `read` or scatter-gather |
| Memory | Address space, page cache, and native resources | Application-allocated buffers, heap/direct |
| Lifecycle | Non-deterministic unmap with traditional API | Channel has explicit `close` |
| Durable writes | `MappedByteBuffer.force()` | `FileChannel.force()` for channel writes |
| Transactions | Not provided automatically | Not provided automatically |
| Large size | Needs windows or newer API | Can use `long` offsets and small buffers |

`FileChannel` read/write generally offers easier lifecycle and error-flow control. Memory mapping can reduce overhead for certain access patterns, but requires careful management of mappings, page faults, and synchronization.

## 26. Java Example: Opening a Bounded Read-Only Mapping

A basic helper:

    static MappedByteBuffer mapReadOnly(
            Path path,
            long position,
            long size) throws IOException {

        try (FileChannel channel = FileChannel.open(
                path,
                StandardOpenOption.READ)) {
            long fileSize = channel.size();
            long end;
            try {
                end = Math.addExact(position, size);
            } catch (ArithmeticException e) {
                throw new IOException("Mapping range overflow", e);
            }
            if (position < 0 || size < 0 || end > fileSize) {
                throw new IOException("Invalid mapping range");
            }
            if (size > Integer.MAX_VALUE) {
                throw new IOException(
                    "Mapped region exceeds MappedByteBuffer limit"
                );
            }
            return channel.map(
                FileChannel.MapMode.READ_ONLY,
                position,
                size
            );
        }
    }

The helper returns the buffer after closing the channel. The mapping remains usable, but the caller must hold the reference and manage buffer lifetime. For production code, consider returning an owner object holding both the channel and the mapping to make resource management clearer; closing the channel still does not constitute deterministic unmapping.

## 27. Java Example: `READ_WRITE` Mapping and `force`

Example updating an existing region:

    try (FileChannel channel = FileChannel.open(
            path,
            StandardOpenOption.READ,
            StandardOpenOption.WRITE)) {

        long position = recordOffset;
        long size = RECORD_SIZE;
        long end = Math.addExact(position, size);

        if (position < 0 || end > channel.size()) {
            throw new IOException("Record is outside the file");
        }

        MappedByteBuffer mapped = channel.map(
            FileChannel.MapMode.READ_WRITE,
            position,
            size
        );
        mapped.order(ByteOrder.BIG_ENDIAN);

        mapped.putLong(0, newSequence);
        mapped.putInt(8, newStatus);
        mapped.putInt(12, checksum(newSequence, newStatus));
        mapped.force();
    }

This example only illustrates byte operations. In a real system, you need writer locking, validation of the old record, a commit protocol, and recovery if the process dies between `put()` calls. Do not treat a trailing checksum as a transaction marker if the writer can be stopped mid-write.

## 28. Testing Memory Mapping

A test suite should include:

| Category | Scenario | What to verify |
| --- | --- | --- |
| Range | Negative `position`, negative `size`, overflow | Rejected before mapping |
| EOF | Range exceeds file | Rejected per format |
| Mode | `put` on `READ_ONLY` | `ReadOnlyBufferException` |
| PRIVATE | Write then reopen file | Changes are not written to the original file |
| READ_WRITE | Write, `force`, reopen | Contents match the durability contract |
| Window | Record straddling boundary | No misread or missing bytes |
| Concurrency | Two threads on same record | Lock/version protocol preserves invariants |
| Multi-process | Two JVMs on same file | Lock protocol enforced on target filesystem |
| Truncate | File truncated while mapping in use | System blocks operation or test defines failure mode |
| Lifecycle | Close channel, retain mapping | Mapping behavior is properly understood |
| Resource | Many mappings or large mappings | Does not exceed address space/native limits |
| Crash | Kill process between `put()` calls | Recovery detects partial records |

Run tests on actual filesystems. Do not take results from a local Linux machine and assume identical behavior on Windows, NFS, or SMB.

## 29. Benchmarking Properly

Comparing memory mapping with read/write requires controlling:

- File size and working set.
- Sequential vs. random access.
- Record size and access count.
- Cold cache vs. warm cache.
- Number of threads/processes.
- Number of mappings and windowing scheme.
- Separate map time, access time, and force time.
- RAM, RSS, page faults, I/O throughput, and CPU.

Do not measure only a `get()` loop after the file is already in the page cache. Also do not measure only `map()` time while ignoring the page faults that happen on access. Benchmarks must reflect the production workload and be run multiple times under identical conditions.

## 30. Common Design Mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Thinking `map()` loads the whole file | Misjudges memory and latency | Understand mapping and page faults |
| Thinking `put()` is durable | Lost updates on crash | Use `force` and a commit protocol |
| Using `PRIVATE` to persist to file | Changes are not written back | Use `READ_WRITE` when appropriate |
| Mapping past EOF | Provider-dependent behavior | Validate range before mapping |
| Truncating while mapping is in use | Access faults or undefined data | Use a new generation/file |
| Relying on GC to unmap on time | Holds resources or blocks file deletion | Limit mappings; use scoped APIs when available |
| Not locking writers | Races and torn records | Locks/versions/immutable generations |
| Using `int` for full file offsets | Overflow or 2 GiB limit | Use `long` and mapping windows |
| Treating `force` as a transaction | Multiple fields/files can still be partial | WAL, checksums, and recovery |
| Benchmarking only with warm cache | Misleading performance conclusions | Measure cold/warm and page faults |

## 31. Checklist Before Using Memory Mapping

- [ ] Workload genuinely needs file region access via address space.
- [ ] Compared against `FileChannel` read/write using realistic benchmarks.
- [ ] Format specifies byte order, offsets, record size, and checksums.
- [ ] Range is checked using `long` and overflow-safe arithmetic.
- [ ] Mapping mode matches read/write intent.
- [ ] Never map a region beyond the verified file size.
- [ ] File is not truncated/resized while mappings are in use.
- [ ] Readers/writers have synchronization protocols within the JVM and across processes.
- [ ] WAL/commit markers/checksums exist if crash consistency is required.
- [ ] `force()` is used appropriately and the durability contract is tested.
- [ ] A strategy exists to manage mapping lifetimes and counts.
- [ ] Mapping windows handle records crossing boundaries.
- [ ] Address space, native memory, RSS, and page faults are monitored.
- [ ] Tested on the actual deployment OS, JDK, and filesystem.

Memory mapping brings a file region into the virtual address space so a program can access bytes through virtual memory mechanisms. By understanding page faults, mapping modes, dirty pages, `force`, and buffer lifetimes, developers can apply this technique to large or random data access. Durability and consistency must still be built with formats, locks, checksums, WAL, commit protocols, and recovery suited to the actual filesystem.