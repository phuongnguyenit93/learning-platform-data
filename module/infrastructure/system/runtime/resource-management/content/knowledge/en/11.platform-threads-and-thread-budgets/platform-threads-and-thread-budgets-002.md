# Per-Thread Stack Cost and Native Resources

A platform thread in Java is not just a `Thread` object on the heap. On common JVMs, each platform thread is typically bound to an operating system native thread. That native thread needs its own stack, management structures in the runtime and kernel, thread-local storage, scheduler state, and auxiliary resources. When an application creates thousands of threads, costs can rise substantially even while heap used remains low.

A thread's stack typically reserves a virtual address region according to its configured size, but not all of that region is always resident in RAM. Touched stack pages, native metadata, guard pages, kernel structures, and runtime regions determine the actual total cost. Therefore, you cannot simply multiply thread count by `-Xss` and treat the result as exact RSS.

This lesson explains platform thread costs, how to measure stack reservation and native memory, thread creation limits on Linux/containers, how to set thread budgets, and how virtual threads differ.

Within the scope of **RUNTIME_RESOURCE_MANAGEMENT**, the goal is to control thread counts and associated memory, avoid exhausting native memory or PID limits, and choose concurrency aligned with CPU, I/O, and other resource pools.

## Learning Objectives

After this lesson, learners can:

- Distinguish between Java `Thread`, platform thread, and native OS thread.
- Explain stack reservation, committed stack, and resident stack pages.
- Identify other native/kernel components per thread beyond the stack.
- Estimate stack budget from platform thread count and `-Xss`.
- Measure thread count, native memory, and RSS using JVM/Linux/cgroup tools.
- Diagnose native thread creation failures and PID limits.
- Design bounded thread pools, queues, and concurrency budgets.
- Compare platform thread costs with virtual threads.
- Detect thread leaks and assess `ThreadLocal` impact.

## 1. Java Threads and Native Threads

Java provides the `java.lang.Thread` abstraction, while mapping down to the operating system depends on thread type and JVM.

### 1.1. Platform Threads

Platform threads are Java's traditional threads. On HotSpot/Linux, one platform thread usually maps one-to-one to a native thread managed by the operating system. When a platform thread runs, the OS scheduler schedules the native thread onto a CPU.

A platform thread typically has:

- A Java `Thread` object and related metadata on the heap.
- A native thread handle and management structures inside the JVM.
- A native stack for Java/JNI/native calls.
- Thread-local storage and runtime data.
- Kernel task/thread structures, scheduling state, and accounting.
- Stack guard pages or protection regions depending on implementation.

Not every component above has a fixed size. Costs vary by OS, architecture, JVM, JDK, native libraries, stack size, and the number of pages actually touched.

### 1.2. A Java Object Is Not the Whole Thread

The `Thread` object resides on the Java heap but is only a representation of the thread. When `start()` is called, the JVM and OS must create a native execution context. Consequently:

- The heap may still have plenty of room while native thread creation still fails.
- GC cannot replace thread termination and release of native resources.
- Retaining a reference to a `Thread` object and keeping a native thread running are two different problems.
- A terminated thread may still have its Java object referenced, while its stack/native execution resources are released according to the runtime lifecycle.

### 1.3. Virtual Threads

Virtual threads are lightweight thread abstractions scheduled by the JVM over a group of carrier platform threads. Many virtual threads can take turns running on a small number of native threads.

A virtual thread does not need its own native OS thread and full native stack for its entire lifetime. Its continuation stack is stored in heap chunks and can grow/shrink on demand. When a virtual thread parks at an operation supporting unmounting, the carrier thread can be used to run another virtual thread.

Virtual threads change the per-thread cost model, but do not eliminate the cost of per-task retained data, `ThreadLocal`, sockets, file descriptors, connection leases, or running native operations.

## 2. Platform Thread Stacks

