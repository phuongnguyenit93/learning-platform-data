# Per-Thread Stack, Execution Context, and Context Switch Cost

Each Java thread needs its own execution state to know which instruction it is running, which method calls it is currently inside, and how it holds temporary values. The JVM describes that state using a program counter and a JVM stack per thread. When a thread runs native code, the runtime must also coordinate with the native stack and operating system state.

Understanding per-thread stacks helps explain why `StackOverflowError` is often tied to deep recursion, why the number of platform threads affects process memory, and why a thread dump can show whether a thread is running, waiting for a monitor, or parked. However, the JVMS stack frame is a logical model; the JIT can inline multiple methods, keep values in registers, and reconstruct frames when needed.

Context switching is a different concept. A method call creates a new frame within the same thread; a context switch occurs when the CPU or JVM scheduler switches execution to another thread. Switching has costs for saving/restoring state, scheduling, and potentially reducing cache effectiveness. With virtual threads, the JVM can also mount/unmount a lightweight thread on a carrier thread without switching the OS thread on every transition.

This lesson belongs to the **Java Threads** chapter of the `RUNTIME_JVM_RUNTIME` module. The focus is on distinguishing logical stacks from physical stacks, understanding platform/virtual threads, identifying sources of context switch overhead, and using thread dumps, JFR, and OS tools for investigation.

After this lesson, you will be able to:

- Describe the JVM stack, frame, local variables, operand stack, and PC register of each thread.
- Distinguish the logical JVM stack from the native stack and how HotSpot implements them on platform threads.
- Explain frame lifecycle, stack overflow, and thread memory budgets.
- Compare platform threads with virtual threads and the role of carrier threads.
- Distinguish method calls, thread scheduling, OS context switches, and virtual-thread mount/unmount.
- Analyze costs of save/restore, scheduling, cache/TLB, migration, and contention.
- Read thread states in thread dumps and select appropriate JFR/OS counters for diagnosis.
- Recognize oversubscription and choose a thread model suited to CPU-bound or I/O-bound workloads.

## 1. Each Thread Has Its Own Execution State

A JVM can run multiple Java threads concurrently. According to the JVMS model, each thread has private data areas, of which the most important when analyzing method calls are:

- **PC register:** represents the position of the instruction currently being executed by the thread.
- **JVM stack:** holds frames corresponding to Java method invocations.
- **Native method stack:** supports executing native methods in a manner chosen by the implementation.

Areas such as the heap and method area are shared at the JVM level, whereas stacks and PCs belong to individual threads. Therefore, two threads have separate stacks yet can still hold references to the same object on the heap.

```mermaid
flowchart TB
    subgraph JVM[Java Virtual Machine]
        H[Shared Heap]
        M[Method area and runtime metadata]
        subgraph T1[Java thread A]
            P1[PC register A]
            S1[JVM stack A: frame A1, A2]
            N1[Native execution state A]
        end
        subgraph T2[Java thread B]
            P2[PC register B]
            S2[JVM stack B: frame B1]
            N2[Native execution state B]
        end
        S1 --> H
        S2 --> H
        M --> S1
        M --> S2
    end
```

This is a logical diagram. It does not assert that every area is always a separate RAM segment or that every Java frame always corresponds to a physical block.

## 2. JVM Stack and Stack Frames

Each thread has a logical JVM stack. Every time a Java method is invoked, the JVM creates a frame for that invocation. When the method finishes normally or throws an uncaught exception outward, the frame is popped from the stack in call order.

A frame has three main components per JVMS:

1. **Local variables array:** holds parameters and local variables as slots.
2. **Operand stack:** where bytecode pushes and pops operands to perform arithmetic, access fields, and invoke methods.
3. **Reference to the run-time constant pool:** links the frame to the current class's constant pool to support linking and dynamic resolution.

Example:

```java
static int calculate(int base) {
    int doubled = base * 2;
    return doubled + 3;
}
```

When `calculate()` runs, its frame holds the state of parameter `base`, local `doubled`, the operand stack used during operations, and related runtime info. If `calculate()` calls another method, a new frame is created for that call.

### 2.1. Local Variables Array

The local variables array stores parameters and local variables by slot. For instance methods, the first slot is typically reserved for `this`; subsequent slots hold parameters. Static methods have no `this`.

Some bytecode-level details:

- Both primitives and references are represented in local variable slots.
- `long` and `double` occupy two consecutive slots in the JVMS model.
- The compiler can reuse slots for locals with non-overlapping lifetimes.
- When JIT-compiled, locals may reside in CPU registers, be recomputed, or be eliminated if no longer needed.

Therefore, a local variable in a frame diagram represents logical state, not a guarantee of a dedicated RAM cell per variable in optimized machine code.

### 2.2. Operand Stack

Bytecode is a stack-based machine: many instructions pop operands from the operand stack, perform an operation, and push the result back. For example, integer addition may use instructions like `iload`, `iadd`, and `istore`.

Inspecting bytecode:

```bash
javap -c -p Example
```

The output lets you observe load/store operations and the operand stack at the bytecode level. The JIT can translate these operations into register operations or other machine code; the operand stack does not necessarily exist as a physical stack in compiled code.

### 2.3. PC Register

Each JVM thread has a PC register according to the JVMS model. When executing a Java method, the PC represents the position of the bytecode instruction being executed or its corresponding position. When the thread executes a native method, the PC value under JVMS is undefined in the same way.

The PC register is not a Java variable that can be read directly. It is part of the execution state managed by the JVM.

### 2.4. How Are Frames Pushed and Popped?

```mermaid
sequenceDiagram
    participant A as Thread
    participant S as JVM stack
    A->>S: call main()
    S->>S: push frame main
    A->>S: main calls process()
    S->>S: push frame process
    A->>S: process calls parse()
    S->>S: push frame parse
    A->>S: parse returns
    S->>S: pop frame parse
    A->>S: process returns
    S->>S: pop frame process
```

Frames are created and destroyed according to method calls within the same thread. Pushing/popping frames is not a context switch between two threads.

## 3. Logical Stack and Physical Stack Are Not Identical

The JVMS defines how a Java program is observed abstractly. A specific JVM implementation may choose how to implement it as long as it preserves the semantics. On HotSpot, stack representation also depends on whether a method runs in the interpreter, C1, or C2.

### 3.1. Interpreter Frames and Compiled Frames

The interpreter needs to store state to execute individual bytecodes. Compiled code typically uses CPU registers, stack slots, and metadata to represent state. A compiled frame may not resemble the logical frame structure drawn in textbooks.

### 3.2. Inlining Eliminates Separate Physical Frames for Many Methods

If the JIT inlines a callee method into its caller, the callee's body can execute directly within the caller's machine code. There need not be a physical call/return and a separate native frame for the callee.

Example:

```java
static int twice(int value) {
    return value * 2;
}

static int calculate(int input) {
    return twice(input) + 1;
}
```

If `twice()` is inlined, the machine code may correspond to a multiplication and addition inside the same compiled code block. A stack trace or debugger can still display the logical `twice()` frame using compiler metadata, even though there is no independent physical call frame as in a non-inlined call.

### 3.3. Deoptimization Can Reconstruct Logical Frames

The JIT can optimize local variables, inline methods, and eliminate some objects. If an optimization assumption no longer holds, the JVM can deoptimize. The runtime uses metadata to reconstruct the required Java state, including logical frames and optimized-away local values.

This is why a thread's stack trace is not always a direct map of the native stack. It is the Java view that the JVM reconstructs at the time of observation.

## 4. JVM Stack, Native Stack, and OS Thread Stack

The terms "Java stack," "JVM stack," and "native stack" are often used interchangeably, yet they describe different layers:

| Concept | Meaning |
|---|---|
| JVM stack | Logical per-thread data area per JVMS containing Java frames. |
| Native method stack | Area supporting native method execution; organization depends on the JVM. |
| OS thread stack | Stack allocated by the OS/runtime for a native thread, containing native and runtime call state. |
| Compiled frame | Frame state of compiled machine code, which may use registers and stack slots per ABI/implementation. |

On HotSpot with platform threads, a Java thread is typically bound one-to-one with an OS thread. Java frames are managed by the runtime on the thread's execution stack according to HotSpot's implementation; native frames and Java frames can appear together in stack traces. The JVMS does not require every JVM to implement these areas as separate physical stacks.

When Java invokes JNI/native code, the thread can traverse native frames. Bugs in native libraries, stack corruption, or native recursion can affect the native stack and do not necessarily appear as a Java `StackOverflowError` in the same way.

## 5. Stack Overflow and Stack Limits

Each thread needs stack space for frames and native calls. If nested calls go too deep or the stack cannot grow further, the JVM can throw `StackOverflowError`.

Example of unbounded recursion:

