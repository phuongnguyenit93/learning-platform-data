# Buffered I/O, Direct I/O, and Synchronous I/O to Storage

When a program writes data to a file, the write call returning does not necessarily mean the data rests safely on the storage device. With buffered I/O, the kernel usually accepts data into the page cache and writes it to the device later. With direct I/O, the application requests a file read/write path that limits use of the page cache. With synchronous I/O, the application requires the operation to be considered complete only upon a specific synchronization condition; if durability is needed, that condition must include synchronizing required data and metadata down to storage.

These three concepts are often mistaken for three mutually exclusive choices. In reality, **buffered/direct** describes how data traverses the kernel cache, whereas **synchronous/asynchronous** describes how the application waits for results. **Durability** asks whether data survives a failure. An operation can use buffered I/O yet still require synchronization via fsync or O_SYNC; an operation using O_DIRECT does not automatically guarantee durable data.

On Linux, buffered file I/O typically uses the page cache. On read, the kernel may serve data from the page cache or read from storage into cache. On write, the kernel usually copies data into the page cache, marks pages dirty, and flushes them to the device later. O_DIRECT asks to reduce or bypass the page cache for file data depending on filesystem and device support, but usually imposes alignment requirements and does not mean every operation is zero-copy. O_SYNC/O_DSYNC, fsync, and fdatasync provide distinct synchronization levels so applications can control completion timing and durability.

This lesson focuses on choosing the right mechanism for a workload: repeatedly read files, databases managing their own caches, crash-safe logs, batch writers, or workloads needing predictable latency. The goal is understanding the data path, API limits, and how to verify behavior with Linux tools.

## Learning Objectives

After this lesson, you will be able to:

1. Distinguish buffered I/O, direct I/O, synchronous I/O, asynchronous I/O, and durable I/O.
2. Describe the read/write path through user space, kernel page cache, filesystem, block layer, driver, and device.
3. Explain cache hit/miss, read-ahead, dirty pages, and writeback in buffered I/O.
4. Explain the role and limitations of the O_DIRECT flag.
5. Recognize alignment requirements for buffers, offsets, and lengths when using direct I/O.
6. Distinguish a syscall returning from data being durably synchronized.
7. Compare O_SYNC, O_DSYNC, fsync, and fdatasync.
8. Explain why fflush does not equal fsync and close does not guarantee durability.
9. Combine direct I/O with synchronization requirements when workloads need both.
10. Analyze consistency when mixing buffered I/O and direct I/O on the same file.
11. Handle partial reads/writes, EINTR, ENOSPC, and deferred writeback errors.
12. Choose an I/O mechanism based on working set, latency, throughput, memory budget, and recovery needs.
13. Use strace, iostat, vmstat, /proc/PID/io, and fio to observe and measure I/O.
14. Design controlled experiments comparing buffered, direct, and synchronous I/O.

## 1. Three Axes to Distinguish

### 1.1. Buffered I/O

**Buffered I/O** is file access that uses the kernel's page cache for file data. On read, the kernel can serve from cache; on write, the kernel usually accepts data into cache first and writes to the device per writeback policy.

Benefits:

- Leverages data already resident in RAM.
- Reduces storage reads on repeated accesses.
- Kernel can perform read-ahead for sequential accesses.
- Kernel can coalesce small writes into larger I/Os.
- Applications do not need to manage file caching themselves.

Trade-offs:

- Data may exist simultaneously in user buffers and the page cache.
- Copying may occur between user space and kernel space.
- Write return time is usually earlier than durability time.
- Page cache pages can be reclaimed under memory pressure.

### 1.2. Direct I/O

**Direct I/O** is a mode requesting a file read/write path that limits or bypasses the page cache for file data. On Linux, the standard flag is O_DIRECT.

Potential benefits:

- Avoids warming the page cache or evicting other cached data.
- Eliminates some copies between the page cache and user buffers.
- Fits applications managing their own caches or specialized access patterns.
- Gives applications tighter control over buffers and I/O scheduling in some systems.

Trade-offs:

- May impose strict alignment requirements.
- Applications must manage caching and locality themselves.
- Does not automatically guarantee durability.
- Can be slower than buffered I/O if data is accessed repeatedly.
- Interactions with buffered I/O on the same file must be handled carefully.
- Not all filesystems and I/O paths support it identically.

### 1.3. Synchronous I/O

**Synchronous I/O** in API terms means the calling thread waits for completion per the call's semantics. For instance, a normal file read waits until data is provided; a normal write may return after the kernel accepts the data, even while it stays dirty in the page cache.

Key point: **a blocking syscall does not equal a durable write**. write may block until the kernel copies data into the page cache without waiting for the device to confirm persistence. To require synchronization to storage, use O_SYNC/O_DSYNC or fsync/fdatasync per appropriate semantics.

### 1.4. Asynchronous I/O

**Asynchronous I/O** lets an application submit a request and move on to other work; completion is reported later via completion events, callbacks, queues, or equivalent mechanisms.

Asynchronous does not automatically imply direct I/O or buffered I/O. An async API can use the page cache or direct I/O depending on mechanism. Likewise, async completion does not automatically mean data is durable without explicit durability requests.

### 1.5. Durability

