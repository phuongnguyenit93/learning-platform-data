# Memory-Mapped Files and Their Relationship to the Operating System Cache

## Learning Objectives

In the **Memory Layout** chapter of **RUNTIME_FUNDAMENTALS — Understanding Runtime Independent of Programming Language**, this lesson enables you to:

1. Explain how a file is mapped into a program's address space and how data pages are brought into memory when needed.
2. Distinguish **file mapping**, the **operating system page cache**, application/library-managed buffers, and resident physical memory.
3. Compare accessing files via ordinary read/write APIs with accessing them via mapped memory regions.
4. Understand page faults, read-ahead, dirty pages, writeback, and the role of caching in I/O performance.
5. Distinguish shared and private mappings, visibility of changes across processes, and mechanisms ensuring durable storage persistence.
6. Choose appropriate measurements and synchronization/flush mechanisms when building or investigating programs using file mapping.

> **Scope:** Runtime in this module means the execution environment of **programs and software in general**, not tied to any single programming language. This lesson uses an OS model with virtual memory and a page cache as a common example. Embedded systems, filesystems, storage devices, operating systems, and specific APIs may implement things differently.

## 1. What Is a Memory-Mapped File?

A **memory-mapped file** is a mechanism that establishes a virtual address region whose contents are tied to a portion of a file. Once mapped, the program can access data via addresses within that region instead of issuing a separate read call for each data slice.

Conceptual example:

~~~text
File on storage system
    |
    | request mapping a region or slice of the file
    v
Process virtual address region
    |
    | read/write at corresponding address
    v
Pages are brought into memory per OS mechanisms
~~~

Important point: **mapping does not mean the entire file is immediately read into RAM**. The operating system typically sets up the mapping descriptor first; data pages may only be loaded when the program accesses them. A page may already reside in the page cache from a prior operation, or require reading from the storage device upon an appropriate page fault.

File mapping is often useful when:

- Randomly accessing different regions of a large file.
- Multiple processes need to see the same shared data region.
- Working with file-based data structures via addresses and offsets.
- Letting the OS manage page loading, page sharing, and memory reclamation.
- Leveraging the page cache instead of building a separate custom caching layer.

File mapping does not automatically make every operation faster. It changes how the program accesses data and how I/O errors surface; effectiveness depends on access patterns, data size, page cache, RAM capacity, storage devices, and synchronization.

## 2. Virtual Address Space and Memory Pages

In systems with virtual memory, programs see **virtual addresses**. The OS and hardware manage mapping those addresses to physical pages, cached pages, or other data sources.

Terms to distinguish:

| Concept | Meaning | What not to infer |
| --- | --- | --- |
| **Virtual address range** | Address range reserved or mapped for the process | Does not mean the entire range already occupies physical RAM |
| **Page** | Unit of memory management/mapping/protection under paging | Does not necessarily match file or device block size |
| **Page table** | Structure helping hardware/OS translate virtual addresses to mapping state | Not a data copy of the file |
| **Page cache** | Kernel cache storing file page contents to reduce device reads | Not a private buffer of each application |
| **Resident page** | Page currently present in physical memory per system state | Does not guarantee the page stays in RAM forever |
| **Page fault** | Event when accessing a page without an active mapping or needing permission/state handling | Not every page fault must read from disk |

Page size is typically determined by architecture and OS; there can be regular pages and huge pages. Offsets or mapping lengths sometimes must align with platform granularity. Programs should query APIs for actual page size or granularity instead of assuming.

### Conceptual Mapping Model

~~~mermaid
flowchart TB
    A["File on storage device"] --> B["Page cache / OS page-loading mechanism"]
    B --> C["Map pages into Process A address space"]
    B --> D["Map pages into Process B address space"]
    C --> E["CPU accesses A's virtual addresses"]
    D --> F["CPU accesses B's virtual addresses"]
~~~

The diagram illustrates sharing file-backed page contents. Specific rules for the page cache, physical pages, mappings, and sharing depend on the OS; do not view each arrow as a data copy.

## 3. What Is the Operating System Page Cache?

The **page cache** is a caching mechanism managed by the operating system for file contents. When reading a file via ordinary I/O APIs or memory mapping, the OS can reuse pages already in the cache to avoid re-reading data from the device.

