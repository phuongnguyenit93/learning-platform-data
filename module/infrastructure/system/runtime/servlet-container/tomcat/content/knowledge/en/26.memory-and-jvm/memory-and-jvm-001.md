# Heap, Metaspace, Direct Memory, and Thread Stacks

An Apache Tomcat process is **a single JVM**, yet the memory used by the JVM is not just the **Java heap**. Beyond objects allocated by Servlets, Filters, and frameworks, the JVM also has **Metaspace** storing class metadata, **direct/native buffers** for I/O, **thread stacks**, the **JIT code cache**, GC/JVM runtime memory, and memory managed by native libraries or the operating system.

Therefore, setting `-Xmx2g` for Tomcat running inside a 2 GiB-limited container can still result in the process being **OOMKilled** before the heap ever reaches the `-Xmx` threshold. Conversely, if the RSS chart grows while post-GC heap remains flat, the issue may lie in direct buffers, stacks, the native allocator, class metadata, or even page cache that the container counts toward memory usage. Safe operation requires **reading each region accurately, monitoring all layers, and building a total memory budget**, rather than watching only a single heap chart.

This lesson belongs to the **Memory and JVM** chapter in the **Operating Apache Tomcat as a Servlet Container** module. The focus is on heap, Metaspace, direct memory, and thread stacks; from there it extends appropriately to GC, NIO/TLS, Webapp ClassLoader, JNDI/JDBC, and diagnosing real-world production memory incidents.

## 1. Learning Outcomes

After this lesson, you will be able to:

1. Explain the differences between heap, Metaspace, direct memory, and thread stacks.
2. Distinguish **reserved**, **committed**, **used**, **RSS**, container limits, and remaining usable memory.
3. Understand the effect and limits of `-Xms`, `-Xmx`, `-XX:MaxMetaspaceSize`, `-XX:MaxDirectMemorySize`, and `-Xss`.
4. Describe why multiple WARs, multiple Webapp ClassLoaders, and redeployments can cause Metaspace/heap leaks.
5. Explain the impact of the Tomcat thread pool, NIO, async Servlets, WebSocket, and TLS on native memory.
6. Plan a memory budget for a Tomcat instance or a RAM-constrained container.
7. Use JMX, GC logs, `jcmd`, Native Memory Tracking (NMT), and JFR within their proper scopes.
8. Distinguish Java `OutOfMemoryError` from Linux/container OOM kills.
9. Design dashboards and alert thresholds to detect memory pressure early.
10. Perform safe labs, collect evidence, and roll out JVM configurations with rollback plans.

## 2. Memory Map of a Tomcat Process

```mermaid
flowchart TB
    P[Tomcat JVM process] --> H[Java Heap]
    P --> M[Metaspace + Compressed Class Space]
    P --> D[Direct / native buffers]
    P --> S[Native thread stacks]
    P --> C[JIT Code Cache]
    P --> G[GC/JVM internal structures]
    P --> N[JNI / native libraries + malloc]
    P --> F[Mapped files / shared libraries]
    H --> O[Servlet objects, sessions, caches, request state]
    M --> L[Loaded class metadata, webapp classloaders]
    D --> B[NIO/TLS/direct ByteBuffers]
    S --> T[Tomcat worker, scheduler, GC, application threads]
```

Each group has a different lifecycle. For example:

- An `HttpSession` holding Java objects typically increases the **heap live set**.
- A WAR library retained via `ThreadLocal` or a background thread can prevent the **Webapp ClassLoader** from being reclaimed; both heap and Metaspace can grow across multiple redeployments.
- `ByteBuffer.allocateDirect(...)` allocates buffers via the JDK's off-heap/native mechanism rather than using the heap like a normal byte array.
- A new platform thread usually requires a native stack and separate runtime structures.
- NIO, TLS, JVM/JIT/GC, or JNI may hold off-heap memory regions measured in different ways.

**Some memory regions can be shared by the operating system, file-mapped, or merely reserved without actually becoming resident RAM.** The diagram is a conceptual map, not a formula to sum every "max" value to obtain exact RSS.

## 3. What Is the Heap?

The **Java heap** is the region the JVM uses for most objects created by Java code, such as:

- `String`, `byte[]`, `HashMap`, `List`, and business objects.
- Servlet/Filter/framework request objects and response-related state.
- `HttpSession` attributes.
- Application caches, JSON trees, DTOs, ORM entities.
- Objects representing `ByteBuffer`, `Connection`, or `Thread`, even when they also manage native resources.

The heap may be divided into generations/regions depending on the garbage collector (GC). GC decides which objects are still reachable and reclaims unreferenced memory; Young/Old/region details depend on the active GC and JDK.

An important distinction: the **wrapper object on the heap** and the **off-heap payload** do not necessarily reside in the same place. For instance, a `DirectByteBuffer` has a Java object on the heap while the buffer's bytes reside in native memory. A heap dump can show the wrapper without containing the full contents of the native region it references.

## 4. `-Xms`, `-Xmx`, and Heap Limits

Two familiar options:

| JVM option | Practical meaning |
|---|---|
| `-Xms512m` | Initial heap size set by the JVM at startup |
| `-Xmx2g` | Maximum Java heap limit the JVM is allowed to expand to |
| `-XX:InitialRAMPercentage=...` | Way to calculate initial heap from detected RAM when not overridden by fixed settings |
| `-XX:MaxRAMPercentage=...` | Way to calculate maximum heap from detected RAM when `-Xmx` is not set directly |

Example:

```bash
# Example of Tomcat running on a JDK that supports these flags.
CATALINA_OPTS="-Xms512m -Xmx2g"
export CATALINA_OPTS
```

Notes:

1. `-Xmx2g` **is not a total RAM limit** for the process.
2. `-Xms` does not mean every byte of that heap region is simultaneously resident in physical RAM.
3. A larger heap is not automatically faster: GC pauses, memory footprint, and native headroom must also be considered.
4. Setting `-Xms` equal to `-Xmx` can suit workloads requiring a stable footprint, but involves trade-offs in memory commitment, container pressure, and resource usage.
5. Defaults and ergonomic options vary by JDK, GC, and container support mechanisms; verify on the running JVM.

For standalone Tomcat, `CATALINA_OPTS` is generally appropriate for the server start/run JVM; how it is configured in a service manager/systemd/Windows service must follow the actual runtime. Do not assume editing `setenv.sh` takes effect if the instance is launched by another tool.

## 5. How Do Heap Used, Committed, and Max Differ?

A JVM MBean typically exposes:

```text
HeapMemoryUsage:
  used      = 1.2 GiB
  committed = 1.8 GiB
  max       = 2.0 GiB
```

How to interpret them:

- **Used:** object/heap space marked as in use by the JVM at the time of measurement.
- **Committed:** heap capacity that the JVM has requested the OS to commit according to the corresponding memory management mechanism.
- **Max:** heap limit the JVM can use according to configuration/runtime.

Do not treat `max - used` as "free container RAM." Outside the heap there are still Metaspace, native buffers, thread stacks, code cache, GC, and other regions.

The `used` value changes frequently due to allocation and GC. After GC, if the live set grows steadily across multiple cycles, there may be memory growth/a leak; if `used` rises then drops and settles into a stable plateau, that may simply be **normal GC behavior**.

Some MBeans may return `max=-1` when the JVM does not know or does not publish a limit for that region; do not blindly divide by a negative value when creating alerts.

## 6. Garbage Collection and the Live Set Concept

GC handles objects that the program can no longer reach. Therefore:

