# Distinguishing CPU Execution Time from Waiting Time

## 1. How long did an operation take vs. how long did the CPU actually work?

When a request takes 2 seconds to complete, that does not mean the CPU computed continuously for 2 seconds. The program may use the CPU for only a few milliseconds and spend most of its time waiting on network, disk, database, locks, queues, timers, or the scheduler. Conversely, a computation may spend nearly the entire elapsed duration executing on the CPU.

Two concepts must be distinguished:

- **Wall-clock time:** the elapsed time from a start milestone to an end milestone measured by an observer.
- **CPU time:** the total time the CPU actually spends executing instructions on behalf of a process or thread within the measurement scope.

Wall-clock time answers "how long did it take?". CPU time answers "how long did the CPU execute?". These two quantities answer different performance questions. Looking only at request completion time will not tell you whether the bottleneck is computation or waiting.

This lesson belongs to the **Performance** chapter of the **RUNTIME_FUNDAMENTALS** module, exploring program and software runtimes in general, independent of a specific programming language. The concepts apply to processes, threads, workers, event loops, tasks, services, and any program that may wait on external resources or systems.

| Term | Meaning |
|---|---|
| **Wall-clock time** | Elapsed real time between two milestones |
| **CPU time** | Time the CPU spends executing on behalf of an execution context |
| **User CPU time** | CPU time spent executing code in user mode |
| **System CPU time** | CPU time spent executing kernel code on behalf of a process |
| **Elapsed time** | Time elapsed, usually measured with a monotonic clock |
| **Waiting time** | Time an execution context spends waiting for a condition or resource |
| **Runnable delay** | Time spent ready to run while waiting for the scheduler to allocate CPU |
| **I/O wait** | Time spent waiting on an I/O operation or event |
| **CPU-bound** | Work primarily constrained by CPU capacity |
| **I/O-bound** | Work primarily constrained by I/O or external dependencies |
| **Contention** | Multiple execution contexts competing for the same resource |

## 2. Wall-clock time

Wall-clock time is the duration an operation occupies on the real-world timeline:

\[
T_{\text{wall}} = t_{\text{end}} - t_{\text{start}}
\]

For example, if a request starts at 10:00:00.000 and ends at 10:00:01.250, the elapsed wall time is 1.25 seconds.

That time keeps elapsing while the thread is:

- Executing on the CPU.
- Runnable but waiting for the scheduler.
- Waiting for file or network I/O.
- Waiting for a lock, semaphore, or condition.
- Waiting for a connection pool or queue.
- Sleeping or waiting for a timer.
- Waiting for another service to respond.

### 2.1. Wall time reflects end-to-end experience

Users usually care about how long a request takes to return a result, so wall-clock latency is crucial. A service with low CPU time but high wall time can still deliver a slow experience.

### 2.2. Wall time does not reveal what the CPU did

One request taking 5 seconds may consist of 20 ms of CPU and nearly 5 seconds waiting on a database. Another request also taking 5 seconds may spend 4.8 seconds of CPU computing. Same wall time, different optimization paths.

### 2.3. Measure elapsed time with an appropriate clock

Duration should be measured using a monotonic clock or a timer API intended for elapsed time. Calendar wall clocks can be adjusted by time synchronization, administrators, or timezone changes. If the clock jumps during measurement, subtracting calendar timestamps can yield incorrect results.

## 3. CPU time

CPU time accumulates the time the CPU actually spends running code on behalf of a process/thread. While a thread is blocked or not scheduled onto a CPU, that thread's CPU time typically does not increase.

### 3.1. User CPU time

User CPU time is the time the CPU spends executing code in user mode, for example:

- Arithmetic computation.
- Parsing or serializing data.
- Encryption/decryption.
- Image processing or data compression.
- Running application loops.
- Executing runtime/JIT code in user space.

### 3.2. System CPU time

System CPU time is the time the CPU spends executing kernel code on behalf of the process, for example:

- Handling system calls.
- Copying data across certain I/O paths.
- Managing sockets, file descriptors, or memory mappings.
- Processing parts of network/filesystem operations.
- State transitions or kernel object operations.

A program can exhibit significant system CPU time when performing many small I/O operations, heavy syscalls, or network processing. Looking only at user CPU time can miss part of the cost.

### 3.3. Total CPU time

In common measurement conventions:

\[
T_{\text{CPU}} = T_{\text{user}} + T_{\text{system}}
\]

Exact definitions depend on the OS and tool. Some metrics also include child process, thread, or execution context CPU time according to specific rules; read the counter semantics carefully.

### 3.4. CPU time is not CPU cycle count

CPU time measures execution time attributed to a process/thread, not directly the number of instructions, cycles, IPC, or microarchitectural efficiency. Two pieces of code with the same CPU time may perform different amounts of work due to CPU frequency, cache misses, vectorization, and instruction mix.

## 4. Simple example: same wall time, different CPU time

Suppose two requests both take 1 second:

| Request | Wall time | CPU time | Majority of time |
|---|---:|---:|---|
| A | 1,000 ms | 950 ms | CPU execution |
| B | 1,000 ms | 25 ms | Waiting |

Request A uses the CPU almost continuously. Request B uses the CPU briefly and waits on I/O or dependencies. Optimizing the algorithm may help A; for B, look for wait conditions and reduce dependency time.

### 4.1. CPU-bound example

~~~text
start timer
start CPU timer

result = compute_large_dataset()

stop CPU timer
stop wall timer
~~~

If wall time and CPU time are close on a single thread, the operation may be CPU-bound. However, check scheduler delay and auxiliary threads before concluding.

### 4.2. I/O-bound example

~~~text
start timer
start CPU timer

response = wait_for_remote_service()

stop CPU timer
stop wall timer
~~~

If wall time is long while CPU time is low, waiting on the remote service may dominate. Optimizing the caller's CPU usage will not make the remote server respond faster.

## 5. Decomposing the time of an execution context

For a single thread and non-overlapping intervals, elapsed time can be viewed as the sum of several parts:

~~~text
Elapsed wall time
    |
    +-- CPU execution
    |      +-- user mode
    |      +-- kernel mode
    |
    +-- Runnable, waiting for scheduler
    |
    +-- Blocked on lock / condition / semaphore
    |
    +-- Waiting for I/O / dependency
    |
    +-- Sleeping / timer wait
    |
    +-- Other queueing or orchestration delay
~~~

This is a classification model for investigation, not a subtraction formula to apply mechanically to every process. Some tools merge states; some wait intervals are measured at another layer; a multithreaded process can have multiple concurrent intervals.

### 5.1. Not all of the difference is I/O wait

If wall time exceeds CPU time, the difference may include lock wait, scheduler delay, sleep, queueing, network, I/O, and dependency wait time. You cannot label the entire difference "disk wait" without evidence.

### 5.2. Define boundaries before summing

To decompose latency, components must share the same boundary and avoid double counting. For example, gateway queue wait and worker pool queue wait are two different intervals; a dependency span may sit inside a request span. Adding metrics with mismatched semantics produces a sum larger or smaller than reality.

## 6. How Running, Runnable, and Waiting affect CPU time

| Conceptual state | CPU time | Wall time |
|---|---|---|
| **Running** | Increases while CPU executes the thread | Increases |
| **Runnable/Ready** | Usually does not increase while waiting for CPU | Increases |
| **Blocked/Waiting** | Usually does not increase while waiting | Increases |
| **Sleeping/Timed waiting** | Usually does not increase while sleeping | Increases |
| **Terminated** | Stops increasing | Process timeline continues |

Specific state names depend on the OS/runtime. `Running` may be the state at a CPU sampling point; `Runnable` may be represented as ready or run queue; an async runtime may have its own task states.

