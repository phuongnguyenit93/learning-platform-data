# CPU Utilization, CPU Time, and Wait Time

When a program responds slowly, looking at a single CPU percentage is usually not enough to know the cause. The CPU might be busy computing, a thread might be waiting to be scheduled onto the CPU by the scheduler, or a request might be waiting to read data, waiting on a lock, or sitting in a queue before being processed. A process can also consume significant CPU time in a short wall-clock interval if multiple threads run in parallel. To understand what the runtime is doing, it is necessary to distinguish **CPU utilization**, **CPU time**, and **wait time**, while clearly defining the measurement scope.

This lesson belongs to the **Runtime Observability** chapter of the **RUNTIME_FUNDAMENTALS — Understanding language-agnostic runtime behavior** module. In this module, runtime refers to the runtime of programs and software in general, not belonging to a single programming language. This lesson explains how systems measure CPU and time, how to classify different types of waiting, how to read metrics at the process/thread/container/host scope, and how to combine metrics, tracing, and profiling to identify bottlenecks.

After this lesson, you will be able to:

- Distinguish between CPU utilization, CPU time, and wall-clock time.
- Understand user CPU time and system CPU time.
- Calculate CPU utilization from cumulative counters over a measurement interval.
- Explain why the CPU time of a multithreaded process can be greater than wall-clock time.
- Distinguish between runnable wait, I/O wait, lock wait, queue wait, sleep, and CPU throttling.
- Avoid confusing host iowait with the time a single process spends waiting for I/O.
- Read CPU metrics at the thread, process, container, host, and service scopes.
- Combine CPU profiles, off-CPU profiles, runtime metrics, and distributed tracing.
- Identify CPU saturation, scheduler contention, dependency latency, and quota limits.
- Design measurements with clear intervals, units, and scopes.

## 1. Three Different Questions

| Metric | Question Answered | Example |
|---|---|---|
| **CPU utilization** | During the measurement interval, to what extent is CPU capacity being used? | One core is 80% busy over 10 seconds |
| **CPU time** | How long did the CPU actually execute the process/thread? | The process accumulated 3.2 seconds of CPU time |
| **Wait time** | How long did an operation or thread wait, and why? | A request waited 120 ms for the database |

These three metrics are related but cannot replace one another. CPU utilization is a ratio over time and capacity; CPU time is the accumulated amount of CPU execution time; wait time describes time spent not executing CPU work or not yet started.

A request can have low CPU time yet high latency due to waiting on the network. A process can have high CPU utilization while requests are still slow due to contention. A service can have low CPU utilization yet high queue wait because the worker pool is limited or a dependency is hung.

## 2. What Is CPU Time?

**CPU time** is the amount of time a CPU actually spends executing work for a process or thread. This is the time accumulated while the thread is scheduled to run on a CPU.

At the process level, CPU time is typically the sum of CPU time across all threads belonging to the process over the measured lifetime interval. Therefore, if multiple threads run concurrently on multiple cores, total CPU time can increase faster than elapsed real time.

### 2.1. User Time and System Time

CPU time is commonly divided into:

- **User CPU time:** time the CPU spends executing code in user mode, i.e., application and library work in user space.
- **System CPU time (kernel time):** time the CPU spends executing kernel code on behalf of the process, such as handling system calls, filesystem operations, network stack processing, or memory management.

In general:

\[
\text{CPU time} = \text{User time} + \text{System time}
\]

This is a common classification at the process/thread level; counter names and reporting methods may vary by operating system.

### 2.2. Why Can System Time Be High?

Elevated system time can suggest the application is generating substantial kernel activity:

- Many small system calls.
- Frequent file or socket reads/writes.
- Copying data across the kernel boundary.
- Frequently creating/destroying threads or processes.
- Frequent page faults or memory management operations.
- Networking, filesystem, or synchronization overhead.

