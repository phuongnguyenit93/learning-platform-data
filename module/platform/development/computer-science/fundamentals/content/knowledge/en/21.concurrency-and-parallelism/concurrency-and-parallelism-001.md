# Concurrency and Parallelism Solve Different Problems

> **Chapter:** Concurrency and Parallelism  
> **Focus:** Distinguish *concurrency* from *parallelism* by **goal**, **how work progresses**, **execution resources**, and **consequences for correctness/performance**. Relate to algorithms, OS schedulers, threads/processes, asynchronous programming, networking, and databases.

Suppose a library management service needs to do three things: read a borrower's record from the database, query an external service for book availability, and compute the borrowing fee based on the retrieved data. The first two tasks can spend a lot of time **waiting for I/O**, whereas computing the fee primarily uses the **CPU**. If the application waits for each network request to finish before starting the next, it can leave the CPU idle even though there is still work to advance. However, if the report-calculation algorithm has millions of operations, merely "switching back and forth" between tasks on a single CPU core does not by itself make those operations finish faster.

This is the fundamental difference:

- **Concurrency** is concerned with **how to organize multiple tasks so they coexist and make progress together** over a period of time, even when executed interleaved on a single core.
- **Parallelism** is concerned with **multiple tasks actually executing at the exact same moment**, for example on multiple CPU cores, GPU compute units, or different machines.

A program can be **concurrent without being parallel**, **both parallel and concurrent**, or executed sequentially. Understanding both concepts properly helps you choose the right execution model and avoid thinking that "creating more threads" always makes software faster.

## 1. Learning Objectives

After this lesson, you can:

1. Clearly define *concurrency*, *parallelism*, *sequential execution*, and *asynchrony* without conflating them.
2. Read timeline diagrams to identify **interleaving on one core** and **true overlap across multiple execution units**.
3. Distinguish the goal of **maintaining responsiveness and hiding wait time** from the goal of **increasing compute throughput or reducing completion time of a divisible task**.
4. Explain the roles of **task, thread, process, coroutine, event loop**, the scheduler, and CPU core count.
5. Choose an appropriate approach for **I/O-bound**, **CPU-bound**, and mixed workloads.
6. Understand why **having many unfinished tasks** differs from **having many code segments running at the same time**.
7. Analyze race conditions, atomicity, locks, deadlocks, starvation, fairness, and correctness of shared state.
8. Describe immutable data models, message passing, producer–consumer, and backpressure.
9. Distinguish the convenience of `async/await` from the ability to run in parallel across multiple cores; know the limits and assumptions of Python/CPython.
10. Estimate the impact of the serial portion, overhead, and contention using **Amdahl's law** and latency/throughput metrics.
11. Design network request and database transaction flows to **leverage concurrency while protecting business invariants**.
12. Propose reproducible tests and measurements instead of relying solely on `sleep` and a single lucky timing run.

## 2. Precise Definitions: Interleaved vs. Truly Simultaneous Execution

Consider two independent tasks:

- A: compute the sum of a list.
- B: read and analyze a report.

### 2.1. Sequential Execution

A program can run A to completion and then run B:

```text
Timeline        -------------------------------------------->
One CPU core    [ A A A A A ][ B B B B B ]
```

There is no overlap between the two tasks. Having B wait for A can be reasonable when B depends on A's result, but wasteful if the two tasks are completely independent and A also has to wait for I/O.

### 2.2. Concurrency via Interleaving on One Core

```text
Timeline        -------------------------------------------->
One CPU core    [ A A ][ B B ][ A A ][ B B ][ A ][ B ]

Running slice:       A      B      A      B     A    B
```

At any instant in the diagram, one core executes only **one slice of work**; the scheduler or runtime **alternates** between A and B. Both make progress over the same time interval, but **no two slices of A and B execute simultaneously on that single core**.

This is **concurrency without parallelism** in the sense of executing at the exact same instant.

### 2.3. Parallelism on Two Cores

```text
Timeline        -------------------------------------------->
CPU core 0      [ A A A A A A A A ]
CPU core 1      [ B B B B B B B B ]
                  ^ ^ ^ ^ ^ ^ ^ ^
                  Multiple slices at the same instant
```

Here A and B can genuinely run at the same time on two cores. Having two cores **enables** parallelism, though actual speed also depends on data, memory, resource access permissions, and the operating system.

### 2.4. Concurrency and Parallelism Are Not Mutually Exclusive

A server can hold thousands of network connections **concurrently** using an event loop, while multiple worker processes execute compute jobs **in parallel** on different cores.

Two independent questions can be asked:

| Question | Concept |
| --- | --- |
| Can we manage multiple tasks making progress? | **Concurrency**. |
| Which tasks are truly executing at the same instant? | **Parallelism**. |
| When one task waits for I/O, can another proceed? | Ability to **hide wait time**, typically a concurrency goal. |
| Can adding cores execute more computations? | Ability to **increase compute capacity**, typically a parallelism goal. |

### 2.5. "At the Same Time" Must Be Tied to the Observation Layer

Two operations can **both be waiting for I/O results** without two user-code threads running. Network interfaces, storage drives, and the CPU can handle parts of the work **overlapping across different hardware units**. Therefore, you should specify whether you are asking "do CPU computations run in parallel?" or "do multiple system activities overlap in time?".

In this lesson, **computational parallelism** refers to multiple execution units actually performing work at the same instant; **concurrency** is the organization of activities that may be in running, ready, or waiting states.

## 3. Two Different Problems to Solve

### 3.1. Concurrency: Not Wasting Wait Time and Keeping Applications Responsive

Suppose a task:

1. Sends a DB query.
2. Waits for the DB to return results.
3. Continues processing.

In step 2, the application's CPU may have no computation to perform for that task. If the program knows how to **suspend the waiting task** and run another task, the CPU and processing threads can be utilized more effectively.

For example, three independent requests take 100 ms, 150 ms, and 120 ms mainly due to network waiting. If started and waited on sequentially, total completion time is close to **370 ms plus overhead**; if an overlapping wait mechanism is used, total time can approach **150 ms plus overhead**. This is an idealized illustration, not a speed guarantee for every network or server.

**Primary goals:** throughput of a system serving many requests, response time under load, and the ability to accept other work while one task waits.

### 3.2. Parallelism: Shortening Divisible Compute Workloads

Suppose we need to encrypt a large dataset in independent parts or sum many data chunks. If four cores are available and the algorithm permits splitting the work, four workers can **compute at the same time** across multiple cores.

Idealized: 4 seconds of CPU work split evenly into four independent parts could approach 1 second on four cores, **but in reality there are always costs** such as splitting/merging results, scheduling, data transfer, and memory bandwidth limits.

**Primary goals:** shortening compute completion time or increasing the number of computations processed per unit time.

### 3.3. What Problems Are Not Solved Automatically?

| Misconception | Reason |
| --- | --- |
| "Concurrency makes every computation faster." | On one core, multiple CPU-bound tasks just share the same compute capacity and incur overhead. |
| "Parallelism always reduces I/O wait time." | Adding workers can still leave them all stuck on one DB pool or one congested network resource. |
| "Running many things at once gives the right result." | Sharing state can cause races, lost updates, or violations of business ordering. |
| "Increase workers without limit." | Cores, RAM, connection pools, locks, and devices are finite; overload can make things slower. |

## 4. Three Tests to Distinguish a Design

### 4.1. Ask "Are Many Tasks Alive at the Same Time?"

A server holding 2,000 requests waiting for DB results has **2,000 concurrently existing tasks**, without needing 2,000 running CPU threads. Some may be sleeping; some may sit in a queue.

Counting **unfinished tasks** does not directly measure parallelism.

### 4.2. Ask "Are Two CPU Execution Units Running at the Same Time?"

If two worker processes are actually executing instructions on two separate cores, they have **parallelism**. But if a single CPU core alternates between them, there is only concurrency in the sense of interleaving.

The number of threads/processes created **does not prove** they run at the same instant; you must consider allowed cores, actual scheduling, and runnable/blocking states.

### 4.3. Ask "Are There Dependencies Between Steps?"

If B needs A's result:

```text
A: validate request ---> B: compute fee ---> C: write DB
```

Usually B cannot run fully before A produces a result while preserving business correctness. Creating more workers does not remove **data dependencies**.

Conversely, two independent queries:

```text
       +--> fetch user profile -------+
Start -|                              +--> aggregate
       +--> fetch book catalog -------+
```

can be started concurrently, and aggregated only when both finish. A **dependency graph** shows which parts can overlap and which must remain sequential.

## 5. Tasks, Threads, Processes, and CPU Cores

One source of confusion is treating every "worker" or "task" as its own CPU.

### 5.1. Task: Logical Unit of Work

A **task** might be "handle a request", "sum a data chunk", or "wait for a packet". Depending on the framework, a task may be represented by a coroutine, future, job, message, or function placed in a queue.

A task **does not necessarily** have its own thread.

### 5.2. Thread: Execution Context and Scheduler

A **thread** has its own stack and execution state, typically scheduled by the operating system. Threads in the same process usually share an address space and many resources.

This makes exchanging data convenient, but also creates the risk of **mutating the same object** without protection.

### 5.3. Process: Execution Space with Resource Boundaries

A **process** typically has its own virtual address space and OS-managed resources. Processes can run in parallel on multiple cores, but sharing data requires mechanisms such as pipes, sockets, shared memory, or other IPC.

**Process isolation** can reduce accidental cross-memory corruption bugs, but **does not automatically** make DB updates or shared data consistent.

### 5.4. CPU Core: The Resource That Actually Executes Instructions

A CPU core is capable of executing instructions of a scheduled task. Modern CPUs may have multiple cores and *hardware threads* (SMT). Two hardware threads on the same core can overlap instruction streams at the hardware level but **share many resources**; performance does not necessarily equal two independent physical cores.

You should not treat the count of **logical CPUs** as a linear speed guarantee.

### 5.5. Coroutine: Suspension Points Coordinated by the Runtime

A **coroutine** can suspend, yield control, and resume at points permitted by the language/runtime model. In a single-threaded event loop, multiple coroutines progress **concurrently**, yet only one piece of Python code in that thread executes at any given moment.

Many coroutines do not imply many threads, nor do they imply many cores.

### 5.6. Quick Comparison

