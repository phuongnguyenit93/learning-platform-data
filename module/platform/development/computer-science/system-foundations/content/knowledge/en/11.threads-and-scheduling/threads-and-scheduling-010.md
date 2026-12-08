# Thread Count, Oversubscription, and Contention Overhead

In the `COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS` module, learners explore how CPUs, memory, processes, threads, and operating systems work together to execute programs. This lesson belongs to the **Threads and Scheduling** chapter and focuses on a practical question: how many threads should be created to utilize the processor without letting scheduling overhead and resource contention slow the system down?

A large thread count can help a program continue working while some tasks wait on I/O. However, if too many threads are simultaneously runnable on a finite number of processors, the operating system must time-slice the CPU among them. If those threads also contend on locks, memory, or I/O devices, the fraction of time spent doing useful work can drop sharply.

## 1. Thread Count and Parallel Processing Capacity

A **thread** is an execution unit scheduled by the operating system. Threads in the same process typically share an address space and many process resources, yet each thread has its own execution state, such as program counter, registers, and stack.

A computer may have multiple physical cores. With hardware multithreading such as SMT, one physical core can expose multiple **logical CPUs** to the operating system. Let `P` be the number of logical CPUs the program is actually permitted to use. This value may be lower than the machine's total logical CPUs if the program runs inside a container, a virtual machine, or is restricted by CPU affinity or quotas.

Three concepts must be distinguished:

- **Concurrency:** multiple tasks making progress within the same time span; the OS may interleave their execution.
- **Parallelism:** multiple tasks physically executing at the exact same instant across different logical CPUs.
- **Thread count:** total number of created threads. This number does not reveal how many threads need the CPU at the same moment.

Therefore, observe thread states rather than just counting total threads:

| State | Meaning for the CPU |
|---|---|
| Running | Currently using a logical CPU |
| Runnable/Ready | Ready to run now, waiting for CPU allocation |
| Blocked/Waiting | Waiting for I/O, a lock, an event, or another resource; does not currently need CPU to proceed |

Let `R` be the total number of threads currently running or ready to run (runnable) at a given moment. When `R` exceeds `P`, at least `R - P` threads cannot run simultaneously and must wait for a CPU. This situation is **oversubscription** from a CPU perspective. A program with 100 total threads is not necessarily oversubscribed if most are waiting on I/O; conversely, 16 CPU-bound threads all runnable on 4 logical CPUs already create oversubscription even though total thread count is modest.

## 2. What Happens When Too Many Threads Are Runnable?

Each logical CPU can execute only one thread at a time. When many threads are runnable simultaneously, the scheduler picks a thread to run, gives it the CPU for a time slice, and may then switch to another thread. This switching enables tasks to progress together, but also creates overhead.

### 2.1. Context Switch Overhead

When switching the CPU from one thread to another, the operating system must save the current thread's execution state and restore the next thread's state. This process is a **context switch**. It requires processing time and scheduling state updates, even though it completes no application work itself.

Beyond direct costs, switching threads can degrade memory hierarchy efficiency:

- Data and instructions recently used by the previous thread may no longer reside in caches when another thread runs.
- When switching to a process with a different address space, the TLB may be affected; switching to another thread can also alter which data stays cached. The impact depends on CPU architecture and features like ASID/PCID.
- If a thread migrates to another core, data in the previous core's caches may need to be transferred or reloaded. On NUMA systems, running far from memory attached to a CPU can also increase access latency.

Not all context switches have identical costs. Switching between threads of the same process can be cheaper than certain cross-process switches, yet still incurs scheduling overhead and cache effects.

### 2.2. Thread Maintenance Costs

Each thread requires resources to store state and support execution. Depending on the OS and runtime, these may include:

- A stack, usually reserved as a virtual address region that may consume physical memory incrementally.
- Thread management data structures in the kernel or runtime.
- Thread-local storage, scheduling state, and related synchronization objects.
- Memory and work for thread creation, termination, registration, or cleanup.

Creating thousands of threads can raise memory consumption, managed object counts, and cleanup time. Consequently, spawning a new thread per request scales poorly when request rates rise rapidly.

### 2.3. CPU Sliced Across Many Tasks

For CPU-bound tasks, runnable threads primarily need the CPU for computation. If the count of such threads far exceeds `P`, they must take turns using the CPU. Adding threads can lengthen runnable-queue waits and increase context-switch frequency, while physical compute capacity does not increase.

For example, a machine has 8 logical CPUs and an application has 32 continuously runnable CPU-bound threads. At any moment, at most 8 threads run on those 8 logical CPUs; the remaining threads wait their turn. If work units are small or threads switch frequently, coordination overhead can consume a substantial fraction of compute time.

