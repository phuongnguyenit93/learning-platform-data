# Blocking or Long-Running Tasks Delaying Other Work

## 1. Why Can One Task Slow Down the Whole System?

A runtime can manage hundreds or thousands of active tasks. However, tasks typically share a finite set of execution resources: event loops, worker threads, CPU cores, queues, locks, connection pools, or memory. If one task holds a resource for too long, other tasks must wait even when they are ready to run.

Two common causes must be distinguished:

- **Blocking task:** a thread or execution unit invokes an operation that waits in place—such as waiting on I/O, locks, semaphores, or another job's result.
- **Long-running task:** a segment of work occupies execution time for an extended duration, usually due to CPU computation, large loops, or callbacks that never yield. It might not wait on any resource yet still prevents other work from running.

This lesson belongs to the **Asynchronous Execution** chapter of **RUNTIME_FUNDAMENTALS** — exploring runtimes independent of programming language. "Runtime" here refers to the runtime of **programs and software in general**, not belonging to any specific programming language. The principles apply to event loops, worker pools, threads, task schedulers, servers, desktop applications, and task-processing systems.

**Key takeaway:** blocking holds an execution unit in a waiting state; long-running CPU work holds ownership of the execution unit. Both can delay other tasks, yet you must pinpoint exactly what is being held before choosing a fix.

## 2. Blocking and Long-Running Are Two Different Problems

| Characteristic | Blocking Task | Long-Running Task |
| --- | --- | --- |
| **What happens?** | Thread waits on a condition or resource | Thread/task keeps executing without yielding or finishing |
| **CPU during that time** | Usually low if thread sleeps on I/O/lock; can be high if busy waiting | Usually high if CPU-bound; can be low if it also waits |
| **Examples** | Blocking socket read, waiting on a lock, calling future.get() | Compressing a large file, image processing, long computation loop |
| **Typical impact** | Ties up threads/workers and exhausts pools | Monopolizes event loop/core or raises queue wait times |
| **Mitigation** | Use async/non-blocking I/O, bound workers, avoid nested waits | Chunk, yield, offload to appropriate workers, or parallelize |

One task can be both blocking and long-running in wall-clock time. For instance, a request handler might hold a worker for 10 seconds waiting on a database; worker CPU is low, yet the worker slot stays occupied. Conversely, a 200 ms compute callback does not block, yet is still long enough to cause an event loop to miss many deadlines.

## 3. Which Execution Unit Is Being Held?

Before diagnosing, identify which type of resource the work is occupying:

| Unit/Resource | Role | When Held Too Long |
| --- | --- | --- |
| **Event-loop thread** | Runs callbacks and resumes ready tasks | Many events and continuations are delayed |
| **Worker thread** | Executes work submitted to a pool | Pool runs out of workers; new work queues up |
| **CPU core** | Executes instructions | Other runnable threads must wait on the scheduler |
| **Lock/mutex** | Protects shared state | Other threads wait to enter the critical section |
| **Connection/slot** | Accesses database, service, or device | Other requests wait for the resource |
| **Queue capacity** | Holds waiting work | Producers block or memory grows |

Do not ask merely "how long did this function run?" Ask **which resource that function held, on which thread, and which other work was forced to wait because of it**.

## 4. Blocking on an Event Loop

An event loop usually runs callbacks or continuations on a dispatch thread. It receives I/O events, timers, and completions and runs corresponding work. If a callback calls a blocking API, the event loop cannot process other events on that same thread while waiting.

Example:

    async function handle_request(request):
        profile = blocking_database_query(request.user_id)
        return build_response(profile)

The outer function signature may look async, yet the database call remains blocking. While waiting on the database, the event-loop thread is held and cannot process other requests.

### Work Likely to Block an Event Loop

- Calling blocking file, network, or database APIs.
- Waiting on locks, semaphores, or conditions.
- Calling wait/get/join on futures, tasks, or threads.
- Spawning processes or commands and waiting synchronously for exit.
- Performing synchronous operations on devices or native libraries.
- Reading/writing large amounts of data via non-yielding APIs.

Short, bounded blocking may be acceptable in some systems. Long or unpredictable blocking on an event loop impacts every task sharing that loop.

## 5. CPU-Bound Callbacks Can Also Stall Event Loops

You do not need a blocking API call to tie up an event loop. A continuously running CPU-bound callback also holds the thread until it finishes or explicitly yields.

Example:

    async function handle_request(request):
        result = calculate_large_report(request.data)
        return result