```java
public class StackOverflowDemo {
    static long recurse(long value) {
        return recurse(value + 1);
    }

    public static void main(String[] args) {
        recurse(0);
    }
}
```

Running this program can terminate with `StackOverflowError`. The depth before failure is not a constant: it depends on the JDK, compiler, stack size, frame layout, architecture, and optimizations.

### 5.1. `-Xss` Adjusts Platform Thread Stack Size

On HotSpot, `-Xss` sets the stack size per platform thread per the implementation:

```bash
java -Xss1m StackOverflowDemo
```

Reducing `-Xss` can make the error happen sooner; increasing it can allow greater call depth but increases the memory budget needed for threads. Do not increase stack size just to mask an unbounded recursion bug.

`-Xss` is not an exact measure of the bytes used by every frame. The runtime may reserve and commit stack pages in its own way; some regions are only touched/committed on demand.

### 5.2. Stack Exhaustion vs. Thread Creation Failure

Two errors are easily confused:

- `StackOverflowError`: a single thread exhausted its stack during execution.
- `OutOfMemoryError: unable to create native thread` (or similar message): the JVM/OS cannot create another native thread due to resource limits, memory address space, OS limits, or native memory.

Reducing the number of platform threads, tuning stack size after measuring, checking process/container limits, and finding thread leaks are appropriate investigation steps for thread creation failures. Increasing `-Xmx` usually does not directly resolve native thread exhaustion.

## 6. Memory Budget When Creating Many Platform Threads

A platform thread typically needs a native thread and corresponding stack. If an application creates thousands of threads, total memory dedicated to stacks can be substantial even when threads are mostly idle.

Mental estimate:

\[
\text{Stack reservation budget} \approx
\text{platform thread count} \times \text{configured stack size}
\]

This is only an estimate for reserved stack space, not actual RSS. Committed memory, guard pages, native thread structures, allocator overhead, and OS address space management can make the actual figure differ.

Besides the stack, each thread also has:

- Native thread control structures and scheduler state.
- JVM thread structures, TLS, and related metadata.
- Some overhead for monitors, synchronization, or runtime bookkeeping.
- The working set of code and data accessed by the thread.

Therefore, how many threads can be created does not depend solely on the heap. An application with free heap can still fail to create additional platform threads.

### 6.1. Thread Pools Help Bound Resources

Instead of creating a new thread per request, applications typically use an executor to control worker count and queues:

```java
ExecutorService pool = Executors.newFixedThreadPool(8);
try {
    for (Task task : tasks) {
        pool.submit(() -> process(task));
    }
} finally {
    pool.shutdown();
}
```

The number of workers should be chosen based on workload type, available CPUs, I/O wait ratio, target latency, and load tolerance. A fixed pool is not always optimal, but it establishes an explicit bound instead of letting thread count grow unchecked.

## 7. Platform Threads and Virtual Threads

A Java platform thread is typically mapped one-to-one to an OS thread in common JVMs. The OS scheduler decides which thread runs on which core. Each platform thread requires a native thread stack and corresponding OS resources.

A virtual thread (standardized in Java 21) is a lightweight thread managed by the JVM. Many virtual threads can be multiplexed onto a smaller set of platform threads called **carrier threads**.

```mermaid
flowchart TB
    subgraph V[Virtual threads]
        V1[Virtual thread A]
        V2[Virtual thread B]
        V3[Virtual thread C]
        V4[Virtual thread D]
    end
    subgraph C[Carrier platform threads]
        C1[Carrier 1]
        C2[Carrier 2]
    end
    OS[OS scheduler and CPU cores]
    V1 -. mount .-> C1
    V2 -. mount .-> C2
    V3 -. mount .-> C1
    V4 -. mount .-> C2
    C1 --> OS
    C2 --> OS
```

A virtual thread is not permanently bound to one carrier throughout its lifecycle. When a virtual thread performs a parkable operation, the JVM can unmount it from the carrier so the carrier can run another virtual thread. When resuming, the virtual thread can mount onto a different carrier.

### 7.1. Virtual Thread Stacks

A virtual thread's stack is managed as stack chunks on the heap and can grow or shrink as needed. It does not require a dedicated fixed native stack like a platform thread. Therefore, do not interpret `-Xss` as a dedicated native stack size allocated per virtual thread; carrier platform threads still have their own native stacks.

