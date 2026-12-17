# Native Calls, Long CPU Tasks, and Limits to Measure

## 1. What types of work are virtual threads suited for?

Virtual threads are designed to support a large number of concurrent tasks, especially tasks that spend most of their time waiting on I/O or waiting on an operation that can park the thread. When a virtual thread performs a blocking operation that the JDK can manage, the JVM can unmount the virtual thread from its carrier platform thread. The carrier is then used to run another virtual thread.

This model lets applications write readable, sequential code while serving many concurrent tasks. However, virtual threads do not make the CPU faster and do not eliminate operating system or native code limits.

This topic focuses on three scenarios that require separate evaluation:

- JNI or Foreign Function & Memory (FFM) calls entering native code.
- Long CPU-bound computation tasks on virtual threads.
- Limits on carriers, CPU quotas, native threads, memory, wait durations, and observability.

When designing, treat a virtual thread as a way to represent a concurrent task. Whether that task can yield its carrier depends on the type of activity it performs.

## 2. Virtual threads, carriers, and native threads

A virtual thread is a `Thread` object managed by the JVM. It does not own a dedicated OS thread throughout its lifecycle. When run by the scheduler, the virtual thread is **mounted** onto a platform thread called a carrier. When the virtual thread performs an unmountable operation, the JVM saves the necessary state and frees the carrier to run another task.

```mermaid
flowchart TD
    A[Virtual thread A] --> S[Virtual thread scheduler]
    B[Virtual thread B] --> S
    C[Virtual thread C] --> S
    S --> P1[Carrier platform thread 1]
    S --> P2[Carrier platform thread 2]
    P1 --> O1[OS thread 1]
    P2 --> O2[OS thread 2]
    P1 -. mount/unmount .-> A
    P1 -. mount/unmount .-> C
    P2 -. mount/unmount .-> B
```

One carrier can run many virtual threads sequentially. When a virtual thread parks and unmounts successfully, the carrier is returned to the scheduler. When a virtual thread is **pinned**, it stays attached to its carrier; the carrier cannot run another virtual thread until the pinning region ends.

Terms to distinguish:

| Component | Role |
|---|---|
| Virtual thread | Represents a Java task; scheduled by the JVM |
| Carrier thread | Platform thread running a virtual thread at a given time |
| OS/native thread | Thread scheduled by the OS; platform threads map to OS threads |
| Native function | Function running in a native library, usually via JNI or FFM |

## 3. Why can native calls pin a virtual thread?

When a virtual thread enters a native method via JNI or performs a foreign function downcall via FFM, the JVM typically must keep the virtual thread on its carrier for the duration of the native call. Native code may access thread state and resources of the current OS thread in ways the JVM cannot arbitrarily migrate to another carrier.

Example:

```java
final class NativeCodec {
    static {
        System.loadLibrary("nativecodec");
    }

    // Function implemented in the native library.
    static native byte[] compress(byte[] input);
}

byte[] result = NativeCodec.compress(payload);
```

If this snippet is called from a virtual thread, the virtual thread can be pinned while the native method runs. If the native function takes a long time, the carrier is occupied for that entire period.

### 3.1. Fast native calls vs. long native calls

Not every native call causes an issue. A brief native function with short execution time that does not block for long may hold a carrier only briefly.

Risk rises when a native function:

- Waits on sockets, files, devices, or locks at the native layer.
- Waits for a third-party library to finish work.
- Performs long CPU computation in native code.
- Waits on a callback or resource held by another thread in the same process.
- Has highly variable execution time and lacks a timeout.

A blocking native call can hold a carrier even when the virtual thread consumes no CPU. Thus, low CPU utilization does not rule out pinned carriers and degraded throughput.

### 3.2. Both JNI and FFM must be evaluated

Both JNI native methods and FFM downcalls can transfer execution into native code. When measuring a system, list both call types along with indirect native libraries used by frameworks.

A Java API that looks like a normal call may enter a native layer underneath, such as drivers, compression libraries, cryptography providers, or client libraries with native acceleration. Inspect implementations and profilers rather than merely searching source code for the `native` keyword.

