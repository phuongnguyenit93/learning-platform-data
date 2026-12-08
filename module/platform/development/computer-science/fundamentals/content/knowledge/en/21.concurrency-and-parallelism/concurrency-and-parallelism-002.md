# CPU-Bound Tasks, I/O-Bound Tasks, and Choosing an Execution Model

A service receives 100 requests. Half of them need to fetch data from another server, taking about 200 milliseconds each; the other half must analyze an image using millions of mathematical operations. Using the same execution strategy for both groups wastes resources: for tasks **waiting on the network**, the CPU may sit idle while the program stands still; for tasks **actively computing**, increasing the number of threads does not necessarily increase the operations the CPU executes per second.

Therefore, before asking "should we use `async/await`, multithreading, or multiprocessing?", we must ask a more fundamental question: **what is the task doing and where does its time actually go?** Is the CPU busy computing, or is the program waiting on disk, database, network, accelerators, or a shared resource? Does the task need to share state? How many CPU cores are available? Is per-request latency or aggregate throughput the primary goal?

~~~text
Task A: compute-heavy                      Task B: mostly waiting on I/O

CPU:  [########][########][######]        CPU: [#]       [#]         [#]
Wait:                              0       Wait:    [......][.......]
         continuous compute                    send    network wait  read/parse

CPU-bound: increasing parallel compute     I/O-bound: overlapping wait time
can help if real CPU cores exist           can help even on few CPU cores
~~~

The diagram illustrates the essence of both cases, not an exact CPU schedule. Real software typically contains **multiple phases**: preparing data, querying the DB, computing, waiting on files, encoding results, and logging. The right model may **combine** threads, processes, event loops, and bounded queues.

The lesson **"CPU-Bound Tasks, I/O-Bound Tasks, and Choosing an Execution Model"** belongs to the **Concurrency and Parallelism** chapter of the **COMPUTER_SCIENCE_FUNDAMENTALS** module. The goal is to build computer science foundations from computational thinking, information representation, logic, algorithms, data structures, and complexity, and connect those concepts to how programs run on operating systems, networks, databases, and real-world problems. Examples use Python for ease of experimentation; conclusions about parallel execution must be grounded in the **specific language, runtime, and infrastructure**, rather than applied mechanically across all environments.

## 1. Learning Objectives

After completing this lesson, you can:

1. Distinguish **task**, **process**, **thread**, **coroutine**, **worker**, **CPU core**, and **event loop**.
2. State accurately the difference between **concurrency** and **parallelism**.
3. Classify **CPU-bound**, **I/O-bound**, **memory-bound**, and **mixed workloads**, and spot bottlenecks on shared resources.
4. Interpret CPU time, wait time, latency, throughput, utilization, and in-flight request count.
5. Explain why overlapping I/O wait time can improve throughput without adding CPU cores.
6. Choose among **sequential synchronous**, **multithreading**, **async/await**, **multiprocessing**, **worker pools**, and **hybrid models** according to constraints.
7. Understand the impact of the **GIL in traditional CPython**, cases where native libraries release the GIL, and differences across implementations/runtimes.
8. Write scoped `asyncio`, `ThreadPoolExecutor`, and `ProcessPoolExecutor` examples with clear result handling.
9. Identify **blocking calls inside an event loop**, **oversubscription**, worker creation overhead, serialization, and data transfer costs.
10. Identify and protect **shared-state invariants**, including race conditions, lost updates, deadlocks, and cross-process data exchange.
11. Apply **bounded concurrency**, **queues**, **backpressure**, **timeouts**, **cancellation**, and external resource limits.
12. Apply **Amdahl's** model, sequential/overlap time estimates, throughput, and queueing delay analysis at an appropriate level.
13. Design controlled measurements to demonstrate that one model is faster on the target workload.
14. Reason about execution models for DB-waiting APIs, image processing, ETL, crawlers, and multi-stage pipelines.

## 2. From Program to Task: Which Units Are Being Scheduled?

The phrase "running many things at once" can refer to very different objects:

| Concept | Role | Common sharing scope |
|---|---|---|
| **Program** | Set of instructions and data constituting software | Does not necessarily have a running process yet |
| **Process** | OS-managed context with address space and resources | Each process usually has its own virtual address space |
| **Thread** | Execution stream scheduled by OS/runtime inside a process | Threads in the same process usually share heap and process resources |
| **Coroutine / async task** | Work unit that cooperatively yields control per runtime | Usually shares the event loop, process, and memory |
| **Worker** | Role that accepts/processes work; can be a thread, process, or service | Architectural concept, not a single fixed primitive |
| **CPU core / logical CPU** | Where machine instructions can be executed | Logical CPU count does not equal independent physical core count |
| **Event loop** | Mechanism dispatching callbacks/tasks and I/O readiness events | Typically runs on one thread, depending on runtime |
| **Queue** | Place storing work waiting to be picked up | Requires capacity, ordering, timeout, and acknowledgment rules |

A computer program does not have just "one kind of flow." For instance, an API server runs inside a container, the container runs inside a VM, and the VM is scheduled by a hypervisor onto physical CPUs; inside the server there may be a process with multiple threads, an event loop, and a pool of processes dedicated to image processing.

### 2.1. Processes and Memory Regions

Two normal processes have separate address spaces. A Python variable `counter` in process A does not automatically synchronize with a variable of the same name in process B. Exchanging data requires mechanisms such as:

- Pipes, inter-process queues, sockets, or shared memory.
- Files/DB/Redis/message queues with explicit contracts.
- Serialization and protocols specifying data types, errors, and lifecycles.

Process isolation can reduce the risk of a worker's memory-write bug directly corrupting another worker, yet does not automatically ensure **correctness of data shared via a DB**.

### 2.2. Threads and Shared State

Threads of the same process can read/modify shared objects. That makes data exchange convenient, while also introducing contention risk. A thread performing I/O may be put to sleep by the kernel so the CPU can run another thread's work.

**Multithreading** is a concurrency model; it may or may not yield **true parallel execution** for a given workload depending on runtime, locks, available CPUs, and the executed code.

### 2.3. Coroutines and Cooperative Yielding

A coroutine in an event loop typically continues running until it hits a yield point such as `await` on an incomplete awaitable. While coroutine A waits for an I/O result, the loop can dispatch coroutine B.

A coroutine is not a separate CPU core, and having one million coroutines does not mean one million machine instructions execute **in parallel**. They may be waiting most of the time; memory usage and scheduler overhead still exist.

## 3. Concurrency and Parallelism

### 3.1. Concurrency Organizes the Progress of Multiple Tasks

**Concurrency** is the ability to organize multiple tasks so they can **make progress interleaved or with overlapping lifecycles**, even if execution occurs on one CPU at a time.

~~~text
One CPU core:
Time ────────────────────────────────────────────────>
Task A:    [A1]        [A2]        [A3]
Task B:         [B1]        [B2]
CPU:       A1 → B1 → A2 → B2 → A3 → ...
~~~

One core executes slices of multiple tasks on an interleaved schedule. Concurrency here coordinates work rather than doubling the core's compute capacity.

### 3.2. Parallelism Is Simultaneous Execution

**Parallelism** is multiple parts of work **executing at the same time on different processing units**.

~~~text
Two CPU cores:
Time ────────────────────────────────────────────────>
Core 1:   [ A1 ][ A2 ][ A3 ][ A4 ]
Core 2:   [ B1 ][ B2 ][ B3 ][ B4 ]
~~~

If two tasks are both CPU-intensive and independent, running on real cores can reduce overall completion time. However, gains are still bounded by serial portions, memory sharing, coordination overhead, bandwidth, and resource limits.

### 3.3. A Program Can Be Both Concurrent and Parallel

A web server using multiple processes, each running an event loop, can:

- Have many concurrent requests waiting on the network in each loop.
- Have multiple processes genuinely running in parallel on multiple cores.
- Offload certain requests to CPU-bound workers.
- Have sequential sections such as handling a transaction or updating a locked counter.

**It is not a binary choice** between concurrency and parallelism. They are two orthogonal design axes that can be combined.

### 3.4. Why Might "Many Things at Once" Not Be Faster?

Suppose two functions each need 2 seconds of actual CPU time with no I/O wait, and only one CPU core exists. Total CPU work remains about 4 seconds. Switching threads back and forth can even add overhead, so there is **no compute throughput gain** from interleaving alone.

Conversely, if two functions each wait 2 seconds on the network and spend only a few milliseconds on the CPU, overlapping the two waits can cut wall-clock time from around 4 seconds down toward 2 seconds (if the network/server allows), even with just one CPU core.

## 4. Classifying Tasks by Resource Bottleneck

### 4.1. CPU-Bound: Time Spent Primarily Computing

A **CPU-bound workload** is work whose completion time/throughput is primarily constrained by CPU instruction execution capacity under the conditions considered.

Examples:

- Evaluating a mathematical function millions of times.
- Compressing, encrypting, or decrypting data on the CPU.
- Analyzing images with CPU algorithms.
- Transforming large in-memory data with heavy arithmetic.
- Training a small model on CPU (subject to corresponding constraints).
- Checking a large number of candidates in combinatorial search.

**Important note:** a Python function with heavy loops can be limited by interpreter overhead; an optimized native function may be limited by memory bandwidth. The same task name does not imply the same bottleneck.

### 4.2. I/O-Bound: Time Spent Primarily Waiting or Moving Data

An **I/O-bound workload** has total time primarily bounded by reads/writes, network, devices, or external systems.

Examples:

- Calling HTTP APIs, waiting for responses from other services.
- Querying a DB over the network.
- Reading many files from high-latency storage.
- Uploading/downloading from object storage.
- Waiting for a queue to deliver a job or a broker acknowledgment.
- Remote logging or socket exchanges.

While one network request waits, the CPU handling requests can be free to do other work. Still, an I/O-bound task can have a substantial CPU phase once data arrives, such as decompression, JSON parsing, or index building.

### 4.3. Memory-Bound and Bandwidth-Bound

An algorithm may be limited not by arithmetic operation count, but by **RAM/cache access speed and bandwidth**.

Example: adding very large arrays with few operations per element. Even when adding CPU cores, aggregate throughput can quickly hit the memory bandwidth ceiling. Do not automatically call every "data reading" task I/O-bound in the sense of waiting on network/disk: RAM reads, cache misses, NUMA, SSD, and network are distinct cost tiers.

### 4.4. GPU-Bound or Accelerator-Bound

A task using a GPU can have a CPU phase submitting commands and **waiting for the GPU to complete**. Low CPU usage does not necessarily mean the application is ordinary I/O-bound; the bottleneck could be GPU compute, GPU memory bandwidth, host-to-device transfer, or CPU–GPU synchronization.

Choosing async/threads/processes on the host still requires checking the GPU runtime, streams, batch sizes, and synchronization policies. Adding processes can increase GPU contention instead of speeding up work.

### 4.5. Mixed Workloads: Most Real Applications

A typical request:

~~~text
Receive request
      |
      v
Parse JSON (CPU)
      |
      v
Query DB (network + wait)
      |
      v
Apply business rules (CPU)
      |
      v
Write file / call API (I/O + wait)
      |
      v
Serialize response (CPU)
~~~

Do not classify an entire system by a single prominent step. Measure **time proportions, waiting requests, CPU utilization, bandwidth, and per-dependency latency**.

### 4.6. Bottlenecks Are Properties of Workload *and* Environment

A computation can be CPU-bound when data is already in RAM, yet I/O-bound when fetched from remote storage; it may run fast on one core yet become memory-bound when scaled to 16 cores. Bottlenecks **can shift** as load, data size, hardware, or worker count changes.

| Observed symptom | Likely bottleneck | What to verify |
|---|---|---|
| CPU near saturation, little I/O wait | CPU-bound or busy-wait | Per-core CPU, profiler, algorithm |
| Low CPU, many requests waiting on DB | I/O/network/DB-bound | DB latency, pool, network, query plan |
| CPU rises yet throughput stalls when adding cores | Contention/memory bandwidth/serial section | Lock metrics, cache misses, CPU quota |
| Memory grows steadily | Retention, leaks, unbounded queues | Heap/profile, pending task count |
| Many threads yet CPU uses ~1 core in traditional CPython | Likely GIL or serial work | Runtime/GIL, native libraries, profiler |
| p99 latency spikes under load | Queueing, contention, tail of dependencies | Arrival rate, queue depth, pool wait, tracing |

Do not conclude from a single number. "100% CPU" may mean 100% of **one core**, 100% of a container quota, or 100% across all cores depending on the tool; first understand the **denominator of the metric**.

## 5. Time Models: CPU, I/O Wait, Latency, and Throughput

Before selecting an execution model, first know **which quantity you are optimizing**.

### 5.1. Wall-Clock Time vs. CPU Time

- **Wall-clock time:** elapsed real time from start to finish, including CPU waits, I/O, locks, sleep, scheduling, and external services.
- **CPU time:** amount of CPU time spent executing the process/thread's work as measured by the OS; a process with multiple threads running truly in parallel can accumulate more CPU time than wall-clock time.
- **I/O wait:** time the task spends waiting for data/resources; it does not necessarily appear as a separate additive line item in every observability tool.

One job may have 1000 ms wall-clock time yet use only 20 ms of CPU, the rest being network wait. Another job may have 1000 ms wall-clock time and use nearly 1000 ms of CPU on one core. Both have similar single-request latency, yet **how to increase throughput differs completely**.

### 5.2. Latency and Throughput

- **Latency:** time to handle one request or task from a defined perspective (e.g., from request arrival until response receipt).
- **Throughput:** number of requests/tasks completed per unit time, e.g., 500 requests/second.
- **Concurrency in flight:** number of requests actively being served or waiting at a given point.
- **Queue length:** number of requests not yet picked up by a worker or not past a stage.
- **Utilization:** fraction of time/capacity a resource is busy according to a specific metric.

Adding concurrent requests can raise throughput when much time is spent waiting for I/O, yet once the system is saturated, increasing concurrency usually **increases queueing and latency** rather than throughput.

### 5.3. Estimating Sequential vs. Overlapped Wait Times

Suppose \(N\) independent tasks each require \(c\) seconds of CPU and \(w\) seconds of network wait, and their network operations can overlap **without hitting shared resource limits**.

Approximate sequential time:

\[
T_{\mathrm{serial}}\approx N(c+w).
\]

If each task performs its entire CPU phase first, then waits for I/O, and waiting phases can start concurrently, a simple schedule estimate is:

\[
T_{\mathrm{overlap}}\approx Nc+w,
\]

when only one CPU executes CPU phases; this estimate assumes **the last task's wait phase starts after the last task's CPU portion**. This is **not a general lower bound**: if each task has multiple CPU phases before/after I/O, some CPU work can overlap with another task's wait time, leading to a faster schedule than estimated. On the other hand, contention, queues, and setup can make the real schedule slower. A coarser lower bound without parallel CPU execution is `max(Nc, c+w)` when each task has a critical path of length `c+w` and total CPU load is `Nc`.

Example \(N=10\), \(c=0.005\) seconds, and \(w=0.2\) seconds:

- Sequential: about \(10(0.005+0.2)=2.05\) seconds.
- Overlapping waits: time near the common 0.2-second wait plus small CPU work and overhead.

A 10× speedup is not guaranteed: the external service might allow only 3 connections, enforce rate limits, or slow down as concurrent requests increase.

### 5.4. Amdahl: Serial Fraction Limits Parallel Scaling

If a job has a non-parallelizable fraction \(s\) and the rest splits ideally across \(P\) processing units, **Amdahl's law** gives the ideal speedup bound:

\[
S(P)\le \frac{1}{s+\frac{1-s}{P}}.
\]

For instance, if \(s=0.2\):

\[
S(4)\le \frac{1}{0.2+0.8/4}=2.5.
\]

Even as \(P\) grows very large, the serial portion keeps speedup from exceeding roughly \(1/s=5\) in this model. In practice, work-splitting overhead, data transfer, synchronization, and memory contention pull results below the ideal bound.

**Amdahl is not a formula applied directly to predict network I/O overlap**: it describes compute workloads with parallelizable portions. For I/O, consider concurrency levels and external system limits.

### 5.5. Do Not Confuse "Work Volume" with "Task Count"

One task processing 100 million elements may be hard to split evenly; 100 tasks processing one million elements each may split easily, yet each cross-process/network dispatch costs overhead. Input size, divisible fraction, exchange frequency, and result size matter more than **counting tasks alone**.

### 5.6. Little's Law and Queues

For a **stable** system in a suitable steady-state average regime, Little's law states:

\[
L=\lambda W,
\]

where \(L\) is the average number of items in the system, \(\lambda\) is the average completion/arrival rate in steady state, and \(W\) is the average time spent in the system.

For example, if a system steadily processes 100 requests/second and each request lives 0.2 seconds from entry to exit, there are on average about 20 requests in flight.

**Consequence:** waiting requests are not "free." If throughput is already capped, increasing in-flight count increases wait times, consumes extra RAM, and drives p99 latency upward. Little's law does not claim increasing concurrency increases throughput; it checks consistency among **concurrency level, rate, and time**.

## 6. Execution Models: Decision Map

Before diving into libraries, compare them in principle:

| Model | Common strengths | Costs / risks | Typically fits |
|---|---|---|---|
| **Sequential, synchronous** | Simple, minimal sync, easy to debug | No overlap of I/O waits | Small tools, short jobs, initial baselines |
| **Multiple OS threads** | Can overlap blocking I/O, easy data sharing | Races/locks/deadlocks, stack/scheduler overhead | Sync I/O clients, certain native computations |
| **Async event loop** | Many concurrent I/O waits without a thread per task | Blocking calls stall loop; needs async-compatible APIs | Network servers/clients, many sockets |
| **Multiple processes** | Separate address spaces; leverages multiple CPU cores with independent interpreters | Startup/IPC/serialization/memory overhead | CPU-bound, isolation, or batch computation |
| **Thread/process pool** | Reuses workers, bounds worker count | Queues can fill, pool contention | Many homogeneous tasks |
| **Pipeline/queue** | Separates CPU/I/O phases, backpressure, independent stage scaling | Adds buffers, state, and failure modes | ETL, media processing, event handling |
| **GPU/accelerator** | Data parallelism / specialized hardware | Transfer/batching/driver, contention | GPU-suited workloads |

**Note:** these are tendencies, not rigid rules that "async is always best for networking" or "processes are always fastest for CPU." Runtimes, native libraries, data structures, and external limits can invert choices.

### 6.1. When Sequential Is the Right Choice

If only three small files need reading once at startup, pool creation and error management can take longer than the work itself. A simple function:

~~~python
def compute_total(items: list[int]) -> int:
    return sum(items)
~~~

directly expresses intent. There is no need to spawn a separate process to add a few numbers unless specific scaling or isolation requirements exist.

**Starting with a sequential baseline** lets you measure the true benefit of a more complex model later.

### 6.2. One Task Can Contain Steps of Different Natures

An API handling file uploads might:

1. Wait for bytes arriving over the network → I/O-bound.
2. Decompress → potentially CPU-bound.
3. Run OCR or an ML model → potentially CPU/GPU-bound.
4. Save results to the DB → I/O-bound.
5. Return response → I/O-bound.

Choosing an **event loop at the HTTP layer** and a **process pool at the compute phase** is not contradictory: each model is placed at the boundary of its work type.

## 7. Threads: Appropriate When Overlapping Blocking I/O

### 7.1. What Is a Blocking Call?

A **blocking call** holds the calling thread unable to continue until an event/result or timeout occurs. For example, a synchronous HTTP call waits on a socket/response; the OS may put the waiting thread to sleep during that interval.

If a program has only one thread doing everything sequentially, wait time prevents **the entire main flow** from accepting new work. Using multiple threads allows other requests to progress.

### 7.2. `ThreadPoolExecutor` for Waiting Tasks

~~~python
from concurrent.futures import ThreadPoolExecutor
import time


def fetch_simulated(item_id: int) -> tuple[int, str]:
    # Simulates I/O only: sleep yields CPU while waiting.
    time.sleep(0.2)
    return item_id, f"data-{item_id}"


def run_in_threads(ids: list[int]) -> list[tuple[int, str]]:
    with ThreadPoolExecutor(max_workers=5) as pool:
        # map returns results in input order; tasks can overlap.
        return list(pool.map(fetch_simulated, ids))


if __name__ == "__main__":
    result = run_in_threads(list(range(10)))
    assert len(result) == 10
    print(result[:2])
~~~

With 10 tasks sleeping 0.2 seconds and 5 workers, the **ideal lower bound in wait batches** is about two batches, i.e., close to 0.4 seconds plus overhead, rather than ~2 seconds sequentially. This is **not a real network benchmark**; `sleep` simulates waiting without generating server load, rate limits, or data transfer.

### 7.3. Why Not Increase Threads Without Limit?

Every thread carries management overhead, stack memory, scheduling, context switches, lock contention, and memory pressure. Creating one thread per unbounded request under heavy load can exhaust resources.

A pool caps workers, yet **does not automatically bound queued jobs if the submitter has no backpressure**. Monitor queue depth and limit submitted or stored jobs, not just `max_workers`.

### 7.4. Threads Share RAM So State Must Be Controlled

~~~python
shared_results: list[str] = []


def worker(value: str) -> None:
    shared_results.append(value)
~~~

Having multiple threads see the same list makes data sharing convenient, yet do not assume every compound list operation is safe. If results require **deterministic order** or atomic read–check–write, design ownership, locks, queues, or return values via futures to avoid timing dependence.

One approach to reduce mutable sharing is having **each worker return a value**, and the main thread collect results from futures under clear rules.

### 7.5. Threads Work for Networking Only If Libraries Are Thread-Safe

An HTTP client, database connection, or session object may **not be safe for concurrent use across threads**. Multiple workers sharing an object is not guaranteed correct just because Python lets them reference it.

Read the library's contract: can one connection be used multithreaded? Do you need a pool where each thread borrows its own lease? Is there a DB connection limit? Can a response stream be read after the worker returns the connection?

## 8. The GIL and CPU-Bound Python: Truths and Exceptions

### 8.1. Global Interpreter Lock in Traditional CPython

In **CPython with a GIL** (a common configuration), the GIL restricts multiple threads from simultaneously executing **Python bytecode** inside one interpreter at the same instant. Consequently, two threads running pure-Python CPU-bound loops typically **do not utilize two cores simultaneously for bytecode**; sometimes they run slower due to overhead.

CPU-bound example:

~~~python
def count_matches(limit: int) -> int:
    count = 0
    for value in range(limit):
        if value % 7 == 0 and value % 11 == 0:
            count += 1
    return count


assert count_matches(100) == 2
~~~

Running two independent calls to this function via threads on a GIL-enabled CPython runtime is **not** a default way to double Python compute speed. You need not benchmark just to confirm the principle, though real measurement remains essential when optimizing.

### 8.2. The GIL Does Not Mean Threads Are Useless

The GIL can be released while a thread waits for I/O or inside certain native libraries that release the GIL while working. Thus:

- Threads remain useful for **overlapping I/O waits**.
- Certain native/extension operations can compute in parallel.
- Numerical libraries may maintain their own internal thread pools.
- Performance must be measured on the actual library and configuration.

Do not take "Python has a GIL" to mean no multithreaded Python application ever gets parallelism.

### 8.3. Do Not Apply CPython Conclusions to Every Runtime

Some Python implementations or configurations have different threading models. Modern CPython also includes **free-threaded** build/runtime configurations when built and run appropriately. Therefore:

**Identify the version, build, implementation, and library characteristics** before asserting whether a piece of Python code can run bytecode in parallel. Examples here use GIL-enabled CPython as a **common baseline to understand tradeoffs**, not an immutable law across all Python eras.

### 8.4. The GIL Does Not Replace Locks for Business Invariants

Code like:

~~~python
if stock["P01"] >= 1:
    stock["P01"] -= 1
    confirm_order()
~~~

has multiple logical steps. Do not cite the GIL to skip state control, because interleaving, I/O, callbacks, or switching runtimes can occur between steps. In particular, when multiple **processes** and **servers** write to a database, a single interpreter's GIL offers zero protection for shared data.

### 8.5. Native Libraries Also Have Parallelism Limits

If NumPy or a native library uses internal multithreading for large operations, and the application spawns multiple workers executing that same operation, total native threads can exceed effective cores. The result is **oversubscription**, CPU contention, cache thrashing, and memory bandwidth saturation.

Before adding external processes/threads, inspect whether the library uses **internal parallelism** and how to bound internal thread pools.

## 9. Processes: Multiple Interpreters/Address Spaces for CPU Work

### 9.1. Why Do Processes Fit CPU-Bound Work in GIL-Enabled CPython?

Each worker process usually has its own interpreter and address space; if the OS provides multiple physical CPU cores, workers can execute CPU-bound code **truly in parallel** without sharing one interpreter's GIL.

**Tradeoff:** spawning processes costs time/memory, and passing arguments/results across process boundaries requires IPC or serialization. For tasks that are too small, overhead can outweigh CPU savings.

### 9.2. `ProcessPoolExecutor`

~~~python
from concurrent.futures import ProcessPoolExecutor


def count_matches(limit: int) -> int:
    count = 0
    for value in range(limit):
        if value % 7 == 0 and value % 11 == 0:
            count += 1
    return count


def run_cpu_jobs(limits: list[int]) -> list[int]:
    with ProcessPoolExecutor(max_workers=4) as pool:
        return list(pool.map(count_matches, limits))


if __name__ == "__main__":
    workloads = [1_000_000, 1_500_000, 2_000_000, 2_500_000]
    results = run_cpu_jobs(workloads)
    print(results)
~~~

**Practical condition:** the example is structured as a script with an `if __name__ == "__main__":` guard so worker processes can initialize safely under spawn/forkserver mechanisms. In notebooks, REPLs, or packaged apps, function importability and multiprocessing configuration may need extra care. Do not assume all operating systems share the same process-creation method.

### 9.3. Serialization Cost

Arguments and results sent across a process boundary may need serialization/deserialization (such as pickle in many Python multiprocessing APIs). If a task only adds ten numbers yet must transfer a several-hundred-megabyte data structure, transfer can cost more than the computation.

Not all object types can be sent through a process pool. Closures, socket/file handles, locks, or library-created objects may be unpicklable or meaningless when copied to another process.

### 9.4. Sizing Tasks Sufficiently Large (*Task Granularity*)

Creating 1 million tasks each performing one addition creates massive scheduling, queueing, and IPC overhead. A usually better strategy:

1. Split the input into sufficiently large chunks.
2. Each process handles many elements contiguously.
3. Return a **compact result** such as a sum or summary statistic.
4. Merge results in the coordinator.

Example:

~~~python
def count_multiples_in_range(bounds: tuple[int, int]) -> int:
    start, stop = bounds
    return sum(1 for n in range(start, stop) if n % 7 == 0)


def chunks(start: int, stop: int, chunk_size: int):
    for left in range(start, stop, chunk_size):
        yield left, min(left + chunk_size, stop)


if __name__ == "__main__":
    from concurrent.futures import ProcessPoolExecutor

    ranges = list(chunks(0, 1_000_000, 100_000))
    with ProcessPoolExecutor(max_workers=4) as pool:
        total = sum(pool.map(count_multiples_in_range, ranges))

    assert total == (1_000_000 - 1) // 7 + 1
~~~

Here each worker receives a small pair of integers, processes 100,000 elements in-process, and returns one integer: **IPC input/output is tiny relative to the computation**.

### 9.5. Processes Do Not Automatically Solve Concurrency Correctness

If multiple processes write to the same file or DB table, they can still cause **race conditions on shared data sources**. Process memory isolation does not protect resources outside the process.

Moreover, a process pool needs timeout, cancellation, crash recovery policies, and clarity on whether a failing task already produced side effects. **Retrying pure read/compute tasks** is usually far simpler than retrying payment or balance updates.

## 10. Async Event Loops: Overlapping Waits Without a Thread Per Request

**Asynchronous programming** uses a model where tasks can **intentionally suspend** while waiting on a condition or I/O, allowing an event loop to run other tasks. It is especially effective when managing **many sockets or connections** that spend most of their time waiting.

### 10.1. `async def` Creates a Coroutine, Does Not Run It in Parallel Automatically

~~~python
import asyncio


async def delayed_value(name: str, seconds: float) -> str:
    await asyncio.sleep(seconds)
    return f"{name}:done"


async def main() -> None:
    values = await asyncio.gather(
        delayed_value("A", 0.2),
        delayed_value("B", 0.2),
        delayed_value("C", 0.2),
    )
    print(values)


if __name__ == "__main__":
    asyncio.run(main())
~~~

Calling a function defined with `async def` returns a coroutine object. `await asyncio.gather(...)` schedules the coroutines to advance concurrently inside the event loop; `asyncio.sleep` suspends the coroutine without blocking the entire loop thread.

Ideally, the three 0.2-second sleeps **overlap**, so wall-clock time is near 0.2 seconds plus overhead rather than 0.6 seconds. This is a **wait simulation**, not a real HTTP benchmark.

### 10.2. Coroutines Are Not Automatic Background Threads

~~~python
async def work() -> int:
    return 42


async def example() -> None:
    result = work()          # Only creates a coroutine object.
    number = await result    # Now the coroutine runs on the event loop.
    assert number == 42
~~~

If you call `work()` and ignore the coroutine without awaiting or scheduling it, the function body may **never execute**, and the runtime may warn about an unawaited coroutine.

With `asyncio.create_task(...)`, the coroutine is scheduled for the loop to run. Yet a task needs an **owner** to track, await its result, or cancel it appropriately; never spawn tasks and forget about errors or lifecycles.

### 10.3. Real I/O Needs Suitable Async APIs

An HTTP client with `await client.get(url)` only helps if the library itself integrates with the event loop and does not block the loop while waiting for I/O. You cannot just change `def` to `async def` and make every synchronous library non-blocking.

Some frameworks support running blocking I/O in a thread pool; in that case the application needs to know the thread count, pool limits, timeouts, and thread-safety properties of the underlying client.

### 10.4. Why Does Async Fit Many Sockets?

In event-driven async I/O, the kernel/runtime notifies when a socket is ready to read/write or when an I/O operation completes. The event loop does not have to keep a separate blocked thread per connection; it switches tasks on events.

This can lower thread overhead when holding many mostly idle connections. Still, every connection/task needs file descriptors, buffers, state, and memory; external servers still enforce connection limits.

### 10.5. Async Does Not Make CPU-Bound Code Multi-Core

~~~python
async def compute_bad(n: int) -> int:
    # No await inside the computation loop.
    total = 0
    for i in range(n):
        total += i * i
    return total
~~~

Despite `async def`, this CPU-bound snippet never yields control during the loop. Running on a single-threaded event loop, it can **monopolize the loop**, preventing other I/O coroutines from resuming on time.

Inserting `await asyncio.sleep(0)` in a few places yields **scheduling control**, yet **creates no extra CPU cores** and can slow total CPU work due to overhead. For heavy CPU-bound tasks, consider processes/native extensions/accelerators according to real conditions.

### 10.6. Async and Threads Are Different Ways to Overlap Waits

| Aspect | Threads + blocking I/O | Async coroutines + non-blocking I/O |
|---|---|---|
| Unit serving multiple tasks | Multiple OS threads | Multiple coroutines on a loop |
| Waiting for I/O | Thread can block/sleep; OS runs another thread | Coroutine awaits; loop runs another task |
| Context switch point | OS/runtime schedules, can happen in many places | Usually at explicit await/callback points, though runtime/OS effects apply |
| Suitable libraries | Blocking APIs, thread-safe clients | Async-compatible APIs |
| Overhead | Thread stacks/scheduler/locks | Coroutine state, event loop, descriptors/buffers |
| Shared memory | Yes, needs synchronization | Yes, still must protect invariants across awaits |
| CPU-heavy Python on GIL interpreter | Do not expect bytecode scaling across cores | Do not expect bytecode scaling across cores |
| Hard parts | Races, locks, deadlocks, pool limits | Blocking the loop, task lifecycles, cancellation, unawaited work |

There is no single connection-count threshold applying to every system for "when to switch to async." Measuring load and operational skill also matter.

## 11. Blocking the Event Loop: Small Mistake, Huge Impact

### 11.1. `time.sleep` vs. `asyncio.sleep`

~~~python
import asyncio
import time


async def bad_wait() -> None:
    time.sleep(0.2)          # Blocks the thread running the event loop.


async def good_wait() -> None:
    await asyncio.sleep(0.2) # Yields the loop so other tasks can progress.
~~~

In a single-threaded event loop, calling `bad_wait` among multiple tasks can prevent **other tasks from running** until the sleep ends. Meanwhile `good_wait` allows overlapping waits.

What matters is **whether the call blocks**, not just the function signature.

### 11.2. Blocking HTTP/DB Calls in Async Functions

~~~python
# Pseudocode:
async def bad_handler():
    response = blocking_http_client.get("https://example.test/data")
    return response.text
~~~

If `get` is blocking and runs on the event loop thread, that request can stall the loop from serving other tasks while waiting.

Options to consider:

- Use a true **async HTTP client** with await/timeouts.
- Offload the blocking call to a **bounded thread pool**.
- If computation is heavy, move it to a **process pool** or dedicated worker.
- Review connection counts/timeouts/retry conditions; do not increase unboundedly.

### 11.3. Offloading a Blocking Function to a Thread

~~~python
import asyncio
import time


def blocking_lookup(item_id: int) -> str:
    time.sleep(0.2)          # Represents a blocking I/O library.
    return f"item-{item_id}"


async def main() -> None:
    values = await asyncio.gather(
        asyncio.to_thread(blocking_lookup, 1),
        asyncio.to_thread(blocking_lookup, 2),
    )
    print(values)


if __name__ == "__main__":
    asyncio.run(main())
~~~

`asyncio.to_thread` runs a synchronous function in a thread of an appropriate executor instead of blocking the loop. It suits many **blocking I/O** tasks; for CPU-bound Python in GIL-enabled CPython, it is not a default way to boost multi-core performance.

**Crucial limitation:** cancelling the coroutine awaiting `to_thread` does not necessarily stop the synchronous function already running in the thread immediately. If the function holds a connection or writes to a DB, you need timeout/cancellation policies and proper resource ownership—never assume cancelling `await` erases side effects.

### 11.4. Offloading Does Not Mean Infinite Scaling

Even if the event loop is unblocked, an oversized thread pool can exhaust RAM and hog DB connections; an oversized process pool can oversubscribe CPUs. You must control **the width of every layer**: requests, running tasks, pools, DB connections, queues, and API rate limits.

## 12. Bounded Concurrency: Overlap Enough Without Flooding Resources

If you have 100,000 URLs, do not automatically open 100,000 HTTP connections and spawn 100,000 tasks at once. Beyond OS/file descriptor limits, the server may enforce rate limits and application memory can spike sharply.

### 12.1. Semaphore Limits Active Operations

~~~python
import asyncio


async def fetch_simulated(
    item_id: int,
    semaphore: asyncio.Semaphore,
) -> tuple[int, str]:
    async with semaphore:
        await asyncio.sleep(0.1)  # Simulates I/O.
        return item_id, "ok"


async def main() -> None:
    semaphore = asyncio.Semaphore(3)
    results = await asyncio.gather(
        *(fetch_simulated(i, semaphore) for i in range(10))
    )
    print(len(results))


if __name__ == "__main__":
    asyncio.run(main())
~~~

`Semaphore(3)` allows at most three tasks inside the **protected region** concurrently within that loop and semaphore scope. It does not limit how many coroutines are created inside `gather`; the example still creates 10 jobs. For millions of items, you need **a producer/consumer with a bounded queue and finite workers** or batched job submission.

### 12.2. A Semaphore Is Not a Complete Rate Limiter

Limiting to "at most 3 in-flight requests" differs from "at most 3 requests per second." A semaphore bounds concurrent operations, yet if each request finishes in 10 ms, it can permit very many requests per second.

If an API has a 100 requests/minute quota, you need a **rate limiter** based on time/tokens/permits per contract. You may need to combine:

- Concurrency limits to protect connection counts.
- Rate limits to obey provider policies.
- Retries/backoff for transient errors.
- Request timeouts.
- Queue bounds to prevent unbounded accumulation.

### 12.3. Bounded Queues and Fixed Workers

~~~python
import asyncio


async def worker(
    queue: asyncio.Queue[int],
    results: list[int],
) -> None:
    while True:
        item = await queue.get()
        try:
            # Simulated I/O; in real problems might await client.get(...).
            await asyncio.sleep(0.01)
            results.append(item * 2)
        finally:
            queue.task_done()


async def run_pipeline(items: range) -> list[int]:
    queue: asyncio.Queue[int] = asyncio.Queue(maxsize=20)
    results: list[int] = []
    workers = [asyncio.create_task(worker(queue, results)) for _ in range(4)]

    try:
        for item in items:
            await queue.put(item)       # Waits if queue is full.
        await queue.join()              # Waits until all items get task_done.
    finally:
        for task in workers:
            task.cancel()
        await asyncio.gather(*workers, return_exceptions=True)

    return results


if __name__ == "__main__":
    data = asyncio.run(run_pipeline(range(100)))
    assert sorted(data) == [x * 2 for x in range(100)]
~~~

This pattern uses **a producer generating work, four workers processing, and a queue holding at most 20 pending items**. `await queue.put(...)` waits when the queue is full, so the producer cannot grow the queue backlog infinitely.

Note its limitations clearly:

- `results.append(...)` in the example runs on a single-threaded event loop and appends only after an await, without requiring output order to match input order; results are checked via `sorted`.
- If a worker throws an error, this simple template **does not automatically propagate errors back to the producer** and may mark `task_done` without saving a result. Production code needs centralized supervision/error handling, bounded retries, and failure policies.
- Cancellation/timeouts occurring mid-processing may require **requeue/ack** mechanisms; `task_done` only states an item was marked finished per the queue API, not that business effects succeeded.
- `queue.maxsize` bounds **items waiting in the queue**, not total objects already loaded in `items` or results stored in a list.
- If tasks hit real DB/networks, dependency pools and quotas are still needed.

### 12.4. Backpressure Signals "Receiver Cannot Keep Up"

**Backpressure** slows down or pauses the work producer when downstream cannot keep pace. It is not just "having a queue": an unbounded queue can mask overload briefly and then cause OOM.

~~~text
Producer → [bounded queue] → workers → DB/API
             ▲        │
             └─ full ─┘
        producer must wait/throttle
~~~

Distributed systems also need mechanisms like returning HTTP 429/503, adjusting consumer rates, capping unacknowledged messages, durable job persistence, or dead-letter queues per contract.

### 12.5. Why Timeouts Are Part of Model Selection

An I/O task waiting indefinitely can occupy connections, semaphore permits, memory, and worker slots indefinitely. When designing I/O-bound flows, specify:

- Connection timeout, read timeout, total request deadline.
- Should expired tasks retry or fail?
- Does cancelling the operation guarantee closing connections / releasing semaphores?
- What side effects may already have executed before timeout?
- Can retries cause **duplicate business effects**?

Async keeps waiting operations off the CPU, **it does not automatically make infinitely hanging requests harmless**.

## 13. Multi-Stage Pipelines: Choosing Different Models Per Phase

A system reading images from object storage, transforming them, and writing metadata to a DB can have three phases with distinct bottlenecks:

~~~text
                 I/O-bound               CPU-bound                 I/O-bound
     ┌──────────────────┐    ┌────────────────────────┐    ┌─────────────────┐
     │ Download images  ├───>│ Decode/transform/image │───>│ Persist results │
     │ async / I/O pool │    │ process/native workers │    │ async / DB pool │
     └──────────────────┘    └────────────────────────┘    └─────────────────┘
                Queue A, bounded           Queue B, bounded
~~~

Instead of forcing one model across the whole program, you can use:

- **Async** to handle many concurrent network waits.
- **Process pool** for pure-Python CPU-bound work or native workers when beneficial.
- **Async DB client or blocking I/O thread pool** to persist data.
- **Bounded queues** so the downloader does not pile 10 GB of images in RAM when CPU workers fall behind.
- **Durable staging or object store** when data is too large to keep fully in memory.

### 13.1. Pipeline Width Is Dictated by the Slowest Phase

If downloading supplies 200 images/sec while CPU transformation processes only 20 images/sec, queue A grows by about 180 images/sec if unbounded. Increasing downloaders does not raise final throughput; it just builds backlog faster.

Optimize the **bottleneck stage** or throttle upstream with backpressure. If the downstream DB only writes 10 images/sec, speeding up CPU to 100 images/sec **simply moves the bottleneck to the DB**.

### 13.2. Pipelines Can Improve Throughput Without Lowering Single-Item Latency

If an image takes 0.2 s to download, 0.5 s of CPU, and 0.1 s to save, single-image latency remains near 0.8 s (excluding queueing). Yet when stages overlap across many items with independent resources, the system can finish new images at intervals shorter than 0.8 s.

Do not confuse **pipeline throughput** with **single-item latency**; sometimes throughput rises while end-to-end latency increases due to queueing.

### 13.3. Memory Allocation Must Tie to Queue Capacity

If each decompressed image is a 20 MiB buffer and a queue holds up to 100 images, payloads alone can take ~2 GiB of memory (excluding overhead, copies, and active tasks). Calculate:

\[
M_{\mathrm{queue}}\approx Q\cdot B,
\]

where \(Q\) is items in the queue and \(B\) is average item size. When image sizes vary, bound by **total bytes**, not item count alone.

### 13.4. Large Data and IPC

Between two processes, sending large decompressed images can incur heavy serialization/copy costs. Ways to reduce cost:

- Pass **paths/file IDs** or object storage IDs instead of huge buffers.
- Use shared memory or memory-mapped files with clear ownership/synchronization contracts.
- Process a sufficiently large chunk inside the same worker before returning results.
- Return compact outputs such as checksums, statistics, or metadata.

None is free: shared memory increases race risks and reclamation duties; passing file IDs can add I/O; overly large chunks can skew worker balance.

### 13.5. Distribution via Queues Does Not Automatically Guarantee Exactly-Once

If a pipeline uses a message broker across machines, a consumer crashing after writing the DB but before acknowledging the message can cause redelivery. Many systems provide **at-least-once delivery** under standard configurations. Applications need **idempotency keys**, transactions/atomic checks, deduplication, or business compensation.

"Using many workers" does not automatically mean processing once; concurrency models and delivery semantics must be kept distinct.

## 14. Correctness Under Concurrency: Shared Data and Invariants

Choosing an execution model is not purely a speed problem. A faster program that **corrupts balances or stock counts** is a broken program.

### 14.1. Race Conditions: Results Depend on Interleaving

Suppose an account has a balance of 1,000 and two tasks both attempt to withdraw 700:

~~~text
Task A                          Task B
---------------------------     ---------------------------
Read balance = 1000             Read balance = 1000
Check >= 700: true              Check >= 700: true
Plan to write balance = 300     Plan to write balance = 300
Write balance = 300             Write balance = 300
Report withdrawal success       Report withdrawal success
~~~

The final balance 300 is non-negative, yet both transactions reported success for a total of 1,400 withdrawn. The **business invariant** was broken, even though each task's steps looked reasonable in isolation.

### 14.2. Locks Must Enclose the Entire State Transition

For data inside one process with threads sharing a lock:

~~~python
from threading import Lock


class InMemoryWallet:
    def __init__(self, initial: int) -> None:
        if type(initial) is not int or initial < 0:
            raise ValueError("initial must be a non-negative integer")
        self._balance = initial
        self._lock = Lock()

    def withdraw(self, amount: int) -> bool:
        if type(amount) is not int or amount <= 0:
            raise ValueError("amount must be a positive integer")

        with self._lock:
            if self._balance < amount:
                return False
            self._balance -= amount
            return True

    def balance(self) -> int:
        with self._lock:
            return self._balance


wallet = InMemoryWallet(1000)
assert wallet.withdraw(700)
assert not wallet.withdraw(700)
assert wallet.balance() == 300
~~~

The lock protects **read–check–write**, not just the write step. If every access to internal state goes through lock-protected APIs, it can preserve the invariant of **an instance within one process**.

However, `threading.Lock` does not protect two different **processes** or two servers writing to a database. For balances in a DB, you need transactions or appropriate atomic operations at the **shared source of truth**.

### 14.3. Thread-Safe Differs from Process-Safe and Distributed-Safe

| Scope level | Example state | Mechanisms typically considered |
|---|---|---|
| Inside one coroutine not sharing mutable state | Local variables in call | Task contract and lifecycle |
| Multiple coroutines in one event loop | Shared mutable dictionary | Do not await inside atomic steps, or use `asyncio.Lock` at scope |
| Multiple threads in same process | Shared objects/lists/counters | Threading locks, queues, appropriate atomic primitives |
| Multiple processes on same host | Shared memory/files | Multiprocessing synchronization or IPC design |
| Multiple processes/servers | Database, distributed cache | DB transactions, compare-and-swap, distributed protocols |
| Multiple external systems | Payments, email, brokers | Idempotency, event/transaction boundaries, reconciliation |

Do not apply a low-level primitive and claim it solves **every level**. An `asyncio.Lock` does not protect a DB row updated by two servers; a DB transaction does not protect a shared Python list mutated outside the DB.

### 14.4. Async Still Has Races Across `await` Points

In a single-threaded event loop, non-awaiting code typically runs until yielding control per coroutine semantics. Yet if an operation performs a read, an `await`, and then writes back, another task can interleave.

~~~python
import asyncio


async def unsafe_increment(state: dict[str, int]) -> None:
    observed = state["count"]
    await asyncio.sleep(0)    # Another task can run here.
    state["count"] = observed + 1


async def demo() -> None:
    state = {"count": 0}
    await asyncio.gather(
        unsafe_increment(state),
        unsafe_increment(state),
    )
    print(state["count"])      # Can be 1 instead of 2.


if __name__ == "__main__":
    asyncio.run(demo())
~~~

This illustrates a **lost update**; both coroutines can read 0 before writing 1. Correctness does not come from "async only has one thread."

If an atomic state transition is needed across an `await`, one option inside the same event loop is `asyncio.Lock`:

~~~python
async def safe_increment(
    state: dict[str, int],
    lock: asyncio.Lock,
) -> None:
    async with lock:
        observed = state["count"]
        await asyncio.sleep(0)
        state["count"] = observed + 1
~~~

Here two tasks sharing **the same lock** cannot enter the critical section simultaneously. Still, avoid holding a lock across long I/O operations unless necessary, and avoid deadlocks across multiple locks.

### 14.5. Partitioning Data by Owner Instead of Shared Locks

Another model uses **one owner processing all mutation messages**:

~~~text
Task A ──request/update──┐
Task B ──request/update──┼──> Queue ──> Single owner ──> State
Task C ──request/update──┘
~~~

If all updates pass through one owner sequentially, maintaining invariants can be simpler than multiple threads mutating objects. However, this creates a throughput limit on the owner; failures, backlogs, restarts, and durability (if messages represent important transactions) must be handled.

Actor/message passing helps when data ownership is clear, yet **does not automatically ensure correctness** if multiple owners update an external source or messages are processed repeatedly.

### 14.6. Deadlock, Starvation, Livelock

- **Deadlock:** two or more tasks wait for resources held by each other, making no progress.
- **Starvation:** a task waits excessively because resources/run slots keep going to other tasks.
- **Livelock:** tasks continuously change state/yield to each other without completing useful work.

Deadlock example via lock ordering:

~~~text
Thread A: lock X → waits for lock Y
Thread B: lock Y → waits for lock X
~~~

Countermeasures: consistent lock ordering, small lock regions, avoiding unexpected callbacks/I/O under locks, and timeouts/observability where appropriate. **Timeouts do not replace invariants**; they only provide an escape hatch and recovery opportunity.

## 15. Inter-Process Communication: Share Less, Exchange Explicitly

### 15.1. Objects Are Not Shared Just Because Names Match

~~~python
counter = 0
~~~

If two independent processes both create this `counter` variable, each process typically has its own state copy. One process incrementing `counter` does not change `counter` in the other process.

**Fork** can initialize a child process from a snapshot of parent state depending on the OS, yet both sides do not continue mutating the same ordinary Python object. With **spawn**, workers initialize via a different mechanism. Do not rely on startup details to exchange mutable state.

### 15.2. Process Pools Prefer Pure Tasks

A function like:

~~~python
def sum_squares(bounds: tuple[int, int]) -> int:
    start, stop = bounds
    return sum(i * i for i in range(start, stop))
~~~

receives small inputs and returns a compact result; **no mutable state sharing is needed**. This makes computation easy to split, retry, and test.

Conversely, a task needing to mutate a shared list continuously may require shared memory/locks or frequent IPC, wiping out parallel gains.

### 15.3. Inter-Process Queues and Messages

A producer/consumer model via `multiprocessing.Queue`:

~~~text
Coordinator process
    │ send job payload
    v
Inter-process queue
    │ deserialize / receive
    v
Worker process ──compute──> result queue / future
~~~

The advantage is a message contract that limits state sharing and clarifies result ownership. Drawbacks include serialization, copy/IPC, queue lifecycle, worker crashes, and payload size.

For large data, you can pass **references to data** (file IDs, offsets, shared memory handles), while adding contracts for access permissions, synchronization, and reclamation timing.

### 15.4. Shared Memory Reduces Copying Yet Does Not Remove Races

Two processes can access the same shared memory region via OS mechanisms and appropriate libraries. Avoiding buffer copies saves time/memory yet introduces requirements:

- Who creates, and who destroys/unlinks the shared memory region?
- Who may read or write, and in what format?
- When the writer modifies data, do readers see snapshots or partial updates?
- Are locks/semaphores/atomic version counters needed?
- If a process dies mid-way, how is state recovered?

Shared memory trades **copy cost** for **ownership and synchronization complexity**. Do not reach for it merely because every copy is assumed bad.

### 15.5. Shared Data in a Database

If both process A and process B process orders in a DB, independent Python variables will not prevent both from confirming the same order. You need a condition such as:

~~~sql
UPDATE orders
SET status = 'CONFIRMED'
WHERE order_id = :order_id
  AND status = 'PENDING';
~~~

Then check the **affected row count** inside the appropriate DB transaction/contract. If writing multiple tables, add a transaction ensuring consistency. A successful update does not automatically mean an email notification is sent only once; idempotency and event-delivery boundaries are still needed.

### 15.6. When to Separate Processes for Reliability Instead of Speed?

Reasons to choose separate processes include:

- Isolating unstable native libraries.
- Enforcing per-task-type memory/CPU limits via OS/containers.
- Restarting failed workers without stopping the request-receiving process.
- Running workloads with distinct lifetimes/secrets/privileges.
- Keeping CPU-heavy segments out of the HTTP event loop.

These reasons hold even on a single CPU core with **zero compute speedup**. Execution models are also decisions about **failure isolation and operations**.

## 16. Worker Count, CPU Quota, and Real Hardware Limits

### 16.1. "A 16-CPU Machine" May Not Give 16 Usable CPUs

A process inside a VM/container may see a logical CPU count different from its **actual allocated CPU quota**. For example, a host has 32 logical CPUs while a container is capped at ~2 CPUs equivalent, so running 16 CPU-bound processes can cause throttling and context switching rather than an 8× speedup.

Observe:

- CPU affinity/cpuset or scheduler rules.
- Cgroup CPU quota and throttling.
- VM vCPU count and hypervisor contention.
- Processors allowed for native libraries.
- Memory limits and NUMA topology.

**Optimal worker count cannot be inferred from `os.cpu_count()` alone** on all platforms.

### 16.2. Workers for CPU-Bound Tasks

An empirical starting point is setting CPU-bound workers near the **effective** CPU count usable by the workload, then measuring. Yet this is no universal formula:

- If tasks use heavy RAM/memory bandwidth, fewer workers may perform better.
- If each process spawns extra native threads, too many workers cause oversubscription.
- If CPU must remain for web servers/OS, do not consume the entire quota on batch workers.
- If tasks have notable I/O, optimal workers may exceed core count.
- If tasks are very short, pool/queue overhead can make sequential execution faster.

### 16.3. Workers for I/O-Bound Tasks

You may need **more in-flight requests than cores** because most are waiting. Suitable levels depend on:

- Client/pool max connections.
- External API quotas/rate limits.
- DB serving capacity.
- Memory per request and queue depth.
- Timeouts and tail latency under load.
- Retry side effects.

Either thread or async models require **effective limits** at these layers.

### 16.4. CPU Oversubscription

Suppose a server has 8 effective cores. A process pool creates 8 workers; each worker calls a numerical library that opens 8 native threads. The system can end up with dozens of worker threads competing for 8 cores.

Consequences can include:

- More CPU context switches.
- Worse cache locality.
- Memory bandwidth contention.
- Higher tail latency.
- Flat or reduced throughput.

You can tune **processes × native threads per process**, pinning, or chunking workloads. Optimal settings must be measured rather than assuming "more threads means faster."

### 16.5. False Sharing and Locality

In multi-core computation, workers updating distinct variables situated near each other in the same cache line can cause unnecessary **cache-coherence traffic** (*false sharing*). A program can also slow down from scattered RAM data, excessive random accesses, or remote NUMA accesses.

This is why **CPU-bound does not mean just adding cores solves it**. Data layout, chunking, and memory access patterns can have massive effects.

### 16.6. CPU-Bound Work Hurting Shared I/O Services

If an API uses one process/loop to serve requests, a long CPU-bound task holding the loop increases latency for requests merely trying to wait/receive data. You can:

- Move heavy CPU work to worker processes.
- Separate CPU-heavy services from request-handling APIs.
- Cap CPU jobs and prioritize fast responses.
- Use queues/batching to keep request paths from waiting too long.
- Measure to identify bottlenecks before adding workers.

Do not solve this by raising web processes/workers without limit: that can saturate DB pools and memory.

## 17. Error Handling, Cancellation, and Worker Lifecycles

Concurrency multiplies intermediate states: some tasks running, some finished, some failed, some not started. **Results must be collected and resources reclaimed** under a consistent contract.

### 17.1. Three Crucial Questions About a Future

For a `Future` or task:

1. Has the job completed yet?
2. If complete, what is the **return value or exception**?
3. If cancelled or timed out, has the work **truly stopped producing side effects**?

Never "fire and forget" without collecting results/exceptions.

### 17.2. `as_completed` Handles Ready Results First

~~~python
from concurrent.futures import ThreadPoolExecutor, as_completed


def square(value: int) -> int:
    return value * value


def main() -> None:
    with ThreadPoolExecutor(max_workers=3) as pool:
        futures = [pool.submit(square, i) for i in range(5)]
        results = [future.result() for future in as_completed(futures)]
    assert sorted(results) == [0, 1, 4, 9, 16]


if __name__ == "__main__":
    main()
~~~

`as_completed` yields futures in **completion order**, not necessarily input order. Calling `future.result()` re-raises worker exceptions in the caller; you need a policy if one worker fails while other tasks keep running.

### 17.3. Cancelling a Future Does Not Necessarily Stop a Running Task

In `concurrent.futures`, cancelling a future typically succeeds only if the task **has not started yet**. You cannot assume a thread inside a blocking API call stops immediately just because the caller timed out.

With processes, forcefully killing a worker can discard in-progress work and leave external side effects (such as a sent payment request). Distinguish **cancelling waiting for a result** from **cancelling the actual operation**.

### 17.4. Structured Concurrency

The idea of **structured concurrency**: child tasks have their lifecycles bound to a scope/owner, and when the scope exits, all child tasks must have their results collected or be cancelled/awaited per contract.

~~~python
import asyncio


async def fetch_simulated(i: int) -> str:
    await asyncio.sleep(0.01)
    return str(i)


async def main() -> None:
    async with asyncio.TaskGroup() as group:
        tasks = [
            group.create_task(fetch_simulated(i))
            for i in range(5)
        ]

    # Upon clean exit from TaskGroup, child tasks have completed.
    assert [task.result() for task in tasks] == ["0", "1", "2", "3", "4"]


if __name__ == "__main__":
    asyncio.run(main())
~~~

The example requires a Python version with `asyncio.TaskGroup`. When one task fails, `TaskGroup` cancels remaining tasks and raises a group error per contract; this must be handled when used in production.

### 17.5. Retries: Safe or Dangerous?

- **Pure tasks** summing immutable inputs: retries are usually straightforward without side effects.
- **HTTP GET** can be conditionally retried, yet still needs timeout/rate-limit/cache semantics.
- **DB writes, payments, emails, orders**: retries can repeat effects; require idempotency keys, transactions, or clear state machines.
- **Tasks producing output files**: specify temp files, atomic rename/commit, and recovery if the writer dies mid-way.

Async/threads/processes do not decide whether a retry is safe; **operation contracts and state** do.

### 17.6. Graceful Shutdown

When a service is asked to stop:

1. Stop accepting new work.
2. Give running tasks a chance to complete or cancel within a deadline.
3. Close/terminate connections; release semaphores/locks/leases.
4. Record state of jobs needing retry.
5. Collect exceptions and metrics on incomplete tasks.

A forgotten thread/process/task can keep holding resources after the request it served has ended. Lifecycles must be designed alongside the concurrency model.

### 17.7. Timeout Is Not Rollback

If a task sends a DB write and the caller times out, the external action may **already have committed** even though the caller received no response. Re-launching the job with a new ID can create duplicates. Check business state, use idempotency, or reconcile; never infer `timeout = operation never ran`.

## 18. I/O-Bound Is Not Only "Network Wait": DB, Disk, Pools, and Rate Limits

Two applications may both show low CPU yet require different solutions: one waits on HTTP responses, another waits on DB locks, and a third reads SSD files near bandwidth saturation.

### 18.1. HTTP Calls Over the Network

Time for an HTTP request can include:

~~~text
DNS lookup → TCP/TLS connection → send request → server queue
    → server processing → response transfer → JSON parse
~~~

The **network and server wait** parts can overlap across requests if client, server, and network permit. However:

- Opening a new connection per request can be costly; connection pooling helps.
- Servers may limit concurrent connections, requests/second, or body size.
- TLS and JSON parsing still consume CPU.
- Network bandwidth, flow control, and timeouts can become bottlenecks.
- Requests depending on a previous request's result **cannot be parallelized arbitrarily**.

A suitable async HTTP client can overlap many waits, yet **does not turn a slow server into a fast server**.

### 18.2. DB Connection Pools and Lock Waits

A DB query can be slow because:

1. An inefficient query plan performs heavy CPU/I/O inside the DB.
2. Missing indexes cause large table scans or slow storage reads.
3. It waits on locks held by other transactions.
4. The client waits for a connection from the pool.
5. Network RTT or large server queues add delay.
6. Serializing/deserializing large payloads takes time.

Simply raising client async concurrency can send even more concurrent requests to the DB, **increasing contention** and worsening p99.

### 18.3. Connection Pool Size Does Not Equal Request Count

Suppose the HTTP layer has 200 requests in flight while the DB pool has only 10 connections. At most about 10 requests can use DB connections simultaneously in a simple model; the rest wait, especially if transactions hold connections long.

Setting `max_workers=200` or creating 200 coroutines does not mean the DB executes 200 queries in parallel. Measure:

- Wait time to borrow a connection.
- Actual query execution time.
- Active/max connections used.
- Duration transactions hold locks.
- DB queue depth and server resources.

Increasing connection pools unboundedly does not speed up queries; it can starve the DB server of RAM/CPU.

### 18.4. Disk I/O and Page Cache

File reads may be served from the **RAM page cache** or from the storage device; the two have different costs. On SSD/NVMe, concurrent I/O can increase throughput up to an effective queue depth, yet spawning 10,000 tasks reading the same drive will not scale throughput infinitely.

Some languages/runtimes do not provide **truly non-blocking async file I/O** for all file types across all OSes. An `async_read_file` library may use a background thread pool rather than the same socket event-loop mechanism. Know your library and platform.

### 18.5. Sequential I/O Due to Data Dependencies

If step B requires an ID returned by step A:

~~~text
A: create_order() ── returns order_id ──> B: submit_payment(order_id)
~~~

you cannot run B independently of A just for parallelism while preserving the spec. You can overlap **independent orders**, while keeping **dependencies within each order**.

### 18.6. Caching and Batching Can Matter More Than Concurrency

If a server is slow due to repeated DB queries, valid caching policies or batching queries can reduce work more effectively than adding workers.

For example, instead of processing 100 items with 100 separate queries, one batch query reduces round-trips. Yet consider:

- Batch/SQL size limits.
- Stale data and cache invalidation.
- Access permissions / tenant isolation.
- Partial error reporting.
- Memory footprint of batch results.

**Optimizing the execution model does not replace reducing total work done.**

### 18.7. I/O Does Not Mean Side Effects Can Be Retried Arbitrarily

A task waiting on a response from a bank or order service may **have already succeeded on the server** before the client timed out. Blind retries can cause duplicate charges. Choosing async or threads only changes how the program **waits**; it does not alter external transaction semantics.

## 19. Measurement and Diagnosis: Evidence Before Optimization

Choosing a good model depends on observation: which CPU core is busy, which thread is waiting, which request sits in a queue, and which dependency has high p99.

### 19.1. A Multi-Layer Measurement Model

~~~text
Client observed latency
├─ Network to server
├─ Admission / queue / rate limiter
├─ Application execution
│  ├─ CPU compute/serialization
│  ├─ Wait for lock/semaphore
│  ├─ Wait for pool/worker
│  ├─ DB/network/storage calls
│  └─ Result handling
└─ Response transfer
~~~

Do not label a request "CPU-bound" merely because total latency is high, or "I/O-bound" merely because one process's CPU is low. Low CPU may mean tasks are waiting on mutexes, pools, scheduler quotas, or offloaded elsewhere.

### 19.2. Comparing `perf_counter` with `process_time`

In Python:

~~~python
import time


def measure_one(callable_fn):
    wall_start = time.perf_counter()
    cpu_start = time.process_time()

    result = callable_fn()

    wall_seconds = time.perf_counter() - wall_start
    cpu_seconds = time.process_time() - cpu_start
    return result, wall_seconds, cpu_seconds
~~~

`time.perf_counter()` measures elapsed real time at suitable resolution. `time.process_time()` measures CPU time of **the current process**, excluding sleep time; if the workload spawns child processes, child CPU time is **not automatically added** to the parent's metric.

With multiple workers, collect per-process/per-thread metrics or host/container metrics. Never judge multi-worker CPU usage from a coordinator's `process_time` alone.

### 19.3. Simulated Wait Experiment

~~~python
import time
from concurrent.futures import ThreadPoolExecutor


def simulated_wait(_: int) -> None:
    time.sleep(0.05)


def sequential(n: int) -> None:
    for i in range(n):
        simulated_wait(i)


def threaded(n: int) -> None:
    with ThreadPoolExecutor(max_workers=5) as pool:
        list(pool.map(simulated_wait, range(n)))


if __name__ == "__main__":
    start = time.perf_counter()
    sequential(20)
    sequential_wall = time.perf_counter() - start

    start = time.perf_counter()
    threaded(20)
    threaded_wall = time.perf_counter() - start

    print("Sequential:", round(sequential_wall, 3))
    print("Threaded:", round(threaded_wall, 3))
~~~

This is an **illustrative experiment** for overlapping waits. Do not treat `sleep` timings as real HTTP/DB benchmarks; there is no connection setup, rate limiting, result parsing, contention, or errors. Measured time varies by scheduler/machine.

### 19.4. CPU-Bound Experiments Must Avoid Confounders

A sound experiment should:

- Execute the same **total amount of work** across models.
- Never accidentally call a faster function or process fewer inputs in the parallel version.
- Include pool initialization/serialization when part of real workloads.
- Pin process/thread counts and effective CPU quotas.
- Measure multiple runs, warming up when appropriate.
- Verify result correctness.
- Report medians/percentiles and variance, not only the best single run.
- Watch memory/CPU/IPC/network, not only wall-clock time.

For instance, a process pool handling four independent chunks may run fast on a multi-core host, yet offers no speedup on a 1-core-limited machine or when tasks are tiny.

### 19.5. CPU Profilers vs. Tracing

- **CPU profiler:** shows where code consumes actual CPU and which functions/native calls take time.
- **Wall-clock tracing:** shows what requests are waiting on, including I/O spans and queues.
- **Memory profiler:** reveals allocations, object retention, large buffers, and queue growth.
- **Lock contention metrics:** measure wait and hold times for mutexes/semaphores.
- **Database tracing/slow query logs:** separate query execution from pool waits.
- **Network diagnostics:** RTT, reconnects, packet loss, bandwidth, or timeouts.
- **OS scheduling/CPU metrics:** reveal throttling, runnable queues, and per-core usage.

Seeing few CPU profiler samples inside `await client.get(...)` can be **accurate**, because the task is waiting; wall-time tracing is needed to expose that delay.

### 19.6. p95/p99 Often Matter More Than Averages

In a server handling 1,000 requests, 990 may take 20 ms while 10 take 5 seconds. The mean hides the experience of the tail group; p99/p99.9 capture long-wait risks.

Raising concurrency can maintain high throughput while inflating **tail latency** as queues saturate. Clarify whether the SLO targets throughput, mean latency, p99, deadlines, or batch makespan.

### 19.7. Diagnosing from Symptoms

| Observation | Initial hypothesis | Next measurement step |
|---|---|---|
| 1 core nearly saturated, many Python workers waiting | Python CPU + GIL/serial work | CPU profiler, runtime config, native threads |
| 8 cores all busy, throughput insufficient | CPU-bound divisible further / slow algorithm | Profile, Amdahl, memory/bandwidth |
| Low CPU, high DB pool wait | Pool or DB saturation | Pool metrics, query latency, DB locks |
| Async server p99 spikes during compute | Blocking CPU in event loop | Event loop lag, CPU profile, offload |
| Process pool slow despite multiple cores | Serialization/startup/chunks too small | IPC bytes, startup time, task granularity |
| Worker count rises, CPU throttling rises | Quota/container oversubscription | Cgroup throttle metrics, CPU limits |
| Queue length grows continuously | Arrival > service capacity | Ingress rate, worker service rate, backlog |
| RAM grows with concurrency | Too many in-flight tasks/buffers | Heap/queue sizes, result retention |
| DB timeouts spike after increasing async tasks | Downstream overload | DB concurrent queries, lock waits, rate limits |
| Wrong results when increasing workers | Races/aliasing/missing transactions | Invariants, concurrency tests, audit |

### 19.8. Never Optimize a Metric by Making the System Incorrect

If throughput rises by skipping balance checks or not awaiting transaction commits, benchmarks look "pretty" while the system is broken. Every optimization must preserve **input–output specs, invariants, error handling, and side effects**. Correctness is a prerequisite before comparing performance.

## 20. Decision Process for Execution Models

Decisions should come from sequential questions rather than guessing by framework name.

### 20.1. Step 1 — Split the Task into Phases

For each phase, record:

- Input/output and data volume.
- CPU time and wall time.
- Waiting on network/DB/file/lock vs. actual computation?
- Which phases can run independently of which others?
- Which parts contain side effects unsafe for blind retries?

If CPU profiling shows low usage yet requests are slow, check **I/O, queues, and lock waits** before spinning up a process pool.

### 20.2. Step 2 — Identify What to Optimize

- **Single-request latency:** parallelize independent branches, shorten the critical path, shrink queues.
- **Throughput under load:** overlap I/O, process multiple jobs concurrently up to resource limits.
- **Batch makespan:** expand parallel CPU stages/chunking when gains > overhead.
- **RAM/CPU budget:** cap in-flight work, control pools and memory buffers.
- **Correctness under retries:** transactions, idempotency, and state ownership.

Do not pick worker counts without knowing whether the goal is **fast responsiveness** or **finishing high volume**.

### 20.3. Step 3 — Pick a Simple Baseline

A task with light work or mostly sequential flow should start with a straightforward, verifiable version. Benchmarking the baseline tells you whether complex improvements actually pay off.

### 20.4. Step 4 — If Mostly Waiting on I/O

Consider in order:

1. Batching/caching/reducing round-trips first.
2. Overlapping **independent** requests.
3. Using a thread pool if libraries only offer suitable, thread-safe blocking APIs.
4. Using async if many I/O tasks fit the async ecosystem.
5. Setting concurrency limits, timeouts, retries/backoff, and backpressure.
6. Measuring external DB/API quotas and downstream saturation.

Never use `async def` to wrap blocking calls and pretend they became non-blocking.

### 20.5. Step 5 — If Mostly Computing on CPU

Consider in order:

1. Improving algorithms, avoiding recomputation, or using vectorization/native libraries.
2. Checking what can split independently vs. serial portions.
3. Utilizing cores via process pools or native threads when supported by the runtime.
4. Sizing chunks large enough to minimize serialization/IPC.
5. Checking effective core counts/quotas, memory bandwidth, and internal library threads.
6. Measuring scaling across 1, 2, 4, 8 workers; stop adding workers when gains cease.

**A process pool does not turn a quadratic algorithm linear.** If an algorithm does \(\Theta(n^2)\) work, splitting across \(P\) workers can ideally approach \(\Theta(n^2/P)\), yet total work remains large and serial/transfer costs are added.

### 20.6. Step 6 — If Phases Have Mixed Natures

Design a pipeline:

- Async/threaded I/O ingest.
- CPU transformation on suitable workers.
- I/O persistence via an appropriate DB client/pool.
- Bounded queues and memory budgets.
- Contracts for worker failures, requeues, retries, and duplicates.
- Monitoring per-stage throughput to see where bottlenecks move.

### 20.7. Step 7 — If Mutable Data Must Be Shared

Ask further:

- Can this switch to immutable data transfer / message passing?
- If in-process: do locks protect **the entire invariant**?
- If multi-process: what are the overhead and ownership of shared memory/queues?
- If multi-machine: how are DB transactions, distributed state, leases, and idempotency handled?
- If data is huge: are copies or views/shared buffers more appropriate?

Avoiding sharing can **simplify reasoning**, sometimes even speeding execution by cutting lock contention despite copying some data.

### 20.8. Step 8 — Verify Before Scaling Out

Using identical data and conditions, measure:

- Correctness and count of successful side effects.
- CPU/RAM/worker utilization.
- p50/p95/p99 latency, throughput, queue depth.
- Pool wait, DB/HTTP error rates, timeouts.
- Scaling efficiency and overhead.
- Stability across repeated runs.

When workload or infrastructure changes, **execution model choices may need to change accordingly**.

### 20.9. Practical Decision Tree

~~~text
Does work need to run repeatedly / at scale?
         |
         v
Have you measured where wall-clock and CPU go?
  | no → baseline and measure
  v
Is I/O waiting dominant?
  | yes
  +--> Independent requests? → overlap via async or threads
  |                            + cap connections/rate/queue
  |
  | no: primarily CPU
  +--> Can it split into independent parts?
         | no → optimize algorithm/serial bottleneck
         | yes
         v
       Do effective CPU cores, runtime, and overhead fit?
         | yes → process pool/native parallelism, measure scaling
         | no  → keep sequential or re-batch/re-chunk
         
If both CPU and I/O → split pipeline/hybrid with backpressure.
If shared state → design immutability and sync at source of truth.
~~~

**This is a decision process, not a rigid rulebook.** A workload can have multiple bottlenecks, optimizing one only to shift the limit elsewhere.

## 21. Integrated Scenarios: Choosing Models for Real Applications

No single model fits every application. Four scenarios below force examining **goals, bottlenecks, shared data, and failure boundaries** before deciding.

### 21.1. API Service Aggregating Three External Services

**Problem:** An endpoint receives a request and must call three independent APIs to aggregate data. Each API usually takes 100–400 ms; JSON CPU work is only a few milliseconds.

**Analysis:**

- Most request time is spent **waiting on the network**.
- Three independent calls can **overlap wait times**.
- Sequential latency is near the sum of all three APIs; concurrent execution can approach the slowest API plus overhead and merge steps, absent limits/dependencies.
- If each API depends on the previous API's output, arbitrary overlapping is invalid.

**Proposed model:** an async HTTP client or bounded thread pool for a blocking HTTP client, depending on the ecosystem. Add connection reuse, per-call and total timeouts, concurrency limits, and partial failure handling. If the endpoint needs all three results, specify "what happens if one API fails?"

**Pitfall to avoid:** jumping from 3 to 3,000 concurrent requests can trigger provider rate limits, spike p99, and cause retry storms. If 10,000 clients hit the endpoint concurrently, account for server-wide concurrency, not just per-request fan-out.

### 21.2. Processing 5,000 Images from Object Storage

**Problem:** Download images, resize/transform using a CPU algorithm, save images and metadata.

**Analysis:**

- Download/upload are I/O-bound wait phases.
- Resizing may be CPU-bound on CPU; if the library uses internal native threads/GPU, inspect its internal mechanism.
- Decompressed images can be huge; loading all into RAM upfront is infeasible.
- Writing DB metadata needs transactions/idempotency so retries do not create inconsistent records.

**Proposed model:** pipeline with **bounded queues** between download and compute; compute workers as processes/native threads per profiler; separate I/O persistence pool. Batch/chunk work and pass compact formats to limit serialization; monitor per-layer throughput.

**Pitfall to avoid:** 5,000 images × 20 MiB/image means decompressed buffers alone reach ~100 GiB if held all at once, before copies. Bounded queues and streaming are **memory** requirements, not just performance tweaks.

### 21.3. Checkout API Transacting Money/Inventory

**Problem:** Many requests place orders concurrently. Each checks stock, saves an order, calls a payment gateway, and sends notifications.

**Analysis:**

- DB/network may look I/O-bound.
- The bottleneck may be DB transactions/row locks rather than CPU.
- Shared DB state requires invariants and proper atomic updates/transactions.
- A timeout from a payment provider does not prove payment did not occur.
- Retries at request or worker level can duplicate business effects.

**Proposed model:** serve requests via async or threads fitting clients; enforce **concurrency limits** and timeouts. Keep data consistent via transactions/constraints, idempotency keys, events/outbox, or proper recovery workflows; move post-processing off the request path where beneficial.

**Pitfall to avoid:** adding 50 processes to "speed up the DB" may simply worsen lock contention. **Correctness and external system limits** matter more than worker counts.

### 21.4. Independent Combinatorial Compute Program

**Problem:** Partition an input set into groups; each group runs a complex CPU-bound search and returns a small summary statistic.

**Analysis:**

- Groups are independent.
- CPU computation is large relative to bytes sent to workers.
- Multiple effective CPU cores exist.
- Results merge cleanly from each group.
- No side effects outside the result area.

**Proposed model:** process pool in GIL-enabled CPython or native parallelism where suited; chunking and worker limits matched to real CPU capacity, measuring scaling. If the algorithm has notable serial sections, apply Amdahl's law to bound expected speedup.

**Pitfall to avoid:** spawning a new process per tiny comparison, or sending massive object graphs per job, can make parallel execution slower than sequential.

### 21.5. Rate-Limited Data Crawler

**Problem:** Crawl 100,000 pages across several domains, each domain limiting requests/sec; persist crawled state to resume after crashes.

**Analysis:**

- Network is usually the bottleneck, though HTML parsing and indexing can be CPU-heavy.
- Need **per-domain rate limits**, not just one global semaphore.
- If queues are unbounded, memory and connection counts can explode.
- If the crawler crashes after saving data before acking the job, controlled retries are needed.

**Proposed model:** async HTTP client with connection pooling, per-domain rate limiters, bounded queues, appropriate parse workers, storage with unique keys/idempotent writes. Back off on 429s, respecting access policies and errors.

**Pitfall to avoid:** "10,000 coroutines" does not legalize or widen a domain's bandwidth limit; concurrency is not rate-limit compliance.

### 21.6. Batch Log Processor and Reporter

**Problem:** Every minute read GBs of compressed logs, decompress, parse, group/count, and write a report.

**Analysis:**

- Storage reads may be I/O-bound if uncached.
- Decompression/parsing can be CPU-bound, though libraries may use native vectorization.
- Group/count may be limited by memory bandwidth and hash-table contention.
- Writing the final report may be I/O-bound.

**Proposed model:** measure each stage, stream/chunk data, reduce intermediate allocations, use process/native parallelism in CPU stages where beneficial, and write outputs in batches. Do not blindly put thread pools on every loop: if memory bandwidth is the bottleneck, more cores may not help.

### 21.7. Soft Real-Time Systems and Tail Latency

**Problem:** An app must respond under 100 ms at p99 under defined load, while also running periodic CPU-heavy reports.

**Analysis:** A long compute task inside the request loop or sharing the same CPU quota can cause lag even when average throughput looks fine. Prioritize **tail latency and scheduling isolation**.

**Proposed model:** isolate CPU-heavy batches from the event loop, cap CPU workers, consider separate processes/nodes/quotas, monitor p99 latency, CPU throttling, and queue waits. Some cases need job priorities, deadline shedding, or admission control.

**Pitfall to avoid:** high batch throughput benchmarks do not prove interactive latency deadlines are met.

### 21.8. Quick Comparison of Scenarios

| Workload | Bottleneck to inspect first | Starting model to consider | Constraints to protect |
|---|---|---|---|
| HTTP fan-out | Network/provider latency | Async or bounded threads | Timeouts, fan-out limits, partial errors |
| Batch image processing | CPU, decompressed RAM, storage | Pipeline + CPU workers | Memory budget, retry/idempotency |
| Checkout | DB locks and external services | Controlled I/O concurrency | Transactions, duplicate payments |
| Combinatorial compute | CPU/cores, serial fraction | Process/native parallelism | Chunking, IPC, correctness |
| Crawler | Network, rate limits, parsing | Async + rate limiter + queue | Policies, memory, deduplication |
| Log ETL | Disk, parse CPU, memory bandwidth | Chunked pipeline | Checkpoints, partial failures |
| Low-p99 API + batch | CPU contention/loop lag | Separate CPU workers | Priorities, quotas, deadlines |

## 22. Common Misconceptions and Mistakes

| Misconception or mistake | Real issue | How to fix or verify |
|---|---|---|
| "Concurrent means parallel" | One CPU can still interleave multiple tasks | Distinguish progress from simultaneous execution |
| "More tasks mean faster" | Can just increase context switches/queueing | Measure workload and goals |
| "100% CPU means all cores busy" | Metrics have different denominators | Inspect per-core/quota and tool definitions |
| "Low CPU means no bottleneck" | Might be waiting on DB/locks/pools/network | Trace wall-clock and queues |
| "For I/O-bound, async is always best" | Blocking clients, small scale, or thread-safe libs | Compare async vs. threads per ecosystem |
| "Changing `def` to `async def` makes I/O non-blocking" | Blocking calls still stall the event loop | Use async-compatible APIs or offload |
| "`time.sleep` in async is fine" | Blocks the event loop thread | Use `await asyncio.sleep` for simulated waits |
| "Async adds CPU cores" | Coroutines are not separate CPU workers | Use process/native parallelism for heavy compute |
| "Inserting `await sleep(0)` speeds up compute" | Only yields to scheduler, adds no CPU capacity | Offload CPU-heavy work off the loop |
| "Python threads never help" | Blocking I/O overlaps; native code can release GIL | Distinguish GIL, I/O, and native code |
| "The GIL protects all shared state" | Multi-step invariants still race; processes/DB are outside GIL | Lock/transact at the right scope |
| "Python permanently has only one threading model" | Implementations and runtime configs evolve | Check version/build |
| "Multiple processes always beat sequential CPU" | Startup/IPC/serialization/chunk overhead | Measure on sufficiently large workloads |
| "Processes share a global dictionary" | No ordinary shared objects | Use IPC/shared memory/DB with contracts |
| "Shared memory needs no locks" | Multiple writers race | Ownership, atomics, and synchronization |
| "More workers is always better" | Oversubscription, GIL, pool contention | Measure against CPU quota/internal threads |
| "`os.cpu_count()` is a guaranteed container quota" | Logical CPUs can differ from effective CPUs | Inspect cpuset/cgroup/vCPU |
| "Unbounded queues absorb all load" | RAM grows, OOM, high tail latency | Bounded queues/backpressure |
| "Semaphore 10 means max 10 requests/sec" | Semaphore caps in-flight, not rate | Combine with time-based rate limiter |
| "Pool of 20 connections doubles DB speed vs. 10" | DB may overload/lock more | Measure pool wait + DB execution |
| "Task timeout means server did nothing" | Side effects may already have committed | Idempotency/reconciliation |
| "Cancelling async task stops running sync thread" | Offloaded thread can keep running | Know cancellation scope and resource owner |
| "TaskGroup fixes all application errors" | Only manages child lifecycle/errors per contract | Handle business logic, rollback, and retries |
| "`queue.task_done()` means business commit" | Only updates queue bookkeeping counter | Ack after commit in real systems |
| "Two independent DB queries share one connection concurrently" | Connections/transactions have library limits | Pool/lease per contract |
| "More concurrency fixes slow SQL queries" | Can increase DB load | Optimize queries/indexes/caches first |
| "File I/O is always non-blocking in async" | Some APIs use threads or block by OS | Check library/file I/O implementation |
| "Processes give infinite RAM bandwidth" | Memory bandwidth is finite | Profile cache/NUMA/bandwidth |
| "GPU-bound means spawn infinite CPU threads" | GPUs have their own queues, memory, capacity | Batching/streams per runtime |
| "Results return in job completion order" | `map` vs. `as_completed` have different semantics | Use indices/IDs to match results |
| "One passing test proves no race" | Interleavings have countless variants | Reason about invariants + concurrency tests |
| "Good p50 means p99 is definitely good" | Queueing and tail dependencies | Monitor percentiles matching SLO |
| "Higher throughput always lowers latency" | Queues grow near saturation | Optimize for both throughput and tail |
| "Container sees host CPUs so can use them all" | Cgroup quota/affinity can be lower | Check effective CPU/throttling |
| "Multiple replicas automatically run DB transactions right" | Shared DB needs concurrency control | Atomic updates/transactions |
| "Changing execution model changes Big-O" | Total algorithmic work can stay identical | Optimize algorithm first, then parallelize |
| "`sleep` experiments prove real HTTP is faster" | Does not model DB/provider/rate limits | Benchmark real workloads with errors and load |
| "Optimizing removes bottlenecks forever" | Bottlenecks usually move to another resource | Re-measure after every change |

## 23. Practice Exercises with Guided Solutions

Each exercise asks you to **read the workload, identify the limiting resource, and state a justified execution model**. For compute exercises, state ideal assumptions; for shared-data exercises, state invariants to preserve. Solutions are directional, not promises that a fixed worker count is always optimal.

### Exercise 1 — Classifying CPU-Bound and I/O-Bound

A system has four tasks:

A. Send HTTP GET and wait 300 ms for response, then parse tiny JSON.

B. Run a loop computing 20 million hash values on CPU.

C. Read 2 GB from network storage and verify checksum.

D. Multiply two huge matrices using a native library supporting SIMD/multithreading.

**Prompt:** Classify each and explain when its bottleneck can shift.

**Guided Solution:** A is mainly **I/O/network-bound**. B can be **CPU-bound**. C has both an I/O read part and a CPU checksum part; if the network is slow it is I/O-bound, if data is cached and checksum is heavy it is CPU- or memory-bandwidth-bound. D can be bounded by CPU, memory bandwidth, or accelerator/runtime mechanics depending on matrix sizes, algorithm, and library. Never choose a model solely from an operation's name.

### Exercise 2 — Can One CPU Core Run "Concurrently"?

An OS has one CPU core; three threads alternate executing instructions in time slices.

**Prompt:** Is there concurrency or parallelism of instructions on that core?

**Guided Solution:** There is **concurrency** via an interleaved schedule, not parallel execution of three instruction streams across three cores since only one core is present. If a thread waits on I/O, the OS can run another thread, improving responsiveness; total CPU capacity does not triple.

### Exercise 3 — Wall Time vs. CPU Time

A request takes 1.2 seconds wall-clock; inside the handling process, computation uses only 30 ms CPU; most time is spent waiting on an external API.

**Prompt:** What is the candidate bottleneck? Should adding CPU processes be prioritized?

**Guided Solution:** The candidate bottleneck is **network/external service latency**, connection pools, or queue waits; adding CPU-bound processes likely will not help. Trace to separate network, pool, lock, and downstream server time. Independent requests can overlap, or caching/batching can cut round-trips, while measuring and respecting provider quotas.

### Exercise 4 — Overlapping Wait Times

There are 10 independent I/O operations, each needing ~200 ms wait and negligible CPU. Operations can occur together with no rate limit.

**Prompt:** Estimate sequential time versus ideal overlap time.

**Guided Solution:** Sequential is around \(10\times 0.2=2\) seconds. Ideal overlap is near 0.2 seconds plus overhead. Real time can be higher due to connections, server, scheduler, and network; an exact 10× speedup is not guaranteed.

### Exercise 5 — Amdahl Bound

An algorithm has 25% non-parallelizable time and 75% ideally divisible work. Four CPU workers are available.

**Prompt:** Maximum ideal speedup per Amdahl?

**Guided Solution:**

\[
S(4)\le\frac{1}{0.25+0.75/4}
=\frac{1}{0.4375}\approx2.286.
\]

Speedup cannot be claimed as 4; IPC/lock/memory overhead typically pulls results even lower.

### Exercise 6 — Little's Law

A steady-state service processes an average of 200 requests/sec. Average time from receipt to completion is 150 ms.

**Prompt:** Estimate average in-flight requests.

**Guided Solution:** \(L=\lambda W=200\times0.15=30\) requests. The formula assumes **steady state and consistent measurement boundaries**. Do not infer from this that spawning 300 in-flight requests will increase throughput 10×.

### Exercise 7 — Two CPU Tasks on One CPU

Two independent tasks each need 3 seconds of CPU and perform no I/O wait. The machine provides only one effective CPU core for them.

**Prompt:** Will adding two threads make total completion near 3 seconds?

**Guided Solution:** Not under a single-core model. Total work needs about 6 CPU seconds; switching back and forth may add overhead. If responsiveness is the goal, concurrency can still help an interface, yet it adds no real CPU compute capacity.

### Exercise 8 — Thread Pool Batches

12 independent jobs each wait 100 ms in blocking I/O with nearly zero CPU. The thread pool has 3 workers; no external server limits exist.

**Prompt:** Ideal wait time in approximate batches?

**Guided Solution:** \(12/3=4\) batches, so roughly \(4\times100=400\) ms plus overhead. If one job is abnormally slow or the pool faces contention, total time can be higher. This model assumes each worker handles one job at a time.

### Exercise 9 — Threads + GIL-Enabled CPython

Two threads of the same GIL-enabled CPython interpreter run a 100% CPU-bound pure-Python loop on a two-core machine.

**Prompt:** Should we expect them to execute Python bytecode simultaneously on both cores?

**Guided Solution:** Not in the GIL-enabled CPython model considered. Two threads do not turn a bytecode loop into multi-core parallel compute. Consider a process pool, better algorithms, or native libraries; verify the runtime version/build.

### Exercise 10 — Native Extensions and the GIL

A native numerical library releases the GIL during a CPU-heavy data transformation.

**Prompt:** Can we claim Python multithreading never helps parallel computation?

**Guided Solution:** No. If the native part releases the GIL and the compute/device permits, threads can achieve true parallelism. Still, the library might already use multiple internal threads, hit memory bandwidth limits, and incur overhead; benchmark internal vs. external thread counts to avoid oversubscription.

### Exercise 11 — `ProcessPoolExecutor` Slower Than Sequential

Each task only adds two integers, yet the app submits 100,000 tasks through a process pool.

**Prompt:** Why can it be slower than a loop?

**Guided Solution:** Submit/scheduling, IPC, serialization, process management, and result collection costs can dwarf integer addition. Group additions into chunks or compute sequentially. Running across multiple cores does not erase task creation overhead.

### Exercise 12 — Using a Process Pool with Large Input

A CPU-bound job needs to process 1 GB of RAM data, yet each process receives its own copy of the entire object graph.

**Prompt:** What issues can happen? How can costs be reduced?

**Guided Solution:** Copying/serializing repeatedly consumes RAM and time and can trigger OOM. Partition input into chunks, pass file paths/offsets, use memory-mapped files or shared memory with clear ownership/sync, or run multiple steps inside one worker. Do not share mutable buffers while ignoring races.

### Exercise 13 — Distinguishing `await` from a Blocking Call

~~~python
async def handler():
    time.sleep(1)
    return "ok"
~~~

**Prompt:** Why does running multiple `handler()` calls on a single-threaded event loop fail to overlap waits properly?

**Guided Solution:** `time.sleep(1)` blocks the event loop thread. During the wait, the loop cannot resume other coroutines. For simulated waits, use `await asyncio.sleep(1)`. For real blocking HTTP, use an async-compatible client or offload to an appropriate thread pool.

### Exercise 14 — `gather` and Result Ordering

Three coroutines finish in 300 ms, 100 ms, and 200 ms respectively; passed to `asyncio.gather(A, B, C)`.

**Prompt:** When all succeed, is the result list order necessarily B, C, A?

**Guided Solution:** No. `gather` returns results **in input awaitable order** on success: A, B, C, even though B finished first. To react immediately as tasks finish, use an appropriate completion-order mechanism and tag tasks with IDs/indices.

### Exercise 15 — Semaphores Differ from Rate Limiters

A semaphore limits active HTTP requests to at most 5; each request takes 10 ms.

**Prompt:** Can more than 5 requests complete per second?

**Guided Solution:** Potentially far more. A semaphore limits **in-flight concurrency**; when requests are fast, permits are reused many times per second. If a provider caps at 5 requests/sec, use a time-based rate limiter alongside or instead of a semaphore.

### Exercise 16 — Bounded Queues and RAM

A queue holds at most 50 decompressed images, averaging 8 MiB/image.

**Prompt:** Approximately how many MiB can payloads inside the queue alone take? Does `maxsize` bound all pipeline RAM?

**Guided Solution:** Roughly \(50\times8=400\) MiB of payload, excluding objects, buffer copies, images inside workers, or outputs. `maxsize=50` bounds item count **in the queue**, not total app memory. You may need total-byte bounds or smaller item footprints.

### Exercise 17 — Balance Race Condition

Two requests both see balance 1000, each withdraws 700, both report success, and final balance is 300.

**Prompt:** Why does a non-negative final balance fail to prove correctness?

**Guided Solution:** Two withdrawals totaling 1400 were accepted when only 1000 existed initially. Checking and deducting balance must be one consistent state transition. With multi-worker DBs, use transactions/atomic updates and check affected rows/status, not just local process locks.

### Exercise 18 — Async Race with `await`

~~~python
async def update(state):
    old = state["x"]
    await asyncio.sleep(0)
    state["x"] = old + 1
~~~

Two tasks concurrently call `update(state)` when `state["x"]==0`.

**Prompt:** Is the final result always 2? Why?

**Guided Solution:** No. Both tasks can read 0 before writing 1, causing a lost update. If correctness is needed in one event loop, protect the state transition with a shared `asyncio.Lock` or organize a sequential owner; if shared across DB/processes, enforce at that level.

### Exercise 19 — Do Processes Share Globals?

~~~python
counter = 0
~~~

A coordinator spawns two worker processes, each incrementing its local `counter`.

**Prompt:** Can these two variables generate globally unique system IDs?

**Guided Solution:** No. Each process usually has its own state copy; both can generate identical IDs. You need a shared ID source with a contract, suitable UUIDs, DB sequences, or a message coordinator. Process isolation does not ensure logical uniqueness.

### Exercise 20 — Async Server Slowed by Image Processing

An async API handles network calls well, yet after downloading an image each request runs a 2-second CPU loop inside the event loop before responding.

**Prompt:** What happens to other requests? How to fix?

**Guided Solution:** The CPU loop holds the loop, delaying resumption of other coroutines and inflating tail latency. Offload compute to a process pool/native worker, cap concurrent CPU jobs, and measure startup/serialization and CPU quotas. Inserting `sleep(0)` only improves yield opportunities without adding new CPU compute capacity.

### Exercise 21 — DB Pool Has Only 8 Connections

An API has 100 coroutines waiting to run queries; the DB pool caps at 8 connections.

**Prompt:** Are 100 queries executing concurrently on the DB?

**Guided Solution:** Not necessarily. Many coroutines wait for connections; actual executing queries depend on the pool, transactions, and DB scheduler. Enlarging the pool does not guarantee speed either; measure pool wait time, execution, lock contention, and DB capacity.

### Exercise 22 — CPU Quota in a Container

A host has 32 logical CPUs, yet a worker container is capped at ~2 effective cores. The app runs 16 CPU-heavy processes.

**Prompt:** Why is it unlikely to beat 2 processes?

**Guided Solution:** Processes contend over ~2 effective cores, incurring throttling/scheduling overhead, extra RAM, and contention. Measure effective CPU quota, affinity, memory bandwidth, and internal native threads. `os.cpu_count()` is not automatically the container's true core budget on every runtime.

### Exercise 23 — Native Library Oversubscription

An 8-core machine runs 8 processes executing native math, each process spawning 8 compute threads.

**Prompt:** Why might throughput drop?

**Guided Solution:** Numerous worker threads contend on 8 cores, causing context switches, cache misses, memory bandwidth contention, and scheduler overhead. Reduce process count or cap native threads per process, comparing combinations on the same workload.

### Exercise 24 — Timeouts and External Transactions

A task calls a payment API that succeeds, yet the response is lost. The caller times out and retries the same transaction with a new ID.

**Prompt:** What bug can retrying cause? Does the async/process execution layer solve this automatically?

**Guided Solution:** It can create duplicate charges. You need idempotency keys, constraints, or committed-state reconciliation; never infer from a timeout that an operation did not occur. Async/processes govern execution/waiting, not payment semantics.

### Exercise 25 — Pipeline and Throughput

A pipeline has three resource-independent stages: download max 100 items/s, CPU process max 30 items/s, DB write max 50 items/s.

**Prompt:** Long-term throughput cannot exceed roughly what without further optimization? Does raising download to 200 items/s help?

**Guided Solution:** Under simple bounds, long-term throughput cannot exceed **30 items/s** due to the slowest CPU stage. Raising download to 200 does not improve final throughput and just grows queues unless upstream sees backpressure. Raising CPU to 60 makes the 50 items/s DB stage the next bottleneck.

### Exercise 26 — N+1 I/O Instead of Adding Workers

A service aggregates 100 records, running one small DB query per record; average DB latency is 20 ms/query. The team proposes spawning 100 threads to run the queries.

**Prompt:** Is there an improvement to consider before adding threads?

**Guided Solution:** Consider **batching** queries if business logic/DB supports it, or optimizing queries/indexes/caches to cut round-trips. Firing 100 concurrent queries can overwhelm DB connection pools, locks, or rate limits. Evaluate reducing **required I/Os**, not just overlapping them.

### Exercise 27 — Memory-Bound Task

A linear transform on huge arrays saturates RAM bandwidth using 4 cores. Adding 12 more cores adds no throughput.

**Prompt:** Should we conclude the scheduler is broken?

**Guided Solution:** No. The workload may be **memory-bandwidth-bound** or suffering cache/NUMA contention, no longer bounded by compute core count. Profile memory access, locality, vectorization, and data layout instead of adding workers.

### Exercise 28 — Fair Comparisons

A benchmark compares a threaded run on one machine with a same-subnet DB against a process run on another machine with a distant DB. Threaded wins.

**Prompt:** Can we conclude threads always beat processes for this workload?

**Guided Solution:** No. Differing DB placement/RTT, CPU, process counts, pool limits, and hardware confound results. Run both models on controlled configurations measuring identical total work, data, resources, and iterations; separate CPU time from wait time.

### Exercise 29 — Which Order Are Results Returned?

A pool runs `executor.map(func, inputs)`; another approach uses `as_completed(futures)`. Jobs have varying durations.

**Prompt:** What difference affects matching results back to inputs?

**Guided Solution:** `map` yields results in input order even if it must wait on earlier jobs; `as_completed` yields futures in completion order. With the latter, store each input's ID/index alongside its future to correlate accurately rather than assuming the first result belongs to the first input.

### Exercise 30 — Proposing a Hybrid Architecture

An application accepts HTTP uploads, hashes large data, processes images on CPU, and stores metadata. Uploads can spike 10× above normal; the DB has a connection limit and each upload must yield one consistent result.

**Prompt:** Outline an execution model and three key controls.

**Guided Solution:** The HTTP layer uses async or a suitable thread pool for streaming/I/O; CPU jobs route to a bounded process/native worker pool; DB persistence uses an appropriate pool/transaction. Include at least: **(1)** byte-bounded queues/backpressure to avoid OOM, **(2)** CPU worker counts tuned by quota and benchmarks, **(3)** transactions/idempotency so retried uploads do not write duplicate records. Add timeouts, cancellation, stream closing, queue depth monitoring, p99 latency tracking, and crash recovery.

## 24. Summary and Execution-Model Checklist

### 24.1. Short Decision Table

| If most time is spent in… | What to check first | Model often considered | Do not forget |
|---|---|---|---|
| **CPU executing instructions** | Algorithms, native/vectorization, parallelizable split | Processes/native threads/accelerators | GIL/runtime, CPU quota, Amdahl, IPC |
| **Waiting on HTTP/sockets** | Network RTT, server latency, round-trips | Async or bounded threads | Connection pools, timeouts, rate limits |
| **Waiting on database** | Query plans, pool/lock wait, DB saturation | Bounded async/threads + SQL tuning | Transactions, side effects, contention |
| **Waiting on disk** | Page cache, queue depth, storage bandwidth | I/O batching/async APIs per platform | Memory/buffers, filesystem semantics |
| **Waiting on mutex/semaphore** | Lock ownership and critical sections | Cut contention, shard state, or message passing | Data invariants and fairness |
| **RAM/bandwidth limits** | Data layout, copies/chunks, memory profile | Appropriate streaming/partitioning | Queue bytes, locality, NUMA |
| **Multiple distinct phases** | Measure each stage | Hybrid pipeline, bounded queues | Backpressure, owners, retries |
| **Poor p99 latency under load** | Queueing, event loop lag, throttling | Admission control, isolate CPU workers | SLOs, fairness, deadlines |

### 24.2. Diagnostic Checklist Before Writing Parallel Code

- [ ] Are **inputs, outputs, correctness, and side effects** clearly specified?
- [ ] Have **wall time, CPU time**, and wait sources been measured on real workloads?
- [ ] Have **CPU-bound, I/O-bound, memory-bound, GPU-bound, and mixed** been distinguished?
- [ ] Is the bottleneck in an external **DB, network, pool, lock, or queue**?
- [ ] Is the goal **latency, throughput, batch makespan, resource budget, or stability**?
- [ ] Do tasks have **data dependencies** limiting parallelization?
- [ ] Is there a sequential baseline or current model measured under identical conditions?
- [ ] Have you considered cutting total work first via algorithms, caching, batching, or vectorization?

### 24.3. Checklist for Choosing Threads, Async, and Processes

- [ ] If using threads for I/O, are libraries/clients **thread-safe per contract**?
- [ ] If using async, are awaited APIs genuinely **non-blocking** inside the loop?
- [ ] Are there no CPU-heavy loops or blocking calls accidentally hogging the event loop?
- [ ] If using a process pool, are functions/tasks importable and IPC/serialization appropriate?
- [ ] Are chunks large enough that overhead does not dominate gains?
- [ ] Have you checked the **runtime's GIL**, native library threads, and real parallelism capability?
- [ ] Do you know **effective** CPU cores/vCPUs and cgroup quotas rather than host CPU counts?
- [ ] Are you avoiding oversubscribing CPU, memory bandwidth, or DB connections?
- [ ] Are workers, pending jobs, and active requests bounded?

### 24.4. Correctness and Lifecycle Checklist

- [ ] Does all shared mutable state have a clear owner and invariants?
- [ ] Do locks/transactions cover **the whole state transition**, not one statement?
- [ ] Is synchronization scoped to the right level (**event loop, thread, process, or multi-machine**)?
- [ ] Do independent jobs use immutable data/message passing where sensible?
- [ ] Are **timeouts, cancellation, retries, backoff, and idempotency** controlled?
- [ ] Are worker exceptions collected/monitored rather than dropped?
- [ ] Do queues have bounded capacity, memory budgets, and backpressure?
- [ ] Are connection/thread/process pools closed/reclaimed cleanly across lifecycles?
- [ ] If external operations can continue past timeout, how does the system reconcile state?
- [ ] Are race conditions, partial failures, and consistency tested with concurrent workers?

### 24.5. Performance and Operations Checklist

- [ ] Are throughput, p50/p95/p99 latency, CPU/RAM, and queue depth measured together?
- [ ] Are **CPU-bound, lock wait, pool wait, and external I/O** profiled by layer?
- [ ] Do benchmarks hold input, worker count, quotas, network/DB placement, and repetitions constant?
- [ ] Do you check for bottleneck shifting after each optimization?
- [ ] Are IPC, serialization, buffer, and startup costs accounted for?
- [ ] Do you distinguish higher throughput from **lower per-item latency**?
- [ ] Are admission control/deadlines aligned with SLOs when downstream overloads?
- [ ] Are error, throttling, OOM, and worker restart metrics collected?
- [ ] Have you measured under burst/high load, not only idle conditions?

### 24.6. Seven Takeaways to Remember

1. **Concurrency** organizes multiple tasks making progress; **parallelism** executes them simultaneously across independent processing resources.
2. **CPU-bound** work depends on algorithms, effective CPU cores, and divisibility; adding threads/coroutines does not add compute capacity.
3. **I/O-bound** work often benefits from **overlapping waits**, yet network, DB, API, and pool limits remain.
4. **Async** lets one event loop serve many waits via non-blocking APIs; an `async def` containing a blocking call still stalls the loop.
5. **Threads and processes carry distinct tradeoffs**: sharing memory is convenient yet race-prone; processes can use multiple cores in GIL-enabled CPython at IPC/memory cost.
6. **Backpressure and correctness are mandatory**: avoid unbounded concurrency, and never skip transactions, idempotency, or job lifecycles.
7. **Measurement decides which optimization helps**: throughput, latency, CPU, I/O, queues, and correctness must be checked together.

**Conclusion:** To choose an execution model, start from **CPU time and wait time**, identify independent work, and pick **sequential, threads, async, processes, or a hybrid pipeline** for the right scope. Bound CPU/RAM, connections, queues, synchronization, and side effects; then verify with controlled experiments under comparable conditions. Understanding the boundary between CPU-heavy tasks and I/O-waiting tasks lets you design programs that are fast, correct, and reliable to operate as load and infrastructure evolve.