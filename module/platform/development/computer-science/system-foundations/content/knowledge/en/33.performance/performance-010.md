# Profiling CPU, Memory, and I/O, and Separating Execution Time from Blocked Time

When a program responds slowly, glancing at a single metric like CPU usage or RAM consumption is rarely enough to pinpoint the cause. The program might be saturating CPU on computation, waiting for disk reads, waiting for network responses, blocked on a mutex, or delayed by the operating system due to CPU starvation. All of these lengthen completion time, yet each requires different measurements and fixes.

This lesson belongs to the **COMPUTER_SCIENCE_SYSTEM_FOUNDATIONS** module, where you connect CPUs, memory, operating systems, storage, and networking to diagnose performance and reliability issues. We will explore how to profile CPU, memory, and I/O; distinguish wall-clock elapsed time from actual CPU execution time; and recognize periods when a program is blocked or waiting to be scheduled.

After this lesson, you will be able to:

- Distinguish wall-clock time, CPU time, user time, system time, runnable wait, and blocked time.
- Explain why standard CPU profiles can miss waiting time.
- Choose appropriate tools to profile CPU, memory allocations, system calls, and I/O.
- Interpret metrics such as CPU utilization, allocation rate, RSS, page faults, I/O throughput, latency, and queue depth.
- Distinguish compute-heavy programs from over-allocating, I/O-bound, and synchronization-blocked programs.
- Build a repeatable measurement workflow, identify bottlenecks, and verify optimization gains.

## 1. What Questions Does Profiling Answer?

**Profiling** is the process of collecting data on a program's execution behavior over a time window or specific scenario. The goal is to find which parts consume resources, which parts contribute to latency, and which component limits the system.

Profiling differs from checking correctness. A program can return completely correct answers while running slowly due to CPU-heavy algorithms, inefficient memory access, excessive system calls, tiny unbuffered reads/writes, or waiting on external services.

Common profiling questions include:

- Which functions or call paths consume most CPU time?
- Is the program continuously using CPU, or spending most of its time waiting?
- Are there excessive allocations, retained objects, or unexpected RSS growth?
- Is I/O limited by transfer bandwidth, per-operation latency, or device queues?
- Are threads waiting on I/O, mutexes, condition variables, sleep, or CPU scheduling?
- After changing code or configuration, did performance improve under identical test conditions?

A profile is meaningful only when tied to a concrete workload. Measuring a tiny test run may not represent production behavior with large datasets, multiple threads, or concurrent load.

## 2. Wall-Clock Time vs. CPU Time

Two foundational concepts in performance analysis are **wall-clock time** and **CPU time**.

**Wall-clock time** (*elapsed time*) is the duration from start to finish of an operation as measured by an external clock. It includes CPU execution, I/O waits, lock waits, sleep intervals, scheduler delays, and other waits.

**CPU time** is the total time CPUs actually spend executing code on behalf of the measured process or threads. CPU time is typically divided into:

- **User time:** time the CPU spends executing user-mode code, such as application logic and standard libraries.
- **System time:** time the CPU spends executing kernel code on behalf of the process, such as servicing system calls, memory management, or kernel-side I/O handling.

For a single-threaded process on one CPU, CPU time is generally less than or equal to wall-clock time. If a process has multiple threads running concurrently across multiple cores, total CPU time across threads can exceed wall-clock time.

For example, a request takes 5 seconds on the clock. Meanwhile, the process consumes 0.8 seconds of user CPU and 0.2 seconds of system CPU. Total CPU time is 1 second; the remaining wall-clock time is not CPU execution for that process. It may consist of I/O waits, lock waits, network waits, or scheduler wait time. Simply subtracting `5 - 1` cannot tell you how long each wait category lasted.

| Metric | What It Measures | Interpretation Example |
|---|---|---|
| Wall-clock time | Completion duration observed externally. | The API took 5 seconds to respond. |
| User CPU time | CPU executing user-mode code. | Compression logic consumed 0.8 seconds of CPU. |
| System CPU time | CPU executing kernel code for the process. | Heavy syscalls or memory handling consumed 0.2 seconds of CPU. |
| Total CPU time | Sum of user and system CPU time. | The process consumed 1 second of CPU. |
| Blocked time | Time a thread cannot proceed while waiting on an event or resource. | Waiting on socket read, disk, or mutex unlock. |
| Runnable wait | Time a thread is ready to run but waiting for the scheduler to assign a CPU. | CPU saturation forces threads to wait their turn. |

