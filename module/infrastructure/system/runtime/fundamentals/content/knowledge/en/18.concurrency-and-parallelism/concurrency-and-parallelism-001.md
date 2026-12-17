# Distinguishing Making Progress on Multiple Tasks from Executing at the Same Time

## 1. Why distinguish concurrency from parallelism?

A server can receive multiple requests at the same time. While request A is waiting for data from disk or network, the system can process request B. A multi-core computer can also execute instructions of A and B on different cores during the same time period. Both cases help the system serve multiple pieces of work, but their execution mechanisms are not the same.

Two concepts need to be distinguished:

- **Concurrency:** multiple tasks have open execution progress and can take turns or coordinate to make progress together over a period of time.
- **Parallelism:** multiple pieces of work are actually executed at the same time on different processing units.

This lesson belongs to the **Concurrency and Parallelism** chapter of **RUNTIME_FUNDAMENTALS** — exploring runtime independently of any programming language. Runtime in this lesson refers to the runtime of **programs and software in general**, not belonging to a single programming language. The concepts apply to processes, threads, tasks, event loops, worker pools, distributed systems, and hardware accelerators.

**Key takeaway:** concurrency is about organizing multiple tasks so they make progress together; parallelism is about executing multiple pieces of work at the same time. A program can be concurrent without being parallel, and can leverage parallelism inside a concurrent system.

## 2. What is concurrency?

**Concurrency** is the capability of a system to manage multiple tasks that are in progress during the same period. Tasks can take turns using the CPU, waiting for I/O, sending messages, receiving results, or resuming when a condition is met.

The important point is not that every task runs at the exact same instant, but that the system can organize the progress of multiple tasks so they advance together.

Example on a single CPU core:

```text
Time →
CPU:  A A A | B B | A A | C C C | B B | A

A, B, and C all make progress during the same period,
but at any single instant the core executes only one instruction stream.
```

The CPU switches from one task to another. When A waits for I/O, the system can run B; when A's data is ready, A can resume. This is concurrency even though no two instruction streams run physically at the same time on that core.

### What problems does concurrency solve?

- Keeps the system responsive while a task is waiting for I/O or an event.
- Manages multiple active requests, sessions, tasks, or events.
- Separates work into units that can make progress independently.
- Allows the system to use wait time to do other work.
- Organizes coordination among producers, consumers, workers, and other components.

Concurrency is a matter of **structure, scheduling, and work coordination**. A concurrent system can still run on a single core.

## 3. What is parallelism?

**Parallelism** is the execution of multiple pieces of work truly at the same time. This typically requires multiple processing units: multiple CPU cores, multiple CPUs, GPU compute units, or other independent compute resources.

Example:

```text
Time →
Core 1:  A A A A A A A A
Core 2:  B B B B B B B B
Core 3:  C C C C C C C C

A, B, and C are executed simultaneously on different cores.
```

Parallelism can help reduce the completion time of a large task by splitting it into parts that can run independently. It can also increase throughput by processing multiple requests or work items within the same period.

### Conditions for parallelism to help

- There are enough independent or splittable pieces of work.
- There are enough processing units to run those pieces of work.
- The overhead of splitting work, synchronizing, and aggregating results does not outweigh the benefit.
- The pieces of work do not contend excessively over shared data or resources.
- The system has sufficient memory, bandwidth, and I/O capacity.

Having many cores does not mean every program automatically runs in parallel. Work must be structured and the runtime must schedule it to utilize those processing units.

## 4. Direct comparison

| Criterion | Concurrency | Parallelism |
| --- | --- | --- |
| **Focus** | Multiple tasks making progress together | Multiple pieces of work executing at the same time |
| **Core question** | How do we manage multiple active tasks? | How do we execute multiple pieces of work simultaneously? |
| **Minimum cores** | Can require only one core | Typically requires multiple independent processing units |
| **How it works** | Interleaving, preemption, event loops, async, or multiple threads | Multiple cores/CPUs/compute units executing pieces of work |
| **Common benefits** | Good responsiveness, utilizing wait time, managing many tasks | Increasing compute capacity or throughput when work can be split |
| **Challenges** | Coordination, state, synchronization, race conditions | Work splitting, load balancing, synchronization, resource contention, and coordination overhead |
| **Can exist alone?** | Can be concurrent on one core without being parallel | Parallel execution is usually also a form of multiple tasks making progress together |

