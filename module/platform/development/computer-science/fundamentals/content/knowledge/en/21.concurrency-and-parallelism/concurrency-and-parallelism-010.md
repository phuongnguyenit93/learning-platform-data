# Asynchrony, Event Loops, and Backpressure

A server may hold thousands of open connections concurrently, yet each connection spends most of its lifetime **waiting on networks, storage, or databases**. Dedicating a blocking thread to wait on every single request consumes substantial memory and context-switching overhead. **Asynchronous programming** offers an alternative: when a task cannot proceed because it is waiting, it **yields execution control** so the runtime can advance other tasks.

Asynchrony does not invent extra CPU cores or make raw arithmetic faster. Whenever new arrivals consistently outpace processing capacity—whether using coroutines, threads, or workers—an **unbounded queue** still grows endlessly, exhausting RAM and inflating latency. Sound asynchronous architecture therefore requires **backpressure**: throttling or bounding incoming work rather than admitting requests unconditionally.

This lesson belongs to the **Concurrency and Parallelism** chapter of **COMPUTER_SCIENCE_FUNDAMENTALS**, connecting computational thinking, data representation, logic, algorithms, data structures, and complexity to operating systems, networking, databases, and real-world architectures. Python snippets focus on **`asyncio`**, while the core principles apply broadly to servers, streaming pipelines, message brokers, and distributed systems under each platform's guarantees.

## 1. Learning Objectives

After this lesson, you will be able to:

1. Distinguish **synchronous, asynchronous, concurrency, parallelism**, and **non-blocking I/O**.
2. Explain **event loops**, ready tasks, waiting tasks, and event sources that wake them.
3. Understand **coroutines**, **`Task`**, **`Future`**, **`await`**, **`create_task`**, **`gather`**, and **`TaskGroup`** in Python.
4. Explain why **`await` does not automatically execute work in parallel across multiple cores**.
5. Identify the harm of **blocking calls inside event loops**, CPU-bound loops, and synchronous SDKs.
6. Apply **timeouts**, **cancellation**, **`Semaphore`**, and **bounded `Queue`** correctly.
7. Analyze **backpressure** in terms of arrival rate, service rate, queue size, latency, and RAM.
8. Design **producer–consumer** pipelines with bounded in-flight work and clean shutdown.
9. Contrast **buffering, batching, throttling, rate limiting, load shedding**, and backpressure.
10. Understand **`drain`** on network write streams, buffer layering, and what needs measuring.
11. Describe the interplay of **retries, timeouts, deadlines, cancellation, and idempotency** across networks and databases.
12. Diagnose forgotten tasks, unbounded fan-out, swallowed cancellations, hung `queue.join()`, and dirty shutdowns.
13. Apply **Little's Law** to estimate in-flight work and verify steady-state assumptions.
14. Select key monitoring metrics: queue depth, oldest age, in-flight count, throughput, p95/p99, and wait times.
15. Architect high-concurrency services with bounded memory, strict resource limits, and data correctness.

## 2. Four Frequently Confused Concepts

| Concept | Core Question | Example |
| --- | --- | --- |
| **Synchronous** | Must the caller wait for the result before continuing its current control flow? | Synchronous file read function |
| **Asynchronous** | Can the task suspend while waiting and resume upon an event/completion? | Coroutine awaiting a socket |
| **Concurrency** | Are multiple tasks making progress or interleaved over overlapping intervals? | Event loop multiplexing many requests |
| **Parallelism** | Are multiple tasks genuinely executing simultaneously on distinct execution units? | Multiple CPU cores running computations |

A program can be **asynchronous and concurrent without running Python code in parallel across cores**. Conversely, multiple parallel OS processes need not use `async/await` at all.

### 2.1. Example: Waiting on Two Services

Suppose results are needed from two independent services, each taking roughly one second to reply:

- Sequential synchronous calls: request 1 then request 2, totaling near two seconds plus overhead.
- Concurrent asynchronous calls: overlapping wait times approach the duration of the slower service if network and servers allow.

This is an **idealized illustration**. Shared dependencies, connection caps, or server throttling can alter actual totals significantly.

### 2.2. Async Is Not Equivalent to Multi-Threading

An event loop can multiplex coroutines on **a single OS thread**, switching tasks at suspension points instead of allocating an OS thread per connection.

### 2.3. Async Does Not Mean Non-Blocking at Every Layer

An `async def` function may still invoke a blocking library internally, freezing the entire event loop. Inspect **actual I/O and CPU behavior**, not merely the `async` keyword.

## 3. Why Do I/O Tasks Benefit from Asynchrony?

A networked request typically follows:

~~~text
Prepare request
  -> Write bytes to socket
  -> Wait for server reply
  -> Read response
  -> Decode and handle result
~~~

During **waiting for reply**, application CPU time is minimal compared with network latency.

### 3.1. Per-Request Blocking Design

~~~text
Request A: CPU 2 ms -> I/O wait 200 ms -> CPU 3 ms
Request B: CPU 2 ms -> I/O wait 200 ms -> CPU 3 ms
~~~

Processed sequentially on a single blocking thread, Request B cannot start until A finishes.

### 3.2. Overlapping Wait Intervals

~~~text
Time →
A: [CPU][-------- network wait --------][CPU]
B:       [CPU][-------- network wait --------][CPU]
C:             [CPU][-------- network wait --------][CPU]
~~~

While A waits, the event loop runs B or C. The speedup comes from **overlapping I/O waits**, not running individual CPU steps faster.

### 3.3. Prerequisites for Async Benefits

- Multiple I/O operations able to wait independently.
- Drivers and libraries providing true non-blocking integration.
- Handlers not hogging the event loop with synchronous work.
- Sufficient RAM, file descriptors, and connection limits.
- Long-term arrival rate staying within downstream processing capacity.

## 4. What Is an Event Loop?

An **event loop** schedules runnable tasks and tracks tasks suspended on pending events.

Simplified model:

~~~mermaid
flowchart TD
    READY["Ready queue"] --> EXEC["Run task step / callback"]
    EXEC --> DECIDE{"Completed or needs wait?"}
    DECIDE -->|Done| DONE["Finish / return result"]
    DECIDE -->|Await I/O / timer / Future| WAIT["Register wait state"]
    WAIT --> EVENT["Event ready / Future resolved"]
    EVENT --> READY
    DECIDE -->|More ready work| READY
~~~

This conceptual diagram shows how the loop **picks and resumes** tasks; individual runtimes differ in internal queues, priorities, and callback mechanisms.

### 4.1. Ready vs. Waiting

- **Ready:** eligible to resume immediately on the loop.
- **Waiting:** suspended pending a Future, timer, lock, network data, or another condition.

### 4.2. Event Loops Need Not Busy-Spin

When no tasks are ready, an event loop uses OS wait primitives to sleep until an I/O event or timer fires rather than spinning 100% CPU.

### 4.3. Who Runs the Loop?

In Python, **`asyncio`** supplies the event loop, `Task`, `Future`, and sync primitives. Browsers use their JS event loops with task/microtask queues; Node.js coordinates via libuv and OS I/O. Each runtime enforces **its own scheduling rules**.

## 5. Role of the OS: Readiness vs. Completion

To monitor many sockets efficiently, event loops query the OS for **I/O readiness** or **I/O completion**, depending on platform.

Common OS mechanisms:

- **`select` / `poll`:** checks descriptor readiness across sets.
- **`epoll`:** scalable event notification on Linux.
- **`kqueue`:** scalable event queue on BSD/macOS.
- **`IOCP`:** completion notification for async I/O on Windows.
- Newer interfaces like **`io_uring`** on Linux introduce distinct models not used identically by all runtimes.

### 5.1. Readiness vs. Completion

- **Readiness-based:** OS notifies that a non-blocking read/write attempt on a socket can proceed now.
- **Completion-based:** OS notifies that an asynchronous I/O operation has already completed into/from buffers.

Which path is used depends on OS capabilities and loop implementation.

### 5.2. Not All I/O Shares Identical Non-Blocking Semantics

Network sockets, regular disk files, pipes, and devices behave differently. Never assume regular disk **`read()`** operations behave like non-blocking network sockets under `epoll`/`kqueue`.

### 5.3. DMA Does Not Replace the Event Loop

DMA handles hardware memory transfers; an event loop is **software task scheduling**. Both cooperate in the I/O stack yet exist at completely different layers.

## 6. Coroutines: Suspendable Units of Execution

In Python:

~~~python
import asyncio

async def greet():
    print("Start")
    await asyncio.sleep(0.1)
    print("End")

asyncio.run(greet())
~~~

Defining `async def` creates a coroutine function; calling it produces a **coroutine object** scheduled only once awaited or wrapped in a `Task`.

### 6.1. What `await` Means

**`await`** retrieves the result of an awaitable per Python's protocol, and **may** yield control if the awaited result is not ready yet.