| Unit | Who typically schedules it? | Memory isolation / sharing point | What is it used for? |
| --- | --- | --- | --- |
| Logical task/job | Runtime, queue, or application. | Depends on implementation. | Describing work, dependencies, priorities. |
| Thread | OS scheduler (for OS threads). | Usually shares the process address space. | Overlapping I/O, and CPU parallelism depending on runtime/cores. |
| Process | OS scheduler. | Usually separate address space. | Isolation, CPU work across cores, separate services. |
| Coroutine | Event loop/runtime. | Usually shares state of its hosting process/thread. | Many I/O-waiting jobs with few threads. |
| CPU core | Hardware + OS scheduler. | Provides physical execution resources. | Executing instructions; supporting parallelism. |

## 6. The Scheduler: Who Actually Gets to Run?

In a multitasking operating system, a task can be in these general states:

```mermaid
stateDiagram-v2
    [*] --> Ready
    Ready --> Running: scheduler selects
    Running --> Ready: preempted or yields
    Running --> Waiting: waits for I/O, lock, timer
    Waiting --> Ready: condition becomes ready
    Running --> Done: completes
    Done --> [*]
```

### 6.1. Ready Does Not Mean Running

A task that has received network data and becomes **ready/runnable** may still wait because cores are busy or due to priority policies. The time a task waits in the run queue contributes to **scheduling latency**, even after I/O has completed.

### 6.2. Preemptive vs. Cooperative Scheduling

- **Preemptive:** the system can reclaim the CPU from a task at permitted points according to OS policy, without the task explicitly calling a yield function.
- **Cooperative:** a task voluntarily yields at defined points, such as many coroutine models when `await`-ing an incomplete operation.

Do not claim every event loop is "cooperative and never preempted": the thread running the event loop can still be **preempted by the OS**, even though switching between coroutines inside the event loop usually follows **runtime yield points**.

### 6.3. Context Switches Have a Cost

When switching tasks, the system may need to save/restore registers, switch stacks, switch address spaces, and incur varying cache/TLB costs. For coroutines in one thread, switching is often lighter than a process/OS-thread context switch in some cases, yet still has overhead.

**Creating many execution units is not free.** If a million tasks constantly yield without doing useful work, scheduling overhead can dominate the program.

### 6.4. CPU-Bound and I/O-Bound Behave Differently

- A **CPU-bound** task spends most of its time computing; primary limits can be CPU capacity, cache/memory, and algorithms.
- An **I/O-bound** task spends much of its time waiting on network, disk, DB, or other resources; concurrency can help hide wait time by running other tasks.

These are descriptions of the **measured workload**, not permanent labels on a function. A task that reads data and then decodes/computes statistics can have **both an I/O-bound phase and a CPU-bound phase**.

## 7. Starting from a Sequential Baseline

Before introducing concurrency/parallelism, we need an understandable **baseline**.

### 7.1. Example of Three Operations That Must Wait

```python
from time import sleep


def fake_remote_lookup(item: str) -> str:
    sleep(0.1)  # Simulates wait time only, no real network call.
    return f"OK:{item}"


def sequential() -> list[str]:
    return [
        fake_remote_lookup("BOOK"),
        fake_remote_lookup("USER"),
        fake_remote_lookup("FEE"),
    ]


assert sequential() == ["OK:BOOK", "OK:USER", "OK:FEE"]
```

The three calls occur sequentially, so the total simulated time has a wait component near \(3\times0.1\) seconds, plus overhead. `sleep` only illustrates **a waiting task where the CPU can yield**; it does **not** fully model DNS, network latency, connection pools, retries, or server overload.

### 7.2. Why Is the Baseline Important?

When adding concurrent workers, you must at least answer:

- Is the result still correct and does it preserve any required ordering?
- Which operations are truly **independent**?
- Which time is CPU, and which is I/O/lock waiting?
- Is the overhead of creating workers or coordinating them significant?
- Does the external system allow multiple concurrent requests?

Without measuring a baseline, it is easy to "optimize" a short segment while making the whole system slower.

## 8. Threads to Overlap Multiple I/O-Waiting Tasks

In Python, `concurrent.futures.ThreadPoolExecutor` can execute multiple independent waiting calls across a pool of threads.

### 8.1. The Same Problem Using a Thread Pool

```python
from concurrent.futures import ThreadPoolExecutor
from time import sleep


def fake_remote_lookup(item: str) -> str:
    sleep(0.1)
    return f"OK:{item}"


def concurrent_requests() -> list[str]:
    items = ["BOOK", "USER", "FEE"]
    with ThreadPoolExecutor(max_workers=3) as pool:
        return list(pool.map(fake_remote_lookup, items))


assert concurrent_requests() == ["OK:BOOK", "OK:USER", "OK:FEE"]
```

Waiting tasks can **overlap**, because a sleeping/I/O-waiting thread does not need to hold the CPU. Under simulated conditions, total time can approach the longest wait rather than the sum of all three.

Note that `pool.map` **returns results in input order** in this example, not "whoever finishes first returns first." Internal **execution and completion order** may differ from the result list order.

### 8.2. When Are Threads Suitable?

- Existing library calls are **blocking** and designed to be thread-safe as required.
- There are multiple independent I/O requests that can wait concurrently.
- Worker count is bounded by resources and external system capacity.
- Code needs to share some in-process data and has clear synchronization mechanisms.

Do not spawn **an unbounded thread per request**. Each thread has a stack, scheduler overhead, and resource footprint; too many threads can cause contention, context switching, and out-of-memory errors.

### 8.3. A Bug with Shared Mutable State

```python
from concurrent.futures import ThreadPoolExecutor

items: list[str] = []


def record(value: str) -> None:
    items.append(value)


with ThreadPoolExecutor(max_workers=3) as pool:
    list(pool.map(record, ("A", "B", "C")))
```

You should not infer from this snippet that `items` is always `["A","B","C"]`. Workers can run in a different order; `pool.map` preserves **result** order, not **side-effect order on a shared list**. Even if a single operation appears "safe" in one implementation, **multi-step invariants** can still be unsafe.

If the application needs input order, a simpler-to-reason-about approach is to **return results from each task** and let the coordinating thread collect them in the chosen order.

### 8.4. Threads Do Not Automatically Solve Concurrent Read/Write on the Same Resource

If all three workers update the same inventory variable or write to the same transaction, synchronization and ownership design are required. Overlapping wait times **is different from** being allowed to mutate shared data arbitrarily.

## 9. Processes to Use Multiple Cores for Computation

When tasks primarily consume CPU and can be split into independent chunks, **multiple processes** can be used via `ProcessPoolExecutor`.

### 9.1. A Simple CPU-Bound Task

```python
def sum_squares(start: int, stop: int) -> int:
    return sum(i * i for i in range(start, stop))


assert sum_squares(0, 4) == 14
```

With non-overlapping chunks, we have the identity:

\[
\sum_{i=0}^{N-1} i^2
=\sum_{k=0}^{p-1}\ \sum_{i=b_k}^{b_{k+1}-1} i^2,
\]

with boundaries \(0=b_0<b_1<\cdots<b_p=N\).

That means each chunk's sum can be computed and then **merged** using integer addition.

### 9.2. Program Using a Process Pool

```python
from concurrent.futures import ProcessPoolExecutor


def sum_squares(start: int, stop: int) -> int:
    return sum(i * i for i in range(start, stop))


def parallel_sum_squares(n: int, workers: int = 4) -> int:
    if n < 0 or workers < 1:
        raise ValueError("n must be non-negative and workers must be positive")

    bounds = [(n * i) // workers for i in range(workers + 1)]
    chunks = [
        (bounds[i], bounds[i + 1])
        for i in range(workers)
    ]

    with ProcessPoolExecutor(max_workers=workers) as pool:
        futures = [
            pool.submit(sum_squares, start, stop)
            for start, stop in chunks
        ]
        return sum(future.result() for future in futures)


if __name__ == "__main__":
    assert parallel_sum_squares(1000, 4) == sum_squares(0, 1000)
```

When Python runs on systems using a process-start mechanism that imports the module, place worker functions **at module level** and include an `if __name__ == "__main__":` guard as shown. Real problems may also be constrained by data pickling/serializability, process startup method, and the execution environment.

### 9.3. Why Is This Parallelism?

When the OS grants CPU time to processes across multiple cores, the chunks can be computed **at the same instant**. Each process has its own memory in the standard model, so it does not implicitly mutate the parent process's Python list.

However, **creating processes does not prove** the program will be faster. If `n=1000` is too small, pool creation and work dispatch overhead can exceed computation time.

### 9.4. Data Transfer and Merge Costs

If a problem requires sending multi-gigabyte lists to each worker and receiving large data back, serialization, IPC, copying, and memory costs can wipe out parallel CPU gains. Consider **moving computation to the data**, shared memory, or a different work-partitioning structure when appropriate.

In the example, only **two boundary integers** are sent and one integer is returned, so the IPC payload is small.

### 9.5. Dependent Tasks Cannot Automatically Parallelize

If each computation step needs the previous step's result (e.g., solving a sequential recurrence without a suitable splitting algorithm), splitting into multiple processes does not make those steps independent. You must find a **divisible algorithmic structure** before choosing the process count.

## 10. Python, the GIL, and Limits of Inferring from the Word "Thread"

A common misconception is:

> "Python has threads, so all CPU-bound Python code always runs in parallel across cores."

In **standard CPython builds using the Global Interpreter Lock (GIL)**, at a given moment one interpreter is typically constrained in executing **Python bytecode** across multiple threads. Therefore, multiple pure-Python compute threads usually **do not scale linearly** for a CPU-bound job.

However, important distinctions apply:

1. **I/O-bound threads** can still help, because waiting operations can release the GIL.
2. Some **native-code** libraries release the GIL while computing/waiting, enabling parallelism in the native portion.
3. Modern CPython versions include **free-threaded variants** and related runtime changes; the ability to run Python threads in parallel depends on **version, build configuration, extensions, and runtime settings**. Do not claim "all Python ever only runs one thread" or "all current Python versions have no GIL."
4. Other Python implementations such as PyPy/Jython/IronPython have their own runtime rules.

### 10.1. The GIL Is Not a Business Lock

Even in a CPython build with a GIL, a **read–modify–write** sequence on a shared variable may still need coordination. The GIL does not replace application locks and is not a specification that every group of Python operations is atomic or ordered across threads.