### CPU Utilization Formula

For a process, relative CPU usage normalized to one core over a measurement window can be estimated as:

\[
CPU\ utilization \approx \frac{CPU\ time}{Wall\ time} \times 100\%
\]

If a process uses 2 seconds of total CPU within 1 second of wall-clock time, single-core normalized usage is 200%, meaning it used the equivalent of two cores on average over that interval. Some tools report CPU against total machine capacity, while others report relative to a single core; check your tool's convention before comparing numbers.

### Timing with the Right Clock

When measuring durations, use a **monotonic clock**, whose values never jump backward or forward due to system clock synchronization. Calendar clocks (*wall clocks*) are useful for recording date/time timestamps, yet can be adjusted. The term "wall-clock time" in performance analysis refers to elapsed real-world duration, not necessarily reading an adjustable calendar clock.

## 3. Running, Runnable, and Blocked Threads

To understand non-CPU time, inspect **thread states**. Conceptually, a thread can be in one of these states:

1. **Running:** actively executing on a CPU.
2. **Runnable/Ready:** eligible to run, waiting for the scheduler to grant CPU time.
3. **Blocked/Waiting:** unable to proceed until an event occurs, such as I/O completion, lock release, or timer expiration.

Simplified state diagram:

```text
             Created / woken up
                      |
                      v
                  RUNNABLE
                      |
             Scheduler grants CPU
                      |
                      v
                   RUNNING
                  /   |   \
    Quantum ends /    |    Waits on I/O/lock/event
             |        |            |
             v        |            v
          RUNNABLE    |         BLOCKED
                      |            |
                      |      Event completes
                      |            |
                      +<-----------+
```

When a thread is runnable, it wants to execute but lacks CPU time. When blocked, adding CPU power will not clear the wait condition; the awaited event itself must complete. Distinguishing these two guides your fix: adding CPU capacity or reducing contention eases runnable wait, while optimizing I/O, locks, or protocols reduces blocked time.

### Reasons a Thread Blocks

- **I/O wait:** waiting for disk, socket, pipe, or device completion.
- **Lock contention:** waiting for a mutex, read-write lock, or synchronization primitive.
- **Condition wait:** waiting on a condition variable, semaphore, event, or message.
- **Sleep/timer:** intentionally sleeping or awaiting a scheduled time.
- **Page fault:** waiting for the OS to resolve a fault; fast if the page sits in RAM, slower if fetched from storage.
- **Network wait:** waiting for peer data or responses; generally manifests as I/O wait at the process level.

Not all non-CPU time is blocked time. A thread might be runnable yet starved of CPU because cores are busy. Moreover, a thread waiting inside a library or runtime may exhibit OS-visible states depending on how that library is implemented.

## 4. CPU Profiling: Finding Where Processing Time Goes

CPU profiling pinpoints which code consumes CPU cycles. Two primary collection techniques are sampling and instrumentation.

### Sampling Profilers

Sampling profilers periodically snapshot program state, typically recording the instruction pointer or stack trace at each sample. After enough samples, code appearing more frequently accounts for greater CPU usage.

Sampling advantages include lower overhead than logging every function call, making it practical for long-running processes or heavy workloads. Limitations are statistical: very brief or rare functions may evade sampling.

Common tools:

- `perf` on Linux to sample CPU, call stacks, and hardware events.
- Built-in IDE or runtime CPU profilers, such as those for Java, .NET, or browsers.
- Tools generating flame graphs from stack samples to visualize call trees.

### Instrumentation Profilers

Instrumentation profilers inject measurement hooks at function, method, or event boundaries. They record exact call counts, durations, and call relationships for instrumented points.

They provide fine-grained measurements of specific functions or business flows. The drawback is potentially high overhead that alters timing and distorts latency-sensitive workloads. Instrument only narrow scopes and verify overhead.

### Reading Flame Graphs

