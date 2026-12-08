# Page Cache, Dentry Cache, Inode Cache, and Observable Consistency

When a process opens a path such as `/var/log/app.log`, reads file contents, and calls `stat()` to retrieve the size and modification time, the operating system does not necessarily access the storage device for every operation. Linux and many operating systems maintain structures in RAM to accelerate access to file system data and metadata.

Three important cache groups in Linux are:

- **Page cache:** holds file content data in pages or folios so `read()`, `write()`, and file-backed `mmap` can reuse data in RAM.
- **Dentry cache (directory-entry cache):** holds the results of resolving each path component, linking a directory name to its corresponding inode object; it can also hold negative dentries to remember nonexistent names.
- **Inode cache:** holds active inode objects in memory, including metadata such as file type, permissions, owner, size, timestamps, and references to file data.

These caches serve different purposes yet cooperate through the Virtual Filesystem (VFS). They speed up access, reduce I/O, and allow multiple processes to share data already in RAM. However, caching also raises questions: when one process writes a file, when do other processes see the change; which metadata is updated; and does visible data mean it is already durable across a power failure?

In the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module, this lesson connects file systems to virtual memory, I/O, processes, and reliability. We will trace a path from VFS to the inode, distinguish page/dentry/inode caches, understand buffered I/O, writeback, `mmap`, direct I/O, namespaces, and open-file semantics, and analyze observable consistency on a single machine and over a network.

## 1. Why does the operating system need file system caches?

Storage devices have higher latency than RAM. If every path open, block read, or metadata fetch had to wait on the device, programs would spend significant time on I/O.

Caches in the kernel help:

- Reuse recently read file data.
- Coalesce many small writes into larger writes.
- Reduce the number of directory and metadata lookups.
- Share cached data across multiple processes.
- Hide part of storage device latency.
- Provide an intermediate mechanism to coordinate reads/writes between applications and the file system.

For example, a web server serves the same configuration file for thousands of requests. After the first read, the contents may already reside in the page cache. Subsequent requests can fetch the data from RAM without reading the SSD again.

Caches improve performance, yet cached data has its own lifecycle and synchronization rules. A byte residing in RAM can be newer than the data on the device; a path can be cached even after a name was changed; an inode can still exist after the filename was deleted.

## 2. VFS: a common interface layer for multiple file systems

Linux uses the **Virtual Filesystem Switch (VFS)** to provide a unified interface for different file system types such as ext4, XFS, Btrfs, tmpfs, NFS, and many others.

Applications typically invoke system calls such as:

- `open()`, `close()`
- `read()`, `write()`
- `stat()`, `fstat()`
- `mkdir()`, `unlink()`, `rename()`
- `mmap()`, `fsync()`, `fdatasync()`

VFS dispatches these operations to the appropriate file system. Commonly referenced central objects include:

| VFS object | Role |
|---|---|
| Superblock | Describes a currently mounted file system |
| Inode | Represents a file/directory object and its metadata |
| Dentry | Represents a name component in the directory namespace and links to an inode if present |
| File object | Represents one open instance of a file, holding state such as file offset and mode |
| Address space mapping | Links file contents with the page cache |

Internal structure names and implementation details can vary across kernel versions. These concepts help explain how VFS connects names, file objects, open instances, and cached data.

## 3. The path when opening a file

When an application calls `open("/home/user/report.txt")`, the kernel must resolve each path component:

1. Determine root or current working directory as the starting point.
2. Look up the first directory component.
3. Search for the corresponding dentry in the dentry cache.
4. If needed, the file system reads directory data or looks up metadata on storage.
5. Obtain the inode of the found component.
6. Continue resolving the next component.
7. Upon reaching the final file, check access permissions and create a file object for the open instance.

~~~mermaid
flowchart TD
    A["open(path)"] --> B["VFS path lookup"]
    B --> C{"Dentry cache hit?"}
    C -->|Yes| D["Use cached dentry"]
    C -->|No| E["File system looks up directory"]
    E --> F["Create/update dentry"]
    D --> G["Get inode"]
    F --> G
    G --> H["Check permissions and state"]
    H --> I["Create file object / file descriptor"]
