# Limits of `System.gc()` and Misconceptions About Collection Timing

When noticing heap growth, many developers try calling `System.gc()` hoping the JVM will immediately free unused objects. This habit usually stems from a false assumption: that the program can explicitly dictate exactly when the Garbage Collector (GC) runs and which objects disappear upon returning from that call.

`System.gc()` is only a hint requesting the JVM to make an effort toward garbage collection. It is not a command forcing every unused object to be reclaimed immediately, does not guarantee heap drops to a specific number, and cannot fix memory leaks where objects remain reachable. Actual behavior also depends on the collector, JDK version, runtime configuration, and memory state.

Three separate things must be distinguished:

1. An object becomes unreachable under Java's rules and eligible for GC reclamation.
2. The collector actually runs and processes that object.
3. The JVM reduces committed heap capacity or returns memory to the operating system.

These three steps do not occur simultaneously and do not share the same guarantees. An object can be eligible for reclamation yet remain unprocessed; GC may run while most of the heap still holds live objects; heap used may drop while committed heap or process RSS remains unchanged.

This lesson belongs to the **GC Fundamentals** chapter of the **RUNTIME_JVM_RUNTIME** module. The module explores JVM internals from class loading, bytecode execution, JIT, memory model, and GC to threading and resource management; it also provides hands-on practice reading GC logs, thread dumps, heap dumps, and Java Flight Recorder data to diagnose errors and tune runtime behavior.

After this lesson, you will be able to:

- Explain the contract and limits of `System.gc()` and `Runtime.gc()`.
- Distinguish explicit GC requests from automatic GC trigger conditions.
- Explain why exact collection timing cannot be predicted.
- Distinguish heap used, committed, maximum, and total process memory.
- Understand how collectors, JDKs, and JVM flags affect explicit GC.
- Identify the latency, throughput, and CPU costs of invoking explicit GC.
- Explain why `System.gc()` neither fixes memory leaks nor releases native resources deterministically.
- Design tests that do not depend on GC running immediately.
- Read GC logs, JFR, class histograms, and heap dumps to investigate memory pressure.
- Choose verifiable ways to manage object and resource lifecycles.

## 1. What does `System.gc()` actually request?

Java provides the static method `System.gc()`:

~~~java
System.gc();
~~~

This call is equivalent in intent to requesting the runtime to perform garbage collection via `Runtime.getRuntime().gc()`:

~~~java
Runtime.getRuntime().gc();
~~~

The API specifies this as a suggestion that the JVM expend effort toward recycling unused objects. The JVM may ignore the request. Even if the runtime executes a GC cycle, the program has no guarantee that every unused object has been reclaimed by the time the call returns.

### A request, not a promise

`System.gc()` accepts no parameters to specify:

- Which objects or classes must be reclaimed.
- Which generation, region, or heap area must be processed.
- How long the collector is allowed to run.
- How long pauses may last.
- How much heap usage must decrease.
- What memory must be returned to the operating system.

Applications have no standard API to demand that GC reclaim a specific instance. Once strong reachability is lost, an object becomes eligible under reachability rules; when it is processed is decided by the JVM.

### Does `Runtime.gc()` provide stronger guarantees?

No. `Runtime.getRuntime().gc()` and `System.gc()` carry the exact same explicit collection request semantics. Choosing one over the other does not strengthen guarantees on timing or reclaimed object count.

~~~java
Runtime runtime = Runtime.getRuntime();

runtime.gc();  // Still merely a request to the runtime.
System.gc();   // No stronger guarantee.
~~~

Do not create wrapper methods named `forceGarbageCollection()` that mislead readers into thinking the call can reliably force exact JVM reclamation.

## 2. Three states to distinguish: eligible, collected, and memory returned

An object no longer used by business logic is not necessarily eligible for reclamation. If a path from GC roots still exists, the object remains reachable and the collector must keep it.

Once an object is no longer reachable under applicable rules, it becomes eligible for collector reclamation. Yet eligibility does not force the collector to run right away.

