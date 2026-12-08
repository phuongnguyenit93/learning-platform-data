# Shared Memory and Message Passing in Parallel Computing

A parallel program divides work into multiple parts to execute concurrently across multiple CPU cores, processors, or computers. Those parts must coordinate: they may read shared data, update common results, or send data to one another. How communication between parts is organized directly affects correctness, scalability, and performance.

The two foundational communication models are **shared memory** and **message passing**. In the shared-memory model, multiple threads or processes access a common address space and coordinate using locks, atomic variables, or synchronization barriers. In the message-passing model, each process has its own private memory space and exchanges data via explicit send and receive operations.

The two models can be used separately or combined. A multicore machine often runs threads sharing memory; a cluster often runs processes exchanging messages over a network. High-performance applications may also run multiple MPI processes across nodes, with each process spawning OpenMP threads inside its node.

## 1. Why Do Parallel Programs Need Communication?

Suppose we need to sum a large array. We can split the array into segments, have each worker sum one segment, and then add the partial sums together. Reading and summing elements can happen independently, yet the final result must be combined.

A parallel program typically involves three types of activities:

- **Work partitioning:** deciding which worker handles which data or task.
- **Communication:** transferring data or notifications between workers.
- **Synchronization:** ensuring workers coordinate in the right order and do not corrupt shared state.

Array sum example:

```text
Array:      [a0 a1 a2 a3 | a4 a5 a6 a7]
Worker 0:    sum segment 0       -> s0
Worker 1:                 sum segment 1 -> s1
Combine:    total = s0 + s1
```

If both workers write directly to the same `total` variable without synchronization, updates can be lost. If each worker keeps a local sum and combines at the end, most communication reduces to a single reduction step.

## 2. The Shared-Memory Model

In the shared-memory model, multiple execution threads see the same address space. One thread can write data to shared memory and another thread can read it through the same address.

Within a multithreaded process, threads typically share:

- Program code and global data regions.
- The heap and dynamically allocated objects.
- File descriptors and certain process states according to OS rules.

Each thread usually has its own stack, registers, and scheduling state. Memory being shared does not mean every access is safe; threads must still coordinate when accessing mutable data.

```mermaid
flowchart TD
    P[Multithreaded process] --> T1[Thread 0]
    P --> T2[Thread 1]
    P --> T3[Thread 2]
    T1 --> S[Shared address space]
    T2 --> S
    T3 --> S
    S --> G[Global data]
    S --> H[Heap / shared objects]
    T1 --> A[Private stack]
    T2 --> B[Private stack]
    T3 --> C[Private stack]
```

This model is convenient because workers can pass pointers to data within the same address space without serializing data into messages for every exchange. On the other hand, sharing pointers and state can introduce race conditions, deadlocks, and cache contention.

### Shared Memory Across Processes

Shared memory is not restricted to a single multithreaded process. On the same machine, two independent processes can map the same physical memory region into their respective address spaces using IPC mechanisms such as POSIX shared memory (`shm_open()` and `mmap()`) or System V shared memory.

The two processes may see that memory region at different virtual addresses. Consequently, if the region holds data structures with pointers, absolute pointers may not work across processes; IPC designs typically use relative offsets or address-independent formats.

Processes still require inter-process synchronization primitives, such as process-shared mutexes/semaphores or appropriately supported atomic operations. Mapping the same memory alone does not enforce execution order or guarantee data safety.

## 3. The Message-Passing Model

In the message-passing model, each process has its own private address space. A process does not directly read variables inside another process; instead, it sends a message to the destination process. The receiving process accepts the message and processes the received data.

A message typically includes:

- **Payload:** the data to transmit.
- **Source and destination:** sender and receiver identities.
- **Tag or message type:** helps the receiver distinguish the data's purpose in some APIs.
- **Communicator or channel:** the communication scope and group of processes allowed to exchange messages.

```mermaid
flowchart LR
    subgraph A[Process 0 - private address space]
        D0[Local data]
        S0[Send message]
    end
    subgraph B[Process 1 - private address space]
        R1[Receive message]
        D1[Local data]
    end
    D0 --> S0
    S0 -->|Message via runtime / transport| R1
    R1 --> D1
```