This makes it possible to create large numbers of virtual threads for workloads with many I/O-waiting tasks. However, virtual threads still consume memory for stack chunks, objects, task state, and other application resources. Millions of virtual threads are not free and can still cause memory pressure if each task retains significant data.

### 7.2. Carrier Threads and Native Stacks

A carrier is the platform thread executing a virtual thread at a given moment. The carrier still needs a native stack and OS resources. The number of carriers is typically managed by the JVM according to the scheduler and runtime configuration.

A virtual thread does not occupy a carrier for its entire lifetime. When it parks properly, the carrier can be released to run other tasks. If a virtual thread performs a blocking operation that cannot unmount or pins according to runtime rules, the carrier may be held longer than expected.

### 7.3. Pinning and JDK Version Differences

In early JDK releases supporting virtual threads (especially Java 21–23), certain situations such as blocking operations inside `synchronized` or native/foreign calls could pin a virtual thread to its carrier. When that happens, the carrier is not released as in a normal park.

JDK 24 significantly improves monitor behavior so virtual threads can unmount when blocked in many `synchronized` cases; you should still check the specific JDK documentation for native/foreign calls and remaining pinning scenarios. Do not apply Java 21 pinning diagnostics verbatim to every newer release.

JFR can provide virtual-thread-related events such as start/end/pinned depending on the JDK. Check the runtime's metadata and event list before relying on specific event names.

## 8. What Is a Context Switch?

A context switch is the process where the scheduler switches a CPU from one execution context to another. For OS threads, the operating system must save the state of the thread leaving the CPU and restore the state of the next thread.

State can include:

- Program counter or instruction pointer.
- Stack pointer.
- CPU registers that must be preserved.
- Scheduling state and thread management information.
- Certain architectural state such as floating-point/vector registers or address-space context depending on the platform.

Context switches can occur when a thread voluntarily yields the CPU, blocks waiting for I/O/locks/timers, is preempted by the scheduler, or terminates. The cost depends on the CPU, OS, workload, cache locality, and whether the switch is between processes or between threads of the same process.

### 8.1. Voluntary and Involuntary Context Switches

- **Voluntary context switch:** the thread blocks or yields the CPU on its own, e.g., waiting for I/O, a monitor, a condition, or sleep.
- **Involuntary context switch:** the scheduler preempts a running thread to give CPU to another thread, e.g., time slice expiration or another higher-priority thread needing to run.

OS tools can count these two categories. High voluntary switches may reflect blocking/locks/I/O; high involuntary switches may reflect CPU contention or oversubscription. Examine workload and CPU utilization before drawing conclusions.

### 8.2. What Costs Does a Context Switch Have?

The cost typically comes from several components:

1. **Save/restore state:** saving and restoring registers, stack pointer, and scheduler state.
2. **Scheduler work:** picking the next thread, updating run queues, and accounting.
3. **Cache locality:** the new thread may need different data, losing the benefit of warm cache lines.
4. **TLB/address translation:** switching between processes or address-space contexts can affect the TLB; impact depends on CPU/OS and mechanisms like PCID/ASID.
5. **Pipeline effects:** the CPU may need to reload instruction/data working sets and recover execution cadence.
6. **Migration:** if a thread runs on a different core, cache locality may worsen and data must be fetched across the cache hierarchy/interconnect.

There is no fixed constant for context switch cost. Switching between two threads in the same process typically avoids changing address spaces as in a process switch, but still incurs scheduler, register state, and cache effects.

## 9. Distinguishing Method Calls, OS Context Switches, and Virtual-Thread Switches

These three events are fundamentally different:

| Event | What happens | Must switch OS thread? |
|---|---|---:|
| Method call | JVM creates a logical frame or jumps to compiled code within the same thread. | No |
| OS thread context switch | OS scheduler changes the thread running on a CPU. | Yes, in the sense that the executing thread on the CPU changes |
| Virtual-thread unmount/mount | JVM saves/restores a virtual-thread continuation on carrier threads. | Not necessarily; the carrier can continue running on the same OS thread |

Calling a Java method is not a context switch. `Thread.yield()` is a hint to the scheduler and does not guarantee another thread will run. `Thread.sleep()` pauses the current thread; the OS/JVM may schedule another thread. `LockSupport.park()` and wait operations can park a thread or virtual thread according to runtime capabilities.

With virtual threads, a task can yield a carrier when parked and later resume on a different carrier. This is a JVM-managed execution context switch; do not count every mount/unmount as an OS context switch.

## 10. Why Too Many Runnable Threads Degrade Performance