## 4. `synchronized`-induced pinning depends on the JDK version

In JDK 21 through 23, a virtual thread can be pinned when executing a blocking operation inside a `synchronized` region while holding a monitor. In that case, the virtual thread cannot unmount from its carrier while waiting.

Starting in JDK 24, JEP 491 changes how the JVM performs monitor synchronization so virtual threads can unmount when blocking inside `synchronized` in cases that previously caused pinning. However, native methods and foreign function calls remain important to watch because a virtual thread must keep its carrier while running native code.

Therefore, when reading documentation or logs about pinning, always note the JDK version. A conclusion valid for JDK 21 may no longer apply to JDK 24 and later.

Do not remove `synchronized` across the board merely because an application uses virtual threads. First determine the running JDK, lock hold duration, contention, and the type of blocking operation.

## 5. Long CPU tasks do not yield the carrier automatically

The virtual-thread scheduler primarily helps manage concurrent tasks that can block. It does not create additional CPU compute capacity.

Example:

```java
void calculateLargeResult() {
    long result = 0;
    for (long i = 0; i < 5_000_000_000L; i++) {
        result += expensiveFunction(i);
    }
    consume(result);
}
```

If many virtual threads run long CPU computation loops, each virtual thread continues occupying its carrier while running. The scheduler does not automatically break a long CPU-bound task into small slices or guarantee fair time-slicing among virtual threads.

Observable consequences include:

- The carrier pool becomes occupied by long compute tasks.
- Other virtual threads must wait to be mounted even if they only need brief I/O processing.
- Request latency and tail latency rise.
- CPU hits quota limits or available logical CPU count.
- Creating more virtual threads does not increase CPU-bound throughput.

If CPU work is brief, interleaved with I/O, and at appropriate concurrency, executing directly on virtual threads can be fine. For heavy or prolonged CPU tasks, offload them to a platform-thread executor with bounded concurrency.

## 6. Offloading CPU-bound tasks to a bounded pool

A CPU-bound pool typically has a worker count close to the number of CPUs available to the workload. The actual size should be benchmarked inside containers and account for other processes/threads.

Example using `ThreadPoolExecutor` with a bounded queue:

```java
int workers = Runtime.getRuntime().availableProcessors();

ThreadPoolExecutor cpuPool = new ThreadPoolExecutor(
        workers,
        workers,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(200),
        Thread.ofPlatform().name("cpu-worker-", 0).factory(),
        new ThreadPoolExecutor.AbortPolicy());
```

A virtual thread can submit the work and wait for the result:

```java
Future<Result> future = cpuPool.submit(() -> calculate(input));
Result result = future.get();
```

While `future.get()` waits, the virtual thread can park and yield its carrier. The computation task runs on a separate platform worker.

### 6.1. Why must the queue be bounded?

Using an unbounded queue allows the system to accumulate too many pending CPU tasks. Each task can hold payloads and object graphs, increasing heap usage and latency.

With a bounded queue and an explicit rejection policy, the application can:

- Reject early when overloaded.
- Return appropriate errors or retry statuses to callers.
- Apply backpressure at the API layer.
- Monitor queue depth and wait times.

Do not blindly use `CallerRunsPolicy` when submitting from virtual threads: the task can execute directly on the caller's virtual thread, defeating CPU pool isolation and occupying a carrier.

### 6.2. Do not create one platform thread per CPU task

The goal of the pool is to bound the number of concurrently running CPU tasks. Creating unbounded platform threads per task can increase native stacks, context switching, and scheduler pressure.

Shut down executors cleanly following the application lifecycle using `shutdown()`/`close()` appropriate for your JDK and framework. During shutdown, handle running tasks, queued tasks, and timeouts explicitly.

## 7. Isolating potentially blocking native calls

If a native API can block for a long time and its implementation cannot be changed, one design approach is running that call on a dedicated platform-thread pool. The virtual thread submits to the pool and waits on a `Future`; the wait on the Java side can park the virtual thread, while the native call occupies a separate platform worker thread.