```text
Heap used rises rapidly while handling requests
    -> GC occurs
    -> Heap used drops
    -> Heap rises again in the next cycle
```

is a fairly normal pattern.

Useful metrics:

- Heap **after GC** over time, not just pre-GC peaks.
- Allocation rate, promotion/tenuring trend if provided by the GC.
- GC event rate, pause duration, total GC time, and CPU overhead.
- Old generation/region occupancy for the specific GC.
- `OutOfMemoryError` count, process restarts, and latency effects.
- Object retention via heap histogram/dump when deep investigation is needed.

The **live set** is the amount of objects genuinely still reachable after appropriate collection activities; long-term growth may stem from poorly configured cache policies, lingering sessions, or leaks. However, a spike right after deployment or during warm-up is not enough to conclude a leak.

## 7. What Does Metaspace Store?

**Metaspace** is a native memory region used by HotSpot for metadata of loaded classes. It is not part of the Java heap, even though each class also has representing objects such as `java.lang.Class` on the heap.

Related information can include:

- Metadata of classes and interfaces.
- Method/class metadata used at runtime.
- Classloader/class structural data per the HotSpot implementation.
- Portions of system information needed to execute Java code.

Metaspace is closely tied to **class loading/unloading**. In Tomcat, each WAR typically has its own Webapp ClassLoader; frameworks generating proxies, bytecode enhancement, or multiple WAR versions can increase the number of loaded classes.

Some JVMs use **Compressed Class Space** as a separate region for class-pointer metadata when compressed class pointers are enabled. It relates to class metadata, yet is **not identical** to all of Metaspace. Reserved/committed figures for this region should be inspected separately if tooling supports it.

## 8. `-XX:MaxMetaspaceSize` and `CompressedClassSpaceSize`

Example:

```bash
# Illustrative configuration, not a universal optimal value.
CATALINA_OPTS="-Xmx2g -XX:MaxMetaspaceSize=256m"
export CATALINA_OPTS
```

`-XX:MaxMetaspaceSize` sets a cap on the amount of class metadata the JVM can allocate according to HotSpot/version semantics. If the cap is too low, the JVM can throw `OutOfMemoryError: Metaspace` even while plenty of heap remains.

`-XX:CompressedClassSpaceSize` pertains to the compressed class space region when the corresponding feature is enabled. A large **reserved address space** for compressed class space does not mean the entire region has consumed that amount of physical RAM.

Practical guidance:

1. Measure Metaspace committed/used against traffic and number of WARs.
2. Observe class counts after redeployments/rolling releases.
3. Investigate classloader leaks before raising limits indefinitely.
4. If setting a hard cap, leave headroom for legitimate class loading, dynamic proxies, and frameworks.
5. Verify how the flags interact with the JDK/HotSpot in use.

Do not treat every `OutOfMemoryError: Metaspace` as a lack of `-Xmx` capacity. These two regions are managed separately.

## 9. Classloader Leaks in Tomcat After Redeployment

When the `/orders` WAR is redeployed, Tomcat creates a new Context/Webapp ClassLoader for the new application version. The old ClassLoader can only be reclaimed if no strong references remain holding it and its associated objects/class metadata.

```mermaid
flowchart TB
    A[Tomcat worker thread / common library] -->|ThreadLocal or callback| O[Object from old WAR]
    O --> CL[Old WebappClassLoader]
    CL --> M[Class metadata / Metaspace]
    CL --> H[Objects and static state on heap]
```

Common reference-holding sources:

- A `ThreadLocal` set on a request thread without calling `remove()` in `finally`.
- A background `ScheduledExecutorService` created by the WAR that is not shut down.
- A JDBC pool/HikariCP managed by the application that is not `close()`d when the Context stops.
- An MBean, event listener, global registry, or callback that is not unregistered.
- A static cache/instance stored in the common classloader referencing an object belonging to the WAR.
- A Thread Context ClassLoader (TCCL) or custom worker thread still pointing to the old classloader.

**Symptom:** on every redeployment, the count of classloaders/classes/committed Metaspace increases and does not return to a stable level after GC; the heap may also retain objects from multiple old WARs. This is a different kind of leak from a business `ArrayList` growing unboundedly inside a running WAR.

## 10. Cleanup Lifecycle When Context Stops

Example of an application creating its own scheduler that must clean up resources:

```java
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;
import java.util.concurrent.Executors;
import java.util.concurrent.ScheduledExecutorService;
import java.util.concurrent.TimeUnit;

@WebListener
public class WorkerLifecycle implements ServletContextListener {
    private ScheduledExecutorService scheduler;

    @Override
    public void contextInitialized(ServletContextEvent event) {
        scheduler = Executors.newSingleThreadScheduledExecutor();
        // Register valid tasks; not illustrating an infinite loop.
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        if (scheduler != null) {
            scheduler.shutdown();
            try {
                if (!scheduler.awaitTermination(5, TimeUnit.SECONDS)) {
                    scheduler.shutdownNow();
                }
            } catch (InterruptedException interrupted) {
                scheduler.shutdownNow();
                Thread.currentThread().interrupt();
            }
        }
    }
}
```

The snippet uses `jakarta.servlet` (Tomcat/Jakarta-compatible). For older Tomcat versions using the Java EE Servlet API, the namespace is `javax.servlet`. The example does not cover all cleanup: JDBC pools, file handles, timers, listeners, MBeans, NIO channels, and TCCL must also be closed/canceled according to application ownership.

Tomcat provides some warnings and memory leak prevention measures when stopping a Context, but **you should not rely on the container to automatically fix every application leak**. Design proper shutdown and test across multiple redeployment cycles.

## 11. What Is Direct Memory?

Java NIO supports `ByteBuffer.allocateDirect(size)` to create a buffer whose payload is usually stored outside the heap. Direct buffers can help I/O operations reduce copying in certain processing paths, but they carry costs:

- Managing wrapper metadata on the heap.
- Allocating/retaining the underlying native memory region.
- Releasing via the JDK's Cleaner/GC mechanism or corresponding lifecycle.
- Pressure on RSS and container limits even when heap charts look normal.

Example:

```java
import java.nio.ByteBuffer;

public final class DirectBufferExample {
    public static void main(String[] args) {
        ByteBuffer buffer = ByteBuffer.allocateDirect(1024 * 1024);
        buffer.putInt(0, 42);
        System.out.println("Direct buffer? " + buffer.isDirect());
        // Do not loop allocating infinitely; example only illustrates the difference.
    }
}
```

**Direct memory** is not completely synonymous with **all native memory**. JNI, OpenSSL, native libraries, `malloc`, mapped files, and JVM structures can allocate off-heap without being counted against the same `DirectByteBuffer` quota.

## 12. What Does `-XX:MaxDirectMemorySize` Limit?

Common HotSpot option:

```bash
# Illustrative limit for direct buffers accounted by the JDK.
CATALINA_OPTS="-Xmx2g -XX:MaxDirectMemorySize=384m"
export CATALINA_OPTS
```

`-XX:MaxDirectMemorySize` sets the maximum memory limit for direct buffer allocations subject to HotSpot/JDK accounting. When the limit is exceeded, the application may encounter `OutOfMemoryError: Cannot reserve ... bytes of direct buffer memory` or an equivalent message, depending on the JDK.

**Do not assume:**

- That this limit covers all native memory of the process.
- That every native allocator must throw the exact same `OutOfMemoryError`.
- That every `MappedByteBuffer`/memory-mapped file is accounted identically to direct buffer allocations.
- That the default value always equals `-Xmx` across every Java version/runtime.

Default values and implementation details must be verified against runtime flags, the JVM version, and actual measurements.