If the number of runnable threads is much larger than the available CPU cores, the scheduler must rotate many threads over the same resources. When this happens:

- Threads spend time waiting in the run queue instead of running.
- Context switches and scheduler overhead increase.
- Working sets of many threads compete for cache.
- Lock contention can increase as many threads compete for the same resource.
- Tail latency fluctuates due to scheduling wait times.
- CPU may stay busy while throughput fails to rise proportionally.

This is oversubscription. For CPU-bound workloads, creating more platform threads than CPUs can lower throughput. For I/O-bound workloads, having more threads than cores can be helpful because many threads spend time waiting on I/O; virtual threads help manage this model at lower per-task cost.

### 10.1. CPU-Bound Workloads

Examples: cryptographic computation, compression, image processing, or numeric calculations. Threads are frequently runnable and consume CPU. Worker counts are commonly initialized around available CPUs and then adjusted via benchmarking.

```java
int workers = Runtime.getRuntime().availableProcessors();
ExecutorService pool = Executors.newFixedThreadPool(workers);
```

This is only a starting point. CPU quotas/container limits, SMT, GC threads, and other processes can shift the optimal worker count.

### 10.2. I/O-Bound Workloads

Examples: calling HTTP services, querying databases, or reading files. Many tasks spend most of their time waiting. Virtual threads let you write blocking-style code while still multiplexing large numbers of tasks onto a group of carrier threads.

```java
try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
    for (Request request : requests) {
        executor.submit(() -> callRemoteService(request));
    }
}
```

Virtual threads do not make a CPU-bound computation run faster than the available cores. They reduce the cost of managing many waiting tasks and help scale concurrency when the bottleneck is I/O, while still requiring load limits on databases, connection pools, remote services, and memory.

## 11. Blocking, Parking, Spinning, and Lock Contention

A thread can fail to run for many reasons. How it waits affects CPU and context switching.

| Wait mechanism | General behavior | Cost/trade-off |
|---|---|---|
| Blocking I/O | Thread waits for a result from a device or network. | Can yield CPU; platform thread still holds thread resources while waiting. |
| `Thread.sleep()` | Thread pauses for the requested duration. | No exact wakeup timing guarantee; creates no happens-before. |
| `Object.wait()` | Thread releases monitor and waits for notify/timeout/interruption. | May be rescheduled upon wakeup; must recheck condition in a loop. |
| `LockSupport.park()` | Thread is parked until unpark/interrupt or another condition. | Commonly used in synchronizers and concurrent utilities. |
| Spinning | Thread repeatedly checks a condition while remaining runnable. | Avoids blocking in brief scenarios, but burns CPU and can worsen contention. |
| Monitor/lock contention | Thread waits to acquire a lock held by another thread. | Can cause blocking, parking, and context switches; inspect lock owner and critical section. |

Not all blocking operations behave the same on platform threads and virtual threads. With virtual threads, many blocking operations are integrated to unmount from the carrier; native calls or version-dependent pinning scenarios can keep the carrier occupied.

## 12. Java Thread States in Thread Dumps

`Thread.State` has these primary states:

| State | Meaning |
|---|---|
| `NEW` | Thread created, `start()` not yet called. |
| `RUNNABLE` | Thread running or ready to run; does not guarantee it is occupying a CPU at the exact dump moment. |
| `BLOCKED` | Thread waiting to acquire an intrinsic monitor (`synchronized`). |
| `WAITING` | Thread waiting indefinitely for another thread/action, e.g., untimed `join()`, `wait()`, or `park()`. |
| `TIMED_WAITING` | Thread waiting with a timeout, e.g., `sleep()`, `wait(timeout)`, or `join(timeout)`. |
| `TERMINATED` | Thread has finished. |

Java states do not map one-to-one to every kernel state. A `RUNNABLE` thread may be running or in the OS run queue. A `WAITING` thread may be parked. A thread dump is a point-in-time snapshot, so multiple dumps taken a short interval apart are needed to distinguish transient states from persistent ones.

### 12.1. Taking a Thread Dump with `jcmd`

```bash
jcmd <pid> Thread.print -l
```

Or:

```bash
jstack -l <pid>
```

A thread dump typically reports thread names, Java states, stack traces, monitors/synchronizers held or awaited, and other runtime details. Exact syntax/details may vary by JDK; check `jcmd <pid> help Thread.print` if needed.

### 12.2. Reading Thread Dumps by Group

