# Evaluating When Memory Mapping Is Better Suited Than Channel Read/Write

Java NIO offers two common ways to access data in files: reading/writing through `FileChannel` with buffers, and mapping a file region into the process address space using memory mapping. Both use the operating system to access the storage device, yet how they deliver data to the application and how lifetimes are managed differ.

Memory mapping can be appropriate when an application needs repeated random access to a large file, records have stable offsets, and data changes infrequently. Code can then read directly from the mapped region without invoking `read()` for every lookup. However, mapping does not mean the entire file sits in RAM, does not eliminate page faults or I/O costs, and does not automatically provide transactions, locking, or durability.

Reading and writing via `FileChannel` is typically better suited for sequential streams, append journals, small files, frequently resized data, or when an application needs explicit control over read/write positions and buffer lifetimes. This article lays out selection criteria based on workload, `MappedByteBuffer` limits, coordination with `FileChannel`, and consistency and data-safety requirements in durable file-backed Java applications.

## 1. How Does Memory Mapping Work?

When calling `FileChannel.map(...)`, the application asks the operating system to map a byte range of the file into the process's virtual address space. Once mapped, the application accesses bytes via operations on `MappedByteBuffer`, similar to operations on `ByteBuffer`.

The operating system manages bringing data pages from the file into physical memory. When code touches a non-resident page, a page fault can occur; the operating system loads the page from the page cache or storage device and resumes execution. Subsequent accesses to pages still in memory can be faster because no separate file-read syscall is needed per record.

This does not mean mapping is always faster. If a workload scans the whole file exactly once, page faults, cache misses, and memory accesses can yield performance equal to or worse than sequential reading with a large buffer. If a workload scatters random accesses across a file larger than RAM, page faults and memory pressure can dominate execution time.

### 1.1. Access Model

~~~text
Java application
    |
    | getInt(), getLong(), slice(), position()
    v
MappedByteBuffer / MemorySegment
    |
    | process virtual address
    v
Virtual memory + page table
    |
    | page fault when page is not resident
    v
OS page cache / filesystem
    |
    v
Storage device
~~~

With `FileChannel.read(buffer)`, the application asks the channel to transfer bytes into a buffer. With memory mapping, the application accesses an address range bound to the file mapping; the operating system may still have to read pages from storage. The primary difference is how the application views the data region and manages accesses, not that one uses disk while the other does not.

### 1.2. Mapping Does Not Mean Loading the Entire File into Heap

`MappedByteBuffer` does not create a `byte[]` holding the entire file on the Java heap. It represents a mapped memory region. Pages may be loaded only when accessed, can be reclaimed from RAM by the OS when needed, and reloaded on subsequent accesses.

Therefore:

- A large file size does not mean the full data consumes the same amount of heap.
- Virtual address space and mapping resources remain bounded by the JVM, OS, and process architecture.
- Accessing a non-resident page can trigger page faults and I/O.
- Many large mappings can exert pressure on address space, page tables, and kernel resources.

Do not treat memory mapping as a way to ignore memory limits.

## 2. When Is Memory Mapping Suitable?

Memory mapping is generally worth considering when all of the following conditions appear together:

- Data has a stable size throughout the mapping's lifetime.
- Records have deterministic offsets, such as fixed-width records or clearly structured index pages.
- The application performs many random lookups on the same file.
- Data is mostly read-only or published via immutable generations.
- When mappings are opened, held, and released can be managed.
- Benchmarks show the workload benefits from mapping over `FileChannel` with well-tuned buffers.

Practical examples:

1. Indexes mapping keys to offsets in an immutable segment.
2. Fixed-width metadata tables read repeatedly after loading.
3. Large snapshots with stable page layouts queried concurrently by multiple readers.
4. Dictionary or lookup-table files read-only within a generation.
5. Data files built/validated once and replaced only via new generations.

### 2.1. Repeated Random Lookups on the Same Data Region

Suppose an index has millions of fixed-width entries. Each request looks up an ID, calculates an offset from a slot, or reads an offset stored in another index. If the same file regions are accessed repeatedly, mapping lets code read fields directly at the needed positions.

