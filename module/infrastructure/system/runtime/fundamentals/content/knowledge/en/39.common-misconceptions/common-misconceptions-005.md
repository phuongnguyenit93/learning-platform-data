# Asynchronous Execution Does Not Automatically Guarantee Parallelism or Higher Performance

Asynchronous execution allows an operation to yield control while waiting for an event or result so the runtime can perform other work. This organization is useful when a program must manage many operations waiting on I/O, timers, messages, or external dependencies. However, **asynchronous does not automatically mean multiple tasks are running simultaneously on multiple CPU cores**, nor does it guarantee an individual operation completes faster.

Three concepts must be distinguished: **asynchronous** describes how an operation waits and resumes; **concurrency** describes multiple operations whose execution lifetimes overlap or make progress together; **parallelism** describes multiple pieces of work genuinely executing simultaneously on separate processing units. A runtime can handle many asynchronous tasks on a single thread; it can also use a thread pool or multiple processes to execute in parallel. Each model has its own costs and limits.

This lesson belongs to the **Common Misconceptions** chapter of **RUNTIME_FUNDAMENTALS**. Here, runtime refers to the runtime of programs and software in general, not tied to any single programming language. The principles apply to event loops, thread pools, I/O completions, workers, processes, services, and distributed systems; exact syntax and APIs depend on the platform.

## 1. Three Concepts to Distinguish

| Concept | Meaning | Example |
| --- | --- | --- |
| Asynchronous | An operation can yield control while waiting and resume when a result/event arrives | Sending a request, registering completion, then processing when the response returns |
| Concurrency | Multiple operations have overlapping active intervals and can interleave progress | One event loop managing many requests waiting on the network |
| Parallelism | Multiple pieces of work actually run at the same instant on different execution units | Two workers on two CPU cores processing two independent jobs |

These concepts are related but not synonymous:

- You can have concurrency without parallelism.
- You can use an asynchronous API while only one operation is active.
- You can have parallelism in a program using synchronous APIs, such as multiple processes running simultaneously.
- A system can combine asynchronous coordination with parallel workers.

### 1.1. Asynchronous Is a Property of How Waiting Works

An asynchronous operation typically separates initiating work from receiving its result. The caller does not have to block a thread solely to wait; the runtime or operating system can signal completion later.

That says nothing about where the work is executed. It may be:

- Handled by a device or the kernel.
- Executed by another thread.
- Executed by another process.
- Resumed by the event loop on the same thread.
- Simply waiting on a timer or message.

### 1.2. Concurrency Is Not Necessarily Simultaneous Execution

On a single CPU core, a runtime can switch back and forth among tasks. At any single instant only one task is actually running on that core, yet many tasks coexist and make progress across different intervals.

### 1.3. Parallelism Requires Actual Execution Capacity

To run in parallel, the system needs multiple available execution units: CPU cores, processors, worker threads, or processes. Having more workers than cores does not create additional compute capacity; it may simply increase the number of tasks competing for CPU.

## 2. Diagram Distinguishing Async, Concurrency, and Parallelism

~~~mermaid
flowchart TD
    A["An operation is initiated"] --> B{"Must wait for an event/result?"}
    B -->|"Yes"| C["Can use asynchronous coordination"]
    B -->|"No"| D["Can continue synchronously"]
    C --> E{"Are multiple operations active overlappingly?"}
    D --> E
    E -->|"Yes"| F["Concurrency"]
    E -->|"No"| G["No significant concurrency yet"]
    F --> H{"Are multiple execution units running simultaneously?"}
    H -->|"Yes"| I["Parallelism"]
    H -->|"No"| J["Concurrent but not parallel"]
~~~

The diagram depicts independent questions. One operation can use asynchronous coordination without multiple concurrent operations; concurrency likewise does not prove parallelism.

## 3. Event Loop: Many Tasks, One Execution Thread

