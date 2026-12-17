# CPU-Bound Work and I/O-Bound Work

## Learning Objectives

In the **Scheduling** chapter of **RUNTIME_FUNDAMENTALS — Understanding language-agnostic runtimes**, this lesson helps you:

1. Distinguish CPU-bound work from I/O-bound work.
2. Understand how execution time, wait time, concurrency, and parallelism affect work processing capacity.
3. Recognize the roles of the scheduler, worker pools, threads, event loops, and asynchronous I/O mechanisms.
4. Organize worker counts and concurrency levels based on workload traits instead of using one configuration for every type of work.
5. Analyze oversubscription, context switching, head-of-line blocking, queue buildup, and external resource limits.
6. Measure throughput, latency, CPU utilization, wait times, and queue depth to tune execution scheduling.

> **Scope:** Runtime in this module refers to the execution environment of **programs and software in general**, not tied to any specific programming language. CPU-bound and I/O-bound describe workload characteristics, not fixed labels of a language, thread, or API. Thread pools, event loops, and async I/O mechanisms vary by runtime and OS.

## 1. Two Common Types of Work

Work running inside a program generally spends time on two groups of activities:

- **Executing instructions on the CPU:** computation, data processing, compression/decompression, encryption, parsing, searching, or transforming data structures.
- **Waiting for a resource or event:** waiting for data from the network, disk, database, device, synchronization lock, another process, or a timer.

Depending on which portion dominates, a workload is typically described as:

| Work Type | Key Trait | Examples |
| --- | --- | --- |
| **CPU-bound** | Frequently needs CPU; progress is limited by compute capacity | Video encoding, data compression, simulations, large-scale data analysis |
| **I/O-bound** | Significant fraction of time waiting on I/O or external events | Network API calls, database queries, file reads, waiting on devices |

These are two ends of a spectrum. A single request might download data over the network, parse JSON, query a database, and then encrypt the response. It has both I/O-bound phases and CPU-bound phases.

**I/O-bound does not mean the CPU is completely idle**, and CPU-bound does not mean it never waits on I/O. Examine which portion of time and which resource truly limits the workload's progress.

## 2. CPU-Bound: Work Limited by Compute Capacity

A CPU-bound job involves many operations that must execute on the CPU. Once data and dependencies are ready, the job progresses primarily when granted CPU time.

Examples:

- Matrix math or physics simulations.
- Data compression, decompression, or encryption.
- Image rendering, video transcoding.
- Parsing or transforming large volumes of in-memory data.
- Computing hashes over large datasets.

### What Happens When Adding Workers?

If one worker already saturates one logical CPU and more CPU-bound work exists, adding workers enables utilizing more logical CPUs. However, once worker count exceeds granted CPU capacity, workers contend for runtime.

~~~mermaid
flowchart TD
    A["Many CPU-bound jobs"] --> B["Work queue"]
    B --> C["Scheduler picks worker"]
    C --> D["Worker executes on CPU"]
    D --> E["Completes or is preempted"]
    E --> C
~~~

For CPU-bound work, increasing concurrency does not automatically make a single computation faster. Speed can improve when an algorithm is split into independent parts running in parallel across multiple CPUs, subject to work-splitting, synchronization, and result-merging overhead.

### Common Limits

- **CPU quota or affinity:** a process may only be allowed to use a subset of the machine's CPUs.
- **Memory bandwidth:** multiple workers accessing data concurrently can hit memory-bandwidth limits.
- **Cache contention:** workers can contend for caches or cause data to bounce across caches.
- **Synchronization:** lock and atomic contention can force workers to wait on one another.
- **Serial portion:** non-parallelizable parts of the work cap overall speedup.

Therefore, measure scaling as worker count increases from low to high, rather than assuming more threads always equals faster execution.

## 3. I/O-Bound: Work Frequently Waiting on External Resources

An I/O-bound job spends a significant portion of its time waiting on external systems or services. While waiting, a thread may use zero CPU yet still hold resources such as a stack, memory, handles, connections, or a pool slot.

Examples:

- Sending an HTTP request and waiting for a response.
- Waiting on a database query.
- Reading data from a storage device.
- Waiting for a message from a queue or socket.
- Waiting for a peripheral device to finish an operation.

### Waiting on I/O Is Not Executing

~~~text
Request starts
    -> prepare data on CPU
    -> issue I/O request
    -> wait for response (thread may block or task suspends)
    -> process result on CPU
    -> complete