When the application is slow, group threads:

- Many `RUNNABLE` threads in the same CPU-heavy method: check CPU usage and execution samples.
- Many `BLOCKED` threads waiting on the same monitor: locate the lock-holding thread and critical section.
- Many `WAITING` threads at a queue/park: may be idle workers waiting for tasks; not automatically an error.
- Many `TIMED_WAITING` threads in sleep/polling: check polling intervals and potential latency impact.
- Many native threads waiting on I/O: check network/database/file latency and native stacks.

Do not conclude deadlock solely from seeing `BLOCKED` threads. Look for lock dependency cycles or the JVM's deadlock report section.

## 13. Measuring Context Switching and Thread Activity

There is no single standard Java API providing full OS context switch counts per Java thread across all JVMs. You must combine Java diagnostics with operating system tools.

### 13.1. Linux

`pidstat` can show voluntary/involuntary context switches per process:

```bash
pidstat -w -p <pid> 1
```

You can inspect counters in `/proc`:

```bash
grep -E 'voluntary_ctxt_switches|nonvoluntary_ctxt_switches' /proc/<pid>/status
```

To count context switches and CPU migrations over a measurement window:

```bash
perf stat -e context-switches,cpu-migrations -p <pid>
```

To stop the measurement, press Ctrl+C after the desired interval. Commands depend on the Linux distribution, kernel, perf permissions, and installed tools. Process-level counters do not themselves pinpoint which Java method causes switches; correlate with JFR and thread dumps.

### 13.2. Windows

On Windows, Performance Monitor can track counters such as:

- `Process\Thread Count` for the process's thread count.
- `Process\% Processor Time` for the process's CPU utilization.
- `Thread\Context Switches/sec` for context switch rate at the thread instance level.
- `System\Context Switches/sec` for system-wide activity.

Select the right process/thread instance and record over the same window as JFR. Counter names may be localized according to the Windows locale.

### 13.3. Java Flight Recorder

JFR can provide useful events:

| Event | Question it helps answer |
|---|---|
| `jdk.ThreadStart` / `jdk.ThreadEnd` | When were threads created/terminated? |
| `jdk.ThreadPark` | Where and for how long were threads parked? |
| `jdk.JavaMonitorEnter` | Where did threads wait for intrinsic monitors? |
| `jdk.ThreadSleep` | Over what periods did threads sleep? |
| `jdk.ExecutionSample` | Which stacks were threads typically executing when sampled? |
| `jdk.CPULoad` / `jdk.ThreadCPULoad` | How did process/thread CPU load change if provided by the runtime? |
| Virtual-thread events | Track start/end/pinning or scheduler behavior if supported by the JDK. |

Event names, fields, and default thresholds depend on the JDK/recording profile. Use `jfr metadata` and `jfr summary` to confirm which events are present in the recording.

Capture a recording:

```bash
jcmd <pid> JFR.start name=thread-study settings=profile duration=60s filename=thread-study.jfr
```

View summary:

```bash
jfr summary thread-study.jfr
```

Print relevant events if present:

```bash
jfr print --events jdk.ThreadPark,jdk.JavaMonitorEnter,jdk.ThreadSleep,jdk.ExecutionSample thread-study.jfr
```

JFR is not a complete OS context switch counter. Use JFR to pinpoint Java-level blocking/parking and use OS counters to measure scheduling activity.

## 14. Workflow for Investigating Context-Switch Overhead

When suspecting performance loss due to too many threads or context switches:

1. **Record a baseline:** thread count, CPU usage, throughput, latency, and context switch counts within the same window.
2. **Capture multiple thread dumps:** identify runnable, blocked, waiting threads, and recurring stacks.
3. **Collect JFR:** look for parks, monitor contention, sleeps, execution samples, and thread start/end.
4. **Measure OS counters:** distinguish voluntary/involuntary switches and CPU migrations.
5. **Check for oversubscription:** compare runnable workers against available CPU quotas/cores.
6. **Find lock contention:** identify lock owners, critical section length, and contention frequency.
7. **Classify the workload:** CPU-bound, I/O-bound, or mixed; compare wait time vs. execution time.
8. **Try small changes:** bound workers, replace polling with blocking queues, shorten critical sections, or use virtual threads for suitable I/O tasks.
9. **Re-measure the same workload:** compare throughput, p95/p99 latency, CPU, context switches, and memory.

Some signs and hypotheses:

| Sign | Hypothesis to check |
|---|---|
| Sharp rise in context switches, high CPU, flat throughput | Too many runnable threads/oversubscription or lock contention. |
| High voluntary switches, low CPU | Many threads waiting on I/O, locks, queues, or timers; may be normal. |
| High involuntary switches | Increasing CPU competition, time slicing, or scheduler preemption. |
| Many `BLOCKED` threads on the same monitor | Long critical section or hot shared lock. |
| Continuously rising thread count | Thread leak, thread-per-request creation, or unbounded executor. |
| Many virtual threads but few active carriers | Most tasks may be waiting; check I/O and queues, not just total thread count. |
| Carriers held in native/`synchronized` blocking | Check pinning and behavior for the JDK version. |

These signs only generate hypotheses. A high context switch count does not itself prove it is the bottleneck; inspect CPU, latency, throughput, and stack evidence.

## 15. Lab: Comparing Platform Threads and Virtual Threads

The goal is to observe differences among task count, underlying thread count, wait time, and context-switch activity. This lab uses Java 21 or later for standard virtual threads.

### 15.1. Create a Simulated I/O-Wait Workload

```java
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;

public class ThreadModelDemo {
    static void handle(int id) {
        try {
            Thread.sleep(5_000 + (id % 3));
        } catch (InterruptedException e) {
            Thread.currentThread().interrupt();
        }
    }

    static void runPlatform(int tasks) throws InterruptedException {
        try (ExecutorService executor = Executors.newFixedThreadPool(100)) {
            for (int i = 0; i < tasks; i++) {
                int id = i;
                executor.submit(() -> handle(id));
            }
        }
    }

    static void runVirtual(int tasks) throws InterruptedException {
        try (ExecutorService executor = Executors.newVirtualThreadPerTaskExecutor()) {
            for (int i = 0; i < tasks; i++) {
                int id = i;
                executor.submit(() -> handle(id));
            }
        }
    }

    public static void main(String[] args) throws InterruptedException {
        int tasks = 300;
        runPlatform(tasks);
        runVirtual(tasks);
    }
}
```

This is a simulated sleep workload, not a real I/O benchmark. With 300 tasks, the platform pool of 100 workers requires multiple execution waves; the virtual-thread executor creates one virtual thread per task. The wait duration is long enough to attach and capture thread dumps in each phase. The aim is to observe task and thread counts; in real runs, limit load and avoid creating excessive tasks retaining memory.

### 15.2. Observe Thread Count and Stacks

While the program runs, find the PID and use:

```bash
jcmd <pid> Thread.print -l
```

Record the number of platform threads, carrier threads, and virtual threads displayed by the runtime. How thread dumps present virtual threads varies by JDK; verify support in the version you use.

### 15.3. Measure OS Context Switches

On Linux, use `pidstat -w -p <pid> 1` or `perf stat` in the same workload window. On Windows, use Performance Monitor. Compare the platform pool against the virtual thread executor while keeping task count, wait duration, and system resources constant.

### 15.4. Try a CPU-Bound Workload

Replace `Thread.sleep(5_000 + (id % 3))` in `handle()` with a CPU calculation whose result is used. Compare throughput when worker count is near available CPUs versus when creating significantly more workers.

Virtual threads do not create extra CPU cores. For CPU-bound workloads, too many runnable virtual threads still contend for carrier threads and CPUs; the main advantage of virtual threads lies in managing many tasks with waiting time.

### 15.5. Results Table to Record

| Metric | Platform thread pool | Virtual thread per task |
|---|---|---|
| Completed tasks | Measure actually | Measure actually |
| Peak platform/carrier threads | Measure via thread dump/JMX | Measure via thread dump/JMX |
| Total displayed Java threads | Record per runtime | Record per runtime |
| Context switches/sec | Measure via OS tool | Measure via OS tool |
| CPU utilization | Measure via OS/JFR | Measure via OS/JFR |
| p95/p99 latency | Measure from workload | Measure from workload |
| Memory footprint | Measure heap/native/thread count | Measure heap/native/thread count |

Do not infer that virtual threads are always faster from a single run. Results depend on workload, JDK, scheduler, I/O provider, memory footprint, and external service limits.

