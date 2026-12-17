# Pinning and Differences When Using synchronized Across JDK Versions

Virtual threads enable Java applications to create huge numbers of logical threads at a significantly lower cost than creating one platform thread per task. When a virtual thread waits on a JVM-supported blocking operation, the runtime can typically **unmount** the virtual thread from the platform thread carrying it (the carrier thread). The carrier is freed to run another virtual thread while the previous task waits on I/O, a timer, or a signal.

**Pinning** occurs when a virtual thread cannot unmount from its carrier for a period of time. The carrier remains held by that virtual thread, even while the virtual thread is waiting. If many virtual threads pin and wait simultaneously, available carriers drop; the application can lose the scalability benefits that virtual threads provide.

An important change arrived in JDK 24: JEP 491 allows virtual threads to unmount when blocked inside a `synchronized` method/block or when waiting to acquire a monitor. On JDK 21–23, blocking in these situations can pin the virtual thread to its carrier. Starting in JDK 24, monitors are no longer a source of pinning in that way. However, when a virtual thread executes a native method or foreign function, the carrier can still be held until the native call completes.

This lesson belongs to the **Virtual Threads** chapter of the RUNTIME_JVM_RUNTIME module. It focuses on mount/unmount mechanics, pinning before and after JDK 24, diagnostics, and designing code to maintain scalability.

## 1. Virtual threads, carrier threads, and mount/unmount

### 1.1 Virtual threads are not dedicated OS threads

A virtual thread is a `Thread` object managed by the JVM. The JVM schedules virtual threads onto platform threads, usually called **carrier threads**. Carrier threads are real OS threads scheduled by the operating system.

Conceptual model:

~~~text
Application tasks
   |       |       |
   v       v       v
Virtual thread 1  Virtual thread 2  Virtual thread 3
          \          |          /
           \         |         /
            JVM virtual-thread scheduler
                    |
          Carrier platform threads
                    |
               OS scheduler
~~~

One carrier can sequentially run many virtual threads. A virtual thread is not permanently bound to a carrier; it can be mounted when starting execution and unmounted when waiting on an operation managed by the JVM.

### 1.2 Mount and unmount

- **Mount:** the JVM attaches a virtual thread onto a carrier to execute Java code.
- **Unmount:** the JVM saves the virtual thread's continuation state and frees the carrier to run another virtual thread.
- **Remount:** when the wait condition is satisfied, the scheduler can mount the virtual thread onto a carrier to continue.

For example, a virtual thread performing a socket read may have to wait for data. With I/O APIs integrated with the virtual-thread scheduler, the JVM can unmount the virtual thread during the wait. When data is ready, the virtual thread is scheduled to continue.

This differs from traditional platform threads: if a platform thread blocks in I/O, the OS thread is generally held in a waiting state. Virtual threads allow the JVM to decouple a task's waiting state from the carrier in many scenarios.

### 1.3 Scheduler and carrier pool

In HotSpot, the virtual-thread scheduler is commonly implemented on top of `ForkJoinPool`. Parallel carrier count and scheduler behavior are influenced by JVM and runtime configuration. The carrier pool is not a thread pool that applications should manage themselves per request.

Virtual threads suit workloads with many concurrent tasks that spend most of their time waiting on I/O or resources. They do not automatically make CPU-bound computation run faster. If you create millions of virtual threads to run continuous heavy calculations, the CPU limit remains core count and machine processing power.

## 2. What is pinning?

Pinning is the state where a virtual thread cannot unmount from its carrier when it needs to wait. When a virtual thread is pinned, the corresponding carrier remains occupied until the virtual thread can resume and leave the pinning region.

Pinning does not make a program semantically incorrect. It primarily impacts scalability: carriers are held by waiting tasks, leaving the scheduler fewer carriers to run other virtual threads.

### 2.1 What happens when not pinned?

~~~mermaid
sequenceDiagram
    participant VT as Virtual thread
    participant S as Scheduler
    participant C as Carrier
    participant IO as I/O system

    S->>C: Mount VT onto carrier
    VT->>IO: Perform socket read
    IO-->>VT: No data yet, must wait
    VT->>S: Unmount and park
    Note over C: Carrier released
    S->>C: Mount another virtual thread
    IO-->>S: Data ready
    S->>C: Remount VT to continue
