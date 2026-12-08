# Concurrency, Parallelism, and the Difference Between I/O-Bound and CPU-Bound Tasks

A server can handle many requests at the same time even with only a single CPU core. While one request waits for data from the network or disk, the operating system can run another thread. On a multi-core machine, multiple threads can even execute instructions at the exact same instant. These two phenomena are related but not identical: **concurrency** refers to organizing multiple tasks with overlapping progress; **parallelism** refers to executing multiple tasks simultaneously on different processing units.

Similarly, a task may spend most of its time consuming CPU cycles for computation, or mostly waiting on I/O such as reading files, querying databases, and receiving network data. Properly classifying tasks as **CPU-bound** or **I/O-bound** helps determine the right organization of threads, processes, async execution, and worker counts.

This lesson belongs to the **Threads and Scheduling** chapter of the computer science system foundations track. Learners will distinguish concurrency from parallelism, identify characteristics of I/O-bound and CPU-bound tasks, explain the role of the scheduler, and select an execution model based on latency and throughput goals.

## 1. What Is Concurrency?

**Concurrency** is the ability of a system to manage multiple tasks making progress within the same time period. Tasks can take turns running on the CPU, wait for events, and resume when resources become available.

On a single CPU core, at any given instant the core normally executes a single instruction stream. However, the operating system can switch the CPU between threads:

1. Thread A runs a piece of code.
2. A waits to read data or exhausts its CPU turn.
3. The scheduler switches the CPU to thread B.
4. B executes while A is waiting.
5. When A's data is ready, A returns to the runnable state and can continue executing.

~~~mermaid
flowchart TD
    A["Task A"] --> A1["Run a segment"]
    A1 --> AW["Wait for I/O"]
    AW --> A2["Resume after I/O finishes"]
    B["Task B"] --> B1["Run while A is waiting"]
    B1 --> B2["Complete"]
~~~

Concurrency prevents a program from halting all progress just because one task is waiting. It also helps structure software into independent tasks, such as handling connections, receiving UI events, writing logs, and querying data.

Concurrency does not require multiple CPU cores. It can be built using OS threads, processes, coroutines, an event loop, or another scheduling model.

## 2. What Is Parallelism?

**Parallelism** is the execution of multiple pieces of work at the exact same point in time across multiple processing units. For example, two threads running on two different CPU cores can physically execute instructions simultaneously.

~~~mermaid
flowchart LR
    subgraph ONE["One CPU core: interleaving"]
        A1["A"] --> B1["B"] --> A2["A"] --> B2["B"]
    end
    subgraph TWO["Two CPU cores: parallel execution"]
        C1["Core 0: A"] 
        C2["Core 1: B"]
    end
~~~

Parallelism generally requires multiple CPU cores or multiple hardware execution units. A multi-core processor can run multiple independent threads simultaneously; a single core may also support SMT/Hyper-Threading to maintain multiple hardware threads, though those threads still share some execution resources.

Parallelism is commonly used to reduce completion time for work that can be split into independent parts, or to increase the total number of tasks processed within a time interval.

## 3. Distinguishing Concurrency and Parallelism

| Criterion | Concurrency | Parallelism |
|---|---|---|
| Meaning | Multiple tasks have overlapping progress and are coordinated | Multiple tasks execute at the same instant |
| Requires multiple cores? | No | Usually requires multiple cores or execution units |
| On a single core | Can alternate via time slices or when waiting | Two independent instruction streams do not execute simultaneously on a typical single core |
| Common goals | Keep systems responsive, utilize wait time, manage many tasks | Increase computational capacity and reduce parallel processing time |
| Example | Server handling many connections with an event loop | Splitting a matrix into blocks running across multiple cores |

Both concepts can appear together. A multi-core server can both run multiple requests in parallel across cores and coordinate thousands of concurrent connections via an event loop. Conversely, a program has concurrency without parallelism if all work alternates on a single core.

**Rule of thumb:** concurrency is about how you structure and manage multiple tasks; parallelism is about executing multiple tasks at the same time.

## 4. CPU-Bound and I/O-Bound Tasks

The labels CPU-bound and I/O-bound describe which resource predominantly limits a task's speed in a given workload.

### CPU-bound: mainly limited by computational capacity

A **CPU-bound** task spends most of its runtime executing instructions on the CPU. Examples:

- Compressing or decompressing data with compute-intensive algorithms.
- Encrypting, hashing, or verifying signatures over large amounts of data.
- Image rendering, physics simulation, or matrix computation.
- In-memory data analysis involving heavy arithmetic.