Illustrative example:

```java
int nativeWorkers = 8;

ThreadPoolExecutor nativePool = new ThreadPoolExecutor(
        nativeWorkers,
        nativeWorkers,
        0L,
        TimeUnit.MILLISECONDS,
        new ArrayBlockingQueue<>(100),
        Thread.ofPlatform().name("native-worker-", 0).factory(),
        new ThreadPoolExecutor.AbortPolicy());

Result invokeNativeWithIsolation(Input input)
        throws InterruptedException, ExecutionException {
    Future<Result> future = nativePool.submit(
            () -> NativeLibrary.call(input));
    return future.get();
}
```

In this design:

- The virtual thread is not directly inside the native method.
- The native call executes on a platform worker.
- Concurrent native calls are capped by pool size.
- The queue is bounded to prevent uncontrolled backlogs.

This is a structural example; production code must handle timeouts, cancellation, exception mapping, shutdown, and input/output ownership.

### 7.1. Cancellation and timeouts do not automatically stop native code

`Future.cancel(true)` or interruption does not guarantee a running native function will stop. The native API must have its own timeout/cancellation mechanism or be designed to check cancellation status.

If a native call can hang indefinitely, the pool can lose all workers. The queue then fills up and the system can accept no further work. You must:

- Use timeouts in the native/client API itself if available.
- Set concurrency limits.
- Monitor native call durations and in-flight call counts.
- Have a policy to isolate or restart workers/processes if the library cannot cancel safely.
- Never spawn unbounded extra workers to mask hanging native calls.

### 7.2. Using a semaphore to limit native concurrency

A semaphore can bound the number of concurrent native calls:

```java
Semaphore nativePermits = new Semaphore(8);

Result callNative(Input input) throws InterruptedException {
    nativePermits.acquire();
    try {
        return NativeLibrary.call(input);
    } finally {
        nativePermits.release();
    }
}
```

`Semaphore.acquire()` can park the virtual thread when no permits remain, limiting concurrency at the Java layer. However, once inside `NativeLibrary.call`, the virtual thread can still pin its carrier. The semaphore caps concurrent calls but does not make the native call unmountable.

If native calls can block for long durations, combine a semaphore with a dedicated platform-thread pool or cap concurrency in the native client. Choose one consistent coordination mechanism to avoid holding permits before a task actually starts.

## 8. Native calls, locks, and deadlocks

Native code can acquire its own locks, invoke callbacks back into Java, or wait for another thread. If a virtual thread pins a carrier while a native call waits on a condition dependent on work in the same carrier pool, the system can lose forward progress.

Example risky scenario:

1. Virtual thread A calls a native function and holds a carrier.
2. The native function waits for a callback or result from Java task B.
3. Task B is waiting to be mounted by the scheduler, but all carriers are occupied by other native calls.
4. No free carriers remain to run B, so A keeps waiting.

This is a form of starvation/deadlock caused by resource dependency design. Inspect lock graphs, thread dumps, JFR pinning events, and native stacks.

Do not invoke Java callbacks arbitrarily from native threads without adhering to JNI/FFM rules on thread attachment, lifetimes, and synchronization. If a callback runs on another thread, manage context and exception propagation explicitly.

## 9. Limits of the virtual thread scheduler

The virtual-thread scheduler in HotSpot is based on `ForkJoinPool` and uses carrier platform threads to run virtual threads. Common configuration properties include:

| System property | Meaning |
|---|---|
| `jdk.virtualThreadScheduler.parallelism` | Target parallelism level of the scheduler; default is typically based on processor count detected by the JVM |
| `jdk.virtualThreadScheduler.maxPoolSize` | Limit on carrier threads the scheduler can create in compensation scenarios |

Defaults and detailed behavior depend on the JDK. Check documentation for your running version before modifying them.

### 9.1. Increasing parallelism does not solve CPU saturation