High system time does not by itself prove a bug. It indicates a need to examine system call types, the workload, and the corresponding profile.

### 2.3. CPU Time Is Usually a Cumulative Counter

Many systems expose CPU time as a monotonically increasing counter since process start. To calculate consumption over an interval, take the difference between two readings:

\[
\Delta CPU = CPU(t_2) - CPU(t_1)
\]

You should not read a single cumulative value and treat it as current CPU utilization. To know consumption over time, measure the delta and divide by the corresponding wall-clock interval.

## 3. What Is CPU Utilization?

**CPU utilization** describes the proportion of CPU capacity used over a measurement interval. The result depends on the scope and normalization method:

- Percentage of a single logical CPU/core.
- Total CPU percentage of a process relative to one core.
- Percentage of the entire machine's capacity.
- Percentage of CPU quota allocated to a container or workload.

Therefore, a number like 100% does not have a complete meaning without a scope and denominator.

### 3.1. Calculating from CPU Time and Wall-Clock Time

For a process, utilization in units of a single logical CPU can be estimated as:

\[
\text{CPU utilization (one-core basis)}
= \frac{\Delta CPU\ time}{\Delta wall\ time} \times 100\%
\]

If a process uses an average of one core continuously over the entire interval, the result is approximately 100%. If multiple threads run concurrently, the result can exceed 100%.

For example, over 10 seconds of wall-clock time, a process accumulates 15 seconds of CPU time:

\[
\frac{15}{10}\times100\%=150\%
\]

This corresponds to an average of 1.5 logical CPUs used during the interval, not a measurement error.

### 3.2. Normalizing by Available CPUs

If you want to express the ratio over total capacity, you can use:

\[
\text{Normalized utilization}
= \frac{\Delta CPU\ time}
{\Delta wall\ time \times N_{\text{available}}}\times100\%
\]

Here, the number of available CPUs must reflect the capacity actually allocated to the workload. For a container with a quota equivalent to 1.5 cores, you should not arbitrarily use the host's logical CPU count as the denominator.

### 3.3. Host CPU Utilization

At the host level, the operating system typically classifies CPU time into states such as user, system, idle, interrupt, and several other categories. Tools may define busy/idle and calculate iowait differently. When comparing dashboards or operating systems, you must read the metric definitions rather than assuming every CPU percentage uses the same formula.

## 4. Wall-Clock Time and CPU Time

**Wall-clock time** is the real elapsed time from the start to the completion of an operation. It includes CPU execution as well as other intervals such as waiting for I/O, waiting for locks, waiting on the scheduler, waiting in a queue, or sleeping.

For a sequential operation, you can think of it as:

\[
\text{Wall time} =
\text{CPU execution} + \text{non-CPU waiting intervals}
\]

This is an intuitive model, not a counter-addition formula to be applied verbatim to multithreaded processes or overlapping operations.

### 4.1. Example of a Request

A request takes 200 ms:

| Component | Illustrative Time |
|---|---:|
| CPU processing | 25 ms |
| Waiting for database | 110 ms |
| Waiting for lock | 20 ms |
| Waiting in queue/scheduler | 15 ms |
| Other steps | 30 ms |
| **Total wall time** | **200 ms** |

CPU time accounts for only a small fraction. Optimizing CPU algorithms might reduce the 25 ms, but it does not directly eliminate the 110 ms spent waiting on the database.

### 4.2. Multithreaded Processes Complicate Subtraction

Process-level CPU time sums the time across multiple threads. One request may be waiting while another thread in the process is still running. Multiple requests can also be processed concurrently. Therefore, you cannot take the wall time of the entire process, subtract accumulated CPU time, and call the result "request wait time."

To analyze a single request, you need traces/spans or instrumentation attached to that request. To analyze a process, you need counters and profilers at the appropriate process/thread level.

## 5. Types of Wait Time

"Wait time" is a general term. To diagnose an issue, you need to classify what a thread or operation is waiting for.