If a CPU-bound task is not limited by memory or other resources, adding CPUs can increase throughput or reduce completion time when the work can be split into parallel parts. However, if the algorithm is sequential, suffers from lock contention, or is limited by memory bandwidth, adding threads may not help much.

### I/O-bound: mainly limited by I/O wait time

An **I/O-bound** task spends a significant portion of its time waiting for external devices or services. Examples:

- Reading data from disk or a network filesystem.
- Sending HTTP requests and waiting for responses.
- Querying a database over the network.
- Waiting for user input or waiting for socket events.

While a thread is blocked waiting for I/O, it typically does not consume CPU continuously. The operating system can run another thread. Therefore, concurrency often helps a system handle many I/O requests simultaneously and utilize the CPU during wait intervals.

### Real-world tasks are often mixed

An API may read a request from the network, query a database, process JSON, encrypt the response, and send the data back. Network and database waits are I/O-bound; parsing, compression, or encryption may be CPU-bound.

Accordingly, an application should not be permanently labeled as CPU-bound or I/O-bound. Analyze each stage, data size, concurrent load, and deployment environment.

## 5. Timeline of CPU-Bound and I/O-Bound Tasks

A CPU-bound task typically has longer continuous CPU bursts. An I/O-bound task typically alternates short CPU runs with wait intervals.

~~~mermaid
gantt
    title Illustrative activity pattern over time
    dateFormat X
    axisFormat %s
    section CPU-bound
    CPU run        :active, c1, 0, 8
    section I/O-bound
    CPU setup      :active, i1, 0, 1
    Wait for I/O   :crit, i2, 1, 5
    Process result :active, i3, 5, 7
    Wait for reply :crit, i4, 7, 10
~~~

This diagram is a conceptual model, not an actual measurement. A CPU-bound task can also wait on memory, locks, or I/O; an I/O-bound task still needs the CPU to prepare requests and process results.

## 6. Thread States and the Role of the Scheduler

In a simplified model, a thread can be in the following states:

- **Running:** currently executing on a CPU.
- **Runnable/Ready:** ready to run, waiting to be assigned a CPU.
- **Blocked/Waiting:** waiting for I/O, a lock, a timer, or another event.
- **Terminated:** finished execution.

~~~mermaid
stateDiagram-v2
    [*] --> Ready
    Ready --> Running: Selected by scheduler
    Running --> Ready: Preempted / turn expired
    Running --> Blocked: Waiting for I/O or event
    Blocked --> Ready: Event completed
    Running --> Terminated: Finished
    Terminated --> [*]
~~~

The *scheduler* picks a runnable thread to run on a CPU. When a thread blocks, it does not need to keep occupying the CPU; when the event completes, the kernel wakes the thread and puts it back into the ready queue.

On Linux, states displayed by `ps` can include `R`, `S`, `D`, `T`, and `Z`. `R` groups both running and runnable; `S` is typically interruptible sleep; `D` is uninterruptible sleep. These states reflect kernel-level observability and do not map identically to the four-state conceptual diagram.

## 7. Why Does Concurrency Help I/O-Bound Tasks?

Suppose a server receives 100 requests. Each request needs 10 ms of CPU and waits 90 ms for a response from another service. If processed sequentially, each request takes around 100 ms, and the server leaves the CPU underutilized during most of the wait time.

If multiple requests are allowed to progress concurrently, while request A waits for a response, the system can perform CPU work for requests B, C, or D. The total completion time for the entire batch of requests can drop substantially, even though each individual request still incurs the external service wait time.

Simple model:

\[
T_{\text{per request}}=T_{\text{CPU}}+T_{\text{I/O wait}}.
\]

For 100 sequential requests with no overlap, the ideal estimated time is:

\[
100\times(10+90)\text{ ms}=10,000\text{ ms}.
\]

If the system overlaps most of the I/O wait time across requests, total time can approach the limit imposed by total CPU demand or the external I/O service, rather than summing every individual wait time. This is an illustrative estimate; in practice, connection limits, queues, bandwidth, server-side load, and coordination overhead also apply.

**Concurrency does not make a remote query inherently faster.** It allows the system to do other work while the query is waiting and increases the number of requests that can progress at the same time.

## 8. Why Does Parallelism Help CPU-Bound Tasks?

Suppose a large computation can be divided into four independent parts. On a single core, the four parts must use the CPU one after another. On four cores, they can run simultaneously and finish faster.

However, the parallelizable portion rarely accounts for 100% of a program. There are sequential parts such as initialization, partitioning data, aggregating results, and synchronization.

### Amdahl's Law

Amdahl's Law estimates speedup when only a fraction of a program can be parallelized:

\[
S(N)=\frac{1}{(1-P)+\frac{P}{N}}
\]