Never assume **every `await` always yields**: if the awaited object is already completed, execution can continue immediately without switching tasks.

### 6.2. Calling a Coroutine Does Not Run It Automatically

~~~python
async def work():
    print("Running work")

coroutine = work()
# Only creates the coroutine object; body has not executed yet.
~~~

Without awaiting or scheduling it, the body never runs—and Python commonly emits an unawaited-coroutine warning.

### 6.3. Resumption State

While suspended, the runtime retains the coroutine's instruction pointer, locals, and pending awaitable—avoiding allocating a dedicated native OS thread stack for every waiting coroutine.

## 7. `Task`: A Scheduled Coroutine

**`asyncio.Task`** wraps a coroutine so the event loop drives its progress concurrently.

~~~python
import asyncio

async def worker(name, delay):
    print("Start:", name)
    await asyncio.sleep(delay)
    print("Done:", name)
    return name

async def main():
    first = asyncio.create_task(worker("A", 0.2))
    second = asyncio.create_task(worker("B", 0.1))

    a = await first
    b = await second
    print(a, b)

asyncio.run(main())
~~~

Even though `await first` appears before `await second`, both tasks were already scheduled by `create_task`, allowing B to complete before A.

### 7.1. Tasks vs. Synchronous Function Calls

- Synchronous call: executes immediately along the current call stack until return or exception.
- Creating a `Task`: schedules the coroutine on the loop so it interleaves with peers across suspension points.

### 7.2. Never Fire-and-Forget Tasks Unmonitored

Unawaited background tasks can:

- Drop unhandled exceptions silently.
- Get abruptly cancelled on scope/application teardown.
- Leak unbounded RAM without lifecycle limits.
- Leave work half-finished at shutdown.

**Task creation requires clear ownership for awaiting, harvesting errors, cancelling, or cleanup.**

### 7.3. Event Loops Are Not Preemptively Fair

A coroutine executing uninterrupted CPU loops never yields control, starving every other task on that loop. Many tasks never guarantee fair CPU sharing unless tasks cooperate at suspension points.

## 8. Overlapping Async I/O vs. Sequential Execution

This code uses timers to illustrate **wait overlapping**, not real network throughput.

~~~python
import asyncio
from time import perf_counter

async def slow_io_simulation(name, delay):
    await asyncio.sleep(delay)
    return f"{name}-done"

async def sequential():
    a = await slow_io_simulation("A", 0.2)
    b = await slow_io_simulation("B", 0.2)
    return a, b

async def concurrent():
    return await asyncio.gather(
        slow_io_simulation("A", 0.2),
        slow_io_simulation("B", 0.2),
    )

async def main():
    start = perf_counter()
    print(await sequential(), perf_counter() - start)

    start = perf_counter()
    print(await concurrent(), perf_counter() - start)

asyncio.run(main())
~~~

Ideal elapsed times:

- Sequential: roughly **0.4 seconds**.
- Concurrent: roughly **0.2 seconds**.

Real timings depend on timer resolution, scheduler overhead, and system load.

### 8.1. Why `gather` Overlaps Execution

`gather` schedules all passed awaitables concurrently; while one sleeps, others advance.

### 8.2. No Automatic Speedup for CPU-Bound Loops

If two functions run long pure-Python computation loops without `await`, `gather` runs them back-to-back on the loop thread—not in parallel across CPU cores.

## 9. `await` Does Not Spawn Parallel Threads

Example:

~~~python
async def compute():
    total = 0
    for value in range(10_000_000):
        total += value
    return total
~~~

Despite `async def`, the loop has zero suspension points and hogs the event loop until finished.

### 9.1. Handling CPU-Bound Work

- Improve the algorithm.
- Use optimized native extensions releasing the GIL where appropriate.
- Offload pure-Python CPU work to a **process pool**, accounting for IPC overhead.
- Use thread pools for blocking sync APIs or GIL-releasing native routines.
- Isolate heavy compute in dedicated worker services.

### 9.2. Adding `await asyncio.sleep(0)` Alone Is Insufficient

Inserting `await asyncio.sleep(0)` yields periodically so other tasks get turns, yet **total CPU operations remain identical** and a single-threaded loop still gains no multi-core parallelism while paying extra scheduling overhead.

### 9.3. Always Bound Worker Concurrency

Offloading 10,000 heavy tasks to an executor does not run 10,000 simultaneously efficiently. Executors use bounded workers and queues—manage RAM, CPU quotas, and backpressure.

## 10. Blocking Calls Inside the Event Loop

Classic mistake:

~~~python
import asyncio
import time

async def bad_task():
    time.sleep(2)  # Blocks the event loop's OS thread.
    return "done"

async def main():
    await asyncio.gather(bad_task(), bad_task())

asyncio.run(main())
~~~

Each `time.sleep(2)` blocks the thread driving the event loop, totaling near four seconds instead of overlapping like `asyncio.sleep(2)`.

### 10.1. Why Avoid `time.sleep` in Coroutines?

`time.sleep` halts the OS thread directly instead of registering a cooperative timer with the event loop.

### 10.2. Using `asyncio.sleep` Instead

~~~python
async def good_task():
    await asyncio.sleep(2)
    return "done"
~~~

Awaiting the loop timer suspends just this coroutine so peers continue running.

### 10.3. Blocking Is Not Just `sleep`

- Synchronous socket reads/writes.
- Synchronous database drivers waiting on server replies.
- Large CPU-bound JSON/compression/parsing loops.
- Huge synchronous disk file I/O.
- Using blocking thread locks directly inside coroutines.

Audit the **entire call stack**, not just top-level signatures.

## 11. `to_thread`: Integrating Synchronous Calls When Appropriate

Python provides **`asyncio.to_thread`** to offload blocking synchronous functions to a thread executor.

~~~python
import asyncio
import time

def blocking_io():
    time.sleep(0.2)
    return "I/O result"

async def main():
    result = await asyncio.to_thread(blocking_io)
    print(result)

asyncio.run(main())
~~~

### 11.1. When Is It Useful?

Legacy synchronous I/O libraries lacking async versions can be moved off the loop thread to keep other coroutines responsive.

### 11.2. Limitations

- `to_thread` does not offer infinite concurrency; thread pools have finite limits and overhead.
- Shared data accessed across threads still requires proper synchronization.
- Under standard GIL-enabled CPython, pure-Python CPU work inside `to_thread` rarely scales across CPU cores.
- **Cancelling the awaiting coroutine** does not automatically abort the function running inside the worker thread; build cooperative cancellation if needed.

### 11.3. File I/O Paths Vary

Regular disk reads via synchronous OS syscalls can still block OS threads. Async file libraries often offload to thread pools or platform APIs—never assume `await read_file` works identically to socket readiness.

## 12. `create_task`, `gather`, and `TaskGroup`: Lifecycle Matters

Three tools serve related yet distinct roles:

| Construct | Typical Purpose | Key Caveat |
| --- | --- | --- |
| **`create_task(coro)`** | Schedules a coroutine onto the loop | Caller owns awaiting, errors, and cancellation |
| **`gather(...)`** | Awaits multiple awaitables returning results in input order | Exception and sibling cancellation depend on flags and API |
| **`TaskGroup`** | Structured lifetime scope owning child tasks | Non-cancellation error in one child triggers group cleanup/cancellation |

### 12.1. `gather` Preserves Input Order

~~~python
import asyncio

async def work(name, delay):
    await asyncio.sleep(delay)
    return name

async def main():
    answers = await asyncio.gather(
        work("slow", 0.2),
        work("fast", 0.05),
    )
    print(answers)  # ['slow', 'fast']

asyncio.run(main())
~~~

Results match **input argument order**, not completion order.

### 12.2. `gather` and Exceptions

By default, when one awaitable raises, `gather` propagates that exception to the caller **without cancelling remaining sibling tasks automatically like `TaskGroup`**. Do not rely on `gather` alone for sibling cleanup unless explicitly handled.

### 12.3. `TaskGroup` in Python 3.11+

~~~python
import asyncio

async def fetch_item(name):
    await asyncio.sleep(0.05)
    return name.upper()

async def main():
    async with asyncio.TaskGroup() as group:
        a = group.create_task(fetch_item("a"))
        b = group.create_task(fetch_item("b"))

    # Leaving context guarantees all group tasks succeeded.
    print(a.result(), b.result())

asyncio.run(main())
~~~

If any child fails with a non-cancellation exception, **`TaskGroup`** cancels siblings and raises an exception group cleanly. This embodies **structured concurrency**: the enclosing scope owns child lifetimes.

## 13. Structured Concurrency: Never Orphan Background Work

A common anti-pattern spawns unowned tasks inside a request handler:

~~~text
Request starts
  ├── spawns Task A
  ├── spawns Task B
  └── returns HTTP response immediately
        Tasks A/B continue running with no lifecycle owner
~~~

If business correctness requires A and B to finish before replying, that design fails.

