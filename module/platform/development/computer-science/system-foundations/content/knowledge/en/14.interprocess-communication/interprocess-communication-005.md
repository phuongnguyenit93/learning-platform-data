# Shared Memory, Common Mappings, and Synchronization Responsibilities

## 1. What Is Shared Memory?

Processes often need to exchange data to coordinate work. Pipes, sockets, and message queues transfer data via send and receive operations. Another option is **shared memory**: multiple processes map a common memory region into their own address spaces, allowing them to read and write the same data region.

Shared memory can reduce data copying and fits large payloads or frequent exchanges. However, it places additional responsibility on the application: processes must agree on data layout, access permissions, synchronization methods, how new data is detected, and how to recover if one process terminates mid-operation.

Core concepts:

- **Shared memory region:** a storage region that multiple processes can map and access.
- **Memory mapping:** connecting a region of a storage object or memory object to a virtual address range of a process.
- **Process-shared synchronization:** coordination mechanisms to prevent reading incomplete data, overwriting one another, or observing inconsistent state.
- **Shared data structure:** a data organization where all participating processes interpret the exact same format.

Shared memory does not automatically provide message boundaries like a message queue. If a producer writes multiple records into a memory region, the application must define positions, lengths, states, and how the consumer knows which record is ready.

## 2. Common Mappings and Address Spaces

### 2.1. Multiple Processes Viewing the Same Storage Region

Each process has its own virtual address space. The exact same physical storage region can be mapped at different virtual addresses in each process.

Example:

    Process A                         Process B
    Virtual address                   Virtual address
    0x7000_0000                       0x5000_0000
          |                                 |
          v                                 v
       Page table                        Page table
          |                                 |
          +---------------+-----------------+
                          |
                          v
                 Shared physical pages
                 [ header | data | state ]

Process A may see the shared region starting at `0x7000_0000`, while Process B sees that same region at `0x5000_0000`. The two addresses differ yet map to the same physical pages.

This explains why you cannot naively send an ordinary pointer from process A to B. A pointer holds a virtual address meaningful within A's address space; in B, the same numeric value may point elsewhere or to an invalid address.

### 2.2. `MAP_SHARED` and `MAP_PRIVATE`

On POSIX systems, `mmap()` maps a file or memory object into a process's address space. Two important flags:

- **`MAP_SHARED`:** modifications to the mapped region are shared with other mappings of the same object per platform semantics; for file mappings, changes may be written back to the file.
- **`MAP_PRIVATE`:** creates a private mapping using copy-on-write. When the process writes to a page, it receives its own private copy; that change is not shared as a common update to other mappings and is not written back to the file under `MAP_SHARED` semantics.

Therefore, if the goal is for multiple processes to read/write the same region together, an appropriate sharing mechanism such as `MAP_SHARED` must be used. Mistakenly choosing `MAP_PRIVATE` can leave each process seeing its own private copy after writing.

### 2.3. File Mappings and Anonymous Shared Memory Regions

Memory mapping can be backed by an ordinary file or a dedicated shared object:

- **Memory-mapped file:** file contents are mapped into the address space; multiple processes can map the same file with `MAP_SHARED`.
- **POSIX shared memory:** create or open an object with `shm_open()`, set its size with `ftruncate()`, and map it with `mmap()`.
- **System V shared memory:** create or locate a segment with `shmget()`, attach it to a process with `shmat()`, and detach with `shmdt()`.
- **Shared anonymous mapping:** some operating systems support `MAP_SHARED | MAP_ANONYMOUS` regions, often useful between related processes such as across `fork()`; availability details depend on the platform.

These mechanisms differ in naming, access permissions, and lifecycles, but all rely on the idea of multiple address spaces mapping to a common storage region.

## 3. POSIX Shared Memory

### 3.1. Basic Lifecycle

POSIX shared memory typically uses these operations:

1. `shm_open()` creates or opens an object by name.
2. `ftruncate()` sets the size of the object.
3. `mmap()` maps the object into the address space.
4. Processes read/write the mapped region according to an agreed protocol.
5. `munmap()` removes the mapping in the process.
6. `close()` closes the file descriptor.
7. `shm_unlink()` removes the object name so no new processes can open it by that name.

