# File-Backed Memory Mapping and Anonymous Mapping

Memory mapping allows a process to use virtual addresses to access a region of data managed by the kernel. With a file-backed mapping, the virtual address region is associated with the contents of a file. With an anonymous mapping, the memory region is not backed by an ordinary file; it is typically used for private heaps, large buffers, inter-process shared memory, or data structures allocated at page granularity.

On Unix-like systems, the `mmap()` call creates a mapping in a process's address space. The kernel usually loads pages on demand when the program accesses them, rather than reading the entire file at the time of the call. This mechanism directly connects virtual memory, page tables, the page cache, page faults, and the filesystem.

The two most important flags are `MAP_SHARED` and `MAP_PRIVATE`. A shared mapping allows modifications to be shared across related mappings and potentially written back to the file. A private mapping provides copy-on-write semantics: modifications by the process do not alter the file's contents or other private mappings.

This lesson explains how to create, protect, synchronize, and release mappings; distinguishes file-backed mappings from anonymous mappings; analyzes page faults, the page cache, and copy-on-write; and presents error cases such as accessing regions past the end of a file. Learners will practice in C on Linux/POSIX and learn when memory mapping is more suitable than `read()`/`write()`.

## 1. Memory mappings in the virtual address space

Each process sees its own virtual address space. A virtual address region can be associated by the kernel with:

- Physical memory pages currently in RAM.
- File-backed pages obtained from the page cache.
- Anonymous pages allocated when needed.
- A region without physical pages yet, but with permissions and mapping metadata configured.

Page tables describe how virtual addresses translate to physical addresses and which access permissions are allowed. When the program accesses an unloaded page or violates permissions, the CPU raises a page fault for the kernel to handle.

    Process
    +--------------------------------------+
    | Virtual address space                |
    |                                      |
    | 0x7000...  +----------------------+  |
    |            | File mapping         |------> File / page cache
    |            +----------------------+  |
    |                                      |
    | 0x6000...  +----------------------+  |
    |            | Anonymous mapping    |------> Anonymous pages
    |            +----------------------+  |
    +--------------------------------------+
                         |
                         v
                     Page table
                         |
                         v
                    RAM / storage

This diagram only illustrates conceptual relationships. The kernel can map multiple virtual addresses to the same physical page, change mappings over time, or defer allocating physical pages until an access occurs.

### 1.1. A mapping is metadata plus access permissions

Calling `mmap()` does not mean all data is immediately read into RAM. The kernel creates a mapping region with information such as:

- Virtual address range.
- Backing file or backing store type.
- Starting offset in the file.
- Mapping length.
- Read, write, and execute permissions.
- Shared or private semantics.
- Information needed to handle page faults.

Only when the program accesses individual pages does the kernel load pages from the file, allocate zero-filled pages, or create copy-on-write copies.

### 1.2. A mapping is not a physical address

The pointer returned by `mmap()` is a virtual address in the calling process. Do not treat it as a physical address or assume another process has the same virtual address.

Two processes can map the same file offset at two different virtual addresses while still sharing the same physical pages when using `MAP_SHARED`.

## 2. The mmap() call

On POSIX, the prototype typically looks like:

~~~c
#include <sys/mman.h>

void *mmap(void *addr, size_t length, int prot,
           int flags, int fd, off_t offset);
~~~

Parameters:

| Parameter | Meaning |
|---|---|
| `addr` | Suggested address to place the mapping; typically pass `NULL` so the kernel chooses |
| `length` | Size of the virtual address region to map |
| `prot` | Access permissions such as `PROT_READ`, `PROT_WRITE`, `PROT_EXEC` |
| `flags` | Semantics such as `MAP_SHARED`, `MAP_PRIVATE`, `MAP_ANONYMOUS` |
| `fd` | File descriptor of the mapped file; ignored for anonymous mappings on supporting systems |
| `offset` | Starting byte offset in the file, which must satisfy alignment requirements |

On success, `mmap()` returns the starting address of the mapping. On failure, it returns `MAP_FAILED` and sets `errno`.

Do not check for errors by comparing the pointer against `NULL`; `NULL` is not the standard error return value of `mmap()`.

### 2.1. Length and offset alignment

`length` is the number of bytes the application wants to map. `offset` in the file generally must be a multiple of the page size. You can obtain the page size using `sysconf(_SC_PAGE_SIZE)` on POSIX.

If the data to access begins at a non-page-aligned offset, the application can:

1. Round the offset down to a multiple of the page size.
2. Compute the delta from the start of the mapping to the needed data.
3. Map `length + delta` bytes.
4. Use `mapping_pointer + delta` to access the data.
5. When releasing, pass the original mapping start address and the appropriate length to `munmap()`.

Example: need to access from offset 5000 with page size 4096. The mapped offset can be 4096 and delta is 904 bytes.

Before mapping, check the file descriptor, file size, and the `offset + length` calculation. With untrusted input, check for integer overflow before computing `delta + length`; ensure the accessed range lies within the file and handle the possibility of concurrent file truncation.

### 2.2. Address hint

Usually pass `NULL` so the kernel selects a suitable free address range. Passing a specific address does not guarantee the kernel will always place the mapping at that exact address.

`MAP_FIXED` forces placing the mapping at the exact address and may replace existing mappings in that range on supporting systems. Misuse can overwrite other mappings or corrupt process state. Use it only when actively managing the address range.

## 3. Protection permissions with prot

`prot` specifies the types of access permitted on the mapping:

| Flag | Meaning |
|---|---|
| `PROT_NONE` | Disallow reading, writing, and executing |
| `PROT_READ` | Allow reading |
| `PROT_WRITE` | Allow writing |
| `PROT_EXEC` | Allow executing instructions |

Permissions can be combined, such as `PROT_READ | PROT_WRITE`.

Mapping permissions must be compatible with the mapping type, file descriptor, and operating system policies. For example, a writable shared mapping usually requires the file descriptor to be opened with write permission.

### 3.1. Mapping permissions do not replace file permissions