Messages may travel over a shared-memory transport when processes reside on the same machine, or over a network when they reside on different machines. The programming model remains explicit send/receive, even if the underlying transport optimizes by avoiding copies in some cases.

Message passing establishes clearer data ownership boundaries: the sender keeps its data, and the receiver creates or updates its own after receiving. However, programmers must specify what messages are sent, when, where they are received, and how to handle slow or failing peers.

## 4. Comparing the Two Models

| Aspect | Shared Memory | Message Passing |
| --- | --- | --- |
| Communication method | Reading/writing shared memory | Sending and receiving messages |
| Address space | Workers see a shared or jointly mapped address space | Each process maintains a private address space |
| Synchronization | Mutex, spinlock, atomic, condition variable, barrier | Send/receive, collectives, barriers, and application protocols |
| Data sharing | Easy to share pointers and data structures on one machine | Often requires packing/serializing data into messages |
| Common bugs | Race conditions, deadlocks, false sharing | Communication deadlocks, send/receive mismatches, wrong ordering or payload |
| Scaling across machines | Requires special distributed shared memory; not a natural physical shared address space | Naturally fits clusters and networks |
| Cost | Can be low when data is near the CPU, though cache coherence and contention cost apply | Incurs latency, bandwidth, packing, and message synchronization costs |
| Typical tools | Pthreads, C++ threads, OpenMP, POSIX shared memory | MPI, sockets, actor/message queues |

Neither model is universally faster. Shared memory is convenient when workers access shared data structures on a single machine, though it can be constrained by lock contention and memory bandwidth. Message passing scales across nodes, though network transfers typically cost more than local RAM accesses.

## 5. Race Conditions in Shared Memory

A **race condition** occurs when results depend on the timing or interleaving of concurrent operations. A critical case is a data race: two threads access the same memory location, at least one access is a write, and there is no proper synchronization.

Example:

```c
int counter = 0;

void *worker(void *arg)
{
    for (int i = 0; i < 100000; ++i) {
        counter++;
    }
    return NULL;
}
```

If multiple threads run `worker()` concurrently, `counter++` is not necessarily atomic. It typically involves reading the value, adding 1, and writing back. Two threads can both read 10, both compute 11, and both write 11—losing one increment.

In C and C++, a data race on a non-atomic variable is undefined behavior, not merely a lost increment. Compilers may optimize under the assumption that no data race exists.

### Protecting Critical Sections with a Mutex

A mutex ensures only one thread enters the critical section protected by that mutex at a time:

```c
#include <pthread.h>

static long counter = 0;
static pthread_mutex_t lock = PTHREAD_MUTEX_INITIALIZER;

void *worker(void *arg)
{
    for (int i = 0; i < 100000; ++i) {
        pthread_mutex_lock(&lock);
        counter++;
        pthread_mutex_unlock(&lock);
    }
    return NULL;
}
```

The mutex fixes the race condition in this example, but locking and unlocking on every increment creates contention and kills parallelism. A better approach for summation is computing per-thread local results and locking only once to combine, or using a reduction.

### Using Atomic Operations

If you only need to update an independent counter, an atomic operation may be appropriate:

```c
#include <stdatomic.h>

static atomic_long counter = 0;

void increment_many(void)
{
    for (int i = 0; i < 100000; ++i) {
        atomic_fetch_add(&counter, 1);
    }
}
```

Atomics guarantee the operation on the atomic object according to the chosen memory order. They do not automatically protect a multi-field data structure or a complex sequence of operations. When multi-variable invariants are required, a mutex or proper synchronization protocol is usually needed.

## 6. Synchronization and Memory Ordering

When one thread writes data and notifies another, the program must ensure the receiving thread sees the written data before processing it. Compilers and CPUs can reorder operations within memory-model rules; core caches can also hold local copies of data.

Synchronization primitives such as mutexes, semaphores, condition variables, barriers, and atomic memory orders establish the necessary ordering relationships.

- **Mutex:** protects a critical section and typically provides release/acquire semantics on unlock/lock respectively.
- **Condition variable:** lets a thread sleep until a shared condition may be true; always check the predicate in a loop upon wakeup.
- **Semaphore:** manages a count of access permits or signaling counts.
- **Barrier:** forces workers in a group to wait until all members reach the synchronization point.
- **Atomic:** supports operations that cannot be observed in an intermediate state; memory order determines ordering guarantees.