Where:

- \(P\) is the proportion of execution time that can be parallelized.
- \(N\) is the number of processors/cores used.
- \(S(N)\) is the ideal speedup compared to running on a single processor.

For example, if 90% of the work can run in parallel and 10% remains sequential, with 4 cores:

\[
S(4)=\frac{1}{0.1+\frac{0.9}{4}}\approx 3.08.
\]

Scaling from 1 to 4 cores does not yield a 4x speedup because the sequential portion still executes sequentially. Thread creation, synchronization, data transfer, and memory contention overhead can push real-world speedup even lower.

## 9. Models for Organizing Concurrency

### Multiprocessing

Each process has its own separate address space. Processes can run in parallel across multiple cores and typically provide stronger isolation against memory errors between units. In return, creating processes and exchanging data between them can be more expensive, requiring IPC such as pipes, sockets, or shared memory.

Multiprocessing is often well suited for CPU-bound work that can be split into independent units, or when environment and fault isolation is needed.

### Multithreading

Threads in the same process share an address space and many resources. Data exchange can be convenient, but synchronization is required whenever multiple threads access shared data.

Multithreading is suited for servers handling multiple connections, UI programs that must keep the main thread responsive, or tasks that can execute in parallel. Care must be taken to avoid race conditions, deadlocks, and false sharing.

### Event Loop and Asynchronous I/O

An event loop manages many non-blocking tasks. When a task waits for I/O, it yields control back to the event loop so other tasks can make progress. When I/O completes, a callback or coroutine is resumed.

This model can manage many connections with fewer threads, but requires I/O operations to support non-blocking or async semantics. A long CPU operation running directly on the event loop can block every other task on that same loop.

~~~mermaid
flowchart TD
    LOOP["Event loop"] --> A["Coroutine A"]
    LOOP --> B["Coroutine B"]
    LOOP --> C["Coroutine C"]
    A -->|"await I/O"| WAIT["Register event wait"]
    WAIT --> LOOP
    LOOP --> B
    B -->|"Complete one step"| LOOP
    WAIT -->|"I/O ready"| RESUME["Resume coroutine A"]
    RESUME --> LOOP
~~~

Async is a concurrency model, not automatically synonymous with parallelism. If an event loop runs on a single thread, coroutine code segments usually execute one at a time on that thread; hardware can handle I/O independently while coroutines are suspended.

## 10. Choosing a Thread Pool, Process Pool, or Async

No single model is best for all workloads:

| Workload Characteristic | Commonly Considered Model | Reason |
|---|---|---|
| Many network-bound I/O requests | Async/event loop or thread pool | Allows wait times to overlap |
| Blocking I/O from synchronous libraries | Thread pool | One waiting thread does not block the entire application |
| Heavy, independent CPU computation | Process pool or thread pool capable of true parallel execution | Utilizes multiple cores |
| Need for fault or memory isolation | Multiple processes | Separate address spaces |
| Lightweight, event-heavy work | Event loop or actor model | Reduces thread management overhead when operations are non-blocking |
| Mixed CPU and I/O tasks | Combine event loop with worker pool | Keeps event loop responsive while workers handle heavy work |

In Python, `asyncio` works well for asynchronous I/O when libraries support async. A thread pool is useful for offloading blocking calls away from the event loop. In traditional CPython with the GIL, multiple pure-Python CPU-bound threads typically do not execute Python bytecode in parallel across cores; a process pool is usually considered for CPU-bound work. Some newer Python builds offer free-threaded mode, and native libraries can release the GIL, so check the actual version and runtime.

Example using `asyncio` for multiple I/O-waiting tasks:

~~~python
import asyncio

async def fetch_one(name):
    print("start", name)
    await asyncio.sleep(1)  # Illustrates I/O wait time
    print("done", name)

async def main():
    await asyncio.gather(
        fetch_one("A"),
        fetch_one("B"),
        fetch_one("C"),
    )

asyncio.run(main())
~~~

All three coroutines can progress together in roughly one second because they yield to the event loop while waiting. `asyncio.sleep` merely simulates a wait interval; it does not perform real network I/O and does not demonstrate CPU computation running in parallel.

## 11. Blocking I/O and Non-Blocking I/O

With **blocking I/O**, the thread invoking a read operation may block until data is ready or the operation completes. The kernel puts the thread into a waiting state and runs other work.

With **non-blocking I/O**, the operation returns immediately if it cannot complete yet, typically indicating that it should be retried when an event arrives. Applications use `poll`, `select`, `epoll`, or an equivalent mechanism to wait on multiple file descriptors.