**Durability** is the guarantee that committed data survives crashes within the guarantees provided by the filesystem, kernel, controller, and device. Achieving durability requires considering:

- User-space library buffers.
- Kernel page cache and writeback.
- Filesystem journal/metadata.
- Block layer and flush/FUA commands.
- Controller or device write caches.
- Power-loss protection for caches.

A successful write call merely indicates the API layer accepted the reported bytes. It does not prove the entire storage stack finished synchronizing.

### 1.6. Comparison Table

| Concept | Question answered | Common mechanisms |
| --- | --- | --- |
| Buffered | Does file data pass through the page cache? | Standard read/write |
| Direct | Is limiting page cache for file data requested? | O_DIRECT |
| Synchronous | Until which completion condition does the caller wait? | Blocking read/write, O_SYNC/O_DSYNC |
| Asynchronous | Can the app receive completion after continuing other work? | io_uring, AIO, or async APIs |
| Durable | Is data required to be synced to survive crashes? | fsync, fdatasync, O_SYNC/O_DSYNC |

These options are not mutually exclusive. For example, buffered + synchronous durability is common for batch log writers; direct + synchronous durability is used in databases or self-caching workloads.

## 2. Path of a Buffered Read

### 2.1. Cache Hit

When an application calls read and data is already in the page cache:

1. The application thread invokes the read syscall.
2. The CPU transitions from user mode to kernel mode.
3. The kernel validates the file descriptor, offset, and permissions.
4. The filesystem locates the corresponding page in the page cache.
5. The kernel copies the requested data into the application buffer.
6. read returns the byte count.

~~~text
Application buffer
       ▲
       │ copy_to_user
       │
Kernel page cache (cache hit)
       │
       └── No storage read needed this time
~~~

A cache hit avoids physical I/O, yet typical buffered reads may still copy from the page cache to the user buffer. Thus, a cache hit does not equal zero-copy.

### 2.2. Cache Miss

If the page is not in the page cache:

1. The kernel identifies the file region to read.
2. The filesystem creates or finds the page/folio management structure.
3. The read request is passed down to the block layer.
4. The driver prepares the request and DMA mapping if supported.
5. The device reads data from media and transfers it to RAM.
6. The kernel marks the data ready in the page cache.
7. The kernel copies the required portion into the user buffer.
8. read returns to the application.

~~~text
Storage media
     │
     │ I/O request
     ▼
Device / controller
     │
     │ DMA
     ▼
RAM: kernel page cache
     │
     │ copy_to_user
     ▼
Application buffer
~~~

DMA cuts the CPU's work of copying byte by byte from device to RAM. Still, buffered reads usually involve copying from the page cache to user space.

### 2.3. Read-Ahead

Upon detecting sequential access, the kernel may prefetch upcoming file regions. If the application continues reading sequentially, the data may already be in the page cache when requested.

Read-ahead can improve throughput, though not always. For random access, prefetching pulls unneeded data into RAM, wastes I/O, and evicts useful cached data.

### 2.4. When Buffered Read Fits

Buffered read usually fits when:

- Files are read repeatedly.
- The working set fits in RAM.
- The application wants to share the OS's unified page cache.
- Sequential access and read-ahead help.
- The application prefers not to manage alignment and caching manually.

Examples: web servers serving static files, log processors, configuration readers, or services using standard libraries.

## 3. Path of a Buffered Write

### 3.1. write Typically Updates the Page Cache

With buffered write, the kernel generally copies data from the user buffer into the page cache, marks pages dirty, and can return before storage finishes writing.

~~~text
Application buffer
       │
       │ copy_from_user
       ▼
Kernel page cache
       │
       │ mark dirty
       ▼
Background writeback
       │
       ▼
Block layer / driver
       │
       │ DMA
       ▼
Storage device
~~~

This mechanism lets the application keep working while the kernel batches modifications and flushes them to the device.

### 3.2. Dirty Pages and Writeback

- **Clean page:** RAM contents match the backing file and can generally be reclaimed and re-read when needed.
- **Dirty page:** modified in memory and not yet fully written back to backing storage.
- **Writeback:** the process where the kernel writes dirty pages out to the device.

The kernel can trigger writeback when dirty pages exceed thresholds, on a timer, during memory reclaim, or when the application requests synchronization.

### 3.3. Why Does write Return Early?

If every write waited for physical storage completion, throughput would drop sharply. Buffered writes let the kernel accept data into RAM first and merge small writes into larger requests.

Example of an application writing 1,000 records:

- Writing each record with small write calls creates many syscalls.
- Libraries or the application aggregate records into a buffer.
- The kernel accepts data blocks into the page cache.
- The filesystem/block layer may merge compatible write regions.
- Writeback flushes data in batches.

The benefit is lower fixed overhead. The trade-off is a window where data lives only in volatile memory.

### 3.4. When Buffered Write Fits

Buffered write usually fits when:

- Throughput matters more than single-write latency.
- The kernel page cache helps coalesce and optimize I/O.
- Data is read back shortly after being written.
- The application accepts batch or transaction-level synchronization.
- The application does not need custom cache management.

Examples: logs tolerating minor loss on crash, downloading files and syncing on completion, or sequential file processing.

## 4. Direct I/O with O_DIRECT

### 4.1. What Does O_DIRECT Do?