After the collector processes the object, heap space is freed for the JVM to reuse. Nor does that mean the JVM immediately returns that heap region to the operating system.

### Example of the three stages

~~~text
Application drops its last strong reference
                 |
                 v
        Object becomes eligible
                 |
                 | GC has not necessarily run
                 v
       Collector processes the object
                 |
                 v
        Heap space becomes reusable
                 |
                 | May remain committed to JVM
                 v
    JVM may or may not return memory to OS
~~~

### Object becomes eligible for reclamation

~~~java
byte[] payload = new byte[20_000_000];

process(payload);

payload = null;
~~~

Once no other references hold the array, the object can become unreachable. However, if `process()` stored `payload` in a cache or another task, the object stays reachable.

Assigning `null` removes only one specific reference edge. It does not prove all retention paths to the object have disappeared.

### Collector processes the object

GC can run when the JVM deems necessary based on allocation pressure, occupancy, heap regions, pause targets, and collector strategy. Calling `System.gc()` can influence that decision, yet offers no guarantee a specific object will be processed immediately.

### Heap space becomes reusable

After an object is reclaimed, the JVM can reuse that space for subsequent allocations. Committed heap may still remain unchanged because the JVM anticipates needing the space again.

### Memory returned to the operating system

Uncommitting or returning regions to the operating system is a separate decision made by the JVM and collector. It depends on configuration, heap-shrinking capability, timing, region sizes, and runtime policies.

Therefore, seeing process RSS stay flat after GC does not prove GC failed to reclaim objects. Conversely, seeing heap used drop does not mean total process memory was returned.

## 3. Why cannot exact GC timing be predicted?

GC is part of the runtime, orchestrated according to memory state and collector policy. The application allocates, drops references, and keeps executing; the JVM decides when to collect.

Factors that commonly influence this decision:

- Allocation rate and volume of surviving objects.
- Current heap size and heap limits.
- Object distribution across generations or regions.
- Capacity to allocate in the next area.
- Pause and throughput targets.
- Active collector.
- JDK configuration and JVM flags.
- Concurrent, background, or explicit GC activity.
- Memory pressure on the process and runtime environment.

### Allocation pressure

An application allocating objects rapidly can trigger GC more frequently than one allocating sparingly. If most objects are short-lived, many can be reclaimed during young collections.

Conversely, if many objects live long and get promoted or retained in the old generation, the collector may need a different processing cycle.

### Heap occupancy

High heap utilization can motivate collection, though there is no single percentage threshold shared across all collectors. Collectors may rely on regions, allocation reserves, adaptive policies, or concurrent cycles to decide timing.

### Pause targets and throughput

Collectors balance application pause times, CPU spent on GC, and reclaimed volume. Latency-oriented configurations may accept more concurrent work; throughput-oriented configurations may make different choices.

### You cannot use sleep duration to wait for GC

~~~java
payload = null;
Thread.sleep(1_000);

System.out.println("Assume payload has been collected");
~~~

Sleeping for one second provides no guarantee that GC ran or processed the object. Nor is `Thread.sleep()` a synchronization mechanism with the collector.

If you need to observe memory trends, track GC events and heap metrics over time rather than inferring from fixed delays.

## 4. Common false assumptions about `System.gc()`

| Assumption | Reality |
|---|---|
| `System.gc()` forces the JVM to collect immediately. | It is a hint request; the JVM may ignore it. |
| When the call returns, all unreachable objects are gone. | There is no guarantee for specific objects or exact reclaimed volume. |
| Calling `System.gc()` always lowers heap used. | Live objects, reference processing, and collector behavior can keep used higher than expected. |
| If heap used drops, process RSS must drop. | Committed heap and native memory can still be retained. |
| Calling it repeatedly reclaims more memory. | Repeated calls may simply add overhead and pauses. |
| `System.gc()` fixes memory leaks. | Objects still reachable cannot be reclaimed by GC simply by calling explicit GC. |
| `System.gc()` closes files, sockets, and native handles. | GC does not replace `close()` and explicit resource management. |
| `System.gc()` is a memory barrier. | It does not replace `volatile`, `synchronized`, or happens-before mechanisms. |
| You can test `Cleaner`/finalizers with one GC call. | Processing and cleanup timing are not guaranteed. |
| Every collector handles explicit GC identically. | Behavior depends on collector, JDK, and flags. |