An event loop typically runs on a single thread and alternates among ready tasks/callbacks. When a task starts asynchronous I/O, it registers the request and yields control. While I/O is waiting, the event loop can handle other tasks. When completion is reported, the task is placed back into the queue to resume.

~~~text
while event_loop_is_running:
    event = wait_for_ready_event()
    task = dispatch(event)
    run_task_until_it_yields_or_completes()
~~~

This model can manage many connections with fewer threads than holding one waiting thread per connection. However, code running directly on the event-loop thread still executes sequentially.

### 3.1. One CPU-Bound Task Can Block the Event Loop

If a task executes a long computation loop without yielding, the event loop cannot process other callbacks, timers, or I/O completions on that same thread.

Symptoms can include:

- Multiple requests experiencing higher latency together.
- Delayed timers.
- Network responses being ready yet callbacks firing late.
- Rising event-loop lag.

Offloading CPU-heavy work to a worker pool or separate process lets the event loop keep serving I/O, though data transfer costs and worker limits must be considered.

### 3.2. Yielding Does Not Mean Moving to Another CPU

When a task yields, it returns control to the scheduler/event loop. The resumed task may run on the exact same thread and core. Yielding creates room for other tasks to progress; it does not create parallelism on its own.

## 4. Asynchronous I/O Does Not Mean I/O Runs on Another Thread

An asynchronous I/O API can use various mechanisms:

- The kernel signals completion via a completion port or event notification.
- Hardware performs DMA and raises an interrupt/completion.
- The runtime uses non-blocking I/O and monitors readiness.
- The runtime dispatches a blocking call to a thread pool.
- A library uses dedicated workers to execute I/O.

Therefore, the word "async" alone is insufficient to infer a separate thread. You must know the API's implementation and contract.

### 4.1. Readiness and Completion

Two common notification styles:

- **Readiness notification:** signals that a resource can be read/written without blocking under current conditions; the application still performs the I/O operation.
- **Completion notification:** signals that an operation has finished or produced a result; the runtime receives the result and continues processing.

These are two different models. Both can support asynchronous programming without requiring a dedicated thread per operation.

### 4.2. Async Wrappers Around Blocking I/O

Some runtimes expose asynchronous APIs by offloading blocking calls onto a thread pool. The caller is not blocked, yet a worker thread remains occupied while waiting on I/O.

If too many such operations wait simultaneously, the thread pool can run out of workers. You must therefore know whether an API uses native asynchronous I/O or wraps blocking calls with workers.

## 5. Thread Pools Are Not Infinite Resources

A thread pool uses a bounded set of workers to perform work. It can isolate CPU-heavy or blocking work from the event loop and cap thread creation.

However:

- The pool can exhaust workers.
- Queues can grow unboundedly if uncontrolled.
- Workers can be tied up by blocking I/O or synchronous waits.
- Increasing pool size can increase memory, context switching, and contention.
- Multiple independent pools can contend for the same CPU or dependency.

### 5.1. Pool Starvation

If every worker blocks waiting on child tasks submitted to the same pool, child tasks have no workers available to run. This is thread-pool starvation and can resemble a deadlock.

### 5.2. Blocking Inside Workers

A worker held in a synchronous wait cannot pick up other work. If the workload involves many waiting operations, the number of needed workers can climb rapidly.

Avoid synchronously waiting on the result of another task in the same pool unless the scheduler structure guarantees a worker exists to run that task.

## 6. Async Does Not Make a CPU Calculation Run Faster

A CPU-bound calculation must execute the same number of instructions and data accesses whether invoked via a synchronous or asynchronous API. Turning it into an async task does not reduce the amount of work.

Example:

~~~text
async calculate_report():
    result = perform_large_cpu_calculation()
    return result
~~~

If the computation runs continuously on the event-loop thread, it still occupies that thread until completion or an explicit yield. Declaring an operation as async does not automatically move the calculation to another worker.

### 6.1. When Can Parallelism Help CPU-Bound Work?