File access permissions are checked when opening the file and creating the mapping according to operating system rules. Afterward, page protection controls access through the virtual address range.

Do not treat `PROT_READ` as content authentication or `PROT_WRITE` as durable write permission. These are memory access permissions; storage semantics also depend on `MAP_SHARED`, the filesystem, and synchronization.

### 3.2. The W^X principle

Many systems enforce the Write XOR Execute (W^X) policy: a memory region should not be simultaneously writable and executable. This reduces the risk of data being written and then executed as code.

Do not create `PROT_WRITE | PROT_EXEC` mappings without a special requirement and appropriate security controls. When dynamic code generation is needed, runtimes typically allocate writable memory, write the contents, and then switch to execute permission per platform policy.

## 4. File-backed mappings

A file-backed mapping associates a virtual address range with a portion of a file. When the program reads an address in the mapping, the kernel can retrieve the corresponding page from the page cache or read data from the device into RAM.

For example, mapping a file with contents:

    offset 0       +-----------------------+
                   | Header                |
    offset 4096    +-----------------------+
                   | Record 0              |
                   | Record 1              |
                   | Record 2              |
                   | ...                   |
                   +-----------------------+

The application can access bytes like a contiguous memory buffer, while the data remains backed by the file according to offset and mapping semantics.

### 4.1. Using a mapping to read a file

A program can:

1. `open()` the file in read mode.
2. Use `fstat()` to obtain its size.
3. Check that the size is suitable and nonzero before mapping.
4. Call `mmap()` with `PROT_READ` and `MAP_PRIVATE`.
5. Access bytes through the pointer.
6. Call `munmap()` and `close()`.

If the mapping starts at virtual address `A` and corresponds to file offset `O`, address `A + d` corresponds to file offset `O + d`, provided `d` lies within the mapping bounds. This relationship lets applications access records by offset; when the required offset is not page-aligned, use the mapping base plus delta as explained in the alignment section above.

The file descriptor can be closed after the mapping succeeds; the mapping persists according to system semantics. Still, keeping the descriptor open throughout operations can make lifecycle management and file synchronization clearer.

### 4.2. A mapping does not guarantee the entire file remains intact

Another process can modify or truncate the file while the mapping is in use. If an application needs a stable snapshot, it must design locking, versioning, copying, or an appropriate update protocol.

A mapping only provides a memory-based access view of data; it does not automatically create a transaction or immutable snapshot.

## 5. MAP_SHARED

`MAP_SHARED` creates a mapping where changes are shared across other compatible mappings of the same file region, and changes can be written back to the file via writeback mechanisms.

    Process A                         Process B
    MAP_SHARED                        MAP_SHARED
        |                                 |
        v                                 v
    Virtual address A                Virtual address B
        |                                 |
        +---------------+-----------------+
                        |
                        v
                  Shared page cache
                        |
                        v
                      File

### 5.1. Observing changes from another process

If two processes map the same file region with `MAP_SHARED`, writes by one process to the shared region can be observed by the other process through its mapping.

Do not interpret this as meaning every read on every CPU immediately sees data in a desired application order. When multiple writers exist, proper synchronization and memory ordering are needed.

### 5.2. Writing changes to the file

Modifications through a shared mapping mark pages dirty, and the kernel can write them back to the file later. Writing may occur asynchronously under writeback policies.

If an application needs to wait for the mapped region to flush, it can use `msync()` with `MS_SYNC`. To satisfy application durability requirements, you must also account for filesystem metadata, device write caches, and call `fsync()` on the file descriptor when needed.

### 5.3. MAP_SHARED is not a transaction

If an application updates multiple fields in a structure, another process can observe intermediate states without a synchronization protocol. `MAP_SHARED` does not guarantee atomicity across a group of writes.

Use process-shared mutexes, semaphores, or suitable synchronization primitives when multiple processes access shared data structures concurrently.

## 6. MAP_PRIVATE and copy-on-write

`MAP_PRIVATE` creates a mapping whose modifications are private to the process. Initially, pages can be read from the shared file-backed page cache. When the process writes to a page, the kernel creates a private copy using copy-on-write (COW).

    File / page cache
          |
          +--------------------+
          |                    |
          v                    v
       Process A             Process B
       MAP_PRIVATE           MAP_PRIVATE
          |                    |
       read shared page     read shared page
          |
       first write
          |
          v
       private copy

Once COW occurs, modifications in the private mapping are not written back to the file and are not shared like `MAP_SHARED` changes.

### 6.1. When does COW happen?

Private mappings can initially share read-only pages. When the process writes to a page, a page fault occurs because the page is not writable under the current mapping. The kernel allocates a private page, copies the needed contents, updates the page table, and resumes the write instruction.

The entire mapping is not copied when `mmap()` is called. COW happens page by page upon writes.

### 6.2. MAP_PRIVATE is not an immediate full copy

If you only read a private mapping, pages can continue sharing data from the page cache. Private memory cost is incurred only for written pages or cases requiring private pages.

This is useful when reading file data and making temporary in-memory edits without altering the original file.

### 6.3. Concurrent changes to the underlying file

If another process modifies the file while a process holds a `MAP_PRIVATE` mapping, whether those changes are visible in regions not yet touched by COW can depend on the operating system and timing. POSIX does not provide an immutable snapshot merely from `MAP_PRIVATE`.

Do not use `MAP_PRIVATE` as a consistent snapshot mechanism for a file being updated concurrently. Use locking, versioned files, copying, or filesystem snapshots if required by the workload.

## 7. Anonymous mappings

An anonymous mapping is a virtual address region not backed by an ordinary file. On Linux/POSIX, it can be created using `MAP_ANONYMOUS` (some older systems use `MAP_ANON`).

Example:

~~~c
#include <sys/mman.h>
#include <unistd.h>
#include <stdio.h>
#include <string.h>