If `calculate_large_report` is a synchronous function taking several seconds, wrapping it inside an async function does not make the computation yield the event loop automatically. From the scheduler's perspective, the callback is still running on the loop thread.

### Symptoms

- Event-loop lag climbs while loop CPU is high.
- Timers and small callbacks also get delayed.
- Many connections sharing the loop see higher latency even when the network is fast.
- One callback has noticeably longer duration than other callbacks.

Solutions typically offload CPU-bound parts to appropriate workers, chunk work, or parallelize if the algorithm is divisible and coordination overhead is reasonable.

## 6. Blocking Tasks Exhaust Worker Pools

A worker pool has a finite number of threads. When blocking tasks hold each worker for long durations, free slots shrink. If every worker is held, new tasks must sit in the queue even if they could run immediately once a worker is free.

```text
Worker pool: 4 workers

Worker 1: [waiting on database-----------]
Worker 2: [waiting on file---------------]
Worker 3: [waiting on lock---------------]
Worker 4: [waiting on external service---]

Queue:     [task A] [task B] [task C] ...
           No free workers left
```

A pool can saturate even while CPU utilization is low. This is why "CPU has spare headroom" does not mean "the system still has capacity to process tasks."

### Consequences

- New tasks wait long in queues.
- Completion callbacks or dependent tasks are also delayed.
- Timeouts spike and retries can generate extra load.
- Queues retain payloads and expand memory footprint.
- Certain work types may starve without fairness or dedicated pools.

## 7. Thread-Pool Starvation from Nested Waiting

A dangerous failure mode occurs when a task running inside a worker pool waits synchronously for another task submitted to the **same pool**. If all workers are waiting on child tasks, child tasks have no workers left to run on.

Example with a two-worker pool:

    Worker 1 runs Parent A:
        submit Child A
        wait for Child A

    Worker 2 runs Parent B:
        submit Child B
        wait for Child B

    Queue:
        Child A
        Child B

Both workers are waiting; both child tasks sit in the queue unable to start. This is thread-pool starvation, which can behave like deadlock even without circular mutex locking.

### How to Avoid

- Avoid blocking waits on child tasks queued to the same pool.
- Use async composition so parent tasks yield workers while waiting.
- Use a separate pool for blocking work if necessary.
- Use schedulers with work-stealing or nested-task handling where supported by runtime.
- Set bounds and monitor queue depth and active worker count.

Increasing worker count can delay the issue, yet does not replace fixing the nested-wait model.

## 8. Head-of-Line Blocking

**Head-of-line blocking** occurs when work at the front of a queue or sequential pipeline stalls, preventing subsequent work from advancing even when ready.

Example sequential queue:

    Queue: [Task A: needs slow service] [Task B: fast] [Task C: fast]

If a worker processes strictly in order and waits for A to finish, B and C must wait. This can occur in:

- Event loops with sequential callbacks.
- FIFO queues with one consumer.
- Sequential pipelines.
- Connection pools or protocols requiring ordered replies.
- One lock guarding unrelated types of work.

### Reducing Head-of-Line Blocking

- Separate queues by work type or priority.
- Use multiple consumers when semantics allow.
- Bound wait durations and route slow jobs to a separate branch.
- Allow independent parallel processing and reorder outputs only when required.
- Avoid letting unpredictable tasks share the fast path of latency-sensitive tasks.

Splitting queues can alter processing order and fairness; preserve required business semantics.

## 9. How One Long-Running Task Delays Many Others

Suppose an event loop has three callbacks:

    Callback A: 2 ms
    Callback B: 800 ms
    Callback C: 3 ms

If the loop runs callbacks sequentially and B runs between A and C, C may wait nearly 800 ms before starting. Even though C needs only 3 ms, its latency is dominated by how long B held the loop.

This is **queueing delay** caused by a sequential execution unit. C's short individual execution time does not guarantee low response time if long work precedes it.

### Why Is p99 Heavily Impacted?

Most callbacks may be short, yet a small fraction of very long callbacks can push many other requests into the latency tail. Looking only at average callback duration or aggregate throughput can miss the problem.

## 10. Breaking Up Work (Chunking)

If a CPU-bound job can be divided into small pieces, the runtime can execute one chunk at a time and yield to other work.

Example:

    while has_more_items:
        process_next_batch(batch_size)
        yield_to_scheduler_if_needed()

Instead of holding the event loop in one 2-second callback, work is broken into small batches. Between batches, the scheduler gets opportunities to run timers, I/O completions, or other callbacks.