## 13. How NIO Connectors, TLS, and WebSocket Create Native Memory Pressure

The Tomcat HTTP NIO Connector handles sockets and data via buffer structures, which may use heap or native buffers depending on the implementation. With many concurrent connections, memory cost can grow with:

- Number of TCP/TLS connections.
- Socket read/write buffers.
- HTTP header/body data being held.
- Servlet async request state.
- WebSocket frames and application message buffers.
- Outbound queues when clients are slow.
- TLS session state and native crypto providers if used.

Distinguish **HTTP request buffers** from **application ByteBuffers**: part belongs to the Tomcat Connector, and part belongs to frameworks/webapps or native drivers. Raising `maxConnections` from 2,000 to 20,000 can increase potential objects/sockets/buffers even when `maxThreads` does not increase.

Do not apply a fixed formula like "each connection costs N KiB" without measuring alongside your TLS/protocol/traffic mix. HTTP/2 multiplexing, keep-alive, and WebSocket have different profiles.

## 14. Mapped Memory and Native Allocations Other Than Direct Buffers

A Java process may also use:

- **Memory-mapped files** via `FileChannel` or runtime components.
- **JNI libraries** calling native code and allocating with their own allocator.
- **OpenSSL/native TLS** if corresponding infrastructure is used.
- **Code cache** for JIT-compiled machine code.
- **GC metadata, card tables, remembered sets**, and JVM internal structures.
- **Shared libraries and file-backed memory mappings**.
- **Thread stacks** and OS native allocations.

These sources can show up in RSS or cgroup memory usage yet **not** necessarily appear in full inside `Direct BufferPoolMXBean`.

Operational implication: a stable heap and a direct buffer pool using only 100 MiB **do not prove** the rest of native memory is also stable. Continue comparing JMX, NMT, process memory, mappings, and active native libraries.

## 15. Thread Stack: Every Platform Thread Has Its Own Stack Region

A typical **platform thread** requires its own stack to store call frames, local variables, return addresses, and some native structures. This stack is **not located inside the Java heap** in the way ordinary Java objects are allocated.

Tomcat has many kinds of threads:

- HTTP Connector worker threads or shared Executor threads.
- Acceptor/poller/selector threads per Connector.
- GC, JIT compiler, reference processing, and JVM service threads.
- Application background jobs and scheduler threads.
- JDBC driver/network helper threads, monitoring agents, and log appenders.

A process with `maxThreads=400` does not mean there are only 400 threads or 400 stacks. JVM components, multiple Connectors, Executors, and webapps can create many additional threads.

## 16. `-Xss` and Stack Cost

Example flag:

```bash
# Illustrative parameter; do not lower Xss without testing stack depth.
CATALINA_OPTS="-Xmx2g -Xss1m"
export CATALINA_OPTS
```

`-Xss` controls the stack size allocated for Java platform threads per HotSpot/JDK/platform semantics. However:

1. **Reserved stack virtual address space** does not mean that much RSS is already consumed.
2. Committed/resident stack pages grow according to actual thread stack usage.
3. The JVM also has native thread metadata, guard pages, and runtime overhead.
4. Defaults vary by OS/architecture/JDK.
5. Setting it too low can trigger `StackOverflowError` for legitimate recursion or deep call stacks.
6. Setting it too high can reduce headroom when there are hundreds or thousands of platform threads.

Rough model:

```text
Platform thread stack reservation envelope
    ≈ number_of_threads × configured_stack_size
```

Use this only to **estimate reserved address space**, not as a definitive RSS number. To know resident usage/committed memory, use appropriate OS/NMT/profiling tools.

## 17. `maxThreads` and Actual Thread Count in Tomcat

```xml
<Executor name="httpWorkers"
          namePrefix="tomcat-http-"
          maxThreads="180"
          minSpareThreads="20" />
```

This is an example of an `Executor` in Tomcat, not a complete `server.xml` file. When a Connector uses `executor="httpWorkers"`, the worker limit can be managed by the Executor rather than `maxThreads` on the Connector.

Increasing max workers:

- Can help I/O-bound workloads when CPU and downstream still have capacity.
- Can cause more stacks/native allocations and thread scheduling overhead.
- Can leave more threads waiting on the JDBC pool, increasing heap-retained request state.
- Can push the database into more severe lock contention.

Therefore, thread count should be chosen based on **CPU quota, request worker occupancy, database capacity, and memory budget**, not solely on open TCP connections or online user counts.

## 18. How Do Virtual Threads Change the Calculation?

Some Tomcat/JDK combinations support Executors based on **virtual threads** (depending on version/runtime, typically tied to Java 21+). Virtual threads do not require **a dedicated native platform stack per virtual thread** like the traditional model. They are managed by the JVM, using carrier threads and stack chunks that can reside on the heap depending on the implementation.

Even so:

- Virtual threads **still use heap memory** for state and stack chunks.
- Carrier platform threads **still have native stacks**.
- Request data, sessions, I/O buffers, and DB connections still consume resources.
- CPU, database, and network capacity do not magically increase just because there are more virtual threads.
- Pinning/blocking scenarios and compatibility must be tested against the JDK/framework.
- You cannot apply `maxThreads × -Xss` to directly compute the memory footprint of one million virtual threads.

When using a virtual-thread Executor, monitor actual concurrency, active requests, downstream pooling, and JVM heap/native metrics; do not copy sizing formulas from platform-thread pools.

## 19. `StackOverflowError` vs `OutOfMemoryError` Unable to Create Thread

Two easily confused cases:

**`StackOverflowError`:** a thread's calls go too deep or recurse without terminating, exceeding the usable stack limit.

```java
// Illustrative example; DO NOT call in production.
static void recurseWithoutExit() {
    recurseWithoutExit();
}
```

**`OutOfMemoryError: unable to create native thread`:** the JVM/OS cannot create another platform thread due to insufficient native memory, process/thread limits, ulimit, cgroup PID quota, or a corresponding cause.

Different remedies:

- For `StackOverflowError`: investigate recursion, stack depth, and algorithm structure; adjust `-Xss` only with evidence.
- For unable to create native thread: inspect thread count, thread leaks, stack reservations, PID limits, native memory headroom, and the number of Executors/pools.
- Do not blindly raise the heap or `-Xmx` to fix native thread creation errors; sometimes **lowering the heap cap** to free native headroom is what needs to be evaluated.

## 20. Code Cache and JVM Regions Outside the Four Main Groups

Besides heap, Metaspace, direct buffers, and stacks, HotSpot also uses a **Code Cache** region for JIT-compiled code. The JVM also needs memory for:

- GC bookkeeping, remembered sets, and marking structures.
- JIT compiler threads and compilation metadata.
- Internal runtime allocations and symbol tables.
- Class metadata related to Metaspace/Compressed Class Space.
- Native modules for security/TLS, monitoring, and profiling.
- JNI allocators and JDBC driver native components if present.

Options such as `-XX:ReservedCodeCacheSize` can adjust the code cache depending on the JDK, but **should not be tuned before having specific metrics/alerts**. An exhausted code cache can impact JIT compilation and performance even when the heap has headroom.

An accurate model must distinguish memory where the JVM **reserves virtual address space** from what is genuinely **committed/resident** in RAM.

## 21. Reserved, Committed, RSS, and Cgroup Memory Are Not the Same