Each platform thread needs a stack region to store method frames, local variables, return information, parameters, and data for native calls. Stacks are typically allocated to grow within a bounded region.

### 2.1. Stack Size and `-Xss`

On HotSpot, the `-Xss` option configures the stack size for Java threads. For example:

~~~shell
java -Xss1m -jar service.jar
~~~

This command illustrates configuring a nominal 1 MiB stack per Java platform thread on supported environments. Default values depend on platform/JVM; check the documentation and actual configuration of the running JDK.

Too small a stack can cause `StackOverflowError`, especially with deep call stacks, recursion, or substantial native frames. Too large a stack increases the virtual address space reserved per thread and can lower the achievable thread limit.

Do not reduce `-Xss` merely to increase thread count without testing call depth, libraries, JNI, and rare call paths. A proper stack configuration must satisfy real workloads with headroom.

### 2.2. Reserved, Committed, and Resident Stack

Three concepts must be kept separate:

- **Reserved stack:** the virtual address region set aside for the stack according to configured size and implementation.
- **Committed stack:** the portion of the stack region that the runtime/OS has made ready for use under memory management mechanisms.
- **Resident stack:** the stack pages currently residing in RAM.

A thread can reserve a large stack region yet touch only a small fraction. Demand paging keeps RSS typically lower than total stack reservation. As call depth increases, the thread touches additional pages and resident memory can grow.

Guard pages are used to detect or prevent stack overflow. Guard pages are generally not usable resident stack data; do not add them as active stack capacity.

### 2.3. Reservation Estimation Formula

Rough estimate of total stack reservation for `N` platform threads:

**Stack reservation ≈ N × configured stack size**

For example, with 800 platform threads and a nominal stack size of 1 MiB:

800 × 1 MiB = **800 MiB virtual address reservation**.

This is a stack address region estimate, not 800 MiB of RSS. Actual stack RSS depends on how many pages each thread has touched, stack growth, OS/JVM implementation, and thread activity.

Reducing stack size to 512 KiB lowers the nominal modeled reservation to roughly 400 MiB. However, that change is safe only when every call path still fits within the new stack limit.

### 2.4. Resident Stack Is Not the Same as Reservation

Suppose 800 threads each reserve 1 MiB, but each thread touches an average of 96 KiB of stack pages. Estimated resident stack is roughly:

800 × 96 KiB = **75 MiB**.

Actual numbers can differ due to page granularity, guard pages, native frames, stack growth, and kernel reporting. This example only illustrates why multiplying `-Xss` cannot predict RSS.

## 3. Other Native Resources per Platform Thread

The stack is the most visible component, though not the only cost.

| Component | Role | Memory impact |
|---|---|---|
| Native thread structure | Thread representation in JVM/OS | Native memory and kernel memory |
| Thread-local storage | Per-native-thread data storage | Metadata and thread-attached values |
| JVM thread metadata | State, runtime links, monitors, and internal data | Native memory/heap depending on component |
| Kernel task structure | Scheduling, accounting, signals, and OS state | Kernel memory |
| Stack mapping | Stack for Java/native frames | Virtual reservation and resident pages |
| Guard pages | Stack overflow detection | Protected address region |
| Per-thread buffers | Buffers attached to threads by libraries or runtime | Native or heap memory |

There is no single fixed byte count applicable to every thread. For instance, threads running TLS/network, JDBC drivers, or native libraries may hold additional buffers and `ThreadLocal`s; an idle worker thread may hold less data yet still retain its stack and native structures.

### 3.1. `ThreadLocal` and Per-Thread Data

`ThreadLocal` stores values bound to a thread. In a platform thread pool, values can persist for the entire worker lifetime, including across requests. If values hold large buffers, security contexts, or object graphs, every worker can retain a copy.

For example, 500 workers each holding a 256 KiB buffer retain roughly:

500 × 256 KiB = **125 MiB**.

This covers only the value memory, excluding map, key, and thread overhead. Remove or replace `ThreadLocal` values at the appropriate lifecycle boundary, especially in thread pools shared across requests.