The two terms should not be used as synonyms. Concurrency does not guarantee physical simultaneous execution; parallelism is not merely having many tasks created.

## 5. Visualizing with two timelines

### Concurrent but not parallel

```text
One CPU core
Time ─────────────────────────────────────>
        | A | B | A | C | B | A | C |

Only one task uses the core at each point in time.
Tasks take turns and make progress together.
```

### Concurrent and parallel

```text
Multiple CPU cores
Time ─────────────────────────────────────>
Core 1: | A | A | A | A | A |
Core 2: | B | B | B | B | B |
Core 3: | C | C | C | C | C |

A, B, and C have overlapping execution spans in time.
```

The two timelines illustrate the difference between **interleaving over time** and **executing at the same time**. A real-world application may transition between both states: some tasks wait and take turns while other tasks run across multiple cores.

## 6. Concurrency on a single core: interleaving and context switching

On a single core, the operating system or runtime can divide CPU time into turns. One thread runs for an interval, then is paused so another thread can run. Switching from one execution context to another is commonly called a **context switch**.

A context switch may require saving the state of the currently running thread and restoring the state of the next thread, such as the program counter, stack pointer, registers, and scheduling metadata.

### Preemptive scheduling

With **preemptive scheduling**, the scheduler can pause a running thread to give the CPU to another thread, for example when its time slice expires or a higher-priority thread needs to run.

### Cooperative scheduling

With **cooperative scheduling**, a task typically yields control voluntarily at yield points, await points, when waiting for events, or upon completion. If a task does not yield and runs for too long, other tasks on the same event loop can suffer CPU starvation.

### Context switching has a cost

- Saving and restoring execution state.
- Impacting CPU cache and TLB locality.
- Altering branch prediction history.
- Scheduler and internal synchronization overhead.
- Potentially increasing latency if switching happens too frequently.

Concurrency does not mean the more threads, the better. The number of execution units must match the workload and available resources.

## 7. Why do I/O-bound workloads benefit from concurrency?

An **I/O-bound** workload spends a large portion of its time waiting on the network, disk, database, or devices. While one request waits, the CPU can process another request.

Example of a server receiving three requests:

```text
Request A: process ── wait for database ─────── process result
Request B:         process ─ wait for network ── process result
Request C:                 process ── wait for file ─ process result

The CPU can do other work while a request is waiting.
```

Concurrency increases the number of active requests being managed and reduces CPU time wasted waiting for I/O. However, if a downstream service is already overloaded, accepting more concurrent requests can lengthen queues and increase latency.

### Blocking I/O and asynchronous I/O

- **Blocking I/O:** the calling thread invokes an operation and may be blocked until the operation completes.
- **Asynchronous I/O:** the program initiates an operation and continues other work; when the result is ready, the runtime notifies or resumes the corresponding task.

Both can support concurrency. Blocking I/O typically requires enough threads to hold the waiting operations; asynchronous I/O can manage many waiting operations with fewer threads if the runtime and APIs support it.

## 8. CPU-bound workloads and parallelism

A **CPU-bound** workload spends most of its time computing: image processing, data compression, simulation, encryption, numerical analysis, or matrix operations.

If the work can be divided into independent parts, running those parts on multiple cores can shorten completion time.

Example of summing parts of a large array:

```text
Input: [ ... large dataset ... ]

Worker 1: process elements 0       to N/4
Worker 2: process elements N/4     to N/2
Worker 3: process elements N/2     to 3N/4
Worker 4: process elements 3N/4    to N

Coordinator: combine the four partial results
```

If the data regions do not overlap and combining results has low overhead, the work can run in parallel. If every worker must continuously lock the same data structure, the benefit can drop sharply.

### Many threads do not automatically create parallelism

If the runtime or environment has only one execution unit available at a time, multiple threads may still only take turns. Conversely, a runtime can use a worker pool to dispatch tasks onto multiple cores when resources are available.

## 9. A system can be both concurrent and parallel

In practice, the two concepts are often combined:

- The system receives multiple concurrent requests.
- Each request is split into smaller tasks.
- The scheduler distributes tasks across workers.
- Multiple workers run in parallel on different cores.
- Some tasks wait for I/O and yield resources to other tasks.
- Results are aggregated and returned for the corresponding request.

```mermaid
flowchart TD
    IN["Multiple active requests"] --> SCHED["Runtime / task scheduler"]
    SCHED --> Q["Ready queue"]
    Q --> W1["Worker on Core 1"]
    Q --> W2["Worker on Core 2"]
    Q --> W3["Worker on Core 3"]
    W1 --> IO["Some tasks wait for I/O"]
    W2 --> DONE["Task completes"]
    W3 --> DONE
    IO --> Q
    DONE --> OUT["Result / response"]
```

The diagram shows concurrency at the system level and parallelism at the worker execution level. A task waiting for I/O can return to the ready queue when its event completes.

## 10. Where do processes, threads, and tasks fit into this picture?

Different execution units provide ways to organize concurrency and parallelism:

| Unit | Description | Common Role |
| --- | --- | --- |
| **Process** | An OS-managed process, typically with its own address space | Isolating and deploying multiple independent components |
| **Thread** | An execution stream scheduled by the scheduler within a process | Running concurrently and potentially in parallel across multiple cores |
| **Task/job** | A logical unit of work managed by the application/runtime | Breaking down work, enqueueing, and scheduling |
| **Coroutine/fiber** | A lightweight execution unit that can suspend and resume under the runtime | Managing many waiting tasks at lower cost than threads in some environments |
| **Event/callback** | Work triggered when an event occurs | Responding to I/O, timers, or messages |

A task does not necessarily equal a thread. One task can run on a thread pool; many tasks can run sequentially on a single thread; or many tasks can be distributed across multiple threads for parallelism.

## 11. Event loops and concurrency without one thread per task

An **event loop** is a loop mechanism that receives events, selects ready callbacks/tasks, and executes them. While an asynchronous I/O operation is waiting, the event loop can handle other events instead of keeping a separate thread blocked for each operation.

Example:

```text
while event_loop_is_running:
    events = wait_for_ready_events()
    for event in events:
        run_callback_or_resume_task(event)
```

An event loop can run on a single thread and manage many concurrent I/O operations. That does not automatically create parallelism for CPU-bound callbacks: if a callback runs a long computation without yielding, other events on the same loop must wait.

### When additional workers are needed

A common design is for the event loop to receive events and offload CPU-bound work to a worker pool. When a worker finishes, the result is posted back to the event loop to update state or send a response.

## 12. Asynchronous does not mean parallel

**Asynchronous** describes initiating and resuming an operation without blocking the calling thread for the entire wait duration. It typically supports concurrency, but does not necessarily execute multiple CPU instructions at the same time.

Example:

```text
start request A ──> await response
start request B ──> await response
handle event C
resume request B
resume request A
```

A single event loop can alternate managing A, B, and C. Network operations may be handled by the hardware/OS while the event loop does other work, yet CPU callbacks on the event loop still execute sequentially.

Conversely, a synchronous API can also be called from multiple threads on multiple cores and run in parallel. Therefore:

- Async is usually a technique supporting concurrency.
- Parallelism is an execution property of running at the same time.
- Async does not guarantee parallelism; synchronous does not preclude parallelism.

## 13. Scheduling: who decides which work runs?

The **scheduler** decides which execution unit is granted processing resources and when. Depending on the system, the scheduler may reside in the OS, runtime, framework, or across multiple coordinated layers.

Common strategies include:

- **Time slicing:** dividing CPU time into turns.
- **Priority scheduling:** prioritizing tasks according to priority levels.
- **Work stealing:** an idle worker takes tasks from another worker's queue.
- **Work sharing:** a worker moves tasks to another queue to balance load.
- **Cooperative yielding:** a task voluntarily yields when waiting or reaching a yield point.
- **Event-driven scheduling:** activating a task when an event becomes ready.

### Work stealing

In a worker pool, each worker can maintain a task queue. When a worker runs out of work, it pulls tasks from another worker's queue. This mechanism can help balance load when task durations vary.