| Metric | Practical meaning | Risk of misinterpretation |
|---|---|---|
| **Reserved** | Range of virtual address space set aside | Not equivalent to physical RAM already in use |
| **Committed** | Memory committed by the JVM/allocator per the tool's measurement | Not necessarily equal to RSS |
| **Used** | Data actively used within a pool/memory region | Does not automatically include all overhead |
| **RSS** | Memory pages currently resident in RAM for the process per the OS | Can include shared/file-backed pages; not equal to total heap used |
| **Virtual memory size (VSZ/VIRT)** | Virtual address space mapped/reserved by the process | Can be huge without corresponding RAM consumption |
| **Cgroup memory.current** | Memory accounted to the cgroup by the kernel, spanning multiple memory types | Not solely the JVM's RSS |

For instance, a JVM with `VSZ=12 GiB` and `RSS=2.2 GiB` does not prove it consumes 12 GiB of RAM. Some regions only reserve address space; file-backed pages and shared libraries have separate accounting.

Conversely, cgroup memory usage can include page cache and memory of other processes in the same cgroup/pod depending on how the kernel/container runtime organizes them. Therefore **do not sum container RSS values and assume it equals the exact `memory.current` of the pod**.

## 22. Memory Budget When Tomcat Runs in a Container

An initial assessment model:

```text
Container memory budget >=
    expected Java heap peak
  + expected Metaspace committed peak
  + direct/native buffers peak
  + platform thread stacks committed peak
  + JIT/code cache + GC/JVM internal memory
  + JNI/TLS/native libraries/other allocations
  + safety margin for burst, GC and failover
```

These groups can **overlap in some measurement tools or have different semantics**, so the model is a **planning budget**, not an arithmetic sum taken from undefined dashboards.

Example of a **4 GiB**-limited container with **illustrative planning envelopes**:

| Group | Illustrative budget |
|---|---:|
| Java heap cap | 2,048 MiB |
| Direct-buffer allocation budget | 384 MiB |
| Measured and reserved Metaspace/metadata | 256 MiB |
| Expected resident thread stacks + thread native overhead | 180 MiB |
| JIT/code cache and related parts | 160 MiB |
| Expected GC/native libraries/other allocations | 300 MiB |
| Safety margin | 512 MiB |
| **Total budget** | **3,840 MiB** |

A 4 GiB container limit equals 4,096 MiB, leaving 256 MiB beyond the envelopes above. **Do not treat 384 MiB direct and 256 MiB Metaspace as guaranteed caps on all native allocations**, nor use `-Xss × thread count` as a reliable resident figure. Every envelope must be measured and tuned on real workloads.

If the backend uses native TLS, a large number of WebSocket sessions, or heavy JNI, native overhead can be much higher. If you want a larger heap, identify **which component's headroom is being taken** rather than just increasing `-Xmx`.

## 23. Does the JVM Recognize Container Limits?

Modern HotSpot JDKs usually have **container awareness**. Depending on version and flags, the JVM can use memory/CPU limits published by the cgroup to choose heap size, GC, and available processor count.

Some options:

```text
-XX:+UseContainerSupport
-XX:MaxRAMPercentage=60.0
-XX:InitialRAMPercentage=15.0
```

However:

1. Do not assume every JDK build/version reads cgroup v1/v2 identically.
2. If a fixed `-Xmx` is set, it is the direct heap boundary and percentage options do not stack as a second cap.
3. JVM heap ergonomics do not necessarily subtract enough memory for native libraries, direct buffers, thread stacks, and sidecars.
4. Cgroup CPU quota affects throughput, which in turn affects the appropriate thread/connection counts.
5. Check **the limits the JVM actually detects** after startup, not just Kubernetes manifest files.

Container memory limits and heap caps must be treated as two separate layers. Even when the JVM detects RAM limits accurately, the application can still be OOMKilled if native memory exceeds its budget.

## 24. Inspecting Memory Limits and Usage in Linux/Cgroup v2

In a Linux container using cgroup v2, common files are:

```bash
# Run in an authorized environment; actual cgroup paths may differ.
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.stat
cat /sys/fs/cgroup/memory.events
```

Explanation:

- `memory.max`: memory limit of the cgroup, which may be `max` if no hard limit is set.
- `memory.current`: current memory accounted to the cgroup by the kernel.
- `memory.stat`: breakdown by categories provided by the kernel.
- `memory.events`: events related to thresholds, OOM, and OOM kills depending on configuration/kernel.

Do not assume a sample cgroup file always sits at `/sys/fs/cgroup` on every host/container; cgroup paths/mount namespaces and v1/v2 versions can differ. Kubernetes metrics may display **working set** or **usage**, which do not share the same definition as JVM heap used.

When investigating container OOMs, know whether you are looking at the **process**, **container**, **pod**, or **node** memory limit.

## 25. Measuring RSS, VSZ, and Thread Count of a Tomcat Process

Illustrative Linux commands on an authorized host/container:

```bash
# PID is the Tomcat JVM PID on the right host / PID namespace.
ps -o pid,ppid,rss,vsz,nlwp,cmd -p 12345

# Kernel-reported process memory info.
cat /proc/12345/status
cat /proc/12345/smaps_rollup
```

Common fields:

- `RSS` in `ps` is typically in KiB.
- `VSZ` can also be very large due to reserved address space.
- `NLWP` is the number of lightweight processes/threads seen by the OS.
- `VmRSS`, `VmSize`, `Threads` in `/proc/PID/status`.
- `smaps_rollup` provides memory mapping rollups and may require appropriate read permissions.

**Do not use the example PID 12345 as a real process.** If Tomcat runs in a container, the PID on the host and inside the namespace can differ. On Windows, these commands do not exist; use equivalent OS/JDK tools and verify their semantics.

For deep mapping analysis, approved OS tools can be used; output may contain paths, libraries, and sensitive information.

## 26. JMX Monitoring for Heap, Metaspace, and Direct Buffer Pools

Standard Java JMX provides useful MBeans:

| Group | Common MBean | Attributes |
|---|---|---|
| Heap/non-heap | `java.lang:type=Memory` | `HeapMemoryUsage`, `NonHeapMemoryUsage` |
| Memory pools | `java.lang:type=MemoryPool,name=*` | `Usage`, `PeakUsage`, pool name |
| GC | `java.lang:type=GarbageCollector,name=*` | `CollectionCount`, `CollectionTime` |
| JVM threads | `java.lang:type=Threading` | `ThreadCount`, `PeakThreadCount` |
| Class loading | `java.lang:type=ClassLoading` | `LoadedClassCount`, `UnloadedClassCount` |
| Direct buffers | `java.nio:type=BufferPool,name=direct` | `Count`, `MemoryUsed`, `TotalCapacity` |
| Mapped buffers | `java.nio:type=BufferPool,name=mapped` | Count/capacity/memory, if MBean is present |

**`java.nio:type=BufferPool,name=direct` does not measure all native memory**. It only describes buffer pools tracked by the JDK through that interface. JNI/TLS libraries can allocate off-heap without appearing here.

Metaspace may appear under `MemoryPool` entries whose names contain `Metaspace`/`Compressed Class Space` depending on HotSpot. Before writing exporter rules, query the actual MBeans on the running JDK.

## 27. What Is Native Memory Tracking (NMT)?

HotSpot **Native Memory Tracking** can record many groups of JVM native allocations, such as:

- Java Heap (reserved/committed).
- Class/Metaspace.
- Thread (stack/overhead).
- Code.
- GC.
- Compiler, Internal, Symbol, and several other groups.

Enabling NMT typically requires a startup flag:

```bash
# Illustrative only; NMT has overhead that must be measured.
CATALINA_OPTS="-XX:NativeMemoryTracking=summary"
export CATALINA_OPTS
```