~~~

When unmounting succeeds, the carrier can continue serving other work while the virtual thread waits.

### 2.2 What happens when pinned?

~~~mermaid
sequenceDiagram
    participant VT as Virtual thread
    participant C as Carrier
    participant IO as Native/blocking operation
    participant S as Scheduler

    S->>C: Mount VT onto carrier
    VT->>IO: Call operation that can block
    Note over VT,C: VT is pinned; cannot unmount
    IO-->>VT: Completes after a wait
    VT->>C: Continue then exit pinning region
    C->>S: Carrier returns to scheduler
~~~

When many virtual threads are pinned at once, carriers can be exhausted. Other virtual threads must wait for a carrier even if they only need to run a brief piece of Java code.

### 2.3 Pinning vs. monitor contention

Monitor contention occurs when a thread wants to enter a `synchronized` region, but the monitor is held by another thread. Pinning is an issue tied to a virtual thread's ability to unmount from its carrier.

The two issues can appear together, yet they are not identical:

- Monitor contention makes threads wait on a lock and reduces throughput because the critical section is serialized.
- Pinning causes carriers to be held while a virtual thread waits, making it harder for other tasks to run.

JDK 24 reduces monitor-related pinning, but it does not turn monitors into contention-free locks. If one thread holds a monitor for a long time, other threads still must wait for the monitor.

## 3. Why did synchronized use to cause pinning?

### 3.1 Behavior on JDK 21–23

Virtual threads were standardized in JDK 21. On JDK 21, 22, and 23, a virtual thread can be pinned when it blocks inside a `synchronized` method or `synchronized` block, or when it must wait to acquire a monitor. In these situations, the JVM cannot unmount the virtual thread from the carrier under that implementation.

The key condition is that the virtual thread actually needs to wait while inside a `synchronized` region or waiting for a monitor. Simply entering `synchronized`, performing a few quick non-blocking calculations, and exiting does not keep the carrier pinned throughout the method.

Example:

~~~java
final class RemoteCache {
    private final Object lock = new Object();
    private final RemoteClient client;

    RemoteCache(RemoteClient client) {
        this.client = client;
    }

    Response load(String key) throws IOException {
        synchronized (lock) {
            // May block while waiting for network response.
            return client.fetch(key);
        }
    }
}
~~~

If `fetch` performs blocking I/O supported by the virtual-thread runtime, yet the virtual thread holds the monitor, on JDK 21–23 it can be pinned to the carrier during the wait. If very many requests hit this code path simultaneously, the carrier pool can become occupied.

### 3.2 Waiting to acquire a monitor can also pin

Suppose virtual thread A holds a monitor and blocks. Virtual thread B reaches the same `synchronized` block and must wait for A to release the monitor. On JDK 21–23, waiting for the monitor can also pin B. Thus a critical section holding a monitor for a long time can occupy multiple carriers: one carrier for the thread holding the monitor and others for threads waiting on the monitor.

### 3.3 synchronized does not automatically cause pinning

The following cases should not be conflated:

| Scenario | On JDK 21–23 |
|---|---|
| Enter `synchronized`, update a few fields, and exit right away | No pinning merely from using `synchronized`; thread does not block in the region. |
| Call `Thread.sleep()` while holding the monitor | Virtual thread is pinned for the blocking duration. |
| Wait on unmountable I/O while holding the monitor | Virtual thread can be pinned because it is inside a `synchronized` region. |
| Wait to acquire a monitor held by another thread | Virtual thread can be pinned while waiting for the monitor. |
| Block outside `synchronized` in a virtual-thread-supported API | Can usually unmount if no other pinning cause is present. |

Pinning is a property of an execution situation, not a permanent label on a method just because it carries the `synchronized` keyword.

## 4. JDK 24 and JEP 491: synchronized no longer pins virtual threads

### 4.1 Key change