Conversely, using processes for CPU parallelism does not automatically protect the **database**: different processes can still simultaneously create two loan records for a single book copy.

### 10.2. Choose Based on the Measured Bottleneck

| Workload characteristics | Tool to consider | What to verify |
| --- | --- | --- |
| Many independent blocking I/O calls. | Thread pool. | Thread-safety, pool/timeouts, and server limits. |
| Many I/O calls with async APIs and little CPU between waits. | Event loop + coroutines. | Not accidentally blocking the loop, lifecycle, and cancellation. |
| Heavy pure-Python computation on CPython with GIL. | Process pool or suitable native library. | IPC overhead, transferred data, actual allocated cores. |
| Native computation releasing the GIL or free-threaded runtime. | Thread parallelism may help. | Exact extension/build, races, and benchmarks. |
| Multiple machines needing coordination. | Distributed work. | Network, partial failures, retries, data consistency. |

## 11. `asyncio`: Many Waiting Tasks with Coroutines

An event loop can manage many tasks **concurrently** in one thread without creating a separate thread for each request.

### 11.1. Two Sequential `await` Calls

```python
import asyncio


async def fake_fetch(name: str, delay: float) -> str:
    await asyncio.sleep(delay)
    return f"OK:{name}"


async def sequential_async() -> list[str]:
    a = await fake_fetch("BOOK", 0.1)
    b = await fake_fetch("USER", 0.1)
    return [a, b]


if __name__ == "__main__":
    assert asyncio.run(sequential_async()) == ["OK:BOOK", "OK:USER"]
```

Just because a function is written with `async def` **does not mean** the two `await` calls above overlap automatically: the second call only starts after the first returns its result.

### 11.2. Starting Two Tasks Before Awaiting Results

```python
import asyncio


async def fake_fetch(name: str, delay: float) -> str:
    await asyncio.sleep(delay)
    return f"OK:{name}"


async def concurrent_async() -> list[str]:
    return list(await asyncio.gather(
        fake_fetch("BOOK", 0.1),
        fake_fetch("USER", 0.1),
    ))


if __name__ == "__main__":
    assert asyncio.run(concurrent_async()) == ["OK:BOOK", "OK:USER"]
```

`gather` schedules both coroutines to progress together; the wait times from the two `sleep` calls can overlap. In a single-loop single-thread model, that **does not prove** two pieces of Python code are actually computing on two cores at once.

### 11.3. `await` Is a Conditional Yield Point

When `await` waits on an incomplete object, the coroutine can suspend so the loop runs other work. If the awaited operation already has an immediate result, `await` does not necessarily yield control the same way.

Do not equate every `await` to an "OS context switch" or "hardware interrupt." It is a scheduling mechanism of the **async runtime**, which may rely on various underlying I/O APIs, timers, and queues.

### 11.4. `asyncio.sleep` Only Simulates I/O

In the example, `asyncio.sleep` illustrates waiting without blocking the event loop. A real HTTP/DB client requires a library **with an appropriate async API**; wrapping a blocking function like `time.sleep` inside `async def` does not turn it into a nonblocking call.

### 11.5. Input Order vs. Completion Order for Results

`asyncio.gather` preserves results in the **order of the passed awaitables** in this example, not the order in which tasks finish. If you want to react to results as they arrive first, there are APIs/architectures based on **completion order**; cancellation and cleanup must be considered before using them.

## 12. One Callback Blocking the Event Loop Ruins Concurrency Benefits

```python
import asyncio
import time


async def bad_wait() -> None:
    time.sleep(0.2)  # Blocks the thread running the event loop.


async def good_wait() -> None:
    await asyncio.sleep(0.2)  # Yields the loop while waiting on the timer.
```

Both snippets are defined with `async def`, yet **how they wait is completely different**:

- `time.sleep` blocks the calling thread for the sleep duration; other coroutines on the same loop cannot progress on that thread.
- `await asyncio.sleep` allows the loop to schedule other work while waiting.

### 12.1. CPU-Bound Tasks Can Also Block the Loop

```python
async def cpu_heavy(n: int) -> int:
    total = 0
    for i in range(n):
        total += i * i
    return total
```

Because the loop has no suitable yield point, it can keep the event loop busy until completion. Adding `async` to the signature **does not make the algorithm run in parallel**.

You can offload heavy computation to a process pool or appropriate worker, or split work into short computation chunks interleaved with yield points **if** doing so meets deadlines and performance goals.

### 12.2. Splitting for Responsiveness Differs from CPU Speedup

If a long calculation is split into small chunks, periodically yielding to the loop so the UI receives events, the application may feel **more responsive**. Yet on a single core, the calculation may **not finish any faster** and also incurs scheduling overhead.

**Responsiveness** and **fast completion** need to be measured separately.

### 12.3. Concurrency Does Not Imply Data Safety

Even on a single-threaded event loop, two coroutines can interleave across `await` and create a race on shared mutable state:

```python
import asyncio


async def increment(shared: dict[str, int]) -> None:
    before = shared["count"]
    await asyncio.sleep(0)
    shared["count"] = before + 1


async def demo() -> int:
    shared = {"count": 0}
    await asyncio.gather(increment(shared), increment(shared))
    return shared["count"]


if __name__ == "__main__":
    assert asyncio.run(demo()) == 1  # Intentionally demonstrates lost update.
```

In this intentional example, both coroutines read `0` before yielding, then both write `1`. This is a **buggy interleaving**, even though no two Python slices had to run at the same time on two cores.

**Conclusion:** a race condition does not require true parallel execution; **unsynchronized interleaving** is enough.

## 13. Correctness of Concurrent Programs: Results Depend on Interleaving

A sequential program can be described as a sequence of steps determined by the programmer. A concurrent program must consider many possible **execution schedules** (*interleavings/schedules*).

Suppose remaining book copies equal 1. Two requests both want to borrow a copy:

```text
Request A                           Request B
--------------------------------------------------------------
read available = 1
                                    read available = 1
check sufficient stock: true
                                    check sufficient stock: true
write available = 0
                                    write available = 0
create loan A
                                    create loan B
```

Each flow individually looks valid, yet the system creates **two loans** for **one book copy**. This is a *race condition*: the outcome depends on **timing order and interaction between operations**, not only business inputs.

### 13.1. Race Condition vs. Data Race in the Technical Sense

- **Race condition:** incorrect or unintended behavior depending on interleaving/timing; can occur in coroutines, processes, distributed systems, or DB operations.
- **Data race:** in specific memory models, conflicting accesses to the same memory location by different threads without proper synchronization, where at least one is a write. The exact definition depends on the language/memory model (e.g., C/C++ has very specific rules).

The two concepts are related but not synonymous. Two DB transactions in two processes can cause a **business race condition** without two threads directly sharing heap memory.

### 13.2. Reproducing Lost Updates Deterministically with a Barrier

Instead of adding `sleep` and "hoping" the scheduler triggers the bug, we force two threads to **read the same value before writing**:

```python
from concurrent.futures import ThreadPoolExecutor
from threading import Barrier


def demonstrate_lost_update() -> int:
    shared = {"count": 0}
    after_read = Barrier(2)

    def worker() -> None:
        old = shared["count"]
        after_read.wait()          # Both threads must have read first.
        shared["count"] = old + 1  # Both write 1.

    with ThreadPoolExecutor(max_workers=2) as pool:
        futures = [pool.submit(worker) for _ in range(2)]
        for future in futures:
            future.result()

    return shared["count"]


assert demonstrate_lost_update() == 1
```

The example holds for a protocol with **two workers, two slots**, where both can reach the Barrier. Do not place a Barrier requiring two parties inside a thread pool with only `max_workers=1`: the first thread can wait forever because the second thread never gets a chance to run.

### 13.3. Many Successful Runs Do Not Prove All Schedules Are Correct

An increment snippet might coincidentally return the right result in thousands of trials. Yet if even one interleaving causes an error, the bug still exists. Concurrent testing should **control or stress critical interleaving points**, rather than relying purely on "running many times to see if it breaks."

### 13.4. Business Ordering Risks

Even when each individual update is atomic, **sequential ordering** of actions can matter:

- Deduct inventory before creating a loan, or wrap both steps in a transaction.
- Do not send a "book reserved successfully" email before the commit succeeds.
- Do not refund twice if a message arrives repeatedly.

This is a matter of **ordering, transaction boundaries, and invariants**, not merely protecting a counter.

## 14. Atomicity, Critical Sections, and Locks

An **atomic** operation is observed as an uninterruptible step at the level of the model being considered. Atomicity must be tied to a **scope**: atomic on one CPU variable, in one memory region, or atomic across a multi-record transaction are different guarantees.

### 14.1. Critical Section

A **critical section** is a sequence of operations on shared state that must be coordinated so necessary invariants are not broken by concurrent execution.

In the counter example:

```python
from concurrent.futures import ThreadPoolExecutor
from threading import Lock


def increment_safely() -> int:
    shared = {"count": 0}
    lock = Lock()

    def worker() -> None:
        with lock:
            old = shared["count"]
            shared["count"] = old + 1

    with ThreadPoolExecutor(max_workers=2) as pool:
        list(pool.map(lambda _: worker(), range(2)))

    return shared["count"]


assert increment_safely() == 2
```

`with lock` protects the **read–write pair** as one logical unit among threads using that same lock.

### 14.2. Locks Only Protect Those Who Follow the Protocol

If a function updates the same variable **without acquiring the lock**, the data can still become corrupted. A lock in one place does not automatically make every object in the program thread-safe.

### 14.3. Overly Broad Lock Scope Destroys Concurrency Opportunities

```text
Thread A: acquire lock -> HTTP call waiting 2s -> update -> release
Thread B: ----------- waiting for lock -------------------> update
```

If an unnecessary network call runs inside the critical section, thread B must wait even though the update itself takes only a few microseconds.

Try to keep **the critical section small yet sufficient to protect the invariant**. Never shorten it to the point of breaking atomicity of the business operation.

### 14.4. Not All Resources Use the Same Lock

- For coroutines on the same event loop, `asyncio.Lock` may be needed.
- For separate processes, `threading.Lock` inside each individual process **does not protect** shared memory/DB across processes.
- Across multiple machines, a local lock is completely insufficient to protect DB records; an appropriate transaction/conditional update or distributed coordination mechanism is required.

**Choose synchronization mechanisms at the exact scope of sharing.**

### 14.5. Atomic Increment Does Not Automatically Protect Balances