NMT has modes such as `summary` and `detail` depending on the JDK/HotSpot. Detailed mode carries higher overhead. NMT generally **cannot be enabled retroactively with a single `jcmd` command if the JVM started without NMT**, and enabling it requires weighing CPU/memory overhead.

**Important:** NMT measures many allocations of the **HotSpot JVM**, yet **does not cover all native memory of every third-party library/JNI allocator**. Thus NMT committed does not necessarily equal RSS. If RSS rises while NMT does not rise correspondingly, consider JNI, native TLS, mappings, the libc allocator, page cache, or other accounting.

## 28. Using `jcmd` to Inspect Heap and Native Memory

On a host/container with JDK tools and appropriate process attach permissions:

```bash
# List Java processes visible to jcmd.
jcmd -l

# Snapshot heap layout, GC, and available memory info.
jcmd 12345 GC.heap_info

# NMT enabled since JVM startup.
jcmd 12345 VM.native_memory summary
```

One way to compare NMT over time:

```bash
# Run during an authorized observation window.
jcmd 12345 VM.native_memory baseline

# After a valid load interval:
jcmd 12345 VM.native_memory summary.diff
```

When interpreting:

1. Inspect **reserved** and **committed** separately.
2. Compare deltas between two checkpoints, not just absolute numbers.
3. Simultaneously monitor RSS/cgroup, heap after GC, and direct buffer pools.
4. Correlate with deploys/reloads, thread counts, connections, and workload.
5. Remember NMT does not account for every native library allocation outside HotSpot.

Some `jcmd` diagnostics can create overhead or cause pauses depending on the command/JDK; use them in production with authorization and per runbook. Do not run repeated dumps/histograms on an already overloaded JVM.

## 29. GC Logs and Java Flight Recorder (JFR)

On modern JDKs supporting unified logging, GC logging can be enabled:

```bash
# Example config; file path must be writable and have rotation/quota.
CATALINA_OPTS="-Xlog:gc*:file=/var/log/tomcat/gc.log:time,uptime,level,tags:filecount=5,filesize=20m"
export CATALINA_OPTS
```

GC logs help observe allocation pressure, pauses, heap regions, GC causes, and post-deploy trends per the collector/JDK capabilities.

**Java Flight Recorder** can capture JVM events to analyze threads, allocations, GC, and latency:

```bash
# Run only under a time-bounded observation plan.
jcmd 12345 JFR.start name=tomcat_memory settings=profile duration=60s filename=/var/diagnostics/tomcat-memory.jfr
```

Note: setting names and JFR events depend on the JDK; `profile` mode costs more than minimal settings. Recording files may contain stack traces, class names, paths, and internal metadata; apply permissions, retention, and cleanup according to security policy.

Do not let GC logs/JFR recordings grow unboundedly on the Tomcat container's disk.

## 30. Heap Dump and Class Histogram: When to Use Them?

When suspecting a **heap leak** or **classloader leak**, a heap dump can help identify:

- Which object types occupy the most heap.
- Which objects retain `HttpSession`, request buffers, or cache entries.
- Retained size and GC roots.
- References from static fields/`ThreadLocal`/background threads to an old Webapp ClassLoader.

Some tools:

```bash
# May cause pauses/require significant disk space; follow runbook only.
jcmd 12345 GC.class_histogram

# Dump can be very large and contain sensitive data.
jcmd 12345 GC.heap_dump /var/diagnostics/tomcat-heap.hprof
```

A heap dump **does not contain all off-heap/native allocations**. It may contain usernames, tokens, session state, request bodies, and business data, so it requires special protection.

On a resource-exhausted production JVM, dumping can add stop-the-world pauses, increase I/O, and exhaust disk space. Evaluate impact, safe storage location, read permissions, retention limits, and less invasive alternatives before running it.

## 31. Preparing Diagnostics for Java Heap OOM

Common HotSpot flags:

```bash
# Example startup options; verify the directory has sufficient capacity.
CATALINA_OPTS="-Xmx2g \
  -XX:+HeapDumpOnOutOfMemoryError \
  -XX:HeapDumpPath=/var/diagnostics/tomcat-oom.hprof \
  -XX:ErrorFile=/var/diagnostics/hs_err_pid%p.log"
export CATALINA_OPTS
```

Meaning:

- `-XX:+HeapDumpOnOutOfMemoryError`: asks the JVM to create a heap dump when an OOME condition supported by HotSpot occurs.
- `-XX:HeapDumpPath`: dump destination path, requiring adequate capacity and write permissions.
- `-XX:ErrorFile`: fatal JVM error log if one occurs; **not every Java OOME produces an `hs_err`**.

**A heap dump is not guaranteed when a container is kernel OOMKilled.** If the kernel sends SIGKILL when a cgroup exceeds its limit, the JVM may not have an opportunity to create diagnostics. Therefore collect Kubernetes/container events and cgroup `memory.events` as well, not just `.hprof` files.

Do not store heap dumps in an image layer or a location anyone can download; files may contain secrets/PII.

## 32. Distinguishing Types of `OutOfMemoryError`

| Symptom | Region/cause to investigate | Priority tools |
|---|---|---|
| `OutOfMemoryError: Java heap space` | Heap object growth, cache/session leak, insufficient heap cap | Heap after GC, heap dump, JFR |
| `GC overhead limit exceeded` | JVM spends too much time collecting while reclaiming very little per policy/JDK | GC logs, heap allocation/retention |
| `OutOfMemoryError: Metaspace` | Excessive class metadata, classloader leak, or low cap | ClassLoading MBeans, NMT, classloader analysis |
| `OutOfMemoryError: Compressed class space` | Class-space metadata region reached limit | Memory pools, NMT, class counts |
| `OutOfMemoryError: Direct buffer memory` or similar message | Direct buffer quota/retention exceeded limit | BufferPoolMXBean, NMT, NIO usage |
| `OutOfMemoryError: unable to create native thread` | Native memory/PID/thread quota exhaustion | ThreadCount, OS tasks, cgroup pids |
| Linux/container `OOMKilled` | Total cgroup memory exceeded limit or kernel decided to kill | cgroup memory/events, container status, RSS, NMT |

Exact messages vary by JDK, collector, allocation path, and native library. A process can hit a **native allocation failure** or fatal JVM error without printing the exact string in the table.

Do not apply a single fix—"increase `-Xmx`"—to every row above.

## 33. Native Memory Grows While Heap Is Stable: How to Investigate?

Example:

```text
Tomcat process:
  Java heap used after GC: stable ~900 MiB
  JVM heap max:           2048 MiB
  RSS:                    grew from 1.9 to 3.4 GiB
  Active HTTP connections: surged sharply
  Direct BufferPool used: rising
  JVM ThreadCount:       also rising
```

A reasonable workflow:

1. Confirm the same PID/JVM; avoid mixing data from two different pods.
2. Correlate with deploy timestamps, connection surges, WebSocket sessions, and TLS settings.
3. Compare `java.nio BufferPool` and `DirectByteBuffer` retention.
4. Compare NMT `Thread`, `Class`, `Internal`, and `GC` using baseline/diff.
5. Check `ThreadCount`, thread dumps, and `-Xss`.
6. Compare RSS and cgroup `memory.current`/`memory.stat`.
7. If NMT does not explain the increase, inspect JNI/native allocators/mappings.
8. Determine whether resources are released after traffic subsides/GC/connections close.

Do not conclude "direct memory leak" solely because RSS increases while heap is stable. In practice it may be thread stack commitments, mapped files, or a native allocator that has not yet returned pages to the OS.

