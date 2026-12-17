# Interacting with Native Calls, Blocking Libraries, and Drivers

Virtual threads help Java applications express many concurrent tasks with lower overhead than platform threads. When a virtual thread waits at a JVM-supported blocking API, the runtime can generally unmount the virtual thread from its carrier platform thread so the carrier can run another task. This mechanism allows some I/O-bound workloads to scale better without requiring one native OS thread per task.

However, virtual threads cannot free the carrier in every situation. While executing a native method or invoking a native function via the Foreign Function & Memory API, a virtual thread must stay attached to its carrier for the duration of the native call. If native code waits on I/O, internal locks, or an external resource, the carrier can be held for the entire wait. This is an important source of pinning to evaluate when using virtual threads with native libraries, drivers, and blocking APIs.

Interacting with blocking libraries also brings other constraints: APIs may ignore interrupts, hold OS thread-local state, require thread affinity, or hold connections and native buffers longer than expected. An application can create tens of thousands of virtual threads yet remain constrained by carriers, CPUs, native call slots, file descriptors, sockets, connection pools, and native memory.

This lesson explains how virtual threads interact with native calls, blocking libraries, and drivers; how to identify carrier pinning; how to bound concurrency and manage ownership; and diagnostic tools and mitigations in JVM/container environments.

## Learning Objectives

After this lesson, learners can:

- Explain the relationship among virtual threads, carrier platform threads, and native OS threads.
- Distinguish unmount-capable blocking from native calls that hold carriers.
- Identify pinning from native/foreign calls and `synchronized` differences across JDK versions.
- Evaluate JDBC drivers, JNI/FFM libraries, and blocking APIs by actual behavior.
- Understand thread affinity, native thread-local state, and constraints of carrier switching.
- Bound native calls, connections, and downstream resources using semaphores, pools, and admission control.
- Design timeouts, cancellation, interruption, and cleanup for native operations.
- Use JFR, thread dumps, logs, and metrics to detect held carriers.
- Choose among virtual threads, platform-thread executors, and asynchronous APIs based on library contracts.

## 1. How Do Virtual Threads Run on Carriers?

A virtual thread is a Java thread scheduled by the JVM scheduler onto a platform thread called a carrier. The carrier is the actual thread scheduled onto the CPU by the operating system. Multiple virtual threads can take turns using the same carrier.

When a virtual thread performs a runtime-supported blocking operation, the JVM can temporarily unmount it from its carrier. The carrier then runs another virtual thread. When the wait completes, the virtual thread returns to runnable state and the scheduler mounts it onto an available carrier.

Overview model:

~~~mermaid
flowchart TD
    A[Virtual thread A] --> C[Carrier platform thread]
    B[Virtual thread B] --> C
    D[Virtual thread C] --> E[Another carrier platform thread]
    C --> F[Native OS thread]
    E --> G[Another native OS thread]
    F --> H[OS scheduler and CPU]
    G --> H
~~~

A virtual thread does not have a single OS thread permanently bound for its entire lifecycle. It can run on one carrier, unmount while waiting, and resume on a different carrier afterward.

This introduces an important distinction: code must not assume that every execution step of the same virtual thread always runs on the same native thread. Libraries relying on OS thread-local state or requiring thread affinity must be audited carefully.

### Blocking Does Not Equal Pinning

Distinguish among three situations:

1. **Unmount-capable blocking:** a virtual thread waits through a runtime-supported API. The carrier is freed to run another virtual thread.
2. **Pinned blocking:** a virtual thread remains attached to its carrier while waiting. The carrier cannot run other virtual threads until the pinned region ends.
3. **CPU-bound execution:** a virtual thread is executing computation on its carrier. There is no blocking point to unmount; the carrier stays busy running code.

A thread dump showing a virtual thread in a waiting state is not enough to conclude the carrier is pinned. You need to know which API it is waiting in and whether pinning events occurred.

## 2. Native Calls Hold Carriers

When a virtual thread invokes a native method through JNI or a native function through the Foreign Function & Memory API, the JVM cannot arbitrarily suspend a native stack and move that execution onto another carrier. While the native call runs, the virtual thread remains attached to its carrier.

JNI illustration:

~~~java
public final class NativeCrypto {
    public native byte[] encrypt(byte[] input);
}

byte[] result = nativeCrypto.encrypt(payload);
~~~