Goals of the page cache:

- Reduce the number of accesses to storage devices.
- Utilize available RAM to keep recently used or likely-to-be-reused data.
- Support read-ahead when the OS predicts the program will keep reading sequentially.
- Batch small writes into more efficient writes to the filesystem/device.
- Share file-backed contents across processes where appropriate.

The page cache is an **OS cache**, not a logical cache created by the application. It can be reclaimed when the system needs RAM; unpersisted contents may need writeback before pages can be freed.

### Three Easily Confused Types of Buffers/Caches

| Buffer type | Who manages it? | Example | Can data duplicate other layers? |
| --- | --- | --- | --- |
| **Application buffer** | Application | Byte array read before parsing | Can hold a copy of data already in the page cache |
| **Library/runtime buffer** | Library or runtime | Buffers of I/O APIs, streams, parsers | Can hold data already cached by the OS |
| **OS page cache** | Kernel/operating system | Cached file content pages | Can serve both ordinary read/write and file mapping |

For instance, an application calling buffered read functions may create multiple layers: the library reads into its buffer, the kernel retrieves data from the page cache or device, and the application processes that buffer. With file mapping, the program accesses an address region and the OS handles corresponding pages; the application does not necessarily need an extra copy buffer.

However, **you cannot assert every read API makes exactly one copy** or every file mapping involves zero copies. That depends on the API, kernel, device, access permissions, architecture, and specific data path.

## 4. File Mapping vs. Buffered I/O: How Do They Differ?

Two common access approaches:

### Reading/Writing via Ordinary APIs

The program requests a read or write operation; the API transfers data between the program/library buffer and the filesystem. The OS may still use the page cache.

~~~text
Application buffer
    <--- data copy / I/O result --->
Kernel I/O + page cache
    <--- read/write when needed --->
Storage device
~~~

### Accessing via Memory Mapping

The program accesses the mapped address region. When needed, the CPU raises a page fault; the OS sets up page state and can fetch contents from the page cache or device.

~~~text
CPU accesses address in mapped region
    -> page table / permission check
    -> page already in RAM or raises page fault
    -> OS fetches/maps appropriate page
    -> program continues access
~~~

### Comparison Table

| Criterion | Buffered I/O | Memory-mapped file |
| --- | --- | --- |
| Access interface | Call read/write APIs, receive data into buffer | Access addresses and offsets in mapped region |
| How data is obtained | Kernel performs I/O and may use page cache; data returned to buffer | Pages are mapped/loaded via virtual memory mechanisms on access |
| Potential overhead | System calls, copying between kernel and user buffers, buffer management | Page faults, setting up mappings, address-space management, page sync |
| Random access | Needs seek/read or suitable I/O mechanism | Can access offsets directly via addresses |
| Sequential access | Can leverage buffering and read-ahead | Can also leverage page cache/read-ahead; behavior varies by OS |
| Data size control | Application actively chooses buffer and read amount | Mapping has a length; actual pages may load on demand |
| Inter-process sharing | Must read/write, use IPC, or use another sharing mechanism | Shared mapping can let processes view the same data region |
| Error handling | Many errors returned via I/O API status codes | Certain page-access errors may surface as signals/exceptions or system errors |
| Data durability | Must use appropriate flush/sync mechanisms | Also requires syncing mapping and ensuring storage per platform contract |

There is no rule that "mapping is always faster than buffered I/O." If a program reads only a small slice of a file, a large mapping can complicate address-space management; if reading sequentially, buffered I/O can perform very well thanks to read-ahead. Benchmark on real workloads.

## 5. Page Faults: When Accessing an Unready Page

When a program reads or writes an address within a mapped region, hardware checks the page table and access permissions. If the page lacks an appropriate mapping, the system raises a **page fault** for the kernel to handle.

Several cases:

- File-backed page already in the page cache but not yet mapped into the process: the kernel can set up the mapping without reading the device.
- Page not yet in the page cache: the kernel may need to read data from the filesystem/device, causing I/O and higher latency.
- Write access to a copy-on-write page: the kernel may create a private page copy before allowing the write.
- Access violating permissions or invalid address region: may result in an access error instead of loading data.