### 13.1. Ownership Questions

Every task scope must know:

- Which child tasks belong to it?
- When is the scope considered complete?
- If one child fails, should peers continue or cancel?
- What happens on client disconnect or request timeout?
- Who captures logs and unhandled exceptions?
- How are tasks cancelled and drained on shutdown?

### 13.2. When Background Tasks Are Valid

Work outliving a request (like sending confirmation emails) is valid only when **ownership transfers explicitly** to a supervised worker or durable queue—not an untracked `create_task`.

### 13.3. Task Lifetimes Are Not DB Transactions

`TaskGroup` scopes coroutine lifecycles in one event loop; it does not turn a chain of DB updates and email sends into an **atomic transaction**.

## 14. Cancellation Is Cooperative

Request cancellation via:

~~~python
task.cancel()
~~~

In `asyncio`, cancellation injects **`CancelledError`** into the coroutine when it resumes—usually at an `await` point. It is **cooperative**, unlike killing an OS process.

### 14.1. Cleanup via `finally`

~~~python
import asyncio

async def background():
    try:
        while True:
            await asyncio.sleep(1)
    finally:
        print("Cleaning up resources")

async def main():
    task = asyncio.create_task(background())
    await asyncio.sleep(0.05)
    task.cancel()
    try:
        await task
    except asyncio.CancelledError:
        print("Confirmed cancelled")

asyncio.run(main())
~~~

### 14.2. Never Swallow `CancelledError` Carelessly

Catching and discarding cancellation breaks timeouts, `TaskGroup`, and graceful shutdown. After running cleanup, **re-raise `CancelledError`** normally.

### 14.3. `finally` Is Not Guaranteed Under Hard Kills

If the OS kills the process (`SIGKILL`) or power fails, `finally` never runs. Durable state requires transactions, logs, and crash recovery.

### 14.4. Never Assume a Cancelled Task Did Nothing

A task may have completed partial I/O or committed a DB write prior to cancellation. **Cancellation does not undo completed external side effects.**

## 15. Timeouts and Deadlines

A **timeout** bounds waiting on a single operation. A **deadline** specifies the absolute time bound for the entire request workflow.

In Python 3.11+:

~~~python
import asyncio

async def slow_call():
    await asyncio.sleep(2)
    return "ok"

async def main():
    try:
        async with asyncio.timeout(0.2):
            return await slow_call()
    except TimeoutError:
        return "timed out"

print(asyncio.run(main()))  # timed out
~~~

### 15.1. Local Timeouts Do Not Automatically Abort Remote Execution

Cancelling the waiting task locally does not stop a remote server that already received and processed the request. Payments or DB commits do not auto-rollback on caller timeout.

### 15.2. Propagate Remaining Budgets End-to-End

With a 2-second budget where each stage uses an independent 2-second timeout:

~~~text
Auth 2s + DB 2s + Network 2s → up to 6s total
~~~

Pass the **remaining deadline** down the call chain where frameworks support it.

### 15.3. Over-Aggressive Timeouts Spark Retry Storms

Timeouts tighter than normal p95 cause healthy requests to time out and retry, multiplying traffic right when latency degrades. Pair realistic timeouts with **retry budgets, exponential backoff, and jitter**.

## 16. `Semaphore`: Bounding Concurrent Execution Slots

A **semaphore** controls concurrent access permits. In `asyncio`:

~~~python
import asyncio

async def one_request(name, semaphore):
    async with semaphore:
        await asyncio.sleep(0.1)
        return name

async def main():
    limit = asyncio.Semaphore(3)
    results = await asyncio.gather(
        *(one_request(f"job-{i}", limit) for i in range(10))
    )
    print(len(results))  # 10

asyncio.run(main())
~~~

At most **three** coroutines enter the protected I/O block concurrently.

### 16.1. Why Bound Concurrency?

Without limits, massive fan-out causes:

- Exhausted DB connection pools.
- Exhausted OS file descriptors.
- Memory spikes from concurrent buffers.
- Overloaded downstream services.
- Rising error and timeout rates.

### 16.2. Subtle Limitation

That example creates **10 coroutine/gather tasks upfront**, then lets the semaphore gate execution inside the block. With **10 million** items, holding 10 million waiting task objects still crashes RAM.

**Semaphores do not bound task creation.** For massive inputs, pair bounded queues with fixed workers or lazy batch generation.

### 16.3. A Semaphore Is Not a Data Mutex

`Semaphore(3)` admits three tasks simultaneously, so it never protects shared mutable state requiring exclusive access. Use **`asyncio.Lock`** for mutual exclusion.

## 17. Unbounded Queues: Turning Slowness into Outages

Suppose producers emit **200 requests/sec** while consumers sustain **150 requests/sec**.

~~~text
Arrival rate   λ = 200 / s
Service rate   μ = 150 / s
Excess           =  50 / s
~~~

Admitting every request into an unbounded queue grows backlog by roughly **50 requests per second** under constant rates.

Within 60 seconds, roughly **3,000 queued jobs** accumulate before factoring in bursts or failures.

### 17.1. Effects of Massive Queues

- RAM swells with payloads and task frames.
- Wait latency climbs for every incoming request.
- Client timeouts surge.
- Retries inflate arrival rate further.
- Memory limits or connection pools collapse.
- Even after downstream recovers, draining huge backlogs delays recovery.

### 17.2. Async Overlaps I/O Without Creating Infinite Capacity

An event loop accepts sockets cheaply, yet CPU, DBs, and networks remain finite.

**When sustained arrivals exceed processing rate, no scheduling algorithm can keep queues bounded while admitting unconditionally.**

## 18. Backpressure: Definition and Essence

**Backpressure** forces upstream sources to **slow down, suspend, or shed traffic** when downstream hits configured capacity limits.

~~~mermaid
flowchart LR
    PRODUCER["Producer: generates requests"] --> QUEUE["Bounded queue"]
    QUEUE --> CONSUMER["Consumer: processes"]
    QUEUE -. "Full: upstream must wait/throttle" .-> PRODUCER
~~~

### 18.1. Goals

- Keep **pending work** strictly bounded.
- Prevent unbounded RAM growth.
- Stabilize latency within manageable ranges.
- Let downstream work at sustainable capacity.
- Make overload rejection policies explicit.

### 18.2. Not Every Source Can Be Blocked

Sensors or live firehoses that cannot pause require **dropping, sampling, spilling to disk, rejecting, or rerouting**. Weigh data loss vs. memory/latency limits explicitly per business rules.

### 18.3. Monitor Both Upstream and Downstream

A local bounded queue protects local memory yet pushes waiting upstream. If blocked clients time out and retry blindly, load rises anyway. Design **end-to-end**, not with an isolated `maxsize`.

## 19. Bounded Queues: The Core Backpressure Primitive

**`asyncio.Queue(maxsize=N)`** bounds queued elements **inside that queue object**, without automatically bounding external buffers.

~~~python
import asyncio

async def producer(queue):
    for value in range(5):
        await queue.put(value)
        print("Sent:", value)

async def consumer(queue):
    for _ in range(5):
        item = await queue.get()
        try:
            await asyncio.sleep(0.1)
            print("Processed:", item)
        finally:
            queue.task_done()

async def main():
    queue = asyncio.Queue(maxsize=2)
    await asyncio.gather(producer(queue), consumer(queue))
    await queue.join()

asyncio.run(main())
~~~

### 19.1. What Happens When the Queue Is Full?

Awaiting `queue.put` on a full queue **suspends the producer coroutine** until the consumer frees a slot—providing natural **`await`-driven backpressure**.

### 19.2. Pitfall: `put_nowait` Without a Policy

~~~python
queue.put_nowait(item)
~~~

When full, this raises **`QueueFull`**. Use `put_nowait` only alongside explicit **reject/log/drop/retry policies**—never swallow `QueueFull` silently.

### 19.3. What Does `maxsize=0` Mean in `asyncio`?

In `asyncio.Queue`, **`maxsize <= 0` means unbounded**. Plain `Queue()` provides zero backlog protection.

## 20. Queue Depth Differs from Total In-Flight Work

Suppose:

- A queue holds at most 100 waiting items.
- 8 consumers are actively processing 1 item each.
- Producers hold pre-built payloads awaiting `put`.

Total items inside the broader system exceed 100:

\[
L_{\text{in system}}
=L_{\text{queued}}+L_{\text{in service}}+L_{\text{upstream holding}}.
\]

### 20.1. What `maxsize` Actually Protects

It strictly bounds items **currently residing inside that queue structure**.

### 20.2. What It Does Not Bound

- Millions of tasks spawned upstream waiting on `queue.put`.
- Socket receive buffers holding incoming requests.
- Payloads buffered inside the producer prior to enqueue.
- Downstream DB, decoder, and response buffers.
- Tasks inside executors or external systems.

### 20.3. End-to-End Limits

Combine:

1. Bounded ingress queues.
2. Fixed worker tasks.
3. Connection-pool semaphores.
4. Payload size caps and deadlines.
5. Ingress rate limits or fast rejection.
6. Queue, in-flight, and memory telemetry.

Effective backpressure is an **interlocking chain of bounds**, not one integer parameter.

## 21. Complete Producer–Consumer Pattern with Fixed Workers

This pattern uses a **bounded `Queue`**, **three fixed workers**, **sentinels for exit**, and balanced **`task_done`**:

~~~python
import asyncio

WORKERS = 3
STOP = object()

async def producer(queue, total_jobs):
    for job_id in range(total_jobs):
        await queue.put(job_id)  # Waits when queue is full.

async def worker(worker_id, queue, results):
    while True:
        item = await queue.get()
        try:
            if item is STOP:
                return

            await asyncio.sleep(0.02)  # Simulate I/O.
            results[item] = worker_id
        finally:
            queue.task_done()

async def main():
    queue = asyncio.Queue(maxsize=5)
    results = {}
    workers = [
        asyncio.create_task(worker(i, queue, results))
        for i in range(WORKERS)
    ]

    await producer(queue, total_jobs=20)
    await queue.join()  # Real jobs processed/task_done.

    for _ in workers:
        await queue.put(STOP)
    await queue.join()  # Sentinels also marked task_done.
    await asyncio.gather(*workers)

    assert len(results) == 20
    print("Processed:", len(results))

asyncio.run(main())
~~~

### 21.1. Why Not Spawn 20 Separate Tasks?

Only **three worker tasks** and one bounded queue exist regardless of job count, keeping overhead flat across huge batches.

### 21.2. Role of `task_done`

Each `get` fulfills one unfinished item incremented at `put`; call `task_done` once per item including sentinels.

`queue.join()` waits only until that counter reaches 0—it does not verify business commits succeeded.

### 21.3. Why `finally`?

If an item raises an exception, `finally` still calls `task_done` so `join()` never deadlocks—requiring production workers to handle failures explicitly via **retries, dead-lettering, error reporting, or controlled stops**.

### 21.4. Demo Limitations

This omits I/O faults and transactions; if a worker dies mid-flight without handling, `join()` stalls or jobs drop—add error policies and shutdown cancellation in real deployments.

## 22. Large Payloads: Bounding Item Count Is Not Enough

A queue holding 100 items at 50 MiB each retains:

\[
100\times50\text{ MiB}=5000\text{ MiB}\approx4.88\text{ GiB}.
\]

### 22.1. Variable Payload Sizes

`maxsize=100` tells nothing about **total memory bytes** when payload sizes swing widely.

### 22.2. Mitigations

- Enforce **max payload size** at ingress.
- Bound queues by **total bytes** or weighted semaphores.
- Enqueue compact IDs/file paths rather than full blobs in RAM.
- Stream data in small chunks.
- Limit concurrent file readers/decoders.
- Spill excess work to durable storage or reject early.

### 22.3. Bounds Must Cover Workers Too

Queuing file paths avoids queue bloat, yet if each worker reads a whole 20 GiB file into memory simultaneously, RAM still blows up. Bound **worker memory footprints** too.

## 23. Semaphores vs. Queues: Different Limits

| Tool | Directly Bounds | Typical Use |
| --- | --- | --- |
| **`Semaphore(N)`** | Simultaneously held permits | Max `N` active DB queries |
| **`Queue(maxsize=M)`** | Items waiting in queue | Buffer limit between producer and consumer |
| **`N` fixed workers** | Concurrent tasks inside worker loops | Avoid allocating tasks per item |
| **Rate limiter** | Start/arrival rate per window or token bucket | Stay within service quotas |
| **Connection pool** | Active leased connections | Bound network/DB socket usage |

### 23.1. Common Limiting Mistake

~~~python
tasks = [
    asyncio.create_task(handle_one(item, semaphore))
    for item in millions_of_items
]
~~~

The semaphore bounds tasks **inside `handle_one`'s protected block**, while `tasks` still allocates millions of pending objects.

### 23.2. Better Pattern

~~~text
Streaming/iterator source
    -> await bounded_queue.put(...)
    -> N fixed workers
    -> bounded outcome handling
~~~

Pair with ingress bounds if clients push faster than sockets drain.

## 24. Little's Law for Queues

At steady state under valid assumptions:

\[
L=\lambda W
\]

where:

- \(L\): **average** items in the bounded system.
- \(\lambda\): **average** throughput.
- \(W\): **average** residence time inside that system.

Processing 200 req/s at 0.25 s average latency gives:

\[
L=200\times0.25=50.
\]

Roughly **50 in-flight requests on average** occupy the measured scope (queued plus active).

### 24.1. Not a Per-Request Prediction

One request takes 10 ms while another takes 3 s; Little's Law characterizes **steady-state averages**, not individual durations.

### 24.2. Sustained Overload Violates Stability

If arrivals exceed service long-term, queues grow unboundedly and Little's Law cannot justify infinite admission using an assumed finite \(W\).

### 24.3. Capacity Planning Value

Multiply target throughput by target latency to estimate **required concurrency**, then verify CPU, RAM, DB pools, and network capacity sustain it.

## 25. High Utilization and Queueing Latency

Systems running near 100% capacity suffer steep latency spikes.

### 25.1. M/M/1 Model Intuition

An idealized **M/M/1** queue assumes:

- Poisson arrivals at mean rate \(\lambda\).
- Exponential service times at mean rate \(\mu\).
- Single server, infinite FIFO queue.
- Stability requires \(\lambda < \mu\) with no drops.

Expected system latency:

\[
W=\frac{1}{\mu-\lambda}.
\]

For \(\mu=100\) req/sec:

| Arrival Rate \(\lambda\) | Ideal Utilization \(\rho=\lambda/\mu\) | M/M/1 Mean \(W\) |
| ---: | ---: | ---: |
| 50/s | 50% | 0.02 s |
| 80/s | 80% | 0.05 s |
| 90/s | 90% | 0.10 s |
| 99/s | 99% | 1.00 s |

### 25.2. Core Insight

Approaching saturation drives **non-linear latency growth**, even while throughput looks healthy.

### 25.3. Model Limits

Never apply M/M/1 formulas directly as predictions for real multi-worker backends, batching, retries, or complex distributions. Use them for **intuition on saturation and queueing delay**, verified by real benchmarks.

## 26. Buffering vs. Batching vs. Backpressure

| Mechanism | Primary Role | Misdesign Risk |
| --- | --- | --- |
| **Buffering** | Decouple rate mismatches temporarily | Unbounded buffer growth |
| **Batching** | Group items to amortize overhead | Wait latency for batch fill, large batch RAM |
| **Backpressure** | Signal upstream to slow/wait near limits | Upstream blocking needs deadlines/policies |
| **Rate limiting** | Cap traffic rate per quota/policy | May reject even when downstream has headroom |
| **Load shedding** | Intentionally drop/reject traffic under overload | Data loss if lacking retry contracts |

### 26.1. Batch Size Trade-Offs

Batching 100 DB writes cuts round-trips while delaying early items until the batch fires. Always specify:

- **Maximum batch size**.
- **Maximum batch wait time**.
- **Maximum batch bytes**.
- **Shutdown flush behavior**.

### 26.2. Combine Buffers and Backpressure

Small buffers absorb brief jitter; once full, **stop admitting/slow down** or trigger explicit rejection/spill rules.

### 26.3. Batching Does Not Mean Atomic DB Transactions

Sending 100 SQL statements together is not automatically an all-or-nothing transaction; wrap in explicit DB transactions when required.

## 27. Rate Limiting and Token Buckets

A **rate limiter** caps admitted requests over time (e.g., 100 req/s per tenant).

A common model is **token bucket**:

- Tokens refill at rate \(r\) tokens/s.
- Bucket capacity caps at \(B\) tokens.
- Each request consumes one or more tokens.
- Insufficient tokens trigger waiting or rejection per policy.

### 27.1. Why Allow Bursts?

A full bucket of \(B\) tokens allows an immediate burst of \(B\) requests while bounding sustained long-term rate at \(r\).

### 27.2. Rate Limits Differ from Concurrency Limits

Allowing 100 req/s when each takes 10 seconds builds ~1,000 concurrent requests without concurrency limits. Conversely, `Semaphore(10)` permits huge request rates if requests take microseconds. Combine both limits appropriately.

### 27.3. Rate Limiting Alone Ignores Dynamic Slowdowns

Fixed rate limits do not adapt if DB latency suddenly 10x's. Pair rate limits with **concurrency caps, queue bounds, timeouts, and saturation signals**.

### 27.4. Per-Tenant vs. Global Quotas

Balance **per-client quotas** with **system-wide capacity**; capping each client alone fails if unlimited clients arrive simultaneously.

## 28. Admission Control and Load Shedding

**Admission control** decides **whether incoming requests may enter costly processing**.