However, work stealing incurs overhead for queue access, synchronization, data migration, and locality. It does not guarantee perfect balance for every workload.

## 14. Throughput, latency, and responsiveness

Concurrency and parallelism can improve different goals:

- **Latency:** the time a single request or task takes to complete.
- **Throughput:** the number of requests or amount of work completed per unit of time.
- **Responsiveness:** whether the system continues accepting and responding to events/users while other work is waiting or running long.

| Goal | Can concurrency help? | Can parallelism help? |
| --- | --- | --- |
| Staying responsive during I/O wait | Yes, by running other work | Possible, though not strictly required |
| Increasing active requests managed | Yes | Can increase processing capacity |
| Shortening a large CPU computation | Not necessarily | Yes, if work is split effectively |
| Increasing throughput | Possible, especially for I/O-bound | Yes, if CPU-bound with sufficient resources |
| Reducing p99 latency | Can reduce wait, though queues/locks may worsen it | Can reduce processing time, though contention may increase |

A system can have high throughput yet high latency if queues grow long. Adding concurrency can increase the number of waiting tasks without increasing actual processing capacity.

## 15. Scaling limits: overhead and Amdahl's law

When splitting work into multiple parts running in parallel, the serial portion still must execute. Additionally, there is overhead for task creation, scheduling, synchronization, data transfer, and result aggregation.

**Amdahl's law** describes the speedup limit when part of the work cannot be parallelized. If the serial fraction is \(S\) and the remaining fraction is divided across \(N\) ideal processing units, the approximate maximum speedup is:

\[
\text{Speedup}(N)=\frac{1}{S+\frac{1-S}{N}}
\]

For example, if 20% of the time is serial (\(S=0.2\)), even with infinite cores the ideal speedup cannot exceed 5x:

\[
\lim_{N\to\infty}\text{Speedup}(N)=\frac{1}{0.2}=5
\]

This is an idealized model. In practice, synchronization, contention, memory bandwidth, load imbalance, and scheduling overhead can make actual speedup lower.

## 16. Why can adding threads or tasks make a system slower?

Adding execution units can increase:

- Context switches and scheduler overhead.
- Contention on locks, atomics, and shared data structures.
- Cache misses, false sharing, and memory bandwidth pressure.
- Number of stacks, buffers, queues, and metadata that must be retained.
- Number of connections to databases or external services.
- Wait time due to oversubscription (more runnable threads than processing units).

### Oversubscription

If a machine has few cores but too many runnable CPU-bound threads, the scheduler must switch frequently. Each thread gets less CPU time, cache locality degrades, and throughput can drop.

### Queue growth

If producers create tasks faster than workers process them, queues grow. The system may appear to manage more concurrent work, but latency and memory footprint can rise while throughput stays flat.

Concurrency needs appropriate limits, not "the more the better."

## 17. Splitting work to run in parallel

Work can be split along two main directions:

- **Data parallelism:** applying the same operation to multiple independent portions of data.
- **Task parallelism:** running different kinds of work or processing steps concurrently.

### Data parallelism

Example of processing a large image across non-overlapping regions:

```text
Image
┌────────────┬────────────┐
│ Tile 1     │ Tile 2     │
├────────────┼────────────┤
│ Tile 3     │ Tile 4     │
└────────────┴────────────┘

Worker 1 → Tile 1
Worker 2 → Tile 2
Worker 3 → Tile 3
Worker 4 → Tile 4
```

Workers apply the same algorithm to different regions of data.

### Task parallelism

For example, order processing can perform validation, inventory check, and shipping calculation concurrently if the steps are independent:

```text
                Order
                  |
          ┌───────┼────────┐
          v       v        v
       Validate  Inventory Shipping
          └───────┼────────┘
                  v
             Combine result
```

If one step depends on the result of another step, they cannot run completely in parallel. A dependency graph must be identified before splitting tasks.

## 18. Dependency graphs and critical path

A large job often has dependent steps. A **dependency graph** describes which step must complete before another. The **critical path** is the chain of dependencies with the longest total duration and determines the minimum completion time under ideal conditions.

Example:

```mermaid
flowchart TD
    A["Read data"] --> B["Preprocess"]
    B --> C["Compute part 1"]
    B --> D["Compute part 2"]
    B --> E["Compute part 3"]
    C --> F["Aggregate results"]
    D --> F
    E --> F
    F --> G["Write results"]
```