## 34. Heap Grows After Every Request: Distinguishing Cache from Leak

A legitimate cache may grow at startup and then **reach a plateau**. A leak typically exhibits a retained set growing over multiple load/GC cycles, especially when requests finish yet references remain.

With Tomcat, check:

- `HttpSession` holding large data or lacking appropriate timeout/invalidation.
- Application caches without entry count/byte limits or TTL.
- Static collections holding user/request state.
- `ThreadLocal` used on reused workers without `remove()`.
- Loggers/metrics creating unbounded labels and retaining string objects.
- Async futures/tasks or WebSocket sessions not cleaned up.
- JDBC/ORM session/`ResultSet` holding object graphs longer than needed.

`ThreadLocal` cleanup example:

```java
private static final ThreadLocal<String> REQUEST_ID = new ThreadLocal<>();

public void process(String id) {
    REQUEST_ID.set(id);
    try {
        doWork();
    } finally {
        REQUEST_ID.remove();
    }
}
```

Since `doWork()` does not exist in the example class, the snippet **illustrates a method**, not a complete Java program. The core rule is that `finally` always cleans up the state of a thread borrowed from the pool before Tomcat serves another request.

## 35. Analyzing Metaspace Growth After Multiple Redeployments

A useful staging experiment:

1. Start Tomcat with a test WAR and record `LoadedClassCount`, Metaspace committed, and heap after GC.
2. Warm up the application so classes are loaded fairly steadily.
3. Perform several **controlled redeploy** cycles in staging.
4. Each time, wait for the old application to shut down and stabilize; record thread counts, classes, and Metaspace.
5. Observe the presence of old Webapp ClassLoaders if tooling/JVM supports classloader statistics.
6. Inspect `ThreadLocal`, schedulers, JNDI pools, listeners, MBeans, and custom classloaders.
7. Fix the reference-retaining source, repeat, and compare trends.
8. Do not run this experiment on production serving live requests.

Some MBeans/counters may retain peak/lifetime history or class unloading may not happen immediately; **a single measurement does not prove a classloader leak**. Allow sufficient time/appropriate GC and gather evidence of retained roots.

## 36. How to Monitor Stacks and Excessive Thread Creation

Signs:

- `java.lang:type=Threading.ThreadCount` climbs continuously.
- `ps NLWP`/`/proc/PID/status Threads` increases.
- `jcmd Thread.print` shows many uncleaned scheduler/executor names.
- NMT `Thread` category increases in committed/reserved.
- `unable to create native thread` or PID quota errors.
- CPU context switching increases and memory stays high despite stable post-GC heap.

A diagnostic command:

```bash
# Consider large output and sensitive data in production.
jcmd 12345 Thread.print -l
```

Do not simply reduce `-Xss` to allow creating more threads when the cause is a **thread leak**. Find where `new Thread`/Executors are created, fix Context shutdown lifecycle, and bound background tasks.

## 37. Memory and JDBC/JNDI on Tomcat

Connection pools are typically managed via Tomcat Context Resource/JNDI or a framework. JDBC pools affect memory in several ways:

- Each physical connection has Java objects, driver state, and socket/native I/O buffers.
- Requests waiting to borrow hold request objects and may hold worker thread stacks.
- An oversized pool increases database sessions and can raise native/heap footprint.
- An unclosed pool from an old WAR after redeployment can retain threads and the Webapp ClassLoader.
- `ResultSet`/ORM entity graphs on the heap can spike when queries/batches return large data.

If OOM occurs during peak hours, inspect **JDBC pool active/waiters, SQL duration, and request concurrency** alongside heap/native graphs. A low pool limit causes long queues and retained request state; an overly high limit can overload the database and hold connections longer.

Managing lifecycle and downstream capacity properly can improve memory more than simply increasing the heap.

## 38. Memory and Session/WebSocket/Async in Applications

Characteristics of web applications:

| State type | Typically impacts | Mitigation |
|---|---|---|
| `HttpSession` with large object graph | Heap live set | Store IDs/minimal info, timeout/invalidate |
| WebSocket session/connection state | Heap + socket/direct/native memory | Cap connections, buffers, lifetime, and cleanup |
| Outbound WebSocket queue for slow clients | Heap-retained byte arrays/messages | Bounded queue, coalesce/drop/close policy |
| Long-waiting Servlet async request | Heap request state + connection slot | Deadline/cancellation and lifecycle cleanup |
| Multipart upload/buffering | Heap, direct, temp disk depending on impl | Size quotas, streaming, and file cleanup |
| Unbounded cache | Heap + GC pressure | Byte/entry quotas, TTL, eviction |
| Per-request `ThreadLocal` | Heap retention on worker | `remove()` in `finally` |
| Background executor after undeploy | Native stacks + heap + Metaspace | Full shutdown and unregistration |

A Tomcat instance with 5,000 WebSocket connections does not necessarily need 5,000 workers, yet **still needs a socket/buffer/session budget**. Do not equate `ThreadPool` size with the entire memory cost of concurrent connections.

## 39. What Charts Should a Production Dashboard Have?

An operational dashboard should combine:

1. **Heap:** used/committed/max and heap after GC.
2. **Metaspace:** used/committed along with loaded/unloaded class trends.
3. **Direct/mapped buffer pools:** memory used, total capacity, count.
4. **JVM threads:** live/peak thread count, Tomcat busy threads.
5. **Process:** RSS, virtual memory with semantics noted, file descriptors.
6. **Container:** `memory.current`/working set, limit, OOM events, restarts.
7. **GC:** pause trend, collection count/time rate, allocation pressure.
8. **Requests:** request rate, p95/p99, errors, Executor/Connector saturation.
9. **Connections:** open sockets, WebSocket sessions, keep-alive stats.
10. **Dependencies:** JDBC pool active/waiting, database locks/latency.
11. **Deployment:** build ID, Context count, and redeploy count.
12. **Native memory:** NMT summary/diff from controlled observation sessions.

Alerts should rely on **sustained trends and combined signals**, not just a single `heap used` spike. When post-GC heap and RSS rise together without releasing, that differs from heap fluctuating sharply while RSS stays stable.

## 40. Alerting: Early Signals Instead of Waiting for JVM Death

| Signal | Illustrative condition | Needs verification |
|---|---|---|
| Long-term post-GC heap rise | Baseline climbs across multiple cycles | Cache warm-up or retained leak? |
| Metaspace committed rises after redeploy | Old versions/classloaders count fails to drop | Classloading activity or classloader leak? |
| Direct BufferPool used rises with connections | NIO buffers held long | Normal workload or queue leak? |
| ThreadCount climbs without returning | Scheduler/Executor creating extras | Thread leak, Tomcat pool sizing |
| RSS close to container limit | Too little headroom before traffic burst | Native + heap + page cache + sidecars |
| Cgroup OOM events/restarts | Process killed outside Java exception | `memory.events`, pod status, kube events |
| GC pauses/overhead increase | Allocation/heap pressure | JVM/GC logs, latency, and CPU quota |
| Connections/queues surge | Workload/slow clients/downstream wait | Connector, JDBC, WebSocket metrics |
| Heap dumps repeatedly generated | Recurring OOME | Disk quota, crash-loop, and root cause |

Thresholds such as "80% heap" or "90% container" must be calibrated against workload, bursts, and SLOs. A GC heap can legitimately use most of its maximum space depending on the collector; conversely, a container with moderate RSS can still run out of native thread PID quota.

## 41. Runbook When Tomcat Is OOMKilled

If the process is killed by Linux/container without a Java stack trace:

1. Verify the **exact timestamp**, container exit reason, PID, pod/node, and memory limit.
2. Check `memory.events` and Kubernetes/container runtime logs if available.
3. Inspect container memory usage/working set and process RSS prior to the incident.
4. Correlate JVM heap/Metaspace/direct/thread metrics near the kill time.
5. Check native-memory trends/NMT if enabled.
6. Check open connections, thread count, WebSocket sessions, JDBC pool, and load.
7. Check cgroup page cache and other processes/sidecars in the same scope.
8. If heap was not high, **do not rush to increase `-Xmx`**; it can worsen native headroom.
9. Apply appropriate mitigation: reduce concurrency, bound queues/buffers, roll back release, or add memory deliberately.
10. Collect evidence and open a root-cause investigation before locking in new settings.

An OOMKilled container may have **no** heap dump, `hs_err`, or exception log because the kernel terminates the JVM immediately. That does not prove heap is unrelated; inspect prior metric curves.

## 42. Runbook When Seeing `OutOfMemoryError: Java heap space`

1. Verify the message/stack trace and JVM version.
2. Read heap used/committed/max, GC frequency/pauses, and heap after GC.
3. Inspect traffic mix, session counts, caches, request payload sizes, and batch jobs.
4. If a dump was safely generated, analyze retained-size/dominators/GC roots.
5. Distinguish a real leak from legitimate higher heap demand after traffic changes.
6. If static caches, `ThreadLocal`, or sessions store too much data, fix ownership/TTL/quotas.
7. If the heap cap is too low for the measured live set and the container still has headroom, consider raising `-Xmx` in a controlled manner.
8. Test total memory budget and GC/SLO after the change.
9. Roll out to one node, keep a rollback plan, and re-measure heap/native.
10. Ensure dump files are deleted/stored securely per policy.

**Do not** solve it merely with scheduled restarts to "clear memory." Restarts may temporarily ease symptoms, yet lose sessions, cause downtime, and mask the leak.

## 43. Runbook When Metaspace or Direct Memory Grows

| Branch | First step | Follow-up investigation |
|---|---|---|
| **Metaspace OOME** | Read class counts, MemoryPool usage, and NMT Class | Redeploy frequency, proxies, Webapp ClassLoader retention |
| **Direct memory OOME** | BufferPoolMXBean direct MemoryUsed/Count, NMT, and RSS | NIO buffers, WebSocket queues, native components |
| **Native thread OOME** | Threading/OS NLWP, pid limit, NMT Thread | Executor/scheduler lifecycle, `-Xss`, process limits |
| **RSS grows while NMT stable** | Compare cgroup, smaps, mappings, shared/file-backed pages | JNI/native TLS, third-party malloc, page cache |
| **Code cache warning** | JVM code cache stats, JIT logs/metrics | Compiler activity, code cache sizing per JDK |

Some diagnostic actions on a process near OOM can add pressure. Prioritize existing metrics/JMX data first, then use `jcmd`/JFR/dumps according to approved risk levels.

## 44. Example Startup Flags for a Tomcat Container

Assuming a **4 GiB container memory limit** when testing a staging configuration:

```bash
# Illustrative setenv.sh. Paths must have write permissions and disk quota.
CATALINA_OPTS="-Xms512m \
  -Xmx2g \
  -XX:MaxDirectMemorySize=384m \
  -XX:NativeMemoryTracking=summary \
  -XX:+HeapDumpOnOutOfMemoryError \
  -XX:HeapDumpPath=/var/diagnostics/tomcat-oom.hprof \
  -Xlog:gc*:file=/var/log/tomcat/gc.log:time,uptime,level,tags:filecount=5,filesize=20m"
export CATALINA_OPTS
```

This is a **configuration to test and measure**, not a recommendation for every Tomcat:

- `-Xmx2g` reserves up to roughly 2 GiB for the heap; the remainder must accommodate all native memory and other overhead.
- `-XX:MaxDirectMemorySize=384m` limits the direct buffers accounted by HotSpot/JDK, not all native memory.
- Metaspace is not hard-capped in this example to avoid setting a cap too low before knowing the class workload.
- NMT has overhead, so measure its cost before enabling it permanently.
- GC logs have rotation; heap dumps require separate capacity/retention and security controls.
- JDK 9+ unified logging syntax and JVM flags must be verified on the target version.
- If Tomcat runs via systemd, a Windows service, or a different container entrypoint, ensure the options are actually passed to the JVM.

After startup, verify effective flags; do not treat editing `setenv.sh` as proof the JVM is using those options.

## 45. Checking Effective Flags

On a JVM you are authorized to inspect:

```bash
# Check actual JVM flags; do not dump entire environments containing secrets.
jcmd 12345 VM.flags

# Check command line within needed scope; beware of secrets in args.
jcmd 12345 VM.command_line

# Check heap layout.
jcmd 12345 GC.heap_info
```

Note that `VM.command_line` or `VM.system_properties` may contain JDBC URLs, credentials, or sensitive parameters if poorly configured. Do not paste raw output into public tickets.

With Java flags based on cgroup percentages, use supported JDK methods to check the effective `MaxHeapSize`; do not add both `-Xmx` and `MaxRAMPercentage` as two independent limits.

## 46. Lab 1: Measuring the Four Main Regions with JMX/NMT

**Environment:** Isolated staging Tomcat with no customer data.

1. Build a simple WAR and configure the JVM with a moderate heap cap, enabling NMT `summary` if allowed.
2. Record `HeapMemoryUsage` (used/committed/max).
3. Record the `Metaspace` memory pool and `ClassLoading` MBean.
4. Record `java.nio BufferPool direct` (Count/MemoryUsed/TotalCapacity).
5. Record `Threading.ThreadCount` and OS `NLWP`.
6. Record the NMT summary for Heap/Class/Thread/Code/GC categories.
7. Send a small valid volume of requests and observe before/after metrics.
8. Let the workload settle and observe after GC/cleanup.
9. Compare NMT committed with RSS/cgroup memory and explain why they do not match strictly.
10. Save measurements and disable unnecessary diagnostic tools.

Do not create an infinite allocation loop or set the heap too small to intentionally crash a shared environment.

## 47. Lab 2: Thread Pool and Stack Memory

1. In staging, record worker `maxThreads`, JVM `ThreadCount`, `-Xss`, and container memory limit.
2. Generate a light, controlled I/O-bound workload so Tomcat legitimately uses additional workers.
3. Monitor thread count, NMT `Thread` reserved/committed, RSS, and CPU context switches.
4. Compare results with the `thread_count × Xss` **reserved** estimate.
5. Reduce load and verify the `ThreadPool` does not keep growing unboundedly.
6. Check whether threads from application schedulers shut down properly on redeploy.
7. Do not increase workers to the point of hitting PID quota/native OOM just to demonstrate limits.
8. Summarize the impact of platform threads on the memory budget and request handling capacity.

If studying virtual threads, use a supporting JDK/Tomcat and compare heap/carrier threads/latency separately; do not apply a one-native-stack-per-virtual-thread model.

## 48. Lab 3: Redeploy and Metaspace Lifecycle

1. Use a staging WAR containing a Servlet, Filter, Listener, and properly cleaned-up scheduler.
2. Warm up, then record loaded classes, Metaspace committed, and heap after GC.
3. Perform a limited number of controlled redeployments, waiting for the old Context to shut down.
4. Observe class count and thread count after each round.
5. Verify that schedulers, app JDBC pools, listeners, and MBeans are unregistered/closed.
6. Create a lab variant missing one lifecycle cleanup for **controlled observation**; do not deploy to production.
7. Fix the cleanup, repeat, and compare Metaspace/classloader trends.
8. Use heap dump/classloader analysis in staging if needed and safe.
9. Finish by removing test resources and cleaning up diagnostic dumps.
10. Document the reference keeping the old WAR alive, not just the Metaspace increase.