Under impending overload, rejecting fast beats:

1. Admitting every request.
2. Letting them rot in queues for seconds.
3. Exhausting RAM.
4. Failing everything with cascading timeouts.

### 28.1. Policies

- **Block/wait:** natural backpressure when callers can wait safely.
- **Reject:** fail fast when capacity is full.
- **Drop:** discard non-critical items per contract.
- **Sample:** retain a statistical subset of events.
- **Spill to disk:** move backlog to bounded durable storage with recovery.
- **Priority queues:** protect critical traffic alongside starvation defenses.

### 28.2. Never Treat Financial Drops Like Telemetry Drops

Dropping metric samples can be harmless; silently discarding payments breaks contracts. Overload behavior is a **business and operational decision**.

### 28.3. Reject Early in the Pipeline

Rejecting after parsing a 100 MiB payload and opening DB sockets wastes resources. Validate quotas, payload sizes, and capacity **as early at ingress as possible**.

## 29. HTTP `429`, `503`, and `Retry-After`

Useful HTTP status responses for overload:

- **`429 Too Many Requests`:** caller exceeded a rate/quota policy.
- **`503 Service Unavailable`:** service is temporarily overloaded or unavailable.
- **`Retry-After`:** hints when clients may retry using standard HTTP formats.

### 29.1. Do Not Blindly Promise Retries Will Succeed

Prolonged outages outlast short `Retry-After` guesses; base hints on real capacity policy rather than magic constants.

### 29.2. Clients Must Smooth Retries

If 1,000 clients retry identically 1 second after timeout, they trigger a **thundering herd**. Clients must apply exponential backoff with jitter.

### 29.3. Idempotency Is Mandatory for Mutating Writes

A write may commit on the server before the client times out; retrying without an **idempotency key** duplicates transactions.

### 29.4. Align Error Semantics Across Proxies and APIs

Ensure load balancers, proxies, and client SDKs agree on `429`/`503` handling—status codes alone never prevent uncooperative clients from hammering endpoints.

## 30. Backpressure in TCP

TCP provides **flow control** throttling senders when receivers run out of buffer space.

### 30.1. Receive Window

Receivers advertise remaining window capacity; senders stop exceeding that advertised window.

~~~text
Application reads socket slowly
    ↓
Kernel receive buffer fills
    ↓
TCP shrinks advertised receive window
    ↓
Sender transmission slows/pauses
~~~

### 30.2. Flow Control vs. Congestion Control

- **Flow control:** protects the receiver's buffer capacity.
- **Congestion control:** protects network links from packet loss/congestion.

Both shape throughput for distinct goals.

### 30.3. TCP Never Automatically Protects Application RAM

An HTTP server draining kernel buffers rapidly into an **unbounded in-memory queue** keeps the TCP receive window open while exhausting application RAM.

**Connect network flow control to application backpressure.**

### 30.4. Intermediate Buffers

Proxies, load balancers, TLS buffers, and socket send buffers buffer data independently—suspending one local read coroutine does not instantly stall distant clients across intermediate buffers.

## 31. `StreamWriter.drain` in `asyncio`

When writing via **`asyncio.StreamWriter`**, `write()` appends bytes to transport buffers, while **`await drain()`** enforces transport **flow-control backpressure**.

~~~python
import asyncio

async def send_lines(writer, lines):
    for line in lines:
        writer.write((line + "\n").encode("utf-8"))
        await writer.drain()
~~~

### 31.1. Why `drain()` Matters

Repeatedly calling `write()` onto slow sockets without checking flow control balloons **transport/application write buffers**. `await drain()` pauses the writer until buffer pressure subsides.

### 31.2. `drain()` Is Not Client Confirmation

**`await writer.drain()` never proves the client received, decoded, processed, or persisted the data**—only that transport buffer high-water marks cleared locally.

Use **application-level acknowledgements** or transactions when delivery confirmation matters.

### 31.3. Batching Writes Before Draining

You need not drain after every single byte; flush reasonably sized chunks before calling `drain()` to balance latency, syscall overhead, and bounded memory.

## 32. Minimal `asyncio` TCP Echo Server

Illustrates line-oriented socket reads, responses, limits, and closing cleanly.

~~~python
import asyncio

MAX_LINE_BYTES = 1024

async def handle_client(reader, writer):
    try:
        while True:
            # Illustrative protocol: each line ends with a newline.
            line = await asyncio.wait_for(
                reader.readline(),
                timeout=15.0,
            )

            if not line:
                break

            if len(line) > MAX_LINE_BYTES:
                writer.write(b"error: line too long\n")
                await writer.drain()
                break

            writer.write(b"echo: " + line)
            await writer.drain()
    except (asyncio.TimeoutError, ValueError):
        # ValueError may occur when StreamReader buffer limit is exceeded.
        pass
    finally:
        writer.close()
        try:
            await writer.wait_closed()
        except OSError:
            pass

async def main():
    server = await asyncio.start_server(
        handle_client,
        host="127.0.0.1",
        port=9000,
        limit=2048,
    )
    async with server:
        await server.serve_forever()

if __name__ == "__main__":
    asyncio.run(main())
~~~

### 32.1. Why Loopback?

Binding **`127.0.0.1`** restricts this toy server to local testing—do not treat it as internet-ready production code.

### 32.2. Missing Production Controls

- Authentication and authorization.
- Max concurrent connections limit.
- Rate limits and admission control.
- Total request deadlines rather than per-read timeouts alone.
- Binary/structured protocol framing.
- Per-connection total byte caps.
- Observability, graceful shutdown, and complex socket failures.
- Defenses against slowloris / long-held idle connections.

### 32.3. `StreamReader` `limit` and `readline`

`StreamReader`'s `limit` caps internal line-buffer memory per API rules without replacing full request-size governance, connection limits, and deadlines.

### 32.4. Multi-Layer Buffering

Writing replies into `writer` does not prove delivery; protocols needing client ACKs cannot rely on `drain` or `wait_closed` alone.

## 33. Async Iterators and Async Generators

Consumers need not materialize entire datasets upfront; an **async iterator** pulls elements lazily on demand.

~~~python
import asyncio

async def generate_events(total):
    for index in range(total):
        await asyncio.sleep(0.01)
        yield {"event_id": index}

async def consume_events():
    count = 0
    async for event in generate_events(5):
        print(event)
        count += 1
    return count

print(asyncio.run(consume_events()))  # 5
~~~

### 33.1. Natural Demand-Driven Backpressure

Here `generate_events` only advances when the consumer requests the next element. While the consumer processes an item, the generator naturally waits.

### 33.2. Watch Out for Materializing Streams into Lists

~~~python
items = [item async for item in generate_events(1_000_000)]
~~~

Even with async generators, a list comprehension **pulls all items into RAM**. Never rely on `async` keywords alone to guarantee bounded memory.

### 33.3. Streaming Keeps Intermediate Memory Low

Processing and discarding items one by one keeps working state at `O(item/buffer size)` rather than `O(total stream size)`.

## 34. Async Database Access and Connection Pools

Async apps do not allow databases to execute infinite concurrent queries.

If 10,000 coroutines request connections from a 20-connection pool:

~~~text
10,000 coroutines
   ↓
DB pool holds 20 connections
   ↓
At most 20 queries hold connections
   ↓
Remaining 9,980 wait in pool queue
~~~

### 34.1. Pool Limits

Connection pools bound active DB connections, yet tasks **waiting for connections** still pile up under unbounded admissions.

### 34.2. Apply Backpressure Before the DB Pool

Limit ingress, queues, or semaphores so you do not build huge backlogs just queuing for DB leases.

### 34.3. Transactions Have Their Own Lifecycles

When a coroutine cancels mid-transaction:

- Drivers/frameworks must release connections and roll back cleanly per contract.
- Sent SQL may already be partially run or committed on the DB server.
- Client-side cancellation never guarantees server-side transaction abort after commit.

### 34.4. Use Matching Drivers

Calling synchronous DB SDKs inside an event loop blocks the loop thread—use **async drivers** or offload bounded sync calls to executors.

## 35. Retries, Backoff, Jitter, and Retry Budgets

Transient timeouts, resets, or downstream saturation make retries useful—yet unchecked retries multiply load.

### 35.1. Exponential Backoff

Starting from delay \(d\), consecutive retries scale near:

\[
d,\quad 2d,\quad 4d,\quad 8d,\ldots
\]

Cap delays at a **maximum backoff ceiling** so waits stay practical.

### 35.2. Jitter

When thousands of clients retry synchronously at 1s, 2s, 4s, synchronized bursts hit downstream. **Jitter** randomizes delays to desynchronize clients.

### 35.3. Retry Budgets

Cap max retry attempts and overall error budgets—never retry forever while downstream fails.

### 35.4. Async Pseudocode Example

~~~python
import asyncio
import random