On Linux, O_DIRECT is a flag passed to open requesting file I/O minimize page cache involvement for data. The aim is bypassing the page cache along the data I/O path as supported by the filesystem/kernel.

~~~c
int fd = open("data.bin", O_RDONLY | O_DIRECT);
~~~

O_DIRECT does not mean:

- All metadata bypasses caches.
- No buffers exist anywhere in the kernel or device.
- The CPU performs zero data copies.
- Operations are automatically power-loss durable.
- Performance is always higher than buffered I/O.

Exact mechanics depend on the filesystem, kernel, device, and file type.

### 4.2. Direct Read Path

With direct read, the kernel normally avoids placing file data in the page cache. The user-space buffer must meet alignment requirements. The kernel/driver can pin or map the pages and coordinate DMA so the device transfers data into the corresponding RAM.

~~~text
Application buffer (aligned)
       ▲
       │ data transfer via direct-I/O path
       │
Kernel / filesystem / driver
       ▲
       │ DMA or appropriate device mechanism
       │
Storage device
~~~

High-level diagram. Direct I/O still passes through the kernel, filesystem, and driver for permission checks, mapping, request management, and error handling. Never interpret "direct" as the application talking straight to hardware without the kernel.

### 4.3. Alignment Requirements

Direct I/O usually enforces alignment on one or more elements:

- Buffer address in RAM.
- File offset.
- Requested read/write byte count.

Alignment can depend on the filesystem, device, file type, and kernel. Some systems align to logical block size or specific memory alignment; do not assume every machine uses 512 or 4096 bytes.

Linux can expose alignment info via statx with the STATX_DIOALIGN flag on supported kernel/filesystem versions. Otherwise, consult filesystem documentation or inspect the specific environment's constraints.

### 4.4. Allocating an Aligned Buffer

posix_memalign allocates memory aligned to a power of two that is a multiple of sizeof(void *):

~~~c
#include <stdlib.h>

void *buffer = NULL;
size_t alignment = 4096;
size_t length = 4096;

int rc = posix_memalign(&buffer, alignment, length);
if (rc != 0) {
    /* rc is the error code */
}
~~~

4096 is a common illustrative value, not a universal rule for every direct-I/O path. Production applications must query exact filesystem/device alignment and ensure offsets and lengths also comply.

### 4.5. Direct Read Example on Linux

~~~c
#define _GNU_SOURCE
#include <errno.h>
#include <fcntl.h>
#include <stdio.h>
#include <stdlib.h>
#include <unistd.h>

int main(void) {
    const size_t alignment = 4096; /* illustrative; verify on system */
    const size_t length = 4096;
    void *buffer = NULL;

    int rc = posix_memalign(&buffer, alignment, length);
    if (rc != 0) {
        fprintf(stderr, "posix_memalign failed: %d\n", rc);
        return 1;
    }

    int fd = open("data.bin", O_RDONLY | O_DIRECT);
    if (fd < 0) {
        perror("open");
        free(buffer);
        return 1;
    }

    ssize_t n;
    do {
        n = pread(fd, buffer, length, 0);
    } while (n < 0 && errno == EINTR);

    if (n < 0) {
        perror("pread");
        close(fd);
        free(buffer);
        return 1;
    }

    printf("read %zd bytes\n", n);

    close(fd);
    free(buffer);
    return 0;
}
~~~

This example reads the start of a file using a 4096-byte aligned buffer. The file descriptor, buffer, offset, and length must all satisfy filesystem alignment requirements. pread may return fewer bytes than requested, e.g., near EOF; the application must check the returned byte count. Subsequent reads must continue satisfying offset, buffer, and length alignment.

Some filesystems reject O_DIRECT or support it under different conditions. If open returns EINVAL or direct I/O fails, verify alignment and filesystem support instead of assuming a kernel bug.

### 4.6. Direct Write

Direct write also requires compliant buffers, offsets, and lengths. Data takes the direct-I/O path and typically skips the page cache for file data. However, O_DIRECT by itself does not request durable synchronization down to media.

If an application needs both direct I/O and durability, combine it with an appropriate synchronization mechanism such as O_DSYNC/O_SYNC or fdatasync/fsync per platform semantics. Direct and synchronous are independent choices.

### 4.7. Mixing Buffered and Direct I/O on the Same File

Mixing buffered I/O and O_DIRECT on the same file region can cause consistency or performance problems if filesystem rules are violated. The kernel may have to flush or invalidate affected cache pages; certain concurrent accesses may be unsupported or behave filesystem-dependently.

Practical guidelines:

- Avoid having multiple threads write the same file region in both modes without explicit synchronization.
- Do not assume the page cache and direct-I/O path automatically coordinate optimally.
- If switching modes, synchronize data and follow filesystem guidelines.
- Check error handling and semantics on the actual filesystem.
- Prefer a consistent I/O strategy for each data region.

### 4.8. When O_DIRECT Fits

Consider direct I/O when:

- The application maintains its own cache and wants to avoid a duplicate copy in the kernel page cache.
- Workloads access large datasets with little reuse.
- Memory footprint and cache pollution must be tightly controlled.
- A database or storage engine manages its own buffer pool.
- Gains have been measured on the target filesystem and device.