### Choosing Chunk Size

- Too large: callbacks still hold the loop too long and cause latency.
- Too small: scheduling, state save/restore, and queue overhead grows.
- Uneven chunks: some batches may still run longer than expected.

Measure per-chunk duration and tune size against latency targets, throughput, and scheduler overhead.

### Chunking Does Not Make Computation Faster

Chunking generally improves fairness and responsiveness because other work gets turns between chunks. Total CPU needed for the computation remains roughly unchanged or rises slightly due to overhead. If the goal is reducing total computation duration, consider parallelism or algorithmic optimization.

## 11. Cooperative Yielding and Fairness

In cooperative schedulers, tasks must voluntarily yield at suitable points. A long task that never yields can hold execution and make others wait.

Yield points can be:

- Awaiting an I/O operation that is genuinely incomplete.
- Explicit yield via runtime API.
- Completing a batch of work.
- Checking cancellation and returning control.
- Enqueueing the continuation so the scheduler re-dispatches it.

### Yielding Does Not Automatically Make I/O Async

If a task calls a blocking function and yields afterward, the thread already blocked before it could yield. Use non-blocking APIs or move blocking calls off the event loop first.

### Fairness

Fairness reflects how evenly ready tasks receive opportunities to progress. Schedulers may use time slices, round-robin, priorities, quotas, or other policies. Long non-yielding tasks degrade fairness in cooperative environments; in preemptive environments, the OS scheduler can switch threads, though still subject to overhead and priority rules.

## 12. Offloading Work to Worker Pools

A common way to protect an event loop is offloading unsuitable work off the loop thread:

- Blocking I/O goes to a pool dedicated to blocking operations.
- CPU-bound tasks go to an appropriate compute pool/process/worker.
- The event loop handles coordination, completion receipt, and state updates.

```text
Event loop
   |
   +--> receive request and prepare input
   |
   +--> submit long work
   |          |
   |          v
   |      Worker pool
   |      [blocking I/O / CPU task]
   |          |
   |          v
   +<---- completion notification
   |
   +--> resume task and send response
```

### Choosing Pools by Work Type

| Pool | Suitable Work | What to Control |
| --- | --- | --- |
| **I/O blocking pool** | Legacy APIs or libraries with only blocking calls | Pending count, thread count, timeouts |
| **CPU worker pool** | Long computation runnable off the event loop | Worker count per CPU capacity, queues, load balancing |
| **Dedicated worker** | Specialized tasks needing isolation or dedicated state | Lifecycle, health, restarts, resource caps |
| **Process pool** | Compute needing address-space isolation or multi-core scaling in some runtimes | Serialization, IPC, startup, memory overhead |

Do not funnel all work types into one pool if one class can exhaust workers and starve another.

## 13. When to Use Threads, Processes, or Dedicated Workers?

Offloading choices depend on work characteristics and runtime:

- **Threads:** suit work needing shared address space or thread-safe libraries; blocking I/O holds threads.
- **Processes:** provide stronger memory and fault isolation in some cases, at the cost of communication and startup overhead.
- **Dedicated workers:** suit long, specialized, or stateful workloads; require monitoring and worker caps.
- **Event-driven I/O:** suits high volumes of waiting operations when platform APIs support it; not a solution for long CPU callbacks.

Nothing is free. Measure data transfer cost, context switching, serialization, memory footprint, and completion latency.

## 14. Concurrency Limits and Backpressure

If a system offloads everything without bounds, worker pool queues can grow infinitely. The event loop is unblocked, yet it can still create too many tasks, retain payloads, and drive memory up.

**Backpressure** slows, rejects, or makes producers wait when consumers cannot keep pace.

Implementation techniques:

- Bounded queues by count or total bytes.
- Semaphores capping in-flight tasks.
- Admission control based on load and capacity.
- Per-downstream-service concurrency limits.
- Returning overload errors or retry-after instead of accepting everything.
- Streaming large payloads instead of buffering everything in RAM.

### Example

If a worker pool executes at most 100 concurrent tasks, the system can cap active tasks at 100 and maintain a bounded queue of fixed size. When full, producers wait, slow down, or receive an overloaded status.

Backpressure keeps the system within serviceable bounds. It does not raise capacity, yet prevents unbounded backlogs from hiding overload.

## 15. Timeouts and Cancellation for Long-Running Work

A task can run long due to external dependencies, non-terminating loops, or higher-than-expected load. Define time limits and cancellation policies:

- **Timeout:** caps wait time or permitted execution time.
- **Cancellation:** asks work to stop or skip remaining steps when no longer needed.
- **Deadline propagation:** passes the same deadline through downstream steps so each step does not wait the full maximum independently.
- **Cleanup:** frees locks, buffers, connections, and temporary state when work finishes or cancels.

Cancellation is usually cooperative. If a task ignores cancel tokens/flags or sits in a non-cancellable native call, it may not stop immediately.

Never abort a task merely because it ran long if it is executing a transaction that cannot stop mid-way. Design rollback, idempotency, or compensation for side effects.

## 16. Lock Contention Also Causes Blocking

A thread can block waiting on a mutex held by another thread. If the lock-holding thread performs long work or waits on I/O, threads needing that lock are delayed.

Example:

    lock(shared_state)
    call_remote_service()   // waits long while holding lock
    update_state()
    unlock(shared_state)

While the network call waits, every thread needing `shared_state` must wait. A generally better pattern:

1. Acquire lock to read/update minimal state.
2. Release lock.
3. Perform I/O outside the lock.
4. Reacquire lock to commit if state/version remains valid.

However, if the external call and in-memory update must be atomic together, a transaction or explicit protocol is needed; you cannot arbitrarily drop locks and break invariants.

## 17. Sync-over-Async and Deadlock Risk

**Sync-over-async** means invoking an asynchronous operation and blocking for its result, such as calling wait/get on a task or future.

This causes issues:

- Current thread stays occupied while waiting.
- Worker pools exhaust if multiple tasks wait on child tasks.
- In runtimes with a synchronization context or single event loop, continuations may need to return to the exact context currently blocked.
- Holding locks while waiting can prevent continuations or dependent work from running.

### Conceptual Deadlock Scenario

1. UI/event-loop thread invokes an async operation.
2. Operation is incomplete; its continuation is scheduled back onto the UI/event loop.
3. UI/event-loop thread calls synchronous wait and blocks.
4. Continuation needs the UI/event-loop thread to run.
5. Thread blocks waiting on continuation; continuation waits on that thread.

This deadlock pattern appears in several runtimes/frameworks. Not every `future.wait` deadlocks; understand the specific environment's scheduler and context capture.

### How to Avoid

- Keep flows async end-to-end whenever possible.
- Never block an event loop or UI thread waiting on continuations needing that same thread.
- If synchronous waiting is unavoidable at a system boundary, do so on an appropriate thread without holding locks.
- Use runtime-documented context/configuration options only if you genuinely understand their semantics.

## 18. Priority Inversion and Long Work

**Priority inversion** occurs when a high-priority thread waits on a resource held by a low-priority thread while medium-priority threads keep running and preempt the low-priority thread from finishing.

Long work holding a lock can delay critical threads. Without scheduler mitigations, latency can exceed expectations.

Platform-dependent mitigations:

- Shorten lock hold durations.
- Avoid I/O or long processing inside critical sections.
- Use priority inheritance/ceiling if supported by the OS and primitives.
- Separate resources or queues by priority tier.
- Set deadlines and track lock wait times.

Raising the waiting thread's priority alone fails to help if the lock-holding thread never gets scheduled.

## 19. Head-of-Line Blocking in Queues and Pipelines

In multi-stage pipelines, a slow task at the front can block subsequent tasks from advancing:

```text
Input queue
  [slow item A] [fast item B] [fast item C]
        |
        v
Single sequential worker
        |
        v
Output queue
```

If strict processing order is not mandatory, you can:

- Separate slow and fast work into distinct queues.
- Use multiple consumers.
- Route slow tasks to a dedicated worker pool.
- Use bounded timeouts/retries.
- Allow out-of-order completion while attaching IDs to match results to the right request.

If order is a business requirement, you cannot simply process out of order without a reorder or sequence-management step.

## 20. Execution-Time Budgets and Cooperative Scheduling

In cooperative schedulers, each run slice can target a fixed time quota. When the quota expires, the task saves state and yields.

Conceptual example:

    deadline = now() + execution_budget
    while has_more_work():
        process_one_unit()
        if now() >= deadline:
            reschedule_remaining_work()
            yield

This is an illustrative model. Runtimes may use time slices, cancellation tokens, task budgets, or custom scheduler policies.

### Limitations to Watch

- Arbitrary code cannot be safely preempted at any instruction in a cooperative runtime.
- An overly large work unit can still blow past the budget.
- Yielding improves fairness without shrinking total computation.
- Saving state and rescheduling incurs overhead.