Do not use `volatile` in C/C++ as a substitute for mutexes or atomics for inter-thread synchronization. `volatile` primarily affects how the compiler emits volatile accesses; it does not make operations atomic or establish happens-before relationships for ordinary data.

### Producer-Consumer

A common pattern has producers generating items and consumers processing them. With shared memory, both sides can use a shared queue alongside a mutex and condition variables.

```text
Producer:
  create item
  lock(queue_mutex)
  while queue is full:
      wait(not_full, queue_mutex)
  enqueue(item)
  signal(not_empty)
  unlock(queue_mutex)

Consumer:
  lock(queue_mutex)
  while queue is empty:
      wait(not_empty, queue_mutex)
  item = dequeue()
  signal(not_full)
  unlock(queue_mutex)
  process item
```

Full/empty conditions are checked inside `while` loops because condition variables can experience spurious wakeups, or another thread might alter the condition before the woken thread re-acquires the mutex.

## 7. Cache Coherence and False Sharing

On multicore CPUs, each core may have private caches. When multiple cores hold copies of a cache line and one core writes to that line, hardware must maintain copy consistency via a cache coherence protocol.

Cache coherence helps cores observe memory writes according to architectural rules, but it does not replace program-level synchronization. It does not make `counter++` atomic or make multi-step operations safe.

**False sharing** happens when two threads update different variables that reside on the same cache line. Even without a data race on the same variable, cache-line ownership bounces back and forth between cores, hurting performance.

For example, two threads increment two independent counters sitting adjacent in a struct. Because they share a cache line, writes by one thread invalidate the other thread's cache line. Aligning or padding data to cache-line boundaries can reduce false sharing, though you should measure first because cache-line size depends on the CPU.

## 8. NUMA and Data Placement

Multi-socket servers commonly use **NUMA (Non-Uniform Memory Access)** architecture. Each socket has its own memory controller and local RAM. A CPU can access RAM attached to another socket, yet latency and bandwidth typically differ from local RAM accesses.

With shared memory on a NUMA machine, threads may see the same virtual address while access cost depends on physical page placement and which CPU runs the thread. If a thread repeatedly accesses remote-socket memory, performance can suffer.

Common techniques:

- Pin threads to appropriate CPUs or NUMA nodes (CPU affinity).
- Initialize data on the node where it will be used (first-touch policy on some OSes).
- Partition data regionally so each thread/socket works on local portions.
- Avoid having all sockets continually update a single global structure.

Shared memory therefore does not mean all memory accesses have equal cost. Data placement is a major factor in multi-socket optimization.

## 9. Message Passing with MPI

**MPI (Message Passing Interface)** is a standard message-passing programming interface widely used in high-performance computing. An MPI program typically runs multiple processes (ranks). Each rank has its own private memory and receives a rank ID within a communicator.

Basic operations:

- `MPI_Init()` initializes the MPI environment.
- `MPI_Comm_rank()` gets the process's rank in a communicator.
- `MPI_Comm_size()` gets the number of processes in a communicator.
- `MPI_Send()` sends a message to a destination rank.
- `MPI_Recv()` receives a message from a source rank.
- `MPI_Finalize()` terminates the MPI environment.

Example sending an integer from rank 0 to rank 1:

```c
#include <mpi.h>
#include <stdio.h>

int main(int argc, char **argv)
{
    int rank, value;
    MPI_Init(&argc, &argv);
    MPI_Comm_rank(MPI_COMM_WORLD, &rank);

    if (rank == 0) {
        value = 42;
        MPI_Send(&value, 1, MPI_INT, 1, 7, MPI_COMM_WORLD);
    } else if (rank == 1) {
        MPI_Recv(&value, 1, MPI_INT, 0, 7,
                 MPI_COMM_WORLD, MPI_STATUS_IGNORE);
        printf("received: %d\n", value);
    }

    MPI_Finalize();
    return 0;
}
```

This example assumes running with at least two MPI processes. `count` specifies element count, `datatype` describes element type, `dest/source` identify ranks, and `tag` matches messages. Production code must handle return errors and ensure ranks follow compatible control flows.