Thus, not every page fault is a "disk read." Some page faults are resolved wholly in RAM; others require I/O; others are unrecoverable errors under the program's contract.

### Minor and Major Faults

On some operating systems, statistics distinguish:

- **Minor/soft fault:** handled without reading data from a storage device, e.g., page already in the page cache or needing a mapping update.
- **Major/hard fault:** requires I/O to retrieve the page from a storage source.

Names and counting depend on the OS. Do not directly compare page fault counts across platforms without understanding metric definitions.

### Page Access Timeline

~~~mermaid
sequenceDiagram
    participant A as Application
    participant CPU as CPU/MMU
    participant K as Kernel
    participant C as Page cache
    participant D as Device
    A->>CPU: Read address in mapping
    CPU->>CPU: Check page table
    CPU-->>K: Page fault if page not ready
    K->>C: Look up page in cache
    alt Page already in cache
        C-->>K: Page contents
    else Cache miss
        K->>D: Request data read
        D-->>C: Page read into cache
        C-->>K: Page contents
    end
    K->>CPU: Set up mapping/permissions
    CPU-->>A: Resume access instruction
~~~

This diagram only depicts one common path. The kernel may use readahead, asynchronous I/O, multi-tier caches, or other mechanisms; not every access proceeds strictly sequentially as drawn.

## 6. Read-Ahead and Access Patterns

When the OS notices a program reading consecutive pages, it may predict subsequent pages will be used and preload them. This is **read-ahead**.

| Access pattern | Opportunity to use read-ahead | Risks |
| --- | --- | --- |
| Sequential from start to end | High, because next pages are predictable | Preloading unused data if the program stops early |
| Random across a large region | Harder to predict | Cache churn and frequent page-fault waits |
| Repeated on a small region | Pages can stay in cache | Other workloads may evict pages from cache |
| Multiple processes reading together | Can share file-backed pages in cache | Memory contention, permissions, and cache state |

Applications can provide access-pattern hints on some platforms, though hints are not guarantees. The OS still decides how to act based on system state.

## 7. Shared Mapping and Private Mapping

File mappings typically have shared or private modes. Specific API names and semantics vary across OSes, yet the conceptual distinction is crucial:

| Mapping type | Common meaning | Visible to other processes? | Written back to original file? |
| --- | --- | --- | --- |
| **Shared mapping** | Mappings of the same file-backed region can share changes per OS mechanisms | Can be visible if mappings and synchronization are configured properly | Can be written back to the file per permissions and API |
| **Private / copy-on-write mapping** | Process gets a private region; writing to a page creates a private copy when needed | Normally those private changes are not visible | Normally private changes are not written back to the original file |

### Two-Process Example

~~~mermaid
flowchart TB
    F["Data file"]
    F --> C["Page cache / file-backed pages"]
    C --> A["Process A Shared mapping"]
    C --> B["Process B Shared mapping"]
    A --> X["A writes to shared region"]
    X -. "changes can be observed by B" .-> B
~~~

The diagram illustrates a shared mapping region. For safe concurrent access, both processes still need proper synchronization protocols. Sharing pages does not automatically provide locks, transactions, or data structure consistency.

### A Private Mapping Is Not a Full Copy Upfront

With copy-on-write, many pages can initially reference shared or file-backed contents. When a process writes to a page, the OS creates a private copy for that process. Thus, a private mapping can save memory while read-only, while costs rise upon writing.

Do not conclude a private mapping "bypasses the page cache." It can still fetch initial contents from the page cache; the main difference lies in how write modifications are handled and shared.

## 8. Dirty Pages and Writeback

When a program modifies data in a shared mapping, the corresponding page can become a **dirty page**. That means contents in memory differ from the version stored on the device; the OS must write them back via writeback mechanisms.

Some systems flush dirty pages asynchronously on a schedule or under memory pressure. Consequently:

- A write via mapping can complete before data is written to the device.
- Another process may see the new data in cache before it is durable.
- If the system crashes before writeback, unsynced data may be lost.
- Closing the mapping does not necessarily guarantee data is durably stored.

### Dirty Page Lifecycle