### 6.1. Runnable delay is a form of waiting

A thread may not be blocked on a lock or I/O yet still not run because the scheduler has not granted it CPU time. Causes include CPU contention, CPU quota, priority, host overcommit, or too many runnable threads.

### 6.2. Waiting typically consumes no CPU

A thread waiting on a condition or socket completion usually does not execute instructions continuously. If code uses polling or spin-waiting, it may consume CPU even though it is logically waiting for a condition.

### 6.3. Spin-wait is a special case

Spin-waiting repeatedly checks a condition in a loop. Wall time and CPU time can be close even while useful work makes no progress. Therefore, high CPU time does not guarantee the CPU is producing useful work.

## 7. What types of waiting time exist?

"Waiting time" is an umbrella term for many distinct causes of waiting:

| Wait type | Example | Evidence to check |
|---|---|---|
| **Queue wait** | Request waiting for a worker or connection | Queue depth, oldest age, waiter count |
| **Lock wait** | Waiting for a mutex/monitor | Stack, lock owner, contention duration |
| **Condition/event wait** | Waiting for a signal or completion | Wait reason, producer, event lifecycle |
| **I/O wait** | Waiting for file, socket, or device | I/O latency, completion, OS tracing |
| **Network wait** | Waiting for a remote service | Trace spans, connect/read latency |
| **Pool wait** | Waiting for connection/thread/resource | Active/idle pool, acquire latency |
| **Timer/sleep** | Waiting for a deadline or backoff | Timer schedule, timeout policy |
| **Scheduler delay** | Runnable but not yet allocated CPU | Run queue, CPU quota, scheduling metrics |
| **Rate-limit wait** | Waiting for quota or tokens | Limiter state, throttle counters |

Wait types can be sequential or nested. A request might wait on a connection pool and then wait on a database query; these two intervals need to be distinguished.

## 8. CPU-bound vs. I/O-bound

### 8.1. CPU-bound workloads

A CPU-bound workload is primarily limited by CPU execution speed. Examples:

- Data compression/decompression.
- Hashing or cryptographic computation.
- Image rendering or transformation.
- Parsing large datasets.
- Simulation and numerical computation.
- In-memory batch processing.

Common signs:

- CPU time accounts for a large fraction of the execution context's wall time.
- High CPU utilization on the cores used.
- Sampled profile concentrates in a few functions.
- Increasing CPU capacity increases throughput until the next bottleneck.

### 8.2. I/O-bound workloads

An I/O-bound workload typically spends most of its wall time waiting for data or services:

- Reading files from slow storage.
- Waiting for database queries.
- Waiting for HTTP/RPC responses.
- Reading messages from a broker.
- Waiting on devices or network.

Signs:

- High wall time with low CPU time.
- Stacks frequently appear in wait primitives or client I/O.
- Dependency latency or queue wait increases.
- CPU utilization may remain low despite high request latency.

### 8.3. Mixed workloads

Many workloads combine CPU processing and I/O waiting. For example, a server receives a request, parses JSON, queries a database, computes a result, and serializes the response. Decompose each phase rather than labeling the entire service CPU-bound or I/O-bound.

## 9. Lock contention and synchronization wait time

Threads can lose substantial wall time waiting on locks while using very little CPU. An overly long critical section or a lock shared across many workers can reduce throughput.

### 9.1. Signs of lock contention

- Low CPU time on waiters alongside high wall time.
- Many threads with stacks at the same lock/monitor.
- Lock owner holds the critical section for a long time.
- Wait duration or contention counters increase.
- Throughput fails to scale even as worker count increases.

### 9.2. Find the owner before replacing the lock

A waiter's stack shows where it is waiting. Find the thread holding the lock and check whether the owner is:

- Running long computations inside the critical section.
- Performing I/O while still holding the lock.
- Waiting on another lock.
- Delayed by the scheduler.
- Waiting on a callback or condition that cannot occur.