~~~

If the thread blocks while waiting, the OS scheduler can run another thread. If the runtime uses async I/O, the task can suspend and the worker can process other tasks; when I/O finishes, the runtime re-queues the task to resume.

This lets a small group of workers manage many pending operations, though it does not eliminate the response latency of the remote server, disk, or database.

### How Can Increasing Concurrency Help?

Suppose a request uses a tiny amount of CPU time and then waits a long time on the network. With only one synchronous worker, that worker blocks and other requests must wait. Allowing many I/O-waiting requests to coexist lets the CPU process other requests during the wait.

However, overly high concurrency can cause:

- Too many connections to databases or external services.
- Growing queues and longer wait times.
- Memory consumed by pending requests.
- Exhaustion of OS resources such as socket/file handles.
- Overloading dependent services, triggering timeouts and retries.

Consequently, concurrency must be bounded by the capacity of the entire system, not just CPU count.

## 4. Concurrency and Parallelism

These two concepts are related yet distinct:

- **Concurrency:** multiple tasks have overlapping progress within the same time span; the runtime interleaves or manages waiting states so multiple jobs move forward together.
- **Parallelism:** multiple tasks genuinely execute at the exact same instant on different processing units.

~~~mermaid
flowchart TB
    subgraph C["Concurrency on a single worker"]
        A1["Task A"] --> A2["Task B"]
        A2 --> A3["Task A resumes"]
        A3 --> A4["Task C"]
    end
    subgraph P["Parallelism across multiple CPUs"]
        B1["CPU 0: Task A"]
        B2["CPU 1: Task B"]
        B3["CPU 2: Task C"]
    end
~~~

Concurrency helps I/O-bound workloads because one task waits while another advances. Parallelism helps CPU-bound workloads because multiple compute parts execute simultaneously. A system can use both: many concurrent requests, some of whose CPU steps are parallelized.

**Having many existing tasks does not mean they run simultaneously across multiple CPUs.** An event loop can manage thousands of tasks yet execute callbacks on one thread at any moment.

## 5. The Scheduler and Where Work Waits

In a multi-layered system, multiple queues can exist:

1. **Application queue:** work waiting for the application to accept or classify it.
2. **Runtime scheduler queue:** ready tasks not yet picked up by a worker.
3. **OS run queue:** runnable threads waiting for the OS scheduler to grant a CPU.
4. **I/O wait:** operations waiting on a device or service to complete.
5. **Resource queue:** work waiting on a connection pool, lock, semaphore, or quota.

~~~mermaid
flowchart TD
    A["Request / job"] --> B["Application queue"]
    B --> C["Runtime scheduler"]
    C --> D["Worker thread"]
    D --> E{"Needs CPU or I/O?"}
    E -->|CPU| F["OS run queue"]
    F --> G["CPU executes"]
    E -->|I/O| H["I/O or resource wait"]
    H --> I["Completion event"]
    I --> C
    G --> J["Complete / enqueue next step"]
~~~

Without measuring the right queue, misdiagnosis is easy. For example, low CPU utilization paired with slow requests may stem from a slow database, exhausted connection pool, or overly long wait queue; adding CPU workers will not fix that bottleneck.

## 6. Thread Pools for CPU-Bound Work

A thread pool keeps a pre-created group of workers to execute work rather than spawning a new thread per task. For CPU-bound workloads, the pool is typically configured near the number of usable logical CPUs and then tuned via benchmarks.

### Why Not Spawn Unlimited Workers?

A CPU can execute only as many threads simultaneously as hardware resources and scheduler policies allow. When too many runnable workers exist:

- Many workers contend for the same CPU time.
- Context switches increase.
- Cache locality can degrade.
- Memory consumed by stacks and thread state grows.
- Per-task latency can rise even without throughput gains.

### Worker Count Should Reflect Effective CPU

Do not simply take the physical CPU count listed in machine specs. A process may be constrained by:

- Container CPU quota/cpuset.
- Thread/process CPU affinity.
- Processor groups or system configuration.
- Load from other processes.
- Deployment platform resource limits.

Initial worker counts can start from the logical CPUs permitted to the process, then must be measured. SMT siblings, memory-bound workloads, and contention can shift the optimal worker count away from logical CPU count.

## 7. Thread Pools and Concurrency for I/O-Bound Work

For I/O-bound work, a thread may spend most of its time blocked. If a pool has few workers and all wait on I/O, new tasks cannot run even when CPUs are idle.

