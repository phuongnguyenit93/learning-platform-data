# Memory-Mapped Files and Their Impact on Process Memory

## 1. What is memory mapping?

A memory-mapped file is a mechanism that maps a region of a file into a process's virtual address space. Rather than reading data blocks via explicit I/O calls and copying them into application-managed buffers, the program accesses the mapped data region like a memory region.

On common operating systems, the OS manages the relationship between virtual address ranges and file pages. When a program accesses a page not yet in physical memory, a page fault can cause the OS to load data from the page cache or storage device. Frequently accessed pages may remain in RAM; less frequently used pages may be reclaimed according to OS memory policy.

Memory mapping is often useful when:

- Reading large files or structured data needing positional access.
- Randomly accessing data regions without manually managing many block reads/writes.
- Sharing file-backed data regions across multiple processes per OS semantics.
- Working with indexes, segments, logs, or binary data with stable offsets.

Memory mapping also changes how process memory is observed. Mapping a file's size into virtual address space does not mean the entire file has been loaded into RAM. However, accessed pages can become resident pages, counted toward RSS/PSS or container file-backed memory depending on the OS and measurement method.

In the **RUNTIME_RESOURCE_MANAGEMENT** module, memory-mapped files must be treated as off-heap file-backed resources. Evaluation must combine mapped region size, actual working set, page faults, page cache, dirty pages, RSS, and process/container memory limits.

## 2. Virtual addresses, resident memory, and the page cache

When an application maps a file, the OS reserves a virtual address region for the mapping. This region provides space for the process to access the file via memory load/store operations. Physical pages are not necessarily loaded immediately when map is called.

Three concepts must be distinguished:

- **Virtual address space:** the address range the process can access. Mapping a large file can sharply increase virtual size even before all data is read.
- **Resident set:** pages currently present in RAM and counted toward the process's resident memory as reported by the OS.
- **Page cache:** OS memory used to cache file contents. File-backed mappings typically interact with the page cache; pages can be shared among processes mapping the same file.

A 20 GiB file can be mapped into a process without immediately raising RSS by 20 GiB. If the process only reads a few regions, only the needed pages may be brought into RAM. When the workload accesses nearly the entire file, the resident working set can grow substantially.

### 2.1. Page faults when accessing a mapping

When the CPU accesses an address within a mapping whose corresponding page is not yet resident or does not have page tables set up, the OS handles a page fault.

Two types commonly referenced on Linux:

- **Minor page fault:** requires updating the mapping/page table or retrieving a page already in RAM/page cache without reading from storage.
- **Major page fault:** requires performing I/O to fetch the page from backing storage or waiting for the corresponding I/O.

A page fault is not automatically an error. It is a normal part of demand paging. However, major faults on a request path can cause high, unpredictable latency, especially with random access or when the working set exceeds available RAM.

### 2.2. Working set and locality

The working set is the set of pages a workload frequently accesses over a time window. If the working set fits within memory available to the application and OS, mappings can leverage the page cache effectively.

If the working set exceeds available RAM, the OS must continuously load new pages and evict old ones. When the workload returns to recently evicted pages, page faults and I/O climb. This can create page churn or thrashing, increasing latency even when Java heap remains low.

Sequential access can typically benefit from OS read-ahead. Random access over large files can trigger scattered page faults. Benchmark using production-like access patterns rather than measuring only a single sequential read.

## 3. Memory mapping in Java

Java provides memory mapping through **FileChannel**. The traditional API returns a **MappedByteBuffer**, enabling positional data access via **ByteBuffer** operations.

Example reading a file via mapping:

~~~java
import java.io.IOException;
import java.nio.MappedByteBuffer;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public final class MappedFileReader {
    public static byte readFirstByte(Path path) throws IOException {
        try (FileChannel channel = FileChannel.open(
                path, StandardOpenOption.READ)) {
            long size = channel.size();
            if (size == 0) {
                throw new IllegalArgumentException("File is empty");
            }

            MappedByteBuffer mapped = channel.map(
                FileChannel.MapMode.READ_ONLY, 0, 1);

            return mapped.get(0);
        }
    }
}
~~~

This example illustrates traditional mapping operations. Note that closing **FileChannel** does not mean the mapping is immediately unmapped. A mapping has its own lifecycle and can continue existing after the channel has closed.

### 3.1. Mapping modes

**FileChannel.MapMode** provides the main modes:

| Mode | Meaning | Write Effect |
|---|---|---|
| **READ_ONLY** | Read-only access to the mapped file region | Writing through the mapping is forbidden |
| **READ_WRITE** | Read and write access to the mapped file region | Changes may be written back to the file |
| **PRIVATE** | Copy-on-write mapping | Process changes are not written back to the original file per this mode's semantics |

**PRIVATE** typically fits when a process needs to modify mapped data for itself without altering the original file. When writing to a private page, the OS can create a copy-on-write copy. These pages can increase anonymous/private memory rather than remaining solely file-backed shared pages.

Do not pick a mode solely by name. Clarify whether data is permitted to change, whether changes must be shared with other processes, and what persistence requirements apply.

### 3.2. Offset, length, and mapped region bounds

Mappings typically cover a region starting at an offset with a defined length. Verify:

- Offset is non-negative and within appropriate file bounds.
- Length is non-negative and does not exceed mappable file data.
- Addition of offset + length does not overflow.
- The file is not truncated or resized in a conflicting way while the mapping remains in use.
- Mapping size fits API, JVM, and platform limits.

In write modes, the API may extend the file to accommodate the requested mapping region; contents of newly extended regions should not be assumed to be initialized with business values. Check the contract of the mode and JDK in use, and explicitly initialize metadata/records before allowing readers to access them.

**MappedByteBuffer** inherits **ByteBuffer**'s **int**-typed indexing limits, so a single buffer cannot represent a region larger than its capacity limit. For large files, split into smaller windows/segments, each with its own offset and lifecycle. The modern Foreign Function & Memory API supports **MemorySegment** with **long**-typed sizes, though platform and API limits still apply.

## 4. Mapping does not load the entire file immediately

A common misconception is that calling **map()** reads the entire file into RAM. In practice, mapping primarily sets up the virtual address region and required metadata. Page loading usually occurs on page access, depending on the OS and JVM.

This has several consequences:

- RSS may rise gradually as the application touches more regions of the file.
- Two processes mapping the same file may share resident file-backed pages; individual RSS figures can double-count shared pages.
- PSS apportions shared page cost proportionally across processes mapping those pages.
- The page cache may retain pages after a process stops accessing them, for other processes or subsequent reads to reuse.
- Memory pressure may cause the OS to reclaim page cache or mapping pages; re-accessing them can trigger page faults.

Do not use mapping size as a proxy for RSS. Nor should you look at one process's RSS alone when multiple processes share the same file mapping.

### 4.1. load() and isLoaded()

**MappedByteBuffer.load()** requests the OS to load the mapping's pages into physical memory as far as possible. It can generate I/O and increase the working set, so calling it on a very large file can cause memory pressure.

**isLoaded()** is only a hint regarding whether pages are currently likely resident; the state can change immediately after checking as the OS reclaims or loads pages. Never use this result as a guarantee that the next access will incur no page fault.

If prefetching is needed, perform it only on regions with a controlled working set and measure impact on latency, I/O, and memory headroom.

## 5. Impact on RSS, PSS, and container memory

Memory mapping introduces a distinct memory type to observe separately from Java heap and direct buffers.

| Metric | Meaning | Interpretation for Mapped Files |
|---|---|---|
| VSZ / virtual size | Total virtual address space of the process | Can grow close to the total mapped size |
| RSS | Resident pages currently accounted to the process | Grows as mapped pages are loaded into RAM |
| PSS | Shared resident pages apportioned proportionally | Useful when multiple processes map the same file |
| Heap used | Java objects currently in use on the heap | Does not directly include file-backed mapped pages |
| Direct buffer memory | JVM-managed direct buffer regions | A different off-heap category from file-backed mappings |
| Container memory | Memory accounted to the cgroup/container | May include anonymous memory and file cache depending on accounting |

On Linux, you can inspect per-process mappings in **/proc/<pid>/maps** and per-region RSS/PSS details in **/proc/<pid>/smaps** or **smaps_rollup**. Fields such as **Rss**, **Pss**, **Shared_Clean**, **Private_Dirty**, **Anonymous**, and **FilePmdMapped** help distinguish file-backed and anonymous memory in part.

With cgroup v2, **memory.current** reports the cgroup's current memory usage; **memory.stat** can provide categories such as **anon**, **file**, **file_mapped**, **file_dirty**, and **file_writeback**. Exact accounting and metric fields depend on the kernel. Do not naively sum RSS across multiple processes sharing the same page cache, as physical pages can be double-counted.