Suppose an API allows atomic decrement. It may ensure each subtraction has no "lost update", yet if two requests both subtract 1 from an inventory of 1, the result can become -1.

You need a **conditional check-and-update** protected within the same boundary:

\[
\text{If available}\ge\text{quantity then subtract; otherwise reject}.
\]

For data stored in a DB, this invariant must be protected by a mechanism the DB actually guarantees, not merely an application-level atomic subtraction.

## 15. Deadlock, Starvation, Livelock, and Fairness

Concurrent design does not only suffer from race conditions. Tasks can also **fail to make progress** even when the program does not crash.

### 15.1. Deadlock: Waiting in a Cycle

```text
Task A: holds lock X, waits for lock Y
Task B: holds lock Y, waits for lock X

             A --waits Y--> B
             ^             |
             |---waits X---+
```

Two tasks may never proceed without a timeout, cancellation, or proper intervention. A common measure is enforcing a **consistent lock acquisition order**.

For example: every thread needing both X and Y must acquire **X first, Y second**.

### 15.2. Starvation: A Task Is Not Served Enough

A low-priority task can wait a very long time if high-priority tasks arrive continuously. Even when the system produces high throughput, certain requests may never be processed within an acceptable time.

**Fairness** is the set of policies aimed at reasonably allocating execution/resource opportunities. It depends on requirements: strict fairness can conflict with real-time deadlines or business priority levels.

### 15.3. Livelock: Continuously Active Without Completing

Two tasks detect a conflict and simultaneously "yield"/retry in the exact same pattern, repeating continuously without useful progress. Unlike deadlock (doing nothing), livelock still involves activity yet **completes no work**.

In some problems, randomized backoff, priority ordering, or a coordinator can avoid repeated collisions.

### 15.4. Priority Inversion

A high-priority task waits on a lock held by a low-priority task; meanwhile a medium-priority task occupies the CPU, preventing the low-priority task from running to release the lock. This is **priority inversion**.

Some operating systems have **priority inheritance** mechanisms for suitable mutex types, though no single general mechanism eliminates every issue involving priorities, locks, and I/O.

### 15.5. Timeouts Only Help Detect/Terminate Bounded Waits

Adding a timeout to a wait operation helps avoid waiting forever, but **does not automatically** restore the system to a valid state. If a task is cancelled while holding resources, cleanup is required; if a transaction is cancelled midway, rollback or contract-defined recovery is needed.

## 16. Ownership and Message Passing Instead of Arbitrary Shared Mutation

One strategy to reduce bugs is **sharing less mutable state**.

### 16.1. One Owner for a Piece of State

Instead of multiple workers directly mutating a loan list, you can design **one owner** that receives messages:

```text
Request A ---\
Request B ----> [Queue] ---> [Owner processes sequentially] ---> [State]
Request C ---/
```

If the owner processes commands sequentially, updates within the state exclusively managed by that owner become easier to reason about. This aligns closely with the **actor model**, message passing, or event-driven state machines.

### 16.2. Message Passing Does Not Eliminate All Synchronization Issues

You still need to design for:

- Can messages arrive late, out of order, or duplicated?
- Is the queue bounded?
- If the owner fails or restarts, how is state recovered?
- Do multiple owners access the same DB?
- Does an action with long I/O block the owner from handling other messages?

Message passing shifts coordination to **protocols and message ordering**; it does not eliminate the need for accurate design.

### 16.3. Immutable Data Makes Sharing Safer

If a task returns an immutable tuple/record, other tasks can use that data without worrying about in-place mutation under the defined interface. This reduces a class of aliasing-related races.

However, an immutable object can hold references to mutable objects inside; e.g., `tuple([1, 2])` contains immutable integer elements, whereas `([1, 2],)` contains a mutable list.

**Immutability must be understood at the full depth of the data actually shared.**

### 16.4. A Single-Owner Queue Does Not Automatically Guarantee System-Wide Order

If there are two separate queues for payments and sending emails, the system must define the **ordering relationship** between a successful commit and emitting an event. One internal owner only guarantees what lies within the scope of the protocol it manages.

## 17. Producer–Consumer and Backpressure

Consider a stream of requests entering a system:

```text
Producer (HTTP/NIC) -> Queue -> Workers -> Database
```

If the producer generates requests **faster** than workers complete them, the queue length grows over time. Adding concurrency can **increase processing capacity**, yet if it remains below the arrival rate, the queue will still accumulate.

### 17.1. What Does an Unbounded Queue Cause?

- Memory for waiting requests can grow.
- Wait latency increases, even if individual request processing time is unchanged.
- Old requests may have already timed out yet remain in the queue.
- Under load, the system can suddenly fail due to out-of-memory or pool exhaustion.

**Backpressure** is a way to signal or enforce limits on the producer so pending work does not exceed intake capacity.

### 17.2. A Bounded-Capacity Queue Model

```python
from queue import Queue, Full


pending: Queue[str] = Queue(maxsize=2)
pending.put_nowait("REQ-1")
pending.put_nowait("REQ-2")

try:
    pending.put_nowait("REQ-3")
except Full:
    accepted = False
else:
    accepted = True

assert accepted is False
```

This only simulates a **queue limit**; there is no consumer thread. In a real system, the policy when the queue is full might be waiting with a timeout, returning HTTP 429/503 per contract, dropping low-priority work, or throttling the producer.

### 17.3. Concurrency Limits Are Separate from Queue Limits

Two distinct limits:

- **In-flight limit:** number of tasks actively processing/waiting for I/O with allocated resources.
- **Queue capacity:** number of accepted tasks that do not yet have a processing slot.

Increasing workers from 10 to 1,000 when the DB only has 20 connections can leave many workers just **waiting on the pool** and creating overhead. Sensible limits must be based on the **actual bottleneck**.

### 17.4. Semaphore to Limit Concurrent Operations

```python
import asyncio


async def bounded_lookup(
    name: str,
    semaphore: asyncio.Semaphore,
) -> str:
    async with semaphore:
        await asyncio.sleep(0.01)  # Simulates I/O.
        return f"OK:{name}"


async def main() -> list[str]:
    semaphore = asyncio.Semaphore(2)
    return list(await asyncio.gather(
        *(bounded_lookup(str(i), semaphore) for i in range(5))
    ))


if __name__ == "__main__":
    assert asyncio.run(main()) == [
        "OK:0", "OK:1", "OK:2", "OK:3", "OK:4"
    ]
```

`asyncio.Semaphore(2)` limits the **number of coroutines simultaneously inside the protected region**. It does not automatically limit how many coroutines are created or the total requests queued ahead. To protect a system under load, you also need **admission control** before creating too many tasks.

## 18. Task Lifecycle: Cancellation, Errors, and Structured Concurrency

A concurrent system can create many jobs. Who is responsible for **waiting for them to finish**, handling errors, and releasing resources if one part fails?

### 18.1. Forgotten Tasks Can Keep Running

In some frameworks, spawning a task without managing it can allow work to continue after the original request has returned a response. It can hold memory, sockets, connection leases, or write data at the wrong time.

Do not use "fire-and-forget" for operations requiring results/rollback without a clear **owner** and error policy.

### 18.2. Structured Concurrency

**Structured concurrency** organizes child task lifecycles inside a controlled scope: the parent task/group is responsible for awaiting them, handling failures, and cancelling/cleaning up appropriately.

Python 3.11+ has `asyncio.TaskGroup`:

```python
import asyncio


async def fetch(name: str) -> str:
    await asyncio.sleep(0.01)
    return f"OK:{name}"


async def main() -> tuple[str, str]:
    async with asyncio.TaskGroup() as group:
        first = group.create_task(fetch("BOOK"))
        second = group.create_task(fetch("USER"))

    # Exits TaskGroup normally once tasks managed by the group finish.
    return first.result(), second.result()


if __name__ == "__main__":
    assert asyncio.run(main()) == ("OK:BOOK", "OK:USER")
```

When a task raises an exception, `TaskGroup` follows rules to cancel remaining tasks and aggregate errors per the Python version; you should not treat a task group as a transaction capable of **rolling back all side effects** already executed.

### 18.3. Cancellation Is Not "Stop Everything Immediately and Undo Automatically"

A task waiting on `await` can receive a cancellation request, yet stopping capability depends on the library and how the code handles cancellation. If the task already sent an HTTP request or a DB write, cancelling the coroutine **does not mean** the server cancelled or rolled back the operation.

When important side effects exist:

- Define the exact point considered success.
- Perform cleanup for acquired resources.
- Use transactions or idempotency when needed.
- Define the "unknown whether committed" state and how to query/recover.

### 18.4. Cleanup on Exceptions

```python
async def use_resource(resource):
    await resource.acquire()
    try:
        return await resource.perform()
    finally:
        await resource.release()
```

This is **pseudocode assuming a hypothetical API**; `resource` must define the corresponding coroutines. `finally` expresses cleanup responsibility, though async cleanup itself can fail or face further cancellation. Use `async with` when provided by the library to manage lifecycles properly.

### 18.5. Completion States Must Be Clear

A job can:

1. Succeed.
2. Fail with a reportable error.
3. Be cancelled.
4. Time out while side effects on an external system **may already have occurred**.

A good concurrent model does not lump these four states into "no result, just retry", because blind retries can cause **duplicate processing**.

## 19. Concurrency and Databases: Right Types Can Still Write Wrong Data

In the library system, two requests may be handled concurrently by two coroutines, two threads, two processes, or two different machines. **All layers can access the same database**, which holds the authoritative state.

### 19.1. Check-Then-Act Bugs

```text
R1: SELECT available FROM books WHERE id='BK-1' -> 1
R2: SELECT available FROM books WHERE id='BK-1' -> 1
R1: sufficient stock -> create loan, write available=0
R2: sufficient stock -> create loan, write available=0
```

Both requests create a loan record. This is a **transaction invariant bug**, not because the two threads ran too slowly or the OS scheduled poorly.

### 19.2. Conditional Updates at the Source of Truth

One strategy is performing **condition checking and value mutation in the same DB operation**, according to the DBMS's capabilities:

```sql
-- Illustrative SQL syntax; use parameter binding, not string concatenation.
UPDATE book_stock
SET available = available - :quantity
WHERE book_id = :book_id
  AND available >= :quantity;
```

Then check the number of rows actually updated. If no row matched, the operation fails in business terms (insufficient copies or non-existent book ID).