Never enable O_DIRECT just hoping it will be "faster." If files are read repeatedly, the page cache can be substantially faster.

## 5. Synchronous I/O and Completion Conditions

### 5.1. Blocking Read/Write Is Not Durability

An ordinary read may block until data is provided. An ordinary write may block due to buffers, memory pressure, or writeback, yet when it returns, data may still reside solely in the page cache.

Example:

~~~c
ssize_t n = write(fd, data, length);
~~~

If n equals length, the kernel accepted the reported bytes. That alone does not mean data was durably written to the device.

Distinguish three milestones:

1. The application transferred bytes to the kernel.
2. The filesystem/kernel issued and completed I/O under a given condition.
3. Required data and metadata were requested to be durably synchronized per filesystem and device semantics.

### 5.2. O_SYNC

O_SYNC requires every write on the file descriptor to complete under synchronized I/O file integrity completion. Broadly, the operation must synchronize data and metadata required to guarantee the file can be read back reflecting the write.

~~~c
int fd = open("ledger.dat",
              O_WRONLY | O_CREAT | O_APPEND | O_SYNC,
              0640);
~~~

With O_SYNC, writes can incur higher latency waiting for synchronization. It suits cases where every write needs stronger guarantees and the application does not want to batch multiple writes before a sync.

O_SYNC is not a guarantee beyond what the filesystem, driver, controller, and device actually uphold. Hardware must properly honor flush/FUA commands or equivalent mechanisms used by the storage stack.

### 5.3. O_DSYNC

O_DSYNC requires synchronized I/O data integrity completion. It synchronizes data plus metadata needed to retrieve that data, without necessarily syncing unrelated metadata.

For example, metadata updated solely for access timestamps might not need the same sync level as file data. Metadata such as file size when appending still must be synced if needed to read the new data correctly.

~~~c
int fd = open("records.bin",
              O_WRONLY | O_CREAT | O_APPEND | O_DSYNC,
              0640);
~~~

O_DSYNC may reduce some work relative to O_SYNC depending on workload and filesystem, though actual benefit must be measured. Do not assume it is always faster.

### 5.4. How O_SYNC and O_DSYNC Differ

| Flag | High-level sync condition | Focus |
| --- | --- | --- |
| O_SYNC | Data integrity + file integrity completion | Syncs file data and metadata under stronger semantics |
| O_DSYNC | Data integrity completion | Syncs data and metadata needed to read the data back |
| No sync flag | write may return once kernel accepts data | Writeback can happen later |

Consult POSIX/Linux documentation for exact names and semantics. These flags govern write behavior; they do not replace transaction design or multi-file consistency guarantees.

### 5.5. fsync

fsync requests synchronization of modified file data along with necessary file metadata. The call typically waits until the filesystem signals completion per system semantics.

~~~c
if (fsync(fd) != 0) {
    perror("fsync");
}
~~~

Applications often call fsync after writing a batch of records or updating an important file. Calling fsync per record can increase latency and reduce throughput; batching records before syncing creates a window where data can be lost if a crash occurs before the next sync.

### 5.6. fdatasync

fdatasync requests synchronization of file data and metadata needed to retrieve that data. It can avoid syncing metadata that does not affect reading back contents, such as certain timestamp updates.

~~~c
if (fdatasync(fd) != 0) {
    perror("fdatasync");
}
~~~

If a write extends file size, size metadata must still be synced so the new data can be retrieved. fdatasync generally fits when preserving file content without syncing all metadata like fsync.

### 5.7. fflush Is Not fsync

With C stdio, fprintf/fwrite may only update the library's user-space buffer. fflush pushes buffered library data down to the file descriptor, typically via write. It does not ask the filesystem to sync data to the device.

~~~c
if (fflush(fp) != 0) {
    perror("fflush");
}

if (fsync(fileno(fp)) != 0) {
    perror("fsync");
}
~~~

To synchronize data written via stdio, first verify fflush succeeds, and only then call fsync or fdatasync on the underlying file descriptor. Skipping fflush leaves data stranded in the user-space buffer invisible to fsync.

### 5.8. close Does Not Replace fsync

close/fclose releases the file descriptor/stream and may cause the library to flush its buffer. However, closing a file is not equivalent to fsync by default. Dirty data in the page cache may still be written out afterward.

Some deferred write errors may only surface at fsync or close. Applications must check return values of write, fflush, fsync/fdatasync, and close as required.

### 5.9. sync_file_range Is Not a Durability Substitute

Linux provides sync_file_range to control writeback over a file range in certain scenarios. While useful for streaming writes or managing dirty pages, it does not provide the same durability guarantees as fsync. Never substitute it for fsync when crash durability is required.

## 6. Common I/O Combinations

### 6.1. Buffered + Asynchronous

The application uses an async API while file data still traverses the page cache. This boosts concurrency while retaining cache benefits. Completion of an async operation must be interpreted per the specific API; it does not automatically mean data was synced to media.

### 6.2. Buffered + Synchronous Durability

The application writes through the page cache and then calls fdatasync/fsync per transaction or batch. This is a common pattern for logs/databases wanting buffering benefits while controlling commit points.

~~~text
Application writes
       │
       ▼
Page cache (dirty)
       │
       │ fdatasync/fsync
       ▼