| Wait Type | Typical State | Cause |
|---|---|---|
| Runnable/scheduler wait | Ready to run but not yet granted CPU | CPU saturation, long run queue, scheduling contention |
| Thread I/O wait | Blocked or pending | Disk, network, pipe, device, or file service |
| Lock/synchronization wait | Blocked | Mutex, semaphore, condition variable, futex |
| Application queue wait | Not yet picked up by a worker | Full worker pool, admission control, backlog |
| Sleep/timer wait | Sleeping | Delay, polling interval, retry backoff, timer |
| CPU throttling | Restricted by quota/policy | Cgroup/container CPU quota |
| VM steal | vCPU not scheduled by hypervisor | Host virtualization contention |

Some tools combine or name states differently. You should check the specific metric source and semantics.

## 6. Runnable Wait and the Run Queue

A thread in the **runnable/ready** state is able to execute but is waiting for the scheduler to assign a logical CPU. This is a form of waiting directly tied to CPU contention.

### 6.1. Signs of a CPU Scheduling Bottleneck

- Host or container CPU utilization is near capacity.
- Run queue or runnable thread count increases.
- Runnable threads wait a long time before getting scheduled.
- Context switches and scheduling activity increase.
- Latency rises at the same time as CPU saturation.

High CPU utilization alone is not sufficient proof that the run queue is the root cause. You must correlate runnable delay with the workload.

### 6.2. Can Runnable Wait Occur When CPU Utilization Is Low?

It can occur in cases of asynchronous observation, CPU affinity restricting certain threads to a small subset of CPUs, or one CPU/group of CPUs being saturated while the rest remain idle. Host-wide totals can hide per-core hotspots or CPU affinity constraints.

### 6.3. Context Switches

A context switch occurs when the CPU switches from one thread/process to another. A high context switch rate can be a normal consequence of concurrency; however, if it rises sharply alongside runnable wait, lock contention, or declining throughput, it may be a sign worth investigating.

Not every context switch is bad. The goal is to determine whether scheduling overhead is significant within the workload.

## 7. I/O Wait and Time Spent Waiting for I/O

A thread may wait for file, network, database, or device operations to complete. While blocked, the thread consumes no CPU until a wake-up or completion event occurs.

### 7.1. I/O Wait of an Operation

A request may wait for:

- DNS lookup.
- TCP/TLS connection establishment.
- Response from a remote service.
- Disk read/write.
- Database query.
- Message broker acknowledgement.

Measuring wall-clock spans around an operation helps identify which dependency is causing the wait.

### 7.2. Host iowait Is Not Process I/O Wait

On some systems, the CPU `iowait` metric describes CPU idle time while the system has outstanding I/O waiting to complete according to kernel accounting. It is not a direct counter indicating how long a specific process waited for I/O. A process can wait on the network without host `iowait` increasing; host `iowait` can also reflect I/O activity from other processes.

To measure an application's I/O wait, inspect thread states, block I/O metrics, syscall tracing, or distributed traces of the corresponding operations.

### 7.3. Asynchronous I/O

With asynchronous I/O, a thread may not block while waiting for completion. The operation still incurs wall-clock latency, yet the thread can execute other work. Consequently, an operation's wait time and a thread's blocked time are not always equal.

## 8. Lock Wait and Synchronization

A thread may have to wait for a synchronization resource currently held by another thread.

Examples:

- A mutex protecting a shared structure.
- A semaphore limiting the number of workers.
- A condition variable waiting on a state change.
- A barrier waiting for workers to reach a point together.
- A runtime monitor or internal lock.

### 8.1. Signs of Lock Contention

- Multiple threads have stacks stopped at the same lock primitive.
- CPU utilization is not high, yet latency increases.
- Critical sections have long lock hold durations.
- Throughput does not increase despite increasing thread count.
- Wait duration grows with concurrency.