With `FileChannel`, each lookup must prepare a buffer and execute a positioned read. Overhead can be reduced by reusing buffers, batching reads, or caching pages in the application. Thus, compare mapping against an optimized channel implementation, not against a loop allocating a new `ByteBuffer` for every single record.

### 2.2. Read-Only Data and Immutable Generations

Read-only mappings over files never mutated in place are among the easiest cases to manage. Writers build a new generation, verify the snapshot/index, and publish a manifest/pointer. Readers pin the generation and map files belonging to that generation. Only once readers finish are old generations cleaned up.

This model avoids one process reading a mapping while another truncates or rewrites the same file. It also clarifies the exact data source a mapping represents.

### 2.3. Access Patterns with Locality

If lookups frequently hit nearby records or repeat across the same set of pages, the page cache can leverage locality. Conversely, completely uniform random access over a very large file can cause many scattered page faults. Measure the actual offset distribution, not just record counts.

## 3. When Is `FileChannel` Read/Write More Suitable?

`FileChannel` is usually the clearer choice when:

- Reading sequentially from start to end.
- Appending to a journal or log.
- Files frequently grow, truncate, or get replaced.
- Each operation reads only a small number of bytes at a time.
- Positioned I/O and exact buffer control are required.
- Avoiding lifetime management of mapped regions is desired.
- Code needs straightforward handling of EOF, partial reads/writes, and retries.
- Workloads involve small or medium-sized data where mapping yields no measurable gain.

Examples:

- Reading transactions one by one in an append-only log.
- Writing records in batches and forcing at commit boundaries.
- Sequentially copying or transforming files.
- Reading a header and deciding only a few blocks are needed.
- Writing temporary metadata before atomic replacement.

### 3.1. Sequential Scans

For sequential scans, a large buffer or direct buffer can read many records in one call. Code actively controls batch sizes, handles record boundaries, and applies backpressure. When records need processing one by one and buffers discarded, `FileChannel` offers a clear lifecycle and integrates cleanly with stream parsers.

Memory mapping can still perform well on sequential scans, yet is not inherently better. If a file exceeds RAM, scanning can evict other pages from the page cache. For one-pass reads, mapping and page-fault costs may not be offset by direct-access benefits.

### 3.2. Appends and Growing Files

Append-only journals are usually written by a writer with a locking/commit protocol. `FileChannel` supports appending or positioned writes more straightforwardly. Mapping a growing journal requires managing mapped regions, committed-tail boundaries, and how mappings expand.

An existing mapping does not automatically expand to cover bytes appended later. To access new portions, the application usually must map another region or remap under a defined strategy. Remapping while readers still hold old buffers complicates lifecycles.

### 3.3. Data Requiring Transactional Writes

Read-write mappings do not make multi-field or multi-record writes an atomic transaction. When write-ahead journals, commit records, atomic generation publishing, or recovery are needed, `FileChannel` usually makes write/`force` ordering easier to reason about.

Mapping can still be used in specialized write designs, provided locking, versioning, commit markers, checksums, ordering, and recovery are built explicitly. Never pick mapping merely to avoid calling `write()`.

## 4. Comparing Memory Mapping and `FileChannel`

| Criterion | Memory mapping | `FileChannel` with buffers |
|---|---|---|
| Repeated random access | Can be advantageous when files and offsets are stable. | Needs positioned reads or proper caching/batching. |
| Sequential reads | Can work well, but depends on page faults and cache. | Easy to optimize with large buffers and batch reads. |
| Appending | Old mappings do not auto-expand. | Better suited for appending and managing committed tails. |
| File resize/truncate | Sensitive; old mappings may become unsafe. | Easy to bound reads/writes to new sizes. |
| Lifetime | `MappedByteBuffer` has no direct portable unmap API. | Closing channel frees channel resources under clear rules. |
| Buffer copying | Direct access to mapped region, reducing copies into app-managed buffers. | Data is read into application-provided buffers. |
| Page faults | Can occur when touching non-resident pages. | I/O occurs through `read`/`write` calls. |
| Durability | Has `force()` on mapping, yet provides no transaction atomicity. | Has `force()` on channel and clearer write ordering. |
| Concurrency | Needs separate lock/version protocols. | Also needs lock/version protocols; positioned I/O organizes cleanly by region. |
| Very large files | `MappedByteBuffer` has `int` size limit; requires windows or newer APIs. | Can read large files with `long` offsets and small buffers. |
| Operational complexity | Higher due to mapping lifetimes, resizing, and cleanup. | Usually more predictable. |