JEP 491, **Synchronize Virtual Threads without Pinning**, was integrated into JDK 24. The JVM changed monitor management so virtual threads can unmount when:

- Executing inside a `synchronized` method or `synchronized` block and encountering a blocking operation.
- Waiting to acquire a monitor currently held by another thread.

The JVM still preserves monitor ownership and `synchronized` semantics when a virtual thread unmounts and remounts. A virtual thread can continue owning a monitor while unmounted from any carrier. The carrier is freed for the scheduler to use for other virtual threads.

### 4.2 Monitor ownership is still preserved

Unmounting does not mean the virtual thread releases the monitor. If virtual thread A holds a monitor and then blocks, the monitor still belongs to A. Thread B wanting to enter the same `synchronized` region must still wait for A to release the monitor.

The difference lies with the carrier:

- Before JDK 24, A could hold both the monitor and the carrier while blocking.
- From JDK 24, A can keep the monitor yet unmount from the carrier while blocking.
- B still waits for the monitor, but the JVM can unmount B while waiting, freeing B's carrier.

Therefore JEP 491 solves monitor-induced pinning; it does not make critical sections execute in parallel and does not eliminate lock contention.

### 4.3 Example before and after JDK 24

~~~java
final class ReportService {
    private final Object lock = new Object();
    private final RemoteClient client;
    private Report cached;

    ReportService(RemoteClient client) {
        this.client = client;
    }

    Report refresh() throws IOException {
        synchronized (lock) {
            cached = client.fetchReport();
            return cached;
        }
    }
}
~~~

| Runtime | Behavior when `fetchReport` blocks inside `synchronized` |
|---|---|
| JDK 21–23 | Virtual thread can be pinned to its carrier until the blocking operation completes. |
| JDK 24 and later | Virtual thread can unmount despite holding the monitor; the carrier can run another virtual thread. |

Code can remain unchanged between versions and stay correct regarding monitor semantics. However, performance and scalability under load can differ.

### 4.4 Do not interpret JEP 491 as removing all pinning

JEP 491 eliminates a major source of pinning related to monitors. Virtual threads can still be pinned when executing native code, such as native methods or foreign function calls. Native boundaries in the application still need examination.

## 5. Cases that can still pin after JDK 24

### 5.1 Native methods

When a virtual thread is executing a native method, the JVM cannot arbitrarily save continuation state and unmount it midway as it does when blocking in a supported Java API. The carrier typically must stay attached to the virtual thread until the native call returns.

Example:

~~~java
final class NativeLibrary {
    static native int readFromDevice();
}

int read() {
    // Native method may block inside the native library.
    return NativeLibrary.readFromDevice();
}
~~~

If the native method spends a long time waiting on a device or I/O, the carrier is held. On JDK 24, JEP 491 does not remove this limitation.

### 5.2 Foreign Function & Memory API

The Foreign Function & Memory (FFM) API lets Java invoke native functions via downcall handles. While executing a foreign function, a virtual thread can be pinned until the native call finishes.

~~~java
// Illustration: calling a native function via an FFM downcall handle.
int result = (int) nativeHandle.invokeExact(argument);
~~~

This snippet only illustrates the call site; creating `Linker`, `FunctionDescriptor`, and `MethodHandle` depends on the actual native signature. If a native function can block for a long time, treat it as a boundary risking carrier retention.

### 5.3 Native code calling back into Java

Some native libraries invoke Java callbacks while native frames remain active. The call stack structure and native state can prevent the virtual thread from unmounting like a normal Java blocking path. Inspect the total duration of the native call and callbacks, not just the final Java method invoked.

### 5.4 Pinning vs. CPU-bound execution

A virtual thread running continuous CPU-bound computations still occupies a carrier because it is running, yet that is not necessarily pinning. Pinning refers to the inability to unmount when needing to yield the carrier. CPU-bound tasks keep carriers busy because there is no wait point; native calls or monitor blocking hold carriers while the task is waiting.

Distinguishing these two cases helps choose the right fix: bound concurrency for CPU-bound work, whereas pinning requires finding unmountable blocking paths.

