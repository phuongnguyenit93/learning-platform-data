# Handling Resource Limits and Errors When Accessing Mapped Regions

Memory-mapped files let an application access bytes in a file through a memory region mapped into the process address space. This is convenient for random reads, accessing large data structures, and sharing data between processes. However, mapping does not turn an entire file into RAM, nor does it remove limits of the JVM, operating system, or filesystem.

A successful `map` call only indicates that the operating system established the mapped region. Data pages may only be loaded when the application touches them. Thus errors can occur when creating the mapping, when accessing a page, when a file is truncated, when the storage device encounters errors, or when the process has consumed too much address space and too many mapping resources.

When using Java, distinguish `MappedByteBuffer` limits from real operating system limits. `MappedByteBuffer` has an `int` capacity, so a single mapping is limited to `Integer.MAX_VALUE` bytes. `FileChannel` still uses `long` positions and sizes, so large files must be split into small windows or use `MemorySegment`/`Arena` APIs on newer JDKs. Additionally, mapping depends on virtual address space, mapping counts, available memory, file limits, access permissions, and how the OS handles changing files.

This lesson presents those limits, how to identify errors, designing windowed mappings, managing mapping lifetimes, coordinating writers/readers, and verifying durability. The goal is accessing mapped regions with clear bounds, recoverability, and no data corruption when the system exhausts resources or encounters I/O errors.

## 1. How Does Mapping Work?

When `FileChannel.map()` is called, the JVM asks the operating system to map a file region into the process's virtual address space. The application reads/writes that region through a buffer or memory segment:

~~~text
Java application
      |
      | FileChannel.map(...)
      v
JVM / Java NIO
      |
      | request mapping
      v
Operating system virtual memory manager
      |
      +---- virtual address range
      |
      +---- page table entries
      |
      +---- file-backed pages / page cache
                    |
                    v
               filesystem
                    |
                    v
               storage device
~~~

Mapping primarily creates a virtual address region associated with a byte range of the file. Not every byte is necessarily read into RAM immediately at `map` time. When the application accesses a non-resident page, the CPU raises a page fault so the OS loads the page from the page cache or storage device.

This creates two points where errors can occur:

- **At mapping creation:** the OS or JVM cannot allocate the address range, the file is invalid, the channel lacks matching permissions, or the mapping size exceeds API limits.
- **At mapping access:** a page fault needs to read data, but the filesystem/device hits an error, the file was truncated, or the memory region is no longer valid per mapping lifecycle.

Therefore, a successful `map` does not mean the entire file has been read, validated, or guaranteed accessible.

## 2. Distinguishing File Size, Mapped Region, and RAM

Three frequently confused quantities:

| Quantity | Meaning | Key point |
|---|---|---|
| File size | Logical byte count of the file | Can exceed RAM and exceed a single buffer's limit |
| Mapping size | Byte count in a mapped address region | Consumes virtual address space and OS metadata |
| Resident set / RSS | Pages currently in the process's RAM | Varies with page faults, eviction, and workload |

A 40 GB file does not necessarily need 40 GB of RAM to map. Yet it still requires a sufficiently large address region, page table entries, and kernel resources. If the application accesses the entire file, many pages can become resident or compete with the page cache of other workloads.

Mapping is not a way to "bypass" memory limits. It changes how data is managed and loaded; total system resources remain finite.

## 3. Resource Limits to Monitor

### Virtual Address Space

Every process has finite virtual address space. JVM heap, metaspace, thread stacks, direct buffers, native libraries, shared libraries, and file mappings all require address regions. A 32-bit JVM has significantly tighter address space; many small mappings or a large heap can fragment remaining contiguous ranges.

### Mapping Count and Kernel Metadata

Each mapping requires operating system metadata. An application creating tens of thousands of small mappings can hit kernel limits or high management overhead even if total mapped bytes are modest.

### Physical Memory and Page Cache

Random access across a large file can trigger many page faults. If the working set exceeds RAM, the OS must continuously fault in and evict pages, driving up latency and I/O amplification.

### File Descriptors and Handles

