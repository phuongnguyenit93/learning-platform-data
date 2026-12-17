# MappedByteBuffer Lifecycle and Unmapping Constraints

Memory mapping allows a program to access file contents through a memory region mapped into the process's address space. In Java, `FileChannel.map()` can create a `MappedByteBuffer` to read or update a file without manually managing a traditional read/write loop. This approach is useful for large files, random access, or data formats requiring offset-based operations.

However, `MappedByteBuffer` has a different lifecycle from `FileChannel` and ordinary Java objects. Closing the channel does not mean the mapping has been released. Mappings can retain virtual address space, page cache, and backing files longer than expected; the traditional `MappedByteBuffer` API also provides no public close/unmap method. Within the **RUNTIME_RESOURCE_MANAGEMENT** module, you must understand this constraint to control heap, off-heap memory, disk capacity, and file lifecycles.

## 1. How Does Memory Mapping Work?

When mapping a file region, the OS creates a mapping between a virtual address range of the process and corresponding offsets in the file. When the application reads or writes that address range, the OS manages faulting data pages into memory, synchronizing changes, and handling page faults.

Memory mapping has several characteristics:

- File data is not necessarily read entirely into RAM immediately upon calling `map()`.
- Data pages are typically loaded on demand when the program touches them.
- Multiple processes can map the same file; the OS may share page cache.
- The mapped region does not reside inside the Java heap like a regular `byte[]`.
- Accessing a file through a mapping can still trigger page faults and slow I/O.

Mapping enables accessing data via memory loads/stores, yet does not turn a disk into RAM. A read touching a page not yet in memory can stall the thread waiting on I/O. Therefore, memory mapping does not automatically eliminate latency or contention.

## 2. MappedByteBuffer Created from FileChannel

The traditional Java NIO API uses **FileChannel.map()**:

~~~java
try (FileChannel channel = FileChannel.open(
        path,
        StandardOpenOption.READ)) {

    long size = channel.size();
    if (size == 0) {
        return;
    }
    if (size > Integer.MAX_VALUE) {
        throw new IllegalArgumentException(
                "MappedByteBuffer region is too large");
    }

    MappedByteBuffer mapped = channel.map(
            FileChannel.MapMode.READ_ONLY,
            0,
            size
    );

    process(mapped);
}
~~~

This example demonstrates mapping a non-empty file. Imports and `process` are supplied by the application. `MappedByteBuffer` has an `int`-typed capacity, so this traditional API cannot represent a mapped region larger than `ByteBuffer`'s limit. For larger files, partition into regions, use buffered I/O, or consider the `MemorySegment` API with managed lifetimes.

`FileChannel.map()` accepts a mode, starting offset, and region size. Offset and size must be valid for the file and filesystem. When only part of a file is needed, do not map the entire file.

## 3. Three Mapping Modes

`FileChannel.MapMode` provides three common modes:

| Mode | Behavior | Are Changes Written to File? |
|---|---|---|
| READ_ONLY | Read-only access to the file region | No |
| READ_WRITE | Read and write directly to the mapped file region | Yes, per mapping write semantics |
| PRIVATE | Copy-on-write; changes remain private to this mapping | Private changes are not written back to the file |

`READ_ONLY` fits read-only data. `READ_WRITE` is used when the application must modify file contents via the mapping. `PRIVATE` is useful when modifying mapped data privately for a process without writing those changes back to the backing file.

For `READ_WRITE` or `PRIVATE`, the channel must be opened with read and write permissions as required by the API. Never choose `PRIVATE` expecting an immutable transaction or snapshot of the file: uncopied pages may still reflect updates to the backing file according to OS semantics.

## 4. Closing FileChannel Does Not Release MappedByteBuffer

This is the most important lifecycle rule:

**A mapping remains valid after the `FileChannel` used to create it has been closed.**

In the preceding example, the try-with-resources block closes the channel upon exit, yet the `mapped` variable remains usable. `FileChannel` manages the descriptor/handle used for channel operations; `MappedByteBuffer` represents the mapped memory region. The two resources have a creation relationship, not a shared termination time.