## 49. Lab 4: Container Memory and Heap Cap

1. Run staging Tomcat in a container with a clear memory limit and sufficient headroom.
2. Set `-Xmx` lower than the limit, avoiding configurations forced to OOM.
3. Record cgroup `memory.max`/`current`/`events` and process RSS.
4. Compare heap used/committed, Metaspace, direct buffer pool, and `ThreadCount`.
5. Gradually increase workload within safe bounds; observe cgroup usage and JVM pool metrics.
6. If `memory.current` exceeds the sum of heap used and direct buffer pool, analyze the other regions.
7. Try adjusting one parameter such as keep-alive connection count or max threads in staging to observe its effect.
8. Ensure shared nodes are not crashed; use resource quotas and stop thresholds before OOM.
9. Revert the configuration and verify memory recovers after a reasonable interval.
10. Conclude which memory region consumes headroom, without relying on a single metric.

## 50. Procedure for Changing JVM Memory Settings in Production

1. **Inventory:** Tomcat/JDK/GC version, Connector, Executor, WAR count, WebSocket, JDBC pool, container limit.
2. **Baseline:** heap after GC, Metaspace, BufferPool direct, ThreadCount, RSS, cgroup memory, and GC latency.
3. **Budget:** build heap + native/mapped/thread/GC + margin budget; determine worst-case burst.
4. **Hypothesis:** explicitly state whether you are addressing heap pressure, a Metaspace leak, direct buffers, or thread exhaustion.
5. **Staging:** load test, GC logs, NMT, and failover/canary with an equivalent workload.
6. **Security:** protect logs, heap dumps, JFR files, and diagnostic endpoints.
7. **One-node rollout:** change JVM flags on one instance, restart the right process, verify effective flags.
8. **Observe:** compare RSS, heap/GC, native trends, error rate, p95/p99, and container OOM events.
9. **Rollback:** keep prior flags/config and capacity headroom ready to revert if errors occur.
10. **Lifecycle:** check cleanup after redeploy/scale-in so no threads/connections remain from old WARs.
11. **Repeat:** whenever JDK, Tomcat, GC, protocol, or traffic mix changes, re-measure the budget.

Adjusting `server.xml`, JVM flags, and GC usually requires restarting the process according to how Tomcat is launched. Reloading a WAR does not change `-Xmx`, `-Xss`, or `MaxDirectMemorySize` of the running JVM.

## 51. Production Checklist

- [ ] Know the JVM memory limit and whether Tomcat runs on bare metal/host, VM, or cgroup/container.
- [ ] Understand `-Xmx` limits only the heap, not total process RSS.
- [ ] Know the heap, Metaspace, direct buffers, thread stacks, and code cache regions.
- [ ] Distinguish reserved/committed/used/RSS/cgroup usage in dashboards.
- [ ] Track heap after GC and GC pauses/overhead, not only instantaneous heap used.
- [ ] Track Metaspace/Compressed Class Space and loaded/unloaded classes.
- [ ] Track `java.nio BufferPool` direct/mapped without treating it as all native memory.
- [ ] Account for native memory headroom when adjusting `-Xmx`.
- [ ] Have a memory budget covering thread count/stacks, NIO/TLS, WebSocket, and JDBC.
- [ ] Verify `-Xss` is reasonable; do not lower stack size without testing.
- [ ] Understand virtual threads do not use one native stack per virtual thread.
- [ ] Verify effective JVM flags, JDK container awareness, and cgroup limits.
- [ ] If NMT is enabled, evaluate its overhead and do not mistake it for total native RSS.
- [ ] JFR/GC logs/dumps have proper quotas, permissions, and retention.
- [ ] `HeapDumpOnOutOfMemoryError` is not assumed guaranteed on kernel OOMKilled.
- [ ] Have lifecycle cleanup for `ThreadLocal`, Executors, JDBC pools, WebSocket, and MBeans.
- [ ] Have redeploy tests to detect Webapp ClassLoader/Metaspace leaks.
- [ ] Have dashboards for heap/Metaspace/direct/threads/RSS/cgroup alongside request/DB metrics.
- [ ] Have a runbook distinguishing Java heap OOME, Metaspace OOME, direct OOME, and container OOMKilled.
- [ ] Every memory flag change goes through staging tests, canary, and rollback.

## 52. Self-Check Questions

1. Why can a Tomcat process with `-Xmx2g` still use over 2 GiB of RSS?
2. How do heap, Metaspace, direct buffers, and thread stacks differ in what they store?
3. Does reserved address space equal committed or RSS? Why or why not?
4. Where do `-Xms`, `-Xmx`, and `MaxRAMPercentage` take effect?
5. Why does JVM Metaspace grow when the number of WARs/loaded classes increases?
6. How can an old classloader retained after redeployment prevent both heap and Metaspace from being freed?
7. Does `-XX:MaxDirectMemorySize` limit every JNI/native allocation?
8. What data does JVM `BufferPoolMXBean` `direct` reflect, and what does it miss?
9. When does an overly small `-Xss` cause `StackOverflowError`? When does thread count cause native OOM?
10. With virtual threads, why is multiplying `virtual_thread_count × -Xss` inappropriate?
11. How does NMT differ from RSS? Does NMT cover every native library?
12. Does cgroup `memory.current` necessarily equal the Tomcat process's RSS?
13. Why might a kernel OOMKilled not produce a heap dump or `hs_err`?
14. If post-GC heap grows steadily, how should you inspect caches/sessions/`ThreadLocal`?
15. Is an increase in committed Metaspace after redeployment always a leak?
16. Why can raising `-Xmx` starve headroom for direct buffers/native stacks?
17. Which metrics distinguish a heap leak from direct memory pressure?
18. How do Tomcat `maxThreads` and the actual platform thread count differ?
19. Outline safe steps to capture JFR or a heap dump in staging and protect the files.
20. If RSS grows while heap/direct/NMT are stable, what memory sources should be investigated?
21. Why is increasing the heap not a universal fix for every `OutOfMemoryError`?
22. Create a memory budget for a 4 GiB Tomcat container, stating assumptions and margins.

## 53. Conclusion

In Apache Tomcat, **the heap is only one part of JVM memory**. Application objects, sessions, and caches typically use the heap; **Metaspace** is tied to class metadata and Webapp ClassLoaders; **direct buffers** relate to NIO/I/O and can grow native memory; **platform thread stacks** consume virtual address space and a portion of off-heap RAM. Alongside these are the **Code Cache, GC, JNI/native TLS, and mapped memory**. Thus you must distinguish `used`, `committed`, `reserved`, `RSS`, and `cgroup memory usage` before drawing conclusions.

Sustainable operations mean **planning a total budget with headroom**, simultaneously observing JVM MBeans, NMT, GC/JFR, process RSS, and container events; distinguishing Java `OutOfMemoryError` from kernel OOM kills; and managing the lifecycles of WARs, sessions, threads, direct buffers, and JDBC pools. Only with clear evidence should you adjust `-Xmx`, `MaxMetaspaceSize`, `MaxDirectMemorySize`, or `-Xss` through staging tests, canary rollouts, and rollback plans. The goal is not to consume 100% of allocated RAM, but to keep Tomcat **serving stably, releasing resources properly by lifecycle, and retaining sufficient headroom when production faces bursts or incidents**.