### Blocking Send/Receive

`MPI_Send()` and `MPI_Recv()` are blocking operations by API definition, yet `MPI_Send()` should not be assumed to always wait until the receiver finishes processing the message. A standard-mode send may complete after copying data into an internal buffer or after delivery, depending on implementation and message size. Once the send returns, the send buffer can be reused per MPI rules.

`MPI_Recv()` typically waits until a message matching source, tag, and communicator arrives. If two ranks call send/receive in incompatible orders, the program can deadlock.

### Communication Deadlock

Suppose both ranks execute a blocking send before receiving:

```text
Rank 0: MPI_Send(to rank 1) -> waits
Rank 1: MPI_Send(to rank 0) -> waits
```

If the implementation cannot complete the sends via buffering and both wait for an unposted receive, the program deadlocks. Never rely on small-message buffering to treat an unsafe communication order as correct.

You can structure asymmetric send/receive orderings, use `MPI_Sendrecv()`, or use nonblocking communication and complete requests properly.

## 10. Nonblocking Communication

MPI provides nonblocking operations such as `MPI_Isend()` and `MPI_Irecv()`. They initiate communication and return control to the program before the full transfer finishes.

```c
MPI_Request req;
MPI_Isend(buffer, count, MPI_DOUBLE, peer, tag,
          MPI_COMM_WORLD, &req);

/* Independent work not touching the send buffer can run here. */
compute_other_work();

MPI_Wait(&req, MPI_STATUS_IGNORE);
/* Once the request completes, the send buffer may be reused. */
```

With nonblocking sends, the application must not modify or reuse the send buffer until the request completes. With nonblocking receives, the receive buffer must not be read as complete data until the request completes.

Nonblocking communication can overlap computation with communication, though speedup is not guaranteed. Actual overlap depends on the MPI implementation, network hardware, communication progress, and workload characteristics.

## 11. Collective Communication

MPI provides collective operations for coordinating multiple ranks:

- **Broadcast (`MPI_Bcast`):** one rank sends data to all ranks in a communicator.
- **Scatter (`MPI_Scatter`):** splits data from root into chunks sent to each rank.
- **Gather (`MPI_Gather`):** collects data from all ranks back to root.
- **Allgather (`MPI_Allgather`):** collects data and distributes the combined result to all ranks.
- **Reduce (`MPI_Reduce`):** combines values via an operation such as sum, min, or max and returns the result to root.
- **Allreduce (`MPI_Allreduce`):** combines values and delivers the result to all ranks.
- **Barrier (`MPI_Barrier`):** ranks in the communicator wait until every rank reaches the barrier.

```mermaid
flowchart TD
    R[Root rank] -->|Broadcast data| P0[Rank 0]
    R -->|Broadcast data| P1[Rank 1]
    R -->|Broadcast data| P2[Rank 2]
    P0 -->|Partial result| G[Reduce / Allreduce]
    P1 -->|Partial result| G
    P2 -->|Partial result| G
    G --> O[Aggregated result]
```

Ranks in a communicator must invoke matching collectives in the same order. If a rank skips a collective or calls a different collective at the same point, the program can hang or exhibit invalid MPI behavior. Collectives are not necessarily implemented as a single message; libraries may use trees, rings, or other algorithms depending on rank count and message size.

## 12. Comparing Shared-Memory and Message-Passing via Array Sum

Suppose we want to sum an array of `N` elements across `P` workers, with each worker handling roughly `N/P` elements.

### Shared-Memory Approach

Threads receive pointers to the shared array, and each computes a local sum over a segment. Sub-totals are then combined using a mutex or reduction:

```text
shared array[N]
partial[P]

parallel for worker i in 0..P-1:
    begin = i * N / P
    end   = (i + 1) * N / P
    local = sum(array[begin:end])
    partial[i] = local

total = sum(partial[0:P])
```

Each worker writes to its own `partial[i]` slot, avoiding locks on that write if elements are not concurrently shared in a data-racing manner. The final step can be run by one thread after a barrier, or handled via an OpenMP reduction.

OpenMP example:

```c
long long total = 0;

#pragma omp parallel for reduction(+:total)
for (long i = 0; i < n; ++i) {
    total += array[i];
}
```

