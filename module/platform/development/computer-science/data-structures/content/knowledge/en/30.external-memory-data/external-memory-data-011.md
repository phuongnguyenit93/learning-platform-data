# Memory-Mapped Files and Costs That Do Not Disappear

Memory-mapped files (often called `mmap`) allow a program to access file contents through a region of virtual addresses as if the data lived in memory. This lets programs work with large files using pointer or slice reads and writes, while allowing multiple processes to share data pages of the same file.

However, memory mapping does not turn a disk into RAM and does not make I/O costs vanish. When a program touches a page not yet in RAM, the operating system may have to handle a page fault, read the page from storage, and update page tables. On writes, dirty pages still must be written back to the file under OS policies. Performance still depends on access patterns, the page cache, available memory, storage devices, and synchronization mechanisms.

This lesson belongs to the **COMPUTER_SCIENCE_DATA_STRUCTURES** module. The module builds foundations in arrays, linked lists, stacks, queues, hash tables, trees, heaps, and graphs, while developing skills to read invariants and evaluate time and space complexity to select appropriate structures. Memory mapping extends that perspective to external-memory data: structures can be accessed by address, yet page costs, I/O, and consistency must still be accounted for in design.

## 1. How Does Memory Mapping Work?

Normally, to read a file, a program calls an API to read data into an application-managed buffer. With memory mapping, the program asks the OS to map a region of the file into the process's virtual address space. Afterward, the program reads or writes addresses within that region.

High-level flow:

~~~text
File on storage device
          |
          v
      Page cache
          |
          v
Map pages into process virtual addresses
          |
          v
Load / store via pointers or slices
~~~

The mapping is usually set up across a virtual address range before the whole file is brought into RAM. The OS loads pages on demand or via read-ahead. Thus, a very large file region can be mapped without loading every byte at the time of the mapping call.

### 1.1. Virtual Addresses Are Not Physical Addresses

Pointers received by the program are virtual addresses. The OS page tables and MMU hardware translate virtual pages to physical pages or determine that a page is not yet resident in RAM.

When accessing an address:

1. The CPU checks the TLB for a recent page translation.
2. If absent from the TLB, hardware or OS walks the page table.
3. If the page is present and permissions are valid, the access proceeds.
4. If the page is not present, the CPU raises a page fault for the OS to handle.

A page fault does not always require a disk read. The page might already sit in the page cache or be backed by another memory mapping. Yet for a file page absent from RAM, the OS usually must initiate I/O to fetch data from the file.

### 1.2. Demand Paging

With demand paging, pages are loaded on first access. A program reading only a small fraction of a file may bring only those corresponding pages into RAM. If the program scans the whole file, eventually most pages may be read.

Demand paging avoids loading unused data, yet the first touch on a page can be much slower than subsequent accesses once the page is in RAM. Latency depends on the page cache, storage device, system load, and whether the OS performs asynchronous read-ahead.

## 2. Page Faults and Resulting Costs

A page fault occurs when the CPU accesses a page whose current mapping cannot satisfy the operation. The OS checks the cause and handles it or raises an error. For mapped files, we distinguish:

- **Minor fault:** requires updating mappings or allocating pages without reading data from storage. For instance, the page is already in the page cache but not yet mapped into the process's page table.
- **Major fault:** requires waiting for I/O to fetch page contents from storage.
- **Invalid access fault:** address lies outside the mapped region or violates permissions; the process may receive a signal or exception such as SIGSEGV.

Exact names and counters vary across operating systems. What matters is not lumping all page faults into a single cost.

### 2.1. Cost of First Access

Suppose a file is 10 GiB yet a program reads only a small region. Mapping the file region can be fast because the OS mainly sets up mapping metadata. When the program touches the first page, a fault and I/O can occur. Subsequent pages may be fetched ahead via readahead.

Therefore, the time spent calling the mapping function does not reflect the actual time to read data. A benchmark measuring only the mapping call can show tiny numbers while ignoring all the costs incurred when touching pages.

### 2.2. Cost Under RAM Pressure

The page cache uses RAM to retain read file pages. Under memory pressure, the OS can reclaim clean pages since they can be re-read from the file. Dirty pages must be written out before they can be safely reused.