int main(void) {
    size_t length = 4 * 4096;
    char *memory = mmap(NULL, length,
                        PROT_READ | PROT_WRITE,
                        MAP_PRIVATE | MAP_ANONYMOUS,
                        -1, 0);
    if (memory == MAP_FAILED) {
        perror("mmap");
        return 1;
    }

    strcpy(memory, "anonymous memory");
    puts(memory);

    if (munmap(memory, length) < 0) {
        perror("munmap");
        return 1;
    }
    return 0;
}
~~~

With anonymous mappings, `fd` is typically `-1` and `offset` is `0`; these values are ignored per platform semantics. Newly allocated memory contains zero-filled contents under operating system rules.

### 7.1. Anonymous private mappings

`MAP_PRIVATE | MAP_ANONYMOUS` creates a process-private memory region. It suits:

- Large buffers with clear lifecycles.
- Memory regions needing page alignment.
- Arenas or custom allocators.
- Temporary memory for data processing algorithms.
- Guard pages or reserved regions combined with `mprotect()`.

It does not automatically share data with other processes.

To observe demand allocation, you can write to each page using `memset()` instead of merely creating the mapping. Touching the whole region forces pages to become resident; creating a mapping without accessing every page usually does not force the kernel to allocate private physical pages for the whole range.

### 7.2. Anonymous shared mappings

`MAP_SHARED | MAP_ANONYMOUS` creates a memory region without file backing that can be shared across related mappings, such as a child process after `fork()`.

Model:

    Parent
      |
      | mmap(MAP_SHARED | MAP_ANONYMOUS)
      v
    Shared anonymous pages
      ^
      | fork()
      |
    Child

After `fork()`, parent and child can access the same shared anonymous region. Synchronization is needed if multiple processes read/write concurrently.

### 7.3. Anonymous mappings and the heap

The traditional heap is managed by the runtime's allocator; on Linux, the allocator may use `brk()` or `mmap()` depending on size and strategy. Not every `malloc()` creates a separate `mmap`.

Calling `mmap()` directly is useful when an application needs page-level control over regions, protection, sharing, or independent lifetimes. However, it does not replace a general-purpose allocator for small objects.

## 8. Comparing file-backed and anonymous mappings

| Criterion | File-backed mapping | Anonymous mapping |
|---|---|---|
| Backing | File and page cache/filesystem | Not attached to an ordinary file |
| Initial content | Read from file by offset | New pages are zero-filled when allocated |
| Persistence | `MAP_SHARED` can write changes back to file | Not automatically persisted to a file |
| Sharing | `MAP_SHARED` or mapping the file across processes | `MAP_SHARED` can share across related mappings |
| Copy-on-write | `MAP_PRIVATE` | `MAP_PRIVATE` and `fork()` can also use COW |
| Use cases | Indexes, large files, databases, parsers | Buffers, IPC, allocators, scratch space |
| Durability sync | `msync()`/`fsync()` as required | Requires separate storage mechanism if persistence is needed |

### 8.1. Choosing a mapping type

Choose a file-backed mapping when data already exists in a file and the application needs offset-based access or sharing via the page cache.

Choose an anonymous mapping when the application needs fresh memory not tied to a file, wants page protection control, or wants to share memory among related processes without creating temporary files.

If data must be persisted, an anonymous mapping alone does not fulfill that requirement. The application must write data out to a file or use an appropriate persistent memory mechanism.

## 9. Demand paging and page faults

Memory mappings commonly use demand paging: the kernel only sets up or loads pages when the program actually accesses them. The first access to a page can trigger a page fault.

### 9.1. Minor page fault

A minor fault is handled without reading the page from storage. Examples:

- The page is already in the page cache but not yet mapped into the process's page table.
- A zero page or anonymous page can be satisfied by updating mappings/allocating a page.
- Permission or mapping state needs updating.

Minor faults still consume CPU and kernel handling time, though they are generally much cheaper than reading data from a device.

### 9.2. Major page fault

A major fault requires I/O to retrieve data from backing storage or wait for corresponding I/O to finish. With file mappings, if a page is absent from the page cache, the kernel may have to read the page from the device.

Major faults typically have much higher latency than minor faults, though exact counter classification depends on the operating system and tools.

### 9.3. A page fault is not always a program bug

Page faults are a normal mechanism for implementing demand paging and copy-on-write. Only when the kernel cannot resolve a valid access—such as an unmapped address or disallowed permissions—does the process receive a signal like `SIGSEGV`.

With truncated file mappings, accessing certain pages can raise `SIGBUS`.

### 9.4. Page-by-page faulting

If a program sequentially scans a large file, pages are loaded gradually. If accesses are random, page faults can scatter and hurt locality.

Base page size, huge pages, read-ahead, and cache state all affect fault counts and actual cost.

## 10. The page cache and file mappings

The page cache is the kernel's cache for file contents. File-backed mappings typically access pages managed in the page cache; buffered `read()`/`write()` also commonly use the same cache.

    File on storage
          |
          v
       Page cache
          |
          +------------------+
          |                  |
          v                  v
      read() buffer       mmap() region
          |                  |
          v                  v
       Application        Application

This allows multiple file access methods to share cached data. Still, applications must understand filesystem semantics, direct I/O, concurrent writes, and synchronization.

### 10.1. mmap() does not mean absolute zero-copy

Mappings can avoid an explicit copy from a kernel buffer to a user buffer as in standard buffered `read()`. However, data may still need to be read from storage, mapped into page tables, trigger page faults, and traverse the cache hierarchy.

Applications may also create extra copies while parsing, transforming, or serializing data. Therefore, do not assert that `mmap()` is always faster than `read()`.

### 10.2. Buffered read and mmap can share the page cache

If one process reads a file with `read()` and another maps the file, the page cache can serve both. Net benefit depends on access patterns, system call overhead, copying, page faults, parsers, and memory pressure.

### 10.3. Direct I/O is a different path

`O_DIRECT` attempts to minimize or bypass the page cache for file I/O subject to system constraints. It imposes its own alignment requirements and semantics. Do not mix direct I/O with mappings on the same file region without understanding the platform's coherence and synchronization rules.

## 11. Copy-on-write and fork()