Neither option always wins. Decisions must rest on access patterns, file retention duration, data size, concurrency level, and durability requirements.

## 5. Example: Reading Fixed-Width Records with `MappedByteBuffer`

Suppose an index file has fixed-width records:

~~~text
record:
  int    keyId
  long   dataOffset
  int    dataLength

record size = 16 bytes
byte order  = BIG_ENDIAN
~~~

If the file is immutable and serves many random lookups, it can be mapped read-only:

~~~java
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

final class IndexEntry {
    final int keyId;
    final long dataOffset;
    final int dataLength;

    IndexEntry(int keyId, long dataOffset, int dataLength) {
        this.keyId = keyId;
        this.dataOffset = dataOffset;
        this.dataLength = dataLength;
    }
}

final class MappedIndex implements AutoCloseable {
    private static final int RECORD_BYTES = 16;
    private final FileChannel channel;
    private final MappedByteBuffer mapped;
    private final int entryCount;

    MappedIndex(Path path) throws IOException {
        this.channel = FileChannel.open(path, StandardOpenOption.READ);
        try {
            long size = channel.size();
            if (size == 0) {
                this.mapped = null;
                this.entryCount = 0;
                return;
            }
            if (size > Integer.MAX_VALUE) {
                throw new IOException(
                        "Use windowed mapping or MemorySegment for large index");
            }
            if (size % RECORD_BYTES != 0) {
                throw new IOException("Index length is not record aligned");
            }
            this.mapped = channel.map(
                    FileChannel.MapMode.READ_ONLY, 0, size);
            this.mapped.order(ByteOrder.BIG_ENDIAN);
            this.entryCount = Math.toIntExact(size / RECORD_BYTES);
        } catch (IOException | RuntimeException failure) {
            try {
                channel.close();
            } catch (IOException closeFailure) {
                failure.addSuppressed(closeFailure);
            }
            throw failure;
        }
    }

    IndexEntry get(int slot) {
        if (slot < 0 || slot >= entryCount) {
            throw new IndexOutOfBoundsException("Invalid index slot");
        }
        int offset = Math.multiplyExact(slot, RECORD_BYTES);
        ByteBuffer view = mapped.duplicate().order(ByteOrder.BIG_ENDIAN);
        view.position(offset);
        int keyId = view.getInt();
        long dataOffset = view.getLong();
        int dataLength = view.getInt();
        return new IndexEntry(keyId, dataOffset, dataLength);
    }

    int size() {
        return entryCount;
    }

    @Override
    public void close() throws IOException {
        // Close channel; MappedByteBuffer is not explicitly unmapped
        // via a portable API in traditional JDKs.
        channel.close();
    }
}
~~~

This example assumes the file is already validated and is not truncated or modified while `MappedIndex` is in use. `MappedByteBuffer` has `int` capacity, so the example rejects files larger than `Integer.MAX_VALUE`. Empty files are handled separately because there is no need to create a zero-length mapping.

### 5.1. Why Use `duplicate` for Each Lookup?

`ByteBuffer` maintains `position`, `limit`, and `mark`. If multiple threads share a buffer and mutate `position`, operations can race even when the underlying bytes are read-only. Creating a `duplicate()` per lookup gives each caller an independent cursor while sharing the same underlying data.

`duplicate()` does not copy the entire payload; it creates a new buffer view over the same contents. Reads through a view do not alter mapped contents. If the mapping is read-write, byte changes remain shared across views; thus `duplicate` is not an isolation mechanism.

### 5.2. Validating Offsets Before Reading

