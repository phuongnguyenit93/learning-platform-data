# Wall-Clock Time, CPU Time, and Classifying Waiting Time

When a program takes 5 seconds to complete, that 5-second figure does not tell you how long the CPU was actually working. The program might have used the CPU for only a fraction of that time, spending the rest waiting to read from disk, receive network data, acquire a synchronization lock, or wait for the scheduler to allocate CPU time. Conversely, a multithreaded program can use multiple cores in parallel and accumulate more total CPU time than the elapsed time.

To understand performance, you need to distinguish **wall-clock time** (*elapsed time*), **CPU time**, and **waiting time**. These three concepts answer different questions: how long the user had to wait, how long the CPU executed work, and where the program was held up.

This lesson belongs to the **Performance** chapter in the Computer Science System Foundations track. You will learn how to read timing metrics, classify causes of waiting, calculate CPU utilization, and choose appropriate observation tools to avoid drawing wrong conclusions when optimizing a program or system.

## 1. Three Perspectives on Execution Time

Consider a program that receives a request, performs computation, reads data, and returns a result. There are three fundamental quantities:

- **Elapsed time (wall-clock time):** the duration from start to finish as observed from the outside.
- **CPU time:** the total time the CPU spent executing the program's code, divided into user-mode time and kernel-mode time.
- **Waiting time:** the time during which the program cannot make forward progress because it is waiting for an event, a resource, or an execution turn.

~~~mermaid
flowchart TD
    START["Start request"] --> WORK["Program active"]
    WORK --> CPU["Executed by CPU"]
    WORK --> WAIT["Waiting for event or resource"]
    CPU --> WORK
    WAIT --> WORK
    WORK --> END["Complete request"]
    START -.-> ELAPSED["Elapsed time: entire span from start to finish"]
    END -.-> ELAPSED
~~~

The diagram emphasizes that elapsed time includes both running time and waiting time. CPU time only counts the portion where the CPU actually executes on behalf of the program. In a multithreaded program, multiple threads can run simultaneously, so total CPU time can even exceed elapsed time.

## 2. Elapsed Time

**Elapsed time** is the actual duration that a user or system observes from a defined start point to a defined end point. In many command-line tools, this quantity is printed as **real**. Here, "real" means external clock time, not CPU time.

For example, a request starts at 10:00:00.000 and finishes at 10:00:02.500. The elapsed time is approximately 2.5 seconds, even though the CPU may have only run the program for 0.7 seconds.

Elapsed time matters for:

- **Latency:** how long a user or service must wait to receive a result.
- **Response time:** the time from sending a request to receiving a response as defined by the measurement system.
- **Completion time:** the point at which a task finishes relative to when it started.
- **Deadline:** the cutoff by which a task must finish, especially in real-time systems.

### Calendar Clocks vs. Duration Clocks

Not every clock in an operating system is suitable for measuring elapsed time:

- **System real-time clock:** represents calendar time, such as the current date and time. It can be adjusted by time synchronization, administrators, or configuration changes.
- **Monotonic clock:** designed to measure intervals that increase steadily without jumping backward due to ordinary calendar clock adjustments. This is typically the right choice for measuring durations.

Therefore, when timing a block of code, take two timestamps from a monotonic clock and subtract them. You should not read two calendar date-time strings on a machine and assume the difference is always accurate if the system clock might be adjusted between the two reads.

In Python, you can use a monotonic clock as follows:

~~~python
import time

start = time.perf_counter()
do_work()
elapsed = time.perf_counter() - start
print(f"Elapsed: {elapsed:.3f} seconds")
~~~

This snippet assumes `do_work` is already defined. `perf_counter` is suitable for measuring short durations with high resolution; the clock's origin is not a calendar timestamp and should not be interpreted as a date or time.

### Real-Time in Real-Time Systems

The term *real-time system* also refers to systems where correctness depends on both the result and the time at which the result is produced. For example, a brake controller must respond within a specified time bound. This differs from simply measuring the elapsed time of an ordinary program.

In real-time systems:

- **Hard real-time:** missing a deadline can cause unacceptable consequences according to system requirements.
- **Soft real-time:** missing a deadline degrades service quality, but does not necessarily make the system unsafe or cause complete failure.
- **Deadline:** the maximum point in time or duration within which work must be completed.