The three compute steps can run in parallel after preprocessing completes. However, the aggregation step must wait for all three. If part 2 is much slower, it can lie on the critical path and dictate total completion time.

Adding workers to part 1 or part 3 will not necessarily help if part 2 remains the bottleneck.

## 19. Shared state and synchronization

Concurrency and parallelism increase the likelihood of multiple execution units accessing the same data. If data can change, you must determine:

- Who is allowed to read and who is allowed to write?
- Can multiple writers operate simultaneously?
- Which operations must be atomic?
- When does new data become visible to other threads?
- Can a task be cancelled or retried?

Common strategies:

| Strategy | Idea | Trade-off |
| --- | --- | --- |
| **Immutable data** | Data cannot change after creation | May require creating new versions or copying |
| **Ownership transfer** | Only one unit owns update rights at a time | Requires managing ownership transfer |
| **Message passing** | Exchanging messages instead of mutating shared state | Incurs transmission/serialization overhead |
| **Mutex/lock** | Protecting shared data regions | Can cause contention or deadlock |
| **Atomic operations** | Updating a value atomically | Ordering and lock-free structures are complex |
| **Transactional approach** | Grouping changes into transactions with commit/rollback rules | Can be costly and requires conflict handling |

No single synchronization approach fits every situation. Infrequently changing data may suit immutable sharing; frequently updated data may require locks or clear ownership.

## 20. Race conditions and data races

A **race condition** occurs when the outcome depends on the order or timing of concurrent operations. A **data race** is a memory access bug where multiple threads perform conflicting accesses (at least one write) without proper synchronization according to the runtime contract.

Example of a business-level race condition:

1. Two requests both read remaining stock quantity as 1.
2. Both decide there is sufficient stock.
3. Both create an order.
4. The system oversells inventory.

Example of a data race:

```text
shared counter = 0

Thread A: read counter
Thread B: read counter
Thread A: write counter + 1
Thread B: write counter + 1
```

The result may lose one increment. Atomic increment, a lock, or a proper ownership protocol is required.

The two concepts are not synonymous: a race condition can exist at the business level even if every individual memory operation is atomic; a data race is a memory-access-level issue.

## 21. Message passing and actor-style concurrency

Instead of multiple threads mutating a shared data structure, a system can assign ownership of state to a dedicated component and send messages to it.

Example:

```text
Client A ── message ──┐
                      v
                  Account worker
                      ^
Client B ── message ──┘

Account worker processes messages sequentially
and updates its own account state.
```

This is a form of organizing concurrency via message passing / actor style. Multiple actors can process in parallel; each actor can serialize operations on its own state.

Benefits:

- Reduces direct sharing of mutable state.
- Clearer state ownership boundaries.
- Easier to queue and distribute work.

Trade-offs:

- Requires managing queues, backpressure, and message ordering.
- Messages can be delayed, duplicated, or lost depending on the system.
- Requires designing retries, idempotency, and state recovery.

Message passing does not automatically eliminate all race conditions; it changes where and how coordination happens.

## 22. Concurrency in distributed systems

Concurrency does not only occur within a single machine. Multiple services or nodes can process requests and events simultaneously. They do not share a common physical memory the way threads in a single process can.

In distributed systems:

- Each node has its own local clock and state.
- Messages experience latency and can arrive out of order.
- Two nodes may update the same entity simultaneously.
- Network failures make it uncertain whether an operation completed.
- Consistency rules, versioning, transactions, or conflict resolution are required.

A distributed system can have high concurrency without parallelism in the sense of instructions running on the same CPU. Independent nodes can also execute in parallel across different machines.

### Example: updating the same record

Two services both read version 5 of a record and both update it. Without optimistic concurrency control, transactions, or arbitration, one update can overwrite the other.

This is a concurrent state coordination problem; adding more machines does not solve it on its own.

## 23. Resource limits and backpressure

Concurrency increases the number of active tasks. Each task may hold memory, sockets, file handles, database connections, or worker slots.

If a system accepts unbounded work:

- Queues can grow without bound.
- Memory holding payloads increases.
- Connection pools are exhausted.
- Downstream services become overloaded.
- Latency increases even when CPU is not busy.

Countermeasures:

- Bounded queue: limiting item count or total bytes.
- Backpressure: signaling producers to slow down or wait.
- Admission control: rejecting or deferring work when overloaded.
- Concurrency limit: capping the number of active tasks.
- Timeout/cancellation: terminating work that is no longer needed.
- Bulkhead: partitioning resources by group so one workload cannot exhaust the entire system.

Good concurrency stays within the limits the system can handle and has mechanisms to respond under overload.

## 24. Choosing between concurrency and parallelism

| Workload Type | Typical Suitable Approach | Reason |
| --- | --- | --- |
| Many requests waiting on network/database | Concurrency, async I/O, or thread pool | Utilizes wait time |
| Heavy numerical computation, splittable data | Parallelism across multiple cores | Increases compute capacity |
| Many independent tasks with varying durations | Task scheduler/worker pool | Load balancing and coordination |
| Single event loop handling many sockets | Event-driven concurrency | Avoids one blocked thread per socket |
| Multi-stage pipeline | Concurrency across stages; parallelism within stages if beneficial | Overlaps I/O and computation |
| Tasks sharing lots of mutable state | Reduce sharing, use ownership or synchronization | Prevents contention and data corruption |
| Downstream already overloaded | Concurrency limits/backpressure | Prevents extra queueing and latency |

Do not choose a model based solely on core count. Consider wait time, compute volume, independence, shared resources, latency/throughput goals, and coordination overhead.

## 25. Measuring effectiveness

To know whether concurrency or parallelism actually helps, measure:

| Metric | Meaning |
| --- | --- |
| **Throughput** | Number of tasks completed per second |
| **Latency percentiles** | p50, p95, p99 of completion time |
| **CPU utilization** | CPU usage level and distribution across cores |
| **Runnable/ready queue** | Number of ready threads/tasks waiting to run |
| **Queue depth/age** | Number of queued tasks and age of the oldest queued item |
| **Context switches** | Frequency of context switches |
| **Lock wait/hold time** | Time spent waiting for and holding locks |
| **Worker utilization** | Busy ratio of the worker pool |
| **I/O wait** | Time waiting for network, disk, or external services |
| **Memory footprint** | Memory held by tasks, stacks, queues, and buffers |

### How to read common metric patterns

- Low CPU, many threads blocked on I/O: concurrency or async I/O can help utilize wait time.
- High CPU, many idle cores: work may not be split or the scheduler may not be exploiting parallelism.
- High CPU on all cores, flat throughput: compute limit or contention may have been reached.
- Growing queues, maxed-out workers: producers are faster than capacity; backpressure or capacity scaling is needed.
- Sharp rise in context switches and lock wait: too many execution units or contended shared regions.

Measure on realistic workloads and compare under identical load conditions. A short microbenchmark does not always predict whole-system behavior.

## 26. Combined example: order processing service

An order intake service needs to:

1. Receive the request.
2. Read customer information.
3. Check inventory.
4. Calculate shipping fees.
5. Persist the order and return a response.

### Concurrency

While request A waits on the database, the service can continue processing request B. An event loop or worker pool manages multiple active requests.

### Parallelism

Within a single request, checking inventory across independent warehouses or calculating fees for multiple packages can be split into tasks and run across multiple workers if the steps do not depend on one another.

### Coordination

Once subtasks finish, the system aggregates results, checks business conditions, and writes the order. Order persistence requires a transaction or appropriate consistency mechanism to prevent two requests from overselling stock.

### Risks to control

- Too many concurrent requests exhausting the connection pool.
- Parallel tasks contending on caches or shared data structures.
- One slow subtask delaying the request on the critical path.
- Non-idempotent retries creating duplicate orders.
- Unbounded queues inflating memory footprint.

## 27. Common misconceptions