### 3.2. Native Libraries and JNI

Native code can allocate additional buffers, handles, TLS state, or per-thread structures. Some libraries require attaching native threads to the JVM; the attach/detach lifecycle must be managed properly. Threads created by native code must not neglect detaching upon termination per JNI contract.

Native allocations do not necessarily appear on the Java heap or get fully tracked by NMT. When RSS rises while heap stays stable, correlate with OS metrics and appropriate native profilers.

### 3.3. Kernel Memory and PID Accounting

Each native thread is typically managed by the kernel as a task with a PID/TID and scheduling state. The kernel needs memory for task metadata, kernel stack/structures, and accounting. These costs do not reside in the Java heap; a portion may be charged to cgroup memory depending on kernel/configuration.

Thread counts also consume the PID/task budget. Thus, thread limits can stem from cgroup `pids.max` or OS limits before the container runs out of heap.

## 4. Memory Budgeting by Platform Thread Count

Two separate budgets must be maintained because virtual reservation and resident memory are different views and must not be added into one total:

**Virtual address budget ≈ N × stack reservation per platform thread + other virtual mappings**

**Resident memory budget ≈ Σ resident stack pages + native per-thread structures + per-thread data + charged kernel memory**

The virtual address budget helps predict address space pressure and certain mapping limits. The resident memory budget is closer to actual RAM and container charges; measure it rather than assuming a universal coefficient. Stack pages can appear in both reservation and resident views, so do not add those two quantities together.

### 4.1. Budget Example

Suppose a service has:

- 600 platform threads.
- Configured stack size of 1 MiB.
- Measured average resident stack of roughly 120 KiB/thread.
- Average `ThreadLocal`/buffers and auxiliary data of 80 KiB/thread.

Estimates:

| Item | Calculation | Size |
|---|---:|---:|
| Stack reservation | 600 × 1 MiB | 600 MiB virtual |
| Resident stack | 600 × 120 KiB | 70.3 MiB |
| Per-thread data | 600 × 80 KiB | 46.9 MiB |

Beyond these items, there are native thread structures, kernel memory, JVM metadata, and unmodeled buffers. This table is not a formula for deriving exact RSS; use it to form hypotheses and then verify with NMT and OS tools.

### 4.2. Thread Budget Must Fit Within Container Budget

The container memory budget must account for:

- Java heap.
- Metaspace and code cache.
- Platform thread stacks and native thread overhead.
- Direct buffers and JNI/native allocations.
- GC/JIT/runtime structures.
- File-backed pages, page cache, and charged kernel memory.
- Sidecars/auxiliary processes.
- Headroom for bursts, rollouts, and traffic variation.

Increasing `-Xss`, thread count, or `ThreadLocal` footprint can push a container to its memory limit even if heap does not change. Measure `memory.current`/RSS alongside thread metrics.

## 5. Thread Creation Limits on Linux and Containers

Creating a native thread requires both memory resources and OS quotas. When hitting a limit, `Thread.start()` can fail even when the Java heap still has ample space.

### 5.1. Common Errors

Symptoms can include:

- `java.lang.OutOfMemoryError: unable to create native thread`.
- JVM logs showing `pthread_create` errors or system errors such as `EAGAIN`.
- Thread pools failing to create new workers.
- Processes failing to spawn tasks/threads even when CPU is low.

`EAGAIN` may relate to per-user process/thread limits, PID limits, system limits, or insufficient resources to allocate stacks/native structures. Do not conclude the root cause from the Java message alone.

### 5.2. Operating System Limits

Linux limits to inspect:

- `RLIMIT_NPROC`, commonly viewed via `ulimit -u`, limiting per-user processes/tasks per system policy.
- `RLIMIT_AS`, commonly viewed via `ulimit -v`, limiting process virtual address space on systems enforcing this limit; new stack reservations can fail even when RSS is low.
- `/proc/sys/kernel/threads-max`, limiting total threads on the host.
- `pid_max`, the available PID space.
- Container resource and memory limits.
- Capacity to allocate stack/native memory.