If `encrypt` completes rapidly, carrier hold time may be negligible. If native code performs blocking I/O, waits on native locks, invokes devices, or waits on an external service for a long time, the carrier is held longer than expected.

The same occurs with native downcalls via FFM:

~~~java
try (Arena arena = Arena.ofConfined()) {
    MemorySegment input = arena.allocateFrom(payload);
    MemorySegment output = invokeNativeFunction(input);
    consume(output);
}
~~~

This example illustrates only segment lifetime and native invocation; creating `Linker`, `FunctionDescriptor`, and `MethodHandle` depends on the specific API. While the downcall runs, the virtual thread cannot unmount from its carrier as it would in supported Java blocking APIs.

### Native Calls Do Not Necessarily Cause Problems

A short, non-blocking native method with predictable execution time can work smoothly with virtual threads. Risk grows when native calls:

- Have long or unbounded execution times.
- Wait on sockets, files, devices, or native locks.
- Call external APIs with variable latency.
- Hold native mutexes while waiting.
- Invoke callbacks or wait on another thread.
- Allocate large native memory proportional to concurrent tasks.
- Can hang or ignore interrupts.

Measure native call durations and held carriers in realistic workloads. Do not ban every native library simply because it uses JNI; understand call paths, durations, and blocking behavior.

## 3. Pinning Due to synchronized and JDK Differences

In JDK 21 through JDK 23, a virtual thread can be pinned when blocking inside a `synchronized` block or `synchronized` method. When a virtual thread must wait on a monitor while keeping the carrier under those versions' implementations, the carrier cannot run other virtual threads.

Risky example on JDK 21–23:

~~~java
synchronized (nativeLock) {
    return nativeLibrary.readFromDevice();
}
~~~

If `readFromDevice` calls native code or blocks while the monitor is held, the carrier can be pinned for a long time.

Starting in JDK 24, JEP 491 changes monitor implementation so virtual threads are no longer pinned solely for blocking while holding an intrinsic monitor. However, native methods and native/foreign calls can still hold carriers. Upgrading to JDK 24 solves monitor-related pinning, without making native calls automatically unmountable.

### Should synchronized Be Replaced with ReentrantLock?

On JDK 21–23, if a critical section can block while holding a monitor, consider using `ReentrantLock` or moving the blocking portion outside `synchronized`. Still, do not mechanically replace every `synchronized`.

Check:

- Does the critical section genuinely need to hold the lock while calling the library?
- Can required state be copied outside the lock before calling the native API?
- Does changing the lock alter atomicity or update ordering?
- Are fairness, timeouts, or interruptible acquisition required?
- Does the target JDK version change pinning behavior?

Good design keeps locks brief and avoids performing I/O or long native calls inside synchronized blocks. On JDK 24+, monitor pinning has changed, yet holding locks across native calls can still cause application-level contention and deadlocks.

## 4. Blocking Libraries in Java

Not every API labeled blocking holds carriers. Many JDK APIs are built to cooperate with the virtual thread scheduler. When a virtual thread waits on these operations, the runtime can unmount it.

Examples typically compatible with the virtual thread model include:

- `BlockingQueue.take()` or `poll(timeout)`.
- `Semaphore.acquire()` or `tryAcquire(timeout)`.
- `LockSupport.park()` in runtime-supported synchronization primitives.
- `Thread.sleep()`.
- `java.net` socket APIs integrated by the JDK to support virtual threads.
- Certain `Future` wait operations and Java synchronization primitives.

However, exact behavior depends on the API, JDK, and implementation. A library might call native methods or use internal synchronization that alters unmountability.

### Java Libraries May Call Native Code Underneath

An API that looks like pure Java does not guarantee the entire execution path is pure Java. Libraries may invoke:

- JNI.
- FFM downcalls.
- Native compression or cryptography.
- Native transports.
- OS drivers.
- C/C++ libraries via wrappers.

Therefore, evaluating a library requires checking the exact version and implementation, vendor docs, JFR, and load tests. Inspecting method signatures or package names is insufficient to conclude carriers will be freed while waiting.

### Blocking APIs Without Timeouts

A blocking call without a timeout can hold a virtual thread and its associated resources indefinitely. If it is a native call, the carrier can also be held indefinitely.

Prefer APIs offering:

- Connect timeouts.
- Read/write timeouts.
- Query timeouts.
- Overall request deadlines.
- Cancellation APIs.
- Handle-closing mechanisms to wake waiting operations when supported by contract.

If a library lacks timeout or cancellation support, isolate it in a bounded platform-thread pool and define a strategy for stuck tasks.

## 5. JDBC Drivers and Connection Pools

Virtual threads make the one-thread-per-request model easier when requests wait on databases. Nevertheless, the number of virtual threads is not the number of connections a database can serve.

Many JDBC drivers perform I/O via Java socket APIs and can leverage virtual-thread unmounting. Some drivers or driver versions may use native code, long `synchronized` sections, TLS/compression libraries, or custom wait mechanisms. Behavior must be tested for your specific driver and configuration.

Limits to verify:

- Pool maximum connections.
- Connection acquisition wait time.
- Query timeout and socket/read timeout.
- Concurrent queries the database can sustain.
- Whether connections return to the pool along all exception paths.
- Whether statements cancel when requests are cancelled.
- Whether `Connection`/`Statement` objects are shared concurrently across virtual threads.

### Example: Scoped Connection Usage

~~~java
Response handle(Request request) throws SQLException {
    try (Connection connection = dataSource.getConnection();
         PreparedStatement statement =
             connection.prepareStatement(
                 "select status from orders where id = ?")) {

        statement.setLong(1, request.orderId());
        statement.setQueryTimeout(3);

        try (ResultSet result = statement.executeQuery()) {
            if (!result.next()) {
                return Response.notFound();
            }
            return Response.ok(result.getString("status"));
        }
    }
}
~~~

This example uses try-with-resources to return the connection to the pool and close the statement/result set. Query timeout enforcement and cancellation implementation depend on the JDBC driver. Configure both connection acquisition timeouts and network timeouts per library/pool settings.

Never share the same JDBC `Connection` concurrently across multiple virtual threads unless the driver explicitly documents support. A request typically borrows a connection for the scope of database operations and returns it immediately afterward.

### Pools Remain the True Limit

Suppose an application has 10,000 virtual threads processing requests while the connection pool has only 50 connections. At most roughly 50 requests can hold connections simultaneously; the rest wait on the pool.

This can be desirable if pool acquisition timeouts and admission control are properly designed. Without limits on waiting requests, the application can retain vast numbers of request contexts, payloads, and virtual threads while waiting for connections, raising heap and latency.

Do not raise maximum pool size solely to shrink the queue of waiting virtual threads. Databases have distinct CPU, I/O, lock, and session limits. Raising connections beyond database capacity can slow down all queries.

## 6. Native Libraries with Thread Affinity or Thread-Local State

Some native libraries assume related calls execute on the same OS thread. They may store state in:

- C/C++ thread-local storage (TLS).
- Native thread-specific data.
- OS-thread-bound contexts.
- Thread-bound event loops or device contexts.
- Mutexes or callbacks valid only on the initializing thread.

A virtual thread can resume on a different carrier after unmounting. Thus, carrier A's native TLS does not follow the virtual thread when it resumes on carrier B.

Conceptual example:

1. Virtual thread runs on carrier A.
2. Native library stores context in carrier A's OS thread-local storage.
3. Virtual thread performs an unmountable operation.
4. Virtual thread resumes on carrier B.
5. Next native call reads B's TLS and fails to find the context stored on A.

If a library requires thread affinity, do not assume virtual threads can call it safely merely because the Java API is blocking.

This differs from Java's `ThreadLocal`. Java `ThreadLocal` values belong to the logical Java thread, so they remain with the virtual thread across carrier switches. Native TLS binds to the OS thread/carrier and does not migrate with the virtual thread. Even so, creating many virtual threads can raise heap retention if each holds large `ThreadLocal` values; bound the lifetimes of those values.

### Handling Thread Affinity

- Prefer library APIs taking explicit context handles rather than implicit TLS where available.
- Initialize and use native contexts on the same worker per vendor contract.
- Isolate calls on a dedicated platform thread or single-thread executor when true affinity is required.
- If only concurrency bounding is needed without affinity, use a bounded platform-thread executor or semaphore.
- Never store native pointers/TLS handles in Java `ThreadLocal` assuming the virtual thread stays on the same carrier.
- Test across repeated yield/block/resume cycles to uncover carrier-dependency bugs.