Filesystem / block layer
       │
       ▼
Storage completion
       │
       ▼
Application confirms commit
~~~

### 6.3. Direct + Synchronous

The application uses O_DIRECT to limit page caching and pairs it with O_DSYNC/O_SYNC or appropriate sync calls. This suits storage engines managing their own buffer pools or workloads requiring tight cache control.

Even so, direct I/O still requires handling alignment, partial I/O, concurrency, metadata, and durability. Do not skip fsync merely because O_DIRECT is used.

### 6.4. Direct + Asynchronous

An application can issue asynchronous direct I/O using a supported API. This keeps many requests in flight without blocking a thread per operation. However, the application must manage buffer lifetimes, alignment, completion, cancellation, and ordering.

### 6.5. Selection Matrix

| Buffered/direct | Sync/async | Characteristics | Example workloads |
| --- | --- | --- | --- |
| Buffered | Blocking sync syscall, no durability flag | Typically uses page cache; write may return before writeback | Regular files, sequential processing |
| Buffered | Async | Exploits page cache with many pending requests | High-concurrency I/O servers |
| Buffered | Sync durability | Page cache + fsync/fdatasync or O_SYNC/O_DSYNC | Logs/transactions needing commits |
| Direct | Blocking | Limits page cache; caller waits for operation | Storage engines managing own caches |
| Direct | Async | Direct path with async completion | Databases or specialized I/O engines |
| Direct | Sync durability | Direct path paired with sync requirement | Workloads with custom cache & durability rules |

Specific combinations may be constrained by filesystem, kernel, API, and device. Verify actual support rather than inferring from flag names alone.

## 7. Durability Across Storage Layers

### 7.1. Layers Where Data Can Wait

~~~text
C stdio buffer (user space)
       │ fflush
       ▼
Kernel page cache (dirty)
       │ writeback / fsync
       ▼
Filesystem / journal
       │ block I/O + flush/FUA
       ▼
Controller/device cache
       │
       ▼
Non-volatile media
~~~

Each layer can acknowledge completion at a different stage. Applications must choose APIs and protocols so durability requirements propagate across the entire stack.

### 7.2. Filesystem Journals

Filesystem journaling protects filesystem structure and recovers metadata after crashes per specific journal modes. Never assume all recently written file contents are durable solely because the filesystem uses a journal.

Different journaling and ordering modes carry different semantics. Applications still need fsync/fdatasync when transaction-level data preservation is required.

### 7.3. Atomicity and Durability Differ

- **Atomicity:** an operation appears as an indivisible unit without exposing half-finished state within its guarantee scope.
- **Durability:** once commit is acknowledged, data survives failures under the chosen guarantee level.
- **Consistency:** data state satisfies application invariants.
- **Ordering:** operations become observable in the sequence required by the application.

fsync synchronizes file data/metadata, but does not automatically combine multiple writes into an atomic transaction. Applications need write-ahead logs, private journals, rename protocols, or suitable filesystem mechanisms for atomicity.

### 7.4. Write Temp File Then Rename

A safer pattern for updating configuration files is:

1. Create a temporary file in the same filesystem/directory.
2. Write the full contents.
3. fsync the temporary file.
4. rename the temporary file to the target name.
5. fsync the directory containing the entry if rename/creation must survive a crash.

~~~text
write temp file
      │
      ▼
fsync(temp file)
      │
      ▼
rename(temp, target)
      │
      ▼
fsync(parent directory)
      │
      ▼
commit update
~~~

This is a general POSIX/Linux pattern; handle permissions, existing files, per-step errors, and filesystem semantics. Calling fsync on a file does not necessarily persist a new directory entry or rename; syncing the directory may be required.

### 7.5. Device Write Caches

Devices may signal completion while data sits in a write cache. The filesystem/block layer uses flush or Force Unit Access (FUA) per protocol capabilities to force data to non-volatile media or power-loss-protected storage.

If firmware or hardware violates reported semantics, software cannot conjure absolute durability via fsync alone. Critical systems must verify the drive, controller, battery/PLP, and cache configuration.

## 8. Error Handling and Partial I/O

### 8.1. read/write May Return Fewer Bytes Than Requested

A read or write call can return fewer bytes than length. This is not necessarily an error. EOF, signals, special sockets/files, or request limits can produce partial completion.

Applications must inspect the returned byte count and continue with the remainder when protocol permits.

### 8.2. EINTR

If a syscall is interrupted by a signal before completion, it can return -1 with errno set to EINTR. The usual pattern is retrying if no side effects were reported. If the syscall already transferred some data, it normally returns the handled byte count instead of EINTR; the application must advance its offset by that count.

### 8.3. ENOSPC and EDQUOT

Buffered writes may initially succeed, with ENOSPC or EDQUOT surfacing later during writeback, fsync, or close. Applications should therefore check errors on sync and close as well, especially for critical data.

### 8.4. EIO and Device Errors

I/O errors can arise when the device, controller, filesystem, or link reports failure. With buffered I/O, errors may be deferred until the kernel actually writes dirty pages. Never ignore fsync errors just because prior writes succeeded.

### 8.5. Retries and Idempotency

If fsync returns an error or storage connectivity fails, the application may not know exactly how much data reached disk. Retrying a non-idempotent operation can produce duplicate records or invalid state.