### 9.3. Lock waiting vs. spinlocks differ

A mutex can place a thread into a blocked state. A spinlock can cause a thread to consume CPU while repeatedly trying to acquire the lock. Thus, lock contention does not always appear as low CPU time.

## 10. Network and dependency wait

A client sending a request to a remote service typically consumes CPU preparing the request, then waits for the network and server processing.

Wall time may include:

1. DNS lookup.
2. Connection acquisition or connect.
3. TLS handshake.
4. Request serialization and send.
5. Network transit.
6. Server-side queueing and processing.
7. Response transit and read.
8. Deserialization.

Not every API performs all steps on every request; connection reuse can skip some steps. Distributed tracing helps identify time spent in the caller, network, or dependency.

### 10.1. Low CPU does not mean the dependency is healthy

A caller may use very little CPU because most requests are waiting downstream. Monitor downstream latency, errors, saturation, and connection pools.

### 10.2. Timeout is a wall-time policy

A timeout typically limits how long an operation waits. A timeout does not automatically prove that CPU work stopped, the server cancelled the work, or resources were released. Cancellation and cleanup depend on API semantics.

## 11. Process CPU time and thread CPU time

The OS can provide CPU accounting at several levels:

- **Process CPU time:** total CPU time attributed to the process.
- **Thread CPU time:** CPU time of a specific thread.
- **Child process CPU time:** CPU time of child processes, if the API/counter includes it.
- **System-wide CPU time:** CPU time across the whole system broken down by mode.

### 11.1. Process CPU time is the sum across threads

In a multithreaded process, multiple threads can run simultaneously on different cores. Total process CPU time is the sum of CPU time attributed to threads in the measurement scope, so it can exceed wall-clock elapsed time.

For example, four threads running CPU work concurrently for two seconds can accumulate nearly eight CPU-seconds within two seconds of wall time, if all four actually run continuously on four cores.

### 11.2. Thread CPU time helps find hot workers

High process CPU time does not tell you which thread is consuming CPU. Per-thread CPU time or sampled profiles help pinpoint the worker, event loop, or background thread generating load.

### 11.3. Process CPU time does not automatically attribute to individual requests

A process serves multiple concurrent requests. Process CPU time aggregates all threads and background work; it cannot be divided evenly per request without proper instrumentation or tracing.

## 12. CPU utilization and interpretation

CPU utilization expresses the fraction of CPU capacity used over a measurement interval. Display conventions vary across OSes and tools.

A general calculation for a process:

\[
\text{CPU cores used} \approx
\frac{\Delta T_{\text{process CPU}}}{\Delta T_{\text{wall}}}
\]

If a process uses 2 CPU-seconds in 1 second of wall time, it consumes on average the equivalent of roughly two logical CPUs during that interval.

### 12.1. CPU percentage can exceed 100%

Some tools normalize 100% to one logical CPU; a process running across multiple cores can show 200%, 400%, or more. Other tools normalize to the total CPU capacity of the machine and cap at 100%. Know the convention before comparing.

### 12.2. Container CPU quota

A process in a container can be constrained by a CPU quota lower than the host core count. It can be runnable yet get throttled once it exhausts its quota for the period. Remaining idle host CPU does not mean the container is permitted to use more CPU.

### 12.3. Low CPU utilization can still mean saturation in another resource

A service may be constrained by database connections, locks, disk, network, or rate limits. Low CPU only tells you the CPU is not heavily used; it does not mean the overall system has remaining capacity.

## 13. Async execution: tasks wait while threads keep running

In an asynchronous runtime, a task can pause at an I/O await/future and yield the OS thread to another task. Therefore, the time a task waits is not necessarily the time an OS thread is blocked.

~~~mermaid
flowchart TD
    A["OS worker thread"] --> B["Scheduler"]
    B --> C["Task A executes"]
    C --> D["Task A awaits I/O"]
    D --> E["Task A suspended"]
    B --> F["Task B executes on same thread"]
    G["I/O completion"] --> H["Task A becomes runnable"]
    H --> B