With **asynchronous I/O**, the application submits the operation and receives a completion notification later according to the supported API and OS. Async I/O details differ across sockets, files, and platforms; not every API with "async" in its name uses the same underlying kernel mechanism.

| Mechanism | When Data Is Not Ready | How Progress Continues |
|---|---|---|
| Blocking I/O | Thread may block | Thread resumes when the operation completes or is woken |
| Non-blocking I/O | Returns immediately with a not-ready status | Application waits for an event and retries the operation |
| Async I/O | Submits request and receives completion later | Callback, future, or completion event continues processing |

Non-blocking does not mean there is no waiting; it changes how waiting is handled and how the application coordinates operations.

## 12. Thread Pools and Worker Counts

A **thread pool** is a set of pre-created or reused threads that execute work from a queue. When a request arrives, the pool's scheduler assigns work to an idle worker. Pools avoid repeated thread creation and destruction and can bound concurrent execution.

If there are too few workers, the queue can grow long even when the CPU has spare capacity. If there are too many workers, the system can waste stack memory, increase context switches, suffer lock contention, and overload downstream services.

For CPU-bound work, worker count typically starts near the number of usable logical CPUs, then is measured and tuned for the workload. For I/O-bound work, more tasks than cores may be needed because many tasks are waiting on I/O; however, concurrency must be bounded by connection pools, file descriptors, bandwidth, and downstream service capacity.

Do not apply a fixed formula such as core count times a constant to every system. Measure:

- Queueing time and worker wait time.
- CPU utilization and CPU scheduler wait time.
- I/O latency and open connection count.
- Memory per worker.
- Throughput and p95/p99 latency.

## 13. Costs and Risks of Increasing Concurrency

Increasing the number of threads or concurrent tasks can improve throughput up to a limit. Beyond that limit, gains diminish or reverse.

- **Context switching:** many runnable threads competing for CPU increase state save/restore overhead.
- **Lock contention:** many threads waiting on the same lock spend much of their time on synchronization.
- **Race conditions:** results depend on execution order when shared data is not properly protected.
- **Deadlock:** threads wait for resources in a cycle and cannot progress.
- **Oversubscription:** runnable thread count significantly exceeds CPU capacity, causing contention and reducing efficiency.
- **Downstream bottlenecks:** increasing concurrent requests can overload databases, storage, or remote services.
- **Backpressure:** the system must limit the rate at which it accepts work when queues or downstream resources are near capacity.

~~~mermaid
flowchart TD
    MORE["Increase concurrent tasks"] --> GAIN["Initially: overlap wait time, raise throughput"]
    GAIN --> LIMIT["Resources reach threshold"]
    LIMIT --> CONTEND["Contention on CPU, locks, memory, I/O"]
    CONTEND --> QUEUE["Queues and latency grow"]
    QUEUE --> DEG["Throughput may plateau or drop"]
~~~

Good concurrency must be paired with queue limits, timeouts, controlled retries, cancellation, and backpressure. Otherwise, a downstream outage can cause thousands of waiting requests to pile up and exhaust memory.

## 14. Measuring Whether a Task Is CPU-Bound or I/O-Bound

Do not rely on a single metric. Combine elapsed time, CPU time, CPU utilization, thread states, and I/O time.

On Linux, you can start with:

~~~bash
time ./program
~~~

The `time` command typically reports `real` (elapsed), `user`, and `sys` (CPU time in user mode and kernel mode). If `real` is much larger than `user + sys`, the program may be spending significant time waiting or not receiving CPU time. Additional data is needed to distinguish I/O waits, locks, timers, and scheduler delays.

Observe the process:

~~~bash
top -H -p PID
pidstat -u -w -p PID 1
~~~

`top -H` displays individual threads. `pidstat` can report CPU utilization and context switch counts. Replace `PID` with the process ID of the workload you launched.

Observe I/O and system calls:

~~~bash
iostat -xz 1
strace -T -tt -p PID
~~~

`iostat` helps observe storage devices; `strace` shows system calls and per-call execution time as measured by the tool. Tracing can introduce overhead, so use it selectively and cross-check against non-traced measurements.

Indicative signals:

| Signal | Hypothesis to Check |
|---|---|
| High CPU usage, large user time | Possibly CPU-bound |
| Low CPU, high socket wait time | Possibly I/O-bound or dependent on network service |
| Long run queue, runnable threads waiting | CPU contention or CPU limit |
| High I/O latency and device queue | Possible storage bottleneck |
| Many threads waiting on mutex | Lock contention |
| Event loop busy in a long compute function | CPU work is blocking the event loop |

These are signals to form hypotheses, not automatic conclusions. For example, low CPU usage can also result from quotas, deadlocks, intentional sleep, or a process receiving no work.