If work can be split into independent pieces with reasonable data and coordination costs, multiple workers across multiple cores can reduce completion time or raise throughput.

However, gains depend on:

- How many cores are genuinely available.
- Whether the workload splits into independent parts.
- Whether there is shared state or lock contention.
- Overhead of creating tasks, copying data, and aggregating results.
- CPU quotas and other workloads on the host.
- Memory bandwidth and cache locality.

### 6.2. Amdahl's Law

If a fraction of work must run sequentially, that fraction caps the maximum speedup when adding workers.

\[
Speedup(N) = \frac{1}{S + \frac{1-S}{N}}
\]

Where $S$ is the sequential fraction and $N$ is the ideal number of parallel execution units. This formula is an idealized model; real-world overhead, contention, and resource limits can yield lower speedup.

## 7. Async Is Usually Helpful for I/O-Bound Workloads

For workloads waiting on network, database, disk, or timers, waiting time can far exceed CPU execution time. If APIs allow tasks to yield while waiting, the runtime can use fewer threads to manage many pending operations.

Potential benefits include:

- Increasing the number of connections/tasks manageable with the same thread count.
- Reducing threads tied up solely waiting on I/O.
- Reducing stack memory for many threads compared to a thread-per-operation model.
- Letting the event loop keep processing other work while I/O waits.

This is a benefit in concurrency management and resource utilization; it does not guarantee the database, disk, or remote service responds faster.

### 7.1. Async Can Improve Overall Throughput

If previously each request held a thread while waiting on I/O, an async model can free threads to handle other requests. With large numbers of pending I/O operations, a service can serve more requests within the same resource budget.

This holds only when the bottleneck lies in thread-holding cost or waiter management, not when downstream is already saturated.

### 7.2. Async Does Not Eliminate Dependency Latency

A query taking 300 ms at the database still takes that time to complete. Async lets the thread do other work during the wait, but does not turn a 300 ms query into a 10 ms query.

## 8. Async Has Its Own Overhead

Asynchronous coordination also consumes resources:

- Creating and managing task/state machines.
- Storing continuations or callbacks.
- Enqueueing/dequeueing tasks.
- Switching logical contexts.
- Allocating futures/promises or operation objects.
- Synchronizing completion and cancellation.
- Copying or retaining data until the operation completes.

For very short operations, this overhead can exceed the useful work. A small tight computation loop running synchronously can be faster than creating a task per item.

### 8.1. Task Granularity

Tasks that are too small inflate scheduling, queue, and allocation costs. Tasks that are too large reduce load-balancing opportunities and cancellation responsiveness.

Choose task sizes where useful work is large enough relative to overhead while retaining appropriate checkpoints and distributability.

### 8.2. Context Switching and Cache Locality

Moving tasks across threads/workers can hurt CPU cache locality or raise synchronization costs. A good scheduler can mitigate this cost, though it cannot eliminate all overhead.

## 9. Async Can Increase Latency

An asynchronous operation may pass through multiple steps:

1. Create task and continuation.
2. Enqueue the operation.
3. Wait for the scheduler to pick up the task.
4. Wait for I/O or dependency.
5. Enqueue completion.
6. Wait for worker/event loop to resume.
7. Execute remaining processing.

If queues grow long or the scheduler is busy, extra waiting time can raise latency.

### 9.1. Queueing Delay

Async allows many operations to exist simultaneously, yet if arrival rate exceeds service rate, queues still grow. A system can track thousands of waiters, yet cannot finish them faster than dependency capacity allows.

### 9.2. Tail Latency

Some requests may wait much longer due to queues, pool saturation, event-loop lag, or downstream tail latency. Average latency can mask this effect; inspect p95/p99 and queue age.

## 10. High Concurrency Does Not Mean High Throughput

Concurrency is the number of operations with overlapping active lifetimes. Raising concurrency beyond capacity can:

- Increase queue depth.
- Increase memory held for waiting operations.
- Increase connection count.
- Increase lock contention.
- Overload downstream services.
- Increase timeouts and retries.