~~~

### 13.1. Task wall time and thread CPU time differ

A task may live for 500 ms, consume only 4 ms of CPU, and spend the rest waiting on the network. During those 500 ms, the OS thread may execute hundreds of other tasks. Thread CPU time cannot be attributed wholesale to task A.

### 13.2. Blocking calls on an async worker

If a task calls a blocking API on an event-loop/worker thread, the OS thread is held while waiting. This differs from a non-blocking await, where the scheduler can run other tasks.

### 13.3. Measuring task-level CPU

To know the CPU time of a logical task when it can migrate across threads, you need instrumentation in the runtime/scheduler or a profiler capable of tracking execution context. Do not treat thread CPU time as task CPU time if the thread multiplexes many tasks.

## 14. Queue wait and processing time

Work may enter the system before a worker starts processing it. Then the job's wall time comprises queue wait and service time:

\[
T_{\text{job}} = T_{\text{queue}} + T_{\text{service}}
\]

Within service time, work may further involve CPU execution and waits on I/O, locks, or dependencies.

### 14.1. Queue wait is not CPU time

Requests sitting in a queue have not yet been picked up by a worker, so they do not accumulate worker CPU time. Still, the request's wall-clock age continues to grow.

### 14.2. Queues can exist at multiple layers

Gateways, worker pools, connection pools, databases, and remote services can all queue. Measuring only one queue will not explain total latency.

### 14.3. Distinguish queue wait from scheduler delay

Queue wait means work has not been dequeued by a worker. Scheduler delay means a thread is runnable but has not been scheduled onto a CPU. These two intervals occur at different layers and require separate metrics.

## 15. Measuring CPU time and wall time properly

### 15.1. Use two appropriate timers

To measure an operation:

1. Record a monotonic timestamp at the start.
2. Read the appropriate process/thread CPU-time counter if needed.
3. Run the operation.
4. Record a monotonic timestamp at the end.
5. Read the CPU-time counter again.
6. Compute elapsed wall time and CPU time delta.

~~~text
wall_start = monotonic_now()
cpu_start  = thread_or_process_cpu_time()

perform_operation()

cpu_end  = thread_or_process_cpu_time()
wall_end = monotonic_now()

wall_elapsed = wall_end - wall_start
cpu_elapsed  = cpu_end - cpu_start
~~~

Actual API names depend on the OS/runtime. If an operation can migrate across threads, a thread CPU counter is insufficient; a process CPU counter or task-aware instrumentation may be required.

### 15.2. Measure the right scope

Do not start the wall timer after a request has already waited in a queue if the goal is end-to-end latency. Do not use process CPU delta to represent a single request if the process handles other requests concurrently.

### 15.3. Repeat measurements

A single measurement is easily skewed by caches, the scheduler, JIT warm-up, GC, network jitter, or background load. Collect sufficient samples, classify workloads, and inspect distributions rather than a single reading.

### 15.4. Instrumentation overhead

Timers, profilers, traces, and stack captures have a cost. Overly dense measurement can alter the very workload being observed. Use sampling or controlled instrumentation when overhead is significant.

## 16. Profiling: finding CPU work and waiting

### 16.1. CPU sampling profiler

A CPU profiler samples threads currently running on the CPU. Functions appearing frequently in samples likely consume significant CPU time. This is useful for finding hot paths.

CPU sampling typically does not capture I/O or lock wait time well because blocked threads may not receive CPU samples.

### 16.2. Wall-clock profiler

Wall-clock sampling can capture thread stacks regardless of whether the thread is running or waiting, depending on the tool. It helps reveal call paths occupying real elapsed time, though it must be paired with state/wait reasons to separate CPU from waiting.

### 16.3. Off-CPU profiling