**Correctness conditions must be protected by the transaction/locking/concurrency control mechanism of the respective DB.** Do not assume every engine or isolation level behaves identically across complex queries.

### 19.3. Stock Update and Loan Creation Must Share a Boundary

```text
BEGIN TRANSACTION
    conditional UPDATE on inventory
    if no row updated: ROLLBACK / report insufficient stock
    create loan record
COMMIT
```

If the update succeeded but loan creation fails, the transaction must roll back the inventory update. If loan creation sits outside the transaction, a **half-finished state** can occur.

### 19.4. Local Locks Do Not Replace DB Transactions

A `threading.Lock` only protects threads within the same process using that exact lock object. If the server runs on three processes or three machines, each process's own lock **has no system-wide effect**.

For authoritative data in a DB, you must protect at the **boundary through which all writers pass**. You can use transaction isolation, conditional updates, unique constraints, or other coordination mechanisms per specification.

### 19.5. Processed Event Does Not Mean Committed Transaction

An event loop might invoke a book-borrowing handler; the handler may compute and return an interim result, yet the DB commit can still fail. If a `BookBorrowed` message is published before commit, downstream systems may receive an event that does not match final state.

You must define **when business events are emitted**, ensuring alignment with commit, retry handling, and idempotency. Patterns like **transactional outbox** help coordinate DB writes and message publishing in distributed systems.

## 20. Concurrency and Networking: Holding Many Waiting Sessions Without Blocking

A web server must receive requests, read data, call external services, and return responses. These steps can overlap in time across many requests.

### 20.1. Simple Sequential Processing Model

```text
Request A: read -> wait DB -> process -> respond
Request B:                                read -> wait DB -> process -> respond
Request C:                                                                    ...
```

If a server handles only one complete request at a time and each request spends most of its time waiting on the DB, intake capacity is poor even while the CPU sits mostly idle.

### 20.2. Concurrency in an Event Loop or Pool

```text
Task A: read -> [wait DB........] -> process -> respond
Task B:    read -> [wait DB......] -> process -> respond
Task C:       read -> [wait DB.........] -> process -> respond
            ^ multiple live tasks with overlapping waits
```

Three compute CPU cores are not strictly required. The runtime can **coordinate waits** so whichever task becomes ready proceeds.

### 20.3. One Request Has Multiple Types of Bottlenecks

| Stage | Typical bottleneck | Approach to consider |
| --- | --- | --- |
| Waiting for network packets | I/O latency, socket buffers. | Nonblocking I/O, event loop, or suitable threads. |
| Simple JSON validation | Small CPU cost. | Handle directly; avoid unnecessary worker creation. |
| Decoding large images/files | CPU and memory bandwidth. | Native libraries or parallelism if workload is large enough. |
| DB queries | DB CPU, locks, disk, and connection pool. | Bounded concurrency and query/index optimization. |
| Transaction writes | Locks/isolation, number of writes. | Short transactions, constraints, and DB coordination. |
| Sending responses | Socket may be slow depending on client. | Streaming/buffering/backpressure per API. |

No single "concurrency" tool optimizes every stage. Real systems often combine **I/O concurrency** and **CPU parallelism** at different layers.

### 20.4. Reading TCP and Handling HTTP Are Different Jobs

TCP is a byte stream; one readable socket event or one `recv` call does not guarantee a complete HTTP request. A request may arrive across multiple segments/reads. Transport-layer concurrency must pair with **framing, parsers, timeouts, payload limits, and connection state tracking**.

### 20.5. Increasing Concurrency When the Backend Cannot Handle It

If the DB can only process 100 queries/second yet the server fires 1,000 concurrent queries, most work can sit in queues, increase timeouts, and slow the backend further.

**Increasing in-flight requests does not mean increasing completed requests.** Concurrency helps when exploiting idle capacity; once resources saturate, you need backpressure, limits, caching, query optimization, or additional real capacity.

### 20.6. Request Cancellation and Side Effects Already Taken Place

A client may close an HTTP connection after the server already sent a DB write command. Cancelling the request-handling task does not automatically undo DB operations. The system needs clear policies for:

- When a request is considered **successful**.
- When rollback is possible.
- When the client is allowed to retry.
- How to detect **a request already committed** even if the response was lost.

This is why APIs with significant side effects often need **idempotency keys** and status-query mechanisms.

## 21. Task Parallelism, Data Parallelism, and Pipelines

Not all ways of splitting work are the same.

### 21.1. Task Parallelism

Tasks of **different kinds** can run independently or overlap:

```text
Fetch user profile -----\
                         +--> Combine info --> Return result
Fetch book details -----/
```

The goal may be hiding I/O latency, increasing throughput, or utilizing multiple workers.

### 21.2. Data Parallelism

The same transformation is applied across **different portions of data**:

```text
              +--> Worker 1: process chunk A --+
Input data ---+--> Worker 2: process chunk B --+--> Merge results
              +--> Worker 3: process chunk C --+
```

For example, computing statistics over a large data table. To merge accurately, consider operations and ordering:

- Integer addition within non-overflow bounds is associative.
- Concatenating lists needs to preserve chunk order if order matters.
- Floating-point addition suffers rounding differences when reordering/regrouping.
- Computing an exact median **cannot** arbitrarily average per-chunk medians without sufficient information.

### 21.3. Pipeline Parallelism

A process is split into **stages**, each processing one piece of work; while a later step processes the previous item, an earlier step accepts the next item:

```text
Time --->       t1       t2       t3       t4
Stage 1        [A]      [B]      [C]      [D]
Stage 2                 [A]      [B]      [C]
Stage 3                          [A]      [B]
```

Pipelines can increase throughput given enough data and resources, yet **single-item latency** still depends on time through all stages. If stage 2 is slower than others, the queue ahead of stage 2 grows and stage 2 becomes the **bottleneck**.

### 21.4. A Pipeline Does Not Necessarily Run Stages Truly in Parallel

An event loop can interleave stage work on a single thread. If stages sit on different workers/cores, true parallel execution can occur. Hence separate **pipeline architecture** from **execution resource source**.

### 21.5. Combining Multiple Styles

An image-processing system might:

1. Receive uploads using async I/O.
2. Split images into regions for computation across multiple processes/GPUs.
3. Reassemble images and store results via async I/O.
4. Dispatch completed tasks to a notification queue.

That combines **concurrency, parallelism, and pipelining**, each addressing a specific limit.

## 22. Compute Speedup and Amdahl's Law

A program may have:

- A serial portion occupying fraction \(s\) of initial runtime.
- A remaining portion \(1-s\) that can be ideally divided and sped up across \(p\) compute units.

Ignoring overhead and assuming linear speedup on the divisible part, **Amdahl's law** gives:

\[
S(p)=\frac{1}{s+\frac{1-s}{p}},
\]

where \(S(p)\) is the ratio of **sequential runtime to runtime after parallelization**.

### 22.1. Example with 20% Serial Fraction

Suppose \(s=0.2\), \(p=4\):

\[
S(4)=\frac{1}{0.2+\frac{0.8}{4}}
=\frac{1}{0.4}=2.5.
\]

Even with four compute units, ideal speedup is only about **2.5×**. Because 20% of the work must still execute sequentially, the limit as \(p\) grows very large is:

\[
\lim_{p\to\infty}S(p)=\frac1{0.2}=5.
\]

This is a **limit of the fixed-workload model**, not an absolute limit for all algorithms or when problem size scales.

### 22.2. Why Is Reality Usually Slower Than the Model?

There are also:

- Thread/process creation and scheduling time.
- Costs of splitting work and merging results.
- Serialization/IPC and network transmission.
- Lock contention or cache coherence traffic.
- Saturated memory bandwidth, I/O, or DB.
- Per-chunk runtime skew causing one worker to wait for another.

A general model:

\[
T_p
\approx T_{\text{serial}}+\frac{T_{\text{parallel}}}{p}
+T_{\text{coordination}}(p),
\]

where \(T_{\text{coordination}}(p)\) can grow with \(p\). Not all phases run strictly separated like this addition; it is a thinking tool, and real measurement is required.

### 22.3. Speedup and Efficiency

Define:

\[
\text{Speedup}(p)=\frac{T_1}{T_p},\qquad
\text{Efficiency}(p)=\frac{\text{Speedup}(p)}{p}.
\]

If using four cores achieves speedup 2.5, average efficiency by definition is \(2.5/4=0.625\), i.e., **62.5%**. The number does not automatically blame the scheduler: serial portions and overhead can also cause the limit.

### 22.4. Parallel Slowdown Is Real

For very small problems or too many workers, \(T_p\) can be **greater than \(T_1\)**. For example, splitting an addition of a few numbers across eight processes spends more time starting up, communicating, and merging than the addition itself.

**Right approach:** measure real workloads, test multiple worker levels, and pick an effective configuration instead of assuming "more is always faster."

## 23. Latency, Throughput, and Queue Length

Three quantities to distinguish:

| Quantity | Meaning | Example |
| --- | --- | --- |
| **Latency** | Duration of one request from start measurement point to corresponding completion point. | One request takes 180 ms. |
| **Throughput** | Number of jobs completed per unit time. | 200 requests/second. |
| **Concurrency/in-flight** | Number of jobs currently held or processed by the system that have not finished. | 60 requests awaiting results. |

### 23.1. Little's Law

In a **stable system** under suitable assumptions about the observation window and boundary definitions, **Little's law** relates:

\[
L=\lambda W,
\]

where:

- \(L\): average number of jobs in the system.
- \(\lambda\): average completion/arrival rate in steady state.
- \(W\): average time a job spends in the system.

For example, if a system processes an average of 100 requests/second and each request stays in the system an average of 0.2 seconds, then:

\[
L=100\times0.2=20\text{ requests}.
\]

This is an **average relationship**, not saying "there must be exactly 20 requests at every instant." It does not guarantee service quality or performance when the system overloads and queues grow unboundedly.

### 23.2. Little's Law Does Not Promise Higher Throughput by Growing Queues

If a server is already saturated at 100 requests/second, stuffing thousands more waiting requests in can raise **W** without raising \(\lambda\) proportionally.

Thus measuring throughput is only useful alongside **latency, queue depth, error rate, and resource utilization**.

### 23.3. Tail Latency Matters