If a program accesses a set of pages larger than available memory and repeatedly revisits evicted pages, it can trigger many major faults and repeated I/Os. Performance can plummet even though the program merely uses ordinary array-read syntax.

### 2.3. TLB and Page Tables

Beyond I/O, mapping incurs address-translation overhead. Touching many pages can cause TLB misses; the OS must maintain page tables and metadata for mapped regions. For huge datasets, page and mapping counts can be substantial.

Huge pages can cut page-table entries and TLB misses in some workloads, yet require suitable alignment, allocation, and OS policies. Do not assume huge pages always help: they can raise memory waste or reduce flexibility when accessing only small regions.

## 3. Mapping a File Does Not Mean Loading the Whole File

A common misconception is thinking an `mmap` call reads the entire file into RAM. In reality, the OS usually establishes the address mapping first, while page loading occurs on access or via readahead.

| Phase | What can happen | Costs to count |
|---|---|---|
| Open file | Check permissions, metadata, and handles | System call, filesystem lookup |
| Create mapping | Create virtual address range and mapping metadata | System call, page table metadata |
| First page access | Page fault, page cache lookup, or device read | CPU, I/O, fault latency |
| Subsequent access | Uses page still in RAM, potentially TLB hit | Memory and cache accesses |
| Page write | Marks page dirty, copy-on-write depending on mode | RAM, faults, later writeback |
| Sync / unmap | May flush dirty data and tear down mapping | I/O, write wait, metadata updates |

Mapping changes how a program addresses data. It does not eliminate the OS's need to manage pages and storage devices.

## 4. Access Patterns Dictate Performance

Two programs mapping the same file can show vastly different performance because their page access patterns differ.

### 4.1. Sequential Scans

If a program reads bytes or records in ascending order, the OS can detect the sequential pattern and prefetch upcoming pages. Each page is heavily used before moving on, so faults and I/O are more predictable.

For instance, scanning an integer array in a mapped region:

~~~text
for i from 0 to count - 1:
    process(mapped_array[i])
~~~

If records are contiguous and processing exploits locality, mapping can suit this kind of scan. However, if every element triggers a random access elsewhere, sequential scan benefits diminish.

### 4.2. Random Access

If a program reads a random element at each step, each access can touch a new page. When the working set exceeds RAM, evicted pages may have to be re-read on the next visit.

For example, binary search on a huge sorted file takes O(log n) accesses, yet each step can hit a different page. Few comparisons do not mean few I/Os. For external-memory data, B-trees or block-aligned hierarchical structures can cut page/block accesses.

### 4.3. Large Strides

Striding across wide intervals can use only a tiny fraction of each loaded page. If strides land on distinct pages, read bandwidth is poorly utilized and fault counts can rise.

### 4.4. Readahead and Access Hints

Some operating systems let programs hint that a mapped region will be read sequentially, randomly, or used soon. Hints can guide readahead or page retention policies, though they are typically advisory rather than strict OS guarantees.

Use hints only after measuring the workload. Wrong hints can make the system prefetch excessive unused data or evict useful pages.

## 5. The External-Memory I/O Model

When data exceeds RAM, complexity analysis by CPU operations alone is insufficient. The I/O model typically assumes:

- RAM holds M elements or a number of blocks.
- Storage transfers data in blocks of B elements.
- One block transfer between device and RAM counts as one I/O.

In this model, scanning N contiguous elements needs roughly:

~~~text
O(N / B) I/O
~~~

Reading scattered elements one by one can require up to O(N) I/Os if each sits in a different block. Therefore, external-memory structures aim to extract as much useful data as possible from every block read.

### 5.1. Binary Search and B-Trees

Binary search on a sorted array needs O(log N) element accesses in the RAM model. Yet when the array resides on disk, each step can cause a block read; I/O count can be O(log N).

A B-tree raises the branching factor so one node fits a storage block or page. Reading a node eliminates a large fraction of the key space. Height is roughly O(log_B N), so searches take O(log_B N) I/Os in an appropriate model.

Mapping a file holding B-tree nodes lets the program access nodes via pointers or offsets, yet touching a node not in RAM still causes page faults and I/O. A B-tree's benefit comes from organizing data by blocks, not merely from using `mmap`.

### 5.2. Scans and Block Queries