A program that runs fast on average may still fail real-time requirements if it occasionally exhibits very high tail latency. You must evaluate worst-case response time or guaranteed bounds depending on the system type.

## 3. CPU Time: User Time and System Time

**CPU time** is the time the CPU spent executing work on behalf of a process or thread. In common tools, CPU time is typically split into two components:

### User CPU Time

**User time** is the time the CPU spends executing code in user mode, such as:

- Arithmetic computation in the application.
- Array traversal, string processing, data compression, or encryption using library code running in user mode.
- Executing algorithms in application code.

User time reflects the portion of CPU spent running application and library logic in user mode.

### System CPU Time

**System time** is the time the CPU spends executing kernel code on behalf of the process, typically incurred when the program requests operating system services, such as:

- Calling system calls to read or write files.
- Creating processes, managing memory, or operating on sockets.
- Handling certain exceptions and kernel activities associated with the process.

A file read call may cause the CPU to run application code to prepare the request, then run kernel code to check permissions and coordinate the operation. The time the CPU executes inside the kernel is counted toward system time. The time spent waiting for the device to complete I/O is not automatically counted as the process's system CPU time.

### Relationship Between Quantities

For a process CPU time measurement:

\[
T_{\text{CPU}}=T_{\text{user}}+T_{\text{system}}.
\]

For a single-threaded program running on one logical CPU at a time, CPU time generally does not exceed elapsed time, provided both quantities are measured over the same scope and the same run window. However, for a multithreaded program, CPU time is usually the sum of CPU time across all threads; multiple threads running in parallel allow this total to exceed elapsed time.

For example, four threads each running on the CPU for about 1 second concurrently can accumulate nearly 4 seconds of CPU time within 1 second of elapsed time, if they actually run in parallel on different logical CPUs.

## 4. Reading Output from the `time` Command

On many Unix-like systems, the `time` command reports three common metrics:

~~~sh
time ./my_program
~~~

Example output:

~~~text
real    2.50
user    0.60
sys     0.15
~~~

Interpretation:

- **real = 2.50 seconds:** the observer waited 2.50 seconds from start to finish.
- **user = 0.60 seconds:** the CPU ran the program's user-mode code for 0.60 cumulative seconds.
- **sys = 0.15 seconds:** the CPU ran kernel code on behalf of the program for 0.15 cumulative seconds.
- Total CPU time is \(0.60+0.15=0.75\) seconds.

If this is a single-threaded program and the measurements share the same scope, the difference of approximately \(2.50-0.75=1.75\) seconds is time during which the program did not accumulate CPU time. This portion may include waiting for I/O, network waits, lock waits, sleeping, scheduler wait, or other intervals. From these three numbers alone, **you cannot conclude** that all 1.75 seconds were spent waiting on disk.

### Estimating CPU Utilization

Given a measurement of a process over an elapsed time interval, you can compute CPU utilization normalized to a single logical CPU:

\[
U_{\text{one-core}}=
\frac{T_{\text{user}}+T_{\text{system}}}{T_{\text{elapsed}}}
\times100\%.
\]

For the example above:

\[
U_{\text{one-core}}=\frac{0.75}{2.50}\times100\%=30\%.
\]

If you want to normalize across \(N\) available logical CPUs:

\[
U_{\text{normalized}}=
\frac{T_{\text{CPU}}}{T_{\text{elapsed}}\times N}
\times100\%.
\]

This is only an estimate based on the measurement interval and the number of logical CPUs chosen as the denominator. When a process has multiple threads, CPU time can exceed elapsed time, so the single-core percentage can exceed 100%. You must also consider CPU affinity, container limits, quotas, and how the tool aggregates time across threads.

## 5. Classifying Waiting Time

When a program is not running on the CPU, the causes can vary widely. Identifying the right type of wait helps you choose the right optimization direction.

### CPU Scheduler Wait (Runnable / Scheduler Wait)

A thread is ready to run, but the scheduler has not yet assigned it a CPU. Causes may include:

- Many processes or threads competing for the CPU.
- The host has too much workload relative to its processing capacity.
- The thread is throttled by a CPU quota or affinity configuration.
- In a virtualized environment, a vCPU must wait for the hypervisor to schedule it onto a physical CPU.

This type of wait is often called *run-queue wait* or *CPU scheduling wait*. Optimizing algorithms to reduce instructions, reducing contention, or adjusting resource allocation can help.

### I/O Wait

A thread can be blocked while a read/write request has not yet completed. I/O sources include:

- Disks or storage devices.
- Filesystems and network devices.
- Peripherals or specialized controllers.

While an I/O request is waiting, the CPU can run another thread. Therefore, one process waiting on I/O does not mean the entire machine's CPU must be idle. A server can have one process waiting on disk while many other processes are using the CPU.

### Network and External Service Wait

A program sending a request over a socket may have to wait for:

- Packets to traverse the network and reach the destination host.
- The remote server to process the request.
- The response to travel back.
- DNS, TLS, or a backend service to finish its work.

This wait often accounts for most of the latency in distributed applications. Adding CPU to the client is unlikely to make the request finish significantly faster if the bottleneck lies at the remote server or network path.

### Lock and Synchronization Wait

In a multithreaded program, a thread may need a mutex, semaphore, condition variable, or a resource held by another thread. It must wait until the synchronization condition is satisfied.

For example, if one thread holds a mutex for a long time while performing I/O, other threads needing that mutex can be blocked even when the CPU still has capacity to process work. Reducing lock hold times, shrinking critical sections, or using appropriate data structures can reduce waiting time.

### Timer, Sleep, or Event Wait

A program can intentionally sleep for a duration, wait for a timer, wait for an event, or wait for a periodic schedule. During this time, the thread does not consume CPU throughout the sleep interval. This is intentional behavior in many applications, not necessarily a performance bug.

### Memory Page Fault Wait

When accessing a page that is not yet ready, the CPU can raise a page fault. The operating system handles the event, which may involve allocating a page, loading data from a file, or performing copy-on-write. If data must be read from storage, the thread may wait during that time.

Page faults are not always an application bug. However, frequent page faults caused by insufficient RAM or poor memory locality can trigger *thrashing*, severely degrading performance.

### Application-Level Resource or Queue Wait

An application may wait for a connection pool, worker pool, task queue, rate limiter, distributed lock, or auxiliary service. These waits can occur before the request generates any significant CPU work.

## 6. Summary Table of Waiting Time Types

| Wait Type | Typical State | Signals to Observe | Investigation Direction |
|---|---|---|---|
| CPU scheduler wait | Runnable but not yet running | Long run queue, CPU contention, CPU ready | Measure CPU load, thread count, quotas, affinity, and contention |
| Storage I/O wait | Blocked in read/write operations | High I/O latency, device queues | Measure latency, IOPS, throughput, and file access patterns |
| Network wait | Waiting to send/receive or for response | High RTT, timeouts, retransmissions | Measure network, DNS, TLS, and service-side processing time |
| Lock wait | Blocked on mutex/semaphore | Lock contention, long lock hold times | Analyze critical sections and lock ordering |
| Timer/sleep wait | Sleeping or waiting for a scheduled time | Intentional sleep intervals | Inspect intervals, timers, and job schedules |
| Page wait | Handling page fault or paging in | Faults, memory pressure, swap | Check working set, RAM, and locality |
| Application queue wait | Not yet picked up by a worker | Queue depth, pool exhaustion | Measure queueing time and consumer capacity |

Specific states and metric names depend on the operating system and tools. A single thread can transition through multiple wait types during a single request.

## 7. Do Not Equate CPU Idle, System I/O Wait, and Process Wait Time

These three concepts are often confused:

- **CPU idle:** a logical CPU has no runnable work to execute at that moment.
- **System-wide I/O wait metric:** a way of accounting for CPU idle time while the system has pending I/O awaiting completion, according to operating system conventions.
- **Process I/O wait:** the duration a thread or process is blocked waiting on its own I/O.

In Linux, the CPU `iowait` metric is not a perfect counter for the total time all processes spend waiting on I/O. Attributing an idle interval to I/O depends on how the kernel accounts for it and the state of the CPUs. A process waiting on I/O can still exist while the CPU is busy executing other processes.