### 8.2. Lock Wait Is Not Necessarily a CPU Bottleneck

Threads sleeping while waiting for a lock typically do not consume significant CPU. If you only look at a CPU profile, the code holding the lock might stand out, but the threads waiting on the lock will not appear in on-CPU samples. Off-CPU profiling or lock profiling helps locate both the waiting side and the holding side.

## 9. Application Queue Wait

A request might not yet be assigned to a worker and thus has not started executing. This is queue wait at the application layer, distinct from the OS run queue.

Example:

1. A request arrives at the server.
2. The admission controller accepts the request.
3. The request sits in the worker pool queue.
4. A worker picks up the request and begins running.
5. The request calls dependencies and completes.

If processing time is only measured from step 4, dashboards might report fast handlers while users still experience high latency due to step 3.

You should separate timestamps for:

- Request arrival.
- Enqueue.
- Dequeue/worker start.
- Operation start/end.
- Response completion.

## 10. CPU Throttling and Quotas

In containers or resource groups, CPU can be constrained by a quota or bandwidth limit. When a workload exhausts its quota within a period, threads may be throttled until the next period even if the host still has idle CPU.

### 10.1. Signs of Throttling

- Container CPU usage hits the quota limit.
- Throttled periods or throttled time increase.
- Latency increases under load even though the host is not fully saturated.
- Increasing replica count or changing CPU limits alters behavior.

### 10.2. Quota Differs from Host CPU Utilization

A container capped at the equivalent of one core can be throttled when it exhausts its quota, while a multi-core host still has spare CPU capacity. Thus, low host CPU does not prove a container is unconstrained.

### 10.3. Measuring at the Right Scope

When analyzing containers, inspect:

- Container CPU usage.
- CPU quota/limit and period.
- Throttled periods/time.
- CPU request/weight or scheduling share if the platform uses them.
- Node CPU saturation and competing workloads.

Counter names depend on the resource management system and kernel/runtime version.

## 11. VM Steal and Virtualized Environments

In virtual machines, the guest OS may have runnable threads while the hypervisor has not yet scheduled physical CPU to run the vCPU. This time is typically represented by the `steal time` metric if the platform exposes it.

High steal time can indicate:

- The physical host is overloaded.
- Multiple VMs are competing for the same CPUs.
- Scheduling or quota enforcement at the hypervisor layer.

The application may observe increased latency without a corresponding increase in guest CPU time. You must distinguish issues inside the guest from contention on the virtualization host.

## 12. Measuring CPU and Wait at Different Scopes

A metric is only meaningful when you know which object it belongs to.

| Scope | Useful Metrics | Question |
|---|---|---|
| Thread | CPU time, state, runnable delay, blocked time | Is the thread running or waiting? |
| Process | User/system CPU time, CPU utilization, thread count | How much CPU is the process consuming? |
| Container/cgroup | CPU usage, quota, throttling, pressure | Is the workload constrained by container policy? |
| Host/node | Per-core utilization, run queue, idle, iowait, steal | Is the machine saturated or experiencing CPU contention? |
| Service | Request rate, latency, queue time, CPU per request | How many resources does an operation consume? |
| Cluster | Capacity, saturation, workload distribution | Is load concentrated on a subset of nodes? |

### 12.1. Process Averages Can Hide Thread Hotspots

A process may have 16 threads, yet only one thread runs CPU-bound on a single core. Total CPU may look low relative to machine capacity, while requests depending on that thread remain slow.

### 12.2. Service Averages Can Hide Instance Hotspots

A single instance may receive the majority of traffic or run on a busy node. Service-wide averages conceal these differences. Break down by instance, node, zone, or worker when needed.

## 13. Combining Metrics, Profiling, and Tracing

No single tool explains every type of time.