## 5. How do explicit GC and automatic GC differ?

**Automatic GC** is collection triggered automatically by the JVM according to the collector's strategy. This is the normal operational path for Java applications.

**Explicit GC** is a request initiated by the application or a runtime tool, such as `System.gc()`, `Runtime.gc()`, or an administrative command like `jcmd GC.run`.

These two paths can trigger different collection behavior depending on collector and configuration.

### Automatic collection

The JVM can trigger young collections, mixed collections, concurrent marking, or other cycles when runtime conditions warrant.

Applications do not need to call `System.gc()` after allocating many objects. The collector already tracks allocations and manages the heap.

### Explicit collection

Upon receiving an explicit GC request, HotSpot can execute a collection action per the current collector policy. In some configurations, it can trigger a Full GC or a substantial pause. In other configurations, explicit requests can be handled concurrently or ignored completely.

Do not deduce behavior from the name `System.gc()` alone. Inspect the active collector, JDK version, flags, and actual GC logs.

### Administrative commands are not guarantees either

~~~bash
jcmd <pid> GC.run
~~~

This command sends a GC request to the target JVM. It is useful in certain controlled diagnostic situations, yet still depends on the runtime and can impact performance. Do not place it as a default step in health checks or request paths.

## 6. Behavior depends on collector and JVM configuration

Explicit GC does not execute identically across collectors. Read runtime configuration rather than relying on experience from a different host or JDK.

### HotSpot and Full GC

In some HotSpot configurations, explicit GC can lead to a Full GC. A Full GC can process broad heap scope and induce long pauses depending on the collector and heap state.

With G1, a HotSpot flag such as `ExplicitGCInvokesConcurrent` can alter how explicit requests are handled so they trigger a concurrent cycle instead of that configuration's default Full GC behavior. Check documentation for the deployed JDK and confirm with logs; do not copy flags blindly from another environment.

### Disabling explicit GC

HotSpot provides the flag:

~~~bash
-XX:+DisableExplicitGC
~~~

This flag can cause explicit GC requests such as `System.gc()` to be ignored. It is an operational option usable when applications or libraries call explicit GC and cause unwanted impact.

However, automatic GC still runs according to collector policy. Disabling explicit GC does not turn off garbage collection altogether.

### Concurrent explicit collection

Some collectors or configurations can handle explicit GC requests with a concurrent cycle or a collection mode that pauses the application less. Concurrent does not mean completely pause-free: collectors may still need brief pauses to synchronize state.

### Modern collectors

G1, ZGC, Shenandoah, and other collectors use distinct heap management strategies. How they respond to explicit GC, reclaim memory, and return committed memory to the OS depends on JDK version and configuration.

Do not take one observation from Serial GC or Parallel GC and assert it holds for ZGC or Shenandoah.

## 7. Operational costs of calling `System.gc()`

Explicit GC can impose costs even when it reclaims some memory.

### Latency and pauses

If a request triggers a major stop-the-world phase, all or most application threads can pause for the collection duration. For services with latency SLAs, a long pause can spike p99/p999 or cause request timeouts.

### Throughput

GC consumes CPU for marking, sweeping, copying, compacting, or reference processing. If explicit GC runs too often, CPU available for application work shrinks.

### Concurrent overhead

Even when a collector executes a concurrent cycle, GC still consumes CPU and memory bandwidth while the application runs. This can raise contention and cut throughput.

### Wasteful loops

~~~java
while (true) {
    createObjects();
    System.gc();
}
~~~

This pattern can trigger nonstop collections, causing pauses and burning CPU. Nor does it guarantee reachable objects disappear.

### Calling on the request path