## 3. Resource Contention Overhead

Oversubscription and resource contention often occur together, yet they are distinct problems. Oversubscription describes the ratio of CPU-needing threads to CPU capacity. **Contention** occurs when multiple threads try to use a limited resource simultaneously, such as a lock, shared data structure, memory bandwidth, or an I/O device.

### 3.1. Lock Contention

Suppose multiple threads update a shared counter. To prevent concurrent updates from losing data, the program protects the operation with a mutex. While one thread holds the mutex, other threads wanting to enter the critical section must wait.

If the critical section is short and rarely contested, mutex overhead may be acceptable. However, when many threads continuously request the same lock:

1. One thread acquires the lock and performs the operation.
2. Remaining threads must wait for the lock to be released; some may be put to sleep.
3. When the lock is released, waiting threads compete to proceed.
4. Work effectively serializes around the lock, so adding threads fails to increase throughput.

If the lock-holding thread is paused or loses the CPU, waiting threads may also wait longer. A low-priority thread holding a lock needed by a high-priority thread can cause **priority inversion** if synchronization and scheduling do not handle it properly.

### 3.2. Non-Lock Contention

Not every bottleneck is caused by a mutex. Multiple threads can contend for:

- **Memory bandwidth:** multiple cores concurrently reading or writing large data sets, turning memory into the bottleneck.
- **Cache lines:** threads updating different variables located on the same cache line. Cache coherence mechanisms must repeatedly transfer cache-line ownership; this phenomenon can cause false sharing.
- **I/O devices:** excessive concurrent requests can overload disks, networks, or downstream services.
- **Shared queues:** multiple threads concurrently pushing to or popping from a data structure with a lock or expensive atomic operations.

Increasing thread count in these scenarios may simply increase contenders, queue depths, and latency.

### 3.3. Sequential Portions Limit Speedup

Even when spare CPU capacity exists, work that must execute sequentially bounds the benefit of parallelization. If the parallelizable fraction of work is `p` and the sequential fraction is `1 - p`, the ideal speedup limit according to Amdahl's Law with `N` processors is:

\[
S(N) \leq \frac{1}{(1-p) + \frac{p}{N}}
\]

For instance, if 90% of work can run in parallel (`p = 0.9`) and 10% must stay sequential, scaling CPUs far beyond 8 still cannot eliminate the sequential part. Lock contention can make the effectively serialized portion larger than expected, and scheduling or synchronization overhead keeps real-world speed below the ideal bound.

## 4. Choosing Thread Count by Workload Characteristics

There is no universal optimal thread count for all programs. Determine whether tasks spend most of their time on CPU, waiting on I/O, or waiting on shared resources.

| Workload Type | Characteristics | Initial Sizing Approach |
|---|---|---|
| CPU-bound | Mostly compute, minimal waiting | Start near allocated logical CPUs (`P`); test higher or lower based on observed efficiency and SMT behavior |
| I/O-bound | Frequently waits on disk, network, or external services | Can use more threads than `P` so other threads work while one waits; bound by I/O capacity and target service limits |
| Mixed | Combines computation and wait time | Estimate from compute/wait ratio, then measure and tune |
| Very small tasks | Short processing time per task | Use worker pools and batching to amortize thread creation, scheduling, and synchronization costs |

### 4.1. Estimating for Tasks with Wait Time

For certain mixed workloads, a heuristic formula can choose a starting point for thread pool size:

\[
N \approx P \times \left(1 + \frac{W}{C}\right)
\]

Where:

- `N` is the target worker count.
- `P` is the number of logical CPUs allocated to the process.
- `W` is the average wait time of a task (e.g., waiting on I/O).
- `C` is the average CPU time required for that task.

For example, a service has `P = 8`, and each task averages `C = 20 ms` of CPU and `W = 60 ms` waiting on I/O. An initial estimate is:

\[
N \approx 8 \times \left(1 + \frac{60}{20}\right) = 32
\]

The number 32 is only an experimental starting point. The formula assumes wait times can overlap across tasks without overloading other resources. If all tasks query a database with a connection limit, raising workers to 32 may overwhelm the database. With asynchronous I/O, a small number of threads can manage many pending I/O operations without dedicating a thread per operation.

For CPU-bound workloads, `W` is near 0, so the formula yields a value close to `P`. This is why compute worker pools typically start near the allocated logical CPU count and are then tuned via benchmarks.

### 4.2. Comparative Example

Consider a machine with 8 logical CPUs and two applications:

- **Data compression app:** 32 compression tasks are all ready to compute. At any instant at most 8 tasks run on the 8 logical CPUs; the other 24 wait for CPU. Creating more threads adds no compute capacity and may raise context-switch overhead.
- **Image-fetching storage service:** 32 requests exist, yet each typically waits on storage reads. While some workers wait on I/O, others can use the CPU to process images. Having more than 8 workers can increase overlap between waiting and computation, provided storage and network sustain the load.

Both applications have the same thread count yet behave very differently. The right thread count depends on runnable thread count, wait time, and contested resources.

## 5. Mitigating Oversubscription and Contention

### 5.1. Use Bounded Thread Pools

Instead of creating a new thread per task, an application can use a **thread pool** with a bounded number of workers. Tasks are placed in a queue and workers pull tasks to process. Pools reuse threads, cap active threads, and reduce repeated creation overhead.

Queues must also be bounded. If arrival rate persistently exceeds processing rate, an unbounded queue grows continually, consuming memory and worsening latency. **Backpressure** mechanisms can slow senders, reject requests, or cap pending tasks so the system does not accept more work than it can process.

### 5.2. Separate Task Groups by Workload Type

A single pool may be unsuitable when a program mixes task types. For example, CPU-bound tasks occupying all workers can delay critical I/O-bound tasks. Separate pools with independent limits can be used for compute, I/O, or background work. Limits must account for shared resources so the combined pools do not produce excessive concurrent threads or requests.

### 5.3. Reduce Contention Time

- Keep critical sections short; avoid performing I/O or slow operations while holding locks.
- Reduce shared mutable state via sharding, immutable data, or thread-local accumulation followed by merging.
- Pick appropriate concurrent data structures; avoid a single global lock when work can be partitioned.
- Avoid frequently updating adjacent variables in memory if they cause false sharing.
- Batch small operations when synchronization or request overhead is large relative to actual work.

### 5.4. Consider Asynchronous I/O

For many network connections or long-waiting I/O operations, asynchronous I/O allows a small number of threads to coordinate many pending operations. When an operation completes, the program resumes handling the corresponding event. This eliminates keeping a blocked thread per connection, though it requires explicit asynchronous state and control-flow management.

## 6. Measure Before Tuning

Do not choose thread counts solely from core counts or a formula. Test under realistic load and observe both throughput and latency.

Useful metrics include:

| Metric | What to Look For |
|---|---|
| Throughput | Does the number of completed tasks or requests per unit time rise when adding workers? |
| Latency p50, p95, p99 | Do typical latency and tail latency among slow requests increase due to queueing or contention? |
| CPU utilization | Is the CPU busy doing useful work or mostly coordinating and waiting? Low CPU can indicate the workload is waiting on I/O or locks. |
| Run queue / runnable threads | Are significantly more threads ready to run than logical CPUs over sustained periods? |
| Context switches | Does context-switch frequency spike when increasing workers? Interpret alongside throughput and latency. |
| Lock wait time | How much time do threads spend waiting for locks, and which locks are hot spots? |
| Memory and stack | Does thread count markedly raise reserved or resident memory usage? |
| I/O and downstream services | Are devices, networks, databases, or target services saturated? |

A simple experimental workflow:

1. Measure a baseline with representative load and current worker count.
2. Test configurations around `P`, such as `P/2`, `P`, `2P`, and `4P` (rounded appropriately, while setting safe workload limits).
3. Keep data, duration, and load level constant across runs; wait for the system to stabilize before collecting metrics.
4. Compare throughput, p95/p99 latency, run queues, context switches, lock wait time, and memory usage.
5. Pick the configuration meeting latency and throughput targets while leaving headroom for load spikes.

If adding workers leaves throughput nearly flat while p95/p99 latency and context switches rise, the system may be suffering from oversubscription or another bottleneck. If CPU remains low while threads wait on locks, address contention. If I/O wait grows and devices are saturated, adding workers typically just lengthens queues.

## 7. Key Points to Remember

- Total thread count and runnable thread count are two different quantities. CPU oversubscription occurs when more threads need CPU than allocated logical CPUs.
- For CPU-bound work, initial worker count is usually near `P`. For work with substantial I/O wait, more workers may help, subject to device and downstream service limits.
- Every thread carries maintenance costs; context switches, cache effects, synchronization, and contention can degrade performance as threads are added.
- Bounded thread pools, queues with backpressure, reduced shared state, and asynchronous I/O are ways to control load.
- Proper thread counts must be determined by measuring realistic workloads across both throughput and latency.

When analyzing the performance of a multithreaded program, ask in order: how many logical CPUs are actually allocated, how many threads are runnable, are threads spending time computing or waiting, and are they contending on the same resource? Those questions pinpoint whether the issue lies in thread count, scheduling, synchronization, or downstream resource capacity.