| Method | Data | Used For |
|---|---|---|
| CPU counters | Cumulative CPU time, user/system time | Computing CPU usage over an interval |
| OS scheduler metrics | Runnable delay, run queue, context switches, thread state | Finding CPU scheduling wait |
| CPU sampling profile | Stacks while running on CPU | Finding code consuming CPU |
| Off-CPU/lock profile | Stacks or events while thread is not running/waiting | Finding lock and blocked waits |
| Runtime metrics | Worker queue, GC, task scheduler, thread pool | Finding waits inside the runtime |
| Distributed tracing | Span duration and dependency breakdown | Finding waits on a request's critical path |
| I/O metrics/tracing | Disk/network/database latency | Finding slow dependencies or devices |

### 13.1. On-CPU and Off-CPU Profiles

An on-CPU profile samples while a thread is executing on the CPU. It helps locate where CPU is consumed. An off-CPU profile or wait tracing observes intervals when a thread is not running and the associated causes, depending on the tool.

If a request is slow yet an on-CPU profile shows no region taking a large share, check off-CPU time, dependency spans, queues, and scheduler waits.

### 13.2. Tracing Must Separate Queue and Execution

A single overall span from arrival to completion only shows total latency. To find the cause, create spans or events for queue wait, handler execution, database calls, remote calls, and serialization.

### 13.3. Correlate Within the Same Time Window

When comparing CPU dashboards and request traces, you must use the same time window and the exact service/instance. Comparing a CPU spike at 10:00 with a request trace at 10:15 can lead to false conclusions.

## 14. Formulas and Calculation Examples

Suppose over a 20-second interval:

- A process accumulates an additional 30 seconds of CPU time.
- The container is allocated a quota equivalent to 2 cores.
- An individual request has 500 ms wall time and 40 ms CPU time.

### 14.1. Process Utilization on a One-Core Basis

\[
\frac{30}{20}\times100\%=150\%
\]

The process used an average of 1.5 cores during the measurement interval.

### 14.2. Ratio Against a Two-Core Quota

\[
\frac{30}{20\times2}\times100\%=75\%
\]

The process used an average of 75% of the capacity equivalent to two cores during the measurement interval, assuming the two-core quota is the effective capacity and no quota change occurred during the interval.

### 14.3. Request Utilization Differs from Process Utilization

The request has 40 ms CPU time and 500 ms wall time:

\[
\frac{40}{500}\times100\%=8\%
\]

This is the ratio of CPU time to wall time for the request under the defined measurement method. The remainder cannot be automatically attributed entirely to I/O wait; a trace breakdown is needed to know how much was queue, dependency, lock, scheduler, or other steps.

## 15. Interpreting Metric Patterns

| Observation | Possible Cause | What to Check |
|---|---|---|
| High CPU, slow throughput growth | CPU-bound or contention | On-CPU profile, lock profile, instructions/cycles |
| High CPU, long run queue | Scheduler saturation | Per-core usage, runnable delay, affinity |
| Low CPU, high wall latency | I/O, queue, lock, sleep, or dependency | Trace, off-CPU profile, queue metrics |
| Low host CPU, throttled container | Tight container quota | Quota and throttled time |
| Low process CPU, relatively high system time | Significant system calls or kernel work | Syscall/I/O profile |
| One core high, host total low | Hot thread or CPU affinity | Per-core and per-thread profiles |
| High p99, stable average | Tail wait, contention, or dependency outliers | Histograms, tail traces, queue/lock waits |
| Queue depth rising, low handler CPU | Worker capacity or downstream blocking | Queue age, active workers, dependency waits |
| CPU time rising, request count flat | Background work, retries, polling, or loops | Task counters, call counts, scheduler traces |

These observations are investigative hypotheses, not automatic conclusions.

## 16. CPU per Request and Processing Efficiency

High CPU utilization can be a sign that the system is doing a lot of useful work. To compare efficiency across versions, a useful metric is CPU time per completed operation.

\[
\text{CPU per operation}
= \frac{\Delta \text{CPU time}}{\text{Number of completed operations}}
\]