A service with a 50 ms median but a 3-second 99th percentile can give users falling in the tail a very poor experience. When increasing concurrency, lock contention, GC, queues, or DB pools can raise **tail latency** even while average CPU utilization looks reasonable.

Measure **median, p95, p99**, and timeout/error counts under defined load, rather than timing a single lucky call.

### 23.4. Do Not Distort Metrics Using `sleep` Simulations

`sleep(0.1)` is useful for teaching the idea of overlapping wait times, but cannot replace real network/DB benchmarks. Real systems have retries, connection setup, server saturation, caching, and complex latency distributions.

## 24. Distributed Parallelism: Multiple Machines Add New Failure Modes

When work is processed across multiple **machines**, you can scale CPU, RAM, or I/O capacity. Yet distributed systems add differences compared to multiple threads in one process:

- Network communication has latency and can fail.
- There is no simple shared memory across all machines.
- Clocks across machines can drift.
- One machine or network link can fail while others keep running.
- A request may complete on the server while the response fails to reach the client.
- Data may be replicated and require consistency policies.

### 24.1. Distributed Does Not Automatically Mean Parallel

Two machines both waiting on one congested DB source may finish no faster than one machine. Conversely, if they process independent CPU chunks, real parallelism can be achieved while paying distribution/merge costs.

### 24.2. Partial Failure

Suppose worker A finishes computing and sends results, while worker B loses network connectivity. The coordinator must decide:

- Should B be retried?
- Did B finish processing and lose the response, or do nothing?
- Will merging results create duplicate records?
- If cancelling the whole job, is what A wrote reversed?

This is a **fault tolerance and consistency** problem beyond how many CPU cores are running.

### 24.3. Idempotency and Correct Outcomes

An **idempotent** operation can be executed again without changing the final effect compared to once, under a specific contract. For instance, "set record status to PROCESSED with a unique request ID" is easier to design idempotently than "add 1 without an identifier."

Do not assume "many workers + queue = exact once processing." Distributed systems must determine delivery guarantees, deduplication, and corresponding transactions.

## 25. Process for Choosing an Execution Model

Do not start with "how many threads should I use?", but start with **goals and bottleneck evidence**.

### 25.1. Step 1 — Specify Correct Outcomes First

For example, a book-borrowing API needs:

- Never create two loans for a single copy.
- Never decrement inventory below zero.
- Never send a success notification before the transaction succeeds.
- Never hold a connection lease past expiry when a request cancels.

If these invariants are unclear, parallelization may just make bugs run faster.

### 25.2. Step 2 — Identify the Workload Type

| Question | If "yes" | Direction to consider |
| --- | --- | --- |
| Does work mainly wait on HTTP, DB, sockets, or files? | I/O-bound. | Async I/O or bounded thread pool. |
| Is computation heavy and splittable into independent chunks? | CPU-bound, parallelizable. | Processes, threads on suitable runtimes, native/GPU. |
| Do some steps wait and others compute heavily? | Mixed. | I/O concurrency + separate CPU workers. |
| Are updates shared on the same object/DB row? | Shared mutable state. | Synchronize at the right scope or partition ownership. |
| Is there mandatory ordering between steps? | Dependency graph. | Preserve order; overlap only independent branches. |
| Are there multiple machines and network failures? | Distributed. | Retry protocols, idempotency, observability, and recovery. |

### 25.3. Step 3 — Choose Data-Sharing Boundaries

- **One thread, many coroutines:** easy to share objects, but must control `await` points and avoid blocking the loop.
- **Many threads:** passing objects/queues is convenient; needs locks/atomics/ownership.
- **Many processes:** address isolation; requires serialization/IPC and data transfer policies.
- **Many machines:** adds network failures, replicated data, and distributed consistency.

No option is universally "safer" if state ownership is not designed.

### 25.4. Step 4 — Set Limits and Measure

Choose upfront:

- Maximum in-flight tasks.
- CPU worker count.
- Queue capacity.
- Connection pool limits.
- Timeouts and cancellation policies.
- Throughput, latency, CPU, RAM, queue depth, and error rate metrics.

Then test under representative loads. When the backend begins saturating, watch **completed tasks**, not just started tasks.

### 25.5. Step 5 — Reduce Complexity If There Is No Benefit

If a task only processes a few small values with no significant I/O wait, sequential execution is usually easier to understand, has less overhead, and is easier to verify.

**Concurrency/parallelism is a tool to solve specific requirements, not a default mark of professional code.**

## 26. Testing Correctness of Concurrent Programs

Concurrency bugs are often **nondeterministic** on a real scheduler. One passing run does not prove every valid schedule is correct.

### 26.1. Start from Invariants

For book inventory:

\[
\text{available}\ge0
\]

and if there are \(n\) physical copies allowed to be loaned:

\[
\text{active loans}\le n,
\]

according to chosen business rules and data model.

Tests should check **final state and consistency**, not just the HTTP status code each request receives.

### 26.2. Using a Barrier to Force Buggy Schedules

The Section 13 example forces two threads to both read `count=0` before writing. This is better than using:

```python
# Unreliable test to trigger a race:
# time.sleep(0.001)
```

because `sleep` only affects timing and does not force operations into the exact schedule being tested.

When testing concurrency with a Barrier, ensure **the number of parties matches available workers** and set appropriate timeouts so tests do not hang forever due to scheduling/design errors.

### 26.3. Stress Tests Do Not Replace Invariant Proofs

Running 10,000 concurrent requests can catch bugs, yet "seeing no error" does not imply **no invalid schedule exists**.

For small segments, you can use model checking, systematic concurrency testing, or analyze possible interleavings. For DB systems, test real isolation levels, commit/rollback, and actual contention scenarios.

### 26.4. Testing Exceptions, Timeouts, and Cancellation

Try:

- One worker throwing an exception while others run.
- Client cancelling a request while waiting on the DB.
- A connection dropping right after sending a write command.
- A task timing out while the server result may still commit.
- A full queue receiving new requests.
- A worker failing to return a lease to the pool.

A system only correct on the "everything succeeds" branch is not yet reliable.

### 26.5. Never Hide Errors with `except Exception: pass`

```python
# Avoid:
# try:
#     await do_work()
# except Exception:
#     pass
```

Swallowing all errors harms observability and can turn failures into "false successes." Handle each error group per contract, record metrics/logs appropriately, and define clear retry/rollback decisions.

### 26.6. Parallel Performance Tests Need Measurement Discipline

A benchmark should:

1. Verify **correctness** first.
2. Run a sequential baseline on the same input.
3. Measure different worker configurations under known load conditions.
4. Separate pool initialization time from steady-state processing time if they represent different workloads.
5. Observe CPU, RAM, GC, bandwidth, process/thread counts, and I/O status.
6. Repeat multiple times and examine distributions rather than one best number.

Do not compare an unoptimized sequential version against an unoptimized parallel version (or vice versa) and draw conclusions about the "nature" of concurrency.

## 27. Integrated Scenario: Processing Book Loan Orders Under Load

Design a service to process book loan orders with three requirements:

- Return results quickly despite querying a DB and an identity service.
- Compute scores/fees for many orders using a relatively heavy algorithm.
- Never create duplicate loans or lend beyond stock when multiple users submit concurrently.

### 27.1. Workflow Diagram

```mermaid
flowchart TD
    IN["HTTP requests"] --> ADMIT["In-flight / queue limit"]
    ADMIT --> GATHER["Concurrent I/O tasks"]
    GATHER --> AUTH["Identity check"]
    GATHER --> BOOK["Read book metadata"]
    AUTH --> JOIN["Combine required data"]
    BOOK --> JOIN
    JOIN --> CPU["CPU workers compute fee/score"]
    CPU --> TRAN["DB transaction conditional update"]
    TRAN --> RESULT{"Commit succeeded?"}
    RESULT -->|No| FAIL["Report error / retry per policy"]
    RESULT -->|Yes| OUTBOX["Reliably record side effects/events"]
    OUTBOX --> RESP["HTTP response"]
```

This diagram is a design model, not a mandatory architecture for every service. In a simple system, fee calculation may be too tiny to justify a CPU pool; calling the function directly may be better.

### 27.2. What Problem Does the Concurrency Part Solve?

Request A can be waiting on the DB while request B already has data ready and gets processed. The network interface does not stall completely just because one request is waiting.

**Benefit:** hides I/O latency, increases capacity to serve multiple advancing requests, and improves responsiveness when the backend has spare capacity.

### 27.3. What Problem Does the Parallelism Part Solve?

If the scoring algorithm is genuinely heavy and divisible/independent, multiple workers can compute across multiple cores at the same instant for multiple orders.

**Benefit:** increases CPU throughput or reduces computation time for divisible problems. Data transfer cost into workers must also be accounted for.

### 27.4. What Problem Does the Transaction Part Solve?

Two concurrent requests can read the same stale inventory. Transactions and conditional updates in the DB decide **which request is allowed to succeed** and whether the final state preserves invariants.

**Benefit:** protects correctness, not merely speeding up execution.

### 27.5. What Problem Does Backpressure Solve?

If incoming requests exceed DB or CPU worker capacity, the system must not hold millions of pending tasks unboundedly. Queue/in-flight limits prevent RAM exhaustion and clarify how to reject or defer under overload.

**Benefit:** stabilizes load and tail latency, even though some requests may have to be **rejected or delayed**.

### 27.6. Result States to Distinguish

| Scenario | Appropriate response per contract |
| --- | --- |
| Invalid request data. | Reject before starting a transaction. |
| Identity lacks permission. | Reject and do not touch inventory. |
| Insufficient books. | Transaction creates no loan; report business reason. |
| Worker scoring fails. | Capture error; do not treat as scored. |
| DB commit fails. | Handle rollback/recovery; do not report false success. |
| Client disconnects after DB commit. | Result may have succeeded; retries need idempotency. |
| DB pool is full. | Apply limit, wait with timeout, or reject per policy. |

### 27.7. An Architecture Can Be Correct Yet Still Slow

If each request needs only 2 ms of CPU yet spends 500 ms waiting for a lock on a hot DB record, adding four CPU cores will not reduce latency. The bottleneck lies in **contention on authoritative state**, not compute capacity.

Conversely, if the DB is very fast yet computation takes 500 ms of CPU on one core, simply adding more waiting coroutines will not make that computation faster.

**Measure the true bottleneck before increasing concurrency or parallelism.**

## 28. Common Misconceptions