`fork()` creates a child process whose initial address space matches the parent process. The kernel usually uses copy-on-write to avoid immediately copying all physical pages.

    Before fork:
       Parent page table ---> Physical page A

    After fork:
       Parent page table ---> Physical page A
       Child page table  ---> Physical page A
                              (read-only/COW)

    When Child writes:
       Parent page table ---> Physical page A
       Child page table  ---> Physical page B

For private anonymous pages and `MAP_PRIVATE` file mappings, COW lets parent and child initially share read-only pages; when either writes, the kernel creates a private copy.

### 11.1. Cost of COW

COW reduces `fork` cost when the child soon calls `exec()` or only reads data. However, if many pages are written after `fork`:

- The kernel must allocate new pages.
- Page contents may need copying.
- Page tables and TLBs may require updating.
- Process RSS can grow.
- Page faults and memory bandwidth usage rise.

Thus, `fork()` on a process with a large address space can still incur significant cost even though pages are not copied upfront.

### 11.2. Shared mappings across fork()

`MAP_SHARED` mappings retain shared semantics across `fork()`: parent and child can observe modifications on the same shared region. `MAP_PRIVATE` mappings retain private semantics and use COW on write.

## 12. Sharing anonymous mappings between processes

The following example creates an integer in a shared anonymous mapping, then calls `fork()` so the child updates it and the parent reads the result after `waitpid()`.

~~~c
#include <sys/mman.h>
#include <sys/wait.h>
#include <unistd.h>
#include <stdio.h>
#include <stdlib.h>

int main(void) {
    int *shared = mmap(NULL, sizeof(*shared),
                       PROT_READ | PROT_WRITE,
                       MAP_SHARED | MAP_ANONYMOUS,
                       -1, 0);
    if (shared == MAP_FAILED) {
        perror("mmap");
        return 1;
    }

    *shared = 10;
    pid_t pid = fork();
    if (pid < 0) {
        perror("fork");
        munmap(shared, sizeof(*shared));
        return 1;
    }

    if (pid == 0) {
        *shared = 42;
        _exit(0);
    }

    if (waitpid(pid, NULL, 0) < 0) {
        perror("waitpid");
        munmap(shared, sizeof(*shared));
        return 1;
    }

    printf("shared value = %d\n", *shared);
    munmap(shared, sizeof(*shared));
    return 0;
}
~~~

The parent reads 42 after the child exits. `waitpid()` provides a process lifecycle synchronization point in this example. If parent and child access the shared region concurrently, process-shared synchronization primitives are required; `MAP_SHARED` alone does not guarantee race freedom.

## 13. Releasing a mapping with munmap()

Prototype:

~~~c
#include <sys/mman.h>

int munmap(void *addr, size_t length);
~~~

`munmap()` tears down mappings in the specified address range. After unmapping, the program must not dereference the old pointer.

### 13.1. Managing the original base address properly

If an application maps starting from a rounded offset and adds `delta` to obtain the data pointer, it must pass the original mapping base address to `munmap()`, not the pointer with `delta` added.

    mapping_base = mmap(...)
    data_pointer = mapping_base + delta

    munmap(mapping_base, mapped_length)

Do not use:

    munmap(data_pointer, mapped_length)

unless `data_pointer` happens to be the original mapping start address.

### 13.2. Partial unmapping

POSIX permits unmapping a portion of a mapped address range subject to page-alignment conditions. The remaining region stays mapped. This is useful for large mappings, though it makes pointer and range management more complex.

### 13.3. Closing the file descriptor

After `mmap()` succeeds, you can `close()` the file descriptor and the mapping remains valid. The mapping retains a reference to the backing object per kernel semantics. However, if you need to call `fsync()` or perform other file operations, the application should keep or open an appropriate descriptor.

## 14. Changing permissions with mprotect()

`mprotect()` alters access permissions for a range of mapped pages:

~~~c
#include <sys/mman.h>

int mprotect(void *addr, size_t length, int prot);
~~~

The starting address usually must align to a page boundary. The modified region must fall within valid mappings and obey operating system constraints.

### 14.1. Guard pages

A common technique is placing a `PROT_NONE` page next to a buffer or stack to detect out-of-bounds accesses:

    +-------------------------+
    | Guard page: PROT_NONE   |  <-- access triggers fault
    +-------------------------+
    | Usable memory           |
    |                         |
    +-------------------------+

If the program steps past usable memory into the guard page, the CPU raises a fault and the kernel usually delivers `SIGSEGV`. This is an access-bug detection technique, not a business error-handling mechanism.

### 14.2. Switching permissions after writing

A dynamic code-generation runtime can map writable memory, write the code, then switch permissions to executable and remove write permission. This supports the W^X principle.

Do not arbitrarily change permissions on shared data regions or while other threads are still accessing them. Changing page protection affects all accesses to that mapped region within the process.

## 15. Synchronizing shared mappings to files with msync()

Prototype:

~~~c
#include <sys/mman.h>

int msync(void *addr, size_t length, int flags);
~~~

`msync()` requests synchronizing modifications in a mapped file region according to `flags`:

- `MS_SYNC`: wait for synchronization to complete before returning.
- `MS_ASYNC`: request asynchronous synchronization as supported by the system.
- `MS_INVALIDATE`: request invalidating cached copies as appropriate under platform semantics.

### 15.1. msync() applies to file-backed mappings

`msync()` is used with appropriate mappings, particularly shared file mappings. It does not turn `MAP_PRIVATE` changes into changes in the underlying file.

The starting address must satisfy system alignment requirements; `length` defines the range to sync. When syncing an entire file, the application must compute the exact mapped range or use appropriate file operations.

### 15.2. MS_SYNC and durability

`MS_SYNC` waits for the kernel to finish syncing the mapped region per filesystem semantics. If an application needs durability across power loss, it must also consider metadata and device write caches. A common sequence is `msync(MS_SYNC)` on the data region followed by `fsync()` on the file descriptor when file-level durability guarantees are required.

Do not assume that writing through a `MAP_SHARED` pointer guarantees the data is already durable on storage media.