`FileChannel` is typically tied to a file descriptor/handle. Opening many channels simultaneously can hit process or OS limits. Closing channels is necessary, yet with `MappedByteBuffer`, closing the channel does not mean the mapping has been unmapped.

### Filesystem and Storage Limits

Files can be bounded by quotas, volume capacity, maximum filesystem size, or access permissions. Creating a mapping does not guarantee the device has space left for subsequent dirty-page writebacks.

### Container Limits

In containers, memory, file descriptor, and cgroup limits can be lower than host limits. Monitoring host RAM alone may not reflect the resources the process is actually permitted to use.

## 4. `MappedByteBuffer` Limits

`MappedByteBuffer` extends `ByteBuffer`, which has `int` capacity. With the traditional `FileChannel.map(MapMode, position, size)` API, a single mapped region cannot exceed `Integer.MAX_VALUE` bytes.

This does not mean the entire file must be smaller than 2 GB. `FileChannel` uses `long` for `position` and `size`; the application can map multiple small windows, each within the buffer limit.

Points to remember:

- Do not cast a `long` file size to `int` before checking.
- Do not map an entire large file merely because `channel.size()` returns a `long`.
- Do not assume small mappings always succeed; the OS can still run out of address space or mapping resources.
- Do not retain every window's `MappedByteBuffer` in a collection unnecessarily.
- Do not rely on GC to release mappings on schedule.

## 5. Validating the Range Before Mapping

Before mapping, verify `position`, `size`, end offset, and file size. Adding `position + size` can overflow `long`, so use `Math.addExact` or an equivalent check.

~~~java
import java.io.EOFException;
import java.io.IOException;
import java.nio.channels.FileChannel;
import java.nio.MappedByteBuffer;

static MappedByteBuffer mapReadOnly(
        FileChannel channel, long position, long size) throws IOException {
    if (position < 0 || size < 0) {
        throw new IllegalArgumentException("Negative mapping range");
    }
    if (size == 0) {
        throw new IllegalArgumentException(
                "Handle an empty range without creating a mapping");
    }
    if (size > Integer.MAX_VALUE) {
        throw new IllegalArgumentException(
                "A single MappedByteBuffer cannot exceed Integer.MAX_VALUE");
    }

    final long end;
    try {
        end = Math.addExact(position, size);
    } catch (ArithmeticException overflow) {
        throw new IllegalArgumentException("Mapping range overflows long", overflow);
    }

    long fileSize = channel.size();
    if (end > fileSize) {
        throw new EOFException("Mapping range extends beyond current file size");
    }

    return channel.map(FileChannel.MapMode.READ_ONLY, position, size);
}
~~~

This snippet is a validation example for a file not modified by a writer during inspection. If the file can be truncated after `channel.size()`, pre-checking does not eliminate the race; an immutable file, lock, or generation protocol is required.

Empty files should be treated as a distinct application state. There is no need to create a zero-length mapping just to represent empty data; returning an empty result or skipping windows is usually clearer.

## 6. Partitioning Large Files into Windows

With `MappedByteBuffer`, a common technique is windowed mapping: map a slice, process it, and move to the next slice. Choose a window size smaller than `Integer.MAX_VALUE` to leave safety margin for metadata and application operations. For example, 256 MiB or 512 MiB can be a starting point, not an optimal number for all systems.

~~~text
File: 5 GiB

Window 0: [0 MiB       .. 256 MiB)
Window 1: [256 MiB     .. 512 MiB)
Window 2: [512 MiB     .. 768 MiB)
...
Window N: [last offset .. file end)

Process one window at a time.
~~~

Sequential read example:

~~~java
import java.io.IOException;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static final long WINDOW_BYTES = 256L * 1024 * 1024;