Raising `jdk.virtualThreadScheduler.parallelism` can increase concurrent carriers. Yet if CPU-bound workloads already exhaust the CPU quota, adding carriers increases context switching and CPU contention without improving throughput.

For carrier-pinning native calls, do not assume the scheduler will compensate with enough carriers to solve every case. Pool expansion has limits and is no substitute for timeouts, native isolation, or fixing blocking APIs.

### 9.2. Carrier count is not virtual thread count

An application can have tens of thousands of virtual threads while needing far fewer carriers. A high virtual thread count does not mean the OS must create a matching number of native threads.

Conversely, if many virtual threads pin carriers together, available carriers for other tasks drop. Therefore, monitor virtual thread count, carrier/platform thread count, and pinning duration together.

## 10. Other limits to account for

Virtual threads lower thread creation cost compared to platform threads across many workloads, but they do not make all resources infinite.

| Limit | Impact | Metrics to monitor |
|---|---|---|
| CPU capacity/quota | CPU-bound task contention and rising latency | Process CPU, CPU throttling, run queue, task duration |
| Pinned carriers | Other virtual threads delayed from mounting | Pinning duration/count, carrier utilization, request latency |
| Native thread limit | Unable to create more carriers or platform workers | OS thread count, PID limit, native thread creation errors |
| Native library concurrency | Library unsafe for parallel calls or has internal limits | In-flight calls, lock wait, native call duration |
| Queue/backlog | Waiting tasks grow, payloads retained longer | Queue depth, task age, rejection rate |
| Heap/ThreadLocal | Many virtual threads retain contexts and object graphs | Heap live set, retained size, ThreadLocal usage |
| I/O connection pool | Many virtual threads waiting on one small pool | Active/idle/pending connections, acquisition latency |
| Cancellation | Tasks/native calls do not stop after timeout | Cancel latency, tasks still running past deadline |

A virtual thread is typically lighter than a platform thread, yet it remains a Java object with stack state, context, `ThreadLocal` values, and referenced objects. Creating millions of virtual threads simultaneously can raise heap usage substantially.

## 11. Measuring pinning with Java Flight Recorder

JFR provides the `jdk.VirtualThreadPinned` event on supported JDKs. This event helps identify periods where a virtual thread was pinned for a notable duration, along with duration and stack info per event settings.

Capture a recording:

```bash
jcmd 18420 JFR.start name=virtual-thread-profile settings=profile duration=120s filename=/tmp/virtual-thread-profile.jfr
```

Analyze events:

```bash
jfr summary /tmp/virtual-thread-profile.jfr
jfr print --events jdk.VirtualThreadPinned /tmp/virtual-thread-profile.jfr
```

Event names, default thresholds, fields, and availability depend on JDK/settings. If no events appear, check whether the event is enabled, thresholds, recording window, and JDK version.

### 11.1. Pinning events are not a counter for every native call

JFR pinning events help detect notable pinning periods matching recording conditions. They do not necessarily record every entry/exit of a native method, especially if calls are brief or below the threshold.

If a native function uses CPU continuously without blocking, combine execution samples with OS per-thread CPU metrics. If a native function blocks, observe duration, concurrent call count, carrier occupancy, and latency.

## 12. Using `jdk.tracePinnedThreads` when appropriate

Some JDKs support the system property:

```bash
-Djdk.tracePinnedThreads=full
```

This property can ask the runtime to print stack traces when a virtual thread parks in a pinned state. The value `short` may also be supported to reduce output verbosity. Syntax, availability, and behavior vary by JDK; verify against your exact version.

This diagnostic tool can generate heavy log output if pinning occurs frequently. Enable it only during controlled investigation windows and turn it off after gathering evidence. For long-term production use, JFR is typically better suited for structured data collection.

## 13. Thread dumps and virtual threads

Traditional thread dumps and older thread-management APIs were designed mainly around platform threads. They may not completely display tens of thousands of virtual threads.

On JDKs supporting virtual-thread dumps, you can use:

```bash
jcmd 18420 Thread.dump_to_file -format=json /tmp/virtual-threads.json
```

JSON dumps can contain vast numbers of threads and stacks; files can be large. Run `jcmd 18420 help Thread.dump_to_file` on the target JVM to confirm syntax.

Traditional `ThreadMXBean` and `Thread.getAllStackTraces()` are not general ways to enumerate/measure all virtual threads. When investigating virtual-thread workloads, combine JFR, virtual-thread-capable dump formats, application metrics, and OS metrics.

## 14. Metrics to measure in production

Do not simply count virtual threads. A useful metric set should cover:

### 14.1. Application load

- Active virtual threads and submitted task count.
- Request throughput and p50/p95/p99 latency.
- Task duration, timeout, cancellation, and rejection rates.
- Tasks waiting in application queues.

### 14.2. Carrier and native activity

- Carrier/platform thread count and their states.
- Count and total duration of `jdk.VirtualThreadPinned`.
- In-flight native calls, latency, timeouts, and errors by library.
- OS thread count and CPU time by TID.
- Native lock contention or callback wait if exposed by the library.

### 14.3. CPU and container

- Process CPU and per-thread CPU.
- CPU quota, cpuset, and throttling time.
- Run queue/context switching if OS-level analysis is required.
- GC/JIT CPU time vs. application/native work.

### 14.4. Memory and dependent resources

- Heap used/post-GC live set and allocation rate.
- Objects/contexts retained by virtual threads.
- `ThreadLocal` values and retained object graphs.
- Connection pool active/idle/pending counts.
- Direct buffer/native memory and NMT where applicable.
- Queue depth and task age.

Establish baselines under realistic workloads. A single carrier or virtual thread count cannot describe an application's serving capacity.

## 15. Example: native calls reducing virtual-thread throughput

Suppose an API handles requests using virtual threads. Each request calls a native library to read a device. The native function can block for several seconds.

If every virtual thread calls the native method directly:

1. The virtual thread mounts onto a carrier.
2. The native function starts and holds the carrier.
3. The native function blocks waiting on the device.
4. The virtual thread cannot unmount from the carrier during the native call.
5. Many concurrent requests can occupy all carriers.
6. Other requests wait to mount, even if they only need quick Java operations.

Remediation approach:

- Measure native call durations and concurrent call counts.
- If the library has a truly asynchronous API, prefer that API.
- If the native call must block, isolate it on a bounded platform-thread pool.
- Configure timeouts at the native/client layer and limit concurrency.
- Monitor queues, rejections, carriers, and tail latency.
- Test with production-like native call ratios and blocking durations.

## 16. Example: CPU-bound tasks making the scheduler unresponsive

Suppose hundreds of virtual threads run a CPU-intensive compression algorithm for several seconds. These tasks do not block, so they keep occupying carriers during computation. If the carrier pool has parallelism near available CPU count, only a few tasks run concurrently; other virtual threads wait to mount.

Creating more virtual threads does not add cores. Setting scheduler parallelism too high can increase CPU contention.

A better design:

- Keep virtual threads for orchestration and I/O.
- Submit long computations to a bounded CPU executor.
- Choose worker count based on CPU quota and benchmarks.
- Configure bounded queues and rejection/backpressure.
- Measure CPU time, task duration, and queue waits before and after changes.

## 17. Investigation workflow for pinning or CPU starvation

1. **Verify JDK version:** especially check monitor pinning behavior before and from JDK 24.
2. **Identify symptoms:** higher latency, lower throughput, high CPU, or exhausted carriers.
3. **Measure process and OS threads:** check CPU, native thread count, hot TIDs, and container throttling.
4. **Capture JFR:** collect `jdk.VirtualThreadPinned`, execution samples, thread events, and related runtime events.
5. **Capture a virtual-thread dump:** use the command supported on the target JDK if many virtual threads need inspection.
6. **Locate native boundaries:** audit JNI, FFM downcalls, and indirect libraries.
7. **Distinguish blocking from CPU:** long native call duration with low CPU usually indicates waiting; high CPU can indicate native or Java compute.
8. **Check scheduler pressure:** examine carrier activity, queue wait, and CPU-bound task ratio.
9. **Check pools/locks:** inspect connection pools, bounded executors, semaphores, native locks, and callback dependencies.
10. **Test isolation:** move native/CPU work to a bounded platform pool and compare.
11. **Re-measure:** compare throughput, p95/p99, CPU, pinning duration, queue depth, and timeout errors.