async def call_with_retry(call, attempts=3):
    if type(attempts) is not int or attempts < 1:
        raise ValueError("attempts must be positive")

    for index in range(attempts):
        try:
            return await call()
        except (OSError, TimeoutError):
            if index == attempts - 1:
                raise

            base_delay = min(0.1 * (2 ** index), 2.0)
            await asyncio.sleep(random.uniform(0, base_delay))
~~~

### 35.5. Example Limitations

This illustrates selected transient exceptions; **never apply blindly to unguarded side effects**. If order creation succeeded and the reply dropped, retrying without idempotency creates duplicate orders.

Notice this helper does not catch **`asyncio.CancelledError`**, letting external cancellations propagate normally.

## 36. Mid-Write Cancellation

Consider this sequence:

~~~text
1. Update record in database
2. Send notification event
3. Return response
~~~

Timing out between steps 1 and 2 leaves:

- DB committed.
- Notification unsent.
- Client unaware whether the write succeeded.

### 36.1. Cancellation Is Not a General Rollback

Cancelling a coroutine never un-commits a finished DB transaction or unsends an email.

### 36.2. Transactional Outbox Pattern

Within one DB transaction:

1. Apply business changes.
2. Insert event record into an **outbox table**.
3. Commit transaction.

A background worker later drains the outbox reliably with retries and idempotency.

### 36.3. Backpressure on Outbox Workers

If events generate faster than outbox delivery, the outbox table grows. Add:

- Rate limits on publishing.
- Monitoring oldest unprocessed outbox age.
- Worker scaling headroom.
- Dead-lettering / alerts for poison events.
- Retention and cleanup policies.

In-memory backpressure does not replace **durable backlog management**.

## 37. Graceful Shutdown for Async Services

Services typically shut down in three phases:

1. **Stop accepting new work.**
2. **Allow in-flight work to finish within a bounded deadline**, or checkpoint recoverable state.
3. **Cancel leftovers, clean up resources, and exit.**

### 37.1. Why Not Cancel Everything Immediately?

Abrupt cancellation mid-transaction, mid-temp-file cleanup, or mid-flush leaves inconsistent state—though drains still need upper deadlines.

### 37.2. `Queue.join()` Hangs Under Mishandled Worker Errors

`Queue.join()` waits on `task_done` counts; if a worker crashes before calling `task_done`, `join()` hangs forever.

### 37.3. `TaskGroup` and Sentinels

Use `TaskGroup` to track workers alongside shutdown steps:

- Stop producers.
- Signal no-more-work.
- Enqueue sentinels or close queues per Python version API.
- Drain within timeout.
- Cancel gracefully on deadline expiry.

Newer Python versions add dedicated `asyncio.Queue` shutdown APIs; do not assume identical methods exist on older runtimes.

### 37.4. Recovering Hard-Killed Jobs

If the OS kills the worker process, **`finally` never runs**. Durable queues/DBs need visibility timeouts, leases, and ACKs to reclaim crashed work safely.

## 38. Bounding Memory and Capacity Math

Suppose at most `C` concurrent requests execute, holding ~`M` bytes each, while a queue holds `Q` items averaging `B` bytes:

Model memory footprint:

\[
M_{\text{workload}}\approx C\times M+Q\times B+M_{\text{shared}}.
\]

Example:

- C = 20.
- M = 2 MiB/request.
- Q = 50.
- B = 0.5 MiB/item.

Then:

\[
20\times2+50\times0.5=65\text{ MiB}
\]

before counting shared runtime buffers, kernel socket buffers, allocator fragmentation, and other state.

### 38.1. Average Size Does Not Protect Peak RAM

If payloads vary between 1 KiB and 100 MiB, sizing purely for **average** size invites OOM. Bound **max payload bytes** or track weighted byte budgets.

### 38.2. Account for Response Buffers

Tiny requests generating huge responses still stress output RAM; combine streaming responses, `writer.drain()`, socket limits, and connection caps.

### 38.3. Never Drop Limits Because Peaks Seem Rare

One unthrottled spike suffices to crash an instance. Keep overload protections active even when typical traffic looks quiet.

## 39. Absorbing Traffic Bursts: How Much Buffering?

A finite queue absorbs short spikes without dropping requests provided consumers later drain the backlog.

Suppose:

- Arrivals jump to 300 req/s for 10 seconds.
- Downstream sustains 200 req/s.
- Queue starts empty, ignoring jitter/overhead.

Backlog peaks near:

\[
(300-200)\times10=1000\text{ requests}.
\]

### 39.1. Conditions to Absorb the Burst

Ideally the queue holds ~1,000 items plus variance margin.

Yet at 1 MiB per item, 1,000 items consume ~1 GiB—making **partial rejection, upstream throttling, or controlled durable spilling** safer depending on SLAs.

### 39.2. Backlog Drain Time

If traffic then drops to 100 req/s against 200 req/s service capacity, net drain is 100/s—clearing 1,000 items in roughly **10 seconds** under constant rates.

### 39.3. Tail Latency During Backlogs

While queued, new requests sit behind 1,000 items even though workers run flat out. Monitor **queue age** and p95/p99 alongside throughput.

## 40. Bounded Pipeline Example with Controlled Error Capture

Uses a **simulated** async stream source, bounded queue, and `N` workers demonstrating backpressure (not a durable production broker).

~~~python
import asyncio

WORKERS = 3
STOP = object()

async def event_source(total):
    for event_id in range(total):
        await asyncio.sleep(0.001)  # Simulated async source.
        yield event_id

async def producer(queue, total):
    async for event in event_source(total):
        await queue.put(event)  # Blocks when downstream falls behind.

async def consumer(queue, processed, errors):
    while True:
        item = await queue.get()
        try:
            if item is STOP:
                return

            try:
                await asyncio.sleep(0.01)  # Simulated DB save.
                processed.add(item)
            except Exception as exc:
                errors.append((item, repr(exc)))
        finally:
            queue.task_done()

async def main():
    queue = asyncio.Queue(maxsize=8)
    processed = set()
    errors = []

    workers = [
        asyncio.create_task(consumer(queue, processed, errors))
        for _ in range(WORKERS)
    ]

    try:
        await producer(queue, 50)
        await queue.join()

        for _ in workers:
            await queue.put(STOP)
        await queue.join()
        await asyncio.gather(*workers)

        print("processed:", len(processed))
        print("errors:", len(errors))
    finally:
        for task in workers:
            if not task.done():
                task.cancel()
        await asyncio.gather(*workers, return_exceptions=True)

asyncio.run(main())
~~~

### 40.1. Why Does This Bound Task Creation?

Exactly three consumer tasks run rather than spawning 50 tasks; the producer pauses on `queue.put` whenever full.

### 40.2. Why Catch Exceptions per Item?

Capturing errors per item keeps workers alive rather than silently dying; real apps should route failures to retries/dead-letters rather than unbounded in-memory lists.

### 40.3. Remaining Limitations

- `processed` set and `errors` list grow with total items—stream results to durable sinks in unbounded workloads.
- Lacks real DB transactions and retries.
- Cancelling mid-I/O still runs `task_done` in `finally`, requiring explicit recovery tracking.
- Bound to one event loop per Python contract; never share the `set` unsynchronized across OS threads.

### 40.4. Why This Pattern Is Valuable

It cleanly separates **ingress backpressure** from **outcome sinks**, demonstrating worker ownership, cleanup, and hardening boundaries.

## 41. `asyncio.Lock` and Races Across `await`

Coroutines sharing an event loop still lose updates across `await`:

~~~python
import asyncio

counter = 0

async def bad_increment():
    global counter
    snapshot = counter
    await asyncio.sleep(0)  # Yields to peers.
    counter = snapshot + 1

async def main():
    await asyncio.gather(bad_increment(), bad_increment())
    print(counter)  # 1 in this schedule.

asyncio.run(main())
~~~

### 41.1. Protecting When Needed

~~~python
lock = asyncio.Lock()

async def safe_increment():
    global counter
    async with lock:
        snapshot = counter
        await asyncio.sleep(0)
        counter = snapshot + 1
~~~

Sharing `asyncio.Lock` serializes access across critical sections—though in practice **avoid unnecessary `await`s inside locks** to minimize contention.

### 41.2. Process-Local Async Locks Do Not Protect Multi-Host DBs

Separate API instances holding private `asyncio.Lock`s cannot stop lost updates on shared DB rows. Use DB transactions, unique constraints, versions, or conditional updates.

### 41.3. Backpressure ≠ Mutual Exclusion

`Queue(maxsize)` and semaphores throttle throughput/concurrency, while `Lock` enforces data invariants—often needed together.

## 42. Fairness, Starvation, and Head-of-Line Blocking

### 42.1. Fairness

Schedulers and queues vary in priority rules; never assume **perfect fairness** unless explicitly guaranteed by the API.

### 42.2. Starvation

Continuous high-priority streams can starve lower-priority requests indefinitely without quotas or aging.