A fixed platform-thread pool does not automatically guarantee a given task always runs on the exact same worker. If a library requires a session bound to one specific OS thread, use a dedicated worker/session or a thread-independent handle API.

## 7. Isolating Native Calls with a Platform-Thread Executor

If a native library can block long, lacks cancellation support, or requires thread affinity, a finite group of platform threads can serve as an isolation boundary.

Example creating a small executor for a native driver:

~~~java
ThreadFactory factory = Thread.ofPlatform()
    .name("native-driver-", 0)
    .factory();

ExecutorService nativeExecutor =
    Executors.newFixedThreadPool(8, factory);
~~~

Virtual threads can submit work to this executor and await the `Future`. When a native worker blocks, it holds one of the eight dedicated platform threads rather than occupying virtual-thread scheduler carriers directly.

This establishes a clear concurrency bound, with important caveats:

- The executor's queue must be bounded if workload can grow unchecked.
- `newFixedThreadPool` uses an unbounded queue by default; production code needs `ThreadPoolExecutor` with a bounded queue and a rejection policy.
- A hung native call can occupy a worker indefinitely.
- Shutdown requires deadlines and policies for stuck tasks.
- If the native API requires the same thread for an entire session lifecycle, route all session operations to that exact worker, not any random worker in the pool.

### Executor with a Bounded Queue

~~~java
ThreadPoolExecutor nativeExecutor = new ThreadPoolExecutor(
    8,
    8,
    0L,
    TimeUnit.MILLISECONDS,
    new ArrayBlockingQueue<>(100),
    factory,
    new ThreadPoolExecutor.AbortPolicy()
);
~~~

When all eight workers are busy and 100 tasks sit in the queue, new tasks are rejected. Callers must handle `RejectedExecutionException` with designed overload errors, backpressure, or fallbacks. Never silently drop tasks.

Never use an unbounded queue to hide a slow native dependency. Large queues retain request contexts, payloads, and `Future` instances past deadlines.

## 8. Bounding Native Calls with Semaphores

If a library does not need thread affinity but permits only a bounded number of concurrent native operations, a `Semaphore` can limit concurrency directly.

~~~java
private final Semaphore nativePermits = new Semaphore(12);

Result invokeNative(Input input)
        throws InterruptedException, NativeException {
    if (!nativePermits.tryAcquire(500, TimeUnit.MILLISECONDS)) {
        throw new NativeBusyException();
    }

    try {
        return nativeLibrary.invoke(input);
    } finally {
        nativePermits.release();
    }
}
~~~

Semaphore acquisition can park a virtual thread and allow it to unmount while waiting. Once granted a permit, the native call executes on a carrier and can hold that carrier until the native call returns.

This design caps concurrent running native calls at 12, regardless of how many virtual threads are waiting.

Size permit counts according to:

- Library concurrency limits.
- Native workers or handles supported by the library.
- Container CPU and memory.
- Downstream connections or devices.
- Average and tail latency of native calls.
- Request deadlines and timeout/cancel capabilities.

Do not increase permits merely because many virtual threads are waiting. Permits represent a finite resource.

### Semaphores Do Not Replace Timeouts Inside Native Calls

`tryAcquire(timeout)` only bounds permit wait time. Once inside `nativeLibrary.invoke`, the call can still block forever if the API lacks timeouts or cancellation. Configure timeouts at the native/driver layer where supported.

## 9. Timeouts, Interruption, and Cancellation

Virtual threads support interruption like other Java threads, yet interrupts cannot automatically stop every native call. Native methods may ignore interrupt status, and OS calls may keep waiting.

Choose stop mechanisms according to the API:

- **Interrupt-aware Java blocking APIs:** interrupts can wake the operation and throw `InterruptedException`.
- **Sockets or channels:** closing the socket/channel or using timeouts can unblock the operation per API contract.
- **JDBC:** query timeouts, `Statement.cancel`, or network timeouts can help; effectiveness depends on driver/database.
- **Native libraries:** use cancellation handles or dedicated cancel functions provided by the library.
- **Uncancellable native calls:** isolate on bounded workers, enforce caller deadlines, and define how stuck workers are handled.

Example of a caller enforcing a deadline when awaiting a native executor:

~~~java
Result awaitNative(Future<Result> future)
        throws InterruptedException, ExecutionException,
               ServiceTimeoutException {
    try {
        return future.get(2, TimeUnit.SECONDS);
    } catch (TimeoutException timeout) {
        future.cancel(true);
        throw new ServiceTimeoutException(timeout);
    }
}
~~~

The caller submits the task first and then invokes `awaitNative`. `future.cancel(true)` requests interrupting the running task, yet does not guarantee native code stops. If the native library ignores interrupts, the worker can stay occupied even after caller timeout. `InterruptedException` and `ExecutionException` propagate to the caller to handle per application contract.

Never release a permit or return a native buffer just because the caller timed out if the native operation is still running and might access them. Ownership must remain intact until native code finishes or the library confirms cancellation completed.

### End-to-End Deadlines

A request can wait across many layers: queues, semaphores, connection pools, native calls, and responses. If each layer configures an independent timeout longer than the overall deadline, the request can continue running after the caller has aborted.

Propagate the deadline or remaining time down across layers:

1. Admission control.
2. Permit wait.
3. Connection/handle acquisition.
4. Native/driver operation.
5. Cleanup and resource release.

Once the deadline expires, stop starting new work, trigger appropriate cancellation, and guarantee resources are released only once no consumer uses them.

## 10. Managing Native Memory and Handles by Scope

Native calls can consume native memory, direct buffers, file descriptors, sockets, or library-issued handles. Virtual threads make creating many tasks easier, without making these resources infinite.

A task can hold:

- Direct `ByteBuffer` or `MemorySegment`.
- Pointers or native handles.
- File descriptors and sockets.
- Database connections.
- Native contexts or sessions.
- Buffer pool leases.
- Semaphore permits.

Every resource needs a clear owner and release point. If a native library retains a pointer after the Java function returns, never close the `Arena` or return the buffer to a pool until the native library confirms it is no longer in use.

With FFM `Arena`, native segments remain valid only during the arena's lifetime. Do not allow native code to retain pointers past arena closure unless the API contract and ownership are explicitly designed for it.

For direct `ByteBuffer`, do not rely on GC for timely release. Use bounded pools/leases or abstractions with deterministic lifecycles when tight control is required.

## 11. Drivers and Blocking Libraries: Evaluation Matrix

Before migrating a workload to virtual threads, construct an evaluation matrix per dependency:

| Component | Questions to Check | Risk Signals |
|---|---|---|
| JDBC driver | Is socket blocking JDK-supported? Any native calls or long `synchronized`? | Pinned events, queries holding carriers long |
| TLS/crypto provider | Any JNI/native calls? Locks or OS-thread-bound contexts? | High native call duration, held carriers |
| Compression/image codecs | CPU-bound work or native calls? Large native allocations? | Carriers CPU-busy or rising native memory |
| DNS/client libraries | Native resolvers or calls without timeouts? | Carriers held during slow lookups |
| Device/serial drivers | Thread affinity or native waits? | Unsafe to resume on a different carrier |
| FFM/JNI wrappers | Do native calls block, use callbacks, or retain pointers? | Pinning, use-after-free, failed cancellation |
| Logging/telemetry agents | Native I/O or synchronized appenders? | Pinning or latency spikes during log bursts |

Never declare a driver safe based solely on product name. Record the exact vendor, version, JDK, transport configuration, and tested call paths.

## 12. Diagnosing Carrier Pinning

Symptoms can include:

- Waiting virtual threads increase without throughput rising.
- Latency rises as concurrent native calls increase.
- JFR records `VirtualThreadPinned` events with substantial durations.
- Carrier pool is busy while many virtual threads remain runnable/unscheduled.
- Stack traces of pinned events pass through JNI, FFM, or driver libraries.
- CPU may look low if carriers are waiting on native I/O, or high if native calls are compute-heavy.

Not every busy carrier indicates pinning. CPU-bound code also occupies carriers because it is actively executing. Distinguish CPU saturation from pinned blocking.

### JFR VirtualThreadPinned Event

JFR includes the `jdk.VirtualThreadPinned` event in JDKs supporting virtual threads. It fires when a virtual thread is pinned during qualifying blocking operations per event/threshold settings.

Start a recording:

~~~bash
jcmd <PID> JFR.start name=virtual-thread-pinning settings=profile duration=120s filename=virtual-thread-pinning.jfr
~~~