Approaches include:

- **Blocking worker pool:** more workers so some keep taking work while others wait. Requires bounding thread count and in-flight operations.
- **Asynchronous I/O:** completion events or callbacks allow tasks to yield workers while I/O is pending.
- **Dedicated I/O threads/event loop:** one or a few threads manage many sockets/handles and dispatch events.
- **Bounded queues and semaphores:** cap in-flight operations to protect dependent services.

There is no fixed thread ratio that fits every I/O-bound workload. Factor in average wait time, blocking degree, connection count, memory footprint, file descriptor limits, connection pools, and downstream capacity.

### Async I/O Does Not Mean Zero Threads

A runtime can use:

- Asynchronous OS APIs that deliver completion notifications.
- An internal thread pool to execute inherently blocking operations.
- An event loop paired with a worker pool for computation.

Thus, "async" describes how the application waits and resumes work, not necessarily that zero threads are used underneath. Inspect the exact runtime/API.

## 8. Event Loops and the Risk of Blocking the Dispatch Thread

An event loop typically processes events and callbacks on a single thread or a small group of dispatch threads. It can manage many concurrent I/O connections, provided each callback on the event-loop thread finishes quickly so other events get serviced.

If long CPU-bound work or blocking calls run on the event loop:

- Other callbacks must wait.
- Timers and timeouts can be delayed.
- Completed I/O callbacks sit unprocessed.
- Latency rises even with unchanged connection counts.

A common architecture:

~~~mermaid
flowchart LR
    A["Event loop"] --> B["Receive I/O completion"]
    B --> C["Run short callback"]
    C --> D{"Heavy CPU work?"}
    D -->|No| A
    D -->|Yes| E["CPU worker pool"]
    E --> F["Compute"]
    F --> G["Send result back to event loop"]
    G --> A
~~~

The event loop handles dispatch and I/O completions; the worker pool handles heavy computation; results return to the event loop to finish I/O or update state.

## 9. Mixed Workloads: Split Stages Instead of Applying One Label

A real-world request may alternate between CPU-bound and I/O-bound phases several times:

~~~text
Receive request
    -> parse data (CPU)
    -> query database (I/O)
    -> transform result (CPU)
    -> call external service (I/O)
    -> encrypt/encode response (CPU)
    -> send response (I/O)
~~~

If one blocking worker thread runs the whole chain, it stays tied up while waiting on the database or network. With async I/O, the task can suspend during waiting phases and use workers for CPU phases when needed.

A common breakdown:

| Stage | Primary Resource | Suitable Organization |
| --- | --- | --- |
| Receive and wait on request | Socket/network I/O | Event loop or async I/O |
| Parse/validate | CPU and memory | CPU worker pool if heavy processing |
| Query database | Connection pool and I/O | Async client or bounded pool |
| Transform data | CPU/memory bandwidth | CPU worker pool, batching, or vectorization |
| Call external service | Network and service quota | Async I/O, timeouts, and concurrency limits |
| Return response | Network I/O | Event loop or async I/O |

Not every tiny CPU step needs offloading to another worker. Dispatching has overhead too; split when computation is heavy enough or risks stalling the event loop.

## 10. Oversubscription and Context Switching

**Oversubscription** occurs when runnable workers or competing tasks exceed the serving capacity of a resource—for example, hundreds of CPU-bound threads competing for a small set of logical CPUs.

Consequences can include:

- Frequent context switching.
- Poor cache and TLB locality.
- CPU spending time on scheduler management instead of useful work.
- Long queues and rising latency.
- Degraded fairness across tasks.

Context switches are necessary for the scheduler to share CPUs, yet excessive switching increases overhead. Not every context switch is bad; switching CPUs to another thread when one thread blocks on I/O is beneficial.

### Oversubscription at Other Layers

Even with a reasonable thread count, a system can oversubscribe elsewhere:

- Too many requests waiting on a database.
- Too many concurrent tasks hitting a low-quota API.
- Too many jobs holding large memory buffers.
- Too many connections contending on one server.

Concurrency limits must be placed at whichever resource is the actual bottleneck.

## 11. Queues, Backpressure, and Head-of-Line Blocking

When arrival rates exceed completion rates, queues grow. Unbounded queues retain ever more requests and payloads, driving up latency and memory footprint.

**Backpressure** slows or bounds producers when consumers cannot keep up. Examples:

- Bounded-capacity queues.
- Semaphores capping concurrent executing requests.
- Connection pools bounding concurrent queries.
- Producers blocking or receiving rejection signals when queues fill.
- Rate limiting or load shedding.

### Head-of-Line Blocking

A slow job at the front of a queue can stall jobs behind it even if those jobs could run independently. This is head-of-line blocking.

For instance, a small pool handles both heavy CPU jobs and short I/O tasks. If all workers are occupied by long CPU jobs or blocking calls, lightweight tasks wait. Mitigations include workload classification, dedicated pools, appropriate priorities, or separate queues.

Splitting queues/pools also has costs: higher configuration complexity, resource fragmentation, and one pool sitting idle while another overloads. Measure before splitting.

## 12. Timeouts, Cancellation, and Retries in I/O-Bound Workloads

I/O operations can hang or fail to complete. Systems need clear rules for:

- **Timeouts:** maximum wait duration for an operation or stage.
- **Cancellation:** how to cancel work when the caller no longer needs the result.
- **Retries:** conditions and retry limits for transient errors.
- **Deadline propagation:** passing request deadlines across dependent services.

Unbounded retries can amplify overloads: a slow service triggers timeouts, clients retry, request volume spikes, and the service slows further. Cap retries, use backoff/jitter, and distinguish retryable from permanent errors.

Cancellation also does not mean the underlying operation halts instantly. Some APIs only cancel waiting for the result while the I/O or device work keeps running; understand API semantics and clean up resources properly.

## 13. Throughput and Latency: What to Optimize?

Two core metrics:

- **Throughput:** work completed per unit of time.
- **Latency:** time for a single job from start to finish.

Increasing concurrency can boost throughput up to resource saturation. Beyond that point, queueing and contention flatten or reduce throughput while latency keeps climbing.

~~~mermaid
flowchart LR
    A["Low concurrency"] --> B["Increase concurrency"]
    B --> C["Throughput rises"]
    C --> D["Resources saturate"]
    D --> E["Queues and contention grow"]
    E --> F["Latency rises, throughput plateaus or drops"]
~~~

Do not optimize solely for average throughput if the system has p95/p99 latency targets. A service may push through more requests overall while making tail requests wait very long.

### Intuitive Little's Law

In a stable system, a common relationship is:

\[
L = \lambda W
\]

Where:

- \(L\): average number of jobs in the system.
- \(\lambda\): average throughput or completion rate.
- \(W\): average time a job spends in the system.

For example, if a system completes an average of 100 requests per second and each request stays in the system an average of 0.2 seconds, roughly 20 requests exist in the system on average. This holds for stable systems measured across consistent boundaries; it does not directly prescribe optimal worker count or CPU time.

## 14. How to Measure and Classify Workloads

Do not assign labels from CPU utilization alone. Combine multiple signals:

| Metric | Typical CPU-Bound Signal | Typical I/O-Bound Signal |
| --- | --- | --- |
| CPU utilization | High across granted CPUs if enough work exists | May be low or spiky due to wait times |
| Thread state | Many workers runnable/running | Many workers blocked/waiting or tasks suspended |
| I/O latency | Usually not the primary bottleneck | Often directly governs progress |
| Queue depth | CPU/worker queues may grow | I/O, connection, or service wait queues may grow |
| Throughput as workers increase | Scales until CPU saturation, then plateaus | Scales by overlapping waits until downstream saturates |
| CPU time / wall-clock time | Higher ratio | Lower ratio due to wait time |

Work can be limited by locks or memory bandwidth without high CPU utilization. That is not necessarily I/O-bound; identify which resource it is waiting on.

### Measurement Procedure

1. Define the work boundary: a request, job, or stage.
2. Measure wall-clock time and CPU time on the same sample.
3. Record time spent waiting on network, disk, database, locks, and connection pools if applicable.
4. Track CPU utilization relative to effective CPUs, thread states, and run queues.
5. Measure queue depth, throughput, p50/p95/p99 latency, and timeout errors.
6. Increase concurrency in steps and observe the saturation point.
7. Benchmark CPU and I/O stages independently to isolate bottlenecks.

## 15. Examples of Choosing Scheduling Strategies

### Example A — Batch Image Encoding

Each image requires heavy computation and almost never waits on external services. This is a CPU-bound workload.

Split images into independent jobs and use a CPU worker pool. Start near the number of granted logical CPUs, then measure throughput, CPU utilization, memory bandwidth, and latency. If adding workers plateaus throughput while raising latency, the pool may already be too large.