A newly created object starts with size 0; its size must be set before accessing the data region. When extending size with `ftruncate()`, the newly extended portion is zero-filled under POSIX rules, though that does not replace initializing synchronization primitives such as mutexes or condition variables.

### 3.2. Example: Creating and Mapping a Memory Region

The following example illustrates a process initializing a memory region. It only shows object creation and mapping; a real program must have a protocol so other processes do not use the structure before initialization completes.

~~~c
#include <sys/mman.h>
#include <sys/stat.h>
#include <fcntl.h>
#include <unistd.h>
#include <stdint.h>
#include <pthread.h>
#include <stdio.h>
#include <stdlib.h>

struct shared_data {
    uint32_t version;
    uint32_t ready;
    uint64_t item_count;
    uint32_t shutdown;
    pthread_mutex_t mutex;
    pthread_cond_t not_empty;
    pthread_cond_t not_full;
    char payload[4096];
};

int main(void) {
    const size_t region_size = sizeof(struct shared_data);

    int fd = shm_open("/demo_region",
                      O_CREAT | O_EXCL | O_RDWR,
                      0600);
    if (fd == -1) {
        perror("shm_open");
        return 1;
    }

    if (ftruncate(fd, (off_t)region_size) == -1) {
        perror("ftruncate");
        close(fd);
        shm_unlink("/demo_region");
        return 1;
    }

    struct shared_data *shared = mmap(
        NULL,
        region_size,
        PROT_READ | PROT_WRITE,
        MAP_SHARED,
        fd,
        0
    );

    if (shared == MAP_FAILED) {
        perror("mmap");
        close(fd);
        shm_unlink("/demo_region");
        return 1;
    }

    shared->version = 1;
    shared->item_count = 0;
    /* Initialize process-shared mutex/semaphores here. */
    /* Publish ready only after all structures are ready. */

    munmap(shared, region_size);
    close(fd);
    /* shm_unlink() is called when the owner decides to end the lifecycle. */
    return 0;
}
~~~

`O_EXCL` lets the process know it is the creator of the new object rather than accidentally reinitializing a region already in use by another process. If `shm_open()` fails because the object already exists, the program must follow an open-existing branch and inspect the existing object rather than blindly calling `ftruncate()` or overwriting an active structure.

In the example, `ready` is purely an illustrative data field. An ordinary variable should not be used to synchronize across processes without a process-shared primitive or appropriate memory-ordering guarantees. The initialization-state publication mechanism must be designed explicitly.

### 3.3. Joining Processes Opening the Memory Region

A joining process typically:

1. Calls `shm_open()` with the agreed name and appropriate permissions.
2. Uses `fstat()` to inspect the object size.
3. Verifies the size is large enough for the structure version it supports.
4. Calls `mmap()` with `MAP_SHARED`.
5. Waits for the initialization protocol to confirm the data region is ready.
6. Accesses data through the agreed synchronization primitives.

A joining process must not assume the memory region is ready merely because `shm_open()` succeeded. The object may have been created while the initializing process is still setting up mutexes, semaphores, or metadata.

## 4. System V Shared Memory and Other Platforms

### 4.1. System V

System V IPC provides shared memory via these APIs:

- `shmget()`: creates or retrieves a segment by key.
- `shmat()`: attaches the segment into the process's address space.
- `shmdt()`: detaches the segment from the process.
- `shmctl()`: queries, modifies, or marks a segment for deletion.

A System V segment can be attached by multiple processes. Virtual addresses may differ across processes; therefore, data structures should still use relative offsets or handles rather than absolute pointers.

`IPC_RMID` marks the segment for removal according to System V rules; actual deallocation depends on the state of processes still attached to the segment. Lifecycle management must be coordinated so a region is not deleted or reused while consumers are still accessing it.

### 4.2. Windows File Mapping

On Windows, common APIs include `CreateFileMapping()` to create/open a mapping object and `MapViewOfFile()` to map a view into a process. Processes can open the same named mapping object given appropriate permissions and name.

Although the APIs differ from POSIX, the design concerns remain similar: determining size, structure versioning, access permissions, synchronization methods, mapping lifecycles, and avoiding invalid pointers across processes.