If a workload mainly scans all data, contiguous record layout and block reads are usually efficient. If a workload looks up keys or updates small portions, multi-level indexes avoid reading unrelated blocks.

The I/O model compares structures by block transfers, while RAM complexity counts operations once data is in memory. Both views are necessary.

## 6. Reading and Writing via Mapped Regions

Operating systems provide different APIs, though the common workflow includes:

1. Open the file with appropriate read or write permissions.
2. Determine size and verify the file is long enough for the region to map.
3. Create the mapping for the desired offset and length.
4. Access data via addresses inside the mapped region.
5. If writing, sync per requirements and storage policy.
6. Unmap and close handles when no longer needed.

High-level pseudocode:

~~~text
file = open(path, READ_ONLY)
size = file_size(file)
mapping = map_file(file, offset=0, length=size, READ_ONLY)

for record in records(mapping):
    process(record)

unmap(mapping)
close(file)
~~~

This is a conceptual flow, not a cross-OS standard API. POSIX has `mmap`, `munmap`, and `msync`; Windows has `CreateFileMapping`, `MapViewOfFile`, `UnmapViewOfFile`, and corresponding flush APIs. Always check return values, system errors, and platform alignment rules.

### 6.1. Offsets Must Be Page-Aligned

Mapping APIs usually require the starting offset to be a multiple of the required allocation granularity or page size. If an application wants to map data starting at an unaligned offset O, it can:

1. Compute the base offset aligned downward.
2. Compute the delta inside the mapped region.
3. Map a length large enough to cover the requested data.
4. Add the delta to the returned pointer to get the logical pointer.

~~~text
aligned_offset = floor(O / page_granularity) * page_granularity
delta = O - aligned_offset
mapping_length = delta + requested_length
logical_pointer = mapping_base + delta
~~~

Do not assume every OS uses the same page size or mapping offset granularity. Query values from platform APIs and check length calculations against integer overflow.

### 6.2. Mapping Part of a File

For very large files, windows can be mapped instead of the whole file. An application maps a small window, processes data inside it, unmaps it, and moves to the next window.

This bounds virtual address space and working set, proving especially useful in address-constrained processes. In return, the program must manage block boundaries, records spanning two windows, and unmapping timing. Never retain pointers to an unmapped region.

## 7. Writes, Dirty Pages, and Durability

When a mapping permits writes, store operations update pages in memory and mark them dirty. The OS may flush those pages to the file later under writeback policies. Consequently, writing through a pointer does not mean data is safely on the storage device.

### 7.1. Shared Mapping vs. Private Mapping

On POSIX-like APIs, two common modes exist:

- **Shared mapping:** changes can be shared with other mappings of the same file and written back to the file under system policy.
- **Private mapping:** process modifications typically use copy-on-write and are not written back to the underlying file.

Exact names and behavior depend on the API. Do not use a private mapping when aiming to update a shared file, and do not assume a shared mapping automatically grants atomic transactions.

### 7.2. Flushing Does Not Equal Transactions

A mapping sync API can ask the OS to push dirty pages to storage. However, that does not automatically guarantee:

- Multiple fields are written as an atomic transaction.
- Filesystem metadata and file contents persist in the order the application expects.
- Data survives all power losses or hardware faults.
- Other processes cannot observe half-finished updates.

When crash durability is required, design write ordering, flushes, journals, or write-ahead logs, and verify filesystem and device guarantees. For atomic updates, use versioned/checksummed records, write to a new region then publish a pointer, or use an appropriate transaction mechanism.

### 7.3. Write Contention

Two processes writing to the same mapped region can overwrite each other's data. If updating multiple interdependent fields, a concurrent reader may observe an inconsistent state. Locks, atomic operations, versioning protocols, or write partitioning are needed.

An atomic operation on a single machine word does not turn a multi-field structure into an atomic transaction. Identify the update unit and invariants that must hold.

## 8. File Size and Lifecycle Risks

### 8.1. File Truncated While Mapped

If another process truncates a file while the current process's mapping remains active, accessing pages past the new size can trigger errors. On some POSIX systems, accessing those pages raises SIGBUS. Exact behavior depends on OS and filesystem.