Transaction designs should use sequence numbers, transaction IDs, checksums, or recoverable write protocols to distinguish committed operations from ones needing retry.

## 9. Choosing Buffers and Synchronization Strategies

### 9.1. Sync on Every Write

Advantages:

- Minimal unsynced data window.
- Simple application logic.
- Each write has completion under sync semantics.

Disadvantages:

- Per-record latency can be high.
- Throughput drops from waiting on storage repeatedly.
- Can generate many small flush/FUA commands or commits.

### 9.2. Batch Many Writes Then fdatasync

The application writes multiple records to the page cache and calls fdatasync after each batch.

Advantages:

- Amortizes sync across many records.
- Can improve throughput.
- Establishes clear batch commit points.

Trade-offs:

- Crashing before sync can lose records in the current batch.
- Large batches increase RAM usage and pre-commit latency.
- Requires accurately tracking which batches were confirmed.

### 9.3. Choosing Sync Intervals by RPO

Recovery Point Objective (RPO) is the maximum acceptable data loss in a failure. If an application tolerates losing at most 100 ms of logs, it can sync at or below a matching interval, accounting for actual flush duration and bursts.

RPO is not purely timer-based. If a critical transaction requires immediate confirmation, sync per transaction instead of waiting on a batch timer.

### 9.4. Buffer Size and Sync Interval

When choosing buffers, weigh:

- Record and batch sizes.
- Device throughput.
- p95/p99 latency.
- Maximum permitted RAM.
- Concurrent writer count.
- Sync frequency and acceptable loss window.
- Recovery behavior on writeback failure.

Larger buffers are not always better. Huge batches can raise throughput while worsening latency and increasing uncommitted data exposure.

## 10. Observing Buffered, Direct, and Synchronous I/O

### 10.1. strace: Viewing Syscalls and Open Flags

~~~sh
strace -ttT -e trace=openat,read,write,pread64,pwrite64,fsync,fdatasync,close ./program
~~~

strace reveals which APIs an application calls, request sizes, return values, and syscall durations. Because it adds overhead, never treat strace timings as final benchmark numbers.

### 10.2. /proc/PID/io

~~~sh
cat /proc/1234/io
~~~

Common Linux fields:

- rchar/wchar: bytes read/written by the process via syscalls per kernel accounting.
- read_bytes/write_bytes: bytes accounted as read/written at the storage layer per kernel definition.
- cancelled_write_bytes: writes canceled before completion per kernel statistics.

rchar can climb on cache hits without read_bytes climbing proportionally. Thus, the two metric pairs answer different questions.

### 10.3. iostat

~~~sh
iostat -xz 1
~~~

Observe:

- r/s and w/s: read/write requests per second.
- rkB/s and wkB/s: throughput.
- await: average wait time as calculated by the tool.
- aqu-sz: average queue length.
- %util: fraction of time the device was busy as reported by the tool.

With NVMe or parallel devices, %util does not always capture full saturation. Combine throughput, latency, queue depth, and device traits.

### 10.4. vmstat and Memory Pressure

~~~sh
vmstat 1
cat /proc/meminfo
~~~

Buffered I/O can grow page cache and dirty pages. Monitor Dirty, Writeback, MemAvailable, and swap-in/out to detect memory pressure or writeback bottlenecks.

### 10.5. fio

fio generates read/write workloads with configurable block size, queue depth, job count, direct flag, and fsync policy.

~~~sh
fio --name=buffered-read --filename=/mnt/test/data.bin \
    --rw=read --bs=128k --iodepth=1 --direct=0 \
    --runtime=30 --time_based --group_reporting

fio --name=direct-read --filename=/mnt/test/data.bin \
    --rw=read --bs=128k --iodepth=16 --direct=1 \
    --runtime=30 --time_based --group_reporting
~~~

These two commands are configuration examples, not conclusive benchmarks. Create appropriate test files, specify cache state, dataset size, filesystem, device, and permissions, and avoid running on production data. direct=1 requests direct I/O; fio may require alignment matching the block size and device.

### 10.6. Benchmarks Require Controlled Conditions

When comparing:

- Use the same device, filesystem, file size, and workload.
- Separate warm-cache from cold-cache runs.
- Include warm-up and multiple iterations.
- Measure throughput, IOPS, p50/p95/p99 latency, and CPU.
- Specify block size, queue depth, concurrency, and direct flag.
- Keep durability requirements identical; comparing one test that fsyncs every write against another that never syncs is invalid.
- Never drop caches host-wide in production to force cold-cache tests.
- Use datasets larger than RAM or dedicated test environments when measuring real storage.

## 11. C Examples: Buffered Write and Batch Synchronization

### 11.1. Complete Write Helper

~~~c
#include <errno.h>
#include <stddef.h>
#include <unistd.h>

int write_all(int fd, const void *data, size_t length) {
    const unsigned char *p = data;
    size_t remaining = length;

    while (remaining > 0) {
        ssize_t n = write(fd, p, remaining);

        if (n < 0) {
            if (errno == EINTR)
                continue;
            return -1;
        }

        if (n == 0)
            return -1;

        p += (size_t)n;
        remaining -= (size_t)n;
    }

    return 0;
}
~~~