## 5. Why Does Shared Memory Always Require Synchronization?

### 5.1. Sharing Data Does Not Create Execution Ordering

Suppose a producer writes a payload and then sets a flag `ready = 1`. The consumer reads the flag, sees 1, and then reads the payload. Without proper synchronization, the consumer may observe state out of the order the application expects, or multiple producers may overwrite the same data region.

A shared memory region only makes data accessible from multiple processes. It does not automatically guarantee:

- Two writes do not interleave.
- The consumer reads only after the producer finishes writing.
- A multi-field structure is updated as an atomic unit.
- A reader never observes a half-written state.
- When one process crashes, data is recovered to a consistent state.

### 5.2. Race Conditions

A **race condition** occurs when the outcome depends on the interleaving order of concurrent operations. For example, two processes both increment `item_count` via a read, add 1, write-back sequence. If both read 10 before either writes, both may write 11; one increment is lost.

This is a lost update. A process-shared mutex can protect the read–modify–write sequence so only one process executes it at a time.

### 5.3. Critical Sections

A **critical section** is a code segment accessing shared state that must be protected. Design rules:

- Hold the lock only around the read/write of state that needs protection.
- Do not hold locks while waiting on network, disk, or operations of unbounded duration.
- Clearly define which fields a lock protects.
- Use the same locking protocol across all participating processes.
- Handle errors and exit paths so the lock is always released.
- Do not use a process-private mutex to protect data shared across multiple processes.

The lock must have process-shared scope; if a default primitive shared only among threads in a single process is used, other processes may not be synchronized as intended.

## 6. Interprocess Synchronization Primitives

### 6.1. POSIX Process-Shared Mutex

POSIX mutexes by default are typically used between threads in the same process. To place a mutex in shared memory and use it across multiple processes, the `PTHREAD_PROCESS_SHARED` attribute must be initialized before initializing the mutex.

Initialization example:

~~~c
pthread_mutexattr_t attr;
pthread_mutexattr_init(&attr);

pthread_mutexattr_setpshared(
    &attr,
    PTHREAD_PROCESS_SHARED
);

pthread_mutex_init(&shared->mutex, &attr);
pthread_mutexattr_destroy(&attr);
~~~

The `shared` structure must reside in the commonly mapped memory region, and every process must see the exact same mutex object. Pthread functions return error codes directly; real programs must check every return code and handle initialization failures.

Condition variables in the same structure must also be initialized with the process-shared attribute:

~~~c
pthread_condattr_t cond_attr;
pthread_condattr_init(&cond_attr);
pthread_condattr_setpshared(
    &cond_attr,
    PTHREAD_PROCESS_SHARED
);

pthread_cond_init(&shared->not_empty, &cond_attr);
pthread_cond_init(&shared->not_full, &cond_attr);
pthread_condattr_destroy(&cond_attr);
~~~

Calls in the example must have their error codes checked in real programs. Only publish the ready state after mutexes, condition variables, and metadata have been successfully initialized.

Never call `pthread_mutex_init()` multiple times on a mutex already in use. One process must be responsible for initialization, paired with a protocol to publish readiness.

### 6.2. Process-Shared Condition Variables

Condition variables allow a process to wait on a logical condition instead of polling continuously. To be used across processes, the condition variable also needs the `PTHREAD_PROCESS_SHARED` attribute.

Usage pattern:

~~~c
pthread_mutex_lock(&shared->mutex);

while (shared->item_count == 0 && !shared->shutdown) {
    pthread_cond_wait(&shared->not_empty, &shared->mutex);
}

/* Check the condition and process data while holding the mutex. */

pthread_mutex_unlock(&shared->mutex);
~~~

`pthread_cond_wait()` releases the mutex upon entering the wait state and reacquires the mutex before returning. The condition must be checked in a `while` loop, not an `if`, because spurious wakeups can occur or another process may have changed the state before the waiter runs again.

A condition variable only notifies that the state may have changed; it does not store an event count. The actual condition must be stored in shared state and checked under the same mutex.

### 6.3. Shared Semaphores