Therefore, coordinate protocols between readers and resizers. A safe pattern is writing data to a new file and renaming or publishing the new version via an appropriate mechanism, instead of truncating a file mapped by others.

### 8.2. File Replaced or Modified Concurrently

Mappings usually attach to an open file object, yet behavior when a file is renamed, replaced, or edited by another process varies across OSes and filesystems. Do not rely on the current file path to infer which content version an active mapping points to.

If an application needs consistent snapshots, use version identifiers, locks, or immutable file publication; readers hold handles to the opened version.

### 8.3. Empty Files and Invalid Sizes

Zero-byte files usually cannot be mapped with length 0 like an ordinary data region across all APIs. Handle empty files explicitly, verify `offset + length` does not exceed file size, and prevent integer overflow when computing mapping regions.

### 8.4. Pointers Must Not Outlive the Mapping

After unmapping, all pointers, slices, or references into that region become invalid. Do not store them in other structures for use after unmapping. If data must be retained, copy the needed portion into memory with a longer lifetime.

## 9. Data Formats and Portability

Memory mapping lets you read file bytes like memory, yet does not automatically turn bytes into stable data structures.

### 9.1. Endianness

Multi-byte integers differ in byte order across architectures. If a file is created on a little-endian machine and read on a big-endian machine, direct interpretation can fail. File formats should specify byte order explicitly and convert when needed.

### 9.2. Struct Padding and Alignment

Do not assume in-RAM struct layout matches file layout. Compilers can insert padding, alter alignment, or arrange fields per ABI. Durable formats should specify exact offsets, widths, and field encodings rather than dumping native structs directly without convention.

### 9.3. Pointers Are Not File Offsets

A process's virtual address has no meaning when the file is mapped at a different address in another process or another run. Do not store native pointers inside a file to reference other data in the same file.

Instead, store offsets relative to the start of the region or a root structure:

~~~text
record_offset = 4096
field_address = mapping_base + record_offset
~~~

Offsets remain meaningful when the mapping lands at a different virtual address, provided the format and file size stay unchanged. Validate that offsets lie within bounds before adding to the base to avoid out-of-bounds reads.

### 9.4. Format Versioning

Files can outlive the program version that created them. Include magic numbers, versions, header sizes, byte orders, and rules for handling unknown fields. When layouts change, programs must detect incompatible versions rather than misinterpreting bytes.

## 10. Comparing `mmap` vs. Buffered I/O

Neither option is always faster. They carry different cost profiles:

| Criterion | Memory mapping | Buffered I/O |
|---|---|---|
| Access style | Load/store via virtual addresses | Read/write calls on buffers |
| Data loading | Typically per page on touch | Explicitly read into buffers |
| First-access cost | Can trigger page faults | System call and I/O in read |
| Random access | Convenient via offsets/pointers, yet still incurs page faults | Needs seek/pread or caching layer |
| Sequential scan | Can leverage readahead and page cache | Can use large buffers and prefetching |
| Lifecycle management | Must manage mappings and pointers | Manage app-allocated buffers |
| Data writes | Dirty pages and writeback | Buffering, writes, and flushes |
| Error handling | Faults can occur on page touch | Errors typically return from I/O calls |
| Address space | Needs sufficiently large virtual address space | Can process with small buffers |

Memory mapping can reduce data copies between kernel and application buffers on some paths, yet not every access is strictly zero-copy. The CPU still reads data through the cache hierarchy; pages may need loading; data may need conversion or copying into application structures.

Buffered I/O lets you control buffer sizes, handle read errors per call, and cap RAM usage. For sequential workloads, reading in large blocks can be very efficient. For random workloads, `mmap` offers a convenient API without removing I/O latency.

## 11. When to Use Memory Mapping?

Memory mapping is worth considering when:

- The file is structured for offset-based access and maps cleanly to an address region.
- There are many random queries or repeated reads of the same region, leveraging the page cache.
- Read-only data regions need to be shared across multiple processes.
- Data is large and the application touches only part of the file per run.
- Mapping lifecycles, file sizes, and access permissions can be cleanly managed.

Buffered I/O may fit better when:

- The application scans sequentially and wants explicit control over buffer sizes.
- Large files must be processed in constrained virtual address spaces.
- Files are frequently resized or replaced.
- I/O errors must be handled per operation rather than as faults at memory-access sites.
- Formats require streaming decoding without convenient offset access.