Off-CPU profiling focuses on intervals when an execution context is not running on the CPU, potentially recording stacks when blocking/waiting begins or ends. It helps pinpoint locks, I/O, and scheduler delay, though capability and accuracy depend on the OS/tool.

### 16.4. Flame graphs

A CPU flame graph usually represents the distribution of CPU samples by stack. A wide frame indicates many samples pass through that frame, not directly the wall-clock latency of a single request. Off-CPU/wall-clock flame graphs have different semantics; read the right profile type.

## 17. Finding causes when wall time is high but CPU time is low

This usually indicates the work spends significant time waiting, but you must pinpoint the exact wait condition:

1. Inspect stack traces or distributed traces.
2. Determine whether threads/tasks are blocked, waiting, or runnable.
3. Check queue wait, pool acquire, and dependency latency.
4. Identify the lock owner if there is synchronization wait.
5. Check DNS, connect, TLS, read/write, and remote responses.
6. Check timers, retries/backoff, and timeouts.
7. Take multiple snapshots to confirm sustained waiting.
8. Correlate throughput, queue age, and resource utilization.

Do not optimize CPU loops if evidence shows requests are waiting on a connection pool or remote service.

## 18. Finding causes when CPU time is high

If CPU time accounts for a large share of elapsed time or the process uses many cores:

- Collect a CPU profile.
- Identify hot functions and code paths.
- Inspect algorithms, complexity, and input data.
- Check allocation/GC pressure if they drive up CPU.
- Check for lock spinning, retry loops, and busy polling.
- Inspect system CPU time if syscall/kernel overhead is large.
- Evaluate vectorization, batching, cache locality, and parallelism.

High CPU time is not always useful computation. Spin loops, repeated retries, excessive copying, or syscall churn all consume CPU without producing proportional throughput.

## 19. Example: CPU-bound data processing

A job processing 100 MB of data reports:

| Metric | Illustrative value |
|---|---:|
| Wall time | 800 ms |
| Process CPU time | 760 ms |
| User CPU time | 730 ms |
| System CPU time | 30 ms |

CPU time is close to wall time, so the job may be CPU-bound. The next step is inspecting a CPU profile to locate parsing, transformation, compression, or allocation hotspots. Simply increasing timeouts will not reduce processing time.

## 20. Example: I/O-bound waiting on a remote service

An API calling a database reports:

| Metric | Illustrative value |
|---|---:|
| Wall time | 1,500 ms |
| Thread CPU time | 18 ms |
| Database span | 1,300 ms |
| Queue/pool wait | 120 ms |
| Other overhead | 62 ms |

CPU time is low while wall time is high. Investigation should focus on query plans, database load, connection pools, network, and queues. Optimizing caller CPU may save only a few milliseconds.

## 21. Example: lock contention across multiple workers

A request takes 600 ms wall time while thread CPU time is only 12 ms. Thread dumps show multiple workers waiting on the same mutex; the owner holds the lock while updating a large shared structure.

Investigation direction:

1. Identify the lock owner and hold duration.
2. Check whether I/O or callbacks run inside the critical section.
3. Measure contention duration and waiter count.
4. Shrink the critical section or shard the data if appropriate.
5. Verify correctness after changing synchronization.

Adding more workers can increase waiter count and worsen latency if the lock remains the bottleneck.

## 22. Example: scheduler delay due to CPU quota

A container has a low CPU quota. Threads are frequently runnable yet not granted CPU; request wall time is high while thread CPU time is low. The host still has plenty of idle CPU, but the container has exhausted its quota for the current period.

Investigation:

- Check container/cgroup CPU throttling metrics.
- Compare runnable delay and CPU time.
- Check quota/period and concurrency.
- Measure latency before/after adjusting budget or reducing CPU demand.

This is neither I/O wait nor lock contention. Threads are ready to run but constrained by scheduling/resource policy.

## 23. Parallelism and CPU time exceeding wall time