~~~

If the dentry cache holds a valid entry, the kernel can avoid part of the lookup work. With network file systems or file systems with specific revalidation rules, the kernel may need to ask the server to verify the cache is still valid.

## 4. What is a dentry?

A **dentry** represents a name within a directory. It helps VFS resolve paths faster by storing the relationship between:

- Parent directory.
- Component name.
- Corresponding inode if the name exists.

For example, the path `/home/linh/docs/a.txt` consists of name components looked up along parent–child directory relationships. The dentry cache can retain those relationships so subsequent accesses do not need to re-read directory metadata from storage.

A dentry is not file content. It primarily helps answer the question: which file system object does this name in this directory point to?

### Positive dentry

A positive dentry is a dentry bound to a found inode. For example, the name `report.txt` exists in the directory and points to the file's inode.

### Negative dentry

A negative dentry remembers the lookup result of a nonexistent name. If an application repeatedly checks for an optional configuration file that has not been created yet, the kernel can cache the "no such name" result to avoid repeating file system lookups.

Negative dentries must also be updated or invalidated when a new name is created. Otherwise, a new lookup could continue seeing the stale result. VFS and the file system are responsible for maintaining validity according to the file system's rules.

## 5. Inodes and the inode cache

An **inode** represents a file system object such as a regular file, directory, symbolic link, device node, or another object type. An inode holds metadata, usually including:

- File type and mode/permission bits.
- Owner UID and group GID.
- File size.
- Timestamps such as atime, mtime, and ctime per the file system.
- Hard link count.
- Mapping information to blocks/extents or storage structures.
- Other file system flags and attributes.

The **inode cache** retains inode objects in RAM while they are in use or potentially reusable. Caching inodes prevents the kernel from repeatedly reading metadata from the device when multiple processes access the same file.

An inode does not contain a filename the way a path string does. One inode can be referenced by multiple names through hard links. The name resides in the directory entry/dentry; the inode represents the object.

### Inode number

On many Unix-like file systems, an inode has an identifying number within the scope of the file system. The pair of file system/device and inode number is commonly used to identify an object. An inode number is not a pathname and can be reused after the object is no longer referenced.

## 6. What is the page cache?

The **page cache** holds file content data in RAM. The kernel maps file data by offset into pages/folios within the `address_space` mapping attached to the inode.

For example, a file of size 12 KiB on a system using 4 KiB pages:

~~~text
File offsets:
0          4096        8192       12288
|-----------|-----------|-----------|
   Page 0      Page 1      Page 2

Page cache:
index 0 -> bytes 0..4095
index 1 -> bytes 4096..8191
index 2 -> bytes 8192..12287
~~~

Page size and how the kernel organizes folios depend on architecture and kernel version. The model above uses 4 KiB pages for illustration.

The page cache helps:

- Serve buffered reads from RAM when data is already present.
- Hold newly written data prior to writeback.
- Share file-backed pages across multiple processes.
- Support file-backed `mmap`.
- Optimize read-ahead and writeback.

The page cache caches file data, unlike the dentry cache and inode cache which primarily serve names and metadata.

## 7. Buffered I/O: read() and write() go through the page cache

With standard buffered I/O on Linux:

### Read

1. The application calls `read()`.
2. The kernel checks the file's page cache at the offset to be read.
3. On a cache hit, data is copied from the page cache into the user-space buffer.
4. On a cache miss, the file system requests a read from storage, and the data is placed into the page cache.
5. `read()` returns the number of bytes read.

### Write

1. The application calls `write()`.
2. The kernel copies data from the user buffer into the page cache.
3. The affected pages are marked dirty.
4. `write()` can return before the data is written down to the device.
5. The kernel writes back dirty pages to the file system/storage later or when synchronization is requested.

~~~mermaid
flowchart TD
    A["Application calls read/write"] --> B["VFS and file system"]
    B --> C["Page cache"]
    C --> D{"Read cache hit?"}
    D -->|Yes| E["Copy data to user space"]
    D -->|No| F["Read from storage into page cache"]
    F --> E
    C --> G["For write: mark dirty"]
    G --> H["Writeback to file system/storage"]