Do not call `System.gc()` after every request finishes, after every batch completes, or whenever a cache evicts an entry. Doing so lets application code interfere with the runtime's heap management policies and can introduce unpredictable latency spikes.

If an application faces memory pressure, investigate allocation rates, retained objects, heap sizing, and collector behavior.

## 8. Why doesn't `System.gc()` fix memory leaks?

GC determines live objects based on reachability. If an object still has a valid reference path from GC roots, the collector cannot reclaim it simply because the application no longer needs it for business logic.

Example:

~~~java
class Cache {
    static final Map<String, byte[]> VALUES = new HashMap<>();

    static void put(String key, byte[] value) {
        VALUES.put(key, value);
    }
}
~~~

Each value remains reachable via `static field → map → entry → byte array`. Calling `System.gc()` does not sever this reference path.

### Common retention sources

- Unbounded static collections.
- Caches lacking eviction or TTL cleanup.
- Listeners never unregistered.
- `ThreadLocal` values not removed on thread pools.
- Executor queues retaining tasks and captured objects.
- Old class loaders still held by threads or registries.
- Unreleased JNI global references.
- Callbacks or closures holding expired request contexts.

### Investigating memory leaks

Trace paths from suspected objects back to GC roots. Heap dumps and tools like Eclipse MAT can show:

- Which objects hold large retained heap.
- Which dominator retains a group of objects.
- Whether the path to GC roots traverses a static field, thread, listener, or cache.
- How instance counts grow across snapshots.

Fix leaks by removing invalid references, bounding caches, or ending component lifecycles. `System.gc()` does not replace fixing ownership.

## 9. `System.gc()` is not a resource-closing mechanism

GC manages object memory on the Java heap. Many resources used by applications have independent lifecycles:

- File descriptors.
- Sockets and network connections.
- Database connections.
- Native memory.
- Direct byte buffers.
- Native library handles.
- Locks or sessions in external systems.

A wrapper object becoming unreachable does not mean the external resource closes right away. Cleanup based on finalization or `Cleaner` has non-deterministic timing.

### Use try-with-resources

~~~java
try (InputStream input = Files.newInputStream(path)) {
    process(input);
}
~~~

`InputStream` is closed when the block exits along control flow, including when exceptions occur. This is verifiable resource management.

### Close sockets and connections explicitly

~~~java
try (Socket socket = new Socket(host, port)) {
    communicate(socket);
}
~~~

If an API exposes `close()`, `shutdown()`, `release()`, or `dispose()`, use the lifecycle mechanism defined by that API.

### `Cleaner` is only a safety net

`Cleaner` can run cleanup when an object reaches phantom reachability, yet does not guarantee immediate execution. It fits as a backup layer for certain native resource wrappers, not as the primary resource-closing contract.

Do not call `System.gc()` hoping files, sockets, or connections will close before execution proceeds.

## 10. Finalization, `Cleaner`, and cleanup timing assumptions

In older Java versions, `finalize()` was used to request the JVM invoke a method before reclaiming an object. Finalization suffers from major problems:

- Non-deterministic execution timing.
- Can delay object reclamation.
- Can add extra memory pressure.
- Finalizers can resurrect objects by storing `this` into a reachable location.
- Finalization order across objects is not guaranteed.
- Exceptions and errors inside finalizers are hard to manage.

Finalization was deprecated for removal starting in JDK 18. Do not design new resource management around `finalize()`.

`Cleaner` is more modern, yet still executes based on reachability and lacks deterministic cleanup timing.

~~~java
import java.lang.ref.Cleaner;
import java.util.concurrent.atomic.AtomicLong;

class NativeOwner implements AutoCloseable {
    private static final Cleaner CLEANER = Cleaner.create();

    private static final class State implements Runnable {
        private final AtomicLong handle;

        State(long handle) {
            this.handle = new AtomicLong(handle);
        }

        @Override
        public void run() {
            long value = handle.getAndSet(0);
            if (value != 0) {
                releaseNativeHandle(value);
            }
        }
    }

    private final State state;
    private final Cleaner.Cleanable cleanable;

