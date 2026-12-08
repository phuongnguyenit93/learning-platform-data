# Tracing System Calls, Call Stacks, and Sampling Profiles

When a program runs slowly, hangs, or consumes abnormal CPU, looking at source code alone is rarely enough to pinpoint the cause. The program might be computing in user space, waiting on the kernel to finish I/O, contending on locks across threads, or switching continuously between user mode and kernel mode. System call tracing, stack traces, and sampling profiles provide three complementary perspectives on the program's actual execution path.

This lesson focuses on three questions:

- **What is the program asking the operating system to do?** System call tracing reveals calls, arguments, results, and durations.
- **Which code brought the program to its current point?** Stack traces show the chain of active functions at a point in time or at an event.
- **Where is the CPU spending its time?** Sampling profilers sample periodically to estimate which functions and call paths consume CPU.

Command examples use Linux and the tools **strace**, **gdb**, and **perf**. The concepts apply to other operating systems and observability tools, even when command names and collection mechanisms differ.

## 1. Where Each Technique Fits in the System

A typical process runs application code in **user mode**. In this mode, application code has restricted access to hardware and system resources. When it needs to open a file, read from a socket, spawn a process, wait for events, or request a kernel-managed service, the program crosses the **system call** interface to transfer control to **kernel mode**.

A library call like **fopen()** may perform internal work and ultimately invoke one or more system calls such as **openat()**, **read()**, and **close()**. Conversely, many library functions compute purely in user mode and generate no system calls. Thus, the number of function calls in source code does not equate to the number of kernel transitions.

During execution, each thread maintains its own call stack. The stack stores stack frames typically holding return addresses, call data, and local state. When execution enters the kernel, the kernel uses a dedicated kernel stack as well. A stack trace generally presents frames ordered from the currently executing location back up through its callers.

The three observability techniques examine different aspects:

| Technique | Observed Data | Suitable Questions |
|---|---|---|
| System call tracing | Call name, arguments, return value, error, and duration | How is the process interacting with the kernel? |
| Stack trace | Function call chain at a point in time or on an event | Which call path led to this operation or state? |
| Sampling profile | Samples of CPU instruction pointers and call stacks over time | Which functions consume the largest share of CPU time? |

No single technique explains the whole system alone. Combining them connects kernel-level behavior with application call paths and CPU cost.

## 2. Tracing System Calls

### 2.1. What Information Does a System Call Provide?

An observable system call typically includes:

- **Call name:** for example **openat**, **read**, **write**, **futex**, **connect**, **poll**, or **epoll_wait**.
- **Arguments:** such as file path, file descriptor, socket address, buffer size, or timeout.
- **Result:** bytes read, newly opened file descriptor, ready event count, or return value.
- **Error:** when a call fails, tools can show error codes like **ENOENT**, **EACCES**, or **ECONNREFUSED**.
- **Duration:** elapsed time from entering the call until control returns to user mode.

For example, illustrative **strace** output might look like:

    14:22:10.123456 openat(AT_FDCWD, "/var/data.bin", O_RDONLY) = 3 <0.000091>
    14:22:10.123610 read(3, ..., 4096) = 4096 <0.000084>
    14:22:10.124001 connect(5, ..., ...) = -1 ECONNREFUSED <0.000327>

The first line shows the program opening a file and receiving file descriptor **3**. The second reads 4096 bytes. The last shows a connection failing with **ECONNREFUSED**. The duration in angle brackets is the observed wall time of the call, not a separate measurement of kernel CPU time consumed.

### 2.2. Using `strace` to Observe a Process

You can launch a program under tracing:

    strace -f -ttT -yy -o trace.log ./my-app

Common options:

- **-f:** trace child processes/threads spawned by the target.
- **-tt:** print high-resolution timestamps.
- **-T:** print the duration of each system call.
- **-yy:** annotate file descriptors with extra context when possible.
- **-o trace.log:** write output to a file.

If the program is already running, attach to its PID:

    strace -f -ttT -p "$PID" -e trace=read,write,openat,connect,accept4,poll,ppoll,epoll_wait,futex

The **-e trace=...** option restricts which system calls are recorded. Filtering to relevant calls keeps logs shorter and reduces tracing overhead. System call names vary across kernel versions, architectures, and applications.

To inspect aggregated statistics instead of individual events:

    strace -c -f -- ./my-app

The summary table typically reports call counts, errors, cumulative time, and average time. It highlights frequent calls or those accounting for high observed wall time. However, a high call count is not automatically the primary bottleneck: a call may be very fast, whereas an infrequent call might block for a long time.