Exact names and behavior depend on kernel, namespaces, and system configuration.

### 5.3. Cgroup PID Controller

In cgroup v2:

- `pids.current` shows the current number of tasks accounted in the cgroup.
- `pids.max` sets the maximum task limit; the value `max` indicates unlimited at that level.
- `pids.events` can show how many fork/thread creations were rejected due to the PID limit.

Example:

~~~shell
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max
cat /sys/fs/cgroup/pids.events
~~~

Actual paths may be nested by pod/container. With cgroup v1, the PID controller has different paths and mount layout.

### 5.4. Process Thread Count

On Linux, you can check:

~~~shell
grep Threads /proc/PID/status
ls /proc/PID/task
ps -o pid,nlwp,cmd -p PID
~~~

`Threads`/`NLWP` indicates the process thread count at the time of sampling. `/proc/PID/task` contains a directory per TID. These counts include JVM internal threads and native threads inside the process, not just application-created worker threads.

## 6. Measuring Stack and Native Thread Memory

Metrics from both the JVM and OS must be combined. No single source covers every component.

### 6.1. `ThreadMXBean`

`java.lang.management.ThreadMXBean` provides metrics such as:

- `getThreadCount()`: number of live platform threads managed by the MXBean.
- `getPeakThreadCount()`: highest live thread count since JVM startup or peak reset.
- `getTotalStartedThreadCount()`: cumulative number of platform threads created.
- `getDaemonThreadCount()`: number of live daemon threads.

These metrics help detect rising thread counts and thread creation churn. Traditional `ThreadMXBean` is not a tool for counting all virtual threads; use tools matching the JDK and thread type under investigation.

### 6.2. Native Memory Tracking

HotSpot Native Memory Tracking (NMT) can track several native regions of the JVM, including `Thread` and `Thread Stack`. Enable at startup:

~~~shell
-XX:NativeMemoryTracking=summary
~~~

Then:

~~~shell
jcmd PID VM.native_memory summary scale=MB
~~~

If greater detail is needed, enable `detail` from startup and run `VM.native_memory detail`. NMT incurs overhead and only tracks HotSpot-instrumented regions; it is not a complete measurement of all native libraries or kernel memory.

Read both reserved and committed values for `Thread`/`Thread Stack` if the JVM version provides them. Reserved reflects the region held for thread stacks; committed reflects what the runtime reports as committed. Neither value equals RSS.

You can capture a baseline and then compare:

~~~shell
jcmd PID VM.native_memory baseline
jcmd PID VM.native_memory summary.diff scale=MB
~~~

Comparing before and after increasing load or spawning workers shows how much the `Thread Stack` category grows.

### 6.3. `/proc` and `smaps`

Useful Linux commands:

~~~shell
grep -E 'Threads|VmSize|VmRSS|VmHWM' /proc/PID/status
cat /proc/PID/smaps_rollup
pmap -x PID
~~~

`smaps_rollup` and `smaps` show RSS/PSS, anonymous/file-backed pages, and mappings. Stack mappings may appear as `[stack]` or per-TID mappings depending on the kernel; do not rely on a single label to locate all stacks.

### 6.4. Thread Dumps

Thread dumps identify which threads are running, waiting, blocked, or repeating the same stacks. They do not directly measure resident stack bytes. Combine thread dumps with NMT, `/proc`, thread counts, and heap/native metrics to connect behavior with memory cost.

## 7. Thread Pools and Concurrency Budgets

Unbounded thread creation per request or per task can cause thread count, stack reservation, and native memory to grow with load. Thread pools help control worker count, but are effective only when queues and admission are also bounded.

### 7.1. Pool Size Is Not Queue Size

An executor has:

- A maximum number of workers.
- A queue holding waiting tasks.
- A rejection or backpressure policy.
- A shutdown policy and termination wait duration.

Limiting workers controls active platform threads. The queue can still retain object graphs for thousands of tasks, request contexts, and payloads; therefore, queues must be bounded by item count and by bytes if payload sizes vary widely.

### 7.2. Avoiding Unbounded Queues

`Executors.newFixedThreadPool()` uses an unbounded queue. If arrival rate exceeds throughput, the queue can grow indefinitely, retaining objects and increasing latency/memory even while worker count stays constant.

For workloads that can overload, consider `ThreadPoolExecutor` with a bounded queue and an appropriate rejection policy:

~~~java
int workers = 32;
int queueCapacity = 500;

ThreadPoolExecutor executor = new ThreadPoolExecutor(
        workers,
        workers,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(queueCapacity),
        new ThreadPoolExecutor.AbortPolicy());
~~~

This is an example configuration, not a recommended number for every service. Choose worker count from the CPU/I/O profile and queue capacity from memory budget, latency SLO, and burst absorption requirements. Rejections must be handled at the application layer, such as returning an overload error, retrying with backoff, or applying backpressure.

### 7.3. Sizing by Workload Type

For CPU-bound workloads, increasing workers far beyond available CPUs typically only increases context switching and contention. Start near the available core count, then benchmark with realistic workloads.

For I/O-bound workloads, more workers than cores may be needed because some threads wait on I/O. However, practical limits still depend on:

- Connection pools and DB limits.
- Socket/file descriptor counts.
- Remote API rate limits.
- Memory retained per request.
- Timeouts and resource hold durations.
- Queueing delay and latency SLOs.

Do not raise thread count to mask a slow dependency or an exhausted pool. Many waiting threads can inflate stack/native memory without increasing throughput.

### 7.4. A Unified Concurrency Budget

The thread budget should be coordinated with other pools:

- Worker threads.
- DB connections.
- HTTP client connections.
- File/socket descriptors.
- Semaphores limiting expensive resources.
- Queues and pending batches.

If 200 concurrent workers all need a DB connection while the pool only has 30 connections, most workers wait for connections while holding stacks and request contexts. Concurrency can be capped at a semaphore or processing restructured so threads/resources are not held longer than needed.

## 8. How Do Virtual Threads Change Costs?

Virtual threads, standardized in Java 21, allow creating many logical threads without creating a native thread for each logical thread.

### 8.1. Stack Chunks on the Heap

A virtual thread's stack is represented as continuation stack chunks on the Java heap. They can grow with call stack depth and are collected when the virtual thread finishes, provided no references retain them.

Thus, virtual threads reduce native stack reservation per logical thread. However, stack chunks still consume heap; if hundreds of thousands of virtual threads simultaneously hold contexts, payloads, or deep stacks, heap and GC still experience pressure.

### 8.2. Carrier Threads

When running, a virtual thread mounts onto a carrier platform thread. The scheduler uses a pool of carriers to execute many virtual threads. When a virtual thread parks on an operation supporting unmount, the carrier can run another virtual thread.

Carriers still create native threads, stacks, and native overhead. Virtual threads reduce the number of native threads needed relative to concurrent tasks, but do not reduce the carrier count to zero.

### 8.3. Pinning

Certain operations can keep a virtual thread occupying its carrier instead of unmounting while waiting. This situation is commonly called pinning.

- On JDKs prior to 24, waiting while holding an intrinsic monitor in certain `synchronized` paths could pin the carrier.
- Starting in JDK 24, JEP 491 changes how the JVM manages monitors to eliminate most pinning caused by `synchronized`.
- Native/foreign calls or specific runtime cases can still hold a carrier; check the JDK and profiler in use.

When virtual threads fail to improve throughput as expected, inspect pinned-thread events, carrier busy time, blocking native calls, and scheduler parallelism. Do not apply pinning advice from one JDK version blindly across all versions.