Throughput generally rises only until a resource or dependency becomes the limit. Beyond that point, adding concurrency may only worsen latency and error rates.

### 10.1. Concurrency Limits

Set appropriate limits for:

- In-flight requests.
- Running jobs.
- Open connections.
- Active queries.
- Tasks in worker pools.
- Queued items and total bytes.

These limits protect both the process and its dependencies.

### 10.2. Backpressure

Backpressure slows producers or rejects additional work when consumers cannot keep up. It prevents unbounded queues from turning a brief overload into prolonged memory exhaustion.

Async APIs do not automatically provide proper backpressure for every application; define queue capacity, admission policies, and full-queue behavior.

## 11. Completion Order and Ordering

When multiple asynchronous operations run concurrently, completion order can differ from initiation order.

Example:

~~~text
start request A
start request B
complete request B
complete request A
~~~

If the application requires ordering, design it explicitly:

- Sequential processing per key or partition.
- Sequence numbers and order checks.
- Serializing updates to shared state.
- Reorder buffers when outputs must follow input order.

Do not assume async completion preserves request order.

### 11.1. Ordering Can Reduce Concurrency

If every operation must complete in order, one slow operation can hold back subsequent results. This is head-of-line blocking. Weigh business semantics carefully before imposing global ordering.

## 12. Concurrency Exposes Race Conditions

When multiple operations can interleave or run in parallel, they may read/write shared state together.

Example:

~~~text
if balance >= amount:
    balance = balance - amount
~~~

Two operations reading the same balance before either updates it can both decide funds are sufficient, producing incorrect results if unsynchronized.

### 12.1. Async Is Not Immune to Races

Even a single-threaded event loop can suffer logical races if a task yields between steps and another task modifies state before the first resumes.

Parallel threads add data races and memory visibility concerns on top of that.

### 12.2. Ways to Protect State

- Locks or transactions.
- Atomic operations.
- Immutable snapshots.
- Single-owner/message passing.
- Partitioning state by key.
- Version checks or compare-and-swap.

Choose mechanisms according to invariants and memory models. Do not add locks indiscriminately, as locks can also create contention or deadlocks.

## 13. Error Handling in Async Workflows

Errors can occur before an operation starts, while waiting, when processing completion, or inside callbacks/continuations.

An asynchronous workflow must define:

- How errors are returned to the caller.
- Whether a failing child task cancels siblings.
- Whether errors are retried.
- Which thread completion callbacks may run on.
- How cleanup errors are recorded.
- Which operation is responsible for aggregating errors.

### 13.1. Fire-and-Forget

Launching a task and dropping its reference can leave errors unobserved, allow tasks to run after their owner exits, or prevent timely resource cleanup.

Use fire-and-forget only with a clear owner/supervisor, error reporting, lifetime, and shutdown policy.

### 13.2. Cancellation and Timeouts

Caller timeout does not automatically stop background work. Cancellation must propagate down to tasks and dependencies; operations must reach a terminal state before resources are released.

Otherwise, async can spawn orphan tasks that continue consuming resources long after the caller gave up waiting.

## 14. Sync-over-Async and Async-over-Sync

These two combinations can cause problems:

- **Sync-over-async:** invoking an async operation but blocking a thread to wait for the result.
- **Async-over-sync:** wrapping a blocking call in a task/worker so the caller does not block.

### 14.1. Sync-over-Async

Blocking a thread waiting on a task can:

- Hold a worker unnecessarily.
- Cause thread-pool starvation.
- Deadlock if the continuation needs to run on the blocked context/thread.
- Defeat the benefits of asynchronous coordination.

Whenever possible, keep the flow async end-to-end instead of blocking in the middle.

### 14.2. Async-over-Sync

Moving blocking calls into a worker pool can protect the event loop, yet a worker remains occupied while waiting. Too many blocking operations will exhaust the pool.