    NativeOwner(long handle) {
        state = new State(handle);
        cleanable = CLEANER.register(this, state);
    }

    @Override
    public void close() {
        cleanable.clean();
    }
}
~~~

This is an illustrative pattern. `State` must be independent and hold no strong back-reference to `NativeOwner`; otherwise, the owner can stay alive via the cleanup action. `releaseNativeHandle()` is an illustrative native call. `AtomicLong` ensures the handle is claimed once even if `close()` and the `Cleaner` action run concurrently.

### Does `System.gc()` force finalizers or `Cleaner` to run?

Do not rely on it. A GC call provides no guarantee that all finalizers or `Cleaner` actions execute before the call returns. `System.runFinalization()` is also only a best-effort request for the runtime to process pending finalizers; it creates no deterministic cleanup contract for applications.

If a resource must close promptly, call `close()` explicitly.

## 11. `System.gc()` is neither a memory barrier nor synchronization

Another misconception is that GC refreshes memory state so threads will see updated data after calling `System.gc()`.

This is false. `System.gc()` does not replace happens-before relationships in the Java Memory Model.

~~~java
// Thread A
sharedValue = 42;

// Thread B
System.gc();
System.out.println(sharedValue);
~~~

If `sharedValue` is not protected by `synchronized`, `volatile`, atomics, or safe publication, calling `System.gc()` does not guarantee Thread B sees `42`.

### Use synchronization for its intended purpose

~~~java
class SharedState {
    private volatile int value;

    void publish(int next) {
        value = next;
    }

    int read() {
        return value;
    }
}
~~~

Or use a lock:

~~~java
class SharedCounter {
    private int value;

    synchronized void increment() {
        value++;
    }

    synchronized int get() {
        return value;
    }
}
~~~

Synchronization governs visibility and ordering per the Java Memory Model. GC governs object lifetimes. Both mechanisms solve different problems.

## 12. Heap used, committed, max, and RSS are not the same

When evaluating GC effects, understand the memory metrics.

- **Heap used:** portion of the heap occupied by objects at measurement time.
- **Heap committed:** heap capacity committed by the JVM for use.
- **Heap max:** maximum heap limit the JVM is permitted to use per configuration.
- **Process RSS:** amount of process memory pages resident in RAM as reported by the OS; it includes many areas outside the Java heap.

### Runtime memory metrics

Some metrics can be read via `Runtime`:

~~~java
Runtime runtime = Runtime.getRuntime();

long used = runtime.totalMemory() - runtime.freeMemory();
long committed = runtime.totalMemory();
long max = runtime.maxMemory();

System.out.printf(
        "used=%d committed=%d max=%d%n",
        used, committed, max);
~~~

These values are snapshots at call time. They do not synchronize with GC and can change immediately afterward.

### Heap used drops while committed stays flat

Illustrative example:

| Time | Heap used | Heap committed | Heap max |
|---|---:|---:|---:|
| Before GC | 700 MB | 1,024 MB | 2,048 MB |
| After GC | 250 MB | 1,024 MB | 2,048 MB |

GC reduced occupied object space, yet the JVM kept 1,024 MB of committed heap to serve future allocations.

### Committed heap drops without RSS dropping proportionally

RSS also includes:

- Metaspace.
- Code cache.
- Thread stacks.
- Direct buffers and native allocations.
- Native libraries.
- Memory mappings.
- Runtime and other data areas.

Hence, no single metric suffices to summarize overall memory behavior.

### Returning memory to the OS depends on the runtime

Some collectors can uncommit or return regions to the operating system under certain conditions. This depends on collector, JDK, heap sizing, idle behavior, and flags.

There is no guarantee that running `System.gc()` will shrink committed heap or RSS.

## 13. Tests must not depend on GC running at a specific moment

An ordinary test should not assert that `System.gc()` makes an object disappear immediately.

Flaky-prone example:

~~~java
Object referent = new Object();
WeakReference<Object> weak = new WeakReference<>(referent);