Therefore:

- Closing the channel releases the channel's file descriptor/handle.
- Closing the channel is not an unmap command.
- The mapping can continue existing as long as `MappedByteBuffer` remains reachable.
- Mapped memory may be released only after the buffer becomes unreachable and the runtime's reclamation mechanism runs.

Never use `channel.close()` as proof that a native mapping has been reclaimed. When investigating file handle leaks vs. mapped-memory growth, observe both resource groups separately.

## 5. MappedByteBuffer Has No Public close()

`MappedByteBuffer` does not implement `AutoCloseable` and has no public `close()` or `unmap()` method in the traditional API. You cannot place it directly inside a try-with-resources statement like `FileChannel`.

On traditional JDKs, mappings are typically released by the runtime once the buffer and all related views become unreachable, via an internal cleanup mechanism. When GC runs is not guaranteed by any deterministic deadline.

This creates a major constraint: if an application creates mappings continuously, dropping references to a buffer does not mean the mapping is unmapped immediately. While awaiting GC, virtual address space and related resources may remain held.

Therefore, never design systems around the assumption that "returning from a method means the mapping has been freed."

## 6. Why Avoid Relying on Internal Unmap APIs?

Some legacy approaches use `sun.misc.Unsafe.invokeCleaner()` or reflection to invoke internal unmap mechanisms. This is not a stable mapping-lifecycle API guaranteed as part of the public Java SE contract.

Risks include:

- Internal APIs can change or be restricted by module access rules.
- Invocation mechanisms depend on JDK and implementation details.
- Unmapping while another thread holds a buffer/view can cause severe memory access errors.
- Code is hard to run consistently across JDK versions and platforms.
- Forcing unmap does not fix broken ownership/lifetime designs at the application layer.

Avoid building foundational libraries on reflection or internal APIs when an API with deterministic lifetimes is available. If forced to use an implementation-dependent workaround, isolate it, verify the exact JDK, and run cross-platform tests; never treat it as a portable guarantee.

## 7. Views, Slices, and Duplicates Also Keep Mappings Alive

Operations such as `duplicate()`, `slice()`, and `asReadOnlyBuffer()` create new views or buffers sharing the underlying memory region with the original buffer. They have independent position, limit, or write restrictions, yet do not create an independent copy of the data.

~~~java
MappedByteBuffer mapped = channel.map(
        FileChannel.MapMode.READ_ONLY,
        offset,
        length
);

ByteBuffer view = mapped.asReadOnlyBuffer();
ByteBuffer slice = view.slice();
~~~

As long as the application retains a view or slice, the mapped region must remain valid. Dropping the original `mapped` reference does not allow the mapping to be released while another view remains reachable.

When managing lifetimes, inspect the entire object graph capable of retaining the mapping: the root buffer, duplicates, slices, read-only views, callback closures, caches, and queued tasks. Never store views in long-lived caches when data is needed only for a single operation.

## 8. Distinguishing Heap, Mapped Memory, and Direct Memory

Memory mapping does not grow the Java heap the way allocating a large `byte[]` does. However, it still consumes off-heap resources and virtual address space.

| Resource Area | Examples | How to Monitor |
|---|---|---|
| Java heap | `byte[]`, wrapper objects, application metadata | Heap used, live set, heap dumps |
| Direct buffers | `ByteBuffer.allocateDirect()` | Direct buffer pool, native memory |
| Mapped buffers | `MappedByteBuffer` from file mappings | Mapped buffer pool, virtual memory, RSS, and OS metrics |
| File descriptors | Open `FileChannel`s | Process descriptor/handle counts |
| Disk blocks | Backing files and temp files | Filesystem usage, quotas, and free space |

A `MappedByteBuffer` object on the heap can be tiny relative to the mapped file region. Consequently, looking only at heap usage hides the full cost of mappings.