| Misconception | Why it is wrong | Accurate understanding |
| --- | --- | --- |
| "Concurrency and parallelism are synonyms." | Concurrency can be interleaved; parallelism is simultaneous execution. | Separate the ability to progress many tasks from truly running at the same instant. |
| "One core cannot have concurrency." | A scheduler/event loop can interleave tasks. | One core can be concurrent without CPU parallelism at the same instant. |
| "Many threads mean many cores." | Threads are contexts; cores are resources. | The OS can schedule many threads on a single core. |
| "Many coroutines mean many threads." | Coroutines are usually scheduled inside an event loop. | Tasks/coroutines do not create threads on their own. |
| "Putting `async` on a function makes CPU run faster." | CPU-heavy functions can block the loop. | Async helps with nonblocking waits and coordination. |
| "Two consecutive `await`s definitely run concurrently." | The second call may only start after the first returns. | Launch independent tasks properly before awaiting results. |
| "A single-threaded event loop has no races." | Interleaving across `await` can cause lost updates. | Protect invariants and yield points. |
| "The GIL guarantees all operations on shared variables are atomic." | The GIL is not a business synchronization contract. | Use appropriate locks/ownership or transactions. |
| "No Python threads can ever run in parallel." | Native code, different implementations, and free-threaded builds can differ. | Identify the exact interpreter/build and workload. |
| "A process pool is always faster than a loop." | IPC, startup, and merging can exceed compute cost. | Benchmark with sufficiently large workloads. |
| "A thread pool completes in submission order." | The scheduler can finish tasks out of order. | Distinguish completion order from API result order. |
| "More workers will always make the DB faster." | DB pools/locks/query capacity are finite. | Bound concurrency and optimize the bottleneck. |
| "Unbounded queues are good because no requests are dropped." | Memory and latency can grow without bound. | Use admission control/backpressure. |
| "Adding a lock fixes all concurrency bugs." | Wrong lock scope, order, or hold time can still fail. | Analyze invariants, deadlocks, and ownership. |
| "Atomic increment guarantees non-negative stock." | Two atomic decrements can still reach -1. | Use conditional check-and-update in the same boundary. |
| "A lock in process A protects process B too." | Not the same synchronization object. | Synchronize at the exact shared scope. |
| "Cancelling a task makes external side effects vanish." | The DB/network may have already received the request. | Cleanup, transactions, and idempotency. |
| "No races in 100 test runs means the code is safe." | Buggy schedules can be rare and hard to trigger. | Use controlled schedule tests and invariant proofs/checks. |
| "Four cores always yield 4× speedup." | Serial fractions and overhead exist. | Apply Amdahl's law and measure in practice. |
| "High throughput always means low latency." | Queues and contention can inflate p99. | Measure throughput, latency, and error rate together. |
| "Data parallelism can merge results in any order." | Many reductions are neither associative nor commutative. | Prove the merge rules. |
| "Message queues automatically guarantee exactly-once." | Retries/network failures can cause duplicates. | Specify delivery guarantees and deduplication. |
| "More machines always finish faster." | Network/sync overhead and shared bottlenecks add cost. | Distribute only when benefits outweigh costs. |
| "Responsive means fast." | A long computation yielding frequently keeps UI smooth yet finishes slowly. | Measure responsiveness and completion time separately. |

## 29. Practice Exercises with Solutions

### Exercise 1 — Interleaved or Parallel?

A single-core CPU runs:

```text
t1: A; t2: B; t3: A; t4: B
```

Do the two tasks have **concurrency**, **parallelism**, or both?

**Answer:** they have concurrency because both tasks interleave and progress over a time interval; there is no parallel execution of A and B on one core at the same instant under this model.

### Exercise 2 — Two Cores Running Together

A machine has two cores: core 0 runs A, core 1 runs B during the same 10 ms window. What form is this?

**Answer:** true parallelism, and A/B can be organized as concurrent tasks. This does not prove total time of A/B drops by exactly half, as it still depends on load/memory.

### Exercise 3 — Does Waiting for I/O Overlap?

Three independent requests take 100 ms, 150 ms, and 120 ms of network wait time respectively. Assume negligible computation, no contention/overhead, and all three can start at once. Estimate:

- Running sequentially.
- Running concurrently and waiting for all.

**Guided Answer:** sequential is near 370 ms; ideal concurrent is near 150 ms, the longest wait time. Do not treat the idealized model as a real server SLA.

### Exercise 4 — Many Threads on One Core

A program has 20 CPU-bound threads on a machine allocated only one CPU core. Can we claim computation is 20× faster?

**Answer:** no. Threads share CPU resources; context switching adds overhead. Measure, and look for ways to use multiple real cores if the workload allows.

### Exercise 5 — Identifying I/O-Bound

Task A spends 95% of its time waiting on the DB. Task B spends 95% of its time computing in a loop. Which task generally benefits from overlapping many waiting requests?

**Answer:** A is the clearer candidate for I/O concurrency; speeding up B generally requires parallel CPU or a better algorithm, depending on environment and divisibility.

### Exercise 6 — A Task Is Not a Thread

A server has 10,000 coroutines waiting on sockets, while the main event loop runs on one thread. Must there exist 10,000 OS threads?

**Answer:** no. Coroutines/tasks are logical units that can be scheduled across a small number of threads. Connection counts and memory remain resources to manage.

### Exercise 7 — Are Two `await`s Concurrent?

```python
async def f():
    a = await fetch("A")
    b = await fetch("B")
    return a, b
```

Suppose `fetch` returns after waiting on the network. Have the two fetches been started concurrently?

**Answer:** no; call B only executes once call A finishes. To overlap them, both must be created/scheduled before awaiting individual results, e.g., using `asyncio.gather` for independent operations.

### Exercise 8 — `async` Yet Blocking

```python
import time


async def f():
    time.sleep(0.5)
```

Why can this function make the event loop unresponsive?

**Answer:** `time.sleep` blocks the executing thread. The `async` keyword does not automatically turn blocking calls into nonblocking ones. Use the corresponding async API, e.g., `await asyncio.sleep` for simulated timers.

### Exercise 9 — Choosing Threads or Processes

An application has two types of work:

1. Reading many URLs via a blocking HTTP library.
2. Computing pure-Python CPU-bound statistics on many very large data chunks in a CPython build with a GIL.

Choose execution approaches to test.

**Guided Solution:** (1) consider a thread pool with bounded concurrency; (2) consider a process pool or suitable native computation to use multiple cores. Measure overhead and real speed, especially data transfer costs.

### Exercise 10 — Is the GIL an Application Lock?

Two threads on CPython with a GIL execute:

```python
old = shared["count"]
shared["count"] = old + 1
```

Can we claim lost updates never happen because of the GIL?

**Answer:** no. That is a **sequence of operations**, with no atomicity guarantee for the whole read–modify–write. Use a lock/atomic as required, or design a single owner.

### Exercise 11 — Reproducing a Race with a Barrier

In the Section 13 example, two threads read `count=0`, wait on the Barrier, and write `old+1`. What is the final value?

**Answer:** 1. Both workers read the same old value and both wrote 1; this is an **intentionally induced** lost update bug. After wrapping both read and write in a lock, the expected result is 2.

### Exercise 12 — Barrier and Deadlock

A thread pool has `max_workers=1`, while the first task calls `Barrier(2).wait()` and the second task sits in the queue. What can happen?

**Answer:** the first task waits for the second party, yet the pool has no worker left to run the second task; it can hang indefinitely without a timeout/cancellation mechanism. Ensure enough workers for all participants or redesign synchronization.

### Exercise 13 — Read–Modify–Write Needs One Critical Section

With `balance=10`, two tasks attempt to withdraw 7. Why is locking only around the assignment `balance = new` insufficient?

**Guided Solution:** both can read 10 and both conclude there are sufficient funds before assigning. You must protect **both the check condition and the update together**, or use a transaction at the state source.

### Exercise 14 — Atomic Decrement Can Still Go Negative

Stock is 1; two tasks both execute an atomic decrement of one unit. Can the final result be -1?

**Answer:** yes, if there is no condition blocking the decrement when stock is insufficient. Atomicity of subtraction prevents lost updates but does not automatically protect the invariant `available >= 0`.

### Exercise 15 — Local Locks with Multiple Processes

A server runs four processes, each with its own `lock = threading.Lock()` variable. All four processes update the same DB table. Do those locks prevent other processes from writing concurrently?

**Answer:** no. Locks reside in separate address spaces and do not coordinate on the DB. Use DB transactions/locking or an appropriately designed shared coordinator.

### Exercise 16 — Deadlock from Lock Ordering

Task A holds X and waits for Y; Task B holds Y and waits for X. Propose a rule to reduce the risk.

**Answer:** mandate that every task needing both must acquire X before Y; when all follow this rule, circular waits from reversed lock order in this scenario are eliminated. Other deadlocks can still exist if other resources/wait paths remain.

### Exercise 17 — Starvation and Fairness

A scheduler always prioritizes VIP requests. Normal requests keep sitting in the queue unserved because VIP requests arrive nonstop. What is this?

**Answer:** **starvation**. Quotas, aging, weighted fair scheduling, or an appropriate policy can be used if service times must be guaranteed for normal requests.

### Exercise 18 — Livelock vs. Deadlock

Two workers always detect contention, simultaneously retry, and collide again; CPU stays busy without finishing work. What bug is this?

**Answer:** **livelock**. It differs from deadlock in that actions keep happening without useful progress. Backoff, leader selection, or protocol ordering may be considered.

### Exercise 19 — Message Queues Do Not Guarantee Exactly-Once

A worker processes an "increment stock by 1" message and loses connection before the broker receives ACK. The broker redelivers the message. What is the risk?

**Answer:** incrementing stock twice. Handle duplicates using message/request IDs, idempotency, or transactions tied to processed state per design.

### Exercise 20 — Bounded Queues

A producer sends 100 jobs/sec; a consumer steadily finishes 80 jobs/sec. Without intake limits, what trend does the queue exhibit?

**Answer:** it grows by about 20 jobs/sec on average in the simple steady model, so latency and waiting memory grow over time. Slow down the producer, increase real capacity, or apply backpressure/admission control.

### Exercise 21 — What Does a Semaphore Limit?

In `asyncio`, five coroutines are created and share `asyncio.Semaphore(2)` around a DB call. What does the semaphore limit?