This metric helps detect:

- Each request requiring more CPU after a change.
- Increasing retries or background work.
- Throughput rising while CPU cost grows faster.
- An instance processing the same request volume at a different cost.

This metric must be computed over the same operation type and measurement interval. If the request mix changes, group by endpoint or workload class.

### 16.1. CPU Efficiency Does Not Replace Latency

A system can reduce CPU per request while increasing queueing and latency by overly restricting concurrency. You must monitor throughput, p50/p95/p99 latency, errors, and resource usage together.

## 17. Saturation and Queueing

When a resource approaches capacity, work may have to wait in a queue. Queue wait time often rises rapidly as utilization approaches saturation, especially when workload arrival varies or service times are unstable.

### 17.1. Do Not Look Only at CPU Percentage

70% CPU utilization may be stable under a steady workload, yet can also cause high tail latency if:

- A specific core is saturated.
- Workload arrives in bursts.
- Thread pools are small or affinity is restricted.
- CPU quota introduces throttling intervals.
- A critical section serializes part of the work.

### 17.2. Queue Depth and Queue Age

Queue depth indicates how many work items are waiting; queue age indicates how long the oldest item has been waiting. Queue age is often useful for understanding user experience because the same depth can yield different wait times depending on consumer throughput.

### 17.3. Backpressure

When consumers cannot keep up, the system should bound queues, slow down producers, or reject early according to policy. Unbounded queues can turn overload into memory exhaustion and prolonged latency.

## 18. Collecting Metrics Properly

### 18.1. Use Deltas for Cumulative Counters

CPU time, context switches, and some I/O counters increase monotonically. When computing rates or utilization, take the delta between two measurements and divide by elapsed time.

### 18.2. Choose an Appropriate Interval

- Too short an interval can be noisy and sensitive to scheduler ticks.
- Too long an interval hides bursts and spikes.
- Dashboards should offer multiple resolutions to view both trends and short events.

### 18.3. Use the Right Clock

Measuring duration/elapsed time should use a monotonic clock. Wall clocks are for timestamping events and correlating with other systems. If the wall clock is adjusted, durations calculated by subtracting wall-clock timestamps can be wrong.

### 18.4. Control Overhead

Tracing every event, sampling stacks too frequently, or instrumenting every lock acquisition can alter the workload. Use sampling, aggregation, and selective capture; clearly record when profiling is enabled.

### 18.5. Do Not Rely Only on Averages

Average CPU and average wait can hide slow instances or slow requests. Use histograms/percentiles, break down by instance, and retain enough metadata to inspect the tail.

## 19. Testing and Before/After Comparisons

To evaluate changes in CPU and wait time:

1. Choose a representative workload and request mix.
2. Record baseline CPU time, CPU utilization, throughput, and latency percentiles.
3. Capture traces or profiles to separate CPU work from waiting portions.
4. Keep quotas, worker counts, affinity, and environment stable.
5. Change one factor at a time when possible.
6. Run repetitions long enough to reduce noise.
7. Compare CPU per operation, queue wait, dependency wait, and p95/p99.
8. Check memory, error rate, and fairness to catch trade-offs.

### 19.1. Testing Different Scenarios

- CPU-bound workloads with heavy computational inputs.
- I/O-bound workloads with controlled dependency latency.
- High concurrency to induce scheduler/lock contention.
- Low container quota to observe throttling.
- Small worker pools to observe application queue wait.
- Slow or failing dependencies to test timeouts and backpressure.

Do not generate load exceeding production limits without a safe testing scope.

## 20. Composite Example: Slow Requests Despite Low CPU

An API sees p95 latency rise from 120 ms to 700 ms. Process CPU utilization is only around 25%, and average CPU time per request is nearly unchanged.

### 20.1. Trace Analysis

The trace shows:

| Component | Before | After |
|---|---:|---:|
| Application queue | 5 ms | 260 ms |
| CPU processing | 18 ms | 19 ms |
| Database call | 70 ms | 75 ms |
| Other steps | 27 ms | 346 ms |
| **Total** | **120 ms** | **700 ms** |

These numbers are only meant to illustrate the breakdown. They suggest the time increase occurred primarily in the queue and a group of other steps, not from increased CPU execution.

### 20.2. Further Investigation

- Check active workers and queue age.
- See if threads are blocking while waiting on a connection pool.
- Cross-check CPU throttling and scheduler delay.
- Check dependency latency and timeouts.
- Check whether one instance is receiving uneven traffic.

### 20.3. Evidence-Based Conclusion

If queue wait grew because the connection pool was exhausted, increasing CPU quota will not solve the root cause. If runnable delay increased due to CPU saturation on a single core, investigate scheduling or work distribution. Only after identifying the exact type of wait can you select the appropriate change.

## 21. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "100% CPU always means 100% of the whole machine." | It may mean 100% of one core; multithreaded processes can exceed 100% under that reporting convention. |
| "CPU time equals wall-clock time." | CPU time only counts execution time on the CPU; wall time includes waiting. |
| "Process CPU time cannot exceed elapsed time." | Combined CPU time across multiple threads can exceed wall-clock time. |
| "Low CPU utilization means the process is idle." | The process may be waiting on I/O, locks, queues, or constrained at another scope. |
| "High CPU utilization definitely means poorly computed code." | It can be caused by system work, retries, contention, or increased workload. |
| "Host iowait is the time a process spent waiting for disk." | Host iowait is a system-level CPU/kernel metric, not per-process I/O wait. |
| "A thread blocked waiting for I/O always increases CPU iowait." | Network waits and many blocked waits do not necessarily increase host iowait. |
| "Low CPU means there is no scheduler wait." | Hot cores, affinity, or quotas can create waits even when average host CPU is low. |
| "Adding threads always increases throughput." | It can increase contention, context switching, and queueing. |
| "Low container CPU on the host means no throttling." | Container quotas can be tight even when the host has spare capacity. |
| "A single overall span is enough to see where waiting happens." | Queue, execution, and dependency spans must be separated. |
| "Average latency is enough to evaluate performance." | Tail latency and queue age can be bad even when the average is stable. |

## 22. Summary and Application

When investigating CPU utilization and wait time, ask:

1. **Scope:** Does the metric belong to a thread, process, container, host, service, or cluster?
2. **CPU time:** Is the counter cumulative or a rate? How much do user time and system time contribute?
3. **Utilization:** Is the percentage computed against one core, the whole host, or the allocated quota?
4. **Wall time:** How long does the operation take from arrival to completion?
5. **Wait type:** Is it runnable, I/O, lock, application queue, sleep, throttling, or VM steal?
6. **Correlation:** Do CPU metrics and traces cover the same time window, instance, and request class?
7. **Concurrency:** Is one thread/core hot while the process/host average looks low?
8. **Capacity:** Are there CPU quotas, affinity limits, worker limits, or downstream pool bottlenecks?
9. **Distribution:** What do p95/p99, queue age, and per-instance metrics reveal?
10. **Verification:** After a change, do CPU per operation, throughput, latency, and error rate all improve together?

**CPU utilization** indicates capacity usage over an interval. **CPU time** indicates how much time a process/thread actually executed on the CPU. **Wait time** must be classified by scheduler, I/O, lock, queue, timer, or quota. Combining these metrics properly distinguishes CPU-bound from waiting-bound behavior and identifies the exact layer limiting performance.

In **RUNTIME_FUNDAMENTALS**, runtime observability requires looking at both the work the CPU is executing and the time operations spend unable to make progress. Measuring the right scope, using counter deltas, monotonic clocks for duration, and appropriate traces/profiles helps explain why a program is slow — independent of the programming language.