An application can combine both: use `mmap` for indexes or randomly accessed regions, and buffered I/O for sequential streams or log writes.

## 12. Measuring Performance Properly

Benchmarks for memory mapping should separate states:

1. **Cold cache:** data is not yet in the page cache; measures more true I/O cost.
2. **Warm cache:** data was recently read and sits in RAM; results mostly reflect memory, TLB, and CPU accesses.
3. **First touch:** separately measure first-touch time right after mapping.
4. **Steady state:** measure after mapping and data have been exercised under a representative workload.
5. **Writeback:** if writing, measure both store time and flush/sync time, not memory stores alone.

Metrics to track:

- Mapping creation time.
- Minor and major fault counts.
- Bytes read/written from storage devices.
- Page cache and process RSS.
- TLB misses and cache misses if tools support them.
- Throughput and p50, p95, p99 latencies.
- Flush duration and new-version publication latency.

Do not drop the page cache on shared machines or production environments just to fabricate cold-cache benchmarks. Use isolated test machines, datasets, and methodologies, and document cache state so others can interpret results.

## 13. Common Implementation Mistakes

### Assuming Mapping Loaded the Entire File

Mapping typically only sets up address ranges and metadata. Data can be loaded lazily when pages are touched. Measure first-touch and page faults instead of only timing the mapping API call.

### Assuming Pointer Access Is Always RAM Access

A load can trigger a page fault and I/O if the page is absent. Low CPU operation counts do not imply low I/O counts.

### Using Random Access on Large Data Without Measuring

Random access can defeat the page cache and cause continuous faults. Measure page counts, working set, and locality, and compare against B-trees or block-oriented indexes.

### Failing to Validate File Size

Invalid offsets or lengths can create broken mappings. Files truncated while mappings are active can crash accesses. Verify sizes, synchronize lifecycles, and never assume contents remain static.

### Writing Without Required Synchronization

Storing into a mapping does not guarantee durability. If crash safety is needed, design flushes, write ordering, and recovery protocols.

### Storing Native Pointers in Files

Pointers only make sense in one process's address space at one moment. Use relative offsets with bounds checks so data can map at any address.

### Using a Mapping After Unmapping

Pointers into unmapped regions are invalid. Enforce ownership and lifetimes so no thread keeps reading or writing that region.

### Ignoring Formats and Byte Order

Mapping does not handle endianness, padding, or versioning automatically. File formats must be specified independently of a program's native memory layout.

## 14. Design Workflow for Systems Using Mapped Files

1. **Define the workload:** sequential scan, random access, repeated reads, writes, or multi-process sharing?
2. **Design the file layout:** fixed records, offsets, indexes, byte order, and version.
3. **Choose the mapping unit:** whole file or windows; verify page alignment and address space.
4. **Choose access policy:** read-only, shared writable, or private copy-on-write.
5. **Define invariants:** record boundaries, valid offsets, versions, and data states.
6. **Design synchronization:** locks, atomics, version publication, flushes, and recovery.
7. **Manage lifecycles:** open, map, access, unmap, close; never let pointers outlive mappings.
8. **Analyze I/O:** page counts, block counts, locality, readahead, and working set.
9. **Benchmark:** cold/warm cache, first-touch, steady-state, and writeback on representative datasets.
10. **Compare options:** `mmap`, buffered I/O, and external-memory structures such as B-trees/CSR depending on queries.

## 15. Key Takeaways

Memory mapping lets programs access file contents through virtual addresses and typically loads pages on demand. It gives APIs an array-like feel without turning storage devices into RAM: page faults, I/O, page caches, page tables, TLBs, and writeback still exist. Sequential, random, and large-stride access patterns yield dramatically different costs.

When using `mmap`, manage page alignment, file size, mapping windows, pointer lifetimes, write permissions, synchronization, and process-independent byte formats. For external-memory data, analyze both CPU operations and block transfers; B-trees or block-aligned structures can reduce I/O far better than simply swapping buffered I/O for `mmap`. Choose access methods via benchmarks distinguishing cold cache, warm cache, and writeback so deferred costs are not mistaken for eliminated costs.