static void scanFile(Path path) throws IOException {
    try (FileChannel channel = FileChannel.open(
            path, StandardOpenOption.READ)) {
        long fileSize = channel.size();
        long offset = 0;

        while (offset < fileSize) {
            long length = Math.min(WINDOW_BYTES, fileSize - offset);
            MappedByteBuffer window = channel.map(
                    FileChannel.MapMode.READ_ONLY, offset, length);

            for (int index = 0; index < window.limit(); index++) {
                byte value = window.get(index);
                processByte(offset + index, value);
            }

            offset = Math.addExact(offset, length);
            // Do not retain window in a collection after processing completes.
        }
    }
}
~~~

The example uses absolute `get(index)` to avoid depending on buffer `position`. In real applications, data is typically processed in records or large blocks rather than calling `processByte` per byte. If multiple threads need separate cursors, `duplicate()` or `slice()` creates views with independent `position`/`limit`, though the views still point to the same byte region and do not automatically synchronize contents.

This loop bounds each window's size, yet with traditional `MappedByteBuffer` it does not guarantee the previous window has been unmapped before mapping the next window. Old buffers can only be reclaimed after becoming unreachable and the implementation handles cleanup. If deterministic bounding of live mappings is needed, use `MemorySegment`/`Arena` on JDK 22+ or `FileChannel.read` with reusable buffers.

The file must stay stable throughout the scan. If a writer can append, truncate, or replace the file, snapshots/locks and rules for handling changes after capturing `fileSize` are needed.

## 7. Managing Mapping Lifetimes on Traditional JDKs

`MappedByteBuffer` provides no public, portable `close`/`unmap` method in the traditional API. Closing `FileChannel` does not unmap the buffer. Mappings are typically freed when the buffer object and related views become unreachable and the implementation reclaims resources.

Consequences:

- Do not create mappings continuously assuming old mappings are freed immediately upon exiting a block.
- Do not call `System.gc()` as a lifetime management mechanism.
- Do not rely on internal APIs or `Unsafe` to unmap in portable production code.
- Avoid keeping references to `MappedByteBuffer`, `slice`, or `duplicate` longer than necessary.
- If deterministic time-based mapping release is needed, consider `MemorySegment`/`Arena` on newer JDKs or use `FileChannel.read` with buffers having clear lifetimes.

Closing the channel after mapping does not immediately invalidate the buffer; the mapping remains accessible per OS semantics. However, keeping the mapping after closing the channel does not solve deterministic release.

## 8. `MemorySegment` and `Arena` on JDK 22 and Later

Since JDK 22, the Foreign Function & Memory API is standardized and `FileChannel` has a `map` overload returning a `MemorySegment` bound to an `Arena`. This enables explicit lifetime management: when the `Arena` closes, the mapped region is released and the `MemorySegment` is no longer accessible.

~~~java
import java.io.IOException;
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

static byte firstByte(Path path) throws IOException {
    try (FileChannel channel = FileChannel.open(
            path, StandardOpenOption.READ);
         Arena arena = Arena.ofConfined()) {
        long size = channel.size();
        if (size == 0) {
            throw new IOException("File is empty");
        }

        MemorySegment mapped = channel.map(
                FileChannel.MapMode.READ_ONLY, 0, size, arena);
        return mapped.get(ValueLayout.JAVA_BYTE, 0);
    }
}
~~~

This example requires JDK 22 or later. `Arena.ofConfined()` fits when the thread creating and using the mapping is the same thread. If multiple threads need to access the segment, use a shared arena and synchronize arena closure; after the arena closes, all accesses through the segment or related views become invalid.

The new API removes `ByteBuffer`'s `int` capacity limit for mappings returning `MemorySegment`, yet does not remove limits of address space, memory, page tables, file size, filesystems, or the OS. A very large mapping can still fail or create heavy resource pressure.

For very large files, windowed `MemorySegment` instances inside per-window `Arena` scopes can enable deterministic release:

~~~java
static void scanLargeFile(Path path) throws IOException {
    final long windowBytes = 512L * 1024 * 1024;
    try (FileChannel channel = FileChannel.open(
            path, StandardOpenOption.READ)) {
        long size = channel.size();
        for (long offset = 0; offset < size; ) {
            long length = Math.min(windowBytes, size - offset);
            try (Arena arena = Arena.ofConfined()) {
                MemorySegment window = channel.map(
                        FileChannel.MapMode.READ_ONLY,
                        offset, length, arena);
                processSegment(window, offset);
            }
            offset = Math.addExact(offset, length);
        }
    }
}
~~~