### 15.3. msync() is not a transaction

`msync()` does not provide atomic commits across multiple regions or multiple data fields. If another process reads concurrently, it may still observe partially updated state. A separate synchronization protocol is needed to maintain invariants.

### 15.4. Anonymous mappings

Anonymous mappings have no ordinary file for `msync()` to flush to. To persist contents, the application must serialize or copy data to an appropriate backing store.

## 16. File truncation and SIGBUS

A significant hazard with file-backed mappings is that the file can be truncated after the mapping is created.

Suppose:

1. Process A maps 1 MiB of a file.
2. Process B truncates the file down to 4 KiB.
3. Process A accesses a page lying entirely past the new EOF.

On Linux, accessing mapped pages corresponding to the truncated file portion can trigger `SIGBUS`. This signal differs from `SIGSEGV` and usually indicates an access that cannot be satisfied by the backing object.

### 16.1. Partial final page

If the file size is not a multiple of the page size, the remainder of the last page past EOF is read as zero bytes under Linux semantics; changes written past EOF in that partial last page are not written to the file.

Accessing a whole page lying beyond the end of the file can raise `SIGBUS`. Do not rely on tail zero-fill behavior to assume any address past EOF is safe.

### 16.2. Avoid truncating files while mappings are active

If one process might truncate or replace a file, mapping processes need a coordination protocol:

- Hold locks or a reference protocol while mappings are in use.
- Use a new file and atomic rename under a versioned-file design.
- Use a synchronized version/length header.
- Do not access regions that may shrink while mappings are active.
- Catch and handle `SIGBUS` if the application has suitable recovery logic.

A signal handler cannot turn an unbacked mapping back into valid data. Prevention via a file lifecycle protocol is generally safer.

### 16.3. File growth

If a file grows after a mapping is created, the existing mapped range may cover only part of the new size. To access the extended region, the application generally must create a mapping with an appropriate `length`; never access beyond the mapped bounds merely because the file grew.

## 17. Synchronizing across processes using MAP_SHARED

`MAP_SHARED` shares bytes; it does not provide mutual exclusion or atomic transactions.

If two processes both increment a counter:

    counter = counter + 1

This operation can consist of a load, an add, and a store. Two processes can read the old value together and write back the same result, losing an update.

### 17.1. Process-shared mutexes

POSIX pthread mutexes can be configured for inter-process sharing if the mutex resides in shared memory and is initialized with `PTHREAD_PROCESS_SHARED`.

~~~c
#include <pthread.h>
#include <sys/mman.h>
#include <unistd.h>
#include <stdio.h>

typedef struct {
    pthread_mutex_t mutex;
    unsigned long counter;
} SharedState;

int main(void) {
    SharedState *state = mmap(NULL, sizeof(*state),
                              PROT_READ | PROT_WRITE,
                              MAP_SHARED | MAP_ANONYMOUS,
                              -1, 0);
    if (state == MAP_FAILED) {
        perror("mmap");
        return 1;
    }

    pthread_mutexattr_t attr;
    if (pthread_mutexattr_init(&attr) != 0 ||
        pthread_mutexattr_setpshared(&attr, PTHREAD_PROCESS_SHARED) != 0 ||
        pthread_mutex_init(&state->mutex, &attr) != 0) {
        fprintf(stderr, "mutex initialization failed\n");
        munmap(state, sizeof(*state));
        return 1;
    }
    pthread_mutexattr_destroy(&attr);
    state->counter = 0;

    /* Processes sharing the mapping lock the mutex before updating. */
    pthread_mutex_lock(&state->mutex);
    state->counter++;
    pthread_mutex_unlock(&state->mutex);

    pthread_mutex_destroy(&state->mutex);
    munmap(state, sizeof(*state));
    return 0;
}
~~~

This snippet illustrates how to initialize a process-shared mutex inside a shared mapping. In real applications, do not destroy the mutex while another process is still using it; implement complete initialization, shutdown, and error-handling protocols. Some platforms do not support all mutex attributes.

### 17.2. Process-shared semaphores

Unnamed POSIX semaphores can be initialized inside a shared mapping with nonzero `pshared` on supporting systems. They can be used for producer/consumer signaling between processes.

### 17.3. Atomics and memory ordering

Atomic operations can be helpful for simple counters or states, though you must verify ABI, alignment, lock-free guarantees, and inter-process semantics on the target platform. Do not assume every atomic object in every runtime is safe to share across processes merely because it is safe across threads.

The `volatile` keyword does not replace mutexes, semaphores, or atomic synchronization.

## 18. Example: reading a file with MAP_PRIVATE

The following example maps a file read-only. The program checks the file size before mapping to avoid a `length` of 0.

~~~c
#define _FILE_OFFSET_BITS 64
#include <sys/mman.h>
#include <sys/stat.h>
#include <fcntl.h>
#include <unistd.h>
#include <stdio.h>
#include <stdlib.h>

int main(int argc, char **argv) {
    if (argc != 2) {
        fprintf(stderr, "usage: %s FILE\n", argv[0]);
        return 2;
    }

    int fd = open(argv[1], O_RDONLY);
    if (fd < 0) {
        perror("open");
        return 1;
    }

    struct stat st;
    if (fstat(fd, &st) < 0) {
        perror("fstat");
        close(fd);
        return 1;
    }

    if (!S_ISREG(st.st_mode) || st.st_size <= 0) {
        fprintf(stderr, "expected a non-empty regular file\n");
        close(fd);
        return 1;
    }

    size_t length = (size_t)st.st_size;
    if ((off_t)length != st.st_size) {
        fprintf(stderr, "file is too large for this process\n");
        close(fd);
        return 1;
    }

    unsigned char *data = mmap(NULL, length, PROT_READ,
                               MAP_PRIVATE, fd, 0);
    if (data == MAP_FAILED) {
        perror("mmap");
        close(fd);
        return 1;
    }

    /* Example: count newline bytes. */
    size_t lines = 0;
    for (size_t i = 0; i < length; ++i) {
        if (data[i] == '\n') {
            lines++;
        }
    }
    printf("newline count = %zu\n", lines);

    if (munmap(data, length) < 0) {
        perror("munmap");
        close(fd);
        return 1;
    }
    close(fd);
    return 0;
}
~~~