The example above checks that the slot lies within entry count and fixed record width. For indexes storing offsets into another data file, before accessing verify:

- Offset is non-negative.
- Length is within record limits.
- `offset + length` does not overflow.
- End offset does not exceed the pinned file size.
- The data file belongs to the same source generation the index references.
- Checksum/record framing of the target record is valid.

Never trust an offset merely because it came from a successfully parsed index.

## 6. Reading the Same Record via `FileChannel`

With `FileChannel`, positioned reads fetch the exact byte range without altering the channel's shared position:

~~~java
import java.io.EOFException;
import java.io.IOException;
import java.nio.ByteBuffer;
import java.nio.ByteOrder;
import java.nio.channels.FileChannel;

static IndexEntry readEntry(FileChannel channel, long slot)
        throws IOException {
    final int RECORD_BYTES = 16;
    long offset = Math.multiplyExact(slot, (long) RECORD_BYTES);
    long end = Math.addExact(offset, RECORD_BYTES);
    if (slot < 0 || end > channel.size()) {
        throw new IOException("Index slot is outside file");
    }

    ByteBuffer buffer = ByteBuffer.allocate(RECORD_BYTES)
            .order(ByteOrder.BIG_ENDIAN);
    long position = offset;
    while (buffer.hasRemaining()) {
        int count = channel.read(buffer, position);
        if (count < 0) {
            throw new EOFException("Truncated index entry");
        }
        if (count == 0) {
            throw new IOException("File read made no progress");
        }
        position += count;
    }
    buffer.flip();

    return new IndexEntry(
            buffer.getInt(),
            buffer.getLong(),
            buffer.getInt());
}
~~~

This code allocates a new buffer for readability. In production, reuse buffers per thread or read a batch of consecutive entries to reduce allocations and I/O calls. Comparing memory mapping against a buffer-reusing/batched `FileChannel` baseline is much fairer.

If the file can change between `channel.size()` and `read()`, checking size alone does not create a snapshot. Use immutable generations or a locking protocol to pin the source view throughout the lookup.

## 7. What Important Limits Does `MappedByteBuffer` Have?

### 7.1. Size and Address Space Limits

`MappedByteBuffer` extends `ByteBuffer`, which has `int` capacity and indices. A single mapping cannot arbitrarily represent a region larger than this limit. Additionally, the process needs a sufficiently large virtual address region, and the OS can deny mappings due to resource limits.

For larger files, options include:

- Split the file into small windows and map each region.
- Map only the segments that need to be accessed.
- Use `FileChannel` positioned reads with `long` offsets.
- On JDKs supporting the Foreign Function & Memory API, consider mapping to a `MemorySegment` whose lifetime is bound to an `Arena`.

Windowing requires handling records crossing window boundaries. You can guarantee records never cross windows, map sufficient overlap, or read trailing parts via the channel. Never calculate offsets with `int` when file positions are `long`.

### 7.2. Mappings Do Not Automatically Keep Up with Appended Files

A current mapping represents the range requested at map time. If a writer appends more bytes afterward, the old buffer does not grow capacity automatically. Readers must map the new region or switch to a new generation per protocol.

For journals, distinguish:

- Physical file size.
- Last byte written.
- Last byte forced per durability policy.
- Last committed sequence.

Readers must never treat all bytes visible in a mapping as committed transactions. Commit boundaries must come from the journal protocol.

### 7.3. Truncating or Modifying Files While Mapped

Never truncate a file while mappings are actively accessed. Behavior when a mapped region shrinks depends on the OS; on some systems, accessing pages past EOF can cause severe process-level faults. Replacing files or overwriting mapped regions can also cause readers to see data changing outside the snapshot they expect.

A safe design is typically:

1. Create a new generation file.
2. Write and validate the new file.
3. Publish the manifest/pointer.
4. New readers map the new generation.
5. Keep the old generation until all readers have closed their mappings.
6. Clean up the old generation after a grace period/reference protocol.

### 7.4. Mappings Do Not Automatically Release Immediately Upon Closing `FileChannel`