This function handles partial writes and EINTR. It only ensures bytes are handed through the write syscall per API behavior; durability requires a separate sync step.
The example assumes a blocking file descriptor. With nonblocking descriptors, handle EAGAIN/EWOULDBLOCK and wait for writability before continuing.

### 11.2. Write a Batch Then fdatasync

~~~c
#include <fcntl.h>
#include <stddef.h>
#include <stdio.h>
#include <unistd.h>

int append_batch(const char *path,
                 const void *batch,
                 size_t length) {
    int fd = open(path, O_WRONLY | O_CREAT | O_APPEND, 0640);
    if (fd < 0)
        return -1;

    if (write_all(fd, batch, length) != 0) {
        close(fd);
        return -1;
    }

    if (fdatasync(fd) != 0) {
        perror("fdatasync");
        close(fd);
        return -1;
    }

    if (close(fd) != 0) {
        perror("close");
        return -1;
    }

    return 0;
}
~~~

This example illustrates writing a batch via buffered I/O and then synchronizing data. In production programs, decide how to handle errors from write, fdatasync, or close; close errors may report deferred write failures. If the file was newly created and its filename must survive a crash, consider fsyncing the parent directory.

### 11.3. Writing Each Record with O_DSYNC

~~~c
int fd = open("audit.log",
              O_WRONLY | O_CREAT | O_APPEND | O_DSYNC,
              0640);
~~~

Every write requests data-integrity completion per O_DSYNC semantics. This is straightforward for records needing immediate synchronization, though throughput may drop compared to batch writing followed by fdatasync.

## 12. C Examples: O_SYNC and stdio

### 12.1. O_SYNC

~~~c
int fd = open("critical.dat",
              O_WRONLY | O_CREAT | O_TRUNC | O_SYNC,
              0600);

if (fd < 0) {
    perror("open");
    return 1;
}

if (write_all(fd, record, record_length) != 0) {
    perror("write");
    close(fd);
    return 1;
}

if (close(fd) != 0) {
    perror("close");
    return 1;
}
~~~

O_SYNC requests synchronizing every write under file-integrity completion. close still requires error checking; closing a file is not a substitute for O_SYNC or fsync.
If creating a new file and needing its filename/directory entry to survive a crash, synchronize the parent directory via an appropriate procedure; syncing file contents alone does not guarantee the directory entry.

### 12.2. stdio Requires fflush Before fsync

~~~c
FILE *fp = fopen("report.txt", "w");
if (fp == NULL) {
    perror("fopen");
    return 1;
}

if (fprintf(fp, "completed\n") < 0) {
    perror("fprintf");
    fclose(fp);
    return 1;
}

if (fflush(fp) != 0) {
    perror("fflush");
    fclose(fp);
    return 1;
}

if (fsync(fileno(fp)) != 0) {
    perror("fsync");
    fclose(fp);
    return 1;
}

if (fclose(fp) != 0) {
    perror("fclose");
    return 1;
}
~~~

Order matters: fprintf may write into the user-space stdio buffer; fflush flushes data to the file descriptor; fsync requests file synchronization; fclose releases the stream and still needs error checking.

## 13. Common Mistakes and Fixes

| Mistake/misconception | Consequence | Fix |
| --- | --- | --- |
| Thinking write returning means data is durable | Data loss on crash | Use fsync/fdatasync or O_SYNC/O_DSYNC as needed |
| Thinking O_DIRECT equals O_SYNC | Direct writes may still be non-durable | Pair with separate sync mechanisms if required |
| Thinking blocking write is durable | Confuses completion with persistence | Distinguish syscall return from storage sync |
| Passing unaligned buffer to O_DIRECT | EINVAL or fallback/unsupported | Obtain alignment from filesystem and device |
| Passing unaligned length/offset | Direct I/O fails | Align buffer, offset, and length |
| Mixing buffered and direct on same region | Cache inconsistency or poor performance | Synchronize and use a consistent strategy |
| Calling fsync without fflush | Data remains stranded in stdio buffer | Call fflush before fsync |
| Treating close as fsync | Data not guaranteed durable | Call fsync/fdatasync explicitly |
| Ignoring fsync errors | Misses deferred writeback failures | Check errno and recover |
| Calling fsync per record unnecessarily | Throughput drops sharply | Batch per RPO/transaction needs |
| Comparing direct and buffered across cache states | Skewed benchmarks | Control warm/cold cache states |
| Ignoring partial writes | Missing data | Loop until complete or handle error |
| Using sync_file_range instead of fsync | False assumption of durability | Use fsync/fdatasync for durability |
| Thinking filesystem journal protects all file data | Newly written contents can be lost | Understand journaling modes and sync files |

## 14. Workflow for Choosing an I/O Mechanism

1. **Identify access pattern:** sequential, random, repeated reads, or write-once.
2. **Measure working set:** does data fit in the page cache or does the app manage its own cache?
3. **Define goals:** throughput, IOPS, tail latency, memory footprint, or durability.
4. **Start with buffered I/O:** usually the simplest baseline making good use of kernel caching.
5. **Measure copies and cache pressure:** check syscall count, CPU, page cache, dirty pages, and storage I/O.
6. **Consider O_DIRECT:** only with clear justification and verified alignment/filesystem support.
7. **Define commit boundaries:** per write, per transaction, or per batch.
8. **Pick O_SYNC/O_DSYNC or fsync/fdatasync:** based on required metadata preservation and RPO.
9. **Handle all errors:** partial I/O, EINTR, ENOSPC, EIO, fsync, and close.
10. **Test crash recovery:** kill processes or test failure scenarios safely to verify invariants.
11. **Benchmark fairly:** identical cache state, block size, queue depth, and durability semantics.
12. **Document constraints:** filesystem, kernel, device, and cache settings can change outcomes.