OpenMP spawns a thread team and performs the reduction per runtime rules. Each thread keeps a private reduction copy inside the parallel region, and the runtime combines them into the final result.

### Message-Passing Approach

In MPI, each rank typically owns its own array portion. Root distributes data via scatter, ranks compute local sums, and then reduce:

```text
MPI_Scatter(full_array, local_count, ..., local_array, ...)

local_sum = sum(local_array)

MPI_Reduce(&local_sum, &global_sum, 1,
           MPI_LONG_LONG, MPI_SUM, root, MPI_COMM_WORLD)
```

Ranks never need access to another rank's memory. Data is distributed through collectives and results are combined at root. If data is already distributed beforehand, scatter can be omitted, leaving only local computation and reduction.

## 13. Hybrid Model: Shared Memory Within Nodes, Message Passing Between Nodes

In modern clusters, a common organization is **hybrid MPI + threads**:

- Each node runs one or a few MPI processes.
- Each MPI process spawns multiple threads to utilize cores within the node.
- Threads share the process's memory space.
- Processes exchange data via MPI over shared-memory or network transports.

```mermaid
flowchart LR
    subgraph N1[Node 1]
        M0[MPI rank 0]
        M0 --> T00[Thread 0]
        M0 --> T01[Thread 1]
        M0 --> T02[Thread 2]
        T00 --- S0[Shared memory]
        T01 --- S0
        T02 --- S0
    end
    subgraph N2[Node 2]
        M1[MPI rank 1]
        M1 --> T10[Thread 0]
        M1 --> T11[Thread 1]
        M1 --> T12[Thread 2]
        T10 --- S1[Shared memory]
        T11 --- S1
        T12 --- S1
    end
    M0 <-->|MPI messages| M1
```

Hybrid execution can reduce the number of MPI ranks and inter-node data exchange. However, it introduces thread synchronization inside each process and requires appropriate MPI thread support.

MPI defines thread-support levels via `MPI_Init_thread()`:

- `MPI_THREAD_SINGLE`: only one thread executes.
- `MPI_THREAD_FUNNELED`: only the thread that called `MPI_Init_thread()` may make MPI calls.
- `MPI_THREAD_SERIALIZED`: multiple threads may call MPI, but not simultaneously; the application ensures serialization.
- `MPI_THREAD_MULTIPLE`: multiple threads may call MPI concurrently.

Applications must check the actual granted thread-support level. Requesting `MPI_THREAD_MULTIPLE` can add internal locking overhead in some implementations; use it only when the design genuinely needs it.

## 14. Performance: Latency, Bandwidth, and Communication Volume

Parallel communication carries cost. A simple model for transmitting one message is:

\[
T_{message} \approx \alpha + \beta n
\]

Where:

- `α` is the fixed startup cost or communication latency.
- `n` is the payload size in bytes.
- `β` is the transfer cost per byte, related to bandwidth.

For small messages, latency dominates runtime. For large messages, bandwidth and data-copy overhead become significant. This model is only an approximation; real systems also incur packing, protocol, network contention, progress, and synchronization costs.

In shared memory, a read/write avoids message serialization, yet still faces RAM latency, cache misses, cache coherence, locks, and contention. A global variable constantly updated by many threads can become a bottleneck even when all data sits on one machine.

### Reducing Communication and Increasing Locality

Core optimization principles:

- Compute on local data as long as possible before exchanging.
- Batch small items into larger messages when appropriate to amortize latency.
- Use reductions or collectives instead of manually sending small individual values.
- Partition data to reduce cross-socket access and false sharing.
- Avoid global locks; maintain per-worker local data and combine at the end.
- Overlap communication and computation using nonblocking operations when the workload allows.
- Measure on the target system; adding workers does not guarantee linear speedup.

## 15. Deadlock, Livelock, and Load Imbalance

Communication and synchronization can cause failures beyond race conditions:

- **Deadlock:** workers wait on each other and none can proceed. Can happen with inconsistent lock acquisition orders or incompatible send/receive protocols.
- **Livelock:** workers remain active, continually reacting or retrying without making useful progress.
- **Starvation:** a worker or task is denied resources for an extended period due to priority policies or contention.
- **Load imbalance:** some workers have more work, forcing others to wait at barriers or collectives.