### 5.1. Mapped pages can still cause container OOM

The Java heap may still have plenty of space while the container hits its memory limit due to growing file-backed pages, direct memory, native allocations, thread stacks, or anonymous memory. The OS can reclaim part of the page cache, yet not every page can be reclaimed immediately or without cost.

If a mapping has many dirty pages, the OS may need writeback before reusing them. Under high memory pressure, page reclaim and writeback can increase I/O and stretch latency.

Therefore, you cannot conclude a process is safe merely because heap used is below **-Xmx**. Monitor RSS/PSS, cgroup memory, page cache, and dirty/writeback pages alongside heap metrics.

## 6. Reading and writing mappings have different costs

### 6.1. Read-only mapping

With a read-only mapping, the application reads file contents directly through the mapped address range. When a page is not yet resident, the access can trigger a page fault and I/O. Once the page is in the page cache, subsequent accesses can be substantially faster.

For read-heavy, infrequently changing data with good locality, mapping can reduce I/O API calls and leverage the page cache. Yet mapping does not guarantee every read is fast: random access on slow storage can yield high tail latency.

### 6.2. Read-write mapping

With **READ_WRITE**, writing to the mapped region can turn pages dirty. The OS writes dirty pages back to the backing file according to its writeback mechanism. Physical write timing can differ from when the application executes stores.

**MappedByteBuffer.force()** requests changes in the mapping to be written to storage per API semantics. This call can block on I/O and raise latency. It does not create multi-field transactions, does not replace a WAL protocol, and does not automatically ensure data structure consistency on process crash.

If data requires durability or crash consistency, design explicit write formats, update ordering, checksums, versioning, and synchronization mechanisms. Memory-mapped writes do not automatically become atomic transactions.

### 6.3. Copy-on-write mapping

With **PRIVATE**, writing to a mapping creates process-private modifications via copy-on-write. These changes are not used as updates to the original file. When many pages are written, private dirty memory can grow and impact RSS/container memory.

If the goal is updating the file, choose **READ_WRITE** or an appropriate file write API. If the goal is creating a private working view, **PRIVATE** can be useful, though copy-on-write pages must be budgeted.

## 7. Persistence and data synchronization

Memory mapping provides a memory-based way to access files, but does not automatically solve durability, atomicity, and concurrency problems.

### 7.1. Writing data durably

With read-write mappings, call **force()** when needed to request syncing mapped region changes to storage. Final semantics still depend on the filesystem, storage device, and platform. Never interpret **force()** as a database transaction or a guarantee that multiple fields are written atomically together.

If an application needs data guarantees across crashes, design an explicit write protocol. For example, write new data to a separate region, force data in the required order, then update metadata/version or commit markers per designed rules. For critical systems, use a storage engine or database with proven durability mechanisms rather than building transactions out of a few mapping operations.

### 7.2. Concurrent access by multiple threads or processes

If multiple threads read/write a mapping concurrently, define which regions are shared and how they are synchronized. Do not assume multiple writes to related locations automatically exhibit atomicity or desired visibility ordering.

File locks can help coordinate across processes, yet semantics and enforcement depend on the OS/filesystem; on many platforms, file locks are advisory. A process not following the lock protocol can still access the file. Locking a file region does not automatically turn multiple writes into a transaction either.

For shared data, define region ownership, version protocols, appropriate locking or atomic primitives, partial-write detection, and crash recovery.

### 7.3. Avoid resizing files while mappings are active

If one process truncates a file while another retains a mapping, accessing the altered region can have OS-dependent behavior and lead to severe failures. Never rely on uniform cross-platform behavior.

A safer design manages file and mapping lifecycles via a protocol: stop granting new access, wait for active readers/writers to finish, unmap or close scopes, and only then truncate/replace the file. You can use a new file generation and switch metadata/handles once old mappings are no longer in use.

## 8. Mapping lifecycle and cleanup limitations

Mappings are resources with their own lifecycles. Important distinctions:

- Closing **FileChannel** after mapping does not automatically unmap the mapped region.
- With traditional **MappedByteBuffer**, mappings typically persist until the buffer is collected; the traditional Java API provides no universal explicit close/unmap method.
- Waiting for GC to unmap is unsuitable when applications need timely mapping release or repeatedly open/close many large files.
- A live mapping can continue retaining address space and resident pages the OS has not reclaimed yet.
- Never rely on reflection or internal APIs as a portable unmap mechanism; they can vary across JDKs and vendors.