A semaphore represents a synchronization counter. A POSIX unnamed semaphore can be placed in shared memory; the `pshared` argument to `sem_init()` must be non-zero for the semaphore to be shared across processes:

~~~c
sem_t slots;
sem_init(&slots, 1, 8);   /* initially 8 free slots */

sem_t items;
sem_init(&items, 1, 0);   /* initially no items */
~~~

In a producer–consumer example, the `slots` semaphore counts remaining free slots and `items` counts ready elements. A semaphore does not automatically protect multi-field structures from interleaved updates; a mutex may still be needed for the data region or queue indices.

Named semaphores via `sem_open()` can also be used between independent processes. Their lifecycle must be managed with `sem_close()` and `sem_unlink()` per POSIX rules.

### 6.4. Robust Mutexes and Process Death While Holding a Lock

If a process crashes while holding a mutex, other processes may block or receive an owner-dead status depending on the mutex type. Some platforms support robust process-shared mutexes. When `pthread_mutex_lock()` returns `EOWNERDEAD`, the process acquires the lock but must recover the data state before calling `pthread_mutex_consistent()`.

A robust mutex helps detect that the previous owner died; it does not automatically repair the payload. The application still needs a journal, version, transaction status, or validation rules to determine which updates completed and which were left partial.

### 6.5. Atomics and Memory Ordering

Atomic operations keep operations on single variables indivisible and can provide memory-ordering relationships. However, one should not assume every C/C++ implementation supports arbitrary atomic objects in shared memory across processes. Check platform documentation, require lock-free operations where appropriate, and use primitives with explicit process-shared guarantees.

CPU cache coherence helps cores observe consistent data per hardware protocols, but does not replace mutexes, semaphores, or memory ordering. Cache coherence does not automatically turn a multi-step sequence of operations into an atomic transaction.

## 7. Designing Data Structures in Shared Memory

### 7.1. Using Offsets Instead of Pointers

Because each process may map the memory region at a different address, absolute pointers are not safe interprocess references. Instead, store offsets relative to the start of the memory region:

~~~c
struct shared_header {
    uint64_t data_offset;
    uint64_t data_length;
};

/* Each process computes a local address from its own mapping base. */
char *data = (char *)mapping_base + header->data_offset;
~~~

This allows the same structure to work when mapping bases differ, provided offsets stay within bounds and maintain valid alignment.

Before adding an offset, validate that the offset and length do not exceed the mapping size to avoid integer overflow or out-of-bounds access. Never trust offsets written by an untrusted process.

### 7.2. Layout and Alignment

Processes must agree on structure layout: field sizes, alignment, padding, byte order, and version. If two programs are compiled with different ABIs or struct definitions, the exact same byte region can be interpreted differently.

A shared header should include fields such as:

- A magic value to identify the correct region type.
- Structure version.
- Total region size.
- Offset and length of each sub-region.
- Initialization state and shutdown state.
- Clearly specified queue counters or indices.

Do not store compiler-dependent layouts directly if processes may use different compiler versions or ABIs without a compatibility contract.

### 7.3. Size and Bounds Checking

Every process should verify:

- The mapping is large enough before accessing fields.
- Offsets do not exceed the region.
- `offset + length` does not overflow and does not exceed total size.
- Item counts do not exceed capacity.
- Strings are bounded and properly terminated.
- Version and magic value match.

Data in shared memory can be corrupted by program bugs or faulty writes from another process. Treat it as potentially untrusted input.

## 8. Producer–Consumer Example with a Ring Buffer

### 8.1. Ring Buffer Concept

A **ring buffer** uses a fixed array and two indices:

- `head`: the position from which the consumer will read next.
- `tail`: the position at which the producer will write next.
- `capacity`: number of slots in the array.

When an index reaches the end of the array, it wraps back to the start. How empty and full states are distinguished must be clearly defined. One simple convention reserves one empty slot: the queue is empty when `head == tail`, and full when the next position after `tail` equals `head`.

Diagram:

    capacity = 8
    +----+----+----+----+----+----+----+----+
    |    | B  | C  | D  |    |    |    |    |
    +----+----+----+----+----+----+----+----+
           ^              ^
          head            tail