### Example B — Gateway Calling Multiple Services

A gateway receives requests, calls multiple APIs, and waits for responses. This is I/O-bound during the waiting phase.

Async I/O or an event loop can manage many pending requests without one blocked thread per request. Cap concurrent requests, connection pools, timeouts, and retries to avoid overloading downstream dependencies.

### Example C — Reading Data Then Analyzing

An application reads files or object storage, then parses and computes. This is a mixed workload.

Use an I/O pipeline to read asynchronously, then feed ready data into a CPU worker pool. Bound the queue between the two stages so RAM does not fill with unread buffers if the CPU stage falls behind.

### Example D — A Stuck Worker Pool

A pool has 8 workers. All workers run long blocking database calls; CPUs sit idle yet new tasks have no workers to run on.

Adding CPUs will not fix the issue while the pool remains tied up by I/O. Consider an async database client, a separate I/O pool, connection limits, or sizing workers around database capacity.

## 16. Configuration Principles

1. **Classify by stage:** a request can be both CPU-bound and I/O-bound; measure each stage.
2. **CPU-bound:** prioritize algorithmic efficiency and parallelism matched to effective CPUs.
3. **I/O-bound:** use non-worker-blocking waits if runtime/APIs support them; bound in-flight operations.
4. **Isolate blocking work:** never let long blocking calls occupy event loops or pools meant for short tasks.
5. **Bound queues:** enforce capacity, backpressure, timeouts, and cancellation.
6. **Protect dependencies:** concurrency, connection pools, and retries must respect database/API limits.
7. **Avoid oversubscription:** account for workers, internal threads, container quotas, and nested pools.
8. **Monitor tail latency:** p95/p99 and queue depth surface saturation earlier than average throughput.
9. **Tune via benchmarks:** change one factor at a time, run the same workload, and note saturation points.
10. **Evaluate system-wide:** raising one pool's throughput should not make downstream services unresponsive.

## 17. Self-Check Exercises

**Question 1.** What characterizes a CPU-bound job?

**Suggested Answer:** It requires extensive CPU instruction execution; once data is available, progress mainly depends on compute capacity and granted CPU time.

**Question 2.** Why can I/O-bound workloads benefit from higher concurrency?

**Suggested Answer:** Many operations can wait on I/O simultaneously; the runtime lets other work advance while one operation waits, rather than keeping workers blocked doing no useful work.

**Question 3.** Is concurrency synonymous with parallelism?

**Suggested Answer:** No. Concurrency means multiple tasks make progress over an overlapping time period; parallelism means executing simultaneously on multiple processing units.

**Question 4.** Why can adding too many CPU-bound threads slow a system down?

**Suggested Answer:** Workers contend for CPUs, context switches, cache contention, and memory bandwidth; overhead can outweigh parallel gains.

**Question 5.** Does async I/O mean the runtime uses no threads?

**Suggested Answer:** No. The runtime may use OS async APIs, event loops, or internal thread pools to handle blocking operations.

**Question 6.** What might cause low CPU utilization paired with slow requests?

**Suggested Answer:** Waiting on database/network, exhausted connection pools, long queues, lock contention, or slow dependencies. Measure specific wait times and queues.

**Question 7.** Why must concurrency limits be enforced for external services?

**Suggested Answer:** Too many pending requests grow queues, memory, connections, and load on downstream dependencies, causing timeouts and retry storms that amplify overload.

**Question 8.** What can happen if an event loop is blocked by a long CPU calculation?

**Suggested Answer:** Other callbacks and I/O completions are delayed; timers, timeouts, and latency all rise. Heavy computation should move to an appropriate worker pool.

**Question 9.** When should CPU pools and I/O pools be separated?

**Suggested Answer:** When blocking I/O or long CPU jobs starve other task types of workers, and measurements show splitting pools improves latency/throughput without excessive resource fragmentation.

## 18. Key Takeaways

**CPU-bound** work is primarily limited by compute capacity; **I/O-bound** work spends substantial time waiting on external resources or events. CPU-bound work typically needs parallelism aligned with effective CPUs; I/O-bound work typically needs concurrency to overlap wait times while bounding active resources.

Concurrency is not parallelism, async does not mean zero threads, and low CPU utilization alone does not prove a shortage of workers. Pinpoint where work is waiting, monitor queues, throughput, and tail latency, and tune worker pools, event loops, concurrency limits, and backpressure to match the actual workload.