## 6. Impact of pinning on scalability

### 6.1 Carrier starvation

Suppose the scheduler has a finite number of carriers. If many virtual threads get pinned while waiting on I/O or monitors, the carrier pool can run out of free carriers to execute other virtual threads.

Example of a service receiving thousands of requests:

1. Each request runs in a virtual thread.
2. Many requests enter a `synchronized` region.
3. Each request invokes a blocking API while holding the monitor.
4. On JDK 21–23, the virtual threads can pin carriers.
5. Carriers are held while requests wait; new requests struggle to run even if they only need a short snippet of Java code.

This is why an application can create very many virtual threads yet fail to achieve expected scalability.

### 6.2 Pinning can raise latency without high CPU

When carriers are held by waiting virtual threads, the CPU may be underutilized. Other requests are still delayed due to lack of available carriers to run on. Hence, low CPU utilization does not rule out carrier starvation.

Observe simultaneously:

- Runnable, parked, and pinned virtual thread counts.
- Carrier thread activity.
- Wait times on I/O, locks, and native calls.
- Request queue depth, throughput, and p95/p99 latency.
- JFR events for virtual thread pinning.

### 6.3 Monitor contention still exists on JDK 24

JDK 24 allows virtual threads to unmount while waiting on a monitor, yet the monitor remains an exclusive lock. If a thread holds a monitor for 500 ms due to a remote service call, other threads wanting to enter that region still wait 500 ms or more.

JEP 491 frees carriers during waits; it does not shorten critical sections, does not increase parallelism of the protected resource, and does not solve overly broad locking designs.

## 7. Designing code for JDK 21–23

If an application must run on JDK 21, 22, or 23, reduce the chance of virtual threads blocking inside monitors.

### 7.1 Do not hold synchronized across I/O

Risky design:

~~~java
synchronized (lock) {
    Response response = remoteClient.fetch();
    cache.put(response.id(), response);
}
~~~

If `fetch` blocks, the virtual thread can pin its carrier. Additionally, holding a lock throughout a network call makes other threads wait a long time.

A better design separates the I/O operation from the critical section:

~~~java
Response response = remoteClient.fetch();

synchronized (lock) {
    cache.put(response.id(), response);
}
~~~

This example is only valid if business logic allows fetching outside the lock and data is validated upon updating. If an invariant must be preserved between checking and fetching, design an explicit protocol rather than mechanically moving code outside the lock.

### 7.2 Use ReentrantLock when a parkable lock is needed

`ReentrantLock` builds on Java synchronization primitives and can coordinate with the virtual-thread scheduler when threads park waiting for the lock. On JDK 21–23, this can be an option when code must wait while holding a logical lock, though semantics must be weighed and `unlock` must always happen in `finally`.

~~~java
private final ReentrantLock lock = new ReentrantLock();

Response refresh() throws IOException {
    lock.lock();
    try {
        return remoteClient.fetch();
    } finally {
        lock.unlock();
    }
}
~~~

This is just an example of a parkable lock API; holding `ReentrantLock` across network I/O still elongates the critical section and serializes callers. Whenever possible, avoid holding any lock across I/O.

Do not replace all `synchronized` blocks with `ReentrantLock` merely to dodge pinning. Replace them when you need capabilities like timed `tryLock`, interruptible acquisition, fairness, or condition variables and understand the contract.

### 7.3 Keep critical sections short

Operations suited for inside `synchronized` typically include:

- Reading/writing a small set of fields to maintain an invariant.
- Updating internal data structures.
- Capturing a small snapshot.
- Checking and mutating state briefly.

Avoid performing inside critical sections:

- Socket/database/network I/O.
- Waiting on queues, semaphores, or `Future`s.
- Sleeping or waiting on timers.
- Calling native libraries that may block.
- Invoking external callbacks with uncontrolled behavior.
- Performing long computations that do not need monitor protection.

## 8. Designing code for JDK 24 and later

### 8.1 synchronized remains a valid choice