With traditional APIs returning `MappedByteBuffer`, `FileChannel.close()` closes the channel without providing a guarantee of immediate memory unmapping. Mappings are typically freed when the buffer becomes unreachable and the JVM reclaims it; that timing is non-deterministic.

Consequences:

- Do not rely on channel `close()` to delete/replace files immediately across all platforms.
- On Windows, live mappings can cause file deletion or replacement operations to fail.
- Continuously creating mappings over long periods can retain many mappings and native resources.
- Never use reflection/`Unsafe` to invoke internal cleaners as a portable API.

If deterministic lifetimes are needed, consider the `MemorySegment` and `Arena` mapping API on supporting JDKs, or use `FileChannel` to simplify lifecycles.

## 8. Mapping with `MemorySegment` on Newer JDKs

The Foreign Function & Memory API was standardized in JDK 22. JDKs supporting this API provide a `FileChannel.map` overload taking an `Arena` and returning a `MemorySegment`. The mapped region is tied to the arena's lifetime; closing the arena frees the segment and mapping per the API contract.

Conceptual example on JDK 22 and above:

~~~java
import java.io.IOException;
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.nio.ByteOrder;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static long readFirstLong(Path path) throws IOException {
    try (FileChannel channel = FileChannel.open(
                path, StandardOpenOption.READ);
         Arena arena = Arena.ofConfined()) {
        long size = channel.size();
        if (size < Long.BYTES) {
            throw new IOException("File is too small");
        }

        MemorySegment segment = channel.map(
                FileChannel.MapMode.READ_ONLY,
                0,
                size,
                arena);
        return segment.get(
                ValueLayout.JAVA_LONG.withOrder(ByteOrder.BIG_ENDIAN), 0);
    }
}
~~~

This example uses `Arena.ofConfined()` because the segment is accessed only by the thread owning the arena. If sharing the segment across multiple threads is required, choose an arena with appropriate sharing and synchronize access; do not merely swap to a shared arena and ignore race conditions.

`MemorySegment` uses `long` offsets, allowing regions larger than `ByteBuffer`'s index limit, yet remains subject to limits of address space, the OS, providers, and native resources. Do not view the new API as unlimited mapping capability.

On JDKs below 22, this standardized `FileChannel.map(..., Arena)` overload does not exist. Use `MappedByteBuffer` within its limits, windowed mapping, or `FileChannel`.

## 9. Consistency and Concurrency When Multiple Threads/Processes Access a Mapping

Memory mapping does not automatically create locks or snapshot isolation. Multiple threads can read a read-only mapping concurrently, though if sharing a buffer with a mutable cursor, separate views or position synchronization are needed. With read-write mappings, multiple threads/processes can modify bytes concurrently; without a protocol, writes can overwrite one another or produce partial records.

### 9.1. Read-Only Mappings

Read-only mappings suit immutable generation files. All readers can use mappings without mutating bytes. Writers never modify that file in place; writers create a new generation and publish a pointer.

This is the easiest model to reason about for consistency:

- The manifest identifies the generation and checksum.
- Readers read the pointer once.
- Readers map the files of that generation.
- Readers hold mappings until the request/lifetime finishes.
- Cleanup waits for old readers to complete.

### 9.2. Read-Write Mappings

`MapMode.READ_WRITE` allows modifying bytes through the mapping, with edits written back to the file per OS/JDK semantics. However, it does not provide:

- Atomic updates across multiple fields.
- Multi-record transactions.
- Isolation across processes.
- Ordering between payload and commit markers.
- Recovery after partial writes.

If data must be updated, locks, versions, checksums, a commit protocol, and recovery are still required. For append-only journals, `FileChannel` is typically easier to control.

### 9.3. `PRIVATE` Mappings

`MapMode.PRIVATE` is copy-on-write: modifications via the mapping are not written back to the source file. It is useful when editing data in a process-private region, such as analysis or temporary transformations. Never use `PRIVATE` if changes are expected to persist durably.

### 9.4. `FileLock` Does Not Automatically Lock Buffer Operations