Open the file in Java Mission Control and inspect:

- Duration of each pinned event.
- Stack trace at the time of pinning.
- Thread name and associated operation.
- Event frequency.
- Correlation with latency, request rate, and native-call concurrency.

Event thresholds and recording profiles depend on the JDK. Absence of events does not prove all blocking unmounts cleanly; verify the event is enabled with suitable thresholds.

### Tracing Pinned Threads on Certain JDKs

Some JDK versions support the diagnostic option:

~~~bash
-Djdk.tracePinnedThreads=full
~~~

This option can print stack traces when virtual thread pinning is detected. Availability and behavior depend on the JDK version; check runtime documentation. This is an investigation aid, not a long-term production default due to high log volume and overhead.

## 13. Thread Dumps and Virtual Threads

Traditional `ThreadMXBean` focuses on platform threads; do not use `getThreadCount()` to infer live virtual thread count.

On JDK 21+, `jcmd` supports a new thread dump format that can include virtual threads:

~~~bash
jcmd <PID> Thread.dump_to_file -format=json threads.json
~~~

Syntax and visibility depend on the JDK. JSON dumps can grow large when virtual thread counts are high; check disk capacity, permissions, and overhead before running in production.

Traditional dumps like `Thread.print` remain useful for viewing platform/carrier threads, though they are not a complete inventory of virtual threads. Combine JFR, virtual-thread-aware dumps, and application-level metrics.

When reading dumps, distinguish:

- Carrier platform threads running native calls.
- Virtual threads waiting on permits or connections.
- Virtual threads parked inside Java blocking APIs.
- Runnable virtual threads waiting for carriers.
- Virtual threads pinned in native/monitor regions.

## 14. Reading Incident Patterns

| Symptom | Likely Cause | Evidence to Check |
|---|---|---|
| High virtual thread count, steady carrier pool, normal latency | Many I/O-waiting tasks unmounting effectively | JFR and stable throughput |
| Waiting virtual threads rising, pinned events rising | Native/foreign calls or pinning regions holding carriers | JFR `VirtualThreadPinned` and stack traces |
| Busy carriers, high CPU, low pinned events | CPU-bound native/Java work | CPU profiles, native profiling |
| Busy carriers, low CPU, high native call durations | Native blocking or drivers waiting on I/O | Native stacks, driver logs, JFR |
| Connection pool pending count rising | Virtual threads waiting on database connections | Pool metrics, query duration, max connections |
| Semaphore waits rising | Native concurrency cap reached | Permit usage, wait time, call duration |
| Caller times out yet worker remains alive | Native call ignores interrupts | Worker stacks, native API cancellation contract |
| Native memory grows with in-flight tasks | Each call holds native buffers/handles | Native allocation metrics, lease duration |
| Intermittent data corruption after resume | Library relies on OS thread/TLS or thread affinity | Vendor docs, thread identity, reproducible tests |

## 15. Mitigations When Pinning or Long Blocking Is Found

**Prefer virtual-thread-friendly APIs.** If a library offers a newer version using compatible Java socket/channel APIs, upgrading may let blocking I/O unmount.

**Shorten native calls.** Break work into smaller steps if the library contract allows; avoid holding carriers across unnecessary external waits.

**Use asynchronous APIs.** If a dependency offers callbacks or `CompletionStage` without blocking threads during I/O, held carriers can drop. Still bound in-flight operations and buffers.

**Isolate via bounded platform-thread executors.** Dedicate a finite worker group for native libraries that cannot unmount or require thread affinity.

**Bound concurrency.** Use semaphores, bounded executors, connection pools, or admission control. Choose limits based on dependency capacity.

**Configure timeouts and cancellation.** Use driver/native API timeouts where available. Caller timeouts do not mean native workers stopped.

**Upgrade JDK when appropriate.** JDK 24 removes monitor pinning across many scenarios via JEP 491; native/foreign calls can still hold carriers.

**Avoid blindly raising scheduler parallelism.** Adding carriers increases native threads and memory budgets; if the dependency or native library is the bottleneck, more carriers may simply add overload concurrency.

## 16. Compatibility Testing Before Production Rollout

A library can work properly with platform threads yet fail under virtual threads due to pinning, thread affinity, TLS, or cancellation. Test against the exact JDK and driver versions.