After JDK 24, there is no need to replace `synchronized` purely out of concern for pinning when virtual threads block inside monitors. JEP 491 changes how the JVM manages monitors so virtual threads can unmount in those cases.

Continue using `synchronized` if:

- The monitor clearly expresses ownership and invariants.
- The critical section is small and readable.
- Extra features of the `Lock` API are not needed.
- Code needs broad compatibility with standard Java libraries.

### 8.2 Still avoid holding locks across I/O

Even though JDK 24 removes `synchronized`-induced pinning, holding a monitor across I/O still has drawbacks:

- Other threads still cannot enter the critical section.
- A slow request can hold the lock for a long time.
- Throughput of the protected resource remains bounded.
- Deadlocks can occur if lock ordering is inconsistent.
- Tail latency for callers can increase.

JEP 491 solves carrier retention; it does not turn long monitor holding into good design.

### 8.3 Do not depend on JDK 24 if a library must run on older JDKs

If a library is distributed to applications running JDK 21–23, keep designing for the limitations of those runtimes or explicitly define the minimum required version. A code path tested only on JDK 24 can hide pinning on JDK 21–23.

## 9. Differences table across JDK versions

| Version | Virtual threads | Blocking inside synchronized | Native/foreign calls |
|---|---|---|---|
| JDK 19–20 | Virtual threads in preview stage; should not be treated as a stable baseline for new applications. | Can pin when blocking inside `synchronized` or waiting on a monitor. | Can hold carrier while native code executes. |
| JDK 21–23 | Virtual threads standardized. | Can pin when blocking inside `synchronized` method/block or waiting on a monitor. | Can still pin. |
| JDK 24 and later | Virtual threads continue to be supported; JEP 491 changes monitor handling. | No longer pins solely for blocking inside `synchronized` or waiting on a monitor. | Can still pin when executing native methods/foreign functions. |

JDK updates may introduce additional runtime changes. When analyzing production, identify the exact vendor, update version, and VM flags rather than just noting "Java 21" or "Java 24".

## 10. Diagnosing virtual-thread pinning

### 10.1 Java Flight Recorder

JFR provides the **jdk.VirtualThreadPinned** event to record instances where a virtual thread is pinned long enough per the event/recording threshold. Events typically include thread info and stack traces to help identify the involved code region.

Start a recording with the application:

~~~bash
java -XX:StartFlightRecording=filename=virtual-threads.jfr,settings=profile,duration=120s -jar service.jar
~~~

Or attach to a running process:

~~~bash
jcmd <pid> JFR.start name=virtual-threads settings=profile duration=120s filename=virtual-threads.jfr
~~~

Print pinning events if recorded:

~~~bash
jfr print --events jdk.VirtualThreadPinned virtual-threads.jfr
~~~

In Java Mission Control, locate `VirtualThreadPinned` events and inspect stack traces. Correlate them with thread park, socket I/O, native method, lock contention, and request latency events.

Events are an observation mechanism governed by recording configuration; seeing zero events does not prove the application never pins. Check whether the event is enabled, whether the threshold is suitable, and whether the workload reproduces the condition.

### 10.2 Diagnostic property on JDK 21–23

On early JDKs with virtual threads, you can use:

~~~bash
java -Djdk.tracePinnedThreads=full -jar service.jar
~~~

This property can print stack traces when a virtual thread is pinned in runtime-supported diagnostic cases. The value `short` can be used for abbreviated output on some versions.

This is a version-dependent diagnostic mechanism and should not be considered a stable API. On newer JDKs, prefer JFR and check current runtime documentation to see how the property behaves. JDK 24 eliminates monitor-induced pinning, so do not expect the property to report `synchronized` pinning cases as on JDK 21–23; native/foreign pinning still requires observation.

### 10.3 Thread dumps

Thread dumps help show where platform/carrier threads are running or held and which virtual threads have related stacks. How virtual threads are displayed depends on the JDK version and dump format.

You can use:

~~~bash
jcmd <pid> Thread.dump_to_file -format=json threads.json
~~~

JSON thread dumps on supported JDKs can help analyze virtual thread counts and states. Do not assume one command or dump schema is identical across every version; check `jcmd` help for your running runtime.