`processSegment` must finish before `Arena` closes and must not retain segments/views for later use. Never pass a `MemorySegment` outside its `Arena`'s lifetime.

## 9. Page Faults and Access Latency

Mappings typically load pages on demand. The first access to a region can be much slower than subsequent reads because the OS needs to:

- Walk page tables.
- Read the page from page cache or storage.
- Wait on I/O if the page is not resident.
- Handle filesystem or device errors.

Access patterns strongly influence performance:

| Access pattern | Characteristics |
|---|---|
| Sequential | Exhibits locality; OS can prefetch effectively |
| Random | Many scattered page faults; prone to random I/O |
| Repeated over small working set | Can leverage page cache |
| Scanning file larger than RAM | Can evict useful pages of other workloads from cache |

`load()` is a hint to load pages into RAM, not a guarantee that all pages stay resident. `isLoaded()` is only an estimate and should not be used as a correctness condition in application logic.

Do not use memory mapping merely because it seems faster than `read()`. For sequential access, `FileChannel.read` with a large buffer may be simpler and easier to control. Benchmark using real workloads, including cold cache, warm cache, random access, and memory pressure.

## 10. File Truncated While Mapped

This is an especially dangerous situation. A mapping is bound to a file region at map time. If another process truncates the file smaller than the mapped region, part of the mapping can become inaccessible.

Behavior when accessing the missing region depends on the OS and filesystem. On some systems, accessing pages no longer backed by the file can cause native faults such as `SIGBUS`; you cannot rely on Java always throwing a catchable `IOException`. In some scenarios, the process can terminate before application recovery code executes.

Safety rules:

- Do not truncate a file that has active reader mappings.
- Do not mutate an immutable generation file currently pinned by another reader.
- Use new generations to replace content rather than rewriting in place.
- Readers hold references/leases to a generation throughout operations.
- Clean up old generations only after all readers release pins.
- Writers and migrations must follow the same lock/coordinator protocol.

Do not try to handle truncation by catching exceptions around every `buffer.get()`. Some mapping errors occur in native memory access with no safe recovery path inside the same process.

## 11. File Growing After Mapping

If a file is appended after a mapping is created, the old mapped region does not expand automatically. Readers cannot access new bytes simply because file size increased.

If reading continuously appended data is needed:

1. Use an append-only log and record the committed offset.
2. Readers map up to the snapshotted committed offset.
3. When new data is needed, determine the new offset and create a new mapping/window.
4. Do not modify or truncate old regions while readers use them.

A reader may see a larger file size while the old mapping still covers only the old range. Decouple current file metadata from individual mapping lifetimes.

## 12. Mapping Files Replaced via Atomic Move

On some filesystems, atomic replacement points the path to a new file object while existing mappings still reference the old file object. On other platforms, replacement can fail while the file is mapped or open.

Therefore, do not assume atomic move means existing mappings automatically switch to new contents. An explicit generation design:

~~~text
CURRENT -> generation-42
                  |
                  +-- data-42.seg  (reader A maps this)

Writer creates generation-43:
  data-43.seg
  index-43.idx
  manifest-43

Publish CURRENT -> generation-43

Reader A completes and releases pin on generation-42.
Clean up generation-42 after retention.
~~~

Readers read the manifest once, open the exact data/index belonging to that generation, and hold the pin until finished. New readers reading `CURRENT` after publication use the new generation. Never read data from an old generation and an index from a new generation in the same query.

## 13. Opening Channels and Choosing `MapMode`

`MapMode` determines how the mapping interacts with the file:

| MapMode | Access rights | Write behavior |
|---|---|---|
| `READ_ONLY` | Read-only | Writing via buffer disallowed |
| `READ_WRITE` | Read and write | Edits to mapped region can be written back to file |
| `PRIVATE` | Read and write private copy | Edits are not written back to source file |

