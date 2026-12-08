# Buffering, Request Coalescing, Page Cache, and Data Copy Overhead

An application may write log lines one by one, read individual records, or transfer gigabytes of data across storage and network devices. If every small operation traversed the entire system call path, kernel, driver, and device, coordination overhead could exceed the useful work. Operating systems and libraries therefore employ several techniques to aggregate data, keep frequently accessed data close to consumers, and reduce unnecessary data movement.

Four concepts must be distinguished:

- **Buffering:** temporarily holding data in a memory region to smooth speed differences between producer and consumer, batch small operations, or process data in chunks.
- **Caching:** keeping a copy of previously read or computed data so subsequent accesses are faster.
- **Request batching/coalescing:** combining multiple small operations into fewer larger requests, or merging adjacent requests to reduce overhead.
- **Copying:** moving bytes from one memory region to another; this consumes memory bandwidth, CPU cycles, and can put pressure on caches.

In Linux file I/O, the page cache is a central component: the kernel keeps file data pages in RAM, serves subsequent reads, and defers writing dirty data down to devices. Elsewhere on the path, DMA lets devices transfer data between the device and RAM without the CPU copying every byte itself. However, DMA does not eliminate all copies between user space and kernel space. Optimizing effectively requires examining the full data path, syscall count, request size, cache state, copy cost, and data durability requirements.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish buffer, cache, queue, batching, and request coalescing.
2. Describe buffer layers across applications, libraries, the kernel, and devices.
3. Explain the Linux page cache, cache hit/miss, read-ahead, dirty pages, and writeback.
4. Trace a file read and write operation through user space, kernel, DMA, and device.
5. Distinguish system call count from actual I/O requests issued to the device.
6. Explain request merging at the block I/O layer and the benefits of batching.
7. Analyze copy overhead between user space and kernel space.
8. Distinguish DMA, scatter/gather I/O, mmap, sendfile, splice, and direct I/O.
9. Explain why write/fflush does not guarantee data is durable on storage.
10. Choose buffer sizes, batch sizes, and flush policies suited to a workload.
11. Use Linux tools to observe syscalls, page cache, I/O throughput, and latency.
12. Identify optimization pitfalls such as oversized buffers, overly frequent flushing, cache thrashing, and flawed benchmarks.

## 1. Buffer, Cache, Queue, and Batch

### 1.1. Buffers Are Temporary Memory Regions

A **buffer** is a memory region used to hold data while it is being produced, transferred, or consumed. Buffers help two components operating at different speeds work efficiently together.

For example, an application logs line by line. If each line is only a few dozen bytes, calling write for every line creates many small syscalls. A library can accumulate multiple lines into a 64 KiB buffer before writing to the kernel. Syscall count drops while the application still emits logs line by line.

~~~text
Without buffering:
Application ─write(30 B)─> Kernel
Application ─write(25 B)─> Kernel
Application ─write(42 B)─> Kernel
Application ─write(18 B)─> Kernel

With buffering:
Application ─┐
Application ─┼─> 64 KiB Buffer ─write(115 B or larger batch)─> Kernel
Application ─┘
~~~

Buffers typically have a shorter lifetime than the underlying data. Once the consumer processes or forwards the data, the buffer region can be reused.

### 1.2. Caches Retain Data for Reuse

A **cache** keeps a copy of data stored elsewhere or previously computed results. The goal is avoiding re-fetching from slow sources or recomputing.

Examples:

- The page cache keeps file contents in RAM.
- CPU caches hold cache lines from RAM near CPU cores.
- Applications may cache query results or metadata.
- Storage controllers may have their own read/write caches.

Caches typically employ replacement policies, such as retaining hot data and evicting cold data when space is needed. Buffers do not necessarily require such reuse policies.

### 1.3. Queues Hold Pending Work

A **queue** holds units of work or data awaiting processing. A queue may be implemented with a ring buffer, linked list, or other structure.

For instance, an application submits multiple read requests; the kernel or driver places requests into a queue for the device to process. Queues decouple when a request is created from when the device completes it.

An overly large queue can mask a slow consumer, driving up latency and memory usage. A bounded queue helps establish backpressure.

### 1.4. Batching Combines Many Small Operations

**Batching** groups multiple application operations into a single batch. Examples:

- Writing 100 records in one batch instead of 100 API calls.
- Reading 128 KiB at a time instead of 1 byte at a time.
- Sending multiple messages in one write or one transaction.
- Updating multiple rows in a single database transaction.

Batching usually reduces syscalls, locks, context switches, and protocol overhead. In return, the application may wait for a batch to fill or hit a flush timeout, increasing latency and RAM usage.

### 1.5. Request Coalescing and Request Merging

**Request coalescing** combines multiple requests that are close in time or data location. In block I/O, if two read/write requests to the same device access adjacent block ranges, the kernel can merge them into a single larger request when conditions permit.

~~~text
Before merge:
Request A: LBA 100 ───── 107
Request B: LBA 108 ───── 115

After merge:
Request A+B: LBA 100 ───────────────── 115
~~~

Request merging can reduce the number of commands sent to the device and utilize bandwidth more efficiently. Not all requests can be merged: they must be compatible in device, I/O direction, data range, ordering constraints, and other attributes.

### 1.6. Distinguishing the Techniques