Cap concurrency, timeouts, and queues; prefer true asynchronous I/O APIs when the platform offers them.

## 15. Async and Resource Consumption

Async can reduce thread count, but that does not mean using less of every resource type.

A waiting task may still hold:

- Request body or response buffers.
- Closures/contexts and object graphs.
- Connections or sessions.
- Timers and cancellation registrations.
- Queue slots or metadata.
- File handles or transaction state.

If millions of tasks wait concurrently, memory and connections can still run out.

### 15.1. Holding Resources Across Await/Yield

If an operation holds a lock, connection, or transaction across a long wait, that resource cannot be used by other operations. Consider holding resources only for the scope truly needed.

For instance, avoid keeping a database transaction open while waiting on an external service if steps can be separated while preserving consistency.

### 15.2. Async Needs Resource Budgets

Track:

- Active tasks and waiting tasks.
- Total bytes in queues.
- Connection/handle counts.
- Worker utilization.
- Cancellation and orphan tasks.
- Task age and deadlines.

Async does not replace resource limits or admission control.

## 16. Async and Fairness

One task can continuously spawn more tasks or monopolize event-loop time. Without scheduler fairness or proper yielding, other tasks can be delayed.

Measures:

- Cap consecutive steps before yielding.
- Split large work into chunks.
- Use schedulers/worker pools with appropriate policies.
- Set quotas per tenant or workload type.
- Cap queues and task creation.
- Separate latency-sensitive workloads from batch work.

Fairness is a property of the scheduler and overall policy, not something gained automatically by using async APIs.

## 17. When Should Asynchronous Execution Be Used?

Async is typically appropriate when:

- Many I/O operations are waiting concurrently.
- You want to manage many connections with a bounded thread count.
- The runtime provides efficient I/O completion or readiness.
- Tasks can yield instead of holding threads while waiting.
- You need cancellation/deadlines and composition across operations.
- Work can be modeled cleanly as a state machine or continuation.

It does not necessarily help when:

- Work is tiny and overhead outweighs useful work.
- CPU-bound workloads run on a single event loop.
- The async API merely wraps blocking operations using an already saturated pool.
- Code must serialize all state with little wait overlap.
- A dependency is already the bottleneck and cannot scale capacity.

## 18. When Should Parallel Execution Be Used?

Parallelism can fit when:

- CPU-bound work can be partitioned into independent pieces.
- Multiple cores or execution units are available.
- Task splitting and result aggregation cost less than the gain.
- Shared state is minimized or properly synchronized.
- Resource quotas and memory bandwidth still have headroom.

Do not blindly increase parallelism when:

- Work mostly waits on a sequential dependency.
- Heavy lock contention exists.
- Memory bandwidth is already saturated.
- Tasks are too small.
- CPU quotas cap the workload at a low level.
- The host is contending with other workloads.

## 19. Combining Async and Parallel Workers

Many systems use an event loop to accept and coordinate I/O, then dispatch CPU-heavy work to a worker pool or separate processes.

~~~mermaid
flowchart TD
    A["Incoming request"] --> B["Event loop / async coordinator"]
    B --> C["Start asynchronous I/O"]
    C --> D["I/O completion event"]
    D --> E{"CPU-heavy processing?"}
    E -->|"No"| F["Continue on event loop"]
    E -->|"Yes"| G["Bounded worker pool"]
    G --> H["Parallel work if cores are available"]
    H --> I["Return result / completion"]
    F --> I
    I --> J["Send response"]
~~~

This hybrid model must bound the worker pool, queue, and data transferred between the event loop and workers. If the worker pool saturates, the event loop may keep accepting requests and build up a backlog without backpressure.

## 20. Example Comparing Three Ways of Handling an I/O Request

Suppose each request waits about 200 ms on a remote service and uses little CPU.

### 20.1. One Thread Synchronously Waiting per Request

Each request holds a thread for most of the wait time. This is simple, but thread counts, stack memory, and scheduler overhead scale with concurrent connections.