### 10.4 Distinguishing pinning from other slowdown causes

| Symptom | Likely cause | How to verify |
|---|---|---|
| JFR shows `VirtualThreadPinned` with stack inside `synchronized` on JDK 21–23 | Monitor pinning. | Upgrade to JDK 24+ or change critical section/lock design; compare carrier utilization. |
| JFR shows pinning inside a native method | Native call holding carrier. | Check native library, call duration, and feasibility of non-blocking/asynchronous APIs. |
| High CPU, carriers running continuously, little parking | CPU-bound workload. | CPU profile; bound parallelism for compute tasks. |
| Many threads waiting on the same monitor without pin events | Lock contention. | Inspect monitor/lock profiling; shorten critical section. |
| Virtual threads parked on I/O, carriers still serving other tasks | Blocking unmounted successfully. | Correlate JFR and throughput; this is expected behavior. |

## 11. Example of investigating and fixing an endpoint

Suppose an endpoint creates one virtual thread per request:

~~~java
try (var executor = Executors.newVirtualThreadPerTaskExecutor()) {
    server.handleRequests(request -> executor.submit(() -> service.handle(request)));
}
~~~

Service:

~~~java
final class InventoryService {
    private final Object lock = new Object();
    private final DatabaseClient database;
    private Map<String, Item> cache = new HashMap<>();

    Item find(String id) throws SQLException {
        synchronized (lock) {
            Item item = cache.get(id);
            if (item != null) {
                return item;
            }

            Item loaded = database.load(id);
            cache.put(id, loaded);
            return loaded;
        }
    }
}
~~~

### 11.1 On JDK 21–23

On a cache miss, the virtual thread calls `database.load()` inside the `synchronized` block. Even if the driver performs blocking I/O through a path supported by the virtual-thread runtime, the virtual thread can still be pinned because it holds the monitor.

Many concurrent cache misses can lead to:

- One virtual thread holding the monitor while waiting on the database.
- Other virtual threads waiting on the same monitor.
- Carriers becoming pinned in monitor-wait scenarios.
- Other requests struggling to get scheduled even when they do not immediately need the database.

### 11.2 On JDK 24+

JEP 491 allows virtual threads to unmount while waiting on a monitor or blocking inside a `synchronized` region. Carriers are freed while virtual threads hold or wait on monitors.

However, only one thread can enter the critical section at a time. The first cache miss still holds the lock across database I/O; other requests must still wait. Cache path latency and throughput may remain poor.

### 11.3 Redesigning to avoid holding locks across I/O

One approach is using a concurrent map and `computeIfAbsent` if the loader has matching semantics:

~~~java
final class InventoryService {
    private final DatabaseClient database;
    private final ConcurrentMap<String, Item> cache = new ConcurrentHashMap<>();

    Item find(String id) {
        return cache.computeIfAbsent(id, key -> {
            try {
                return database.load(key);
            } catch (SQLException e) {
                throw new CompletionException(e);
            }
        });
    }
}
~~~

This is a design example, not a mechanical drop-in replacement for every cache. `ConcurrentHashMap`'s mapping function should be brief and must not recursively update the same map in a way that violates its contract. If database I/O is long, keeping computation inside the map update can create contention for the affected key/bin. Consider caching libraries with loading semantics, single-flight requests, asynchronous loading, or a protocol separating I/O from state updates.

Another design:

1. Read the cache under brief protection.
2. On a miss, perform database I/O outside the lock.
3. Re-enter a brief protected region to update the cache.
4. Handle races when multiple requests load the same key concurrently, if business logic requires single-load behavior.

The key is to clearly define consistency, duplicate loads, and ownership. Avoid holding monitors across I/O merely to simplify a snippet if it serializes all requests.

## 12. Migration when upgrading the JDK

When upgrading from JDK 21–23 to JDK 24 or newer:

1. Record baseline pinning events and carrier utilization on the older version.
2. Check release notes and confirm the runtime is actually JDK 24+ with JEP 491.
3. Re-run representative workloads; compare JFR `VirtualThreadPinned` events and latency.
4. Identify remaining pinning in native methods or foreign function calls.
5. Keep design optimizations that reduced lock contention and monitor hold durations.
6. Audit third-party libraries for long native calls or native callbacks.
7. Re-measure p95/p99, throughput, busy carrier count, and queue depth.

There is no need to replace all `synchronized` blocks just because the application uses virtual threads. If the application's minimum supported JDK remains 21–23, preserve compatibility on those versions or raise the baseline intentionally.

## 13. Common misconceptions

| Misconception | Correct understanding |
|---|---|
| Using `synchronized` anywhere pins virtual threads. | On JDK 21–23, pinning occurs when a virtual thread blocks inside `synchronized` or waits on a monitor; briefly entering/exiting does not inherently pin. |
| JDK 24 makes `synchronized` non-locking. | Monitors remain exclusive and contention still exists; only the virtual thread's ability to unmount changes. |
| JDK 24 removes all pinning. | Native methods and foreign function calls can still hold carriers. |
| Pinning makes code incorrect. | Pinning primarily affects scalability and carrier availability; it does not alter Java semantics. |
| Blocked virtual threads always hold carriers. | Many integrated blocking APIs can unmount virtual threads from their carriers. |
| Low CPU means the virtual-thread scheduler has no issues. | Carriers may be held by waiting/pinned virtual threads, dropping throughput despite low CPU. |
| Replacing `synchronized` with `ReentrantLock` is always better. | The choice depends on JDK, semantics, lock scope, and profiling; JDK 24 eliminates monitor pinning. |
| JEP 491 makes holding locks across network I/O good practice. | Carriers may be freed, yet the lock remains held and callers still wait. |
| No JFR pin events means pinning definitely does not occur. | Events might be disabled, thresholds mismatched, or the workload did not reproduce it. |
| CPU-bound tasks are also pinning. | CPU-bound tasks hold carriers because they are running; pinning is the inability to unmount when needing to wait. |

## 14. Design and operations checklist

- Identify the minimum JDK and the actual production JDK.
- Distinguish virtual threads from carrier platform threads.
- Locate blocking operations inside `synchronized` regions on JDK 21–23.
- Avoid holding monitors across network/database I/O when avoidable.
- On JDK 24+, do not replace `synchronized` solely out of monitor-pinning concern; still optimize lock scope and contention.
- Check native methods and FFM downcalls because they can still hold carriers.
- Use JFR `VirtualThreadPinned` and thread dumps to find pinning stacks.
- Do not draw conclusions from CPU utilization alone; correlate carrier availability, queue depth, and latency.
- Measure before and after on workloads with representative concurrency and blocking behavior.
- Preserve monitor semantics, lock ordering, cache consistency, and error handling when refactoring.

## 15. Key takeaways

- Virtual threads run on carrier platform threads and can mount/unmount during JVM-supported blocking operations.
- Pinning keeps a virtual thread attached to its carrier when it cannot unmount; widespread pinning can exhaust available carriers.
- On JDK 21–23, virtual threads can pin when blocking inside a `synchronized` method/block or waiting on a monitor.
- JEP 491 in JDK 24 lets virtual threads unmount when blocking in `synchronized` or waiting to acquire a monitor, while preserving monitor ownership.
- JDK 24 does not remove monitor contention: other threads must still wait for the monitor to be released.
- Native methods and foreign function calls can still pin virtual threads because the JVM cannot arbitrarily unmount while native code executes.
- CPU-bound execution holds carriers because it is running, which is not the same as pinning.
- On JDK 21–23, avoid blocking while holding monitors; consider `ReentrantLock` when appropriate semantics are needed, but prioritize shortening critical sections.
- On JDK 24+, `synchronized` remains a valid choice; no need for wholesale replacement just to avoid monitor pinning.
- Use JFR `jdk.VirtualThreadPinned`, diagnostic tools, and thread dumps to locate root causes; verify thresholds and support on your exact JDK.
- Evaluate scalability using throughput, tail latency, carrier utilization, and lock contention, not just virtual thread counts.