### 2.3. Interpreting Patterns in Output

Common patterns:

- Frequent **openat()** or **stat()** calls can indicate the program repeatedly looks up files or metadata. Check data paths and opportunities to reuse results.
- Many small **read()** and **write()** calls may point to suboptimal I/O sizes or inefficient buffering. However, call counts alone do not prove physical disk I/O is occurring; reads may be served from the page cache.
- **futex()** commonly appears in runtimes or thread synchronization libraries. It can reflect lock waiting, thread wakeups, or normal synchronization. Check duration, frequency, and call stacks before concluding lock contention.
- **poll()**, **ppoll()**, and **epoll_wait()** typically indicate a program waiting on I/O events. Long waits can be completely expected behavior for an idle server.
- **connect()** failing with **ECONNREFUSED** indicates the connection was refused at the target or along the path. Combine with network configuration and target service status to find the cause.

System call duration is elapsed time while the call has not yet returned. That interval can include kernel work, device or network wait, waiting on another thread, and time preempted by the scheduler. Therefore, cumulative time in **strace** does not equal CPU time consumed by the process.

### 2.4. Limitations of System Call Tracing

**strace** commonly relies on the **ptrace** mechanism to observe a process. Stopping and resuming a process on system call entry and exit can significantly alter execution timing, especially in syscall-heavy applications. This is the **observer effect**: the measurement tool perturbs the system being measured.

Additionally, system call traces can expose file paths, network addresses, buffer contents, or sensitive arguments. When collecting in production, narrow the calls, PIDs, and duration; protect trace files as access-controlled operational data.

## 3. Stack Traces and Reading Call Paths

### 3.1. What Does a Stack Trace Represent?

A stack trace is a snapshot of a thread's function call chain at a moment in time. An illustrative stack trace might look like:

    #0  wait_for_event()
    #1  event_loop()
    #2  serve_connection()
    #3  worker_thread()
    #4  start_thread()

Reading top to bottom, the thread is currently inside **wait_for_event()**, called by **event_loop()**, which was called by **serve_connection()**, down to thread startup. A stack trace shows the call path that led to the current point. It does not reveal full prior execution history, nor does it prove the topmost function is the root cause.

Stack traces are useful when:

- A process hangs or a thread stalls for too long.
- An application fails and you need the call chain leading to the error site.
- You need to see which code path invoked a specific system call.
- You want to inspect where various threads are running or waiting.
- You need to explain why a function appears in a sampling profile.

### 3.2. Collecting Thread Stacks

For native applications with suitable symbols, **gdb** can capture backtraces for every thread:

    gdb -q -batch -ex "thread apply all bt" -p "$PID"

This attaches the debugger to the process and prints backtraces across all threads. Attaching can pause the process briefly while collecting stacks, so weigh the impact on latency-sensitive services.

For clearer interpretation, symbols and debug info are needed. If a binary is stripped, stacks may show only raw addresses or library names without function names or line numbers. Builds with debug information map addresses accurately to functions and source lines.

### 3.3. Why Stack Traces Can Be Incomplete or Skewed

Reconstructing a call stack (stack unwinding) requires knowing how to recover caller frames. Several factors can make output incomplete:

- **Compiler optimization:** functions may be inlined, tail-call optimized, or reordered; source-level functions do not always appear as distinct frames.
- **Frame pointers:** optimized builds sometimes omit frame pointers. Tools then need alternative unwind metadata, such as DWARF, to reconstruct stacks.
- **Missing symbols:** raw machine addresses can be captured yet remain hard to map to function names.
- **JIT and runtimes:** dynamically compiled code requires dedicated mechanisms to publish symbol tables and address mappings.
- **Other threads' stacks:** each thread has its own stack. A stack trace reflects only the sampled or inspected thread.
- **Asynchronous programming:** callbacks, coroutines, or tasks can resume on different threads. A physical call stack at one instant may not display the full logical chain of a task.

Distinguish a stack trace from raw stack memory contents. A stack trace is the tool's interpretation of call frames, not a raw dump of every byte on the stack.

## 4. Sampling Profiles

### 4.1. Sampling Mechanism

A sampling profiler records program state at periodic intervals or selected events. With CPU sampling, the tool samples the program counter (instruction pointer) and usually attempts to capture the call stack at each sample. Across many samples, the tool aggregates counts associated with each function or call branch.