~~~mermaid
flowchart TD
    A["File-backed page loaded/mapped"] --> B["Application writes to shared mapping"]
    B --> C["Page becomes dirty"]
    C --> D{"OS decides writeback"}
    D -->|Not yet| C
    D -->|Yes| E["Write data via filesystem"]
    E --> F["Device / device cache"]
    F --> G["Page marked clean per OS mechanism"]
~~~

This is a conceptual model. Filesystems, journals, writeback, device caches, and hardware can make exact sequences more complex.

### Synchronization and Data Durability

Distinguish three levels:

1. **Change in process memory:** write instruction updated the data visible to the program.
2. **Change shared/pushed to filesystem:** data has been synced per mapping mechanism or file API; other processes can see the content.
3. **Data durable across power/system failure:** must satisfy synchronization contracts of the filesystem, kernel, device, and hardware.

A mapping flush API can ask the OS to push changes to the filesystem, yet **not every flush API guarantees the entire storage stack has written durably**. For example:

- On POSIX, `msync` with the `MS_SYNC` flag requests syncing mapped-region changes per system rules; if file data/metadata durability is required, `fsync` or mechanisms fitting the filesystem and device may still be needed.
- On Windows, `FlushViewOfFile` flushes view changes per API contract; for stronger file-data durability guarantees, combining with `FlushFileBuffers` on the file handle is typically needed.
- Filesystems and devices have their own caches; final durability depends on them honoring flush/barrier commands and platform contracts.

Do not use the phrase **"finished writing"** without specifying which level is meant. State clearly whether the requirement is visibility across processes, acceptance by the filesystem, or surviving power loss.

## 9. How Do OS Buffers and Application Buffers Interact?

Example of reading the same file two ways:

~~~text
Buffered I/O path:
  application calls read
      -> kernel checks page cache
      -> on cache miss, reads device
      -> copies data into application buffer

Memory mapping path:
  application accesses mapped address
      -> page fault if page not ready
      -> kernel checks page cache
      -> on cache miss, reads device
      -> maps page so CPU resumes access
~~~

In both cases, the **page cache can serve as the shared intermediary**. Thus, reading via ordinary APIs does not mean bypassing the cache; memory mapping also does not mean data is read directly from the device into CPU registers.

### Should You Add an Application Cache?

An application cache can be useful if:

- You need to retain decoded or parsed results instead of re-reading/re-parsing.
- Data is transformed according to business logic.
- You want explicit control over expiration, versioning, or synchronization policies.
- You need an in-memory access structure faster than the on-disk format.

However, an extra cache can create data copies, raise RAM usage, complicate invalidation, and introduce stale state. If the page cache already holds the data and the program only needs to re-read bytes, an application cache may not bring commensurate benefit.

## 10. Does File Mapping Share Data Across Processes?

A shared mapping can serve as an inter-process memory-sharing mechanism, provided its scope is clear:

- Processes must map the same file/shared object region under compatible rules.
- Access permissions must allow expected reads/writes.
- Data layout must remain stable across processes: sizes, alignment, byte order, structure versions, and change handling.
- Synchronization is needed when multiple parties read/write concurrently.
- Rules must handle a process dying mid-update.

Do not store process A's raw virtual pointers directly in a file expecting process B to use them: the same file mapping can appear at **different virtual addresses** in each process. Shared data should use relative offsets or suitable identifiers instead of absolute pointers, unless platform and design guarantee identical addresses.

### Offset-Based Structure Example

~~~text
Header:
  version
  total_size
  offset_to_records
  record_count

Records:
  ...
~~~

Process B computes a record's address from **mapping B's base address + offset**, not the virtual address process A used. This lets the structure be mapped at different addresses.

## 11. Errors and Limitations to Watch For

### Accessing Beyond File Size

If a program maps a region larger than existing file data or the file is truncated after mapping, accessing certain offsets can trigger page faults or platform-dependent exceptions. On some POSIX systems, accessing pages past EOF can generate **SIGBUS**. Never assume every offset in a mapped address range always has valid backing data.

### File Modified Externally

Another process can write to or truncate the file while the mapping is active. Observed behavior and consistency depend on the filesystem, mapping mode, and API. Applications need locking/versioning protocols or snapshots if data changes concurrently.

### I/O Errors Surfacing During Memory Access