| Technique | What does it hold/combine? | Primary goal | Trade-offs |
| --- | --- | --- | --- |
| Buffering | Temporary bytes | Smooth rates, aggregate data | RAM and flush wait time |
| Caching | Copies of data for reuse | Reduce slow source access | Capacity, consistency |
| Queueing | Pending work items | Decouple producer/consumer | Long queues increase latency |
| Batching | Multiple application operations | Cut call count and fixed overhead | Batch wait, higher RAM |
| Coalescing/merging | Multiple compatible requests | Fewer requests to lower layers | Must track ordering and boundaries |
| DMA | Data transfer between device and RAM | Offload CPU byte copying | Requires descriptor setup and sync |

All of these techniques can appear together along a single I/O path. An application batches writes; the kernel places data in the page cache; the block layer merges requests; DMA moves data to the device.

## 2. Buffer Layers in the System

### 2.1. Application Buffers

Applications can manage their own buffers to aggregate data before calling APIs. For example, a file-processing program reads 128 KiB blocks into a byte array and processes them sequentially.

Application buffers allow:

- Choosing read/write sizes directly.
- Decoupling processing logic from syscall size.
- Holding chunks large enough to vectorize or batch-process.
- Pacing rates between pipeline stages.

The downside is that the application must manage lifetimes, size limits, error handling, and multithreaded synchronization.

### 2.2. I/O Library Buffers

The C stdio library provides FILE and functions like fread/fwrite. The library can maintain a user-space buffer to reduce read/write system calls.

Common modes:

- **Fully buffered:** the library accumulates data and flushes when the buffer fills, on explicit request, or on stream close.
- **Line buffered:** typically flushes upon encountering a newline on certain streams, common with terminals.
- **Unbuffered:** passes small operations down to the underlying layer almost immediately.

Modes can be configured via setvbuf before performing I/O on the stream:

~~~c
#include <stdio.h>

int main(void) {
    FILE *fp = fopen("output.log", "w");
    if (fp == NULL) {
        return 1;
    }

    if (setvbuf(fp, NULL, _IOFBF, 64 * 1024) != 0) {
        fclose(fp);
        return 1;
    }

    for (int i = 0; i < 10000; ++i) {
        fprintf(fp, "record=%d\n", i);
    }

    if (fclose(fp) != 0) {
        return 1;
    }

    return 0;
}
~~~

setvbuf must be called before I/O operations on the stream. fclose flushes the library buffer and closes the underlying file descriptor if applicable, though that alone does not guarantee data has been durably written to the device.

### 2.3. Kernel Buffers and Caches

The kernel maintains several memory regions for I/O:

- Page cache for file contents.
- Buffers/metadata for filesystems and the block layer.
- Socket buffers for network data.
- Queues holding pending I/O requests.
- Buffers or descriptors used to communicate with drivers and devices.

These components have distinct purposes and lifetimes. Do not treat all kernel memory used for I/O as the page cache.

### 2.4. Device Buffers

Storage devices, network interfaces, and controllers may have their own buffers or caches. For instance, SSDs have DRAM caches or internal cache regions; NICs have receive/transmit rings and descriptor queues.

Device buffers help absorb bus and media speed mismatches, though applications do not necessarily observe them directly. Persistence of device caches depends on power-loss protection, flush/FUA commands, and firmware protocol compliance.

### 2.5. Pipeline Across Layers

~~~text
Application producer
       │
       ▼
User-space buffer
       │ batch / flush
       ▼
System call boundary
       │
       ▼
Kernel page cache / socket buffer
       │
       ▼
Block layer / network stack queue
       │ merge / schedule
       ▼
Driver descriptors
       │ DMA
       ▼
Device controller buffer
       │
       ▼
Storage media / network
~~~

Not every I/O passes through every layer in the diagram. Direct I/O, mmap, network I/O, and different devices follow distinct paths. The diagram illustrates common buffering and queueing points.

## 3. The Linux Page Cache

### 3.1. What Is the Page Cache?

The **page cache** is a RAM cache managed by the kernel to store file contents. When an application reads a file with buffered I/O, the kernel can serve data from the page cache if the pages are already present. If absent, the kernel reads data from storage into the page cache and then provides it to the application.

The page cache helps:

- Avoid repeatedly reading the same data from devices.
- Utilize idle RAM as cache.
- Back file-backed mmap mappings.
- Aggregate and defer data writes.
- Support read-ahead when the kernel predicts sequential reads.

The page cache is not the CPU cache. The page cache lives in RAM managed by the kernel; CPU caches sit inside/near the CPU and store memory cache lines.

### 3.2. Read Path on a Page Cache Hit

When an application calls read on a file whose data is already in the page cache:

1. The CPU enters the kernel via a syscall.
2. The kernel checks the file offset and corresponding mapping.
3. The kernel locates the data page in the page cache.
4. The kernel copies the requested data from the page cache into the user-space buffer.
5. read returns the number of bytes read.

~~~text
User buffer
    ▲
    │ copy_to_user
    │
Kernel page cache (hit)
    │
    └── no storage read needed this time
~~~

A cache hit avoids physical I/O, yet ordinary buffered reads still copy from the kernel page cache into the user buffer. This is why a cache hit does not mean zero-copy.

### 3.3. Read Path on a Page Cache Miss

If the page is not yet in the page cache:

1. The kernel allocates or locates a suitable page/folio.
2. The kernel submits a read request to the block layer.
3. The driver sets up descriptors and DMA mappings if supported by the device.
4. The device transfers data into RAM.
5. The kernel marks the data page ready.
6. The kernel copies the needed data into the user-space buffer and returns to the application.