## 15. Self-Check Exercises

### Exercise 1: Buffered Write

An application gets a successful write return, then power fails immediately afterward. Why might the newly written data be lost?

**Hint:** A regular write may only place data into the page cache; writeback has not finished and data was not durably synchronized.

### Exercise 2: Buffered or Direct?

A server reads the same configuration file thousands of times. Which mechanism typically utilizes caching better?

**Hint:** Buffered I/O usually benefits because the page cache holds the data and serves repeated reads.

### Exercise 3: O_DIRECT

An application opens a file with O_DIRECT but passes an unaligned buffer. What can happen?

**Hint:** The operation may fail with EINVAL or be unsupported. Alignment depends on filesystem/device and can apply to buffer, offset, and length.

### Exercise 4: Direct Is Not Durable

A write using O_DIRECT returns success. Can we conclude the data definitely survives power loss?

**Hint:** No. O_DIRECT mainly controls page cache usage; separate durability synchronization such as O_DSYNC/O_SYNC or fdatasync/fsync is needed per semantics.

### Exercise 5: O_SYNC and O_DSYNC

An application must guarantee data and the metadata required to read back contents, without syncing every other metadata attribute. Which flag is appropriate to consider?

**Hint:** O_DSYNC requests data-integrity completion; verify against specific filesystem semantics.

### Exercise 6: fflush

A program uses fprintf and then calls fsync(fileno(fp)) without calling fflush. Why might not all data be synced?

**Hint:** Some output may still sit inside stdio's user-space buffer, never pushed down to the file descriptor.

### Exercise 7: fdatasync and File Size

An application appends data extending file size and calls fdatasync. Why must size metadata still be synced?

**Hint:** Metadata needed to retrieve the new data, including file size, must be preserved.

### Exercise 8: Batch Durability

An application syncs every 100 records. If a crash occurs after record 150 before the next sync, what portion can be lost?

**Hint:** The second batch may not be synced yet; policy must specify the acceptable loss window and recovery mechanism.

### Exercise 9: Mixing Direct/Buffered

One process writes a file region with O_DIRECT while another reads the same region via buffered I/O. Why exercise caution?

**Hint:** The page cache and direct path may require flush/invalidate coordination; exact semantics and support depend on the filesystem. Synchronize access and avoid uncontrolled overlapping access.

### Exercise 10: Benchmarking

A buffered read benchmark runs faster than direct read. Can we conclude buffered is always faster?

**Hint:** No. The file may be warm in the page cache; control cache state, dataset size, block size, queue depth, concurrency, and sync requirements.

## 16. Core Terminology

| Term | Meaning |
| --- | --- |
| **Buffered I/O** | File reading/writing through the kernel page cache |
| **Direct I/O** | I/O path limiting/bypassing the page cache for file data per platform support |
| **O_DIRECT** | Linux flag requesting direct I/O |
| **Synchronous I/O** | Operation completes per sync condition before returning result |
| **Asynchronous I/O** | Application receives completion after submitting request and continues other work |
| **Durability** | Committed data survives failures under storage stack guarantees |
| **Page cache** | Kernel-managed cache of file contents in RAM |
| **Dirty page** | Modified page not yet fully written back to storage |
| **Writeback** | Process of writing dirty pages out to devices |
| **O_SYNC** | Flag requesting synchronized I/O file integrity completion |
| **O_DSYNC** | Flag requesting synchronized I/O data integrity completion |
| **fsync** | Requests syncing file data and metadata per filesystem semantics |
| **fdatasync** | Requests syncing file data and metadata needed to retrieve data |
| **fflush** | Pushes data from C stdio buffers down to the file descriptor |
| **Partial write** | A write call writing only part of requested bytes |
| **Alignment** | Alignment constraints on buffer address, offset, or length |
| **DMA** | Mechanism where devices move data between device and RAM |
| **FUA** | Force Unit Access, command/attribute requesting write-through to media per protocol |
| **RPO** | Maximum acceptable data loss after a failure |
| **Warm cache** | Data is already present in the page cache |
| **Cold cache** | Data is not cached and must be read from storage |
| **I/O completion** | Event indicating an I/O operation finished per API |
| **Commit boundary** | Point at which an application confirms a group of data/transaction committed |

Buffered I/O leverages the page cache to cut repeated I/O and aggregate operations; direct I/O limits page caching when applications want to manage buffers or caches themselves; synchronous durability determines when data must be synced before the application acknowledges completion. **O_DIRECT does not replace O_SYNC/O_DSYNC or fsync/fdatasync, and a blocking write does not automatically mean durable.** Choose mechanisms based on access pattern, memory budget, and acceptable data loss; then verify alignment, error handling, and benchmarks under matching cache states and durability requirements.