Suppose a profiler takes 99 samples per second for 30 seconds, totaling roughly 2,970 samples. If a function appears in 900 samples, roughly 30% of samples hit that execution path. This is a statistical estimate of CPU time spent along that path, not an exact count of how many times the function was called.

Sampling is usually far less invasive than tracing every function call or system call, though it still carries overhead. Higher sampling rates produce more data and higher overhead. Too few samples yield noisy estimates, especially for short-lived functions or spiky workloads.

### 4.2. Collecting a CPU Profile with `perf`

You can profile a program from launch:

    perf record -F 99 -g -- ./my-app
    perf report

Or attach to a running process for 30 seconds:

    perf record -F 99 -g -p "$PID" -- sleep 30
    perf report

Where:

- **record** captures samples and writes them to a perf data file.
- **-F 99** sets sampling frequency around 99 Hz.
- **-g** records call graphs so caller frames can be inspected.
- **-p "$PID"** restricts collection to the specified PID.
- **sleep 30** defines the capture window in the attach example.

If the binary lacks frame pointers or needs an alternative unwinding strategy, try DWARF:

    perf record -F 99 --call-graph dwarf -p "$PID" -- sleep 30

The right method depends on how the binary was compiled, architecture, kernel version, and **perf** setup. Symbol resolution also depends on permissions and installed debug info packages.

### 4.3. Reading Profiles and Flame Graphs

In **perf report**, functions can be sorted by sample share to locate hot spots. Distinguish two metrics:

- **Self time:** samples attributed directly to the function itself, excluding callees.
- **Inclusive time:** total samples inside the function plus all of its descendant callees.

A function with high inclusive time may merely be a coordinator calling an expensive helper. When looking for optimization targets, inspect both self time and child branches.

Flame graphs visualize call stacks as stacked bars. Vertical height represents call stack depth; frame width represents the proportion of samples in that branch. The horizontal axis is typically sorted alphabetically or by stack grouping—**it is not a time axis**. A wide frame simply means that path accounted for more samples during the collection window.

When reading a flame graph:

1. Look for wide plateaus near the top or inside branches of interest.
2. Follow frames downward to separate coordinator wrappers from actual hot spots.
3. Compare self time and inclusive time.
4. Cross-check against workload and capture timing so you do not optimize an unrepresentative path.

### 4.4. CPU Sampling Does Not Measure Every Type of Latency

CPU sampling primarily shows where the process is executing on CPU when samples fire. If a thread is sleeping waiting for network, disk, or locks, it will not show up in an on-CPU profile for most of that wait.

Therefore:

- A CPU profile concentrated in a compute function suggests a CPU-bound workload.
- A CPU profile with no clear hot spot despite high latency suggests the program may be waiting on I/O, locks, or external resources.
- To see where threads waited, you may need system call tracing, scheduler tracing, or off-CPU profiling.
- To measure end-to-end latency, add timestamps or distributed tracing across request boundaries and dependencies.

Never conclude an application has no issues simply because no function dominates the CPU profile. The tool may be answering a different question than why latency is high.

## 5. Combining System Calls, Stacks, and Sampling Profiles

These three data sources are strongest when gathered purposefully and correlated.