~~~text
Storage
   │
   │ DMA transfer
   ▼
RAM: page cache
   │
   │ copy_to_user
   ▼
User-space buffer
~~~

DMA lets the device move data into RAM without the CPU reading byte by byte from the device and writing byte by byte to RAM. Still, buffered reads normally require copying from the page cache to the user-space buffer.

### 3.4. Read-Ahead

If an application reads a file sequentially, the kernel can predict upcoming regions will be read and bring data into the page cache ahead of the application's request. This is **read-ahead**.

Read-ahead helps hide storage latency and boost throughput for sequential access. However, if the application accesses randomly or uses only a small fraction of prefetched data, read-ahead can pull unnecessary data into the cache and put pressure on RAM/I/O.

### 3.5. Cache Hits, Misses, and Locality

- **Temporal locality:** recently used data is likely to be used again.
- **Spatial locality:** data near recently used regions is likely to be accessed soon.
- **Sequential access:** reading/writing contiguously, favorable for read-ahead and request merging.
- **Random access:** scattered accesses, hard to exploit read-ahead and prone to more small I/Os.

Data layout design and access patterns can matter just as much as buffer size.

## 4. Writing Data and Dirty Pages

### 4.1. Buffered Write

With buffered I/O, a write operation usually copies data from user space into the page cache, marks affected pages dirty, and returns once the kernel has accepted the data per API rules.

~~~text
User-space buffer
       │
       │ copy_from_user
       ▼
Kernel page cache
       │ mark dirty
       ▼
Writeback queue
       │
       │ DMA / device I/O
       ▼
Storage device
~~~

The application may receive a successful write return before data is written down to the device. The kernel flushes dirty pages later based on writeback policies, memory pressure, or explicit sync requests.

### 4.2. Clean Pages and Dirty Pages

- **Clean page:** contents in RAM match the backing file; typically evictable and reloadable from the file.
- **Dirty page:** modified in RAM and not yet fully written back to backing storage.
- **Writeback page:** page currently being written out to storage.

When an application writes a file, the kernel can retain data in the page cache and combine multiple changes into larger I/Os. This improves performance, but means when write returns differs from when data becomes durable.

### 4.3. Writeback and Flush

The kernel can initiate writeback when:

- Dirty pages exceed a threshold.
- Memory reclaim is needed.
- A writeback age interval expires.
- The application calls fsync/fdatasync or a related sync operation.
- The filesystem needs to flush metadata or complete a transaction.

Background writeback avoids blocking the application on every physical write. Yet when data safety is required, applications must use appropriate sync APIs and understand filesystem/storage semantics.

### 4.4. How write, fflush, fsync, and fdatasync Differ

| API | Layer affected | Meaning |
| --- | --- | --- |
| fwrite | C stdio user space | Writes to library buffer or forwards to file descriptor |
| fflush | C stdio user space | Pushes data remaining in library buffer down to file descriptor |
| write | Kernel syscall | Asks kernel to accept bytes; buffered writes typically update page cache |
| fdatasync | Kernel/filesystem | Requests syncing file data and metadata needed to retrieve that data |
| fsync | Kernel/filesystem | Requests syncing file data and file metadata per system semantics |
| close/fclose | Library/kernel | Closes stream/file descriptor; not equivalent to fsync by default |

A sequence when durability is needed might look like:

~~~c
if (fflush(fp) != 0) {
    /* handle error */
}

if (fsync(fileno(fp)) != 0) {
    /* handle storage sync error */
}
~~~

When using stdio, call fflush first to push bytes from the user-space buffer into the kernel. fsync then asks the filesystem to synchronize file data and required metadata. To ensure a newly created filename or rename persists, syncing the parent directory may also be required per filesystem semantics. Details depend on the OS and filesystem.

### 4.5. Device Caches and Durability

Even after the filesystem issues write commands, data can sit inside controller or device caches. Systems issue flush, FUA, or equivalent commands to instruct the device to enforce ordering and durability per protocol.

If a device reports completion while data remains in a volatile cache without power-loss protection, power failure can lose data. Software must rely on guarantees from the device, firmware, filesystem, and storage configuration; never deduce durability merely because write returned 0.

## 5. Aggregating I/O Requests Across Layers

### 5.1. Application-Level Aggregation

An application can combine many small operations into a single call:

~~~text
Multiple operations:
write 16 B
write 24 B
write 32 B
write 16 B

Combined:
write 88 B
~~~

Benefits include fewer user-to-kernel mode transitions, lower syscall overhead, and fewer checks/locks in lower layers.

Application-level aggregation also allows organizing data into a suitable layout, reducing fragmented regions and encouraging sequential I/O.

### 5.2. Aggregation via Vectored I/O

POSIX readv/writev let one syscall operate on multiple buffers (iovec) without requiring the application to copy them into a single contiguous region beforehand.

~~~c
#include <sys/uio.h>
#include <unistd.h>

ssize_t send_parts(int fd) {
    char header[] = "TYPE=DATA\n";
    char payload[] = "hello";
    char suffix[] = "\n";

    struct iovec parts[3] = {
        { .iov_base = header,  .iov_len = sizeof(header) - 1 },
        { .iov_base = payload, .iov_len = sizeof(payload) - 1 },
        { .iov_base = suffix,  .iov_len = sizeof(suffix) - 1 }
    };

    return writev(fd, parts, 3);
}
~~~