### 20.2. One Event Loop with Asynchronous I/O

The event loop initiates I/O and moves on to process other requests. When a response arrives, completion is queued to resume. Many requests can wait concurrently without one dedicated thread per request, provided the I/O stack supports that model.

### 20.3. A Thread Pool Wrapping Blocking I/O

The caller need not block, yet each blocking I/O call occupies a worker until completion. If the pool is small, tasks wait in queues; if the pool is too large, thread overhead and downstream concurrency spike.

No single model is always best. Consider connection counts, wait durations, platform APIs, resource budgets, and observability.

## 21. Measuring Async and Parallelism

Do not judge effectiveness solely by task count or thread count. Measure:

| Category | Metrics |
| --- | --- |
| Latency | p50, p95, p99, timeouts, and queue wait |
| Throughput | Operations completed per second |
| Event loop | Loop lag, callback delay, task scheduling delay |
| Tasks | Active, pending, completed, cancelled, and task age |
| Thread pool | Active/idle workers, queue depth, worker starvation |
| CPU | Per-core usage, run queue, throttling, and CPU time |
| Memory | RSS, task/context memory, buffers, and allocation rate |
| I/O | In-flight operations, completion latency, connection wait |
| Downstream | Service time, pool wait, rate limits, and errors |
| Fairness | Queue age and latency by tenant/priority |

### 21.1. Measure CPU Time and Wall-Clock Time Separately

Wall-clock time measures elapsed time from start to finish, including waits. CPU time measures processor time spent actively executing process/thread work per tool semantics.

An operation with 500 ms wall-clock time and 5 ms CPU time is likely mostly waiting. One where both metrics are close is likely mostly computing or busy-looping.

### 21.2. Measuring Event-Loop Lag

You can schedule a periodic timer and measure the delay between the expected firing time and when the callback actually runs. Rising lag suggests a blocked event loop, CPU contention, or callback backlog.

This metric is a signal, not a standalone root cause; combine it with profiles and queue metrics.

## 22. Benchmarking Properly

When comparing synchronous, asynchronous, and parallel execution, keep workloads equivalent:

- Same inputs and request mix.
- Same instance count and resource limits.
- Same dependency or simulated dependency with matching latency.
- Same cache/warm-up conditions.
- Same concurrency/arrival rate.
- Same correctness and timeout criteria.

### 22.1. Do Not Benchmark Only a Single Request

A single operation may run faster synchronously because it avoids overhead. Yet under load with many I/O-waiting requests, async can use threads and memory more efficiently.

Conversely, a high-throughput benchmark can mask tail latency or error rates. Inspect both latency distributions and resource usage.

### 22.2. Closed-Loop vs. Open-Loop Load

A closed-loop load generator sends the next request only after the previous finishes; when the system slows, the send rate drops automatically. An open-loop generator sends according to an arrival schedule independent of responses, exposing queue growth and overload.

Ensure the load generator itself does not become the bottleneck and document the measurement methodology.

### 22.3. Warm-Up and Steady State

Runtimes can have JIT, caches, connection pools, or lazy initialization. Measuring too early can capture startup/warm-up rather than steady state. However, startup latency also matters if real workloads spawn processes frequently.

## 23. Common Misconceptions

**"Async means running in parallel."** False. A single-threaded event loop can manage many waiting operations by interleaving them.

**"Async makes CPU-bound functions faster."** False. Unless work is split across multiple execution units, CPU work stays the same; async may only add overhead.

**"Every async operation gets its own thread."** False. Many runtimes use event loops, kernel completions, or readiness notifications; some APIs wrap blocking calls in a thread pool.

**"Async I/O makes the database or network faster."** Not automatically. It can free threads while waiting, yet dependency latency remains.

**"More concurrency always increases throughput."** False. Queues, memory, lock contention, and downstream saturation can slow the system down.