referent = null;
System.gc();

assertNull(weak.get());
~~~

This test is unreliable because:

- The JVM may ignore explicit GC.
- GC timing is not guaranteed.
- The object may retain a temporary strong reference depending on how code is compiled or executed.
- The collector may not have processed weak references yet.
- CI environments and different JDKs can behave differently.

### If observing `ReferenceQueue`

You can build tests with timeouts and polling, yet results still depend on whether the collector executes GC during the test.

~~~java
ReferenceQueue<Object> queue = new ReferenceQueue<>();
Object value = new Object();

WeakReference<Object> weak = new WeakReference<>(value, queue);
value = null;

// System.gc() is only a hint for the runtime to attempt collection.
System.gc();

Reference<?> cleared = queue.poll();
// cleared may still be null.
~~~

Do not use such tests to validate business-logic correctness. If the goal is testing queue-processing code, decouple event handling from GC dependence and test with references/events constructed in the test.

### Testing logic independently of GC

For example, extract stale-entry cleanup into a method taking input directly:

~~~java
void removeStaleEntry(Reference<?> reference) {
    registry.remove(reference);
}
~~~

Test the registry management method directly with suitable reference objects or events. Actual GC tests belong in dedicated runtime test suites with timeouts and no assumption of an exact collection schedule.

### `Reference.reachabilityFence()`

Java provides `Reference.reachabilityFence()` to ensure an object stays strongly reachable up to the fence call. This API is useful in wrappers managing native resources when the JIT might consider the object unneeded earlier than the lexical scope a developer sees.

~~~java
try {
    useNativeHandle(owner);
} finally {
    Reference.reachabilityFence(owner);
}
~~~

A fence neither triggers GC nor waits for GC. It ensures `owner` stays reachable at least up to the fence in the calling thread's execution.

## 14. When should `System.gc()` be called?

In normal application code, calling `System.gc()` as part of business logic is rarely needed.

Situations where an explicit GC request might be considered:

- Controlled experiments observing collector behavior.
- An administrative or diagnostic tool requesting the runtime attempt collection during an operational window.
- A specialized application with measured benefits and well-understood collector/JDK effects.
- Experiments comparing GC configurations in isolated environments.

Even in these situations, treat the call as an operation with cost and no guaranteed outcome.

### When not to call it

- After every request.
- After every batch or loop iteration.
- Every time a cache entry is removed.
- Trying to cure `OutOfMemoryError` by calling it repeatedly.
- Trying to force `Cleaner` or finalizers to run before continuing.
- Synchronizing data between threads.
- Shrinking RSS before capturing metrics.
- Inside health checks or frequently invoked endpoints.

### Before considering explicit GC

1. Identify the type of memory pressure: Java heap, direct memory, metaspace, thread stacks, or native memory.
2. Measure allocation rate and surviving objects.
3. Check collector, JDK, and flags.
4. Read GC logs to see why GC is running.
5. Use heap dumps to find retained objects if a leak is suspected.
6. Measure latency and throughput before/after on a representative workload.
7. Keep a change only if results repeat and benefits outweigh costs.

## 15. Diagnosing explicit GC behavior with runtime tools

### Identify JVM flags and collector

~~~bash
jcmd <pid> VM.flags
jcmd <pid> VM.info
~~~

Verify collector, heap sizing, and explicit-GC-related flags. Settings can come from startup scripts, container images, or environment variables, so inspect the live process.

### View heap information

~~~bash
jcmd <pid> GC.heap_info
~~~

This command reports heap status at observation time. Cross-check with GC logs and time-series metrics.

### Send a controlled explicit collection request

~~~bash
jcmd <pid> GC.run
~~~

This command can ask the JVM to run GC. Use it only in environments and maintenance windows where impact has been evaluated. Do not run it repeatedly to make numbers look prettier.

### Class histogram

~~~bash
jcmd <pid> GC.class_histogram
~~~

Histograms help spot classes with high instance counts or large shallow bytes. A single histogram does not show which objects are still needed or which paths retain them.