This example illustrates sending multiple buffers in a single syscall. In production code, writev can write fewer bytes than the sum of iov_len; the application must handle partial writes by advancing the iovec and continuing. With nonblocking descriptors, EAGAIN/EWOULDBLOCK and waiting for writability must also be handled.

Vectored I/O eliminates concatenating buffers into one large buffer in user space, though it does not by default eliminate user-to-kernel copying or turn the operation into zero-copy.

### 5.3. Merging at the Block Layer

When block I/O requests are contiguous and compatible, the block layer can merge them before passing them to the driver. For instance, two reads of consecutive sector ranges can become one larger request.

Merging depends on:

- Same device and queue.
- Contiguous mergeable block ranges.
- Same read/write direction and compatible attributes.
- Ordering, barrier, flush constraints, and request limits.
- Kernel/driver policies and capabilities.

Merging can cut request counts and per-request overhead, though it does not necessarily reduce total bytes read or written.

### 5.4. Reordering Differs from Merging

**Reordering** arranges request execution order to improve device efficiency, such as minimizing seeks on HDDs or exploiting SSD queues. **Merging** combines multiple requests into one larger request. They are distinct techniques and can be applied together.

On modern devices, queueing and command scheduling matter too. NVMe supports multiple submission/completion queues; controllers can process multiple commands concurrently. Many outstanding commands does not mean they were merged into one command.

### 5.5. Coalescing Is Not Always Beneficial

Combining requests can increase wait time to fill a batch, consume extra buffers, and make one large request occupy resources longer. For latency-sensitive workloads, servicing small requests right away may beat waiting to build a large batch.

You must balance throughput, tail latency, memory, and device parallelism.

## 6. Data Copy Overhead

### 6.1. Copies Between User Space and Kernel Space

In ordinary buffered file I/O:

- read: data is typically copied from the kernel page cache to a user-space buffer.
- write: data is typically copied from a user-space buffer into the kernel page cache.

Copying consumes memory bandwidth and CPU cycles. With large data volumes, this cost can become substantial, especially if data traverses multiple intermediate buffers.

~~~text
Buffered read:
Storage --DMA--> Kernel page cache --CPU copy--> User buffer

Buffered write:
User buffer --CPU copy--> Kernel page cache --DMA--> Storage
~~~

This is a high-level diagram; some filesystems, devices, I/O paths, and optimizations use different mechanisms.

### 6.2. Multiple Copies in a Pipeline

An inefficient pipeline can create multiple copies:

~~~text
File
 │
 ▼
Kernel page cache
 │ copy #1
 ▼
Application buffer A
 │ copy #2
 ▼
Serialization buffer B
 │ copy #3
 ▼
Network library buffer C
 │
 ▼
Socket
~~~

If data does not need transformation, some copies can be eliminated by changing APIs or pipeline architecture. If encryption, compression, reformatting, or inspection is needed, reading/writing data and creating new buffers may still be necessary.

### 6.3. CPU Copies Can Cause Cache Pollution

Copying large blocks forces the CPU to read and write many cache lines. This data can evict other useful data from CPU caches, slowing down subsequent processing steps.

Some architectures and libraries offer non-temporal stores or streaming copies to reduce cache pollution in specific cases. However, these optimizations depend on workload and architecture; avoid them if the copied data will be accessed again by the CPU right away.

### 6.4. Cost Is More Than Byte Count

Total I/O cost can also include:

- Syscalls and permission checks.
- User/kernel mode transitions.
- Scheduling and context switches if a thread blocks.
- Locking and buffer/queue synchronization.
- Memory allocation and deallocation.
- Data copying.
- Cache/TLB misses.
- Driver and interrupt/completion processing.
- Queueing and device latency.

Reducing copy count may not improve end-to-end latency if the main bottleneck is storage, networking, lock contention, or an already saturated device.

## 7. DMA: Devices Transfer Data Without CPU Byte-by-Byte Copying

### 7.1. What Is DMA?

**Direct Memory Access (DMA)** lets a device or DMA engine transfer data between the device and RAM without the CPU executing individual load/store instructions for each byte.

The CPU still participates in setting up the operation:

1. The driver prepares a buffer or suitable memory region.
2. The driver sets up DMA mappings/descriptors.
3. The driver signals the device to start the transfer.
4. The device uses DMA to read/write data.
5. The device reports completion via interrupt or polling/completion queue.
6. The driver synchronizes and notifies upper layers of the result.

~~~text
CPU / Driver
     │ prepare descriptor
     ▼
Device queue / DMA engine
     │
     │ DMA transfer
     ▼
RAM buffer
     │
     ▼
Kernel / Application
~~~

DMA reduces CPU overhead for moving payloads, yet the CPU still manages requests, descriptors, synchronization, mappings, and completion handling.

### 7.2. DMA Does Not Mean Zero-Copy

Example of a buffered read from an SSD:

1. The device DMAs data into RAM/page cache.
2. The kernel copies data from the page cache into the user buffer.

Here DMA avoided a CPU copy from device to RAM, yet one copy between kernel and user space still remains.

Similarly, in a buffered write, the application copies data into the page cache and then the device can DMA data from RAM down to storage. DMA and zero-copy solve different segments of the data path.

### 7.3. DMA Mapping and Cache Coherency

Drivers must obey the kernel's DMA API. On cache-coherent systems, hardware coordinates caches and DMA per architectural rules. On non-coherent systems or special memory regions, drivers must perform explicit cache synchronization.