With buffered I/O, errors are typically returned via read/write call results. With file mapping, certain page-loading or file-access errors can surface as signals/exceptions when the program touches an address. This makes mapping error handling different from an ordinary file-read loop.

### Not Every File Fits Mapping

- Very small files read once: buffered I/O can be simpler.
- Frequently resizing files: mapping requires handling length and state changes.
- Untrusted files or complex structures: verify offsets, lengths, and versions before access.
- Huge files: manage windowed mappings if address space or system limits are insufficient.
- Network files or special filesystems: semantics, errors, and performance may differ from local filesystems.

## 12. When Should You Use Memory Mapping?

| Need | Memory mapping may fit when | Consider buffered I/O when |
| --- | --- | --- |
| Reading large data, random access | Want offset-based access and page cache reuse | Reading only a few small chunks; can use pread/seek-read |
| Multiple processes sharing data | Need a shared mapping with a clear sync protocol | Can use IPC/message passing or a data service |
| Read-only data, repeated access | Want mapped contents without separate copy buffers | Want clear limits on read size or streaming |
| Writing data requiring durability | Can design careful OS-specific flush/sync | Want explicit API write-error handling and chunked control |
| Continuously changing files | Can manage complex mapping, versioning, and sync | Buffered I/O may be simpler and easier with changing sizes |

There is no universal answer for every workload. Test with real access patterns and measure page faults, cache hits, I/O, CPU, memory footprint, and latency.

## 13. Measurement and Diagnosis

When an application reads files slowly or RAM usage rises, separate the quantities:

| Metric | What does it show? | Insufficient to conclude |
| --- | --- | --- |
| **Mapped virtual size** | Size of mapped address region | Not physical RAM currently used |
| **RSS / resident memory** | Pages currently resident per OS accounting | Does not contain only file mapping data; includes heap, stack, libraries |
| **Page faults** | Accesses needing OS page-state handling | Not all are disk reads |
| **Major faults / storage reads** | May reflect accesses requiring I/O for pages | Not necessarily all application I/O |
| **Dirty pages / writeback** | Modified data and writeback activity | Does not prove data is durable |
| **Page cache hit/miss** | Ability to serve contents from cache | Must understand OS metrics and scope |
| **Application buffer size** | RAM held by application/library | Does not cover page cache or memory mappings |
| **Latency p95/p99** | Tail latency of operations/paths | Must place timers well to separate faults, I/O, and processing |

### Investigation Procedure

1. Identify the read/write path: buffered I/O, mapping, direct I/O, or mixed.
2. Record file size, offset range, sequential/random access pattern, and process count.
3. Measure time before/after mapping, first page access, and repeated accesses.
4. Correlate minor/major faults, page cache, device reads/writes, and RAM usage.
5. Check whether the application also keeps extra copies in heap/buffers.
6. If writing, monitor dirty pages, flush/sync, writeback, and durability conditions.
7. Test the same workload under warm-cache and cold-cache states if environment allows; never drop caches on production machines just to benchmark.
8. Compare buffered I/O and mapping on the same data, conditions, and sync requirements.

## 14. Analysis Examples

### Example A — Large Read-Only File, Offset-Based Access

An application queries a large lookup table. Data does not change at runtime, and each request needs records at varying locations.

File mapping can fit well because the app computes offsets and accesses data regions directly. Frequently accessed pages stay in the page cache; rarely used pages load on demand.

**What to measure:** major/minor faults, first-access latency, post-warmup hit rate, and RSS. If each record must be decoded into a large object, a decoded application cache might still be needed.

### Example B — Sequential Log File Reading

An application reads a log sequentially once from start to finish. Buffered I/O can effectively leverage buffers and read-ahead; mapping can also work well yet requires handling page faults and region lengths.

**Do not choose mapping merely to avoid multiple `read` calls.** Buffer sizing, read-ahead, and streaming APIs may perform better with less complexity.

### Example C — Two Processes Updating a Shared Index

Processes A and B both map an index file via shared mapping. A updates a record while B reads.

Without locks, sequence numbers, versions, or proper atomic mechanisms, B can observe half-updated state. Sharing contents via the page cache does not guarantee record or transaction atomicity.