~~~

Buffered I/O reduces physical I/O counts and coalesces writes. However, a successful `write()` usually only confirms the kernel accepted the data; it does not mean the data is durable on the device.

## 8. Dirty pages and writeback

A page cache page/folio is marked **dirty** when its contents in RAM have changed relative to the version that needs to be written to the file system/storage.

The kernel can write back dirty data for several reasons:

- Memory is under pressure and pages need to be reclaimed.
- The writeback delay timeout expires.
- Dirty-page thresholds are reached.
- A process calls `fsync()` or `fdatasync()`.
- The file system performs a checkpoint or commit per its own mechanism.
- Unmount or shutdown requires completing sync operations.

Writeback is the process of writing dirty data from cache down to the storage layer. It can happen asynchronously, in batches, and not necessarily immediately after `write()`.

### Writeback is not the same as eviction

- **Writeback:** writing dirty data down to the storage layer.
- **Eviction:** removing a page from the cache to free RAM.

A dirty page usually must be written back before it can be safely evicted. Clean pages can be evicted and read back later if needed.

## 9. Page cache hit and cache miss

A **cache hit** occurs when the data to be read is already in the page cache and valid. A **cache miss** occurs when the kernel must fetch the data from storage or another layer.

A high hit rate can reduce I/O and latency, yet it is not the sole goal:

- A working set larger than RAM can reduce the hit rate.
- Sequential scans can benefit from read-ahead.
- Random I/O can exhibit different patterns.
- A workload may cache metadata well while file data still misses.
- Direct I/O can bypass the page cache, so page cache hit rate does not reflect all activity.

The first read usually incurs more I/O; subsequent reads can be faster because data remains in the cache. However, cached entries can be reclaimed, invalidated, or changed by another process's activity.

## 10. Read-ahead and cache pollution

The kernel can predict that an application will read adjacent regions next and proactively prefetch data. This mechanism is called **read-ahead**.

Read-ahead helps with:

- Sequential reading of large files.
- Media streaming.
- Scanning data across consecutive blocks.

However, if the prediction is wrong or the workload accesses randomly, read-ahead can load unused data, occupying cache space and evicting useful data. This is a form of cache pollution.

Applications can provide access hints via APIs such as `posix_fadvise()` on supported systems. Hints are advisory; the kernel is free to ignore or interpret them according to its own policies.

## 11. How do dentry cache, inode cache, and page cache differ?

| Cache | What does it cache? | Which operations does it speed up? | Example |
|---|---|---|---|
| Dentry cache | Directory name-to-inode relationships | Path lookup, existence checks | Looking up `/etc/hosts` |
| Inode cache | Inode objects and metadata | `stat`, permission checks, metadata operations | Reading mode, owner, size |
| Page cache | File data contents | `read`, buffered `write`, file-backed `mmap` | Reading bytes in a log file |

A single `open(path)` call can benefit from the dentry and inode caches. A subsequent `read()` can benefit from the page cache. The three caches cooperate yet can have different hit/miss states.

For example:

- Dentry hit, yet the inode or metadata needs revalidation per network file system rules.
- The inode is already in cache, yet the corresponding data pages are not yet in the page cache.
- The page cache holds the data, yet the application still needs path lookup or a valid file descriptor to access it.

## 12. Dentries and inodes are not the same thing

A directory can have different names pointing to the same inode via hard links:

~~~text
/home/linh/report.txt ----+
                         +----> inode 81234
/home/linh/archive.txt ---+
~~~

Two dentries can have different names yet point to the same inode. The hard link count in the inode reflects the number of directory entries linked to the object under file system semantics.

Conversely, a name can be deleted from the directory namespace while the inode is still held by an open file descriptor. Therefore, names, inodes, and file descriptors have distinct lifecycles.

## 13. File descriptors, file objects, and inodes

When `open()` succeeds, the kernel creates or references a file object for the open instance and returns a file descriptor to the process. The file object holds open-instance state such as:

- Current file offset.
- Access mode and file status flags.
- References to dentry and inode.
- File-system-dependent state/operations.

Two `open()` calls on the same path usually create two independent open file descriptions with separate file offsets. Two descriptors created via `dup()` or inherited across `fork()` can reference the same open file description and therefore share the file offset.

The inode represents the file system object; the file object represents the state of one open instance; the file descriptor is an integer in the process's descriptor table. Do not conflate these three concepts.

## 14. unlink() and files still existing while open

On Unix-like systems, `unlink()` removes a name from the directory namespace. If a process still holds an open file descriptor, the data and inode can continue existing until no hard links and no suitable open references remain.

Example:

1. Process A opens `/tmp/data.bin`.
2. Process B calls `unlink("/tmp/data.bin")`.
3. New path lookups no longer find the name `data.bin`.
4. Process A can still read/write through the open file descriptor.
5. When the last file descriptor closes and the link count is 0, the file system can reclaim the inode and blocks.

This explains why a file deleted from a directory does not immediately free disk space. Commands like `lsof` or equivalent tools can help find processes holding unlinked files.

## 15. rename() and namespace atomicity

Within the same file system, `rename()` typically provides an atomic namespace change per system semantics: a process observing the target name sees either the state before or after the operation, never a half-renamed name. Specific conditions and limits depend on file system type and the rename case.

A commonly used safe file-writing pattern:

1. Create a temporary file on the same file system.
2. Write the complete contents.
3. `fsync()` the temporary file if durable content is needed.
4. `rename()` the temporary file to the target name.
5. `fsync()` the parent directory if the directory entry change must survive a crash.

Atomic visibility and crash durability are two different guarantees. `rename()` can make the new name appear atomically to running processes, yet that does not by itself prove the directory update is durable after power loss.

## 16. Observable consistency between processes

On a single machine and the same file system, multiple processes can observe data through the shared page cache. When one process writes via buffered I/O, data is updated in the page cache; subsequent reads through the cache can see the new data according to file system and OS semantics.

However, do not infer that concurrent operations automatically form an atomic transaction:

- Two processes writing overlapping byte ranges can produce order-dependent results.
- A large `write` may not complete in a single system call; partial writes can occur.
- A process reading while another process updates a file can observe state according to specific boundaries and semantics, not an automatic transactional snapshot.
- Metadata such as size and timestamps can be updated separately from content and cached at different layers.

If multiple processes update a structured file concurrently, the application needs locks, record framing, atomic rename, append semantics, or a dedicated protocol. The page cache does not replace synchronization.

## 17. Cache visibility is not synonymous with durability

This is a critical distinction:

- **Visibility:** another process can observe the change through the system's read paths.
- **Durability:** the change survives a crash or power loss under the contract of the file system and device.

A `write()` can update the page cache and make new data immediately readable while dirty pages have not yet been written to the device. If power fails before writeback, the change can be lost.

Synchronization APIs:

- `fsync(fd)`: requests syncing file data and required metadata per system semantics.
- `fdatasync(fd)`: prioritizes syncing data and metadata needed to read that data back, potentially skipping unnecessary metadata such as certain timestamps.
- `sync()`/`syncfs()`: requests broader synchronization at the system or file system scope.

Detailed semantics depend on the file system, kernel, mount options, and device. Storage devices must also properly implement flush/barrier and write-cache contracts.

## 18. Why is fsync() not cache invalidation?

`fsync()` primarily requests writing dirty data and required metadata down to durable storage. It does not mean clearing all page cache, dentry cache, or inode cache entries.

After `fsync()`:

- The page cache can still keep clean copies for fast reads.
- Inodes and dentries can remain in cache.
- Other processes can continue using cached objects.
- Data is synced per file system semantics yet can still be served from RAM.

**Writeback** and **cache invalidation** are two different actions. Writeback pushes dirty data down to storage; invalidation marks a cached copy unusable and forces subsequent accesses to fetch or verify it again.

## 19. File-backed mmap and the page cache