### 18.1. Assuming the file is not modified

The example retrieves the size via `fstat()` and then maps it. If another process truncates the file after this step, accessing the cut region can raise `SIGBUS`. In multi-writer environments, use locking or a file-lifecycle protection protocol.

### 18.2. Empty files

You cannot ordinarily create a mapping with `length` equal to 0; `mmap()` will fail. Programs must handle empty files before calling `mmap()`.

## 19. Example: writing a file with MAP_SHARED

This example creates a temporary file, extends it to one page, maps it shared, writes a message, and synchronizes the mapped region.

~~~c
#define _POSIX_C_SOURCE 200809L
#include <sys/mman.h>
#include <fcntl.h>
#include <unistd.h>
#include <stdio.h>
#include <stdlib.h>
#include <string.h>

int main(void) {
    char path[] = "/tmp/mmap-shared-XXXXXX";
    int fd = mkstemp(path);
    if (fd < 0) {
        perror("mkstemp");
        return 1;
    }

    size_t length = 4096;
    if (ftruncate(fd, (off_t)length) < 0) {
        perror("ftruncate");
        close(fd);
        unlink(path);
        return 1;
    }

    char *data = mmap(NULL, length, PROT_READ | PROT_WRITE,
                      MAP_SHARED, fd, 0);
    if (data == MAP_FAILED) {
        perror("mmap");
        close(fd);
        unlink(path);
        return 1;
    }

    const char message[] = "shared mapping example";
    memcpy(data, message, sizeof(message));

    if (msync(data, length, MS_SYNC) < 0) {
        perror("msync");
        munmap(data, length);
        close(fd);
        unlink(path);
        return 1;
    }

    if (fsync(fd) < 0) {
        perror("fsync");
        munmap(data, length);
        close(fd);
        unlink(path);
        return 1;
    }

    printf("file updated: %s\n", path);
    munmap(data, length);
    close(fd);
    unlink(path);
    return 0;
}
~~~

This demonstrates the data synchronization path. Calling `msync(MS_SYNC)` and `fsync()` does not turn multiple writes into an atomic transaction; if crash consistency is required, the application must design an on-disk format, write ordering, and recovery protocol.

## 20. Example: copy-on-write with MAP_PRIVATE

This example creates an anonymous private mapping before `fork()`. The child writes a new value; the parent still sees the original value after the child exits.

~~~c
#include <sys/mman.h>
#include <sys/wait.h>
#include <unistd.h>
#include <stdio.h>
#include <stdlib.h>

int main(void) {
    int *value = mmap(NULL, sizeof(*value),
                      PROT_READ | PROT_WRITE,
                      MAP_PRIVATE | MAP_ANONYMOUS,
                      -1, 0);
    if (value == MAP_FAILED) {
        perror("mmap");
        return 1;
    }

    *value = 10;
    pid_t pid = fork();
    if (pid < 0) {
        perror("fork");
        munmap(value, sizeof(*value));
        return 1;
    }

    if (pid == 0) {
        *value = 42; /* triggers COW in child */
        dprintf(STDOUT_FILENO, "child value = %d\n", *value);
        _exit(0);
    }

    if (waitpid(pid, NULL, 0) < 0) {
        perror("waitpid");
        munmap(value, sizeof(*value));
        return 1;
    }

    printf("parent value = %d\n", *value);
    munmap(value, sizeof(*value));
    return 0;
}
~~~

The expected output is child printing 42 and parent printing 10. Each process gets its own changes after COW. The example uses `dprintf()` in the child to avoid duplicating buffered `stdout` across `fork()`.

## 21. mmap() vs. read()/write()

Neither API is universally faster. Choose based on access patterns, data size, lifecycle, and synchronization requirements.

| Criterion | `mmap()` | `read()`/`write()` |
|---|---|---|
| Access model | Use pointers like a memory buffer | Issue system calls with buffers |
| Data loading | Typically demand paging | `read()` asks kernel to copy bytes into buffer |
| Copying | Can avoid explicit copy to user buffer on some paths | Buffered `read` typically copies data into user buffer |
| Random access | Easy offset access via pointers | Usually uses `pread()` or seeks |
| Lifecycle | Must manage mappings and faults | Manage buffers and byte counts read/written |
| Errors on file change | Can encounter `SIGBUS` after truncation | `read()` can return EOF/error depending on timing |
| Write sync | `msync()` and file sync as needed | `write()`, `fdatasync()`/`fsync()` |
| Portability | POSIX with platform differences | POSIX with platform differences |

### 21.1. mmap() fits when

- Data is large and accessed by offset or structured layout.
- The same file regions are accessed repeatedly.
- File-backed pages need to be shared across processes.
- COW is useful to create private in-memory modifications.
- A parser or database operates directly on mapped data regions.

### 21.2. read()/write() fits when

- Data streams are simple and sequential.
- Exact byte counts per step must be controlled.
- Data comes from pipes, sockets, or streams.
- Timeouts, cancellation, or application-level backpressure are needed easily.
- Data sizes are small or buffer lifetimes are short.

### 21.3. mmap() is not free

Mappings can incur page faults, page table entries, TLB pressure, and memory pressure. With random accesses over a large working set, page faults and storage latency can slow the application down.

Do not switch from `read()` to `mmap()` merely because you heard mappings are faster. Benchmark the real workload and measure CPU, page faults, RSS, latency, and throughput.

### 21.4. TLB, page tables, and huge pages

Mapping a very large file region can require many page table entries. The TLB caches translations; when the working set exceeds TLB capacity, TLB misses and page walks can add access overhead.

Huge pages can cut translation entry counts and improve TLB reach in some workloads. In return, they can increase internal fragmentation, complicate contiguous allocation, raise memory compaction pressure, and may not suit every access pattern. Huge pages can also alter copy-on-write or page management costs. Use them only when TLB/page-walk metrics and memory footprint show a clear benefit.