Splitting work into small, predictable units works better than only checking elapsed time after an oversized step.

## 21. Choosing Batch Sizes and Concurrency Levels

For large data processing, batch size affects both throughput and responsiveness:

| Batch | Advantages | Trade-offs |
|---|---|---|
| **Too large** | Low coordination overhead, potentially better locality | Each run takes long; other tasks wait |
| **Too small** | Frequent yield opportunities; better inter-task latency | Higher queue/scheduler overhead |
| **Balanced** | Balances processing duration and yield opportunities | Requires measurement and workload tuning |

Parallelism must also align with CPU cores, memory bandwidth, and downstream capacity. Adding workers once saturated can raise contention without raising throughput.

## 22. Measurement: Finding Which Task Delays Others

Do not measure only how long the long task takes; also measure how long other tasks wait behind it.

| Metric | Meaning |
|---|---|
| **Event-loop lag** | Delay of the event loop relative to when events needed handling |
| **Callback/task duration** | Time each callback/task holds an execution unit |
| **Worker active/idle count** | How many workers are busy vs idle |
| **Worker queue depth/age** | Queued task count and age of the oldest waiting task |
| **Thread blocked time** | Time threads spend waiting on locks, I/O, or futures |
| **Lock wait/hold time** | Time waiting for locks and duration locks are held |
| **CPU utilization/run queue** | CPU saturation and runnable threads awaiting scheduling |
| **In-flight operations** | Number of waiting or executing operations |
| **Timeout/cancellation rate** | Share of tasks failing to finish within deadlines |
| **Latency percentiles** | p50/p95/p99 of impacted tasks and requests |

### Reading Metric Patterns

- High event-loop lag, high loop CPU: look for long CPU-bound callbacks or non-yielding loops.
- High event-loop lag, low loop CPU: look for blocking I/O, locks, or synchronous waits.
- Growing worker queue, all workers busy, low CPU: workers likely blocked waiting on external resources.
- Growing worker queue, high CPU across cores: CPU capacity likely saturated.
- High lock wait: find threads holding locks too long and inspect critical sections.
- High queue age despite steady throughput: possible head-of-line blocking or poor fairness.

## 23. Diagnostic Workflow

1. **Locate the delay:** event loop, worker pool, CPU, lock, queue, or downstream resource?
2. **Find the longest work:** which callback, task, native call, or critical section takes the time?
3. **Separate waiting from computing:** are threads blocked, runnable, or burning CPU?
4. **Measure queueing delay:** how long does work wait before starting and after finishing prior steps?
5. **Check worker saturation:** are all workers occupied by one class of work?
6. **Check nested waits:** do tasks wait on child tasks inside the same pool or event loop?
7. **Inspect locks:** is there I/O, callbacks, or long work inside lock-protected sections?
8. **Correlate dependencies:** does one slow task stall the entire pipeline or request?
9. **Check load and backpressure:** are producers generating work faster than capacity?
10. **Apply targeted changes:** offload, chunk, yield, split pools, shrink lock scope, or bound concurrency.
11. **Re-measure:** compare latency percentiles, throughput, CPU, queues, and memory under the same workload.

Thread dumps, profilers, event-loop diagnostics, distributed traces, and queue metrics complement each other. A single stack trace snapshot may miss tasks that only intermittently stall the loop.

## 24. Applied Example: Report-Generation API

An API generates reports from millions of records. It accepts requests on an event loop, reads data, aggregates, and outputs a file.

### Design Prone to Delays

    async function create_report(request):
        rows = await read_data_async(request)
        report = calculate_all_rows(rows)  // CPU-bound, runs long on loop
        save_file_blocking(report)         // blocking I/O on loop
        return report_url

The last two steps cause two distinct problems:

- `calculate_all_rows` ties up the event-loop thread with CPU work.
- `save_file_blocking` blocks the event-loop thread waiting on file I/O.

### Responsibility-Separated Design

    async function create_report(request):
        rows = await read_data_async(request)
        report = await run_on_cpu_workers(calculate_report, rows)
        report_url = await save_file_async(report)
        return report_url

In this design, I/O uses proper async APIs; long computation moves to CPU workers. If datasets are huge, stream or batch them to avoid holding all rows/reports in RAM.

### Limits Still Required

- Cap concurrent running reports.
- Bound input data volume and output file size.
- Use a bounded queue for CPU workers.
- Enforce timeouts/cancellation and temporary file cleanup.
- Track read, compute, write, and queueing durations separately.