### 8.4. Do Not Pool Virtual Threads Like Platform Thread Pools

Virtual threads are designed to be created per task and terminate when the task completes. Pooling to reuse virtual threads is generally unnecessary. Limit scarce resources using semaphores, connection pools, or rate limiters instead of fixing the number of virtual threads.

Example:

~~~java
Semaphore permits = new Semaphore(40);

void callLimitedService(Request request) throws InterruptedException {
    permits.acquire();
    try {
        invokeRemoteService(request);
    } finally {
        permits.release();
    }
}
~~~

The semaphore caps concurrent calls to the dependency at 40, even though the application may create many more virtual threads. The value should be based on dependency capacity and latency budget.

### 8.5. `ThreadLocal` with Virtual Threads

Per-virtual-thread `ThreadLocal` values can inflate heap if concurrent virtual threads are numerous or values retain large object graphs. Do not copy a `ThreadLocal` caching design straight from a platform thread pool to virtual threads without re-evaluating its lifecycle.

Per-request data can be passed explicitly via parameters or appropriate scoped contexts. If `ThreadLocal` is used, clear values on completion and avoid storing large buffers or long-lived objects.

## 9. Detecting Thread Leaks and Thread Churn

A thread leak occurs when an application creates threads without terminating them on time, or spawns new workers/loops without lifecycle management. Thread churn is creating and terminating threads continuously at high frequency.

### 9.1. Signs of a Thread Leak

- Thread count rises over time and does not drop after load subsides.
- Many threads share identical names or stacks without a business reason.
- Abnormal growth in daemon/non-daemon thread counts.
- Increasing NMT `Thread Stack` reservation.
- RSS or `VmSize` rising alongside thread count.
- Process approaching `pids.max` or `RLIMIT_NPROC`.

### 9.2. Signs of Thread Churn

- `getTotalStartedThreadCount()` rises rapidly.
- Instantaneous thread count may look stable while significant CPU is spent on creation/teardown.
- Logs or profilers show threads created per request.
- NMT and RSS may fluctuate with bursts.

### 9.3. Investigation Procedure

1. Record current, peak, and total started thread counts.
2. Take thread dumps at multiple points in time to compare names, states, and stacks.
3. Check whether executors, schedulers, timers, and thread factories are creating threads repeatedly.
4. Check whether threads are blocked indefinitely, waiting on queues, or holding locks.
5. Correlate NMT `Thread`/`Thread Stack` with process RSS/PSS.
6. Check `ThreadLocal`, native attach/detach, and library lifecycles.
7. Verify thread count stabilizes after load drops or service shutdown.

## 10. Common Design Mistakes

- **Creating unbounded platform threads per request:** stack reservations, native metadata, and PIDs grow with load.
- **Assuming `-Xss` equals per-thread RSS:** stacks may be only partially resident.
- **Reducing `-Xss` without testing:** can cause `StackOverflowError` on deep call paths.
- **Looking only at the heap:** ignoring native stacks, kernel memory, and PID quotas.
- **Increasing thread pools to raise throughput:** CPU-bound work may only increase context switching.
- **Using unbounded queues:** worker count stays flat while the queue retains unbounded object graphs.
- **Retaining `ThreadLocal` across requests:** old buffers or contexts stay in workers longer than intended.
- **Failing to shut down executors:** workers and native threads survive after the owning component finishes.
- **Using virtual threads without dependency limits:** concurrent DB/remote calls can exceed capacity.
- **Retaining large objects per virtual thread:** native stack shrinks while heap retention still grows.
- **Ignoring native/foreign calls:** virtual threads may hold carriers while waiting.
- **Equating `ThreadMXBean` count with all thread types:** tooling must match platform vs. virtual threads.

## 11. Thread Budget Construction Process

**1. Enumerate thread sources.** List worker pools, schedulers, HTTP servers, clients, GC/JIT, agents, and native libraries.