Mapped pages are typically managed alongside the OS page cache. Resident page counts, RSS, and container memory accounting depend on the OS, kernel, and cgroup configuration. Do not mechanically add mapped capacity to heap or assume the entire mapped capacity is resident RAM.

## 9. Observing Mapped Buffers via BufferPoolMXBean

The JVM can expose buffer pool metrics through `BufferPoolMXBean`. Typically there are pools named `direct` and `mapped`:

~~~java
for (BufferPoolMXBean pool :
        ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {

    logger.info(
            "bufferPool name={}, count={}, capacity={}, memoryUsed={}",
            pool.getName(),
            pool.getCount(),
            pool.getTotalCapacity(),
            pool.getMemoryUsed()
    );
}
~~~

Key values:

- `getCount()`: number of buffers tracked by the JVM in the pool.
- `getTotalCapacity()`: aggregate capacity of those buffers.
- `getMemoryUsed()`: estimated memory used by the pool; may return `-1` if undefined.

These figures are useful for tracking mapped buffer trends, yet are not direct measurements of RSS or resident pages. Correlate them with OS metrics, process RSS, container memory, and open file descriptors.

Pool names and granularity depend on the JVM implementation. Never assume all runtimes expose identical metrics.

## 10. Mapping Large Files and Size Limits

`MappedByteBuffer` extends `ByteBuffer`, so its capacity and indices are bounded by `int`. A single traditional mapping cannot represent a region larger than `Integer.MAX_VALUE`.

For larger files, there are three options:

1. Map smaller offset-based chunks.
2. Use `FileChannel.read()` with bounded buffers.
3. Use the `MemorySegment` API with explicit lifetime management on supported JDKs.

Chunked mapping reduces each region's size, yet does not solve unmapping by itself. If an application creates thousands of `MappedByteBuffer` instances sequentially and drops references, old mappings can still linger until runtime cleanup. Thus, chunking with traditional `MappedByteBuffer` still requires bounding live concurrent mappings.

For sequential workloads, `FileChannel` chunked reads can be simpler with clearer memory control. For large random-access workloads requiring deterministic lifetimes, evaluate `MemorySegment`/`Arena`.

## 11. MemorySegment and Arena on JDK 22 and Later

Starting in JDK 22, the Foreign Function & Memory API was standardized and `FileChannel` provides a `map` overload accepting an `Arena`, returning a `MemorySegment`. An `Arena` defines the memory region's lifetime and unmaps the mapping when the arena closes.

Example:

~~~java
try (Arena arena = Arena.ofConfined();
     FileChannel channel = FileChannel.open(
             path,
             StandardOpenOption.READ)) {

    long size = channel.size();
    if (size == 0) {
        return;
    }

    MemorySegment segment = channel.map(
            FileChannel.MapMode.READ_ONLY,
            0,
            size,
            arena
    );

    process(segment);
}
~~~

This example requires JDK 22 or later and omits imports. `process` must complete all accesses to `segment` before the `try` block exits. Resources close in reverse order: the channel closes first, then the arena closes and ends the mapping's lifetime.

`Arena.ofConfined()` restricts segment access to the thread owning the arena. If multiple threads must access the segment concurrently, use `Arena.ofShared()` while still properly coordinating data access. Never retain a segment or any slice/view of it after the arena closes.

This API provides much clearer lifetime control than traditional `MappedByteBuffer`, though you must verify your JDK version and library compatibility before migrating.

## 12. Choosing Confined vs. Shared Arena

An `Arena` defines which threads may access the memory region:

- **Confined arena:** only the thread creating the arena can access the segment; fits single-task/single-thread processing.
- **Shared arena:** multiple threads can access the segment while the arena stays alive; fits shared mappings.

A shared arena does not automatically make data thread-safe. If multiple threads write to overlapping offsets, the application still needs locks, atomic protocols, or partitioning. Before closing a shared arena, all accesses must have finished; closing while another thread still accesses the segment causes operations to fail due to terminated lifetime.

You can bind an arena to a request or processing batch, yet avoid creating a global shared arena holding mappings forever without policies capping mapping counts and retention times.

## 13. READ_WRITE and Writing Data via Mappings

With `READ_WRITE`, buffer modifications map into file contents:

~~~java
try (FileChannel channel = FileChannel.open(
        path,
        StandardOpenOption.READ,
        StandardOpenOption.WRITE)) {

    long size = channel.size();
    if (size < Integer.BYTES) {
        throw new IOException("File is too small");
    }

    MappedByteBuffer mapped = channel.map(
            FileChannel.MapMode.READ_WRITE,
            0,
            size
    );

    mapped.putInt(0, 42);
    mapped.force();
}
~~~

This snippet writes an integer at offset 0 of a file containing at least 4 bytes. `force()` requests flushing mapping modifications to storage per the API contract. It does not bundle multiple writes into a transaction and does not replace locking when multiple writers can update concurrently.

When writing via mappings, define byte order, record format, versioning, and commit rules. If the process stops mid-update across multiple fields, the file can remain half-updated. Use checksums, version markers, journals, or temp files/atomic replacement when data requires crash recovery.

## 14. force() Is Not a Transaction

`MappedByteBuffer.force()` requests flushing mapping modifications to the storage device backing the file. Distinguish between:

- Atomicity: readers never observe a half-applied logical update.
- Durability: committed data is persisted reliably per requirements.
- Consistency: file structures satisfy invariants after updates.
- Isolation: writers do not interfere with shared regions outside protocol rules.

`force()` assists with pushing modifications to storage; it does not provide transactions, rollback, or isolation. If multiple fields must update as a unit, design a commit protocol and coordinate writers using locks or equivalent mechanisms.

Under `READ_ONLY` or `PRIVATE` modes, `force()` has no effect writing private changes to the file. Under `PRIVATE`, modifications are copy-on-write and never written back to the backing file.

## 15. load() and isLoaded() Do Not Guarantee Residency

`MappedByteBuffer.load()` requests preloading mapping contents into memory. For large regions, this can generate heavy I/O and RAM pressure. Never call `load()` across an entire file solely to avoid page faults if the application does not truly need the whole dataset.

`isLoaded()` is only a hint about residency status at the time of inspection. Page residency can change immediately afterward due to memory pressure, reclamation, or OS activity. Never use `isLoaded()` as a guarantee that the next access will not block.

For random-access workloads, measure page faults, I/O latency, and working sets. For sequential workloads, prefetching or chunked reads may fit better depending on the filesystem and OS.

## 16. Do Not Truncate or Replace Files While Mappings Are Active

A mapping is bound to the underlying file object and region at map time. If another process truncates or replaces the file while a mapping is alive, accessing now-invalid regions has platform- and filesystem-dependent behavior. On some systems, accessing pages past EOF can trigger OS-level errors rather than a predictable Java exception.

Rules to follow:

- Never truncate a file while a mapping may still be accessed.
- Never replace a backing file without a coordination protocol with readers.
- Use version or generation IDs so readers know which version a mapping represents.
- Wait for all readers to finish before rotating or compacting files.
- Test on your production filesystem and OS.

On some systems, renaming a new file onto the same pathname does not redirect an existing mapping to the new file; the old mapping can continue referencing the prior file object. On other OSes, deletion/renaming rules for mapped files differ. Never use the pathname as sole proof of mapping identity.

## 17. Synchronizing Multi-Threaded Access to a Shared Mapping

`MappedByteBuffer` is not a thread-safe business data structure. Multiple threads can read the same region if data is immutable, yet updates require an explicit protocol.

`duplicate()` and `slice()` produce buffer views with independent positions/limits sharing underlying content. This helps give each thread its own cursor, yet does not stop two threads from writing to the same bytes.

When multiple threads write to a mapping:

- Partition the file into non-overlapping regions where possible.
- Lock records or shared update regions.
- Design commit markers/versions to detect partial writes.
- Never assume `putInt()` or a sequence of `put()` calls is an atomic transaction.
- Use file locks when coordinating across processes where all participants obey the protocol.

Read-only views only prevent writes through that specific view; they do not prevent another mapping or another process from modifying the backing file.

## 18. Mappings and File Descriptors Have Distinct Lifetimes

Once mapping succeeds, the channel can be closed while the mapping stays alive. This means:

- The `FileChannel`'s file descriptor may already be released.
- The mapping still occupies virtual address space.
- Reachable buffers and views can keep the mapping alive.
- The OS may retain page cache or the backing file object for the mapping's lifetime.

When investigating `Too many open files`, inspect channels/descriptors. When investigating rising mapped memory, inspect buffer pools, mapping counts, object references, and OS memory. Both issues can co-occur yet represent different leak classes.

On some platforms, a live mapping prevents deleting or replacing the file. On others, the file can be unlinked while storage blocks are reclaimed only after the last mapping/handle closes. Verify exact behavior on your target OS/filesystem.

## 19. Mapping Temp Files and Disk Capacity

Mapped temp files still consume filesystem capacity. Mapping does not make file contents RAM-only.

Common risks include:

- Temp files created and left undeleted after exceptions or crashes.
- Filenames removed from directories while mappings/handles retain the file object.
- Multiple large files created in the same temp directory exceeding quotas.
- `READ_WRITE` mappings extending files to cover the mapped region.
- Old mapping buffers staying alive while the application creates new mappings for replacement files.

Temp file management requires clear owners, operation-scoped names or IDs, quota-bounded directories, cleanup policies, and post-restart orphan recovery. Never delete a file still actively used by mappings/readers unless explicitly permitted by the application contract.

## 20. Monitoring Mappings and Memory Pressure

Combine multiple metric sources:

| Metric | Source | Purpose |
|---|---|---|
| Mapped buffer count | `BufferPoolMXBean` | Mapped buffers tracked by the JVM |
| Mapped capacity | `BufferPoolMXBean` | Total mapped capacity |
| Mapped memory used | `BufferPoolMXBean` | Estimated pool memory usage |
| Process RSS | OS/container | Resident memory of the process |
| Virtual size/address space | OS | Process address space footprint |
| Container memory | cgroup/runtime | Usage against container limits |
| Open file descriptors | OS/process | Detect channel/handle leaks |
| Filesystem free space | filesystem/quota | Detect temp file/disk exhaustion |
| Page faults/I/O latency | OS/appropriate JFR | Identify slow mapping accesses |

Alert when mapped capacity climbs steadily after workloads finish, RSS/container memory approaches limits, file descriptors fail to return to baseline, or temp directory usage grows without dropping.

Do not set thresholds based solely on total mapped capacity. A huge mapping with few touched pages may have low RSS; conversely, a small working set accessed heavily can generate significant page faults and I/O latency.

## 21. Choosing MappedByteBuffer vs. FileChannel Read/Write

Memory mapping is not automatically faster than regular I/O.

| Criterion | Memory Mapping | FileChannel Read/Write |
|---|---|---|
| Random access | Convenient via offsets and buffers | Requires `position`/`read` or buffer management |
| Lifetime | Mapping can outlive the channel | Buffers/channels have clearer scopes |
| Reclamation | Traditional `MappedByteBuffer` relies on runtime cleanup | Close channel and drop buffers per scope |
| Large files | Limited to `int` capacity per `MappedByteBuffer` | Can read chunks with `long` offsets |
| Page faults | Can occur when touching pages | I/O occurs explicitly via `read`/`write` |
| Writes | Via mapping and `force` | Via channel `write` and `force` |
| Best fit | Random access, large file-backed data with controlled lifetimes | Streaming, sequential processing, strict resource scoping |

Benchmark on realistic workloads. Mapping can reduce copy overhead in certain scenarios, yet page faults, memory pressure, filesystem semantics, and random-access patterns can produce unexpected performance.

## 22. Mapping Lifetime Design Process

1. **Identify the use case:** sequential reads, random access, in-place writes, or cross-process file sharing.
2. **Select the API:** traditional `MappedByteBuffer`, `MemorySegment`/`Arena` on JDK 22+, or `FileChannel` read/write.
3. **Bound the mapped region:** never map an entire file when only a slice is needed.
4. **Assign an owner:** one component responsible for managing the mapping and all views.
5. **Define lifetime:** decide whether the mapping lives for a task, batch, or bounded cache.
6. **Coordinate readers/writers:** locks, partitioning, or version protocols.
7. **Protect backing files:** never truncate/replace while mappings remain in use.
8. **Force when needed:** define commit and durability contracts for writes.
9. **Bound resources:** concurrent mappings, mapped capacity, RSS, and temp disk usage.
10. **Clean up:** for `MappedByteBuffer`, drop all references without assuming instant unmap; for `Arena`, close the scope after all accesses complete.
11. **Instrument:** `BufferPoolMXBean`, RSS, page faults, descriptors, and filesystem free space.
12. **Test:** empty/large files, repeated mappings, concurrent access, truncation/rotation, crashes, and memory pressure.

## 23. Common Mistakes

| Mistake | Consequence | Fix |
|---|---|---|
| Thinking closing `FileChannel` unmaps the buffer | Mapping stays alive | Manage mapping lifetime separately |
| Holding `MappedByteBuffer` in unbounded caches | Mapped capacity and virtual memory grow | Cap cache size and retention |
| Using reflection/`Unsafe` to unmap | JDK-dependent, use-after-unmap risks | Use APIs with deterministic lifetimes where possible |
| Forgetting views/slices retain the mapping | Mapping is not reclaimed as expected | Track all references and callbacks |
| Mapping files larger than `ByteBuffer` capacity | Cannot represent the mapped region | Chunk regions, buffered I/O, or `MemorySegment` |
| Calling `load()` on huge files | Raises memory pressure and I/O | Load only needed working sets |
| Trusting `isLoaded()` as a guarantee | Pages may be reclaimed afterward | Treat as hint, measure page faults |
| Truncating files while mappings are active | Platform-dependent access errors | Coordinate lifetimes and rotations |
| Treating `force()` as a transaction | File can still be logically half-updated | Design commit/version/journal protocols |
| Inspecting heap usage alone | Misses mapped/native memory and disk usage | Combine JVM, OS, and filesystem metrics |

## 24. Review Checklist

- [ ] Identified mapping mode: `READ_ONLY`, `READ_WRITE`, or `PRIVATE`.
- [ ] Verified offset, size, and `MappedByteBuffer` capacity bounds.
- [ ] Did not confuse `FileChannel` lifetime with mapping lifetime.
- [ ] Checked all `duplicate`, `slice`, and read-only views that could retain the mapping.
- [ ] Did not rely on GC to meet unmapping deadlines.
- [ ] Did not rely on `Unsafe`/reflection as a portable unmap API.
- [ ] Evaluated `MemorySegment`/`Arena` if running JDK 22+ and needing deterministic lifetimes.
- [ ] Ensured `MemorySegment` is never accessed after `Arena` closes.
- [ ] Established synchronization protocols when multiple threads/processes read/write a mapping.
- [ ] Prevented truncating or replacing files while mappings are in use.
- [ ] Aligned `force`/commit policies with durability requirements.
- [ ] Monitored mapped buffer pool, RSS, container memory, file descriptors, and disk free space.
- [ ] Capped mapping counts and temp file sizes.
- [ ] Tested on the exact production OS and filesystem.

`MappedByteBuffer` enables memory-style file access, yet mappings are resources with independent lifecycles. Closing `FileChannel` releases only the channel; it does not unmap the buffer. With the traditional API, control references carefully and never rely on GC for timely unmapping. When deterministic lifetimes are needed, `MemorySegment`/`Arena` on JDK 22+ is worth considering. Combining clear ownership, mapping limits, backing-file synchronization, and JVM-plus-OS observability prevents mapped-memory growth, file-rotation failures, and disk capacity pressure.