## 25. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "Only blocking APIs slow down event loops." | Long CPU-bound callbacks also monopolize event-loop threads. |
| "In an async function, every call inside is async." | A blocking call inside still blocks the current thread. |
| "Low CPU means the worker pool has spare capacity." | Workers can all be blocked on I/O/locks while CPU sits idle. |
| "Adding workers always fixes starvation." | Nested waits, downstream saturation, and unbounded queues can still stall. |
| "Yielding makes computation finish faster." | Yielding helps other tasks progress; total work may not shrink. |
| "Continuous non-blocking polling is fine." | Busy waiting wastes CPU and slows other tasks down. |
| "Optimizing average duration is enough." | Rare long callbacks can still spike p99 latency sharply. |
| "Putting everything into one worker pool is simplest." | Blocking tasks can fill the pool and starve CPU or completion tasks. |
| "Big queues absorb every spike." | Unbounded queues just defer overload while raising memory/latency. |
| "Splitting queues is always safe." | It can alter ordering, fairness, and business semantics. |
| "Cancelling a task stops side effects." | Native calls or external services may continue; a cancellation contract is needed. |
| "A task waiting on a future cannot deadlock without mutexes." | Thread-pool starvation or sync-over-async can deadlock without classic lock cycles. |

## 26. Self-Check

**Question 1.** A CPU-bound callback runs for 500 ms on an event loop without calling any blocking API. Can it delay timers and I/O completions?

**Question 2.** A worker pool has 8 workers, all waiting on the database. Why is CPU low yet new tasks still queue up?

**Question 3.** Two parent tasks occupy both workers and both wait on child tasks in the pool queue. What is this issue?

**Question 4.** Why can splitting a 2-second calculation into chunks improve responsiveness without necessarily reducing total CPU time?

**Question 5.** How does head-of-line blocking differ from CPU saturation?

**Question 6.** When should work go to a CPU worker pool instead of an I/O blocking pool?

**Question 7.** Why does increasing worker count not always fix worker-pool starvation?

**Question 8.** Event-loop lag is high while CPU is low. What causes should be investigated?

**Question 9.** An async task is awaited synchronously with wait on a UI thread. What risk arises?

**Question 10.** Why are bounded queues and backpressure needed when offloading many tasks?

### Answer Hints

1. **Yes.** The callback occupies the loop thread for 500 ms; other callbacks/timers/completions on the loop must wait even though no blocking API was called.
2. Because workers are finite resources all held in waiting state; idle CPU does not free worker slots.
3. **Thread-pool starvation**, which can lead to deadlock since child tasks have no workers left to execute.
4. Chunking gives the scheduler opportunities to run other tasks between batches; total computation stays nearly constant and may increase slightly from scheduling overhead.
5. Head-of-line blocking is earlier work in a queue/sequential path blocking later work; CPU saturation is insufficient CPU capacity for runnable threads. Both can occur together.
6. A CPU worker pool suits long CPU calculations; an I/O blocking pool suits I/O waits or blocking APIs.
7. Tasks may still wait nestedly, exhausting the larger pool; downstream may saturate; queues and resources remain finite.
8. Blocking I/O, lock waits, synchronous future waits, native callbacks, or the loop thread waiting on a resource.
9. The UI thread blocks; continuations needing to return to the UI context can deadlock in some runtimes.
10. To bound pending work, memory, and downstream resources; backpressure prevents producers from endlessly exceeding consumer capacity.

## 27. Summary

When one job slows down others, ask:

1. **Is the task waiting or running?** Blocking holds a thread; CPU-bound holds execution turns.
2. **Which resource is held?** Event loop, worker, CPU, lock, connection, or queue?
3. **What else must wait because of it?** Other callbacks, child tasks, subsequent requests, or the entire pipeline?
4. **Can execution style change?** Async I/O, offloading, chunking, yielding, or separate pools?
5. **Are limits and observability in place?** Are queues, concurrency, timeouts, cancellation, and latency metrics controlled?

Blocking tasks hold threads while waiting; long-running CPU-bound tasks hold execution time. On event loops, either can delay many callbacks; in worker pools, blocking can exhaust workers and nested waits can starve; in sequential queues, one slow item causes head-of-line blocking. Identify the held resource accurately and choose appropriate async I/O, worker isolation, chunking, cooperative yielding, concurrency limits, or backpressure.

For **runtimes of programs and software in general**, understanding these delay sources keeps event loops responsive, prevents worker-pool starvation, controls tail latency, and maintains stable throughput under rising load.