| Signal | Perspective to Check | Investigation Direction |
|---|---|---|
| High CPU, one branch dominates samples | CPU profile and stacks | Identify compute-heavy function or hot loop |
| High latency, low CPU | System calls and thread states | Look for I/O, event waits, locks, or external dependencies |
| Frequent long **futex()** calls | System calls and thread stacks | Inspect locks, synchronization order, and contention points |
| Many small **read()**/**write()** calls | System calls and profile | Review batching, buffering, and processing overhead |
| Repeated opens on the same path | System calls and stacks | Find repeated lookups or uncached file opens |
| One slow system call | Syscall duration and caller stack | Identify calling thread, arguments, and waited resource |

A practical investigation flow:

1. **Define symptoms and scope.** Record PID, workload type, time window, CPU level, latency, and error rate. Pick a representative capture window.
2. **Form hypotheses.** For example: waiting on I/O, lock contention, or spending CPU decoding payloads.
3. **Trace system calls selectively.** Run **strace** on one process or a targeted set of system calls. Spot calls with notable frequency or duration.
4. **Capture stacks where explanation is needed.** When a syscall or wait stands out, inspect thread stacks to locate the application call path.
5. **Collect a CPU profile.** Run **perf** during a matching window to find CPU-consuming paths.
6. **Correlate by time and thread.** Match PID/TID, timestamps, container context, and workload. Do not combine captures from different times as if they describe the same event.
7. **Verify hypotheses.** Change one factor under control, replay an equivalent workload, and compare latency, CPU, and observed signals.

### 5.1. Example: High Latency with Low CPU

Suppose a service shows rising response latency while CPU stays low. CPU profiling shows no dominant computation function. Tracing system calls reveals threads spending significant time in **epoll_wait()** or **poll()**.

This indicates threads are spending time waiting for events, though not yet which event is slow. Next, inspect thread stacks, wait timeouts, active connection counts, and downstream service health. If the application awaits replies from another service, measure across request boundaries and network connections.

A valid intermediate conclusion is that the application is spending time waiting. There is not yet sufficient evidence to blame CPU, disk, or network before measuring those components.

### 5.2. Example: High CPU in a Call Branch

A file-processing program exhibits surging CPU. **perf report** shows many samples inside **parse_record()** and its callees. A flame graph likewise shows a wide branch rooted at the parsing function.

Stacks reveal the path from the file loop into **parse_record()**. If system call tracing shows **read()** counts did not rise proportionally, a hypothesis worth testing is parsing overhead after data is already in memory. Benchmark parsing separately and inspect algorithms, memory allocations, and string handling.

Profiles help prioritize high-CPU code paths. After optimizing, replay the same input data and compare the new profile to confirm actual cost dropped.

## 6. Environmental Factors Affecting Results

### 6.1. Processes, Threads, and Containers

A PID inside a container can differ from the PID seen from the host due to PID namespaces. Tools run on the host and inside the container can report different identifiers for the same process. When correlating data, verify host PID, container PID, and TID.

Cgroup CPU, memory, and I/O limits also shape behavior. A process may stall due to resource throttling or noisy neighbors sharing resources. Profiling only one PID can miss constraints imposed by the runtime environment.

### 6.2. Permissions and Kernel Settings

Observability tools can be restricted by user privileges, security policies, **perf_event_paranoid**, container capabilities, or kernel support. If a tool fails to capture kernel stacks or resolve symbols, check configuration and permissions before interpreting missing data.

Needing elevated privileges does not justify running everything as unrestricted root in production. Use least privilege sufficient for the question and adhere to operational policies.

### 6.3. Overhead and Privacy

Recording every system call generates huge logs and perturbs timing. Sampling profiles produce fewer events yet still consume CPU and memory. Stacks and symbols can also expose function names, internal structures, and implementation details.

When collecting in live environments:

- Scope targets by process, syscall filter, sampling rate, and duration.
- Prefer sampling or targeted event filters before turning up verbosity.
- Avoid recording buffers or arguments containing secrets.
- Restrict read access and retention for logs and profiles.
- Compare baseline metrics before enabling tools to spot observer effects.

## 7. Choosing a Technique by Question

Use these questions to pick the right tool:

- Need to know which files, network connections, or locks a process touches? Start with system call tracing.
- Need to know which function invoked a syscall or where threads are stalled? Collect stack traces.
- Need to find CPU-consuming paths in a workload? Use a sampling profiler.
- Need to diagnose high latency when CPU is low? Combine syscalls, stacks, scheduler or off-CPU tracing, and request-level tracing.
- Need selective, low-overhead tracing on high-load systems? Consider eBPF- or tracepoint-based tools after assessing kernel support, permissions, and overhead.

Do not pick a tool just because it produces lots of output. Start from the question, select the signal that answers it, and increase detail only when evidence calls for it.

## 8. Checking Understanding

An engineer observes a process and sees **strace** recording several long **futex()** calls. Meanwhile, the CPU profile shows no compute function taking many samples.

The appropriate interpretation is that the process may be spending time waiting on synchronization or another thread. Inspect thread stacks, frequency, and context of the **futex()** calls to find the call path and wait reason. The system call name alone does not prove deadlock; brief lock waits or condition waits can be normal behavior.

In another case, a CPU profile shows **compress_block()** dominating samples, while system call tracing shows few I/O operations. Prioritize investigating the compression algorithm, block size, and memory allocations. Increasing file read concurrency will not fix the hot spot revealed by the CPU profile.

Test your understanding by answering:

1. Why does a library function call not necessarily trigger a system call?
2. How does system call duration differ from CPU time?
3. What information does a stack trace provide, and what does it omit?
4. Why is a sampling profile a statistical estimate rather than an exact call counter?
5. Why can a CPU profile fail to reveal the cause of high latency?
6. When should you combine system call tracing with stack traces and sampling profiles?

Answering these questions equips you to choose the right evidence to separate compute cost, kernel interaction cost, and waiting time in a running system.