Choose `READ_ONLY` if only reads are needed. `READ_WRITE` requires a channel with read/write permissions and a storage protocol allowing writers. `PRIVATE` is not a transaction or backup mechanism; changes live only in the copy-on-write view and are not durable updates to the file.

Do not map `READ_WRITE` on a file that multiple processes can modify concurrently without locking rules, record ownership, and durability. Mapping does not automatically provide atomic record updates.

## 14. Common Exceptions and Errors

| Error | Possible cause | Handling |
|---|---|---|
| `NonReadableChannelException` | Mapping `READ_ONLY`/`READ_WRITE` on a non-readable channel | Open channel with proper read permissions |
| `NonWritableChannelException` | Mapping `READ_WRITE` on a non-writable channel | Check open options and file permissions |
| `ClosedChannelException` | Channel already closed before calling `map` | Manage channel lifetimes explicitly |
| `IllegalArgumentException` | Negative position/size, invalid range, or size exceeding buffer limit | Validate before `map`, split into windows |
| `IOException` | Filesystem error, file unsupported for mapping, or I/O error | Log cause, bounded retry if appropriate |
| `SecurityException` | Security policy/provider denies access | Check permissions and runtime environment |
| `OutOfMemoryError` | Insufficient address space or native resources for mapping | Shrink windows/concurrency, release mappings, consider other APIs |
| Fault on page access | File truncated, I/O error, or backing storage failure | Prevent writers from mutating file; recover at process/generation boundary |

Not all resource exhaustion errors surface as the same exception across all JDKs/OSes. Some faults occur at the native layer. Never catch `Throwable` and keep reading the same mapping as if data remained valid.

## 15. Do Not Confuse `OutOfMemoryError` with Heap Exhaustion

`MappedByteBuffer` uses mapped memory managed by the OS; mapping resources do not necessarily live in the Java heap. Therefore:

- Free heap space does not prove sufficient virtual address space exists to map.
- Low RSS does not prove sufficient mapping resources remain.
- `OutOfMemoryError` does not necessarily mean Java heap space exhaustion.
- Lowering `-Xmx` can free address space for mappings in some environments, though it is not a universal solution.
- Creating multiple buffer views does not create new mappings, yet retaining many root mappings still consumes resources.

Track error types, open mapping counts, window sizes, process virtual size, RSS, direct/native memory, and file descriptors. Diagnose using both JVM and OS metrics.

## 16. Bounding Concurrent Mappings

Do not open mappings for every partition and hold them for the application's entire lifetime if partition count is unbounded. Instead:

- Use a cache bounded by mapping count and total size.
- Maintain leases/reference counts so mappings in use are not evicted.
- Choose an eviction policy matching the workload.
- Do not close or replace files while mappings are still referenced.
- With legacy APIs, account for non-deterministic unmapping; cap new mappings under a conservative budget.
- With JDK 22+, use `Arena` per window or per task to close mappings explicitly.

A mapping cache must avoid races: thread A acquires a mapping, thread B evicts and closes the `Arena`, and then A accesses an expired segment. Leases must keep mappings alive until A's operation completes.

## 17. Synchronizing Readers and Writers

`MappedByteBuffer` does not synchronize concurrent access automatically. Two threads writing to the same byte range can overwrite each other or create half-old/half-new records. `duplicate()` only separates `position`/`limit`; it does not create an independent copy of contents.

Options:

- `READ_ONLY` mappings for readers; writers append to new regions.
- Immutable segments and publishing new generations.
- Record/page-level locks when updating shared regions.
- `FileLock` for inter-process coordination, provided all processes obey the protocol.
- Atomic field protocols if format and memory ordering are explicitly designed; never assume a large byte sequence is written atomically.

`FileLock` is typically advisory and semantics are platform-dependent. Stable lock files should live separately, not on files being truncated or replaced. Within the same JVM, overlapping lock requests can throw `OverlappingFileLockException` rather than blocking like another process.

## 18. `FileLock` Does Not Protect Against All Changes

`FileLock` is useful only when all participating writers obey the same protocol. Another program can skip locking and still modify/truncate the file on some platforms. Therefore:

- Combine filesystem permissions with locks.
- Use a coordinator to orchestrate writers and migrations.
- Disallow external tools from rewriting active files.
- Use immutable generations for long-lived readers.
- Verify generation/identity before publishing.

Do not place a lock file at a path that can be atomically replaced while another process holds the lock. If the lock file is replaced, two processes can lock two distinct file objects while each believes it holds exclusivity.

## 19. `force()` and Durability

With `READ_WRITE` mappings, edits made via the buffer may be written back to the file via OS mechanisms. `MappedByteBuffer.force()` requests writing the mapped region's changes to storage. However:

- `force()` does not create transactions across multiple records.
- `force()` does not make a multi-byte update atomic.
- `force()` does not replace checksums, commit markers, or recovery logs.
- `force()` does not automatically sync directory metadata after an atomic move.
- For non-local storage, guarantees may differ.

If record durability is needed, define a commit protocol: write payload and checksum, `force` per policy, then write the commit marker or update the manifest in order. Readers accept only records with valid commit states.

Never ACK a write before reaching the committed durability level. If the application only forces in batches, clearly document the window of data at risk on crash.

## 20. Do Not Use Mappings as Atomic Replacement Writes

Directly mapping the live file and modifying bytes in place can leave mixed contents if the process crashes between store operations. Mapping provides no atomic replacement.

For snapshots or indexes replaced as a whole:

1. Create a temp file on the same filesystem.
2. Set size and write new contents.
3. Map the temp file if random manipulation is needed.
4. Check checksums and invariants.
5. `force` contents.
6. Close/release mappings per the API in use.
7. Publish via atomic move if supported by the provider.
8. Keep old generations for pinned readers.

With traditional `MappedByteBuffer`, step 6 has no deterministic portable unmap; designs may need to avoid replacing mapped files or adopt the `Arena` API. On Windows, open mappings can cause rename/delete to be rejected depending on open mode and provider.

## 21. Handling Empty and Undersized Files

File size 0 is not a mapping error to retry. Determine whether the format permits empty files. If a file must have a header, report invalid/incomplete state and run recovery per format.

For a file needing a mapping over `[position, position + size)`, the file must contain enough bytes per contract. `FileChannel.truncate(newSize)` only shortens the file when `newSize` is smaller than the current size; it is not a portable API to extend files. If a file needs pre-sizing, the writer must establish the size via explicit write/extension operations and verify the result before mapping.

Never map a range past EOF hoping the file will auto-extend. Never let a writer truncate a file while readers access mappings.

## 22. Safe Management of Mapping Windows

A window manager must uphold invariants:

- Window size is positive and below API limits.
- `position` and end offset do not overflow.
- Range lies within the captured file snapshot.
- Never map past committed length.
- Mapping stays alive throughout the operation.
- Never close an `Arena`/evict a mapping while readers still use it.
- Writers never truncate or rewrite pinned files.

If a mapping starts at an arbitrary offset, `FileChannel.map` handles the mapping request per API. When managing raw native mappings or calling native APIs directly, account for OS allocation granularity/page alignment; Java provides no universal portable API to query every type of mapping granularity.

## 23. Choosing Window Size

Small windows:

- Reduce virtual address space needed per mapping.
- Reduce the span of data retained at once.
- Increase map/unmap counts and coordination overhead.

Large windows:

- Reduce `map` call counts.
- Can improve locality for sequential workloads.
- Increase address-space pressure and mapping lifetime impact.
- Can grow cache/working set beyond expectations.

Benchmark multiple sizes on real workloads. Measure throughput, p95/p99 latency, page faults, RSS, virtual size, mapping count, and map duration. Pick a value with headroom for multiple concurrent processes rather than tuning for an isolated run.

## 24. When to Use `FileChannel.read` Instead of `map`?

`FileChannel.read` with `ByteBuffer` is usually better when:

- Explicit memory limits are required.
- Data is read sequentially.
- Scoped resource closing is desired.
- Files can change or truncate under protocols unsuitable for mapping.
- I/O errors need handling via `IOException` along standard read paths.
- File counts are small or mapping lifetimes outweigh benefits.

Memory mapping fits better when:

- Repeated random access occurs over stable data regions.
- Immutable generations can be pinned.
- Clear mapping budgets and lifecycles exist.
- Workloads leverage page cache well.
- Benchmarks prove gains on the target filesystem/OS.

Never assume memory mapping is faster by default. Page faults and cache misses can make it slower than buffered I/O for specific workloads.

## 25. Operational Observability

Monitor at minimum:

- Open mapping counts and total mapped size.
- Windows created per second.
- Mapping errors by exception/error type.
- `OutOfMemoryError` occurrences and detailed cause if available.
- Process virtual size, RSS, and memory pressure.
- Page faults and I/O latency.
- File descriptor/handle counts.
- File size, committed length, and generation.
- Readers pinning each generation.
- Mapping live durations and cleanup wait times.
- `force` counts and `force` failures.

When errors occur, log path or logical file ID, generation, `position`, `size`, `mode`, channel state, and error type. Do not log sensitive data inside mapped regions.

## 26. Testing Mapping Limits and Errors

Tests should cover:

| Scenario | Verification |
|---|---|
| Empty file | Empty handled per schema, not relying on zero-length mappings |
| File smaller than requested range | Validation rejects before mapping |
| Negative `position` or `size` | `IllegalArgumentException` from validation |
| `position + size` overflow | Detected before mapping |
| `size` exceeding `Integer.MAX_VALUE` with `MappedByteBuffer` | Switched to windowed mapping |
| Multiple sequential windows | Full bytes read, no skipped/duplicated offsets |
| Many concurrent mappings | Cache limits and release work |
| Channel lacks read/write permissions | Proper mode exception |
| Channel closed before `map` | `ClosedChannelException` handled |
| File appended after `map` | Old mapping does not misread appended part |
| File truncated during `map` | Protocol blocks operation; failure tested in isolated environment |
| Atomic replace while reader pins old generation | Old reader finishes on old generation; new reader sees new generation |
| `Arena` closes while reader active | Test verifies lifetime contract and prevents escaping references |
| Storage runs out of space during `force` | Error propagated to commit/recovery layer |
| Crash while writing mapped region | Recovery checks checksums/commit markers, does not assume atomic writes |

Never run truncate-while-mapped tests in production. Depending on the OS, accessing unbacked regions can cause severe native faults. Use isolated VMs or test sandboxes.

## 27. Pre-Deployment Checklist

- Identified exact JDK version and mapping API in use.
- Never map a `MappedByteBuffer` region larger than `Integer.MAX_VALUE`.
- Large files are windowed or use `MemorySegment`/`Arena`.
- Ranges are checked, including overflow and EOF.
- Empty files have explicit semantics.
- Budgets exist for address space, RSS, page tables, mapping counts, and file handles.
- Mapping lifetimes are managed; do not assume closing channels unmaps.
- Do not rely on GC or `System.gc()` for timely release.
- Readers pin immutable generations.
- Writers never truncate/rewrite mapped files.
- Locks/coordinators are obeyed by all writers.
- `READ_ONLY` is preferred when writes are unneeded.
- `force()` is used per commit protocol, not treated as a transaction.
- Atomic replacement is tested on the target provider/OS.
- A `FileChannel.read` fallback exists when mapping is unsuitable.
- Metrics and tests cover resource exhaustion, page faults, crashes, and concurrent access.

Memory mapping is useful when files are stable and workloads require repeated or random region access, but it consumes operating system resources and has its own lifecycle. `MappedByteBuffer` bounds a region to `int` size so large files need windows; JDK 22+ offers `MemorySegment`/`Arena` for more deterministic mapping management. The biggest risks typically come from files being truncated/replaced while readers still hold mappings, unbounded mapping growth, and mistaking `force()` for a transaction. Validate ranges, bound concurrency, pin immutable generations, manage lifetimes, and maintain a fallback read path to handle resource failures gracefully.