## 22. Hints and prefetching

Applications can provide access pattern hints so the kernel can optimize caching or read-ahead.

### 22.1. madvise()

On Linux/POSIX, `madvise()` applies advice to a virtual memory region:

~~~c
#include <sys/mman.h>

int madvise(void *addr, size_t length, int advice);
~~~

Common advice values on Linux:

- `MADV_NORMAL`: default behavior.
- `MADV_RANDOM`: random access, reducing sequential read-ahead assumptions.
- `MADV_SEQUENTIAL`: sequential access, potentially increasing read-ahead.
- `MADV_WILLNEED`: signals that the region will soon be accessed.
- `MADV_DONTNEED`: signals that current contents are no longer needed per system semantics.

Advice is only a hint. Effectiveness and exact semantics depend on the kernel; never use `madvise()` as a synchronization primitive or a guarantee that data is loaded.

### 22.2. posix_fadvise()

`posix_fadvise()` supplies access pattern hints for a file descriptor and offset range. It can be helpful with traditional `read`/`write` applications.

Do not confuse `madvise()` (mapped address range) with `posix_fadvise()` (file descriptor and file range).

### 22.3. Prefaulting and MAP_POPULATE

Some systems support options like `MAP_POPULATE` on Linux to request preparing page tables or preloading pages within supported bounds. It can shift cost to mapping creation time and does not guarantee every page remains resident.

Prefaulting can reduce faults on critical paths, yet increases startup time and RAM pressure. Use only when latency targets and memory budgets permit.

## 23. Memory, RSS, PSS, and virtual size

Memory mappings can grow virtual size even when pages remain untouched. Therefore, virtual size does not equal actual RAM in use.

- **Virtual size (VSZ):** total virtual address space mapped by the process.
- **RSS:** resident pages accounted to the process per tool reporting.
- **PSS:** divides shared pages proportionally across processes mapping them.
- **Anonymous memory:** pages not backed by an ordinary file.
- **File-backed resident pages:** file-mapped pages currently in RAM.

### 23.1. Shared pages and RSS

If multiple processes map the same file, a physical page may be counted in each process's RSS. Summing RSS across all processes can double-count shared pages.

PSS assigns a fraction of each shared page to each process based on mapping count, providing a fairer footprint estimate in many cases.

### 23.2. COW and memory usage

Before writes, multiple processes can map the same page. After COW, each writing process can have its own page copy. RSS or anonymous memory can grow even while virtual size stays unchanged.

### 23.3. Observing on Linux

Useful commands:

~~~sh
cat /proc/<PID>/maps
cat /proc/<PID>/smaps
pmap -x <PID>
~~~

`maps` shows address ranges, permissions, and backing files. `smaps` gives deeper detail on RSS, PSS, anonymous/file pages, and other attributes. Exact fields depend on the kernel.

## 24. Advanced lifecycle: mremap(), fork(), and exec()

### 24.1. Resizing with mremap()

Linux provides `mremap()` to resize a mapping and, in certain cases, move it to a different virtual address. This is a Linux-specific API, not portable POSIX.

If a mapping is moved, old pointers become invalid. The application must update all references to the memory region and must not keep stale pointers in other structures. Growing a file mapping also does not automatically grow the backing file; the application must adjust file size appropriately before accessing the new region.

### 24.2. Mappings across fork()

`fork()` creates a child process inheriting mappings according to each mapping's semantics:
- `MAP_SHARED` continues referencing the shared region, so both processes can observe shared modifications.
- `MAP_PRIVATE` continues using copy-on-write semantics; edits by either side after `fork` are separated on write.

The kernel typically shares initial pages and creates copies only when needed. This cuts immediate copying cost at `fork`, though it does not eliminate cost if both processes modify many pages.

### 24.3. Mappings across exec()

`exec()` replaces the process image with a new program. Ordinary mappings of the old image are discarded when the address space is replaced; the new program creates its own mappings. Never assume pointers or mappings from before `exec` remain usable after `exec`.

## 25. File updates, renaming, and metadata durability

### 25.1. Mappings bind to open file objects

On many POSIX systems, a mapping binds to the open file object, not simply to a pathname string. If a process creates a new file and renames it over an old pathname, existing mappings typically continue referencing the old file object; a new `open()` by pathname sees the new file object.

This enables versioned file update patterns: a writer creates a new file, writes full contents, and renames it to switch the pathname to the new version. Readers mapping the old file can continue using the old object while new readers open the new file. Details depend on the filesystem and operating system.

### 25.2. Synchronizing renames

If an application needs crash consistency when creating a new file and renaming:
1. Create a temporary file in the target filesystem.
2. Write contents and necessary metadata.
3. Call `fsync()` on the file per durability requirements.
4. Rename the temporary file to the main pathname.
5. When directory entry durability is required, `fsync()` the parent directory's file descriptor per platform semantics.

`msync()` syncs the mapped region; `fsync(file)` syncs file contents/metadata per system contract; `fsync(directory)` relates to the durability of directory entry updates. They address different parts of the workflow.

### 25.3. Do not truncate mapped files without coordination

Truncation can strip backing from active mappings and trigger `SIGBUS` on access. When replacing contents, versioned files with rename can be safer than resizing a file actively mapped by multiple readers, though lifecycle, permissions, and durability still need management.

## 26. Practical applications of both mapping types

### 26.1. File-backed mappings

- Database indexes or large data structures accessed by offset.
- Parsers, search engines, and analysis tools needing random access over large files.
- Executables and shared libraries: the loader can map segments; read-only code pages can be shared physically across processes.
- Multiple processes needing shared access to the same file data region via `MAP_SHARED`.
- `MAP_PRIVATE` providing a copy-on-write working view when modifying data in RAM without altering the source file.

### 26.2. Anonymous mappings