### 42.3. Head-of-Line Blocking

A single slow task stuck at the front of a serial queue stalls fast tasks behind it.

Mitigations depending on constraints:

- Partition queues by task class.
- Add bounded worker concurrency.
- Use priority scheduling with anti-starvation protections.
- Batch carefully.
- Enforce deadlines/timeouts on runaway jobs.

### 42.4. Fairness Has Trade-Offs

Strict fairness can reduce peak throughput and add complexity—align policies with explicit SLAs and customer tiers.

## 43. Monitoring Backpressure Systems

Observe saturation signals **before** OOM outages strike:

| Metric | Interpretation | Action Hint |
| --- | --- | --- |
| **Queue depth** | Queued item count | Sustained climb ⇒ arrival > service |
| **Oldest item age** | Longest queued item duration | Rising ⇒ degrading backlog latency |
| **In-flight tasks** | Active + waiting count | Compare against worker/pool bounds |
| **Admission reject rate** | Fraction of requests rejected | Inspect quotas and saturation |
| **Throughput** | Completions per second | Compare against arrival rate |
| **p50/p95/p99 latency** | Response-time distribution | Catch tail spikes early |
| **Event loop lag** | Delay firing callbacks/timers | Signals blocking code or CPU overload |
| **DB pool wait** | Time waiting for DB leases | Pinpoints pool/DB bottleneck |
| **Memory / RSS** | Resident memory | Watch retention, buffers, and queues |
| **Retry / timeout rate** | Transient failure volume | Guards against retry storms |

### 43.1. Instrument Each Pipeline Stage

~~~text
Ingress accepted
   ↓ enqueue latency
Queued
   ↓ consumer pickup wait
Processing
   ↓ downstream call time
Completed / Failed / Timed out
~~~

Stage metrics pinpoint whether to tune **admission**, **workers**, or **downstream**.

### 43.2. Watch p99 Under Load

Mean latency can appear flat while the slowest 1% skyrockets, violating SLAs and inflating in-flight buffers.

### 43.3. Never Watch CPU% Alone

Low CPU alongside swelling queues strongly hints at **DB/network waits** rather than needing faster CPUs.

## 44. Testing Backpressure and Cancellation

### 44.1. Bounded-Queue Test

Write a test with `maxsize=1`:

1. `put` item 1.
2. Start task to `put` item 2.
3. Assert item 2's `put` stays pending while queue is full.
4. `get` item 1 and call `task_done()`.
5. Confirm item 2's `put` finishes.

Verify **producers truly suspend at limits**, rather than merely passing a `maxsize` argument.

### 44.2. Consumer-Failure Test

Inject an exception mid-processing and verify:

- Does `task_done()` fire cleanly?
- Are errors recorded/surfaced?
- Do workers keep processing remaining queue items or stop per policy?
- Does `join()` hang?
- Do retries/rollbacks behave safely?

### 44.3. Cancellation Test

Cancel client tasks while:

- Awaiting a semaphore permit.
- Suspended on `queue.put` (full queue).
- Reading a socket.
- Inside a DB transaction.
- Flushing replies.

Verify permits, locks, and connections release without leaks and state remains recoverable.

### 44.4. Sustained Overload Stress Test

Send arrival rates above service rate over a controlled window and check:

- Does queue depth stay capped?
- Does RAM plateau cleanly?
- Do reject rates and latency behave per SLA?
- Does the service recover cleanly once burst traffic stops?

### 44.5. One Passing Run Does Not Prove Correctness

Combine tests with state modeling, hard bounds, production telemetry, and explicit ownership.

## 45. Case Study: Async Learning-Platform Grading System

A platform accepts submissions, records metadata in the DB, queues grading jobs, and grades them on workers.

~~~mermaid
flowchart TD
    CLIENT["Client submits"] --> API["API ingress / auth"]
    API --> LIMIT["Admission control / quotas"]
    LIMIT --> DB["DB: persist submission + outbox"]
    DB --> BROKER["Bounded queue / broker"]
    BROKER --> WORKER["N grading workers"]
    WORKER --> RESULT["Persist grade transactionally"]
    RESULT --> NOTIFY["Notification outbox"]
    LIMIT -. "Overload: reject / throttle" .-> CLIENT
~~~

### 45.1. Where Does Asynchrony Live?

- API tier uses async I/O awaiting DB and network.
- Workers fetch queued jobs asynchronously.
- CPU-bound code execution runs in dedicated isolated containers/processes—never blocking the web event loop.
- Notification senders use async network I/O.

### 45.2. Where Does Backpressure Live?

- Max submission payload size limits.
- Max concurrent in-flight HTTP requests/connections.
- Queue/broker item, byte, retention, and rejection caps.
- Max concurrent CPU grading slots.
- Bounded DB connection pools.
- Client rate limits (`429`) and overload policies.

### 45.3. Why Do Durable Brokers Still Need Backpressure?

Disk-backed brokers hold larger backlogs than RAM yet never create **infinite compute capacity**. Multi-day overload still overflows disk and violates grading SLAs.

### 45.4. Job State and Retries

Workers crashing can trigger redeliveries, requiring:

- Idempotency on `submission_id` and version.
- Transactional or conditional writes.
- Bounded retries for transient faults.
- Dead-lettering unrecoverable errors or exhausted budgets.
- Guards so stale grades never overwrite newer submissions.

### 45.5. Client Disconnects

Cancelling an HTTP request must not drop an **already committed** submission. Post-commit ownership transfers safely to durable queues/outboxes and workers.

### 45.6. Key Metrics

- Submission arrival rate and completion rate.
- Backlog depth and oldest age.
- p95 time from submission to graded result.
- Worker CPU and RAM usage.
- DB latency and pool wait.
- Retry and dead-letter counts.
- Overload rejection rate.

## 46. Design Decision Matrix

| Scenario | Preferred Mechanisms | Watch Out For |
| --- | --- | --- |
| Many independent network I/O requests | Async event loop / async clients | Blocking calls inside coroutines |
| Heavy CPU-bound calculation | Dedicated worker / process pool | `async def` adds zero CPU cores |
| Bounded concurrent DB queries | Pool / semaphore | Creating millions of queued tasks upstream |
| Producer faster than consumer | Bounded queue, flow control | Unbounded outer queues |
| Caller exceeds quota | Rate limiter, `429` | Unjittered retry storms |
| Temporary downstream overload | Admission control, `503` / backoff | Accepting everything until timeouts |
| Large streamed responses | Streaming + `writer.drain` | `drain` is not client confirmation |
| Fan-out sub-tasks | `TaskGroup` / structured concurrency | Orphaned background tasks |
| Mid-transaction cancellation | Cleanup + commit/rollback protocol | Cancellation does not undo commits |
| Queuing jobs via broker | ACKs, retries, idempotency | Duplicates and durable backlog growth |
| Multi-instance DB updates | DB transactions, constraints, versions | Local locks only guard one process |
| Debugging tail latency | Queue age, p95/p99, saturation | Averages hide tail stalls |

## 47. Practice Exercises

### Exercise 1 — Async vs. Parallel

A web server uses one event loop on a single OS thread interleaving 10,000 I/O connections. Does it have concurrency? Can you conclude Python executes across 10,000 CPU cores simultaneously?

### Exercise 2 — Awaitables

Does calling an `async def` function and holding the coroutine object without `await` or `create_task` execute its body automatically?

### Exercise 3 — Sequential vs. `gather`

Two independent coroutines each await `sleep(0.5)`. Compare ideal runtime sequentially vs. with `gather`, and name one reason real timing can differ.

### Exercise 4 — Blocking Sleep

Why can `time.sleep(2)` in one coroutine stall unrelated tasks? What should be used for pure async timers?

### Exercise 5 — CPU-Bound Coroutine

A coroutine runs a pure-Python decompression loop for 5 seconds with no `await`. Should it run directly on a request-serving event loop? Propose fixes.

### Exercise 6 — Task Lifecycles

A handler calls `create_task` to write the DB and immediately returns HTTP 200 without awaiting or storing the task. Give two risks.

### Exercise 7 — `gather` vs. `TaskGroup`

Contrast lifecycle and child-failure cleanup behavior between default `gather` and Python 3.11+ `TaskGroup`.

### Exercise 8 — Cancellation

A coroutine issues a payment call before client timeout cancels the Task. Can you conclude no charge occurred? What enables safe retries?

### Exercise 9 — `Semaphore` Memory

A program spawns 1,000,000 Tasks each wrapped in `Semaphore(10)` around a network call. Does RAM stay `O(10)` in task objects? Why?

### Exercise 10 — Bounded `Queue.put`

A producer awaits `queue.put` with `maxsize=2` while two items occupy the queue and no consumer drains it. What happens to the producer?

### Exercise 11 — Missing `task_done`

A worker gets an item and hits an exception before calling `task_done()`. What happens to `queue.join()` and how do you fix it?