Never pass a user buffer's virtual address directly to a device as a DMA address. Drivers need proper mapping through the DMA API, handling IOMMU, address limits, and buffer lifetimes.

### 7.4. Scatter/Gather DMA

Devices can accept a list of multiple memory regions instead of requiring the application to pack everything into one contiguous region. Scatter/gather descriptors describe separate data segments.

This avoids a copy step to form a contiguous buffer. However, descriptor counts are limited; both driver and device must support it, and data must still be synchronized properly.

## 8. APIs for Reducing Copies and Intermediate Buffers

### 8.1. mmap: Mapping a File into Address Space

mmap maps a file region into the process's virtual address space. Applications access data through pointers rather than calling read to copy blocks into an application-supplied buffer.

~~~c
#include <fcntl.h>
#include <stddef.h>
#include <sys/mman.h>
#include <sys/stat.h>
#include <unistd.h>

int inspect_file(const char *path) {
    int fd = open(path, O_RDONLY);
    if (fd < 0) {
        return -1;
    }

    struct stat st;
    if (fstat(fd, &st) != 0 || st.st_size <= 0) {
        close(fd);
        return -1;
    }

    void *mapping = mmap(NULL, (size_t)st.st_size,
                         PROT_READ, MAP_PRIVATE, fd, 0);
    if (mapping == MAP_FAILED) {
        close(fd);
        return -1;
    }

    /* Access data via mapping */
    volatile unsigned char sample =
        ((const unsigned char *)mapping)[0];
    (void)sample;

    munmap(mapping, (size_t)st.st_size);
    close(fd);
    return 0;
}
~~~

With file-backed mappings, pages are normally served through the page cache. Accessing a non-resident page triggers a page fault to load the data. mmap avoids an explicit copy from page cache to a read-supplied buffer, though it does not mean there are no page faults, no I/O, or no copies along every processing path.

mmap suits random access, repeated access across regions, or shared mappings. It also carries risks such as unexpected page faults, accessing truncated files, synchronization complexity, and unpredictable per-access latency.

### 8.2. readv/writev: Vectored I/O

readv and writev operate on a list of buffers in one syscall. They are useful when data already lives across multiple memory regions and you want to avoid concatenating them into one contiguous buffer.

Advantages:

- Fewer syscalls compared to multiple small read/write calls.
- No memcpy step to stitch fragments together before sending.
- Preserves segmented data layout.

Limitations:

- Can return partial read/write.
- Can still copy between user space and kernel.
- Maximum iovec count is bounded.
- Does not automatically merge block I/O or guarantee zero-copy.

### 8.3. sendfile: Transferring File Data to a Socket

On Linux, sendfile moves data from a file descriptor to a socket without requiring the application to read the file into a user buffer and write it back to the socket.

~~~c
#include <sys/sendfile.h>
#include <sys/stat.h>
#include <fcntl.h>
#include <unistd.h>

int send_file(int socket_fd, const char *path) {
    int file_fd = open(path, O_RDONLY);
    if (file_fd < 0) {
        return -1;
    }

    struct stat st;
    if (fstat(file_fd, &st) != 0) {
        close(file_fd);
        return -1;
    }

    off_t offset = 0;
    while (offset < st.st_size) {
        ssize_t n = sendfile(socket_fd, file_fd, &offset,
                             (size_t)(st.st_size - offset));
        if (n < 0) {
            close(file_fd);
            return -1;
        }
        if (n == 0) {
            break;
        }
    }

    close(file_fd);
    return 0;
}
~~~

This example demonstrates the basic Linux path; production programs must handle EINTR, EAGAIN/EWOULDBLOCK, nonblocking sockets, per-call transfer limits, file modifications mid-send, and connection errors. Never assume one sendfile call always sends the entire file.

sendfile can avoid copying file data through a user-space buffer. The kernel and NIC can coordinate the page cache, socket buffers, DMA, or other mechanisms. Depending on device, kernel, protocol, and features like TLS, internal copies or fallback paths may still occur. Thus, "zero-copy" usually describes the goal of reducing copies rather than an absolute guarantee that zero bytes are copied.

### 8.4. splice: Moving Data Through a Pipe

Linux splice moves data between a file descriptor and a pipe, or between a pipe and a file/socket under certain conditions. It helps connect pipeline stages without passing payloads through a user-space buffer.

splice generally requires a pipe as an intermediary and has specific rules regarding descriptors, blocking, partial transfers, and filesystem/device support. Not every descriptor pair supports every splice mode.

### 8.5. copy_file_range

Linux copy_file_range asks the kernel to copy data between two file descriptors. Filesystems may optimize it via clone/reflink or more efficient copies depending on the case. The API can fall back to ordinary copying and has filesystem/kernel restrictions.

Do not assume copy_file_range is always metadata-only or always zero-copy. Verify semantics and behavior on the target filesystem.

### 8.6. O_DIRECT: Direct I/O

O_DIRECT requests an I/O path that limits or bypasses the kernel page cache for file data where supported by the filesystem and kernel. It suits applications managing their own caches/buffers, databases, or workloads with specialized requirements.

In return:

- Buffers, offsets, and lengths typically must satisfy filesystem/device alignment rules.
- Mixing buffered and direct access on the same file region can complicate consistency and performance.
- Direct I/O is not guaranteed to be faster than buffered I/O.
- It does not automatically make data durable; explicit synchronization is still required.
- Some filesystems or cases may use fallback paths or specific limits.