**2. Classify threads.** Separate platform threads, virtual threads, carrier threads, and native threads created outside Java.

**3. Measure baseline.** Collect current/peak/total thread counts, `-Xss`, NMT `Thread`/`Thread Stack`, RSS/PSS, and cgroup PID/memory metrics.

**4. Determine required concurrency.** Base this on CPU-bound/I/O-bound profiles, dependency capacity, timeouts, and latency SLOs.

**5. Calculate reservation.** Estimate `N × stack size` for platform threads; note explicitly that this is virtual reservation, not RSS. Check virtual address space limits if enforced by the system.

**6. Measure resident and per-thread data.** Use NMT, `smaps`, `ThreadLocal` audits, and profiling to estimate real cost.

**7. Bound workers and queues.** Configure max threads, bounded queues, rejection/backpressure, and dependency semaphores.

**8. Check system limits.** Cross-check `pids.max`, `pids.current`, `RLIMIT_NPROC`, host thread limits, and container memory.

**9. Test bursts and shutdown.** Confirm no unbounded thread creation, no oversized queues, and clean executor termination.

**10. Monitor post-deployment.** Alert on abnormal thread count growth, native memory, RSS, PID pressure, queue depth, and request latency.

## 12. Service Budget Calculation Example

Suppose a service has 16 vCPUs and runs:

- 48 platform worker threads for I/O processing.
- 16 platform threads for CPU-bound tasks.
- 20 platform threads for schedulers, servers, and libraries.
- `-Xss1m`.
- Measured `ThreadLocal` and auxiliary buffers averaging 64 KiB per application worker thread (64 workers).

Assumed total platform threads: 48 + 16 + 20 = **84 threads**.

Nominal stack reservation:

84 × 1 MiB = **84 MiB virtual reservation**.

Per-thread data of the 64 application workers:

64 × 64 KiB = **4 MiB**.

These numbers exclude resident stack pages, native structures, kernel memory, additional GC/JIT threads beyond assumptions, socket buffers, and other components. Use NMT and OS metrics to measure actual consumption.

If the application raises I/O workers from 48 to 400 without throughput increasing, nominal stack reservation grows by roughly 352 MiB. Native thread overhead and PID usage also grow; if workers mainly wait on the same connection pool, adding threads does not resolve the bottleneck.

With virtual threads, more I/O-waiting tasks can be created without dedicating a native stack to each task. Still, concurrent accesses to DB, remote APIs, and files must be bounded via semaphores/pools, while controlling heap objects and `ThreadLocal` per virtual thread.

## 13. Operations Checklist

- [ ] Platform threads, virtual threads, carriers, and native threads are distinguished.
- [ ] `-Xss` is documented and its actual value verified on the target JDK/OS.
- [ ] Stack reservation is separated from committed and resident stack.
- [ ] Thread count, peak count, and total started count are measured.
- [ ] NMT `Thread` and `Thread Stack` are inspected.
- [ ] RSS/PSS and `/proc/PID/smaps_rollup` are cross-checked.
- [ ] `pids.current`, `pids.max`, `pids.events`, and user/system limits are checked.
- [ ] Platform thread pools and queues are bounded.
- [ ] `ThreadLocal` and per-thread buffers are audited.
- [ ] Executors/schedulers have shutdown policies.
- [ ] Concurrency is bounded against DB pools, remote APIs, and file/socket budgets.
- [ ] Pinning and native calls are checked when using virtual threads.
- [ ] Bursts, thread creation failures, and shutdown are tested.
- [ ] Memory, PID pressure, queues, and latency are monitored together.

Platform thread costs consist of stack reservation, resident stack pages, native/runtime metadata, kernel structures, and thread-attached data. Higher thread counts increase reservation and PID usage, while actual RSS depends on touched stack pages and retained native components. Measuring both JVM and OS layers, bounding concurrency, and managing thread lifecycles help services sustain throughput without exceeding memory budgets or system limits.