## 16. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| Every method call is a context switch. | A method call creates a frame in the same thread; a context switch changes the execution context running on the CPU. |
| The JVM stack is always a RAM region independent from the OS stack. | JVMS describes a logical stack; HotSpot's platform thread implementation can use the native thread stack for Java/native frames. |
| Every local variable always has a physical stack slot. | The JIT can keep locals in registers, inline methods, or eliminate variables. |
| `RUNNABLE` means the thread is occupying a CPU. | It may be running or ready to run; thread dumps do not show exact OS scheduler state. |
| `-Xss` is the total memory limit of the process. | It configures the per-platform-thread stack size in the JVM; there are many other native memory sources. |
| Increasing `-Xss` always fixes `StackOverflowError`. | It can allow deeper call stacks but increases memory; fix recursion or unreasonable frame growth instead. |
| Virtual threads have a fixed native stack like platform threads. | Virtual thread stack chunks are managed on the heap; carriers remain platform threads with native stacks. |
| Every virtual-thread mount/unmount is an OS context switch. | The JVM can switch virtual threads on the same carrier without switching OS threads. |
| Virtual threads make CPU-bound code faster. | They help scale many waiting tasks; CPU-bound throughput remains bounded by cores and carrier scheduling. |
| High context switch count is always the root cause. | It is a signal; correlate with CPU, latency, locks, blocking, and workload. |
| `Thread.sleep()` establishes happens-before. | Sleep creates no happens-before relationship; it only pauses the thread. |

## 17. Thread Design and Diagnostic Checklist

When choosing a thread model or investigating performance, check:

1. Is the workload primarily CPU-bound, I/O-bound, or mixed?
2. Are platform threads being created unboundedly?
3. Are `-Xss` and native memory budgets suitable for the thread count?
4. Do stack traces show deep recursion or abnormal native recursion?
5. Are many threads contending on the same monitor/lock or queue?
6. Have multiple thread dumps been captured to identify persistent states?
7. Does JFR capture necessary park, monitor enter, execution sample, and thread lifecycle events?
8. What do OS counters show for voluntary/involuntary context switches and CPU migrations?
9. If using virtual threads, is there carrier pinning or blocking operations that cannot unmount?
10. After changing worker count or thread model, did throughput, p95/p99, CPU, and memory improve?

## 18. Self-Check

**Scenario 1:** One thread calls `calculate()`, and `calculate()` calls `parse()`. Does a context switch occur?

**Hint:** Not necessarily. The JVM creates frames for calls within the same thread; a context switch only happens if the scheduler switches the CPU to another execution context.

**Scenario 2:** A thread dump shows a thread in the `RUNNABLE` state. Can we conclude it is running on a core?

**Hint:** No. `RUNNABLE` includes both running and ready to run; additional OS scheduling/CPU evidence is needed.

**Scenario 3:** An application has 3,000 platform threads with `-Xss1m`, yet the heap is only 40% used. Why might it still fail to create more threads?

**Hint:** Each platform thread requires a native thread/stack and OS resources. Native memory, address space, process limits, or container limits can be exhausted before the heap.

**Scenario 4:** A virtual thread is parked while waiting on a socket. What can happen to its carrier?

**Hint:** If the operation supports unmounting in the runtime, the virtual thread can yield the carrier so the carrier runs another virtual thread.

**Scenario 5:** A CPU-bound application increases workers from 8 to 200 and throughput drops. Which hypotheses should be checked?

**Hint:** Oversubscription, context switching, cache contention, lock contention, and available CPU cores/quotas.

**Scenario 6:** `StackOverflowError` occurs in a recursive method. Should you only increase `-Xss`?

**Hint:** First check termination conditions and recursion depth. Increasing stack size is only appropriate if the depth is valid and the memory budget allows it.

**Scenario 7:** OS context-switch counters increase, yet JFR shows few `ThreadPark` events. Does that prove JFR is wrong?

**Hint:** No. OS counters count scheduling switches at the operating system level; JFR records Java-level events per profile and may not reflect every preemption.

## Conclusion

Each thread has its own execution state consisting of a PC and a logical JVM stack with frames for method calls. How HotSpot represents frames varies between interpreted and compiled code; inlining and deoptimization mean a Java stack trace is not a direct copy of the native stack. Platform threads typically map to OS threads and require native stacks, whereas virtual threads use heap-based stack chunks and are multiplexed onto carrier threads. OS context switches incur costs for saving/restoring state, scheduling, and cache locality; virtual-thread mount/unmount is a different JVM mechanism and does not always switch OS threads. To reduce overhead, identify your workload, avoid oversubscription, bound thread resources, shorten contention, and correlate thread dumps/JFR with OS counters and application metrics.