The consumer takes B and then C in order. The producer continues writing at `tail`. When an index reaches the end of the array, it wraps around to the first slot.

### 8.2. Protecting a Ring Buffer with a Mutex and Condition Variables

With one producer and one consumer, or multiple producers/consumers, a process-shared mutex can protect indices and payloads. Two condition variables signal when the queue is non-empty and when free space is available.

Consumer pseudocode:

~~~c
lock(shared->mutex);

while (queue_empty(shared) && !shared->shutdown) {
    wait(shared->not_empty, shared->mutex);
}

if (queue_empty(shared) && shared->shutdown) {
    unlock(shared->mutex);
    return; /* orderly shutdown */
}

item = pop(shared);
signal(shared->not_full);
unlock(shared->mutex);

process(item);
~~~

Producer pseudocode:

~~~c
lock(shared->mutex);

while (queue_full(shared) && !shared->shutdown) {
    wait(shared->not_full, shared->mutex);
}

if (shared->shutdown) {
    unlock(shared->mutex);
    return;
}

push(shared, item);
signal(shared->not_empty);
unlock(shared->mutex);
~~~

This is pseudocode; `queue_empty`, `queue_full`, `push`, `pop`, `lock`, `wait`, and `signal` must be implemented using real structures and APIs. Holding the lock only while updating the queue prevents the consumer from holding the lock throughout business processing.

### 8.3. SPSC and MPMC

- **SPSC (single producer, single consumer):** one producer and one consumer. A lock-free algorithm with atomic indices can be used if the platform and memory ordering are well-defined.
- **MPSC (multiple producers, single consumer):** multiple producers writing concurrently, one consumer reading; requires synchronizing slot allocation and data publication.
- **SPMC (single producer, multiple consumers):** one producer, multiple consumers; requires synchronizing slot acquisition so two consumers do not claim the same item.
- **MPMC (multiple producers, multiple consumers):** multiple writers and readers; more complex structures, typically requiring mutexes or a proven concurrent queue algorithm.

Do not call a ring buffer lock-free merely because it uses two indices. If index updates or slot publication have races, data can still be overwritten or read partially.

## 9. Memory-Mapped Files and Data Durability

### 9.1. Visibility vs. Durability

When multiple processes map the same file with `MAP_SHARED`, modifications can become visible across other mappings according to operating system semantics. However, **seeing changes in memory** does not mean data has been durably written to the storage device.

With memory-mapped files, `msync()` can request synchronizing mapped pages with the backing file. Depending on durability requirements and platform, the application may also need `fsync()` or equivalent APIs to flush data/metadata. Exact power-loss guarantees depend on the filesystem, hardware, caches, and OS implementation.

POSIX shared memory is not necessarily a persistent data file in the application sense. If durable storage is required, the backing store and flush procedure must be explicitly defined.

### 9.2. `MAP_PRIVATE` and Copy-on-Write

With `MAP_PRIVATE`, pages may initially be shared physically while read-only. When a process writes, the operating system creates a private copy for that process (copy-on-write). Modifications do not become shared updates for other processes.

This mechanism is useful when a process needs a private working copy of a file or mapped region, but is unsuitable for building a bidirectional synchronized data region.

### 9.3. Flushing Does Not Replace Transactions

Even when data has been flushed, an application can still encounter a partially updated state if a crash occurs between multiple writes. For example, a producer updates a payload and then updates the `tail` index; if the system halts between the two steps, the consumer may see metadata and data out of sync.

If crash recovery is needed, design transaction states, sequence numbers, checksums, journals, or copy-on-write mechanisms accordingly. CPU synchronization and storage durability are two separate concerns.

## 10. Performance and Hardware Considerations

### 10.1. Reducing Data Copying

Message queues or sockets typically require copying data between application buffers and kernel buffers, depending on the API and path. Shared memory allows the producer to write directly into a region also mapped by the consumer, eliminating some large copies.

Even so, shared memory does not guarantee absolute zero-copy. The system may still need copies for format conversion, buffer ownership isolation, cache handling, or device communication.

### 10.2. Cache Coherence and False Sharing