For a single thread running for one second, maximum CPU time is typically close to one second unless special accounting applies. With multiple threads running in parallel, total CPU time can exceed wall time.

For example, four threads computing in parallel for 3 seconds on four cores can accumulate about 12 CPU-seconds in 3 seconds of wall time.

~~~text
Wall timeline:
0s -------------------------------- 3s
Thread 1: [ CPU CPU CPU CPU CPU CPU ]
Thread 2: [ CPU CPU CPU CPU CPU CPU ]
Thread 3: [ CPU CPU CPU CPU CPU CPU ]
Thread 4: [ CPU CPU CPU CPU CPU CPU ]

Aggregate CPU time ~= 4 threads * 3 seconds = 12 CPU-seconds
Wall time = 3 seconds
~~~

### 23.1. You cannot subtract aggregate CPU time from wall time

If a process accumulates 12 CPU-seconds in 3 seconds of wall time, `3 - 12` is not waiting time. CPU time is summed across multiple threads and can overlap in time.

### 23.2. Parallelism does not guarantee linear speedup

Lock contention, memory bandwidth, cache coherence, scheduling, and sequential dependencies can limit speedup. CPU time can increase while wall time drops because multiple cores are working together.

### 23.3. Amdahl's Law

If part of the work is inherently sequential, adding cores only speeds up the parallelizable portion. Therefore, measure CPU time, wall time, and wait/synchronization portions to determine real-world limits.

## 24. Waiting can indirectly increase CPU cost

A waiting operation consumes no CPU while blocked, yet the system can incur surrounding CPU overhead:

- Retries and reconnects.
- Polling or busy waiting.
- Context switches.
- Frequent timer wake-ups.
- Re-serialization on retry.
- Repeated allocation and cleanup.
- Lock contention and cache-line bouncing.

Hence, reducing waiting can lower both wall time and CPU overhead. Conversely, replacing blocking waits with overly aggressive polling can cause CPU time to spike.

## 25. Common measurement mistakes

| Mistake | Why it is wrong | Better practice |
|---|---|---|
| Treating wall time as CPU time | Wall time includes all wait intervals | Measure elapsed and CPU counters separately |
| Calling all of the difference I/O wait | Includes lock, queue, scheduler, sleep, and dependency waits | Classify wait reasons |
| Using process CPU time for one request | Process runs multiple concurrent requests/threads | Use task-aware instrumentation or traces |
| Using thread CPU time for coroutines | Coroutines can switch OS threads | Track logical tasks through the scheduler |
| Subtracting aggregate CPU from wall time | Multi-thread CPU time overlaps | Analyze per thread and over time |
| Looking only at user CPU time | Misses kernel/system overhead | Check both user and system CPU time |
| Using calendar wall clock for duration | Clock may jump or be adjusted | Use a monotonic timer |
| Concluding low CPU means spare capacity | Another dependency or quota may be saturated | Check pools, queues, throttling, and downstream |
| Concluding high CPU means useful computation | Spin/retry/syscall churn also uses CPU | Pair CPU profiles with completed work |
| Relying on a single snapshot | Misses sustained or changing states | Sample over time |
| Comparing CPU % across tools without understanding scale | Some normalize per core, others per host | Check convention and quota |
| Excluding timed-out requests from analysis | Hides tail waiting | Record timeouts and cancellations as outcomes |

## 26. Performance analysis workflow using both times

1. Define the operation and measurement boundary.
2. Measure wall-clock duration with a monotonic clock.
3. Measure CPU time at the right scope: thread, process, or task.
4. Separate user CPU and system CPU if available.
5. Compare CPU time against wall time while accounting for parallelism.
6. If CPU dominates, use a CPU profiler to locate hot paths.
7. If wall time is high but CPU is low, inspect wait reasons, queues, locks, and dependencies.
8. If runnable delay is high, inspect the scheduler, CPU quota, and host contention.
9. Take multiple samples and correlate throughput, latency, errors, and resource metrics.
10. Change one evidenced bottleneck at a time and re-measure on the same workload.