With file-backed `mmap`, a process's virtual address region is mapped to file contents. On Linux, regular file mappings cooperate with the page cache; multiple processes can map the same file and share the corresponding physical pages.

### MAP_SHARED

Mappings using `MAP_SHARED` allow changes in the mapping to be shared with other mappings and written back to the file via writeback mechanisms. The time of writing to storage is not necessarily immediately upon a memory store.

### MAP_PRIVATE

Mappings using `MAP_PRIVATE` have copy-on-write semantics. A process's modifications are not treated as updates to the original file and are not shared like `MAP_SHARED` changes.

### msync()

`msync()` requests synchronizing mapping changes to the file according to system flags and semantics. `MS_SYNC` waits for completion as requested; `MS_ASYNC` requests asynchronous synchronization per platform definition. Consult OS documentation for exact behavior.

`mmap` lets files be accessed like memory, yet does not eliminate the need for synchronization between processes. If multiple processes update shared structures, use atomic operations, process-shared synchronization, or an appropriate data protocol.

## 20. Buffered I/O and mmap can share the page cache

On Linux, buffered `read`/`write` and file-backed `mmap` normally share the same file's page cache. This allows changes made through one access path to be observed through the other per kernel semantics.

Still, applications must watch out for:

- Synchronization across threads/processes when updating structured data.
- Races when truncating a file while a mapping still exists.
- `SIGBUS` errors that can occur when a process accesses a mapped region no longer backed by the file after truncation in specific situations.
- `msync()` and `fsync()` serving different synchronization roles.
- Never treating a mapping as an immutable snapshot if the file can be modified by another process.

## 21. Direct I/O and its relationship to the page cache

Direct I/O, usually requested via `O_DIRECT` on Linux, lets I/O take a path that minimizes or bypasses the normal data page cache. It can be useful for databases or applications managing their own caches.

Common requirements:

- User-space buffers must meet alignment requirements.
- I/O offsets and lengths may have to satisfy file system/device alignment.
- Alignment sizes depend on the platform and file system.
- I/O can return errors if requirements are not met.

Direct I/O does not mean bypassing every cache in the system. Metadata can still be cached; devices or controllers may have their own caches.

### Mixing buffered I/O and direct I/O

Reading/writing the same file region with both buffered I/O and direct I/O can cause issues if not properly coordinated. The kernel and file system may perform certain synchronization or invalidation steps, yet applications should not rely on behavior not guaranteed across every file system.

If mixing both modes is necessary, follow file system/kernel documentation, avoid unsynchronized overlapping I/O, and test semantics on the target deployment platform.

## 22. Cache invalidation and revalidation

Caches are useful only when the kernel can tell whether a copy is still valid. When the namespace or contents change, caches must be updated, invalidated, or revalidated.

Scenarios:

- Creating a new file: a previous negative dentry must be replaced by an existing entry result.
- Deleting a file: dentry/name mapping must reflect the updated namespace.
- Renaming: parent–child name relationships change.
- Truncating: size and page cache pages beyond EOF must be handled.
- Writing a file: page cache data and inode metadata such as size/mtime can change.
- External changes or changes over a network file system: the client must revalidate according to protocol.

On a local file system, the kernel can coordinate changes through VFS and the file system implementation. On network file systems, cache consistency may require leases, timeouts, invalidation callbacks, or close-to-open semantics.

## 23. Truncate and file content caching

When a file is truncated smaller:

1. Inode metadata updates to the new size.
2. Data regions past EOF no longer belong to valid file contents.
3. The page cache must handle pages or partial pages beyond the new size.
4. Existing mappings can exhibit specific behavior when accessing truncated regions.

Another process holding an open file descriptor does not mean it holds an old snapshot of the entire file. A file descriptor references an existing object; contents and size can still be changed by another process.

If an application needs an immutable file version, it can write a new file and use atomic rename, immutable objects/versioning, or file system snapshot mechanisms.

## 24. Timestamps and metadata caching

Metadata such as size, mtime, ctime, and atime can be updated or cached according to file system rules:

- `mtime` usually reflects when file contents changed.
- `ctime` usually reflects when inode metadata changed, not creation time.
- `atime` relates to access time; mount options such as `relatime`/`noatime` can alter update frequency.
- Birth time/creation time may be supported depending on the file system, but is not a universal POSIX field.

Metadata observed via `stat()` can exhibit delays or different semantics on network file systems. Timestamp resolution depends on the file system. Do not use `mtime` alone as a precise synchronization mechanism across multiple processes or machines.

## 25. Network file systems: caching is no longer inside a single kernel

With NFS or SMB, clients can cache data and metadata locally to reduce round trips to the server. When multiple clients access the same file, the system needs rules to determine which cached data remains valid.

Mechanisms may include:

- Attribute cache timeouts.
- Close-to-open consistency.
- Leases or oplocks.
- Server callbacks/invalidations.
- File locking.
- Revalidation on `open`/`stat`/`read`.

Guarantee levels vary by protocol, version, mount options, server, and client implementation. Never assume a write on client A is immediately visible on client B in all configurations.

## 26. NFS and close-to-open consistency

A common description for NFS is **close-to-open consistency**: when one client closes a file after writing, another client opening the file afterward has an opportunity to check and obtain the new version according to protocol/cache rules.

This does not mean every already-open read on another client immediately sees every write. A client may hold cached data or an already-open file handle; revalidation timing depends on the NFS version and cache policy.

For applications requiring tight coordination across clients, verify protocol semantics, use locking or appropriate coordination, and test on the actual configuration.

## 27. SMB leases and oplocks

SMB provides lease/opportunistic lock mechanisms allowing a client to cache data or metadata within a server-granted permission scope. When another client requests conflicting access, the server can ask the client holding the lease/oplock to break or flush/invalidate its cache per the protocol.

The goal is balancing client-side cache performance with multi-client file access. This is a server–client coordination protocol, distinct from a local page cache within a single kernel.

## 28. Dentry/inode caches and namespaces

A file system namespace is the set of names and directory relationships observable by processes. The dentry cache accelerates namespace lookups, yet is not an independent source of truth; true state is managed by the file system and VFS rules.

Operations that alter the namespace:

- `mkdir()` creates a directory entry.
- `link()` creates a hard link.
- `symlink()` creates a symbolic link.
- `unlink()` deletes a name.
- `rename()` moves or replaces a name.
- `mount()` attaches a file system at a point in the namespace.

Mount namespaces can cause two processes to see different directory trees even while sharing the same kernel. Therefore, path lookup depends on the process's namespace and root/cwd, not merely the path string.

## 29. Permission checks and caching

The kernel can use cached inode metadata and dentries when checking access permissions. Still, access control also depends on:

- Process UID/GID and supplementary groups.
- Mode bits.
- POSIX ACLs or extended ACLs.
- Capabilities.
- Mount flags.
- LSM policies such as SELinux/AppArmor.
- Namespace and permissions on path components.

Do not infer that a "dentry cache hit" means skipping permission checks. Caching accelerates lookup; the kernel must still enforce the relevant authorization rules.

## 30. Page cache and available memory

The page cache using RAM does not mean memory is wasted. The kernel can reclaim many clean pages when applications need RAM. Dirty pages require writeback before safe reclamation.

On Linux, part of the RAM used for file caching is commonly reported in fields such as `Cached` or `Buffers` in `/proc/meminfo`; classification varies by kernel version. Inside containers/cgroups, memory accounting may charge page cache usage against the cgroup's memory limit.

A process can experience memory pressure even when the host shows plenty of free RAM overall, because its cgroup hit its limit. Therefore, distinguish host memory from cgroup memory.

## 31. Reclaim and memory pressure

When RAM runs low, the kernel can reclaim page cache:

- Drop clean pages that can be re-read from the file.
- Write back dirty pages before reclaiming them.
- Use LRU-like policies or modern reclaim mechanisms to estimate least-recently-used pages.
- Reclaim metadata caches if appropriate.

If a workload continuously scans large files, the page cache can churn rapidly. If an application holds a large working set with repeated access, cache pressure can lower hit rates.