### Exercise 12 — Overloaded System

Arrivals run at 200 jobs/s, consumers sustain 150 jobs/s for 120 seconds, starting empty with an unbounded queue. Roughly how big is the backlog?

### Exercise 13 — Little's Law

A stable system finishes 250 requests/s with 0.12 s average residence time. Calculate average concurrency.

### Exercise 14 — M/M/1

In an M/M/1 queue with \(\mu=100\) jobs/s, compare mean time \(W\) at \(\lambda=80\) vs. 99 jobs/s. Why not apply this formula verbatim to every backend?

### Exercise 15 — Byte Budgets

A queue holds up to 100 items of up to 50 MiB each. Roughly how many GiB of queued payload can pile up? Suggest a safer bound than item count alone.

### Exercise 16 — TCP Backpressure

An app reads sockets immediately into an unbounded RAM queue. Why doesn't TCP flow control protect application memory?

### Exercise 17 — `drain`

A coroutine calls `writer.write` repeatedly for megabytes without `await writer.drain()`. What is the risk? Does `drain()` guarantee client persistence?

### Exercise 18 — Rate Limit vs. Concurrency Limit

An API enforces 100 req/s where each request takes 10 seconds. Does that rate limit keep in-flight requests under 100? What additional cap is needed?

### Exercise 19 — Retries

1,000 clients time out together and all retry after exactly 1 second. What happens, and what two mechanisms mitigate it?

### Exercise 20 — System Design

A grading platform receives 500 jobs/s, sustains 300 jobs/s, must cap RAM, and must never lose acknowledged submissions. Outline backpressure layers, durable persistence boundaries, retry handling, and three key metrics.

## 48. Suggested Solutions

**Exercise 1.** Yes, it exhibits concurrency by interleaving 10,000 I/O-waiting connections. It does not execute Python across 10,000 cores simultaneously—one single-threaded loop handles many concurrent I/O waits.

**Exercise 2.** No. Calling an async function only constructs a coroutine object; you must await or schedule it (else warnings occur and work never runs).

**Exercise 3.** Sequentially ~**1.0 s**; with `gather` ~**0.5 s** ideally if timers overlap. Scheduler jitter, overhead, and host load alter exact wall time.

**Exercise 4.** `time.sleep` blocks the OS thread driving the loop, starving other tasks on that thread. Use **`await asyncio.sleep(2)`**.

**Exercise 5.** Do not run it directly on the serving loop. Offload to a **process pool or dedicated worker**, optimize algorithms, or use native extensions—while capping concurrent CPU jobs and payload sizes.

**Exercise 6.** Orphaned tasks can be killed during shutdown or drop exceptions silently; HTTP 200 may return even though the DB write fails. Scope with structured concurrency or transfer ownership to a durable queue/outbox.

**Exercise 7.** Default `gather` propagates a failing child's exception without automatically cancelling siblings, whereas `TaskGroup` ties child lifecycles to its `async with` scope and cancels siblings when one fails unexpectedly.

**Exercise 8.** No. The server may have already processed payment before local cancellation. Use **idempotency keys**, authoritative status queries, and bounded retries per API contract.

**Exercise 9.** No. `Semaphore(10)` limits permits held inside the block, **not 1,000,000 created Task objects** waiting upfront. Use bounded queues with fixed workers or lazy task creation.

**Exercise 10.** `await queue.put` **suspends indefinitely** waiting for space unless paired with timeouts or cancellation when consumers stall or fail.

**Exercise 11.** `queue.join()` hangs indefinitely because unfinished counts never hit 0. Guarantee **one `task_done()` per successful `get()`** inside `finally`, separating error reporting/retries from queue completion counts.

**Exercise 12.** Net growth 50 jobs/s over 120 seconds gives roughly **6,000 queued items** under idealized constant rates.

**Exercise 13.** \(L=250\times0.12=30\) average concurrent requests under Little's Law and steady-state assumptions.

**Exercise 14.** At \(\lambda=80\), \(W=1/(100-80)=0.05\) s; at 99, \(W=1\) s. M/M/1 assumes single-server Poisson/exponential dynamics; production services involve multiple workers, batches, retries, and distinct distributions.

**Exercise 15.** \(100\times50=5000\) MiB ≈ **4.88 GiB** payload. Cap per-item bytes, total queued/in-flight bytes, or pass references/streams instead of big buffers.

**Exercise 16.** Draining sockets immediately keeps kernel receive windows open so TCP keeps accepting packets while the app's RAM queue balloons. Couple application queue/admission limits to read loops.

**Exercise 17.** Transport/application write buffers grow unchecked over slow links. `await drain()` applies transport backpressure yet **never proves client receipt or persistence**.

**Exercise 18.** No. At 100 req/s averaging 10 s, steady-state in-flight averages ~**1,000 concurrent requests** via Little's Law. Add concurrency limits, DB pool limits, and ingress queue caps.

**Exercise 19.** Triggers a **thundering herd / retry storm**, worsening overload. Add exponential backoff with jitter, retry budgets, and respect `Retry-After`.

**Exercise 20.** Enforce payload limits, ingress admission caps, durable bounded brokers/queues, right-sized worker pools, and bounded DB pools. Commit submission + outbox transactionally before acknowledging, process with idempotency keys, version checks, retries, and dead-letters. Track **backlog depth/age, completion vs. arrival rates, and p95/p99 end-to-end latency** (plus RAM, rejects, retries). Since sustained arrivals (500) exceed capacity (300), **you must scale capacity, shed/throttle load, or revise SLAs**—no finite queue can accept everything forever.

## 49. Pre-Deployment Self-Assessment Checklist

### Execution Model

- [ ] Distinguished concurrency, parallelism, and async I/O?
- [ ] Aware coroutines execute only once awaited/scheduled?
- [ ] Real non-blocking `await`s on all waiting I/O?
- [ ] Audited for hidden blocking calls on the loop thread?
- [ ] Offloaded CPU-bound work off the event loop path?

### Task Lifecycles

- [ ] Every Task has a clear owner awaiting, cancelling, and logging errors?
- [ ] Child failure propagation policy defined?
- [ ] End-to-end deadlines and timeouts configured?
- [ ] `CancelledError` propagated cleanly after cleanup?
- [ ] Connections, transactions, and half-done work cleaned up properly?
- [ ] Graceful shutdown plus crash-kill recovery covered?

### Backpressure and Memory

- [ ] Queues bounded by item count and/or byte budget?
- [ ] Avoided spawning unbounded waiting Tasks upstream?
- [ ] Input payloads and output response buffers capped?
- [ ] In-flight requests and connection pools bounded?
- [ ] Upstream genuinely slows or receives fast rejections when full?
- [ ] Explicit drop/sample/spill rules for unstoppable sources?
- [ ] Protected both in-memory queues and durable backlogs?
- [ ] Handled `QueueFull` cleanly without silent data loss?

### Networking and Databases

- [ ] Used `drain`/flow control when streaming large payloads?
- [ ] Aware `drain` is not application confirmation?
- [ ] Retries bounded with jitter and idempotent writes?
- [ ] Accounted for cancellations firing after server DB commits?
- [ ] Transactional outbox or recovery workflows in place?
- [ ] DB invariants protected across multiple host instances?

### Observability and Testing

- [ ] Tracking arrival and completion rates?
- [ ] Tracking queue depth and oldest-item age?
- [ ] Monitoring p50/p95/p99 latency and event-loop lag?
- [ ] Monitoring DB pool wait, RAM, timeouts, and retries?
- [ ] Tested full queues, worker exceptions, and client cancels?
- [ ] Tested bursts and verified recovery after spikes subside?
- [ ] Tuned limits against real SLAs rather than vanity throughput?

## 50. Summary

**Asynchrony** lets I/O-bound tasks pause cleanly so other work advances. **Event loops** track runnable and suspended tasks. **Coroutines**, **`await`**, **`Task`**, and **`TaskGroup`** structure asynchronous logic cleanly, yet **never invent CPU cores, turn blocking SDKs non-blocking, or remove the need for lifecycle ownership**.

**Backpressure** protects systems when producers outrun consumers by combining bounded queues, fixed workers, semaphores, transport flow control, rate limits, admission control, and load shedding. A `Queue(maxsize)` protects only items inside that queue; bounding total RAM requires accounting for created tasks, payloads, socket buffers, DB pools, active work, and durable backlogs.

Latency is more than service time: near saturation, **queue wait** and tail percentiles spike nonlinearly. Track **arrival rates, throughput, queue depth/age, in-flight counts, p95/p99 latency, event-loop lag, and resource usage**, tuning against actual workloads and SLAs.

Always ask: **"When downstream stalls or fails, how does upstream react, where is data buffered, is total work strictly bounded, who owns cancelled tasks, and can the system recover without losing or duplicating critical side effects?"** Answering those questions forms the foundation of correct, resilient, scalable asynchronous services.