## 15. Example Comparing Sequential vs. Concurrent I/O Handling

Suppose you need to call three independent services, each responding after roughly one second. If awaited sequentially, total time is nearly three seconds:

~~~python
import time

def request(name):
    time.sleep(1)  # Simulate blocking I/O
    return name

start = time.perf_counter()
results = [request("A"), request("B"), request("C")]
print(results, time.perf_counter() - start)
~~~

With a thread pool, blocking calls can wait concurrently:

~~~python
import time
from concurrent.futures import ThreadPoolExecutor

def request(name):
    time.sleep(1)  # Simulate blocking I/O
    return name

start = time.perf_counter()
with ThreadPoolExecutor(max_workers=3) as pool:
    results = list(pool.map(request, ["A", "B", "C"]))
print(results, time.perf_counter() - start)
~~~

In this simulation, the elapsed time of the thread pool version can be close to one second instead of three seconds, excluding overhead. The `sleep` calls simulate waiting time; they do not measure network speed or prove the CPU ran three functions in parallel. The benefit comes from overlapping the wait periods.

## 16. CPU-Bound Example and the Limits of Adding Threads

For CPU-bound tasks, adding threads only helps if the runtime and hardware actually allow the computational code to run in parallel. On a single core, multiple CPU-bound threads merely take turns and also pay context-switch overhead. On multiple cores, they can run in parallel unless constrained by the runtime, locks, memory, or other resources.

In traditional CPython with the GIL, threads executing pure Python bytecode generally cannot run in parallel across multiple cores at the same time. A process pool can use multiple processes to utilize multiple cores:

~~~python
from concurrent.futures import ProcessPoolExecutor

def square_sum(start):
    total = 0
    for value in range(start, start + 1_000_000):
        total += value * value
    return total

if __name__ == "__main__":
    with ProcessPoolExecutor(max_workers=4) as pool:
        results = list(pool.map(square_sum, [0, 1_000_000, 2_000_000, 3_000_000]))
    print(sum(results))
~~~

The example splits the calculation into four independent parts. On a system with multiple logical CPUs, the process pool can execute the parts in parallel. However, for small problems, process startup and data transfer overhead can outweigh the benefit; measure on realistic work sizes.

## 17. Process for Choosing an Execution Model

When designing a program or service, answer in order:

1. **Identify the bottleneck:** is time primarily spent on CPU, network, storage, locks, or queues?
2. **Define the goal:** do you need to reduce single-request latency, increase overall throughput, or keep a UI responsive?
3. **Choose a concurrency model:** threads, processes, event loop, or a combination.
4. **Identify parallelizable work:** separate independent work, and measure sequential sections and synchronization costs.
5. **Set resource limits:** worker counts, queue sizes, connection counts, timeouts, and backpressure.
6. **Measure before and after:** keep workload, data, and environment constant; compare throughput, p95/p99, CPU time, context switches, and I/O.
7. **Verify correctness:** run concurrency tests to catch race conditions, deadlocks, and ordering bugs.

## 18. Common Misconceptions

1. **Equating concurrency with parallelism:** multiple tasks making concurrent progress does not mean they always run at the exact same instant.
2. **Assuming async automatically uses multiple cores:** a single-threaded event loop typically coordinates tasks by yielding on waits.
3. **Assuming more threads are always faster:** oversubscription, locks, and context switches can slow a program down.
4. **Assuming I/O-bound tasks use no CPU:** tasks still need the CPU to prepare requests, process data, and respond.
5. **Assuming CPU-bound tasks always scale linearly with core count:** sequential portions, synchronization, and memory bandwidth limit speedup.
6. **Assuming all I/O is blocking:** operating systems and libraries can provide non-blocking or asynchronous I/O.
7. **Assuming low CPU utilization proves an app is efficient:** it may instead be waiting, throttled, or failing to progress.
8. **Assuming increasing concurrency does not affect downstream services:** excessive concurrent requests can overload databases and networks.

## 19. Key Takeaways

Concurrency is the ability to manage multiple tasks with overlapping progress; parallelism is executing multiple tasks at the same time. CPU-bound tasks primarily need compute capacity, while I/O-bound tasks primarily wait on external devices or services. Concurrency helps overlap I/O wait times; parallelism helps distribute compute work across multiple processing units.

Threads, processes, and event loops are ways of organizing concurrency with different costs and characteristics. Choosing the right model depends on bottlenecks, latency/throughput goals, parallelizability, resource limits, and real measurements. **Increasing concurrent tasks only helps when the system still has resources to make progress and downstream queues are kept under control.**