For traditional mappings, bound concurrent mappings, cap file sizes, avoid retaining references to MappedByteBuffer longer than needed, and track open file counts. Understand that closing a channel only frees the channel/descriptor per contract; it does not necessarily end the mapping.

### 8.1. Foreign Function & Memory API with Arena

From JDK 22, the Foreign Function & Memory API is standardized and **FileChannel** has a map overload accepting an **Arena**, returning a **MemorySegment**. Arena provides a clearer scope for mapped memory lifecycle.

Example reading a file region with Arena:

~~~java
import java.io.IOException;
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;
import java.nio.channels.FileChannel;
import java.nio.file.Path;
import java.nio.file.StandardOpenOption;

public final class ScopedMapping {
    public static byte readFirstByte(Path path) throws IOException {
        try (FileChannel channel = FileChannel.open(
                    path, StandardOpenOption.READ);
             Arena arena = Arena.ofConfined()) {

            long size = channel.size();
            if (size == 0) {
                throw new IllegalArgumentException("File is empty");
            }

            MemorySegment segment = channel.map(
                FileChannel.MapMode.READ_ONLY, 0, size, arena);

            return segment.get(ValueLayout.JAVA_BYTE, 0);
        }
    }
}
~~~

Upon exiting try-with-resources, the Arena closes and segments in that scope can no longer be accessed. This makes mapping lifecycles clearer than waiting on GC for traditional MappedByteBuffer.

**Arena.ofConfined()** restricts access to the owning thread. If sharing segments across multiple threads is required, select an appropriate shared arena and synchronize close timing with running operations. Closing an Arena while another thread still accesses the segment invalidates that operation.

The FFM API existed earlier as preview/incubator in some JDKs; the example above requires the standardized API in JDK 22 or later. For older JDKs, verify the exact API and preview status of your version.

## 9. Windowed mapping for large files

For files exceeding a single MappedByteBuffer's limit, or when avoiding holding one huge mapping, split the file into windows. Each window maps a bounded offset and length.

Conceptual example:

~~~java
long fileSize = channel.size();
long windowSize = 256L * 1024 * 1024;

for (long offset = 0; offset < fileSize; offset += windowSize) {
    long length = Math.min(windowSize, fileSize - offset);

    MappedByteBuffer window = channel.map(
        FileChannel.MapMode.READ_ONLY, offset, length);

    // Process records within the current window.
    // Do not retain references to all windows unnecessarily.
}
~~~

This example illustrates region calculation. Production code must handle records spanning two windows, overflow when computing offsets, I/O errors, and lifecycle/unmap policies. If a record can start near the end of one window and finish in the next, carry over the incomplete portion or align windows to record boundaries.

Windowing bounds individual buffer size and helps process data by region with clear locality. With traditional MappedByteBuffer, dropping references to an old window only makes the buffer eligible for GC; it does not guarantee the mapping is unmapped immediately before opening the next window. If deterministic scope-based unmapping per window is needed, consider MemorySegment with Arena on JDK 22 or later. Either way, do not keep references to processed windows in collections or callbacks if no longer needed.

With the FFM API on modern JDKs, you can map segments by offset/length using an Arena and close the scope once processing finishes. Still bound total segment count, working set, and concurrency.

## 10. When is memory mapping appropriate?

Mapping can fit when file data is structured, accessed by offset, heavily read, and has good locality. Typical scenarios:

- Large indexes or dictionaries read frequently.
- Immutable or nearly immutable data segments.
- Log or data files scanned by region.
- Binary data with fixed records or pre-stored offsets.
- Multiple processes sharing file-backed data under an explicit protocol.

Mapping may be a poor fit when:

- Each request reads only small, random amounts from a massive file.
- The working set far exceeds RAM and creates frequent major page faults.
- Processing paths have strict latency targets while page faults/I/O are uncontrolled.
- Files are frequently truncated, replaced, or concurrently written without a protocol.
- Applications need immediate mapping cleanup while stuck on legacy APIs lacking explicit unmap scopes.
- Data requires transactions, durability, or complex crash recovery that raw mappings do not provide.

### 10.1. Comparison with standard buffer read/write