Flame graphs visualize sampled call stacks. The horizontal axis shows sample counts or relative weight across stacks; frame width indicates the share of samples involving that function. The vertical axis shows call stack depth. A wide frame means the function appeared in many samples, not necessarily that it burned all that time itself—much of it may belong to child calls stacked above it.

When reading a flame graph, look for:

- Wide plateaus near the top of stacks (or bottom depending on orientation): direct CPU consumers.
- Wide, repeated branches: a hot call path invoked very frequently.
- Wide allocation, copy, or parsing frames: potential intermediate-data overhead.
- Lock or scheduler frames: hints of contention, though off-CPU or lock-contention profiling is needed to measure wait duration.

Standard CPU sampling mainly captures threads actively running on CPUs and skips blocked time. Hence, a function waiting 4 seconds on a socket might show up for only microseconds inside `recv` in a CPU profile, despite dominating wall-clock latency.

### Example Using `perf` on Linux

Collect aggregate counters for a command:

```bash
perf stat -- ./my_program --input data.bin
```

Sample CPU and call stacks during execution:

```bash
perf record -g -- ./my_program --input data.bin
perf report
```

Sample an already running process by PID:

```bash
perf record -g -p 1234 -- sleep 30
perf report
```

These commands illustrate Linux usage. `perf` permissions, `perf_event_paranoid`, debug symbols, and frame pointers affect output quality. Missing debug symbols or broken stack unwinding can truncate call trees or omit function names. Never draw conclusions from incomplete stacks without checking data quality first.

## 5. Off-CPU Profiling: Finding Waiting Time

**Off-CPU profiling** records intervals when a thread is not running on a CPU and can classify wait causes if appropriate events are traced. It complements CPU profiles by answering: where was the thread while it wasn't running?

Collection methods include:

- Tracing when the scheduler swaps a thread off a CPU and back on.
- Capturing sleep/wait states and stack traces at context-switch-out points.
- Tracing mutex or synchronization primitive wait durations.
- Observing syscalls such as `read`, `write`, `poll`, `epoll_wait`, and `futex` along with their durations.

Some Linux tools build off-CPU profiles using eBPF or tracepoints, depending on kernel version, privileges, and installed tooling. When analyzing, separate blocked time from runnable wait: neither consumes CPU time, yet their root causes and remedies differ completely.

### Example Breakdown of a Slow Request

Suppose an API request takes 4 seconds wall-clock time:

| Time Component | Illustrative Duration | Interpretation |
|---|---:|---|
| CPU running app code | 0.35 s | Parsing request, running logic, serializing response. |
| CPU running in kernel | 0.05 s | Syscalls and kernel-level work. |
| Waiting for DB response | 2.50 s | Thread blocked on network I/O / response. |
| Waiting for mutex | 0.70 s | Thread waiting for another thread to unlock. |
| Runnable wait and scheduling | 0.40 s | Thread ready to run but waiting on CPU or other gaps. |
| **Total wall-clock** | **4.00 s** | Duration observed by caller. |

These numbers illustrate a single-threaded breakdown. In multithreaded systems, durations can overlap; summing CPU time across threads does not directly yield single-request latency. Correlate traces or request IDs across execution paths to analyze end-to-end timing accurately.

## 6. Memory Profiling: Allocation, Retention, and Resident Memory

Memory profiling reveals when a program allocates memory, which objects it retains, how it frees memory, and what drives usage growth. Never stare at total RAM alone while ignoring the distinction between allocation rate, live objects, and physical resident memory.

### Memory Concepts to Distinguish

| Metric | Meaning |
|---|---|
| Allocation count | Number of allocations within the measured interval. |
| Allocation rate | Bytes allocated per second or per workload unit. |
| Live/retained heap | Memory of objects still alive or reachable via references at measurement time. |
| Peak memory | Highest memory consumption reached during a phase. |
| RSS | Process pages currently resident in physical RAM as reported by the OS. |
| Virtual size | Virtual address space mapped or reserved by the process. |
| Page faults | Page-fault count; distinguish minor faults from major faults per OS rules. |

A program with a high allocation rate yet stable live heap is rapidly creating and discarding short-lived objects. This is **allocation churn**: it inflates CPU usage, garbage collection pressure, or allocator overhead without necessarily indicating a memory leak.