`GC.class_histogram` can carry notable impact because the JVM must inspect the heap; depending on JDK and options, this can cause a pause or trigger collection. Check impact on your target JDK and avoid running it repeatedly during peak traffic.

### Heap dump

~~~bash
jcmd <pid> GC.heap_dump /tmp/application.hprof
~~~

Heap dumps support analyzing object graphs, retained heap, and paths to GC roots. The command can cause pauses and create large files; consider operational impact and sensitive data.

## 16. Reading GC logs and JFR to verify instead of guessing

### Enable GC logging

On modern JDKs supporting unified logging:

~~~bash
-Xlog:gc*
~~~

On JDK 8, GC logging syntax differs, commonly using options like `PrintGCDetails` and `Xloggc`. Use the syntax matching your JDK.

### What to look for in GC logs

- Collection type: young, mixed, full, or concurrent cycle.
- Collection trigger/cause, if logged.
- Pre- and post-GC heap occupancy.
- Pause durations.
- Concurrent phase durations.
- Whether explicit GC events appear.
- Signs of allocation failure or evacuation failure.
- Whether heap keeps climbing across cycles.

If `System.gc()` is called, logs can reveal how the collector handled the request. However, logs do not by themselves prove a specific object was reclaimed.

### JFR

Java Flight Recorder can record GC events, allocations, heap summaries, thread activity, and other runtime events depending on configuration.

~~~bash
jcmd <pid> JFR.start name=gc-study settings=profile duration=60s filename=gc-study.jfr
~~~

After recording completes:

~~~bash
jfr summary gc-study.jfr
~~~

Use JFR to inspect GC timing, allocation pressure, pauses, and thread activity over the observation window. Combine with heap dumps when object retention must be identified.

### Tool comparison

| Tool | Primary Question |
|---|---|
| GC log | Which GC ran, why, how long did it pause, and how did heap change? |
| JFR | How did allocations, GC, and thread activity unfold over time? |
| `GC.heap_info` | What is the heap layout and occupancy at measurement time? |
| `GC.class_histogram` | Which classes have many instances or large shallow bytes? |
| Heap dump + MAT | Which objects retain which objects, and what is the path to GC roots? |
| `VM.flags` / `VM.info` | Which collector and configuration is the JVM running? |

## 17. Investigation workflow when heap grows or `System.gc()` does not help

Suppose an application calls `System.gc()` yet heap used stays high. Do not immediately increase call frequency. Analyze systematically.

### Step 1: Identify the memory type

Separate Java heap from direct memory, metaspace, stacks, and native allocations. If RSS grows while heap used stays flat, the problem may lie outside the Java heap.

### Step 2: Determine whether objects remain reachable

Take a heap dump under appropriate conditions. Use the dominator tree and paths to GC roots to identify the retained object graph.

### Step 3: Read GC logs

Check whether GC ran, whether explicit requests were recorded, what collection type occurred, and how post-collection heap changed.

### Step 4: Inspect configuration

Verify collector, JDK version, max/initial heap, `DisableExplicitGC`, and explicit-collection-related flags.

### Step 5: Inspect allocations and retention

Use JFR to locate allocation hot spots. Use heap dumps to find long-lived objects, unbounded caches, `ThreadLocal`, or task queues retaining objects.

### Step 6: Fix the root cause

- Bound caches.
- Unregister listeners when components finish.
- Remove `ThreadLocal` in `finally`.
- Bound queues and concurrency.
- Close resources explicitly.
- Cut unnecessary allocations.
- Adjust heap sizing or collector when supported by evidence.

### Step 7: Re-measure

Compare equivalent workloads before and after. Track heap used, committed, pauses, allocation rate, retained heap, throughput, and latency.

## 18. Real-world scenarios and accurate interpretations

### Scenario A: `System.gc()` runs yet heap used stays high

Most objects may still be reachable. Inspect retained objects and paths to GC roots. The collector cannot reclaim caches or sessions still held by the application.

### Scenario B: Heap used drops yet RSS stays unchanged