O_DIRECT does not mean DMA-only or zero-copy. The CPU may still participate in setup, copying, mapping, metadata handling, and completion depending on the I/O path.

### 8.7. Comparing the APIs

| API/mechanism | Which cost does it reduce? | What else requires attention? |
| --- | --- | --- |
| Large fread/fwrite buffers | Reduces small syscalls | Buffer flushing and durability |
| readv/writev | Cuts syscalls and app-level buffer stitching copies | Partial I/O; may still copy user/kernel |
| mmap | Avoids explicit read-copy into app buffer | Page faults, mapping lifetimes, latency |
| sendfile | Avoids file → user buffer → socket round trip | Platform support, TLS/fallback, partial transfers |
| splice | Connects pipelines via pipe, cuts user-space copies | Limited to supported descriptor types/paths |
| copy_file_range | Kernel/filesystem-optimized file copy | May fall back, filesystem-dependent |
| O_DIRECT | Reduces page cache impact for file data | Alignment, sync, not faster by default |
| DMA | Cuts CPU byte copying between device and RAM | Driver, mapping, cache coherency, completion |

## 9. Buffer and Batch Sizes

### 9.1. Small Buffers

Small buffers:

- Use less RAM.
- Can lower latency if flushed frequently.
- Generate more syscalls and requests.
- May underutilize device throughput.

Small buffers suit workloads needing fast responsiveness where each message matters individually and flush cost is low.

### 9.2. Large Buffers

Large buffers:

- Aggregate more data.
- Can reduce syscall and request overhead.
- Increase opportunities for sequential I/O and coalescing.
- Consume more RAM.
- Can raise latency waiting for the buffer to fill.
- Increase potential data loss if the app crashes before flushing user-space buffers.

There is no universal optimal buffer size. Loggers, databases, video pipelines, and random-read engines all have different profiles.

### 9.3. Size- and Time-Based Batching

A common policy flushes when either condition becomes true:

- The buffer reaches a byte threshold.
- A maximum wait timer expires.

For example, flush when the buffer reaches 256 KiB or after 10 ms. This balances throughput and latency: busy workloads form large batches, while low-traffic periods still flush on the timer.

Timers and flush policies must be designed around SLAs. If durability is needed, flushing out of user-space buffers is still insufficient; fsync/fdatasync may be needed.

### 9.4. Bounded Buffers and Backpressure

If a producer outpaces a consumer, an unbounded buffer grows forever. Use bounded buffers to cap memory usage and react when full:

- Block the producer until space opens.
- Slow down or pause the producer reading upstream.
- Drop data according to policy if data is loss-tolerant.
- Spill to temporary storage or a durable queue.
- Return errors or apply admission control.

Never adopt a drop policy casually if data must be preserved.

### 9.5. Large Batches Can Hurt Tail Latency

Large batches can boost average throughput while forcing small requests to wait for a full batch. When multiple clients share a queue, batching can also delay one group of requests.

Evaluation must inspect both throughput and latency percentiles such as p50, p95, and p99, not just average MB/s.

## 10. Durability and Consistency

### 10.1. Flushing a Buffer Is Not Flushing to the Device

Data may be waiting at several layers:

~~~text
Application buffer
       │ fflush
       ▼
Kernel page cache (dirty)
       │ writeback / fsync
       ▼
Block layer / device queue
       │ flush / FUA per device
       ▼
Device cache / media
~~~

fflush pushes C library data down to the file descriptor. write transfers data to the kernel. fsync requests synchronization per filesystem semantics. Devices and controllers may still hold private caches; flush/FUA protocols and power-loss protection determine actual persistence.

### 10.2. Durability and Throughput Are Separate Goals

Calling fsync after every record boosts durability at the cost of throughput due to waiting on storage sync. Batching many records before fsync raises throughput, creating a window of potential data loss if a crash occurs before the next sync.

Applications must decide:

- How much data can be lost on a crash?
- Must every transaction be synced individually?
- Can multiple transactions share one fsync?
- Does directory/file metadata need separate synchronization?
- Does the device have power-loss protection for write caches?

Never compromise durability semantics just to score higher on a benchmark.

### 10.3. Concurrent I/O and Ordering

Multiple threads may write to a file or submit requests concurrently. The kernel may queue/reorder operations within protocol limits. If an application requires logical ordering, it must use synchronization, sequence numbers, transactions, or appropriate ordering APIs.

Request merging must not alter data semantics. Constraints such as flush, barrier, dependency, and atomicity must be preserved.

## 11. Observing and Measuring I/O Performance on Linux

### 11.1. Counting Syscalls

strace helps observe read/write counts and syscall durations:

~~~sh
strace -c -e trace=read,write,readv,writev ./program
~~~

To inspect per-syscall timing:

~~~sh
strace -ttT -e trace=read,write,fsync,fdatasync ./program
~~~

strace adds overhead and alters timing. Use it to understand API call patterns, not as final benchmark timing.

### 11.2. Viewing Per-Process I/O

~~~sh
cat /proc/1234/io
~~~

Replace 1234 with the target PID. Common Linux fields:

- rchar: bytes read by the process via read syscalls.
- wchar: bytes written by the process via write syscalls.
- read_bytes: bytes actually fetched from the storage layer per kernel accounting.
- write_bytes: bytes written to the storage layer per kernel accounting.
- cancelled_write_bytes: writes canceled before completion per kernel accounting.