CPU cores have private caches or layered caches. When multiple processes/CPUs write to different variables that reside on the same cache line, the coherence protocol can cause that cache line to bounce ownership repeatedly. This is **false sharing**: logically independent data placed physically close together causes cores to contend over a cache line.

Mitigations:

- Separate frequently written counters onto different cache lines when appropriate.
- Group data updated together by the same process.
- Reduce write frequency to shared metadata.
- Use batching to update in groups.
- Measure with a profiler before padding, since padding also increases memory footprint.

### 10.3. NUMA and Memory Placement

On NUMA systems, memory access latency depends on the locations of the CPU node and RAM node. A shared memory region initialized or first-touched by a CPU may be physically allocated near that node under the system's first-touch policy. Processes on other nodes accessing it frequently may incur remote-access latency.

Consider CPU affinity, memory policies, worker placement, and page initialization if the workload is latency-sensitive. This is an advanced optimization; measure first to confirm whether NUMA access is actually a bottleneck.

## 11. Lifecycle, Crashes, and Cleanup

### 11.1. Who Creates and Who Deletes?

A common convention assigns one process to create and initialize shared memory; other processes only attach. The owner must also define who is permitted to unlink or mark for deletion.

Under POSIX:

- `munmap()` removes the view in the current process.
- `close()` closes the descriptor; existing mappings can continue to be used.
- `shm_unlink()` removes the object's name; open mappings/descriptors can persist until released per system rules.

Do not call `shm_unlink()` immediately when one process exits if other processes still need to open the object by name. When to unlink is a lifecycle decision, not an arbitrary cleanup step.

Under System V, `shmdt()` detaches a process's mapping; `shmctl(..., IPC_RMID, ...)` marks the segment for deletion per System V rules.

### 11.2. Process Death Mid-Update

If a process writes half a structure and crashes, the memory region may hold an incomplete state. Robust mutexes can help detect a dead owner, but the application must determine which data is valid.

Recovery techniques:

- Write an `IN_PROGRESS` status before updating and `COMMITTED` after finishing.
- Use a sequence counter so readers detect data changing mid-read.
- Use double buffering: write to the inactive buffer and flip the active index once complete.
- Write a journal or checksum to verify integrity.
- Have a supervisor process detect dead workers and reinitialize the data region per policy.

These techniques must be tailored to acceptable data-loss tolerances. They do not replace backups or durable storage when data must survive a reboot.

### 11.3. Orderly Initialization and Shutdown

A lifecycle protocol should define:

1. Who is allowed to create the memory region and mutexes/semaphores.
2. How joining processes know the structure is ready.
3. How new processes attach while the system is running.
4. How workers are asked to stop and how waiting processes are woken up.
5. How unresponsive or unexpectedly terminated processes are handled.
6. When unlinking, detaching, and resource release occur.

Avoid deleting the memory region or destroying mutexes while other processes are still waiting on or using them.

## 12. Security and Trust Boundaries

Shared memory allows multiple processes to access the same data region. If an untrusted process has write access, it can corrupt headers, offsets, queue indices, or payloads, causing other processes to read invalid data.

Measures to consider:

- Set minimal required POSIX shared memory permissions, such as mode `0600` when only the same user needs access.
- Verify the identity and permissions of participating processes using OS mechanisms.
- Validate magic values, version, size, offsets, and all fields before use.
- Do not store tokens, passwords, or sensitive data without a clear need.
- Never trust pointers, lengths, or states written by another process.
- Limit mapping sizes and the number of participating processes.
- Clean up orphaned objects under a controlled policy.

Shared memory names can be easy to guess; a name is not an authentication mechanism. Access permissions and process checks determine who can open and use the region.

## 13. Comparing Shared Memory with Other IPC Mechanisms

| Mechanism | Data Model | Strengths | Cost / Limitations |
|---|---|---|---|
| Shared memory | Multiple processes read/write the same memory region | Efficient for large data and frequent updates | Application handles synchronization, layout, and lifecycle |
| Message queue | Bounded messages | Producer/consumer decoupled in time, easy to model tasks | Copy/queue overhead, message size and capacity limits |
| Pipe/FIFO | Byte stream | Simple, fits unidirectional streams | Requires framing, finite buffer |
| Unix domain socket | Stream or datagram depending on type | Flexible interprocess communication, can pass descriptors | Kernel communication overhead |
| TCP socket | Byte stream over a network | Cross-machine communication, reliable transport per TCP | Network latency, framing, partial failures |
| Signal | Small event notification | Simple signaling | Unsuitable for transferring large payloads |