Therefore, you cannot look at a low `iowait` number and conclude that no process is waiting on I/O. Nor can you take the difference `real - (user + sys)` and label all of it as I/O wait.

## 8. Example: Analyzing a Program

Suppose the `time` tool reports:

~~~text
real    4.00
user    0.40
sys     0.10
~~~

Total CPU time is 0.50 seconds. Single-core equivalent utilization is:

\[
\frac{0.50}{4.00}\times100\%=12.5\%.
\]

The program accumulated only 0.50 seconds of CPU time over 4 seconds of elapsed time. This indicates that most of the time was not counted as the program's CPU time. However, it does not reveal whether the cause was network, disk, locks, sleep, or scheduler wait.

Suppose a trace shows the program sent an HTTP request and waited 3.2 seconds for the response, while local data processing took 0.5 seconds of CPU time. In this case, optimization efforts should focus on remote service response time, protocol overhead, caching, or request structure. Adding CPU cores to the client is unlikely to noticeably improve response time if network and remote service time still dominate.

Conversely, if a CPU-bound computation has `real = 4` seconds, `user = 15` seconds, and `sys = 0.2` seconds, this may be a multithreaded program running in parallel across multiple logical CPUs on average. Having CPU time exceed elapsed time is reasonable in this case.

## 9. Distinguishing Latency, Throughput, and Service Time

Performance is not a single number:

- **Latency:** the time for a specific request to complete or respond.
- **Throughput:** the amount of work completed per unit of time, such as requests/second or MB/second.
- **Service time:** the duration a resource or component actually spends processing work, as defined by the measurement system.
- **Queueing time:** the time a request waits before being served.

In a simple model, response time can be broken down into queueing time and service time:

\[
T_{\text{response}}=T_{\text{queue}}+T_{\text{service}}.
\]

A service may process each request very quickly when unloaded, yet latency rises sharply when queues grow. Conversely, batching can increase throughput but cause an individual request to wait longer before enough items are collected for processing.

For example, a system completing 100 requests in one second has a throughput of 100 requests/second over that measurement interval. This figure does not mean each request had a latency of 10 ms; if requests are processed in parallel or experience queueing, individual latencies can differ considerably.

## 10. Measuring and Observing Time in Practice

No single tool reveals every kind of wait accurately. Start with coarse measurements, then narrow down based on hypotheses.

### Measuring Elapsed and CPU Time

~~~sh
time ./my_program
~~~

This command shows overall wall-clock time and CPU time. Keep in mind that syntax and output formatting can differ between the shell builtin and the GNU `time` binary.

On Linux, GNU `time` can provide additional statistics:

~~~sh
/usr/bin/time -v ./my_program
~~~

Additional information may include context switches, page faults, CPU utilization, and maximum resident set size. The exact meaning of each field must be read according to the tool version and operating system.

### Observing CPU and Context Switches

~~~sh
pidstat -u -w 1
vmstat 1
~~~

`pidstat` can show per-process CPU utilization and context switch counts; `vmstat` provides a system-wide view of the run queue, memory, swap, and system activity. Exact columns and units depend on the operating system.

### Observing Storage

~~~sh
iostat -xz 1
~~~

This tool helps inspect storage device throughput, IOPS, latency, and queues on Linux when `sysstat` is installed. A device with high latency and a long queue can be a sign of an I/O bottleneck, though it should be cross-referenced against actual processes and workloads.

### Observing System Calls and Kernel Time

~~~sh
strace -T -tt -p PID
~~~

`strace` can display system calls and the execution duration of each call as measured by the tool. It is useful for spotting which operations a program spends a lot of time in, though tracing can introduce overhead and alter timing.

### Analyzing CPU Scheduling and Off-CPU Time

Profiling tools such as `perf` on Linux or eBPF-based tracing can help identify time spent on the CPU, context switches, lock wait times, and periods when threads are not running. To draw accurate conclusions, choose appropriate events, sampling configuration, and process scope.

## 11. Workflow for Finding the Cause of Slowness

When users report a slow operation, you can investigate in sequence:

1. **Define the measurement interval:** identify the start point, end point, and load conditions. Use a monotonic clock to measure duration.
2. **Measure latency and throughput:** capture the distribution, such as median, p95, and p99, rather than looking only at the mean.
3. **Measure CPU time:** separate user and system time to see whether the CPU is doing application work or kernel work.
4. **Check CPU contention:** observe the run queue, scheduler wait time, quotas, and CPU ready time in virtualized environments.
5. **Check I/O and network:** measure device latency, queues, RTT, timeouts, and backend service processing time.
6. **Check synchronization and application queues:** look for lock contention, pool exhaustion, queue depth, and worker wait times.
7. **Correlate traces with hypotheses:** optimize the component consuming the most time in a way that improves the goal; re-measure after each change.

Do not blindly optimize the code path with the highest CPU time if your goal is to reduce request latency. If most of the latency comes from a remote service or a queue, improving a local algorithm may not make a noticeable difference.

## 12. Common Misconceptions

1. **Assuming `real` in the `time` command is CPU time.** Typically `real` is elapsed time; `user` and `sys` are CPU time.
2. **Assuming `real - (user + sys)` equals I/O wait.** The difference can include many other wait types and intervals.
3. **Assuming CPU time is always less than elapsed time.** This is false for multithreaded programs running in parallel.
4. **Assuming system time is time spent waiting on the kernel.** System time is CPU time spent executing kernel code on behalf of the process; blocked time waiting for a device is not added as CPU time.
5. **Assuming system-wide `iowait` is the total I/O wait time of all processes.** It is a system-level CPU accounting metric with its own convention.
6. **Measuring only averages.** Averages can hide slow requests at p95 or p99.
7. **Using a calendar clock to measure duration without accounting for time adjustments.** Use a monotonic clock for durations.
8. **Assuming low CPU usage means the application is efficient.** Low CPU usage may happen because the application is waiting on network, locks, storage, or is resource-throttled.

## 13. Calculation and Interpretation Exercises

### Exercise 1: Calculating CPU Time and Utilization

A single-threaded program produces:

~~~text
real = 5.0 s
user = 1.2 s
sys  = 0.3 s
~~~

CPU time:

\[
T_{\text{CPU}}=1.2+0.3=1.5\text{ s}.
\]

Single-core equivalent utilization:

\[
U=\frac{1.5}{5.0}\times100\%=30\%.
\]

The remaining time not counted toward CPU time is roughly 3.5 seconds. You cannot conclude it is purely I/O; further data is needed to determine whether the program waited on network, disk, locks, timers, or the scheduler.

### Exercise 2: CPU Time Greater Than Elapsed Time

A program with 8 threads produces:

~~~text
real = 2.0 s
user = 11.0 s
sys  = 0.2 s
~~~

Total CPU time is 11.2 seconds, exceeding the 2 seconds of elapsed time. The single-core equivalent ratio is:

\[
\frac{11.2}{2.0}=5.6
\]

This means the program accumulated an average equivalent of 5.6 logical CPUs over the measurement interval. If the machine has enough logical CPUs and the threads ran in parallel, this result is valid. It does not mean the clock is broken.

### Exercise 3: Choosing an Investigation Direction

An API has a p95 latency of 1.8 seconds, while average application-side CPU time is only 0.08 seconds per request. Trace data shows that waiting for database responses takes roughly 1.4 seconds.

A reasonable investigation direction covers queries, indexes, the connection pool, database load, and network latency between the application and the database. Adding CPU to the application host is unlikely to resolve the primary bottleneck identified by the trace.

## 14. Key Takeaways

Elapsed time tells you how long the user had to wait. CPU time tells you how long the CPU executed work, typically split into user time and system time. Waiting time must be classified by cause: CPU scheduler wait, I/O, network, locks, timers, memory page faults, or application queues.

When measuring performance, use a monotonic clock for durations, read `real`/`user`/`sys` accurately, distinguish latency from throughput, and use appropriate traces or metrics to pinpoint where time is spent. **Measuring the right quantities before optimizing** helps avoid scaling resources at the wrong layer and keeps the focus on the true bottleneck of the system.