`FileLock` can coordinate processes if all processes follow the same protocol, yet holding a mapping does not automatically acquire locks. The application must hold locks while reading/modifying protected regions and define lock granularity/ranges. A stable lock file is usually easier to manage than locking the data file itself when files are replaced across generations.

Inside the same JVM, coordinate threads with `ReentrantLock` before acquiring `FileLock` to avoid overlapping lock regions throwing `OverlappingFileLockException`. All processes must follow the same lock ordering.

## 10. Durability and Integrity of Mapped Data

With read-write mappings, `MappedByteBuffer.force()` requests writing mapping edits back to storage. However, `force` does not turn multiple writes into a transaction and does not replace a commit protocol.

Principles:

- Write the complete payload before publishing the commit marker.
- Use checksums or record framing to detect partial/corrupt records.
- Synchronize per the durability contract before reporting transaction success.
- Test behavior on the actual deployment filesystem/OS.
- When publishing new generation files, manifests/pointers still need committing under their own protocol.

### 10.1. `force` Is Not an Atomic Commit

Suppose a record has `balance`, `version`, and a checksum. If the process writes the new balance and then crashes before writing the version/checksum, the mapping may leave an inconsistent record. Calling `force` after each field does not turn the three fields into one atomic unit.

To achieve atomicity, you can:

- Append a new record in an append-only region, `force`, and then write a commit marker.
- Use double-buffering/two slots with versions and checksums, then publish the active slot per protocol.
- Create a new immutable generation and switch the manifest pointer.

These strategies must be designed so recovery clearly identifies which version committed.

### 10.2. Checksums and Versions in Mapped Records

Records can include sequence/version, payload length, payload, and checksum. Readers verify the checksum before use. If data can be written concurrently, readers also need to verify commit state or read a stable version; checksums alone do not prevent a reader from observing a record mid-edit.

### 10.3. Backup and Restore

Never copy a file being mutated via a mapping and assume the copy is a consistent snapshot. Pin an immutable generation or acquire appropriate locks before backing up. Backup manifests must reference the exact files and checksums; after backing up, run verify/restore tests on the copy.

When restoring, close mappings using old generations per the lifecycle protocol, verify the manifest and all files, and only then publish the restored generation. Never overwrite a mapped file.

## 11. Windowed Mapping for Large Files

With `MappedByteBuffer`, a single mapping is limited by `int` capacity. Large files can be mapped in small windows:

~~~text
File: 0 -------------------------------------------------------- N

Window 0: [0 ---------------- W)
Window 1:             [W ---------------- 2W)
Window 2:                               [2W ----------- 3W)
~~~

A windowed reader needs to:

1. Use `long` file offsets.
2. Calculate window start using overflow-safe arithmetic.
3. Map regions with sizes not exceeding buffer limits.
4. Calculate local offsets inside the window.
5. Handle records crossing boundaries.
6. Never unmap/clean up a window while another thread holds views.

Position calculation example:

~~~java
static long windowStart(long fileOffset, long windowBytes) {
    if (fileOffset < 0 || windowBytes <= 0) {
        throw new IllegalArgumentException();
    }
    return (fileOffset / windowBytes) * windowBytes;
}

static int localOffset(long fileOffset, long start) {
    long local = fileOffset - start;
    return Math.toIntExact(local);
}
~~~

If a record can be longer than the remaining bytes in a window, the reader must map an additional overlapping region or read the tail via a channel. Determine maximum record size to select overlap. For files that change size, window caches must be keyed by file generation and never reused after truncate/replace.

### 11.1. Window Cache

A window cache can hold recent mappings to reduce map/unmap counts. Yet the cache must:

- Bound total window count and address space footprint.
- Evict only when no readers hold the window.
- Include generation/file identity and window offset in the key.
- Never reuse an old generation's mapping for a new file with the same name.
- Emit metrics on page faults, cache hits/misses, and open mapping counts.

Never build a cache merely by storing `MappedByteBuffer` in an unbounded map. Mappings have native lifetimes and are not freed immediately when references are deleted.

## 12. Factors Affecting Performance