- Large buffers for image, video, scientific, or numerical processing.
- Arenas and large allocations managed by runtimes/allocators.
- Scratch space with an independent lifecycle.
- Guard pages combined with `mprotect()` to catch out-of-bounds accesses.
- Shared anonymous mappings between related processes, typically created before `fork()`.
- Private regions benefiting from COW when `fork()`ing and the child only reads or quickly `exec()`s.

For independent processes without a `fork` relationship, POSIX shared memory objects or file-backed shared mappings allow opening the same object. An anonymous mapping alone does not provide a name for arbitrary processes to look up and open.

## 27. Security and safety when using memory mappings

### 27.1. Least privilege and W^X

Request only needed permissions:
- `PROT_READ` if read-only.
- `PROT_WRITE` when modifications are genuinely needed.
- Avoid `PROT_EXEC` for ordinary data.
- Avoid combining `PROT_WRITE` and `PROT_EXEC` unless specially required and controlled.
- Choose `MAP_PRIVATE` if changes should not be written back to the source file.

Mapping permissions do not replace file permissions, authentication, or application authorization.

### 27.2. Bounds and arithmetic checks

Before mapping or parsing:
- Check that `open()`, `fstat()`, and `mmap()` succeeded.
- Verify file type and appropriate size.
- Verify `offset` is non-negative and page-aligned.
- Verify `offset + length`, `delta + length`, and all size multiplications do not overflow.
- Never read past mapping `length` or valid file size.
- Validate magic numbers, versions, record lengths, offsets, encodings, and structures in untrusted files.

### 27.3. Concurrent file modifications

Read permission at `open` time does not guarantee contents or size will stay constant throughout the mapping's lifetime. Control writers with locks, versioning, or update protocols; handle potential `SIGBUS` if backing may be truncated.

### 27.4. Sensitive data and COW

`MAP_PRIVATE` only isolates mapping modifications; it is not a secure erasure mechanism. Original contents may remain in the file, page cache, swap, snapshots, or backups. When handling secrets in anonymous memory, applications need dedicated policies for retention duration, permissions, core dumps, and swap per security requirements.

## 28. Design and operational principles

When designing a mapping, determine step by step:
1. Is data backed by a file, or is an anonymous region needed?
2. Who needs to see changes: one process, threads, child processes, or independent processes?
3. Should `MAP_SHARED` or `MAP_PRIVATE` be used, and why?
4. Who owns the file descriptor, mapping base, and `munmap()` lifecycle?
5. Where are `offset`, `length`, page alignment, and file bounds checked?
6. Can the file be truncated, extended, or renamed while the mapping is active?
7. Which mutexes, semaphores, or atomic primitives are needed to protect invariants?
8. When are `msync()`, `fsync()`, or directory sync needed?
9. Is the access pattern sequential or random; are `madvise()`, read-ahead, or huge pages needed?
10. How will page faults, RSS/PSS, TLB, latency, and memory pressure be monitored?

## 29. Common misconceptions

- **`mmap()` reads the whole file immediately:** no; pages are usually loaded via demand paging.
- **Anonymous mappings are temporary files:** no; they have no ordinary backing file to reopen.
- **`MAP_PRIVATE` is an immutable snapshot:** no; concurrent changes to the source file can have platform- and timing-dependent semantics.
- **`MAP_SHARED` automatically guarantees transactions:** no; it shares data without providing atomicity or mutual exclusion.
- **A change visible to another process is already durable:** no; visibility, writeback, and durability are three distinct concepts.
- **A page fault is always a fatal bug:** no; minor/major faults can be normal parts of demand paging.
- **Closing the file descriptor makes the mapping vanish:** no; after `mmap()` succeeds, the mapping normally persists; `munmap()` tears down the mapping.
- **`mmap()` is always faster than `read()`/`write()`:** no; page faults, TLB, caches, access patterns, and management costs must be weighed.
- **`MAP_PRIVATE` erases sensitive data from the file:** no; it only isolates in-memory modifications.
- **File truncation safely adjusts mappings automatically:** no; accessing unbacked regions can cause `SIGBUS`.
- **Anonymous `MAP_SHARED` lets any process find the memory region:** no; processes need a way to receive the same backing object, such as `fork` inheritance or POSIX shared memory.

## 30. Connecting concepts and self-check

Memory mapping directly ties together multiple computer system mechanisms:
- Virtual memory, the MMU, and page tables govern translation and protection.
- Page faults, demand paging, the TLB, and the page cache govern access cost.
- Filesystems, block I/O, writeback, flushes, and durability govern when data persists safely.
- `fork()`, `exec()`, address spaces, and COW govern how mappings are inherited or replaced.
- Mutexes, semaphores, and atomic operations coordinate concurrent accesses.
- File permissions, page protection, bounds checking, and W^X protect data and code.

Self-check questions:
1. How do file-backed mappings and anonymous mappings differ in backing store and persistence?
2. Why does `mmap()` not necessarily read the entire file when called?
3. How must `mmap()` offsets be aligned, and why must overflow be checked?
4. How do `MAP_SHARED` and `MAP_PRIVATE` differ in visibility and writeback?
5. When does copy-on-write occur, and why does it reduce `fork` overhead?
6. How do minor page faults and major page faults differ?
7. How does the page cache relate to `mmap()` and buffered `read()`?
8. Why does `close()`ing a file descriptor not destroy the mapping?
9. What are the roles of `munmap()`, `mprotect()`, and `mremap()`?
10. What requirements do `msync()`, `fsync(file)`, and `fsync(directory)` address?
11. Why can truncating a mapped file trigger `SIGBUS`?
12. How does renaming a new file affect mappings referencing the old file?
13. What synchronization does `MAP_SHARED` need when multiple processes update concurrently?
14. Huge pages can reduce TLB pressure, yet what trade-offs do they create?
15. When should `mmap()` be chosen over `read()`/`write()`?
16. What checks are required when mapping and parsing untrusted files?

Upon completing this lesson, learners can select the right mapping type, configure permissions and offsets safely, explain COW/page faults/page cache, synchronize shared updates, manage file and mapping lifecycles, and evaluate performance and operational risks in a multi-process system.