Conversely, if live heap climbs steadily across workload cycles because old objects remain referenced, the program may have a memory leak or an unbounded cache. RSS growth can also occur when allocators retain freed arenas for reuse, or from native libraries, stacks, or newly touched pages; RSS does not equal managed runtime heap size.

### Heap Snapshots vs. Allocation Profiles

A **heap snapshot** captures live objects at a moment in time. It reveals which object types hold the most memory and which reference paths keep them alive.

An **allocation profile** records where objects are created, logging bytes or counts per call site. It reveals code paths churning out excessive allocations, even if those objects are promptly freed.

These two answer different questions:

- Heap snapshot: "What objects are currently holding memory, and who keeps references to them?"
- Allocation profile: "Which code paths are creating lots of objects or allocating lots of bytes?"

In garbage-collected languages, snapshots uncover object retention and GC root paths. In C/C++ or native allocations, heap profilers, allocator stats, or AddressSanitizer/LeakSanitizer detect allocation bugs and lifetime issues. Sanitizers target correctness debugging; their overhead can be substantial and does not represent production speed.

### Page Faults and Memory Pressure

When a program touches a virtual page lacking a valid physical mapping, the CPU triggers a page fault for the kernel to resolve. Page faults are not automatically severe bugs:

- **Minor/soft faults:** resolved without reading from storage—such as mapping a page already in RAM or providing a zero-filled page.
- **Major/hard faults:** require I/O to load page contents, such as reading from a memory-mapped file or swap space where configured.

Rising page faults may reflect a process touching pages for the first time, shifting working sets, poor memory locality, or RAM pressure. Inspect major faults alongside I/O latency, RSS, and paging activity to gauge real impact.

### Linux Tools for Observing Memory

```bash
/usr/bin/time -v ./my_program --input data.bin
```

This reports summary statistics including CPU time, wall time, and maximum resident set size during execution.

```bash
pidstat -r -p 1234 1
```

`pidstat` displays periodic per-process memory stats, depending on the `sysstat` version.

For managed runtimes, use runtime-specific profilers to inspect heap snapshots, allocation profiles, and GC events. For native applications, pick tools capable of tracking the allocator actually in use; custom arenas or thread-local caches can leave general-purpose hooks blind to native memory usage.

## 7. I/O Profiling: Finding Device and Service Wait Times

I/O profiling examines how a program reads, writes, or exchanges data across disks, filesystems, network sockets, pipes, devices, or external services.

I/O operations can be assessed along several dimensions:

- **Throughput:** bytes transferred per unit of time.
- **IOPS:** I/O operations completed per second.
- **Latency:** time to complete a single operation or request.
- **Queue depth:** operations queued or concurrently active.
- **System call rate:** kernel I/O call frequency.
- **Blocking duration:** time threads spend blocked waiting on operations.

High throughput does not imply low latency. A device can move gigabytes per second overall while individual small requests wait long due to deep queues or random access. Conversely, tiny-operation workloads can drive high IOPS at low byte throughput.

### Buffering, Batching, and Operation Size

Calling `write` for every byte or tiny record produces excessive system calls and mode-switch overhead. Batching writes into buffers lowers call frequency and raises throughput. Yet oversized batches inflate memory usage, batch accumulation wait times, and per-call processing time.

Buffering also affects measurement semantics. A successful `write` may simply copy bytes into the OS page cache rather than persisting them durably to hardware. If durability matters, operations like `fsync` or equivalents can shift latency dramatically.

For network I/O, a successful `send` does not mean the receiving application processed the message. It usually only confirms data entered OS socket buffers. To measure end-to-end business timing, track responses at the application layer.

### Linux Tools for Observing I/O

```bash
iostat -xz 1
```

Displays periodic storage device stats including throughput, IOPS, latency, and queue metrics depending on version.

```bash
pidstat -d -p 1234 1
```

Monitors per-process I/O activity periodically where supported by tool and kernel counters.

```bash
strace -f -ttT -p 1234
```

Traces system calls and their durations. Helpful for spotting slow `read`, `write`, `poll`, `epoll_wait`, `connect`, or `fsync` calls. However, `strace` adds heavy overhead and perturbs timing; avoid running detailed tracing long-term on latency-sensitive production services without assessing impact.