Memory pressure can trigger heavy writeback, increase I/O latency, and slow down applications even when CPU utilization is low.

## 32. Observability: where to inspect cache and I/O?

On Linux, useful observation sources include:

- `/proc/meminfo`: `MemAvailable`, `Cached`, `Dirty`, `Writeback`, and overall memory fields.
- `/proc/vmstat`: page faults, reclaim, workingset, and VM counters.
- `/proc/<pid>/io`: bytes read/written accounted by the kernel per process.
- `iostat`: device throughput, IOPS, utilization, and latency via `sysstat`.
- `vmstat`: overall memory, paging, process, and I/O activity.
- `mount`: file system mount options.
- `stat`, `statx`, `findmnt`: file metadata and mounts.
- `strace`: observe system calls such as `openat`, `read`, `write`, `fsync`, `mmap`.

Examples:

~~~bash
grep -E 'MemAvailable|Cached|Dirty|Writeback' /proc/meminfo
grep -E 'pgfault|pgmajfault|pgscan|pgsteal' /proc/vmstat
cat /proc/$$/io
iostat -xz 1
vmstat 1
findmnt -T /var/log/app.log
strace -e trace=openat,read,write,fsync -p PID
~~~

Available fields and counters depend on kernel version, permissions, and installed tools. A major page fault may require I/O to load data; a minor fault is usually resolved without reading data from storage, though detailed interpretation depends on mapping type.

## 33. Observing dentry and inode caches

The kernel does not provide a single universal, stable interface for all internal dentry/inode cache details. On Linux, you can view summary statistics via `/proc/slabinfo` or the `slabtop` tool:

~~~bash
sudo slabtop
grep -E 'dentry|inode' /proc/slabinfo
~~~

Slab cache names can vary by kernel and file system. Slab statistics show kernel object allocation counts; they do not tell you whether a specific path will hit or miss.

To investigate slow path lookups, combine `strace`, `perf`, tracepoints, or eBPF tools compatible with the kernel. Avoid drawing conclusions from a single total dentry/inode count without inspecting the workload and reclaim rate.

## 34. Experiment: first file read vs. second file read

A simple experiment:

1. Pick a file larger than the application's working buffers, yet not too large for the test environment.
2. Read the file sequentially and measure elapsed time and throughput.
3. Read it again immediately while the data may still sit in the page cache.
4. Compare elapsed times and device I/O.
5. Repeat with another file or after memory pressure.

The second read can be faster due to page cache hits. However, results are affected by read-ahead, storage caches, CPU caches, the file system, compression, background I/O, and memory pressure.

Do not use `drop_caches` on production machines. If you need cold-cache testing, perform it only in a controlled lab environment and understand that the command affects the entire system.

## 35. Experiment: buffered write vs. fsync

Compare two programs:

- Program A writes data with `write()` and measures the time until `write()` returns.
- Program B writes the same amount of data, calls `fsync()`, and measures total time including synchronization.

Program A can report short times because data is copied into the page cache. Program B includes the wait for data synchronization per file system/storage semantics.

`fsync` timings depend on the device, write cache, file system, mount options, and batching. Repeat across multiple batch sizes to observe the trade-off between throughput and durability.

## 36. Scenario: two processes modifying one file concurrently

Suppose Process A and Process B both open `config.json`:

1. A reads the current contents.
2. B reads the same contents.
3. A writes a new version.
4. B writes a version built from the old copy.

If B writes after A, A's data can be overwritten. The page cache lets both access the same file data, yet does not automatically detect logical conflicts.

Design approaches:

- Use file locks or application-level locks.
- Write a temporary file and atomic rename.
- Use version numbers / compare-and-swap logic.
- Store data in a database if transactions are needed.
- Design an append-only log if suitable.

Atomic rename replaces a file version in the namespace; it does not merge concurrent updates derived from the same stale base version.

## 37. Scenario: file deleted yet space does not decrease

A process opens a large log file. An administrator deletes the filename to free space, yet file system free space does not increase.

Explanation:

- `unlink()` removes the directory entry.
- The process's file descriptor still references the file object/inode.
- Data is reclaimed only when the link count reaches 0 and no open references remain.

Check with `lsof` or an equivalent tool to find deleted files still held by a process. Once the process closes the descriptor or exits, the file system can reclaim the blocks.

## 38. Scenario: data already read from file is lost after a crash

One process calls `write()`, and another process reads the new data. Power fails before writeback finishes.

This can happen because:

- `write()` updated the page cache.
- The reader observed the new data in RAM.
- Dirty pages were not yet durably flushed.
- Power loss wiped dirty contents not yet written to the device.

If an application requires durability, use `fsync()`/`fdatasync()` and design an appropriate sync order. For newly created files or renames, you may need to `fsync` both the file and the parent directory. The device must properly honor flush semantics.

## 39. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| Dentry cache holds file contents | Dentry cache assists name resolution; page cache holds contents |
| Inode stores the filename | Inode represents the object; names reside in directory entries/dentries |
| `write()` returning means data reached the SSD | Buffered writes often only update the page cache |
| `fsync()` clears the page cache | `fsync` requests durability sync; clean cached pages can remain |
| `unlink()` always frees blocks immediately | Open files can still retain the inode and data |
| `mmap` bypasses the page cache | File-backed `mmap` on Linux normally cooperates with the page cache |
| `MAP_PRIVATE` writes changes back to the original file | `MAP_PRIVATE` uses copy-on-write; changes are not written back to the file |
| Page cache using RAM is wasted RAM | Clean pages can be reclaimed when applications need RAM |
| Cache hit means permission checks are skipped | Authorization must still follow security rules |
| NFS writes appear immediately on every client | Cache and consistency semantics depend on protocol/version/configuration |
| Atomic rename means crash durable | Atomic visibility and durability are two different guarantees |

## 40. Design and diagnostic checklist

- [ ] Distinguished dentry, inode, file object, and file descriptor?
- [ ] Identified which data sits in the page cache and which metadata is cached?
- [ ] Understood the VFS/path lookup path for the workload under investigation?
- [ ] Separated buffered write from writeback and `fsync`?
- [ ] Defined the application's visibility and durability requirements separately?
- [ ] Checked whether the application needs `fsync` on both file and directory after create/rename?
- [ ] Checked whether multiple processes update the file concurrently, and what the lock/version protocol is?
- [ ] Used `mmap`, `MAP_SHARED`, or `MAP_PRIVATE` with proper semantics?
- [ ] Checked whether `O_DIRECT` is mixed with buffered I/O on the same file region?
- [ ] Checked truncation and open file descriptors?
- [ ] Verified network file system cache timeouts, leases, or close-to-open behavior?
- [ ] Monitored `Dirty`, `Writeback`, page faults, reclaim, and I/O latency?
- [ ] Distinguished host memory from cgroup memory accounting?
- [ ] Checked dentry/inode slabs and path lookups when metadata lookups are slow?
- [ ] Tested crash/recovery if the application depends on durability?

## 41. Connecting to memory, I/O, and reliability

Page cache, dentry cache, and inode cache optimize three distinct kinds of work. The dentry cache speeds up name resolution in the namespace; the inode cache retains objects and metadata; the page cache holds file contents. VFS connects these objects to system calls and file system implementations. Buffered I/O and file-backed `mmap` usually use the page cache; writeback pushes dirty data to storage; `fsync`/`fdatasync` express durability requests; direct I/O can reduce or bypass the data page cache depending on platform conditions.

Observable consistency must be analyzed by access path and scope: processes on the same kernel, mappings of the same file, open file descriptors, or clients of a network file system. Data can be visible in the page cache without yet being durable; a name can be unlinked while the inode is still retained; an NFS/SMB replica may need revalidation before seeing changes from another client.

When designing applications that use files, clearly specify **which object is shared, which updates must be atomic, when other processes must see changes, and when data must be durable**. Then select locking/versioning, rename, `mmap` synchronization, `fsync`, and file system policies accordingly. This allows leveraging caches for performance while preserving observable semantics and data reliability.