```mermaid
flowchart TD
    A[High latency with virtual threads] --> B[Identify JDK and workload]
    B --> C[JFR pinning and execution samples]
    C --> D{Native call or CPU task?}
    D -->|Native call| E[Measure native duration and in-flight]
    D -->|CPU-bound| F[Measure CPU time and carrier saturation]
    E --> G[Timeout, async API, or bounded platform pool]
    F --> H[Bounded CPU executor per quota]
    G --> I[Re-measure latency, throughput, and queue]
    H --> I
```

## 18. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| Virtual threads always yield carriers when blocking | Native methods/FFM downcalls can pin carriers; behavior depends on JDK and call type |
| Every `synchronized` pins virtual threads on all JDKs | JDK 21–23 can pin in some blocking paths; JDK 24 improves monitor pinning via JEP 491 |
| Native calls only pin when they block | Virtual threads usually hold carriers throughout native calls; call duration determines impact |
| CPU-bound tasks are fairly time-sliced by the scheduler | Long CPU tasks continue occupying carriers; the scheduler does not make them unmountable |
| Creating more virtual threads boosts CPU throughput | Core count/quota still bounds compute capacity |
| Raising scheduler parallelism always fixes starvation | Can increase CPU contention; must find the root pinning or CPU saturation cause |
| Semaphores make native calls unmountable | Semaphores only cap concurrency; native calls can still pin carriers |
| Interrupts always stop native calls | Native code must support cancellation/timeouts; Java interrupts do not guarantee aborting native execution |
| `ThreadMXBean` lists and measures all virtual threads | Traditional thread-management APIs mainly reflect platform threads; use appropriate JFR/dumps |
| Seeing no `VirtualThreadPinned` means no pinning occurs | Events may be disabled, filtered by threshold, absent in that JDK, or outside the recording window |

## 19. Self-check questions

1. Distinguish virtual threads, carrier platform threads, and OS threads.
2. Why can JNI or FFM native downcalls pin a virtual thread?
3. How does a brief native call differ from a long-blocking native call in its impact on carriers?
4. How does JEP 491 change monitor pinning starting in JDK 24?
5. Why can long CPU-bound tasks delay other virtual threads from mounting?
6. When should CPU work be offloaded to a bounded platform-thread executor?
7. Why must executor queues be bounded, and why can `CallerRunsPolicy` be unsuitable?
8. How does isolating native calls in a platform pool help, and how must timeouts/cancellation be handled?
9. What does a semaphore limit for native concurrency, and what problem does it not solve?
10. How do `jdk.VirtualThreadPinned` and `jdk.tracePinnedThreads` assist diagnostics?
11. Why is it necessary to measure CPU quota, carriers, queue waits, native durations, and p95/p99 together?
12. Outline a workflow to distinguish native pinning from CPU starvation.

## 20. Takeaways

Virtual threads work best for workloads with many wait operations that the JDK can park and unmount. JNI/FFM native calls can keep a virtual thread on its carrier for the duration of the call; if native code blocks or runs CPU for a long time, the carrier stays occupied. Long CPU-bound tasks also do not yield carriers automatically and are not turned into extra CPU capacity by the virtual-thread scheduler. Offload CPU work to a bounded platform pool, isolate potentially blocking native calls, and apply timeouts, concurrency limits, and backpressure. Measure JFR pinning events, execution samples, carrier/native threads, process CPU, CPU quotas, native durations, queue depth, heap, and tail latency. Always interpret pinning according to the exact JDK version, especially monitor synchronization differences before and from JDK 24.