rchar/wchar do not equal physical read/write bytes. For instance, page cache hits increase rchar without increasing read_bytes proportionally.

### 11.3. iostat

~~~sh
iostat -xz 1
~~~

Commonly watched fields:

- r/s, w/s: read/write requests per second.
- rkB/s, wkB/s: read/write throughput.
- await: average wait time as calculated by the tool.
- aqu-sz: average queue length.
- %util: percentage of time the device was busy per the tool's definition.

On parallel devices like NVMe, %util does not always capture full saturation. Combine throughput, latency, queue depth, and device characteristics.

### 11.4. vmstat and the Page Cache

~~~sh
vmstat 1
cat /proc/meminfo
~~~

vmstat shows memory, swap, and I/O trends. /proc/meminfo includes fields such as Cached, Dirty, Writeback, Buffers, and MemAvailable. Do not mechanically sum page cache and RSS, because page sets can overlap.

### 11.5. Measuring Throughput and Latency

For an I/O workload, record:

- Throughput: bytes/sec or requests/sec.
- IOPS: I/O operations per second.
- Latency: p50, p95, p99, and max.
- Queue depth: pending/active requests.
- CPU utilization and syscall counts.
- Cache hit/miss or read_bytes/write_bytes if available.
- Dirty pages and writeback durations.
- Page fault rate if using mmap or memory-mapped access.

Do not measure just once. Use representative workloads, warm-up runs, multiple iterations, and consistent cache conditions.

### 11.6. Warm Cache vs. Cold Cache

File read benchmarks can yield drastically different results:

- **Warm cache:** data is already in the page cache; most reads avoid storage I/O.
- **Cold cache:** data is absent from cache and must be read from the device.
- **Mixed workload:** partial hits, partial misses.

State explicitly which case a benchmark measures. Do not drop system-wide caches on production machines just to run a cold-cache test; doing so affects every process. Use a test host or a dataset larger than RAM and control the benchmark environment.

## 12. Example Comparison of File Reading Approaches

### 12.1. Byte-by-Byte Reading

~~~c
char ch;
while (read(fd, &ch, 1) == 1) {
    process(ch);
}
~~~

This can generate a huge number of syscalls, even though the kernel or libraries may apply internal optimizations. It is usually unsuitable for high throughput.

### 12.2. Block Reading

~~~c
unsigned char buffer[64 * 1024];
ssize_t n;

while ((n = read(fd, buffer, sizeof(buffer))) > 0) {
    process_block(buffer, (size_t)n);
}
~~~

Block reading reduces syscalls and enables batch processing. Production code must handle EINTR, errors, and EOF; read can return fewer bytes than the buffer size even before EOF.

### 12.3. Reading with stdio

~~~c
#include <stdio.h>

void process_file(FILE *fp) {
    unsigned char buffer[64 * 1024];
    size_t n;

    while ((n = fread(buffer, 1, sizeof(buffer), fp)) > 0) {
        process_block(buffer, n);
    }

    if (ferror(fp)) {
        /* handle read error */
    }
}
~~~

stdio can buffer in user space and aggregate small reads. However, if the program already uses a large buffer and calls read in blocks, adding a stdio buffer layer may bring little extra benefit.

### 12.4. How to Choose

- Use block I/O when sequentially processing large files.
- Use stdio when convenient APIs and default buffering suffice.
- Use mmap when accessing file regions by address or sharing mappings.
- Use vectored I/O when data resides across multiple buffers.
- Use sendfile/splice for suitable data-transfer pipelines.
- Use O_DIRECT only after measuring, understanding alignment, and having a specific reason to manage page caching independently.

## 13. Common Misconceptions and Mistakes

| Misconception/mistake | Consequence | Accurate view or fix |
| --- | --- | --- |
| Buffer and cache are the same | Flawed data lifecycle design | Buffers smooth/stage data; caches keep data for reuse |
| DMA means zero-copy | Overlooks remaining user/kernel copies | DMA only avoids CPU copying between device and RAM |
| Page cache hit means zero copy | Underestimates buffered read cost | Buffered reads still copy page cache to user buffer |
| write returning success means durable | Data loss on crash | Account for writeback, fsync, and device caches |
| fflush equals fsync | Library buffer flushed, storage not guaranteed durable | fflush pushes user buffer; fsync requests file sync |
| One write always sends all bytes | Data loss on partial write | Check return value and continue remaining bytes |
| writev is automatically zero-copy | Confuses vectored I/O with DMA/zero-copy | writev packs multiple buffers in one syscall; may still copy |
| O_DIRECT is always faster | Higher latency or lost cache hits | Use only after benchmarking workload and meeting alignment |
| Bigger buffer is always better | Higher RAM, latency, and unflushed data | Size buffers by throughput/latency trade-off |
| Request merging always cuts latency | May wait for batch or create oversized requests | Measure both throughput and tail latency |
| Summing RSS and page cache equals RAM used | Double-counts file mappings | Use kernel accounting and understand overlapping page sets |
| 100% %util proves NVMe saturation | Misinterprets parallel devices | Combine throughput, latency, and queue depth |

## 14. I/O Optimization Workflow

A practical workflow:

1. **Define the goal:** throughput, IOPS, latency, or durability.
2. **Measure baseline:** end-to-end time, syscall count, CPU, device latency, and queue depth.
3. **Locate the costly layer:** application, syscall, copy, page cache, block layer, driver, or device.
4. **Choose buffers:** test a few representative sizes within memory budgets.
5. **Controlled batching:** set size thresholds and flush timers.
6. **Exploit locality:** read sequentially or order accesses when semantics permit.
7. **Reduce copies:** consider readv/writev, mmap, sendfile, or splice when suitable.
8. **Inspect page cache:** separate warm/cold workloads and track dirty/writeback behavior.
9. **Preserve durability:** benchmark with fsync/fdatasync if the application genuinely requires it.
10. **Control concurrency:** avoid unbounded queues and apply backpressure.
11. **Re-benchmark:** compare throughput and p95/p99 latency under identical conditions.
12. **Verify correctness:** confirm no lost, duplicated, or reordered data.

## 15. Self-Check Exercises

### Exercise 1: Buffer or Cache?

A program holds 64 KiB of unwritten data to combine into a single write. Which technique is this?

**Hint:** Buffering. Data is staged temporarily to combine operations; the main goal is cutting overhead from many small writes.

### Exercise 2: Page Cache Hit

A file is already in the page cache. The application calls read and gets data immediately. Can we conclude no copy occurred?

**Hint:** No. Typical buffered reads still copy data from the kernel page cache to the user-space buffer even without reading storage.

### Exercise 3: DMA

An SSD uses DMA to read data into RAM/page cache. Why might the CPU still have to copy data?

**Hint:** A buffered read may still copy from the page cache into the user-space buffer after DMA finishes.

### Exercise 4: Request Merge

Two read requests for consecutive blocks on the same device are merged. What does this technique reduce?

**Hint:** It reduces the number of requests/commands and management overhead; total bytes to read do not necessarily drop.

### Exercise 5: writev

An application has three scattered buffers to write sequentially. Why can writev help?

**Hint:** Sends multiple memory regions in a single syscall without concatenating them into one contiguous buffer first. You must still handle partial writes and kernel copies if present.

### Exercise 6: fflush and fsync

After fflush, is data guaranteed to be durable on storage?

**Hint:** No. fflush pushes data from the library buffer to the file descriptor; fsync/fdatasync requests synchronization at the filesystem/storage layer per platform semantics.

### Exercise 7: mmap

Which explicit copy does mmap avoid compared to reading into an application buffer?

**Hint:** It avoids copying from the page cache into a read-provided buffer; accessing the mapping can still incur page faults and I/O.

### Exercise 8: O_DIRECT

Why can O_DIRECT be slower than buffered I/O for a workload repeatedly reading the same data?

**Hint:** It limits page cache benefits; reads may hit storage repeatedly instead of cache. It also carries alignment requirements and its own costs.

### Exercise 9: Oversized Buffer

A server increases its buffer from 64 KiB to 64 MiB; throughput ticks up slightly, while p99 latency and RAM jump sharply. What should be evaluated?

**Hint:** Longer batch wait times, queueing, memory pressure, and tail latency. Pick a balance point per SLA rather than maximizing buffer size.

### Exercise 10: Page Cache Benchmarking

Two benchmarks reading the same file produce vastly different results; one ran after the file was read, and the other ran on uncached data. What is the likely cause?

**Hint:** Warm cache vs. cold cache difference. Document page cache state and measure both cache hits and storage I/O per your goal.

## 16. Core Terminology

| Term | Meaning |
| --- | --- |
| **Buffering** | Temporarily holding data to smooth rates or aggregate operations |
| **Caching** | Keeping a copy of data for reuse |
| **Queue** | List of pending work items or requests |
| **Batching** | Grouping multiple small operations into one batch |
| **Request coalescing/merging** | Combining compatible requests into fewer/larger requests |
| **Page cache** | Kernel-managed cache of file contents in RAM |
| **Read-ahead** | Prefetching regions the kernel predicts will be accessed |
| **Dirty page** | Page modified in memory and not yet fully written back to storage |
| **Writeback** | Process of writing dirty pages out to the device |
| **DMA** | Device transferring data between itself and RAM without CPU copying byte by byte |
| **Scatter/gather** | Describing data across multiple memory regions in one operation |
| **Vectored I/O** | readv/writev operating on a list of buffers in a single syscall |
| **mmap** | Mapping a file/memory region into an address space |
| **sendfile** | Transferring data between a file descriptor and socket inside the kernel |
| **splice** | Transferring data through a pipe via Linux kernel mechanisms |
| **O_DIRECT** | Direct I/O mode limiting page cache involvement per platform support |
| **Partial write** | A write call writing only part of the requested bytes |
| **Durability** | Ability of data to survive failures under chosen guarantees |
| **fsync/fdatasync** | APIs requesting synchronization of file data/metadata |
| **Backpressure** | Throttling a producer based on downstream consumption capacity |
| **IOPS** | I/O operations per second |
| **Throughput** | Amount of data processed per unit time |
| **Latency** | Time from request submission to completion |

I/O performance depends on both operation size and the data path. Buffering reduces call counts and smooths rates; batching/coalescing cuts fixed overhead of small requests; the page cache avoids repeated storage reads; DMA reduces CPU work when devices move data. APIs such as mmap, readv/writev, sendfile, and splice can reduce certain copies or syscalls, though each brings distinct conditions and trade-offs. **Measure end-to-end, distinguish cache hits from physical I/O, and preserve durability requirements**; an optimization is worthwhile only when it improves throughput or latency while keeping data intact and resources bounded.