In message passing, if one rank finishes early while others are still computing, that rank may wait at a collective. In shared memory, threads finishing early wait at a barrier while another thread handles a larger partition. Balanced data partitioning and dynamic work distribution reduce imbalance.

## 16. Choosing a Model for the Problem

Shared memory typically fits when:

- Workers run on the same machine or node.
- Shared data can be accessed efficiently within a single address space.
- Tasks require frequent state exchange and shared data has clear structure.
- Synchronization and memory contention can be kept under control.

Message passing typically fits when:

- Computing is distributed across multiple machines with separate physical memory.
- Clear data boundaries and ownership between processes are desired.
- Data can be partitioned and exchanged at well-defined steps.
- Scaling across a network using libraries like MPI is required.

Hybrid fits clusters with multicore nodes: MPI handles inter-node communication, while threads/OpenMP handle intra-node parallelism.

Do not pick a model based solely on line count. Consider data size, communication frequency, hardware topology, task independence, synchronization complexity, and scalability requirements.

## 17. Observation and Debugging Tools

Tools for catching bugs and measuring performance include:

- **ThreadSanitizer (TSan):** detects many data races in supported programs.
- **Helgrind/DRD:** analyzes synchronization errors in multithreaded programs.
- **MPI correctness tools:** detect certain communication bugs, potential deadlocks, or API misuse, depending on the tool.
- **Profilers:** measure CPU time, lock contention, cache misses, and communication wait time.
- **Tracing/logging with rank and thread IDs:** helps order events and spot slow workers.

When debugging parallel programs, log inputs, worker counts, rank/thread IDs, phases, and timestamps. Ensure logging itself does not create heavy contention or perturb timing enough to mask race bugs.

## 18. Common Misconceptions

- **"Shared memory automatically synchronizes data."** Shared memory only allows accessing the same data; locks, atomics, or synchronization primitives are still required for correctness.
- **"Cache coherence eliminates data races."** Coherence manages cache-line copies across cores; it does not make multi-step operations atomic or replace memory ordering.
- **"Message passing only works over networks."** MPI or IPC message passing can use shared-memory transports on the same machine.
- **"MPI_Send always waits until the receiver finishes processing."** Completing a standard-mode send only guarantees the send buffer can be reused per API rules; it does not mean the receiving application has processed the payload.
- **"With nonblocking sends, you can modify the buffer immediately after calling."** The send buffer must remain untouched until the request completes.
- **"Barriers make programs faster."** Barriers only synchronize; they can introduce idle wait time if worker loads are unbalanced.
- **"More threads/processes is always faster."** Communication, contention, context switching, and bandwidth limits can reduce performance.
- **"A program must choose only one model."** You can use shared memory within a node and message passing between nodes.

## 19. Parallel Program Design Workflow

1. Identify independent work and shared data.
2. Choose execution units: threads, processes/ranks, or both.
3. Define data ownership: shared data, private data, or data to send/receive.
4. Choose communication mechanisms: shared objects, queues, send/receive, or collectives.
5. Identify synchronization points and required ordering; avoid overly coarse locks.
6. Partition data to reduce contention, false sharing, and remote NUMA access.
7. Handle errors, timeouts, slow workers, and shutdown ordering.
8. Measure compute time, communication time, wait time, and CPU utilization.
9. Scale worker counts incrementally to locate saturation points and bottlenecks.

## Takeaways

- Shared memory lets workers access common data; message passing exchanges messages between processes with private address spaces.
- Shared memory requires synchronization to prevent data races; mutexes, atomics, condition variables, and barriers address distinct needs.
- Cache coherence maintains cache-line consistency but does not replace program-level synchronization; false sharing can hurt performance.
- NUMA makes memory access cost dependent on CPU and physical page placement.
- MPI provides point-to-point communication and collective operations; nonblocking requests must complete before reusing buffers.
- Blocking communication does not automatically guarantee the receiver has processed the message; wrong send/receive orders can deadlock.
- Hybrid MPI + threads uses message passing between nodes and shared memory inside nodes.
- Performance depends on latency, bandwidth, communication volume, contention, load balance, and synchronization overhead.
- Choose models based on topology, data ownership, and workload structure; measure to validate effectiveness.