| Criterion | Memory-mapped file | FileChannel read/write with buffers |
|---|---|---|
| Access pattern | Access file regions via memory addresses | Call read/write APIs into buffers |
| Data loading | Demand paging and page cache | I/O transfers data into buffers per operation |
| Random access | Convenient when accessing by offset | Requires managing position or positional reads |
| I/O control | Page faults and writeback coordinated by OS | Application controls timing and operation sizes more explicitly |
| Lifecycle | Mapping has its own lifecycle | Buffers and channels can be closed/managed more explicitly |
| Memory | File-backed pages and address space | Heap/direct buffers managed by the application |
| Latency | Unexpected page faults possible | I/O can still be slow, yet operation boundaries are clearer |
| Process sharing | Can share mappings per OS semantics | Usually requires separate IPC or file I/O mechanisms |

Neither approach is universally faster. Mapping can cut API call or copy overhead in certain workloads, yet page faults, TLB pressure, cache misses, storage latency, and mapping management also carry cost. Benchmark with realistic file sizes, access patterns, and concurrency.

### 10.2. Mapping does not mean end-to-end zero-copy

Accessing a memory-mapped file does not automatically eliminate all copies. Applications may still copy bytes into arrays, decode into Strings, parse into objects, or serialize into other buffers. The network stack and downstream libraries may also perform copies.

If reducing copies is the goal, analyze the entire pipeline and measure actual allocations/copies. Never conclude zero-copy merely from using memory mapping.

## 11. Measuring the impact of mapping

A benchmark should record concurrently:

| Category | Metrics |
|---|---|
| Mapping | Total bytes mapped, mapping count, mapping age, and accessed regions |
| Process memory | VSZ, RSS, PSS, shared/private pages |
| Container | memory.current, memory.stat, memory.events, and memory limit |
| Page faults | Minor/major fault rates, fault latency if supported by tools |
| I/O | Read bytes, write bytes, IOPS, storage latency, and writeback |
| CPU | Process CPU, system CPU, page fault handling, and throttling |
| Application | Throughput, p50/p95/p99, timeouts, and error rates |
| Files | File sizes, file generations, descriptor counts, and open state |

### 11.1. Linux process metrics

On Linux, common sources include:

- **/proc/<pid>/maps:** list of memory-mapped regions and associated files.
- **/proc/<pid>/smaps:** per-mapping details such as Size, Rss, Pss, Shared/Private, and dirty pages.
- **/proc/<pid>/smaps_rollup:** aggregated resident summary of the process.
- **/proc/<pid>/stat** and system tools: per-process page fault and CPU statistics.
- Cgroup v2 **memory.current**, **memory.stat**, **memory.events**: container memory accounting and events.

These are Linux-specific interfaces. On Windows or other operating systems, use equivalent tools such as process working set, mapped file views, and system memory counters.

### 11.2. Checking page faults and storage I/O

If latency spikes after enabling mapping, determine whether major page faults or storage I/O sit on the request path. Use OS profiling tools, performance counters, or tracing to observe faults and I/O. Distinguish initial-access faults from recurring faults caused by working set eviction.

A benchmark run only a second time may benefit from a warm page cache and look better than the first run. Reports must state clearly whether cold-cache or warm-cache was measured. If production experiences both states, test both.

## 12. Investigation example: low heap yet rising RSS

A service maps several index files. Heap used fluctuates steadily around 500 MiB, while RSS climbs from 1.2 GiB to 3.0 GiB as read traffic expands across more data regions. Container memory nears its limit and shows signs of reclaim.

Investigation procedure:

1. Check total mapped size and which files are currently mapped.
2. Compare RSS/PSS per region in **smaps** to locate mappings with large resident pages.
3. Cross-reference **memory.stat** for file-backed memory, anonymous memory, and dirty/writeback pages.
4. Inspect page faults and storage I/O over time.
5. Determine whether the workload expanded its working set or old mappings are not being terminated.
6. Inspect channels, MappedByteBuffer references, and scopes/arenas if using FFM.
7. Reduce concurrent mappings or use windowing if appropriate; establish clear lifecycles and retest.
8. Run soak tests to verify RSS and container memory stabilize across multiple cycles.

In this situation, increasing **-Xmx** does not address the root cause because the heap is not the main growing region. You must manage file-backed pages, working sets, mapping lifetimes, and the overall container memory budget.

## 13. Memory budgeting for memory-mapped files

When budgeting, do not treat total mapped file size as expected RSS, yet do not ignore mappings just because "they are not on the heap."

The process budget can be partitioned as:

\[
M_{process} \approx M_{heap} + M_{metaspace/code} + M_{stacks}
+ M_{direct/native} + M_{mapped\ resident} + M_{other}
\]

This is a conceptual model; RSS/PSS and cgroup accounting may count shared/file-backed pages differently, so do not mechanically sum metrics from multiple sources.

For mappings, estimate:

- Total mapped virtual address space.
- Resident working set under normal load and bursts.
- Proportion of private dirty pages from copy-on-write or mapping writes.
- Page cache and file-backed memory charged to the cgroup.
- Concurrent mapping count and mapping retention duration.
- Headroom for heap, native allocations, thread stacks, and I/O buffers.

For example, an application maps 50 GiB of index files yet touches only a 2 GiB working set under normal conditions. Mapping RSS can be far below 50 GiB. If a new query burst expands the working set to 15 GiB, memory pressure can shift dramatically even though mapped size did not change.

Test both representative workloads and working-set expansion workloads. If the working set exceeds the memory budget, partition data, window mappings, cap concurrency, or change storage strategy.

## 14. Common design mistakes

- **Treating mapping size as RSS:** virtual address space and resident pages are distinct concepts.
- **Assuming map loads the entire file into RAM:** demand paging typically loads pages on demand.
- **Looking only at the heap:** mapped files, page cache, and native memory can OOM containers even with low heap.
- **Closing a channel and thinking the mapping is unmapped:** MappedByteBuffer has its own lifecycle.
- **Keeping MappedByteBuffer in unbounded caches:** mappings and references can persist longer than intended.
- **Calling load() across entire large files:** can abruptly spike working set and memory pressure.
- **Ignoring major page faults:** random access can introduce high tail latency.
- **Using PRIVATE while expecting writes to hit the original file:** copy-on-write is not a file-update mode.
- **Using force() like a transaction:** force does not provide atomicity or crash recovery protocols.
- **Truncating files while other processes still map them:** behavior varies by platform and can cause severe failures.
- **Assuming mapping is always zero-copy:** applications may still make copies in subsequent layers.
- **Summing RSS across processes sharing mappings:** double-counts physical pages; PSS is better suited for apportionment.
- **Lacking ownership and unmap policies:** mapping counts, descriptors, or resident regions can grow over time.

## 15. Operations checklist

- [ ] Clearly defined file, offset, length, and MapMode for each mapping.
- [ ] Verified overflow checks, file sizes, and API limits.
- [ ] Measured VSZ, RSS/PSS, page faults, I/O, and container memory.
- [ ] Identified workload working set and locality.
- [ ] Distinguished cold-cache and warm-cache in benchmarks.
- [ ] Avoided calling load() or prefetching whole files without measuring memory headroom.
- [ ] Used force() when requesting writeback while understanding durability limits.
- [ ] Established synchronization protocols across threads/processes sharing mappings.
- [ ] Never truncates/replaces files while mappings remain in use.
- [ ] Managed mapping lifecycles; understood closing channels does not unmap MappedByteBuffer.
- [ ] Considered Arena/MemorySegment on JDK 22+ when explicit cleanup scopes are needed.
- [ ] Capped concurrent mappings and considered windowing for large files.
- [ ] Validated with soak/burst tests and monitored OOM/container memory.

## 16. Application principles

- Memory mapping maps a file into virtual address space; it does not load the entire file into RAM immediately.
- Working set, page faults, page cache, and dirty pages drive most of the actual memory/I/O impact.
- Distinguish VSZ, RSS, PSS, heap, and container memory.
- File-backed pages can still contribute to memory pressure and container OOMs.
- Choose READ_ONLY, READ_WRITE, or PRIVATE according to data and persistence semantics.
- Mappings have their own lifecycles; closing FileChannel does not mean unmapping MappedByteBuffer.
- Use Arena/MemorySegment when appropriate on modern JDKs and explicit cleanup scopes are needed.
- Design synchronization, writeback, and crash recovery separately; memory mapping does not automatically provide transactions.
- Benchmark with production-like access patterns, working sets, cache states, and concurrency.
- Manage mappings with ownership, count limits, windowing, and telemetry.

Memory-mapped files allow accessing file data via memory and leveraging the OS paging/page cache mechanism. Understanding the differences between virtual mappings, resident pages, page cache, and heap enables operators to forecast RSS/container memory impact accurately, spot latency-inducing page faults, and design mapping lifecycles suited to runtime applications.