Device metrics like `%util` must be interpreted based on device type and kernel behavior. On highly parallel storage devices, `%util` near 100% does not always mean total device capacity is exhausted. Always read latency, queue depth, throughput, and hardware limits together.

## 8. Distinguishing CPU-Bound, I/O-Bound, and Synchronization-Bound Workloads

A useful classification identifies which resource caps speed:

| Workload Type | Common Signals | Investigation Path |
|---|---|---|
| CPU-bound | High CPU usage; CPU time near wall time on one thread, or high aggregate CPU time across threads. | CPU profiles, flame graphs, algorithms, vectorization, locality, thread counts. |
| Memory-bound | CPU not necessarily saturated, yet performance hinges on cache misses, RAM bandwidth, or page faults. | Cache misses, memory bandwidth, access patterns, allocation profiles, page faults. |
| I/O-bound | Low or moderate CPU usage, heavy I/O wait, rising latency/queue depth. | I/O profiles, syscall durations, device stats, network latency, batching. |
| Lock/synchronization-bound | Many threads waiting on mutexes, futexes, or barriers; CPU stays modest despite low throughput. | Lock contention profiles, critical sections, lock ordering, shared-state design. |
| Scheduler-bound | Many runnable threads waiting for CPU grants; CPUs or quotas may be saturated. | Run queues, context switches, CPU throttling, affinity, container limits. |
| Dependency-bound | Wait time concentrated in external service or database calls. | Distributed tracing, request timelines, connection pools, dependency timeouts. |

Categories frequently overlap. A service can be CPU-bound compressing data and I/O-bound flushing output. Analyze per stage or per request rather than stamping a single label onto an entire application.

### Comparing Two Programs That Both Take 3 Seconds

**Program A:** 3 s wall time, 2.8 s CPU time, high CPU usage. Most time is likely spent computing. A CPU profile will spotlight the hottest functions.

**Program B:** 3 s wall time, 0.2 s CPU time, mostly waiting on database responses. Tuning local CPU loops will barely speed up requests; inspect queries, networking, connection pools, and wait times.

Both programs share identical wall time yet suffer entirely different bottlenecks. Pairing CPU time with wall time provides a rapid initial triage step.

## 9. Repeatable Profiling Workflow

A sound measurement workflow relies on clear hypotheses, representative workloads, and consistent before/after comparisons.

1. **Define the goal.** For instance, cut p95 latency, raise throughput, lower RSS, or shorten batch runtime.
2. **Choose a representative workload.** Match data, concurrency, and configs to the scenario needing improvement.
3. **Measure baseline.** Record wall time, CPU time, memory, I/O, latency percentiles, and error rate.
4. **Classify the bottleneck.** Pick CPU, memory, off-CPU, or I/O profiling based on observed signals.
5. **Form a hypothesis.** E.g., one parser takes 40% CPU, a query stalls 1.5 s, or allocation churn triggers frequent GC.
6. **Change one primary variable.** Hold other conditions steady so differences can be attributed cleanly.
7. **Re-measure the same workload.** Compare using identical units, environment, and warm-up duration.
8. **Check trade-offs.** A change might cut latency at the expense of RAM, or lift throughput while hurting p99.
9. **Archive data and context.** Record code revision, config, input dataset, background load, and profiling method.

### Why Measure Multiple Times?

Performance shifts with cache state, JIT warm-up, garbage collection, background load, CPU clock speed, thermals, storage housekeeping, and network jitter. Single runs suffer noise. Run multiple iterations, inspect distributions, and report percentiles or variance rather than cherry-picking the best run.

When benchmarking services, exclude warm-up from steady-state measurements if JIT or caches need initialization. Avoid running competing benchmarks on the same host when seeking clean comparisons.

### Understand Profiler Overhead

Profilers consume CPU, memory, and I/O too. Heavy instrumentation can slow execution markedly; tracing every syscall dumps massive logs; heap snapshots can pause runtimes or spike memory. Pick the lightest collection needed to answer your question, verify its overhead, and favor sampling on live systems.

## 10. Overview of Common Linux Tools

These commands gather initial clues. They do not replace deep profiling, and outputs vary with kernel versions, privileges, tool versions, and hardware.