### 26.1. Choosing optimization direction from evidence

| Evidence | Potentially appropriate optimization direction |
|---|---|
| High CPU time, clear hot function | Algorithms, batching, data layout, vectorization |
| High system CPU time | Reduce syscalls/copies, batch I/O, inspect kernel/network path |
| High I/O wait | Storage/network/dependency, async I/O, appropriate caching |
| High lock wait | Shrink critical section, sharding, synchronization design |
| High queue wait | Admission control, worker capacity, backpressure |
| High pool wait | Resource lifecycle, pool sizing, downstream capacity |
| High runnable delay/throttling | CPU quota, scheduler contention, concurrency budget |
| High retry/spin CPU | Retry policy, backoff, contention, and progress conditions |

Do not pick an optimization solely from a metric name. Verify the root cause and confirm the change improves outcomes without hurting correctness or overloading another dependency.

## 27. Common misconceptions

| Misconception | Accurate understanding |
|---|---|
| "A 1-second request means the CPU ran for 1 second." | The request may have spent most of its time waiting. |
| "Low CPU time means the code is already optimized." | Low CPU may stem from dependency or resource waits. |
| "Wall time minus CPU time always equals waiting time." | Only approximate in simple scopes; multithreading and overlapping intervals invalidate naive subtraction. |
| "Process CPU time cannot exceed elapsed time." | Multiple threads can accumulate CPU time in parallel. |
| "Waiting is always I/O." | It can be locks, queues, scheduler, timers, pools, or dependencies. |
| "Runnable means the CPU is running the thread." | Runnable means ready to run, not necessarily granted CPU by the scheduler. |
| "Low CPU utilization means the service is healthy." | Another resource may already be saturated. |
| "100% CPU utilization means the same thing in every tool." | Some tools normalize to one core, others to the whole machine. |
| "Async task waiting forces the OS thread to wait too." | The scheduler can run other tasks on that thread. |
| "Thread CPU time is task CPU time." | True only if the thread does not multiplex other work or proper attribution exists. |
| "A CPU profile explains all latency." | CPU profiles do not directly explain off-CPU waiting. |
| "Adding workers always increases throughput." | It can increase contention and downstream load. |
| "Timeout means the operation has stopped." | The operation may remain in-flight if cancellation has not completed. |

## 28. Mental model for CPU time vs. waiting time

~~~text
              OPERATION START
                    |
              WALL-CLOCK TIMER
                    |
           +--------+---------+
           |                  |
      CPU EXECUTION        NOT ON CPU
           |                  |
    USER / SYSTEM       RUNNABLE / WAITING
           |             LOCK / I/O / QUEUE
           |             TIMER / DEPENDENCY
           +--------+---------+
                    |
              OPERATION END
                    |
       COMPARE CPU TIME AND WALL TIME
                    |
       PROFILE CPU OR INVESTIGATE WAITS
                    |
             VERIFY IMPROVEMENT
~~~

Wall-clock time measures the actual elapsed duration of an operation; CPU time measures how long the CPU executed on behalf of the process/thread. In a simple execution context, the gap can suggest off-CPU time, but it must be categorized into queue, lock, I/O, scheduler, timer, or dependency wait. In multithreaded processes, aggregate CPU time can exceed wall time and cannot be naively subtracted to infer waiting.

When analyzing a runtime, verify **whether you are measuring wall time or CPU time, which thread/process/task the counter belongs to, whether user and system CPU are separated, whether the execution context is running/runnable/blocked or waiting, which queue/lock/I/O/dependency holds most of the latency, and whether threads run in parallel**. Combining CPU profiling, off-CPU evidence, tracing, and resource metrics helps choose the right optimization for program and software runtimes in general, independent of a specific programming language.