Memory mapping can reduce copy overhead and application-level I/O calls, yet overall performance also depends on:

- Random vs. sequential access.
- Working set size relative to RAM.
- Page size and locality.
- Storage device and filesystem speed.
- Contention across processes.
- Mapping counts and address space footprint.
- Parsing/deserialization frequency after reading bytes.
- How buffers are reused in the `FileChannel` alternative.
- Warm cache vs. cold cache.

### 12.1. Page Faults

Page faults occur when a process accesses a page not mapped in its page table or not resident. Minor faults can be resolved from the page cache without reading storage; major faults typically require I/O. Measuring memory-mapping latency requires examining page-fault distributions, not just `getLong()` call durations.

### 12.2. `load()` and `isLoaded()`

`MappedByteBuffer.load()` requests loading pages into memory; it can help prepare a region about to be accessed. `isLoaded()` is only an estimate of residency status, not a guarantee pages will remain in RAM on the next access.

Never call `load()` on an entire large file by default. It can create RAM pressure and evict other working sets from cache. Never use `isLoaded()` to determine data correctness.

### 12.3. Locality and Access Order

If the workload has locality, sorting or batching lookups by offset can reduce page jumping. However, never alter result semantics merely to boost locality; preserve output order or map results back to original request IDs.

### 12.4. Application Cache vs. OS Page Cache

A channel implementation may cache blocks in heap/direct buffers. Memory mapping leverages the OS page cache. Avoid comparing a mapping solution on a warm page cache against a channel solution always reading cold cache, or vice versa. Benchmarks must control cache state or explicitly label runs as warm/cold workloads.

## 13. Fair Benchmarking Before Choosing

Never pick memory mapping based solely on a simple microbenchmark. Benchmark with datasets and access patterns close to production.

Compare at minimum:

1. `FileChannel` with heap `ByteBuffer`.
2. `FileChannel` with direct buffers if appropriate.
3. `FileChannel` positioned reads with buffer reuse.
4. Read-only `MappedByteBuffer`.
5. Windowed mapping if files are large.
6. `MemorySegment` mapping on supporting JDKs if deterministic lifetimes or large regions are needed.

Measure metrics:

- Throughput (lookups/second or MB/second).
- p50, p95, p99 latency.
- CPU time and allocation rate.
- GC activity.
- Page faults and I/O bytes.
- Peak heap, native memory, and mapping count.
- File open/close and mapping setup durations.
- Cold-start vs. steady-state durations.

### 13.1. Required Workloads

| Workload | Purpose |
|---|---|
| Single-pass sequential scan | Evaluate streaming throughput. |
| Repeated random lookups | Evaluate mapping benefits and locality. |
| Random lookups on working set larger than RAM | Measure page faults and tail latency. |
| Hot-set lookups | Measure when page cache holds most data. |
| Concurrent readers | Measure contention and cache sharing. |
| Readers during generation switch | Verify lifecycle/consistency. |
| Growing file | Observe remap/window-update costs. |

### 13.2. Avoid Flawed Benchmarks

- Do not allocate a new `ByteBuffer.allocate()` per read in the channel baseline if production will reuse buffers.
- Do not run the mapping benchmark once first and draw conclusions from warm cache.
- Do not ignore file-open/map times when the application opens files short-term frequently.
- Do not measure only average latency; page faults can spike p99 heavily.
- Do not run two approaches under different cache conditions without noting it.
- Do not benchmark on a file smaller than RAM and extrapolate to large production datasets.
- Do not ignore cleanup/unmap costs and mapping count limits.

In Java, use JMH for in-process microbenchmarks, yet real I/O benchmarks also need running on filesystems and hardware close to deployment. JMH does not automatically control the operating system's page cache state.

## 14. Situational Decision Guide