**Answer:** at most two coroutines **simultaneously inside the protected section**. It does not limit total created coroutines or queue length ahead of it; admission must be controlled separately.

### Exercise 22 — Does Cancellation Roll Back the DB?

An HTTP client disconnects while the server has already sent a DB commit command. The request-handling coroutine is cancelled. Can we conclude the transaction rolled back?

**Answer:** no. The DB may have committed or still be processing; client-side outcome may be **uncertain**. Status query policies, idempotency keys, transaction handling, and cleanup are needed.

### Exercise 23 — Amdahl Speedup

A program has 20% sequential time and 80% ideally linearly speedable work. With four compute units, what is the ideal speedup?

**Guided Solution:**

\[
S(4)=\frac{1}{0.2+0.8/4}=2.5.
\]

It does not reach 4 because of the serial fraction. This is an idealized model ignoring overhead.

### Exercise 24 — Amdahl Limit

In Exercise 23, if the worker count grows very large, can speedup exceed 5× under Amdahl's model for a fixed workload?

**Answer:** no. The serial portion \(s=0.2\) imposes a limit of \(1/s=5\). Exceeding it requires changing the algorithm, reducing the serial portion, or changing workload assumptions.

### Exercise 25 — Parallel Efficiency

A program takes 10 seconds sequentially and 4 seconds on four cores. What are speedup and efficiency by definition?

**Answer:** speedup \(10/4=2.5\); efficiency \(2.5/4=0.625\), or 62.5%. This metric alone does not pinpoint where overhead resides.

### Exercise 26 — Little's Law

A steady-state system completes an average of 100 requests/sec, with each request staying in the system 0.2 seconds. What is the average number of requests in the system?

**Answer:** \(L=\lambda W=100\times0.2=20\). This is a **long-term average** under appropriate assumptions, not an exact count at every instant.

### Exercise 27 — Increasing Concurrency When DB Is Saturated

A DB is at its 100 queries/sec limit; you increase in-flight requests from 100 to 5,000. What can happen?

**Guided Solution:** throughput may not increase significantly; queue depth, memory, contention, timeouts, and p99 may spike. Load limiting, query/index optimization, or scaling the bottleneck capacity is needed.

### Exercise 28 — Task Parallelism and Data Parallelism

Classify:

- Concurrently calling an identity service and a book-check service.
- Splitting a large table into eight chunks, summing each chunk together, then merging.

**Answer:** the first is **task-level concurrency/parallelism** across two distinct functions; the second is **data parallelism**. Both only achieve true CPU parallelism when executed across compute units simultaneously.

### Exercise 29 — Non-Associative Merge Operation

A pipeline splits a number sequence and uses subtraction to merge results under arbitrary parenthesization. Is this guaranteed correct by properties of subtraction?

**Answer:** no, because subtraction is not associative. For instance, \((10-3)-2=5\) differs from \(10-(3-2)=9\). Merging rules must be specified correctly and ordering/grouping preserved per spec.

### Exercise 30 — Parallelizing Median Calculation

You compute medians of individual chunks and average those chunk medians as the global median. Is this valid for all datasets?

**Answer:** no. Medians cannot be merged by averaging chunk medians in general; appropriate algorithms and sufficient information are required to compute a global median.

### Exercise 31 — Partial Worker Failure in Distributed Systems

Worker A reports completion; worker B loses network connectivity before returning its result. Can the coordinator assume B processed nothing and retry without checking?

**Answer:** no. B may have finished processing and lost the response. If side effects exist, retries must rely on idempotency, job identifiers, committed status checks, or recovery protocols.

### Exercise 32 — Completion Time vs. Responsiveness

An application splits a long computation into many segments and frequently yields the event loop to the UI. Total compute time does not decrease, yet the UI is smoother. What is this a benefit of?

**Answer:** **concurrency/cooperative scheduling** helping responsiveness. CPU parallelism is not required; reducing completion time must be measured separately.

### Exercise 33 — When to Choose Sequential?

A function just sums 100 integers in memory, performs no I/O, has no tight deadline, and has nothing else to do concurrently. Must you use a process pool?

**Answer:** no. Initialization/dispatch/merge overhead may exceed the addition itself. Simple sequential execution is usually appropriate; optimize only after measuring.

### Exercise 34 — Does a Thread Pool Run Side Effects in Input Order?

`ThreadPoolExecutor.map` is called with A, B, C; each function writes a line to a file or a shared list. Is it guaranteed side effects always occur A→B→C?

**Answer:** no. The API can **return results** in input order without forcing tasks to execute/finish in that order. If write order is required, use an explicit owner or sequential write mechanism.

### Exercise 35 — Choosing CPU Parallelism Level

A machine has 8 logical CPUs, but the process is limited by its container to 2 CPUs. Should you default to starting 8 CPU-bound processes expecting an 8× speedup?

**Answer:** no. Consider **actual CPU quota/affinity**, SMT, memory bandwidth, and workload. Use measurements and appropriate worker caps rather than reading only host logical core count.

### Exercise 36 — Priority Inversion

A high-priority task waits on a mutex held by a low-priority task; a medium-priority task keeps running and starves the low-priority task of CPU. Name this phenomenon.

**Answer:** **priority inversion**. Priority inheritance or suitable synchronization policies can be considered if supported by the runtime/OS; it is not solved automatically by increasing concurrency.

### Exercise 37 — Does a Functional Core Help Concurrency?

Two independent workers calculate fees using a pure function taking immutable arguments. Why is this typically easier to split than a function mutating global variables?

**Guided Solution:** there is no shared mutable state needing coordination inside the compute core; outputs depend only on inputs, making tasks easy to run independently, retry, or test. Still, workers writing to the same DB must protect transactions.

### Exercise 38 — Classifying Four Measures

Match each measure to its primary goal:

1. Create multiple coroutines to wait on multiple HTTP requests.
2. Split a dataset across CPU chunks on multiple cores.
3. Use `UPDATE ... WHERE available >= quantity` inside a transaction.
4. Bound a queue to 500 items and return errors on overload.

**Answer:** (1) I/O concurrency; (2) CPU parallelism; (3) **protecting data invariants** in the DB; (4) **backpressure/admission control**. The four measures complement rather than replace each other.

## 30. Implementation Checklist

| Question | Criterion to meet |
| --- | --- |
| Is the primary goal of concurrency clear? | Know whether you need responsiveness, hiding I/O, or handling many waiting tasks. |
| Is the primary goal of parallelism clear? | Know whether you need extra CPU capacity and have independently divisible work. |
| Is there a sequential baseline? | Have timing, verified output, inputs, and measurement conditions. |
| Has the bottleneck been identified? | Distinguish CPU, network, disk, DB, locks, and queues. |
| Is the task/thread/process/coroutine model accurate? | Do not assume one task equals one core/thread. |
| Is the actual allocated core count known? | Account for CPU quota, affinity, SMT, and shared load. |
| Is I/O code genuinely nonblocking? | Do not place blocking calls inside a loop expecting them to yield. |
| Are dependent tasks awaited in the right order? | Do not run steps needing data before that data is ready. |
| Does shared mutable state have a clear owner? | Use locks, atomics, message passing, or designs avoiding sharing. |
| Does synchronization cover the whole invariant? | Do not lock only an assignment inside a read–modify–write. |
| Are there deadlock/livelock/starvation risks? | Apply lock ordering, timeouts, and appropriate fairness rules. |
| Are there queue/in-flight limits? | Do not accept unbounded work beyond backend capacity. |
| Is there a cancellation policy? | Cancelled tasks must clean up and handle external side effects. |
| Are child tasks managed? | Have an owner, await completion, and handle errors structurally. |
| Are DB/network pools sized and bounded? | Do not spawn far more workers than resource capacity. |
| Where is DB state protected? | Transactions/conditional updates/constraints covering all writers. |
| Are retry/idempotency handled? | Prevent duplicate side effects after timeouts or lost responses. |
| Are parallel results merged properly? | Check associativity, ordering, and numerical precision. |
| Are throughput and latency measured together? | Observe median/p95/p99, queues, and error rates. |
| Have worker counts been benchmarked? | Include startup/IPC as applicable, across multiple runs. |
| Are bad execution schedules tested? | Use Barriers/controlled race testing and invariant checks. |
| Are failures/cancellations/high load tested? | Check rollback, cleanup, full queues, and client disconnects. |
| Is a simpler sequential solution sufficient? | Do not add parallelism just to add complexity. |

## 31. Summary

**Concurrency** and **parallelism** are related yet solve different questions:

- **Concurrency:** "How do we organize multiple tasks so they can progress over the same period, especially while one is waiting?" It can be achieved via interleaving on one core with thread scheduling or an event loop.
- **Parallelism:** "How do we execute multiple computations at the exact same instant across multiple compute units?" It depends on divisible work, execution resources, and coordination costs.
- **Asynchrony:** "How do we initiate/await results without unnecessarily blocking the coordinating flow?" This technique often supports concurrency and **does not automatically create CPU parallelism**.

For **I/O-bound workloads**, thread pools or async I/O can overlap wait times; for **CPU-bound workloads**, examine algorithm divisibility and workers actually running across multiple cores. In Python, the GIL's impact must be evaluated by **interpreter, build, and libraries**, rather than applying one blanket slogan everywhere.

Equally important as speed is **correctness**:

- **Interleaving** alone can cause lost updates; two cores running simultaneously are not needed.
- Locks, atomic operations, immutable state, and message passing reduce risk within their proper scopes, yet do not replace **DB transactions** when multiple processes/machines update an authoritative source of state.
- Queue, connection pool, and worker limits along with backpressure policies are essential for concurrency to behave **stably under load**, not only in low-request demos.
- Cancellation, timeouts, and retries must pair with **resource ownership, rollback, and idempotency**, since an external operation may have completed even if the caller received no response.
- **Amdahl's law** limits speedup when a serial portion exists; **Little's law** relates work in the system to throughput and wait time in a steady system. Never evaluate using thread counts, process counts, or CPU utilization alone.

When designing a feature, ask yourself: **"Is the work limited by I/O waiting or computation? Which independent branches can actually overlap or run in parallel? What state is shared and what protects invariants? How are resources/queues bounded? How will I measure correctness, throughput, and latency?"**. Answering those questions properly lets you wield concurrency and parallelism as **two tools solving two classes of problems**, rather than mistaking them for a generic speedup trick.