**What to design:** record format, locking rules, commit markers/versions, crash recovery, and flush mechanisms matching durability needs.

### Example D — Fast Mapping Yet Rising Resident Memory

An application maps a 20 GB file while touching only a slice. Virtual address range may be near 20 GB while RSS stays much lower. As the workload touches more regions, resident pages can grow; the OS can reclaim pages when needed.

**Do not conclude mapping consumed 20 GB of RAM upfront.** Distinguish virtual size, RSS, page cache, and application-retained private data.

## 15. Distinguishing File Mapping from Device Memory-Mapped I/O

Two similarly named terms with different purposes:

- **Memory-mapped file:** an address region backed by file contents in a filesystem; page cache and writeback are typically involved.
- **Memory-mapped I/O (MMIO):** CPU addresses used to access device registers or device regions; reads/writes can cause hardware side effects and follow distinct volatile, ordering, and memory-barrier rules.

Do not apply file page-cache explanations to MMIO. Accessing device register regions is not reading a regular file and can trigger side effects the instant a load/store instruction occurs.

## 16. Practical Principles

1. **Separate three memory layers:** application buffers, OS page cache, and resident physical RAM.
2. **Do not treat mapping as loading everything:** the address region can be set up before all data pages load.
3. **Measure both first access and repeated access:** page faults and cache state alter latency.
4. **Choose shared/private intentionally:** private copy-on-write is not a way to write changes back to the original file.
5. **Synchronize shared data:** mapping does not automatically provide locks or transactions.
6. **Specify durability level:** modified in RAM, synced to the filesystem, and confirmed durable by the device are distinct states.
7. **Check bounds and file changes:** handle EOF, truncation, file size, and I/O errors during mapping access.
8. **Benchmark fairly:** compare buffered I/O and mapping on the same workload, cache state, and sync requirements.

## 17. Self-Check Exercises

**Question 1.** After mapping a 10 GB file, can we conclude the process is using 10 GB of physical RAM?

**Suggested answer:** No. Mapping creates a virtual address region; physical pages may be loaded only on access. Inspect RSS, page cache, and page states.

**Question 2.** Does buffered I/O use the operating system's page cache?

**Suggested answer:** Typically yes on systems with a page cache; ordinary read/write and file mapping can both leverage that cache. Library buffering APIs are another buffer layer.

**Question 3.** Does every page fault read data from disk?

**Suggested answer:** No. The page may already be in the page cache, only needing a mapping setup or copy-on-write handling. Only some faults require storage I/O.

**Question 4.** Does writing to a private mapping guarantee changes are saved to the original file?

**Suggested answer:** No. Private mappings typically use copy-on-write; changes belong to the process's private region and are not written back to the original file under normal semantics.

**Question 5.** Do two processes using a shared mapping automatically avoid race conditions?

**Suggested answer:** No. Sharing pages provides no locks, transactions, or atomicity guarantees for data structures. Synchronization protocols are required.

**Question 6.** If a dirty page is already visible to another process, does that guarantee the data survives power loss?

**Suggested answer:** No. Visibility in cache differs from writeback and durability. Use sync/flush mechanisms matching the OS, filesystem, and device.

**Question 7.** Why can accessing an offset after a file is truncated cause an error even though the mapping still exists?

**Suggested answer:** Mapping does not guarantee file contents still exist at every offset. When the corresponding page no longer has valid data, the OS may raise a page error or platform exception.

**Question 8.** When might buffered I/O fit better than memory mapping?

**Suggested answer:** When reading a small slice, sequential streaming, needing explicit data-volume control and API error handling, or when mapping adds unnecessary complexity.

## 18. Key Takeaways

A **memory-mapped file** binds a virtual address region to file contents; pages can be loaded on demand and leverage the OS **page cache**. Buffered I/O also typically uses the page cache, though it may move data through kernel, library, or application buffers. Thus, mapping does not mean reading the whole file into RAM, and buffered I/O does not mean bypassing cache.

For writable mappings, distinguish shared vs. private, dirty pages vs. writeback, change visibility vs. data durability. To pick the right mechanism, evaluate access patterns, page faults, memory footprint, inter-process synchronization, and durability contracts. **Pages resident in memory or visible to another process do not yet mean the data is durable on the storage device.**