| Situation | Starting choice | Reason |
|---|---|---|
| Append-only journal, sequential scan during recovery | `FileChannel` | Easy control over appending, framing, committed tail, and `force`. |
| Fixed-width, immutable index with frequent random lookups | Memory mapping | Direct access to stable offsets can reduce overhead. |
| Small snapshot read once at startup | `FileChannel` | Simple; no need to retain long-lived mappings. |
| Frequently truncated/replaced file | `FileChannel` or immutable generations | Avoids old mappings referencing altered regions. |
| File larger than 2 GiB on older JDKs | `FileChannel` or windowed mapping | Single `MappedByteBuffer` has an `int` limit. |
| Deterministic mapping lifetime needed on newer JDKs | `MemorySegment` + `Arena` | Mapping lifetime is bound to the arena. |
| Multi-writer in-place updates | Usually prefer `FileChannel` + journal/locks | Mapping does not solve transactions/concurrency. |
| Read-only lookup table, stable working set | Benchmark mapping and channel | Can benefit from page cache and locality. |

A practical rule of thumb is starting with `FileChannel` when the workload is unclear. Switch a data region to mapping only after measuring a bottleneck and having a suitable lifetime/consistency model.

## 15. Checklist Before Using Memory Mapping

- [ ] Workload is primarily repeated random access or has clear locality.
- [ ] File has a stable size throughout the mapping's lifetime.
- [ ] Records/pages have deterministic offsets and framing.
- [ ] Immutable generations are pinned or a locking protocol protects the file.
- [ ] No writer truncates/replaces the file while mappings remain in use.
- [ ] `MappedByteBuffer` limits and window/segment strategies for large files are defined.
- [ ] A mapping lifetime and cleanup plan exists, especially on Windows.
- [ ] `FileChannel.close()` is not confused with immediate unmapping.
- [ ] Read-write mappings have locking, versioning, checksums, and a commit protocol.
- [ ] `force()` is not treated as transaction atomicity.
- [ ] Readers validate generation, file size, record bounds, and checksums.
- [ ] Backup/restore pins the same generation and never blindly copies mutating files.
- [ ] Benchmarked against an optimized `FileChannel` on representative workloads.
- [ ] p95/p99, page faults, I/O, native memory, and mapping counts are monitored.

## 16. Common Mistakes

| Mistake | Consequence | Right approach |
|---|---|---|
| Thinking mapping loads the entire file into RAM | Misjudges memory and page faults. | Understand mappings as OS-managed virtual address regions. |
| Thinking mapping has zero I/O | Lookups can stall on major page faults. | Measure page faults and storage I/O. |
| Assuming mapping is always faster than channel | Sequential scans or cold random access can be slower. | Benchmark real access patterns. |
| Using mapping for an actively appended journal | Old mappings do not auto-expand; easy to misread tail. | Use `FileChannel` or an explicit window protocol. |
| Truncating a file while mappings remain active | Readers can fault accessing past EOF. | Immutable generations and reader lifetimes. |
| Thinking closing a channel unmaps the buffer | Mappings can stay alive until GC. | Manage lifetimes, use `Arena` on suitable JDKs, or choose channels. |
| Using `PRIVATE` expecting data to persist | Edits are copy-on-write only. | Choose mode matching persistence requirements. |
| Using `force()` instead of transactions | Crashes can leave multi-field records inconsistent. | Commit marker/journal/manifest protocol. |
| Sharing one mutable `ByteBuffer` across threads | `position`/`limit` can race. | `duplicate` views or synchronize cursors. |
| Checking file size only at open time | File can change afterward. | Pin generation or hold locks. |

## Conclusion

Memory mapping best fits data with stable sizes, deterministic offsets, frequent random accesses, and typically read-only or immutable-generation access. It lets applications access bytes via mapped address regions, leverage the page cache, and avoid some application-level buffer copies/reads. Yet page faults, I/O, address space limits, and mapping lifetimes remain.

`FileChannel` is usually easier to control for sequential reads, append journals, frequently changing files, and operations requiring explicit buffer/position management. Whichever approach is chosen, the application must still design locking, versioning, checksums, commit protocols, durability, and recovery. `force()` does not create transactions; mapping does not create snapshots; closing channels does not guarantee immediate `MappedByteBuffer` unmapping. Choose based on benchmarked workloads and file lifecycle models the application can genuinely enforce.