Shared memory generally fits when payloads are large or exchange frequency is high, processes are on the same machine, and a synchronization protocol can be agreed upon. Message queues fit better when job boundaries and decoupling producers from consumers are needed. Sockets fit when communicating across machine boundaries or when a transport protocol independent of memory layout is required.

## 14. Synthesis Example: Image Processing Pipeline

Suppose one process captures images from a device and a pool of workers processes images:

1. The capture process creates shared memory large enough to hold several frames.
2. Each slot has a header with sequence number, size, timestamp, and status.
3. Capture writes a frame into a free slot.
4. After writing, capture updates the status and wakes a worker via a process-shared semaphore or condition variable.
5. A worker claims the ready slot, validates sequence and size, and processes the image.
6. The worker marks the slot consumed and signals an empty slot for capture to reuse.
7. At shutdown, capture stops issuing frames, sets a termination status, and wakes all waiting workers.

If a message queue were used to send entire frames, large payloads might be copied multiple times. With shared memory, the queue or semaphore only passes slot indices/metadata; the payload stays in the shared region. However, if workers process too slowly, slots fill up and capture needs backpressure, policy-based frame dropping, or increased capacity within RAM limits.

This example shows that shared memory is commonly paired with a notification mechanism. Memory holds the payload; semaphores, condition variables, or events signal when data is ready. The two parts serve distinct roles and require a consistent protocol.

## 15. Common Misconceptions

**"Mapping the same shared memory means identical pointer addresses."** No. Each process has its own virtual address space; the same physical pages can appear at different virtual addresses. Use offsets or handles instead of absolute pointers.

**"`MAP_PRIVATE` also shares updates."** No. `MAP_PRIVATE` uses copy-on-write; post-write modifications are private to the process.

**"Shared memory synchronizes itself."** No. It only shares access to a data region. Race conditions, lost updates, and reading partial states still occur without synchronization primitives.

**"A default mutex works across processes."** Do not assume so. POSIX mutexes require the `PTHREAD_PROCESS_SHARED` attribute when placed in memory shared across processes.

**"Data visible in another process means it is saved to disk."** No. Visibility across mappings and durability on backing storage are two distinct concepts.

**"Sending a pointer through shared memory lets the other process use it immediately."** No. Virtual pointers only have meaning within one process; use relative offsets and bounds checks.

**"A robust mutex automatically repairs data when the owner dies."** No. It helps detect owner death; the application must still recover payload state.

**"Shared memory is always faster than every other IPC."** It can reduce copying, but synchronization, cache coherence, NUMA, false sharing, and contention can become major costs. Measure on your workload.

## 16. Connections to Computer System Foundations

Shared memory and common mappings connect topics across operating systems, memory, and concurrency:

- **Virtual address spaces:** each process has its own page table; multiple mappings can point to the same physical pages.
- **Memory and caches:** cache coherence, memory ordering, false sharing, and NUMA affect correctness and performance.
- **Processes and threads:** shared memory lets independent processes exchange data; thread-shared and process-shared synchronization have different scopes.
- **Operating system:** `shm_open`, `mmap`, `shmget`, `shmat`, mutexes, and semaphores are interfaces managing IPC.
- **Devices and I/O:** shared memory regions can act as buffers for image, audio, or device data; buffer ownership must be synchronized.
- **Distributed systems:** shared memory only shares within a machine or shared-mapping fabric; across machines, message passing or network protocols are generally required.
- **Security and reliability:** access permissions, structure validation, crash recovery, and lifecycle management determine whether a shared region is safe.

When choosing shared memory, specify who creates the region, which processes have read/write access, how addresses are represented, which primitives protect state, how consumers detect new data, and what happens if a process dies mid-update. Answering these questions enables leveraging the performance of shared mappings while keeping data consistent and resources under control.