The JVM may retain committed heap for reuse. RSS also covers native memory, stacks, metaspace, and code cache. Compare matching metric types.

### Scenario C: `System.gc()` increases latency

Explicit requests can trigger Full GCs or CPU-intensive collector cycles. Check pause times, GC causes, and collector flags. Consider removing the call from request paths.

### Scenario D: `System.gc()` produces no GC event

Explicit GC may be disabled or ignored by the runtime configuration. Check `DisableExplicitGC`, JDK, and logs.

### Scenario E: Direct buffers grow while heap objects are few

Direct buffers use native memory. Java wrappers may be small while backing buffer memory is large. Monitor direct buffer pools/native memory and manage lifecycles; do not expect a `System.gc()` call to solve it right away.

### Scenario F: `Cleaner` action does not run after `System.gc()`

A GC request does not guarantee the object reached phantom reachability and the `Cleaner` action executed before returning. Call `close()` explicitly for resources needing timely release.

## 19. Self-check exercises

### Exercise 1: Distinguishing eligible vs collected

A method allocates a large array, finishes using it, and sets the local reference to `null`.

**Question:** Can the object already be eligible for reclamation? Can you conclude GC has run? Why?

**Hint:** Separate reachability from when the collector processes it.

### Exercise 2: `System.gc()` does not lower RSS

After calling `System.gc()`, heap used drops while RSS barely moves.

**Question:** Explain the roles of committed heap, native memory, and OS memory-return policy.

**Hint:** Heap used, committed, and RSS are three separate metrics.

### Exercise 3: Memory leak via static cache

A static map retains millions of objects after requests finish. `System.gc()` does not lower instance counts.

**Question:** Describe the path to GC roots and how to fix ownership/lifecycle.

**Hint:** Objects stay reachable through the static root.

### Exercise 4: Explicit GC on the request path

A service calls `System.gc()` after every 100 requests to reduce heap.

**Question:** What latency and throughput risks can arise? What metrics would you collect before deciding whether to keep the call?

**Hint:** Check GC cause, pauses, allocation rate, p99, and retained heap.

### Exercise 5: Disabling explicit GC

An application uses a library that calls `System.gc()` frequently. The runtime starts with `DisableExplicitGC`.

**Question:** Does automatic GC still run? What should you verify in GC logs?

**Hint:** This flag targets explicit requests; it does not disable GC altogether.

### Exercise 6: Testing `WeakReference`

A test calls `System.gc()` and then asserts `WeakReference.get()` returns `null`.

**Question:** Why is the test flaky? Separate `ReferenceQueue` processing logic from GC dependence.

**Hint:** There is no guarantee on collection or enqueue timing.

### Exercise 7: Native resources

A Java wrapper manages a native handle and uses `Cleaner` for fallback cleanup. The development team calls `System.gc()` before opening new handles.

**Question:** Why is this not a safe lifecycle? Propose proper usage of `close()`, try-with-resources, and `Cleaner`.

**Hint:** Cleanup must be invoked explicitly; `Cleaner` is only a safety net.

## 20. Takeaways when using and investigating `System.gc()`

When encountering an explicit GC call, ask four questions:

1. **What is the application asking for?** `System.gc()` is only a hint to the runtime; it specifies no objects and guarantees no reclamation timing.
2. **Are the objects actually unreachable?** If a path from GC roots remains, GC cannot reclaim them.
3. **Which memory metric are you measuring?** Heap used, heap committed, heap max, and process RSS carry different meanings.
4. **What runtime evidence exists?** Use GC logs, JFR, heap dumps, class histograms, and VM flags to explain behavior.

Do not use `System.gc()` as a periodic memory-cleaning tool, resource-closing mechanism, memory barrier, or patch for memory leaks. Let the collector manage the heap per its policy, fix unintended retention paths, manage resources with `close()`/try-with-resources, and verify outcomes with runtime data. When explicit GC is genuinely needed for diagnostics, treat it as a costly, configuration-dependent operation with no guaranteed specific outcome.