| Tool / Command | Primary Purpose |
|---|---|
| `top` or `htop` | Observe CPU, memory, and processes in real time. |
| `pidstat -u -p PID 1` | Track periodic per-process user/system CPU usage. |
| `vmstat 1` | Observe system-wide run queue, memory, swap, block I/O, and CPU. |
| `iostat -xz 1` | Track device throughput, IOPS, latency, and queues. |
| `perf stat` | Collect performance counters for a workload. |
| `perf record -g` | Sample CPU and call stacks. |
| `strace -T` | Trace system calls and their durations. |
| `/usr/bin/time -v` | Measure command elapsed time, CPU time, and resource summary stats. |
| `ss -ti` | Inspect socket states and TCP diagnostics. |

Example combining process-level and system-wide observation:

```bash
pidstat -u -r -d -p 1234 1
vmstat 1
iostat -xz 1
```

Run these in separate terminals while driving a single workload. Record exact start/end windows and verify monitoring tools do not impose noticeable load.

## 11. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| "Wall time minus CPU time equals I/O wait." | The gap also covers blocked time, runnable wait, sleep, lock waits, and other waits. |
| "CPU profile shows no hot functions, so there is no bottleneck." | CPU sampling mainly captures on-CPU time; use off-CPU, I/O, or tracing to spot waits. |
| "Process CPU time is always less than wall time." | Total CPU time across parallel threads can exceed wall-clock time. |
| "RSS equals heap size." | RSS counts all resident pages of the process: heap, stacks, libraries, and other mappings. |
| "High allocation rate always means a memory leak." | It can be allocation churn; inspect live/retained heap and retention paths. |
| "Many page faults always mean errors." | Minor faults resolve without storage I/O; check fault type and impact. |
| "High I/O throughput means every operation is fast." | Throughput, IOPS, latency, and queue depth measure distinct aspects. |
| "One faster benchmark run proves the optimization worked." | Noise and system state sway single runs; repeat with the same workload and compare distributions. |
| "Enabling every profiler at once finds root causes faster." | Tools impose overhead; unfocused tracing adds noise and floods output. |

## 12. Self-Check Questions

**Question 1.** A request takes 4 seconds wall time yet uses only 0.5 seconds CPU time. Can we immediately conclude the remaining 3.5 seconds were I/O wait?

**Hint:** No. The gap can include I/O wait, lock wait, sleep, runnable wait, and other waits. Use off-CPU profiling or tracing to classify them.

**Question 2.** A process has 4 threads, each burning an average of 0.8 seconds of CPU within a 1-second wall-clock interval. What could total CPU time be?

**Hint:** Roughly 3.2 seconds of CPU time, equivalent to utilizing ~3.2 cores on average over that interval if threads run in parallel.

**Question 3.** A CPU profile shows `recv` barely appearing, yet requests spend seconds waiting on another server. Why?

**Hint:** CPU profilers sample running threads. While `recv` blocks the thread, it consumes no CPU and rarely shows up in CPU samples.

**Question 4.** Allocation rate climbs sharply while live heap stays steady. What might this indicate?

**Hint:** The program allocates and discards many short-lived objects, causing allocation churn. Inspect allocation profiles and GC/allocator overhead.

**Question 5.** Why can high I/O throughput coexist with high p99 latency?

**Hint:** Individual operations may wait behind deep queues or hit slow random accesses even when aggregate bytes transferred per second is large. Check latency percentiles and queue depth.

**Question 6.** If many threads sit runnable while a container's CPU quota is exhausted for the period, which metrics should you investigate?

**Hint:** Check CPU throttling, cgroup quotas, run queues, and scheduler wait time. Optimizing I/O will not directly solve CPU starvation.

## Conclusion

Effective profiling starts by separating elapsed completion time from actual CPU execution time. CPU profiles identify code burning CPU; off-CPU profiles uncover waiting time; memory profiles examine allocations and retained objects; I/O profiles clarify throughput, latency, and queues. Wall-clock time minus CPU time does not automatically equal I/O wait, because many other wait states exist. Combining these measurements against representative workloads lets developers isolate real bottlenecks, pick targeted fixes, and verify results without optimizing the wrong component.