Scenarios to include:

1. Run a short native call and measure latency.
2. Run a native call with controlled wait times.
3. Gradually ramp up concurrent virtual thread calls.
4. Observe JFR `VirtualThreadPinned` and carrier utilization.
5. Set short timeouts and verify whether native calls actually stop.
6. Interrupt virtual threads mid-native call.
7. Verify native TLS or thread-affine contexts if used by the library.
8. Verify buffers/handles remain alive until native code completes.
9. Test shutdown while native calls are active.
10. Measure p95/p99, throughput, native memory, OS thread counts, and downstream saturation.

Keep JDK, driver version, pool settings, and workload fixed when comparing. Change one factor at a time to isolate root causes.

## 17. Combined Example: Virtual Threads Calling a Native Image Codec

Suppose an API receives images and calls a native library to decode them. The native codec can block on file reads or internal locks; each call also allocates a native buffer.

A possible design:

1. Use virtual threads for request orchestration and compatible Java I/O.
2. Use a semaphore to bound concurrent native codec calls.
3. Set an acquisition timeout for permits.
4. Allocate buffers/segments inside a scope with clear lifetime.
5. Never return buffers to pools while native calls still access them.
6. Use a platform-thread executor if the codec requires thread affinity or frequently pins carriers.
7. Monitor native call duration, pinned duration, permit wait, native memory, and p95/p99.
8. When requests time out, call the codec's cancellation API if available; never assume interrupts stop native code.

~~~mermaid
flowchart TD
    A[Virtual thread receives request] --> B[Acquire native permit]
    B --> C{Permit available?}
    C -- No --> D[Timeout or return overload error]
    C -- Yes --> E[Prepare buffer/segment]
    E --> F[Native codec call]
    F --> G{Native call completes?}
    G -- Yes --> H[Read result]
    G -- No --> I[Timeout/cancel via API]
    H --> J[Release buffer and permit]
    I --> K[Wait for confirmation native call stopped]
    K --> J
    J --> L[Return response]
~~~

The diagram emphasizes that permits and buffers must remain held until the native call stops using them. If a caller times out while the native call keeps running, never release resources early.

## 18. Library and Driver Evaluation Checklist

- [ ] Identified JDK version and virtual thread scheduler implementation.
- [ ] Identified whether libraries call JNI, FFM, or native code.
- [ ] Measured native call durations and blocking times.
- [ ] Inspected JFR `VirtualThreadPinned`.
- [ ] Distinguished pinning from CPU-bound carrier execution.
- [ ] Checked `synchronized` behavior for JDK 21–23 vs. JDK 24+.
- [ ] Checked whether drivers use native TLS or require thread affinity.
- [ ] Verified virtual threads can resume on other carriers without breaking library contracts.
- [ ] Bounded native call concurrency.
- [ ] Configured timeouts/backpressure on queues and permit waits.
- [ ] Configured connection pools with max size and acquisition timeouts.
- [ ] Established clear ownership for native memory, direct buffers, and handles.
- [ ] Verified interruption/cancellation on real drivers/native APIs.
- [ ] Ensured caller timeouts do not release buffers/permits while native calls remain active.
- [ ] Evaluated isolating native calls on bounded platform executors if needed.
- [ ] Tested shutdown with active native calls.
- [ ] Collected metrics for pinned duration, native call duration, in-flight count, queue wait, and downstream latency.

## Conclusion

Virtual threads enable handling many blocking tasks with fewer platform threads, yet they cannot unmount along every call path. While executing native methods or FFM downcalls, virtual threads continue holding carriers; if native code blocks long, carriers are held long as well. Monitor-based pinning improved in JDK 24 via JEP 491, though native calls still require dedicated evaluation.

Drivers and libraries must be verified by exact version, blocking API behavior, thread affinity, native TLS, timeouts, and cancellation. Bound native concurrency with semaphores or bounded platform-thread executors, scope connections/buffers explicitly, and retain resources until native operations genuinely finish.

Use JFR `VirtualThreadPinned`, virtual-thread-aware thread dumps, native profiling, and pool/dependency metrics to identify root causes. Virtual threads reduce task creation overhead, yet CPUs, carriers, native memory, sockets, connections, and driver capacities remain finite. Explicit load bounds and lifecycle designs are what let applications rely on virtual threads stably.