**"Bigger thread pools are always better."** False. Oversized pools increase context switching, memory usage, contention, and pressure on dependencies.

**"Event loops do not need to worry about CPU."** False. One long CPU-bound callback can stall every other task on the event-loop thread.

**"Async cannot have races because there is only one thread."** False. Tasks can interleave across yield/await points and mutate shared state concurrently.

**"Caller timeout means the background operation stopped."** False. Cancellation must be propagated and acknowledged; otherwise tasks can keep holding resources.

**"Async always uses less memory."** False. Waiting tasks still hold contexts, buffers, connections, and object graphs.

**"Parallelism always improves latency."** False. Overhead, serialization, contention, quotas, and sequential portions can limit or slow the system.

## 24. Choosing an Execution Approach

| Workload | Potentially suitable approach | What to monitor |
| --- | --- | --- |
| Many independent I/O operations | Async I/O / event loop | Event-loop lag, in-flight I/O, queues, and connections |
| Splittable CPU-heavy work | Bounded parallel workers/processes | CPU utilization, speedup, contention, and memory |
| Small, sequential work | Synchronous execution | Baseline overhead and latency |
| Blocking library with no async API | Dedicated/bounded worker pool | Pool queue, worker occupancy, and timeouts |
| Many requests waiting downstream | Async coordination + admission/backpressure | Downstream latency, in-flight count, and queue age |
| Workflows requiring ordering | Sequential per key/partition or ordered commit | Head-of-line blocking and ordering correctness |

This table provides guidelines, not rigid rules. Real workloads may require combining multiple models.

## 25. Self-Check

**Question 1.** How does asynchronous execution differ from concurrency?

**Answer:** Asynchronous describes how an operation waits and resumes; concurrency describes multiple operations having overlapping active lifetimes.

**Question 2.** How does concurrency differ from parallelism?

**Answer:** Concurrency allows multiple operations to make progress over time; parallelism is truly simultaneous execution on multiple execution units.

**Question 3.** Why can an event loop handle many requests without running in parallel?

**Answer:** When a task waits on I/O, it yields; the event loop uses the same thread to run another task and resumes when completion arrives.

**Question 4.** Does async make CPU-bound calculations faster?

**Answer:** Not automatically. Speeding up computation usually requires splitting work across multiple execution units while accounting for overhead and contention.

**Question 5.** Why can async-over-sync still exhaust a thread pool?

**Answer:** Blocking calls still hold workers while waiting; too many concurrent operations can occupy every worker.

**Question 6.** Why can adding concurrency reduce throughput?

**Answer:** It can increase queueing, memory usage, lock contention, and load on an already saturated dependency.

**Question 7.** Why must event loops avoid long CPU-bound callbacks?

**Answer:** A callback occupying the event-loop thread prevents other tasks, timers, and I/O completions from being processed promptly.

**Question 8.** Can single-threaded async have race conditions?

**Answer:** Yes. Tasks can yield between steps, allowing another task to modify shared state before the first task resumes.

**Question 9.** What should be measured when benchmarking async vs. synchronous execution?

**Answer:** Latency percentiles, throughput, CPU/wall-clock time, queues, memory, worker usage, downstream wait, errors, and timeouts on equivalent workloads.

**Question 10.** Does async automatically provide backpressure?

**Answer:** No. You need queue limits, concurrency caps, and admission policies to control pending work.

**Remember:** Asynchronous describes how waiting and resumption work; concurrency describes multiple operations progressing together; parallelism requires multiple execution units genuinely running simultaneously. An event loop can manage many I/O waiters on one thread, yet long CPU-bound callbacks will stall the loop. Thread pools can run blocking or parallel work, yet have finite capacity. Async can improve I/O concurrency management, yet does not inherently speed up dependencies, reduce CPU work, or guarantee better throughput/latency. Measure real workloads, queues, wait times, resource usage, and tail latency; enforce backpressure, cap concurrency, and verify correctness before choosing a model for programs and software runtimes in general.