| Misconception | Accurate Understanding |
| --- | --- |
| "Concurrency and parallelism are the same thing." | Concurrency is multiple tasks making progress together; parallelism is executing at the same time. |
| "Having many threads means running in parallel." | Threads may simply take turns on a single core. |
| "A single core cannot run a concurrent program." | A scheduler/event loop can interleave multiple tasks on one core. |
| "Async means parallel." | Async usually enables concurrency; CPU callbacks on an event loop can still run sequentially. |
| "Synchronous cannot be parallel." | Multiple synchronous calls from different threads can still run across multiple cores. |
| "Adding threads always increases throughput." | Context switches, locks, memory bandwidth, and oversubscription can slow the system down. |
| "High CPU utilization means an efficient system." | CPU can be busy with contention, spinning, or GC without increasing throughput. |
| "Concurrency is only for I/O." | It is also used to coordinate tasks, events, pipelines, and many other kinds of work. |
| "Parallelism always makes a task faster." | Work-splitting overhead, synchronization, and serial portions can outweigh the benefit. |
| "Multiple cores automatically make data safe." | Shared state still requires ownership, synchronization, and memory ordering. |
| "Larger queues handle more load better." | Unbounded queues can push latency and memory to resource exhaustion. |
| "Message passing eliminates all concurrency bugs." | Queues, retries, message ordering, and state updates still require proper design. |

## 28. Self-check

**Question 1.** A single CPU core alternates running three tasks A, B, and C. Is this concurrency, parallelism, or both?

**Question 2.** Three tasks truly execute at the exact same time on three different cores. Which property is this?

**Question 3.** A single event loop manages 10,000 sockets waiting for I/O. Can we say it is managing concurrency? Can we conclude that 10,000 callbacks are running in parallel?

**Question 4.** A CPU-bound workload is divided into four independent parts running on four cores. Which mechanism is being utilized?

**Question 5.** Why can increasing the number of workers worsen p99 latency even when throughput barely changes?

**Question 6.** A producer generates tasks faster than workers can process them. What mechanisms are needed to prevent unbounded queue growth?

**Question 7.** A system has a business-level race condition even though all counter operations are atomic. Can this happen?

**Question 8.** Why does task parallelism need a dependency graph?

**Question 9.** A server handles multiple concurrent requests, yet each CPU callback runs sequentially on a single thread. Does the system have concurrency? Is there parallelism among those callbacks?

### Suggested answers

1. **Concurrency**, because the tasks make progress together by taking turns; on a single core there is no physical parallel execution at the same instant.
2. **Parallelism**, because the tasks execute simultaneously on multiple processing units.
3. It is managing **concurrency**. You cannot conclude that 10,000 CPU callbacks run in parallel; a single event loop typically executes callbacks sequentially.
4. **Parallelism**, specifically splitting work into independent parts to run across multiple cores.
5. Oversubscription, context switching, lock contention, queueing, or downstream contention can increase latency without increasing capacity.
6. Bounded queues, backpressure, admission control, and concurrency limits.
7. **Yes.** Each atomic operation can still participate in a flawed business decision sequence if read/check/update steps are not coordinated as a transaction.
8. To know which steps can run concurrently and which must wait for another step's result; it helps identify the critical path and avoid out-of-order execution.
9. There is **concurrency** because multiple requests are active and take turns making progress. CPU callbacks on a single thread do not run in parallel with each other.

## 29. Key takeaways

When analyzing a system with multiple tasks, ask:

1. **How many tasks are active?** This is the concurrency perspective.
2. **Are they taking turns or executing at the same time?** This is the difference between interleaving and parallelism.
3. **Who schedules them?** OS scheduler, runtime, event loop, or worker pool?
4. **Is the workload waiting or computing?** I/O-bound and CPU-bound require different organizations.
5. **Are the pieces of work independent?** The dependency graph and critical path determine parallelizability.
6. **What is the coordination cost?** Locks, queues, context switches, memory bandwidth, and backpressure all affect results.

Concurrency enables multiple tasks to make progress together by organizing and coordinating them; parallelism allows multiple pieces of work to truly run at the same time on multiple processing units. A single core can still support concurrency via interleaving or an event loop, while multiple cores only create an opportunity for parallelism when work can be split and the runtime schedules it appropriately.

For the **runtime of programs and software in general**, distinguishing these two concepts helps choose the right execution model, optimize I/O-bound and CPU-bound workloads, design safe synchronization, control queues, and evaluate performance via throughput, latency, and resource utilization.
