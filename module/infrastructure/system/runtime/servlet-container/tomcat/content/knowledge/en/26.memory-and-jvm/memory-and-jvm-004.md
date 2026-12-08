# `OutOfMemoryError` by Memory Region

A Tomcat process can throw **`java.lang.OutOfMemoryError`** even when the heap still has free space, or be terminated by Kubernetes for exceeding its memory limit **without any `OutOfMemoryError` in Java logs**. Conversely, two applications both reporting `OutOfMemoryError: Java heap space` can have very different root causes: one may have an unbounded cache, while the other is simply handling a single report request too large for its heap budget.

The diagnostic key is not asking vaguely "did Tomcat run out of RAM?", but rather **which region failed to allocate, which limit is actually in effect, which object or resource is holding memory, and what events preceded the error**. Java heap, Metaspace, Compressed Class Space, direct buffers, thread stacks, native allocations, JIT/GC memory, and memory charged toward the container limit are not the same region. Increasing `-Xmx` can fix legitimate heap shortages yet leave less native memory and cause the process to be `OOMKilled` even sooner.

This lesson belongs to the **Memory and JVM** chapter of module **RUNTIME_SERVLET_CONTAINER_TOMCAT**, focusing on Apache Tomcat architecture/operations as a servlet container for Java web applications—from connectors, servlet lifecycle, classloaders, WARs, sessions, and JNDI to logging, TLS, monitoring, performance, and production troubleshooting. The goal is to classify `OutOfMemoryError` by specific symptoms, pick tools measuring the right region, read JVM/OS metrics in a Tomcat context, and resolve incidents with verified evidence instead of guessing JVM flags.

## 1. Memory Map of a Tomcat JVM

Conceptual diagram (not drawn to actual size scale):

~~~mermaid
flowchart TB
    P[Tomcat Java process] --> H[Java heap]
    P --> M[Metaspace / Class metadata]
    P --> CC[Compressed Class Space]
    P --> D[Direct / mapped buffers]
    P --> TH[Platform threads / native stacks]
    P --> N[JVM native: GC, JIT, code cache, symbols]
    P --> J[JNI / native library / allocator]
    P --> OS[OS, file mappings, runtime overhead]
    H --> O[Servlet objects, HttpSession, cache, collections]
    M --> CL[Class definitions, classloader lifecycle]
    D --> IO[ByteBuffer, network I/O, mapped files]
~~~

In the diagram, Compressed Class Space is a specialized portion of metadata memory when compressed class pointers are enabled; do not mechanically double-count it against all Metaspace/JVM memory figures. Native/OS memory also depends on JVM vendor, operating system, filesystem mappings, container limits, and loaded library agents.

### 1.1. Table Distinguishing Regions

| Region/group | What does it hold? | Typical limits | Exhaustion symptoms |
|---|---|---|---|
| Java heap | Java objects, arrays, `HttpSession` attributes, caches | `-Xmx`; container-aware heap ergonomics | `Java heap space`, `GC overhead limit exceeded` |
| Metaspace | Metadata of JVM-loaded classes | `-XX:MaxMetaspaceSize` if set; native/container limits | `Metaspace` |
| Compressed Class Space | Specialized class metadata space when compressed class pointers are enabled | `-XX:CompressedClassSpaceSize` and VM limits | `Compressed class space` |
| Direct buffers | Native memory tied to `ByteBuffer.allocateDirect` or NIO | `-XX:MaxDirectMemorySize` for corresponding allocation paths | `Cannot reserve ... direct buffer memory` |
| Platform thread stacks | Native stacks and OS structures for threads | `-Xss`, OS/cgroup pids limits, address space | `unable to create native thread` |
| Code cache/JIT/GC | JIT code, metadata, and internal JVM structures | Specific JVM flags; native/container budget | Native allocation failures, JVM-specific errors |
| Native libraries/JNI | C/C++ libraries, native drivers, compression, image processing | Native allocator and OS/container budget | Native OOME, crash, unexplained RSS growth |
| OS/container accounting | RSS/cgroup memory charges, page cache, and related areas | `memory.max` / Kubernetes memory limit | `OOMKilled`/SIGKILL, possibly no Java OOME |

Do not treat all rows in the table as independent regions that can simply be summed. For instance, NMT (Native Memory Tracking) separates `reserved`/`committed` by category, whereas container memory usage and RSS follow different accounting rules. These figures **support cross-checking**, not necessarily summing to one exact total.

### 1.2. Reserved, Committed, Used, and Resident Differ

| Term | How to understand it |
|---|---|
| Reserved | Virtual address range set aside by the JVM; may not yet consume physical RAM |
| Committed | Region committed by the JVM/OS for use under the corresponding mechanism |
| Used | Amount counted as in use by a specific metric; region/implementation-dependent |
| RSS | Resident memory pages attributed to the process by the OS at measurement time |
| Container `memory.current` / working set | Memory per cgroup/monitoring accounting; may include items not equivalent to RSS |
| `-Xmx` | Maximum Java heap ceiling, **not** total JVM RAM limit |

For example, a JVM has 2 GiB Java heap reserved, 768 MiB committed, and 510 MiB used. You cannot conclude the process consumes 2 GiB of physical RAM. Nor can you conclude the container only needs 768 MiB, because Metaspace, native stacks, direct buffers, JIT, GC, mapped files, and other sources also consume resources.

## 2. First Distinguish `OutOfMemoryError` from `OOMKilled`

### 2.1. Java `OutOfMemoryError`

`java.lang.OutOfMemoryError` is a subclass of `Error`. It can be thrown by the JVM or a library when resource allocation/limits fail. The specific detail message is a classification clue, not the final diagnosis.

Examples:

~~~text
java.lang.OutOfMemoryError: Java heap space
java.lang.OutOfMemoryError: GC overhead limit exceeded
java.lang.OutOfMemoryError: Metaspace
java.lang.OutOfMemoryError: Compressed class space
java.lang.OutOfMemoryError: unable to create native thread
java.lang.OutOfMemoryError: Requested array size exceeds VM limit
~~~

Some native/direct-memory failures use different messages by JDK/vendor, e.g., failing to reserve direct buffer memory. Some fatal JVM errors emit `hs_err_pid*.log` rather than throwing a catchable Java exception.

Do not assume every `OutOfMemoryError` immediately stops the JVM. It can occur on a single request thread, executor, or background task while the process temporarily stays alive; however, application state may already be unsafe and require a designed fail/restart policy.

### 2.2. Container `OOMKilled`

If a cgroup/container exceeds its memory limit, the Linux OOM killer or runtime can terminate the process via signal **without letting the JVM generate a heap dump or log a stack trace**. In Kubernetes you commonly see reason `OOMKilled` and exit code `137`/SIGKILL; however, **exit 137 alone does not prove `OOMKilled`**, because SIGKILL can also come from other actions.

To distinguish, inspect:

- Kubernetes container `lastState.terminated.reason`, `exitCode`, and timestamps.
- Pod events, container restart count, and cgroup memory events when authorized.
- Peak memory/working set vs memory limit, CPU throttling, and load before restart.
- Host/kernel OOM logs, if environment access allows.
- Whether a Java OOME/`hs_err`/heap dump appeared just before process death.

The absence of `OutOfMemoryError` in `catalina.log` **does not rule out memory exhaustion**. Conversely, a Java OOME may precede a process restart; check event ordering rather than picking a single cause from one log line.

### 2.3. Special Cases

| Symptom | What to distinguish |
|---|---|
| Java OOME with stack trace and JVM stays up | A single allocation failed; check region, recurrence, app health |
| Java OOME and process exits per policy | `-XX:+ExitOnOutOfMemoryError` or `-XX:+CrashOnOutOfMemoryError` may be enabled |
| Pod `OOMKilled`, no heap dump | Kernel may have killed before JVM ran OOME handler |
| JVM fatal error with `hs_err_pid` | Possible native/JVM crash, not identical to Java heap space |
| 503/504 under high memory pressure | Possible GC pauses, thread/connection saturation, not necessarily OOME yet |
| RSS rises while heap used stays flat | Suspect native/direct/metaspace/thread stacks/mapped memory; don't rush to grow heap |

## 3. Decision Tree by Error Message

~~~mermaid
flowchart TD
    A[Tomcat slow, restarting, or reporting OOME] --> B{Java OutOfMemoryError present?}
    B -->|No| C{Container/OS reports OOM kill?}
    C -->|Yes| D[Measure cgroup/RSS and native/heap budget]
    C -->|No| E[Check GC, deadlock, crash, deploy, dependency]
    B -->|Yes| F{Detail message?}
    F -->|Java heap / GC overhead| G[Heap usage, live set, heap dump, allocation]
    F -->|Metaspace / Class space| H[Class counts, classloaders, redeploy, Metaspace]
    F -->|Direct buffer| I[BufferPool, direct allocations, native budget]
    F -->|Native thread| J[Thread count, stack size, pids, OS memory]
    F -->|Array VM limit| K[Allocation length, input validation, data structure]
    F -->|Other native failure| L[NMT, RSS, JNI, OS logs, hs_err]
    G --> M[Gather evidence and pick verified mitigation]
    H --> M
    I --> M
    J --> M
    K --> M
    L --> M
    D --> M
~~~

Record the **verbatim message, Java version, Tomcat version, timestamp, thread/stack trace, cgroup memory limit, JVM flags, and most recent deploy**. Do not change `-Xmx` before knowing whether you are dealing with heap or another region.

## 4. `Java heap space`: No Room Left for Java Objects

### 4.1. What Does Java Heap Contain in Tomcat?

Objects and arrays serving HTTP requests, servlets/filters/listeners, frameworks, sessions, ORM entities, collections, caches, JSON trees, log payloads, and many other Java structures are typically allocated on the heap.

~~~text
Java Heap
├── Request/response objects
├── Servlet and application state
├── HttpSession and session attributes
├── Cache / collections / maps / sets
├── JSON/XML parsed object graphs
├── ORM entities and persistence context
├── byte[] / char[] / String data
└── References to off-heap resources (wrapper Java objects)
~~~

A `ByteBuffer` wrapper can reside on the heap while the direct buffer content sits in native memory. Hence a heap dump can reveal the Java reference retaining a direct buffer while **failing to reflect total off-heap bytes** in retained heap size.

### 4.2. When Does a Heap Error Happen?

Typical message:

~~~text
Exception in thread "http-nio-8080-exec-37"
java.lang.OutOfMemoryError: Java heap space
~~~

Possible causes:

- Live object graph growing unboundedly from caches, static `Map`s, or sessions.
- Requests processing oversized data: reading full bodies into `byte[]`, parsing huge JSON into trees, building reports in memory.
- Rising concurrent requests pushing total transient memory past the heap budget.
- ORM/JPA holding many entities in the persistence context without pagination/clearing.
- `ThreadLocal`, schedulers, or queues retaining objects past their business lifecycle.
- Heap sizing too low for the **legitimate live-set** after workload growth.

Do not call every case above a "memory leak." A **leak** means objects no longer needed functionally still have reference paths retaining them; a valid workload can have a live-set larger than the configured heap even without any leak.

### 4.3. Distinguishing Allocation Spikes from Leaks

| Signal | Allocation spike / insufficient capacity | Memory leak/retention |
|---|---|---|
| Heap used | Jumps sharply on large requests or batches | Rises gradually over time |
| After-GC occupancy | Can return to baseline after traffic subsides | Post-GC baseline climbs steadily |
| Heap dump | Many short-lived objects or large valid dataset | Dominator retains unneeded objects |
| When traffic drops | Pressure eases | Memory is not reclaimed as expected |
| After restart | Error clears temporarily, may recur under load | Error clears temporarily, then climbs back over time |

This is a reference pattern, not an absolute test. An intentional cache can also raise post-GC usage, and a leak may appear only under high traffic. Combine heap dumps/dominator trees with real business logic.

### 4.4. Tomcat-Specific Heap Pressure

**`HttpSession`:** Session attributes can hold large carts, DTOs, `byte[]`, or object graphs containing entities. High `activeSessions` alone does not mean a leak; multiply by the **actual average size per session** and check timeouts/invalidation. With session replication, serialized copies/replication queues add further cost.

**HTTP buffers/large payloads:** A handler calling `request.getInputStream().readAllBytes()` can allocate giant arrays on the heap if no body limit exists. Reverse proxy limits only block traffic passing through that proxy; direct backend Tomcat access or other routes must still be protected.

**Framework caches:** Template engines, JSON serializers, Hibernate L2 caches, HTTP response caches, and in-memory feature data each have different eviction policies. Measure hit rates/entry counts/bytes rather than blindly disabling caches without assessing throughput.

**JDBC:** Unbounded `SELECT` queries can be materialized into `List`s of millions of rows; connection pool size does not bound the size of object graphs on the heap. Paginate or stream/fetch-size properly according to driver and transaction semantics.

### 4.5. Reducing Heap Risk Without Blindly Raising `-Xmx`

1. Limit body sizes, multipart sizes, element counts, and JSON depth per API contract.
2. Paginate/stream results; avoid building entire reports in `byte[]`.
3. Cap cache entries/bytes/TTL with clear eviction policies.
4. Keep `HttpSession` attributes small with sensible lifecycles/timeouts.
5. Limit concurrency/queueing during bursts; apply backpressure at the right layers.
6. Audit `ThreadLocal`, static references, scheduled tasks, and unbounded queues.
7. Raise `-Xmx` only with evidence that the legitimate live-set needs more and native headroom remains adequate.

## 5. `GC overhead limit exceeded`: Too Much Time Collecting, Too Little Reclaimed

An error may appear as:

~~~text
java.lang.OutOfMemoryError: GC overhead limit exceeded
~~~

This signals the JVM is spending excessive time running garbage collection while reclaiming too little heap according to the supported policy/GC. It generally relates to heap pressure or an overly high live-set, **not a separate memory region outside the Java heap**.

### 5.1. Why Can It Occur?

- Heap nearly full due to caches/retained objects.
- Heavy short-lived allocations creating intense GC pressure alongside a large live-set.
- Heap far too small for actual load.
- A leak forcing GC to run repeatedly without freeing enough space afterward.

Looking solely at GC collection counts is insufficient; check GC pause times, after-GC occupancy, allocation rate, and the error message. Different GC implementations and JDK versions have different exact threshold policies.

### 5.2. Do Not "Fix" It by Disabling the GC Overhead Limit

Some HotSpot JVMs support `-XX:-UseGCOverheadLimit`, yet turning off the detector **does not remove the underlying heap shortage**; it only changes how failure manifests, potentially leaving the application GC-thrashing for much longer.

Prioritize resolving retention/allocations and heap budgeting. When increasing heap, observe latency, GC pauses, RSS, and container limits afterward.

### 5.3. GC Logs for Investigation

On JDKs supporting Unified Logging, an illustrative config:

~~~text
-Xlog:gc*,safepoint:file=/var/log/tomcat/gc.log:time,uptime,level,tags:filecount=5,filesize=20M
~~~

Pick a writable path with appropriate permissions, sufficient space, and rotation. JVM options must go into the actual launch config before restarting. Do not copy new `-Xlog` syntax onto an old Java 8 runtime without checking support.

GC logs provide pre/after occupancy progression, pauses, allocations, and GC pressure signs, yet **do not identify exactly which Java objects are retained**. For ownership, you need a heap dump/profiler.

## 6. Metaspace: Space for Class Metadata

Since HotSpot/JDK 8, class metadata primarily resides in Metaspace allocated from native memory rather than PermGen in older JVMs. In Tomcat, Metaspace ties closely to loaded class counts and **`WebappClassLoader` lifecycles across redeployments**.

### 6.1. Symptoms and Meaning

~~~text
java.lang.OutOfMemoryError: Metaspace
~~~

Metaspace can run out of room because `-XX:MaxMetaspaceSize` is set low, the legitimate class count is very large, or classloaders are not reclaimed after applications undeploy. Even without `MaxMetaspaceSize`, metadata memory remains bound by native address space and container/OS limits—it is not infinite.

### 6.2. Why Is Tomcat Vulnerable During Hot Deploy?

Each WAR has a `WebappClassLoader` responsible for loading its classes and libraries. When a Context stops/redeploys, the old version's classes can be reclaimed if the old classloader **has no remaining live references** and the JVM performs class unloading.

~~~text
Deploy 1:
  InventoryClassLoader#1 -> app classes, objects, metadata

Redeploy:
  InventoryClassLoader#2 -> new classes and metadata
  InventoryClassLoader#1 -> freed only if no longer retained

Multiple redeploys:
  InventoryClassLoader#1, #2, #3... remain retained
  -> Metaspace/class count grows
~~~

Common retainers of old classloaders:

- Self-created threads or unstopped scheduled executors still holding the webapp's TCCL.
- `ThreadLocal`s on long-lived threads holding values/types from the old webapp.
- JDBC drivers registered by `WebappClassLoader` and not deregistered.
- Timers, MBeans, shutdown hooks, or static caches in parent classloaders holding webapp objects.
- Unclosed logging appenders/handlers, custom JDBC/HTTP clients, or native resources.
- Frameworks generating dynamic proxies/classes uncontrollably due to misconfiguration.

Not every redeploy causes abnormal Metaspace growth: the JVM may retain reserved memory for reuse even after classloaders unload. Distinguish **currently loaded classes, unloaded counts, committed Metaspace, and live classloaders** carefully; do not mistake high reserved values for a leak.

### 6.3. Investigation Tools

On HotSpot/JDKs with `jcmd` and proper permissions:

~~~bash
jcmd ACTUAL_PID VM.classloader_stats
jcmd ACTUAL_PID VM.metaspace
jcmd ACTUAL_PID GC.class_histogram
~~~

Available diagnostic commands vary by JDK/vendor and some have specific prerequisites. `GC.class_histogram` carries significant cost and can cause pauses; avoid calling it repeatedly during peak traffic. `VM.classloader_stats` or `VM.metaspace` (where available) inspect classloaders/Metaspace, yet do not replace retained-reference analysis from a heap dump.

### 6.4. Systematic Resolution

1. Align loaded class count, committed Metaspace, and redeploy events on a timeline.
2. Identify which old-version `WebappClassLoader`s remain alive.
3. Use a heap dump to find GC roots retaining the classloader or objects from the old WAR.
4. Close schedulers/executors/clients/handlers in Context lifecycle hooks, and fix `ThreadLocal` and JDBC deregistration.
5. Test multiple deploy/undeploy cycles in staging, observing class unloading and post-GC Metaspace trends.
6. Raise `MaxMetaspaceSize` only if legitimate class metadata needs more room and the native budget permits.

Tomcat includes **`JreMemoryLeakPreventionListener`** and certain classloader leak prevention/detection mechanisms; they handle known cases yet **cannot substitute for application code stopping its threads and releasing references**.

## 7. Compressed Class Space: Metadata Region with Its Own Limit

Message:

~~~text
java.lang.OutOfMemoryError: Compressed class space
~~~

When HotSpot uses compressed class pointers, a portion of class-related metadata lives in **Compressed Class Space**. This region has a limit/reservation tied to `-XX:CompressedClassSpaceSize` and JVM configuration. Depending on the JDK and whether compressed class pointers are enabled, the failure may behave differently.

### 7.1. Metaspace and Compressed Class Space Are Not the Same

| Aspect | Metaspace | Compressed Class Space |
|---|---|---|
| Contents | Class metadata in general | Metadata serving compressed class pointers |
| Configuration | `-XX:MaxMetaspaceSize` | `-XX:CompressedClassSpaceSize` |
| Symptom | `OutOfMemoryError: Metaspace` | `OutOfMemoryError: Compressed class space` |
| Signals | Class count, classloader lifetime, committed metadata | Compressed class space used/committed/max |
| Tomcat risk | Classloader leak after redeploy, many dynamic classes | Dynamic classes/classloader retention within CCS limit |

**Never assume raising `MaxMetaspaceSize` automatically fixes `Compressed class space`.** If the CCS-specific limit triggers the error, check `-XX:CompressedClassSpaceSize` alongside compression settings, class counts, and native/container constraints.

### 7.2. Questions to Check Before Editing Flags

- Does the JDK currently have compressed class pointers enabled?
- Do `MemoryPoolMXBean` metrics expose Compressed Class Space?
- How many classloaders/classes exist before and after redeploy?
- Is framework config generating proxy classes uncontrollably?
- Can old classloaders be freed instead of raising the limit?

With compressed class space, **reserved** space can look large while committed/used is small; do not treat `reserved == RSS`. Changing heap sizing or compressed oops/class pointers can shift HotSpot ergonomics; verify on the actual JDK rather than relying on tables from another version.

## 8. Direct Buffer Memory: Running Out of Native Buffers While Heap Is Fine

Tomcat uses NIO networking, and applications may use `ByteBuffer.allocateDirect`, NIO channels, TLS/network libraries, or serialization/native compression libraries. Direct buffers keep their data outside the Java heap, even though wrappers/references are managed as Java objects.

### 8.1. Symptoms

Messages may look like:

~~~text
java.lang.OutOfMemoryError:
  Cannot reserve 16777216 bytes of direct buffer memory
  (allocated: ..., limit: ...)
~~~

Exact messages vary by JDK. On many NIO direct-buffer allocation paths, HotSpot enforces a limit tied to `-XX:MaxDirectMemorySize`. However, **not every native allocation or memory-mapped region falls under this same limit**.

### 8.2. Why Can Raising `-Xmx` Make Things Worse?

Suppose a cgroup limit is 1 GiB, max heap is 800 MiB, and Metaspace, direct buffers, code cache, thread stacks, and native overhead must all share the remainder. If direct buffer allocations surge, the process can be `OOMKilled` even while `heap used` is only 500 MiB.

Conversely, if the direct buffer limiter itself is reached while plenty of native budget remains, the issue may be direct buffer retention/concurrency or `MaxDirectMemorySize` sizing. Those are two different scenarios needing different fixes.

### 8.3. Monitoring with `BufferPoolMXBean`

Java SE provides `java.lang.management.BufferPoolMXBean` for pools such as `direct` and `mapped` when supported by the JVM. Useful attributes:

| Attribute | Meaning |
|---|---|
| `Name` | Pool name, commonly `direct`/`mapped` |
| `Count` | Number of buffers in the pool per JMX |
| `MemoryUsed` | Bytes of memory used by the pool per implementation |
| `TotalCapacity` | Total recorded capacity of the buffers |

`BufferPoolMXBean` does not cover **every** native/JNI allocation, so low direct values do not rule out a native memory leak in another library. Discrepancies between allocated bytes, `memoryUsed`, RSS, and NMT can occur.

### 8.4. Practical Causes

- Application allocates direct buffers unboundedly or retains references too long.
- Too many concurrent connections/network buffers, especially during concurrency spikes.
- Frameworks/network clients retain `ByteBuf` or direct buffers without proper ownership release.
- Large file sends/receives via libraries using direct/mapped buffers without bounds.
- `-XX:MaxDirectMemorySize` configured below legitimate demand.
- Insufficient total container native memory even before the direct pool reaches its own cap.

Libraries like Netty have their own pooling/leak detection and allocation policies; **do not** assume every Netty `ByteBuf` appears fully in JDK direct `BufferPoolMXBean` metrics. Check the library's own metrics/leak detector.

### 8.5. Resolution Steps

1. Measure direct/mapped buffers, connections, network throughput, and in-flight requests over time.
2. Identify the library/endpoint creating buffers and reference lifecycles.
3. Close channels, HTTP clients, and resources properly; follow pooling/release contracts.
4. Cap concurrency, request/response sizes, and streaming buffer budgets.
5. Verify `-XX:MaxDirectMemorySize` and total native headroom.
6. Adjust limits only when legitimate workload, measurements, and cgroup limits permit.

Do not call `System.gc()` from a Servlet hoping to reclaim direct buffers immediately. Release timing can depend on GC/cleaner/reference processing or explicit library release, and is not guaranteed by that call.

## 9. `unable to create native thread`: Not Just a Heap Issue

Example error:

~~~text
java.lang.OutOfMemoryError: unable to create native thread
~~~

This message can appear when the JVM cannot create another OS platform thread due to low native memory/virtual address space, hitting process/thread limits (`ulimit`, cgroup `pids.max`, systemd `TasksMax`), or similar OS constraints. Some Java versions report detailed strings differently.

### 9.1. Where Can Tomcat Spawn Many Threads?

- Connector request executor or custom `Executor` `maxThreads`.
- Webapp-created schedulers left unstopped after redeploy.
- JDBC pool housekeeper/validation threads and HTTP client event loops.
- Unbounded framework async executors.
- Thread-per-task designs lacking capacity control.
- Native/platform threads for JIT, GC, and JVM services.

**Virtual threads** have a different stack mechanism from platform threads and do not map one-to-one to OS threads; do not use `-Xss × virtual thread count` to estimate RSS. Nevertheless, carrier/platform threads, heap objects, scheduling, and OS limits remain important resources.

### 9.2. Stack and PID Limits

A platform thread typically has a native stack whose scale is influenced by `-Xss` and OS mechanisms. Raising platform thread counts consumes virtual address space/resident memory and approaches OS/cgroup pid limits.

~~~text
Service threads:
  250 Connector threads
  150 app custom pool threads
   80 scheduler / client / JVM threads
  -----------------------------------
  480 platform threads (illustrative example)
~~~

The sum above only illustrates capacity planning; do not assume every thread commits the same native memory. Thread stacks differ in reserved vs committed memory. Depending on the OS, cgroup pids also count tasks/processes and other threads in the same group.

### 9.3. Tools to Check

On Linux, in an authorized environment:

~~~bash
# Total threads of a process.
ps -o pid,nlwp,rss,vsz,cmd -p ACTUAL_PID

# OS and service account limits.
ulimit -u

# Container cgroup v2 (if paths exist).
cat /sys/fs/cgroup/pids.max
cat /sys/fs/cgroup/pids.current

# JVM thread dump; may carry overhead on an overloaded process.
jcmd ACTUAL_PID Thread.print -l
~~~

These commands are read-only in authorized systems. Cgroup paths differ on cgroup v1 or certain containerized setups; do not infer `pids.max` if the file is absent. `ulimit -u` in an interactive diagnostic shell does not necessarily equal the **service process's** limit; inspect the service manager or `/proc/PID/limits` for the exact process.

### 9.4. Fix the Right Spot

If `maxThreads` is high, inspect DB pool, queueing, and p95 latency simultaneously; controlled reduction of thread counts with backpressure can work better than raising them further. If the app creates unbounded cached thread pools, replace them with bounded executors, cancellation, and shutdown lifecycles.

If cgroup pids is a genuine bottleneck for legitimate threads, you may need to raise the limit after a capacity review; yet **raising `pids.max` will not cure a thread leak**. Lowering `-Xss` can allow more threads in some cases yet raises `StackOverflowError` risk for deep call stacks; do not use an overly small `-Xss` as a quick patch.

## 10. `Requested array size exceeds VM limit`

Example:

~~~text
java.lang.OutOfMemoryError: Requested array size exceeds VM limit
~~~

This error appears when code or a library tries to allocate an array larger than the JVM permits, **even when ample heap remains**. A single Java array cannot necessarily span the entire heap; representation/implementation limits bound element counts.

Typical causes:

- Casting file size or `Content-Length` to `int` without overflow checks.
- Merging multiple byte arrays into a single massive array.
- Miscalculating `List`/`ByteArrayOutputStream` capacity on unbounded input.
- Using one array to hold an entire large report/file instead of streaming.

Remediation usually involves bounding inputs, checking length math, chunking/streaming, or changing data structures. **Increasing `-Xmx` does not remove the VM array length limit.**

Minimal validator example:

~~~java
public static int checkedBufferSize(long requestedBytes, int allowedBytes) {
    if (requestedBytes < 0 || requestedBytes > allowedBytes) {
        throw new IllegalArgumentException("Request exceeds buffer limit");
    }
    return Math.toIntExact(requestedBytes);
}
~~~

This pattern enforces an application-owned limit and avoids unchecked `long → int` casts; `allowedBytes` must be reasonable—well below VM array limits and actual heap/concurrency budgets. In production, use streaming for large files rather than simply raising `allowedBytes`.

## 11. Native Allocation Failures, Swap, and Memory Mappings

Not every native memory failure is reported by the JVM with one identical string. Some HotSpot diagnostics include:

~~~text
java.lang.OutOfMemoryError: request ... bytes for ... Out of swap space?
java.lang.OutOfMemoryError: Map failed
Native memory allocation (malloc) failed to allocate ... bytes
There is insufficient memory for the Java Runtime Environment to continue.
~~~

These strings are **illustrative message families**; some are Java `OutOfMemoryError`s and some are fatal JVM errors producing `hs_err_pid*.log`. Exact wording varies widely by JVM/JDK/OS. Do not lump all native allocation failures under "Java heap leak."

### 11.1. Native Memory Sources

- JVM GC data structures, JIT compiler, and compiled code cache.
- Native libraries called via JNI/JNA, native compression, crypto, or image processing.
- Direct/mapped `ByteBuffer`s and NIO internals.
- Platform thread stacks and OS thread structures.
- Class metadata and Metaspace.
- Memory-mapped files or Class Data Sharing (CDS).
- C runtime allocator, memory fragmentation, and per-thread arenas/caches.
- Monitoring/profiling agents or `javaagent`s.

### 11.2. Native Memory Fragmentation

A process may fail to allocate a large contiguous region due to virtual address space limits or fragmentation, even when total free memory looks sufficient. On 32-bit systems or tight address-space limits this happens more easily; 64-bit JVMs are still subject to OS/container policies.

Monitor RSS, virtual size (VSZ), mappings, native committed, and OS errors. Do not assume "500 MiB free RAM means a 500 MiB `malloc` will succeed" if contiguous space is needed or cgroup/commit/swap policies differ.

### 11.3. Memory-Mapped Files

`MappedByteBuffer` typically represents a file mapped into address space. Holding references/channels/mappings too long threatens virtual address space, file handles, and OS native memory; RSS of mapped pages also depends on which pages are touched.

Do not assume `-XX:MaxDirectMemorySize` governs all memory mappings identically. Verify actual NIO/JDK behavior and track `BufferPoolMXBean`, OS mappings, and related native allocations.

### 11.4. JVM Code Cache

JIT-compiled code lives in the code cache, often split into distinct code heaps depending on the JDK. When full, you may see warnings that JIT compilation is restricted or JVM-specific messages, **not necessarily `java.lang.OutOfMemoryError`**. Enabling/raising `ReservedCodeCacheSize` is not a fix for `Java heap space`.

For applications with many dynamically generated methods or framework instrumentation, monitor the `CodeCache` `MemoryPoolMXBean`, compilation activity, and logs. Inspect these alongside Metaspace/class counts when a release introduces many generated classes.

### 11.5. When to Read `hs_err_pid`?

On a fatal JVM error, HotSpot may write `hs_err_pidPID.log` containing native stacks and memory/JVM info. Preserve it during incidents, noting it can contain command lines, environment variables, paths, register/memory dumps, and sensitive data. Never upload the raw file to public tickets. Check `-XX:ErrorFile` if configured, verify disk permissions/capacity, and protect the file.

## 12. Total Tomcat Memory Budget in VMs/Containers

### 12.1. A Capacity Model, Not an Absolute RSS Formula

~~~text
Java process memory budget
  Java heap committed / used
+ Metaspace and Compressed Class Space committed
+ Direct/mapped buffers and native I/O
+ Platform thread stacks
+ JVM native for GC/JIT/code cache
+ JNI/native libraries/agents/runtime
+ OS mappings, allocator overhead, other regions
------------------------------------------------
  Compared against cgroup memory limit and actual RSS/working set
~~~

Lines may overlap depending on measurement tools, and you must not blindly sum NMT committed with OS page cache to equal exact `memory.current`. This is a **budgeting model** identifying groups to track.

### 12.2. Sizing Example on a 2 GiB Container

Suppose (all numbers illustrative; measure your workload):

| Category | Example budget |
|---|---:|
| Container memory limit | 2,048 MiB |
| JVM max Java heap `-Xmx` | 1,024 MiB |
| Metaspace and class metadata | 180 MiB |
| Direct buffers/native I/O | 200 MiB |
| Platform threads/stacks and runtime | 180 MiB |
| GC/JIT/code cache/agents/other native | 180 MiB |
| Margin for traffic bursts/OS charges | 284 MiB |

The illustrative allocation sums to exactly 2,048 MiB, yet this **is not an exact RSS prediction**. Native regions fluctuate over time, actual items may be larger or smaller, and committed differs from resident. In production measure peak RSS/container memory, post-GC heap, NMT, direct buffers, thread counts, and GC/JVM native overhead.

### 12.3. Why Is `-Xmx` Close to the Container Limit Dangerous?

A 2 GiB pod memory limit with `-Xmx 1900m` can be `OOMKilled` due to native memory even before heap touches 1900 MiB. If the app genuinely requires that much heap, raise the container memory budget or trim other regions after measuring, rather than letting heap claim nearly the entire cap.

Conversely, setting `-Xmx` too small can trigger heap OOMEs while the container still has ample room. Balance against workload rather than assuming 50%, 70%, or 80% is optimal for every app.

### 12.4. Heap Ergonomics in Containers

Modern HotSpot JVMs include container-aware sizing and flags such as:

~~~text
-XX:MaxRAMPercentage=...
-XX:InitialRAMPercentage=...
-XX:MinRAMPercentage=...
~~~

These let the JVM compute heap relative to detected memory; they **do not** cause the JVM to cap total native memory in the container. If `-Xmx` is set, that explicit setting can govern max heap; inspect effective JVM flags.

To verify (on a supporting JDK with permissions):

~~~bash
jcmd ACTUAL_PID VM.command_line
jcmd ACTUAL_PID VM.flags
jcmd ACTUAL_PID GC.heap_info
~~~

Do not infer JVM configuration from Dockerfile or Helm values if the runtime process received different options via `JAVA_OPTS`, `CATALINA_OPTS`, or a service wrapper. Verify the running Tomcat instance's actual Java version and flags.

### 12.5. Multi-Process Pods and Sidecars

If a pod runs Tomcat plus a sidecar collector/proxy, they typically have separate container-level memory limits; some platforms also enforce pod-level limits. Identify the exact cgroup of the Java process. Never take total pod memory as the JVM's detected `MaxRAM`. Sidecars/metrics scrapers use their own memory yet still share host resources.

### 12.6. Load Multiplies Memory Usage

If each in-flight request holds an average 2 MiB object graph (for instance), 300 concurrent requests demand hundreds of MiB of transient memory on top of baseline app state. Hence performance and memory sizing cannot be separated from:

- Tomcat `maxThreads`/Executor/concurrency.
- Request payloads and response serialization.
- JDBC pool size and DB wait duration.
- Async tasks, executor queues, and retries.
- Buffer sizes, compression, and HTTP clients.

Raising `maxThreads` from 200 to 800 while the DB pool stays at 20 simply increases waiting requests and heap pressure without increasing database throughput.

## 13. Monitoring: Which Signals Point to Which Region?

A dashboard should separate JVM, process/OS, and container memory:

| Metric | Where to collect | Meaning/limitations |
|---|---|---|
| Heap used, committed, max | `MemoryMXBean`/metrics framework | Excludes native direct buffers and stacks |
| MemoryPool Metaspace used/committed | JMX `MemoryPoolMXBean` | Distinct from Heap |
| Compressed Class Space used/committed | JMX, when available | Does not represent all of Metaspace |
| BufferPool direct count/memoryUsed | `BufferPoolMXBean` | Does not cover all JNI native allocations |
| Loaded/unloaded class count | `ClassLoadingMXBean` | Hints at classloader lifecycle |
| Live/peak thread count | `ThreadMXBean` | Distinguish platform vs virtual threads |
| GC pauses, after-GC occupancy | JFR/GC logs/Micrometer | Detects heap pressure/GC thrashing |
| Process RSS/VSZ | OS process metrics | Resident vs reserved virtual address differ |
| Container memory usage/limit | cgroup/cAdvisor/Kubernetes metrics | May include off-JVM OS charges |
| Container OOM events/restarts | cgroup/Kubernetes | Can occur without a Java OOME |
| NMT committed by subsystem | `jcmd VM.native_memory` | Tracks HotSpot VM-managed parts, not fully JNI |

### 13.1. Signals to Place Side-by-Side

A helpful dashboard has at least three panels sharing a time axis:

~~~text
Panel A: Java heap used / committed / max + GC pause
Panel B: Metaspace used + Direct BufferPool memory + Live threads
Panel C: Container memory working set / limit + RSS + restart/OOMKilled
~~~

If heap is flat while RSS jumps quickly, pivot investigation to native memory. If post-GC heap climbs steadily, search for retained Java objects. If class counts/Metaspace rise after redeploys, search for old `WebappClassLoader`s. If threads climb alongside `unable to create native thread`, check executors/pids/stack budgets.

### 13.2. Avoid Concluding from Single Numbers

- `Heap used = 90%` of committed heap does not automatically mean impending OOME; check max and after-GC occupancy.
- Large Metaspace reserved does not automatically mean a memory leak.
- `maxThreads = 200` does not prove 200 threads exist if the executor hasn't spawned up to max.
- Small direct buffer pool metrics do not prove JNI/native memory isn't leaking.
- Rising Pod memory working set does not automatically point to a Java object.

### 13.3. Meaningful Alert Conditions

| Signal | Reference alert | Secondary conditions to watch |
|---|---|---|
| Post-GC heap usage steadily climbing near max | Warning/page by risk | GC pauses, allocation rate, app latency |
| Metaspace committed rising across multiple redeploys | Warning | Class unload count, classloader retention |
| RSS/container memory approaching limit | Urgent warning/canary rollback | Native breakdown and trend |
| `OOMKilled` event or abnormal process restart | Page if customer impact | Pod readiness and affected traffic |
| Platform threads rising fast toward `pids.max` | Warning | Thread dumps, executor queues, and lifecycle |
| Direct buffer memory near limit | Warning | Connections/buffer owners, error rate |

Do not page merely because a chart sits at 80% without load and latency context. Conversely, if a workload is dropping requests or actively `OOMKilled`, prioritize impact alerts even before collecting a complete native breakdown.

## 14. Evidence Gathering: Which Command Answers Which Question?

### 14.1. Configuration and Running JVM Info

~~~bash
jcmd ACTUAL_PID VM.command_line
jcmd ACTUAL_PID VM.flags
jcmd ACTUAL_PID VM.system_properties
jcmd ACTUAL_PID GC.heap_info
~~~

`VM.system_properties` can expose URLs, paths, or properties with sensitive data; run only when needed and **never attach raw output to public tickets**. `jcmd` generally requires matching OS privileges and a JVM with diagnostic attach enabled. If attach is disabled or the process has died, these commands will not work.

### 14.2. Heap Histogram

~~~bash
jcmd ACTUAL_PID GC.class_histogram
~~~

The histogram shows object counts and shallow bytes per class. Useful for spotting `byte[]`, `char[]`, `String`, `Map` entries, session objects, or framework entities occupying large heap shares.

However, a histogram does not show **reference-retaining paths** (GC roots/dominator tree), so you may see tons of `byte[]` without knowing which cache owns them. The command can trigger a significant pause, especially on large heaps; do not run repeatedly during peak traffic.

### 14.3. Heap Dump

On a supporting JDK with sufficient permissions/capacity:

~~~bash
jcmd ACTUAL_PID GC.heap_dump /secure-dumps/inventory-incident.hprof
~~~

A heap dump can be huge, pause the app briefly, or create disk pressure. Some commands may trigger a Full GC by default; behavior depends on JDK/flags. Use in production only after assessing impact and capacity, per incident runbook.

Heap dumps often contain object values: session tokens, personal data, API credentials, SQL values, JWTs, and other sensitive data. Encrypt them, restrict permissions, keep retention short, and use approved transfer channels. Never upload heap dumps to external tools lacking data approval.

### 14.4. Automatic Heap Dump on OOME

A fallback config:

~~~text
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/secure-dumps
~~~

Provision volume/disk/ACLs with ample capacity and test the path in an equivalent environment. A JVM OOME does not guarantee a heap dump succeeds; if the OS kills the process first, the path is unwritable, or the failure is native allocation, no useful file may appear.

Never store heap dumps in `webapps`, static resource directories, or public log collectors. Check file naming as generated by the JVM, since subsequent failures or restarts may generate different files.

### 14.5. Thread Dump

~~~bash
jcmd ACTUAL_PID Thread.print -l
~~~

Thread dumps help locate excessive platform threads, thread names, `WAITING`/`BLOCKED` states, stack traces inside HTTP clients/DB calls, and deadlocks. For virtual threads, the JDK provides dedicated dump/JFR mechanisms; traditional thread dumps may not show all virtual-thread activity as expected.

Thread dumps can also expose thread names, paths, arguments, or indirect app data; protect outputs. Do not read thread count alone and call it a thread leak; compare trends over time, states, and ownership.

### 14.6. Java Flight Recorder (JFR)

JFR captures allocation profiling, GC events, thread/monitor events, I/O, and some native memory signals depending on JDK/config. It is useful for hard-to-reproduce issues and observations prior to OOME.

Example command when JFR is available:

~~~bash
jcmd ACTUAL_PID JFR.start name=memory-incident settings=profile duration=120s filename=/secure-dumps/memory-incident.jfr
~~~

`settings=profile` carries distinct overhead and detail; measure and evaluate before production use. `.jfr` files can contain stack traces, class names, URLs, and sensitive data. Do not treat JFR as an equivalent to a heap dump: they answer different questions.

### 14.7. NMT: Native Memory Tracking

NMT is a HotSpot tool tracking JVM-managed memory across categories like Java Heap, Class, Thread, Code, GC, Compiler, Internal, and others. **NMT must be enabled at JVM startup**:

~~~text
-XX:NativeMemoryTracking=summary
~~~

Or `detail` if finer granularity is needed, after weighing overhead:

~~~text
-XX:NativeMemoryTracking=detail
~~~

Collection commands:

~~~bash
jcmd ACTUAL_PID VM.native_memory summary scale=MB
jcmd ACTUAL_PID VM.native_memory baseline
# Wait across a defined workload cycle and take diff:
jcmd ACTUAL_PID VM.native_memory summary.diff scale=MB
~~~

NMT carries overhead (Oracle documentation mentions roughly 5–10% depending on workload/mode), so test before permanent enablement. **You cannot switch NMT from off to summary/detail inside an already-running JVM with `jcmd`**; you must launch a new JVM with the flag. NMT also does not fully track JNI/third-party native memory and some JDK class library allocations, so it is not a full RSS measure.

### 14.8. NMT Reserved and Committed

Example output structure:

~~~text
Native Memory Tracking:
Total: reserved=..., committed=...

- Java Heap (reserved=..., committed=...)
- Class     (reserved=..., committed=...)
- Thread    (reserved=..., committed=...)
- Code      (reserved=..., committed=...)
- GC        (reserved=..., committed=...)
~~~

High `reserved` does not mean physical RAM is in use. When NMT `Thread` committed grows alongside platform thread count, that is one clue; when NMT `Class` committed grows alongside classloader retention, that is another. Compare **diffs after baseline under identical workloads**, rather than calling a leak from one snapshot.

### 14.9. OS/Cgroup Evidence

On Linux, when authorized:

~~~bash
ps -o pid,rss,vsz,nlwp,etime,cmd -p ACTUAL_PID
cat /proc/ACTUAL_PID/status
cat /proc/ACTUAL_PID/limits
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
~~~

These cgroup v2 paths apply only if the runtime/container exposes those files; cgroup v1 or other Kubernetes runtimes use different layouts. In Kubernetes, also check pod status/events and authorized node/cAdvisor metrics. Never modify cgroup files to investigate, and avoid drawing conclusions from reading the wrong process's cgroup.

## 15. Choosing Tools by Memory Region

| Message/signal | Priority tools | Evidence to look for |
|---|---|---|
| `Java heap space` | GC logs, heap dump, histogram, heap metrics | Dominators, retained objects, after-GC live-set |
| `GC overhead limit exceeded` | GC logs, allocation profiling, heap dump | GC thrashing, high live-set, allocation spikes |
| `Metaspace` | `ClassLoadingMXBean`, `VM.classloader_stats`, `VM.metaspace`, heap dump | Old `WebappClassLoader`s, dynamic classes, class counts |
| `Compressed class space` | `MemoryPoolMXBean`, class stats, flags | CCS committed/used/max, retained classloaders |
| `Direct buffer memory` | `BufferPoolMXBean`, NMT, library pool metrics | Direct allocations, channels/`ByteBuf` lifecycle |
| `Unable to create native thread` | Thread dumps, OS `nlwp`, `pids.current`/max, `-Xss` | Thread leaks, pids limit, stack budget |
| `Requested array size exceeds VM limit` | Stack trace, heap/allocation context, code review | Invalid length/overflow, huge contiguous arrays |
| Native allocation/fatal JVM error | NMT, RSS/maps, `hs_err`, native profiler | JNI/native allocations, fragmentation, code cache |
| Container `OOMKilled` | cgroup events, pod status, RSS/`memory.current` | OS kill and process peak vs container limit |

**One failure may require multiple tools.** For example, a `DirectByteBuffer` wrapper pinning native memory: a heap dump shows the Java retaining reference chain, `BufferPoolMXBean` gives total direct capacity, and NMT/RSS tracks the native budget. Never rely on one source while ignoring conflicting figures.

## 16. Production Runbook When Tomcat Reports OOME

A memory incident can cause continuous restarts, shift extra load onto surviving Tomcat nodes, drop sessions, or trigger database retry storms. Runbooks must prioritize **keeping the service and data safe**, then collecting evidence proportionate to impact.

### 16.1. 0–2 Minutes: Confirm Impact and Classify Error

1. Identify service/Host/Context, node/pod, artifact version, and failure timestamp.
2. Check edge/proxy 5xx, p95/p99 latency, Tomcat readiness, and healthy node count.
3. Identify whether it is a Java `OutOfMemoryError` message, container `OOMKilled`, or fatal crash.
4. Record `Xmx`/`MaxRAMPercentage`/`MaxMetaspaceSize`/`MaxDirectMemorySize` flags, memory limit, and classloader/deploy events.
5. Check whether a reload/restart loop or retry amplification is underway.

If a node was already killed, do not try running `jcmd` on the old PID. Pull previous pod logs, events, pre-saved heap dumps/JFR, GC logs, and metrics already in collectors.

### 16.2. 2–5 Minutes: Stabilize Traffic and Preserve Evidence

- Per LB policy, pull unready nodes out of rotation and drain connections if appropriate.
- Pause/defer non-essential batch imports or traffic causing allocation spikes.
- Apply controlled concurrency/rate limits so pressure does not cascade to DB and other nodes.
- Avoid restarting all nodes simultaneously without capacity and a rollback plan.
- If possible, keep one node/canary aside to gather diagnostics without risking user data.
- Ensure heap dump/GC/JFR files sit on proper volumes with adequate space and permissions.

Do not take a heap dump on a JVM riding the container limit without evaluating I/O/pauses; doing so can worsen the outage. For dead JVMs, rely on data collected **before** the crash.

### 16.3. 5–15 Minutes: Region-Specific Decisions

| Group | Priority |
|---|---|
| Heap space / GC overhead | After-GC usage, safe heap dump, allocation sources, load shedding, bounded caches/queues |
| Metaspace / CCS | Class counts, redeploy history, old classloaders, thread/driver/static-ref cleanup |
| Direct buffer | Direct `BufferPool`, network connection count, buffer owners, native headroom |
| Native thread | JVM/OS thread count, pids limit, executor leak, `-Xss` |
| Native/`OOMKilled` | Cgroup events, RSS/NMT, JNI/native allocations, container sizing |
| Huge array | Stack trace computing array length, request body/report size, bounds validation |

If strong evidence shows a new release introduced a retention leak or allocation spike, **rolling back the release** is usually safer than shipping untested JVM flag changes. Still mind schema migrations, cache/session compatibility, and in-flight requests.

### 16.4. After Reducing Impact: Root Cause and Long-Term Action

1. Record the timeline of heap/RSS/Metaspace/direct/threads and deploy/restart events.
2. Analyze dumps/dominator roots or region-specific NMT diffs rather than treating symptoms only.
3. Implement code/config fixes and add tests reproducing the memory trend.
4. Define latency/error-rate SLOs and memory headroom criteria for canary validation.
5. Roll out node-by-node and measure GC, native RSS, and request tail latency.
6. Document lessons in the runbook and add early alerts for rising post-GC live-set/class count/RSS.

## 17. Tomcat `WebappClassLoader` and Post-Redeploy Failures

### 17.1. Why "Restarting Tomcat Clears OOME" Is Not a Fix

Restarting the JVM wipes all heap objects, classloaders, native buffers, threads, and pools bound to the process. If the leak source persists, memory grows back in hours or across subsequent deploys. Restarting is an impact mitigation when needed, not proof the root cause is fixed.

### 17.2. Servlet Lifecycle and Resources That Must Stop

When an application undeploys, self-created components should be cleaned up via proper lifecycle hooks—such as `ServletContextListener.contextDestroyed` for app-owned executors/clients:

~~~java
import jakarta.servlet.ServletContextEvent;
import jakarta.servlet.ServletContextListener;
import jakarta.servlet.annotation.WebListener;
import java.util.concurrent.ExecutorService;
import java.util.concurrent.Executors;
import java.util.concurrent.TimeUnit;

@WebListener
public final class InventoryBackgroundLifecycle
        implements ServletContextListener {

    private ExecutorService executor;

    @Override
    public void contextInitialized(ServletContextEvent event) {
        executor = Executors.newFixedThreadPool(4);
        event.getServletContext().setAttribute(
                "inventoryExecutor", executor);
    }

    @Override
    public void contextDestroyed(ServletContextEvent event) {
        ExecutorService owned = executor;
        if (owned == null) {
            return;
        }
        owned.shutdown();
        try {
            if (!owned.awaitTermination(10, TimeUnit.SECONDS)) {
                owned.shutdownNow();
            }
        } catch (InterruptedException interrupted) {
            owned.shutdownNow();
            Thread.currentThread().interrupt();
        }
    }
}
~~~

This is an **ownership/cleanup mechanism example** compatible with Java 11+/Jakarta Servlet syntax, not a complete production executor config. `FixedThreadPool` uses a default queue that can be unbounded; in production use `ThreadPoolExecutor` with a bounded queue, rejection policy, task deadlines, cancellation, and workload-appropriate shutdown. Never submit unstoppable tasks and assume `shutdownNow` terminates every blocking I/O operation.

### 17.3. `ThreadLocal` on Tomcat Request Threads

Tomcat request threads can be reused across many requests while an app's `ThreadLocal` retains an object graph:

~~~java
private static final ThreadLocal<String> REQUEST_CONTEXT =
        new ThreadLocal<>();

public void handle(String requestId) {
    try {
        REQUEST_CONTEXT.set(requestId);
        // Process request.
    } finally {
        REQUEST_CONTEXT.remove();
    }
}
~~~

The example uses a small `String`, though the same principle applies to large context object graphs. If `ThreadLocal` is not removed in `finally`, objects outlive the request. In classloader lifecycles, long-lived container/pool threads retaining values/classes from an old WAR can block unloading.

Do not store `ServletRequest`/`HttpSession` or large DTOs in global `ThreadLocal`s without explicit scoped cleanup. With async dispatches, requests can hop threads; use framework-appropriate context propagation and cleanup.

### 17.4. JDBC `DriverManager` and Shared Resources

JDBC drivers registered from `WebappClassLoader` can create references inside `DriverManager` or other libraries pinning classes from an old WAR. Tomcat prevents several classloader leak cases, yet applications remain responsible for JDBC drivers/pools based on ownership.

If Tomcat creates and manages a `DataSource`/JNDI pool, **do not close the shared pool in `Servlet.destroy()`**. If the app itself creates a `HikariDataSource`/HTTP client/Executor, the app is responsible for closing it when the Context stops.

### 17.5. Signs of Memory Leaks Across Multiple WAR Redeploys

| Deploy cycle | Loaded/live classes | Metaspace committed | Heap after GC | What to suspect |
|---|---:|---:|---:|---|
| Deploy 1 | 14,000 | 120 MiB | 220 MiB | Baseline |
| Redeploy 2 | 23,000 | 180 MiB | 310 MiB | Old classloader retained? |
| Redeploy 3 | 32,000 | 250 MiB | 400 MiB | Retention suspected |
| Redeploy 4 | 41,000 | 330 MiB | 495 MiB | Inspect GC roots |

All figures are **hypothetical scenarios**, not universal thresholds. Evaluate alongside class unload events, live classloader references, and status after adequate time/GC, because the JVM may retain committed capacity for reuse without any leak.

### 17.6. What Does `JreMemoryLeakPreventionListener` Do?

`JreMemoryLeakPreventionListener` is a Tomcat Server-level lifecycle listener that helps prevent situations where JRE code initializes a singleton while `WebappClassLoader` is the thread context classloader, causing classloader retention or locked JAR files. Treat it as **container defense-in-depth**, not a replacement for cleaning up app threads, static references, and native resources.

Do not modify or remove listeners preconfigured by your Tomcat distribution without understanding their purpose and impact; check documentation for your exact version first.

## 18. Code Patterns That Cause Memory Pressure and Alternatives

### 18.1. Reading an Entire HTTP Body into One Byte Array

Risky pattern:

~~~java
byte[] bytes = request.getInputStream().readAllBytes();
// With large bodies or high concurrency, heap spikes sharply.
~~~

Chunked streaming pattern when appropriate:

~~~java
byte[] buffer = new byte[64 * 1024];
long total = 0;
int read;
while ((read = request.getInputStream().read(buffer)) != -1) {
    total += read;
    if (total > MAX_BODY_BYTES) {
        throw new IllegalArgumentException("Body exceeds limit");
    }
    // Forward chunk to a quota-managed sink; do not accumulate all chunks in a List.
}
~~~

This snippet only illustrates bounded reading; `MAX_BODY_BYTES` is an app-defined limit, and the sink must implement backpressure/authorization and error cleanup. For HTTP uploads, enforce limits at both reverse proxy and Servlet multipart/application layers to reject early.

### 18.2. Unbounded Caches

Risky pattern:

~~~java
private static final java.util.Map<String, byte[]> CACHE =
        new java.util.concurrent.ConcurrentHashMap<>();

public static void remember(String key, byte[] payload) {
    CACHE.put(key, payload); // No TTL, no size quota.
}
~~~

If new keys keep arriving, `CACHE` can grow unboundedly until OOM. The fix is a bounded cache with `maximumSize`/`maximumWeight`/TTL/eviction policy or offloading to appropriate external storage. Track cache entry counts, hit/miss ratios, evictions, and byte budgets; do not rely on max heap as the default cache limit.

### 18.3. Large ORM Results

Risky pattern:

~~~text
SELECT millions of rows
    -> framework materializes List<Entity>
    -> JSON serializer allocates extra object graphs/byte arrays
    -> HTTP response
~~~

Solutions include pagination, transaction-scoped cursors/streaming, page-size limits, and chunked serialization. Do not switch to streaming if the framework/JDBC driver keeps transactions open indefinitely without timeouts/backpressure.

### 18.4. Unbounded Executor Queues

Some executor factories default to huge or unbounded queues, piling up queued tasks that retain request/context objects on the heap. Looking only at active thread counts hides the problem because active threads stay at max while **queued tasks** grow.

Use bounded queues with rejection/backpressure, task timeouts, and cancellation. Durable background jobs belong in persistent, quota-bounded message brokers/queues rather than turning JVM heap into storage for millions of pending jobs.

### 18.5. Session Caches and Compiled JSP Classes

An app holding large `HttpSession` graphs or continuously generating dynamic classes/proxies grows heap and Metaspace via distinct mechanisms. Measure JSP compilation, framework class generation, or hot reloads via class counts/Metaspace, and measure session sizes via heap analysis.

Do not alter session timeout, classloader settings, and `-Xmx` in one rollout if you want to know which change fixed the root cause.

## 19. Staging Labs: Controlled Reproduction and Classification

Lab exercises are strictly for authorized isolated environments. **Never** induce OOME, `OOMKilled`, disk exhaustion, or pid exhaustion in production. Ensure test JVMs have resource caps, synthetic data only, and zero impact on shared workloads.

### 19.1. Lab A — Heap OOME in a Dedicated JVM

Goal: observe heap limits, heap dumps, and post-GC behavior. This Java class is solely for an isolated test JVM with a small heap:

~~~java
import java.util.ArrayList;
import java.util.List;

public final class HeapPressureLab {
    public static void main(String[] args) {
        List<byte[]> retained = new ArrayList<>();
        while (true) {
            retained.add(new byte[1024 * 1024]);
        }
    }
}
~~~

Run **only in a standalone lab process** with `-Xmx64m` and `-XX:+HeapDumpOnOutOfMemoryError`; never inside a Tomcat process or shared environment. On a supporting platform, heap runs out due to the retained `List`. Then use a heap analyzer to spot the retained `ArrayList`/`byte[]`. If synthetic OOM execution is not allowed in your environment, inspect a sanitized sample heap dump instead.

### 19.2. Lab B — JMX `MemoryPool`s

On staging Tomcat, inspect `HeapMemoryUsage`, `Metaspace`, `Compressed Class Space`, `BufferPool` `direct`/`mapped`, thread count, and loaded classes. Record:

~~~text
Timestamp | Heap used/max | Metaspace used | CCS used
          | Direct memory | Live threads   | Pod RSS/limit
~~~

Do not assume every JDK/collector uses identical MBean names or that exporters expose every metric by default. Verify sources before building Grafana panels.

### 19.3. Lab C — Repeated Redeploys and Measuring Metaspace

Run against a **safely redeployable staging WAR**:

1. Record baseline class count/Metaspace after warm-up.
2. Redeploy the WAR, wait for startup stabilization, and re-measure.
3. Repeat several cycles with comparable wait intervals/traffic.
4. Check whether classes from old `WebappClassLoader`s remain referenced.
5. Check Tomcat warning logs for threads/JDBC drivers/`ThreadLocal`s.
6. Fix cleanup code if leak evidence appears; re-test under identical conditions.

Reserved Metaspace failing to drop right after redeploy **does not prove a leak**; look at class unloading, committed/used, and retained roots.

### 19.4. Lab D — NMT Baseline and Diff

If NMT was enabled at startup on the test JVM:

~~~bash
jcmd ACTUAL_PID VM.native_memory baseline
# Run a measured staging workload.
jcmd ACTUAL_PID VM.native_memory summary.diff scale=MB
~~~

Compare Java Heap/Class/Thread/Code/GC categories against OS metrics. If RSS climbs without NMT tracked committed explaining it, expand investigation to native libraries/JNI, mapped memory, allocators, or page accounting.

### 19.5. Lab E — Threads/Pids and Bounded Executors

Never spawn tens of thousands of OS threads to exhaust pids on shared/production hosts. In staging, use a `ThreadPoolExecutor` with bounded size/queue and measure queue depth, active threads, and rejected tasks. Verify app-created threads stop after undeploy. Observe `-Xss`, `pids.current`/max, and process `NLWP`.

### 19.6. Lab Pass Criteria

- Accurately identify **which region** is under pressure.
- Know which log/metric proves the condition.
- Explain why another metric might remain low.
- Know which action grows the resource and when it is released.
- Provide bounding/cancellation/cleanup fixes rather than just raising memory flags.
- Have a teardown plan to stop tests, delete dumps per policy, and restore staging.

## 20. Case Studies: Same "Out of Memory," Different Root Causes

These case studies are **hypothetical scenarios** for practicing reasoning and evidence selection, not real incident records.

### 20.1. Case A — Tomcat `OOMKilled` After Raising `-Xmx`

Topology: 3 Tomcat pods, each with a 2 GiB memory limit. After raising `-Xmx` from 1 GiB to 1.8 GiB, pods frequently get `OOMKilled` during upload spikes.

| Signal | Observation |
|---|---|
| Java heap used | ~1.1 GiB before pod died |
| Metaspace | 150 MiB |
| Direct buffers | Rising during high upload concurrency |
| Cgroup memory | Hit 2 GiB limit |
| Java OOME message | None |
| Kubernetes reason | `OOMKilled` |

**Do not conclude:** Java heap leak, because `heap used` never hit `-Xmx` and the kernel killed the process before the JVM threw OOME.

**Investigation direction:** container memory accounting, direct buffers, in-flight uploads, thread stacks, committed heap, native memory, and JDK/GC ergonomics. Lower `-Xmx` to restore native headroom or raise the container limit after capacity review; also bound upload concurrency/streaming and measure peak usage.

**PASS evidence:** pod peak memory keeps stable headroom; valid uploads succeed; zero `OOMKilled` events under equivalent load; p95/p99 latency and GC pauses do not degrade.

### 20.2. Case B — Metaspace Grows Across WAR Redeploys

Symptoms: every ~10 deploys, committed Metaspace rises and loaded class count climbs steadily even at low traffic. Tomcat logs warn about unstopped webapp threads.

**Hypothesis:** a scheduled executor retains a TCCL or callback from an old `WebappClassLoader`, blocking class metadata unloading.

**Verification:** inspect classloader stats and heap dump to find root paths `live thread → old classloader`; re-check after adding `executor.shutdown`/`awaitTermination` and reference cleanup in Context lifecycle hooks.

**Fix:** manage executor/app-owned clients via lifecycle hooks with bounded queues and task cancellation. Raising `MaxMetaspaceSize` only buys time before recurrence without fixing the root cause.

### 20.3. Case C — Heap OOME During CSV Report Export

Symptoms: `GET /reports/export` occasionally returns 500; logs show `Java heap space`; heap dump shows huge `byte[]` and `StringBuilder` held by the report service.

**Hypothesis:** the app builds entire reports in memory before sending responses. At 200 concurrent requests, peak heap scales as `count × report size`.

**Fix:** limit report scope, export via cursor/chunks, stream directly to the response or object storage with backpressure, quotas, and timeouts. Size `-Xmx` from the valid post-limit peak live-set.

**Test:** load small/medium/large row counts and compare heap peaks, p99, error rate, and output correctness.

### 20.4. Case D — Direct Memory Error While Heap Charts Stay Green

Symptoms: image/streaming upload API throws `Cannot reserve ... direct buffer memory`; heap used is low, yet direct `BufferPool` approaches its cap.

**Hypothesis:** a network library uses pooled direct `ByteBuf`s and an error path skips release, or concurrent streams exceed the budget.

**Fix:** use the library's leak detector, audit ownership and `try/finally`, bound concurrent streams, and verify direct-memory sizing. If NMT does not account for all RSS, check other native allocations.

**Do not:** raise `-Xmx` as the primary fix; it steals native headroom and risks `OOMKilled`.

### 20.5. Case E — Unable to Create Threads Despite Free Heap

Symptoms: OOME `unable to create native thread`; JVM live platform thread count climbs steadily toward cgroup `pids.max`; logs show threads from a custom per-request executor.

**Hypothesis:** the app allocates a new thread pool per request without shutting it down, causing a thread leak. `-Xmx` is not directly involved.

**Fix:** share a lifecycle-managed executor with bounded queues and cancellation; verify OS/pids limits after eliminating the leak. Review async design if blocking I/O holds threads excessively long.

### 20.6. Case F — Memory Jump After Framework Upgrade

Symptoms: Metaspace/class count jumps sharply at startup right after a new release with no repeated redeploys. Heap is stable and classloader count is low.

**Possible hypotheses:** the newer framework legitimately generates more proxies/generated classes, or a bug generates classes unboundedly.

**Verification steps:** compare class histograms, generated class counts, startup behavior, and class metadata before/after the release. If legitimate live-set grew, raise the resource budget; if generated classes climb per request without stabilizing, fix code/configuration.

**Lesson:** Not every Metaspace increase is a `WebappClassLoader` leak; distinguish many classes in one loader from many uncollected old loaders.

### 20.7. Case G — An Off-Heap "Out of swap space?" Error

Symptoms: the JVM reports a native allocation failure under high load; NMT shows committed allocations in Thread, Code, and GC, while a native image library is absent from detailed tracking; RSS climbs rapidly.

**Action plan:** inspect `hs_err`/native call stacks, approved third-party native profilers, memory mappings, cgroup stats, allocator settings, and image batch sizes. Cap concurrent native operations and evaluate library updates.

**Do not claim:** merely shrinking the heap or raising `MaxDirectMemorySize` will solve it; this may be JNI `malloc` outside direct-buffer tracking.

## 21. Decision Matrix: Which Parameter to Adjust With Evidence?

| Verified finding | Options to consider | Conditions and risks |
|---|---|---|
| Valid heap live-set exceeds `-Xmx` | Raise `-Xmx` or optimize footprint | Sufficient container/native headroom, GC latency, and peak capacity |
| Heap retained by unbounded cache | Add eviction/bounded cache | Raising `-Xmx` only delays failure |
| Heap spike from JSON/reports | Chunk/stream/bound requests | Lower peaks without breaking API contracts |
| Metaspace from classloader leak | Stop threads, clean references, unload | Raising `MaxMetaspaceSize` does not fix ownership |
| Legitimate class metadata exceeds cap | Raise `MaxMetaspaceSize` with validation | Native memory and deploy pattern still fit |
| Compressed class space hits cap | Analyze CCS/class generation, consider `CompressedClassSpaceSize` | Do not confuse with total heap |
| Direct buffer hits its own limiter | Reduce retention/concurrency, consider `MaxDirectMemorySize` | Must preserve native headroom |
| Platform threads hit `pids.max` | Fix executor leaks; size `pids`/`TasksMax` if valid | Do not blindly shrink `-Xss` or raise limits |
| Native RSS climbs outside NMT | Investigate JNI/allocator/mappings, throttle native tasks | NMT does not track every allocation |
| Pod `OOMKilled` on total memory | Adjust heap/native budget or cgroup limits | Must measure full process/container footprint |
| Huge array allocation | Validate lengths, chunk/stream | Raising `-Xmx` does not bypass VM array limits |

**There is no "OOM-proof" JVM flag.** Changing one region's cap can shift pressure onto another region. Always test changes against real workloads, JDKs, GCs, and container topologies.

### 21.1. Should You Use `-XX:+ExitOnOutOfMemoryError`?

Some HotSpot JVMs support **`-XX:+ExitOnOutOfMemoryError`** or **`-XX:+CrashOnOutOfMemoryError`**. They configure exit/crash behavior when the JVM throws `OutOfMemoryError`, letting service managers/orchestrators replace the instance per policy. This is a worthwhile operational choice for services whose state cannot be trusted after OOME.

However:

- `ExitOnOutOfMemoryError` does not make the bug disappear; you still must fix the root cause.
- It can abort other in-flight requests and hurt availability if the deployment lacks redundancy.
- `CrashOnOutOfMemoryError` can write extra crash artifacts/cores, creating disk and sensitive-data risks.
- OS `OOMKilled` kills the process regardless of whether the JVM has time to act on the flag.
- Some native/fatal failures follow paths separate from Java OOME.

Include these flags in your incident-response policy and test restart/readiness/session behavior rather than turning them on casually as a "stability booster."

### 21.2. `HeapDumpOnOutOfMemoryError` and `ExitOnOutOfMemoryError`

You can combine dumping heap on OOME with exiting per policy, yet test **ordering, dump write time, disk capacity, and how long the process waits for the dump** on your specific JDK. There is no guarantee a dump completes before every kind of termination or OOM kill.

When a cluster pod restarts rapidly, volumes holding dumps may vanish with the pod/container lifecycle. Use protected persistent volumes or approved incident collection pipelines, never storing secret-bearing dumps in public logs.

## 22. Misconceptions to Avoid

**"`OutOfMemoryError` always means out of Java heap."** No. It can be Metaspace, Compressed Class Space, direct/native memory, native threads, array limits, and more.

**"No Java OOME means memory wasn't exhausted."** The OS/cgroup can `OOMKill` the JVM before any log or heap dump is written.

**"Exit code 137 definitely means `OOMKilled`."** Insufficient; check Kubernetes termination reason, events, and OS signals.

**"Low Java heap used means the JVM creates no RAM pressure."** Native threads/direct buffers/Metaspace/GC/JIT/agents still consume memory.

**"Raising `-Xmx` is always safe if the server has RAM."** Check container memory limits and native headroom; raising heap can trigger `OOMKilled` sooner.

**"Metaspace reserved 1 GiB means it uses 1 GiB RSS."** Reserved virtual address space is not committed or resident memory.

**"Rising Metaspace after redeploy always means a leak."** Inspect class unloading, live classloaders, committed/used, and GC roots—not just reserved space.

**"Raising `MaxMetaspaceSize` always fixes `Compressed class space`."** CCS has its own cap/scope; inspect the exact detail message and limits.

**"NMT measures every native allocation."** NMT tracks HotSpot/JVM subsystems; third-party JNI/native and some JDK library memory may be excluded.

**"Heap dumps show exact bytes of every direct buffer."** Heap dumps primarily capture Java objects/references; native bytes require other tools.

**"`GC overhead limit exceeded` is a new RAM region."** It is a GC/heap pressure symptom, not a standalone memory segment.

**"`GC.class_histogram` shows which object is leaking."** Histograms show per-class counts/bytes; you still need retained roots/dominator trees and lifecycle review.

**"Running a production heap dump has zero impact."** Heap dumps can trigger long pauses, consume disk, and expose secrets/PII.

**"`System.gc()` always frees direct buffers immediately."** Cleanup timing depends on runtime, references, and ownership; it is not a capacity-control mechanism.

**"500 threads in the JVM means a thread leak."** It may be legitimate load or idle pool threads; check trends, owners, stacks, and pids/stack budgets.

**"Virtual threads each take one `-Xss` platform stack."** No; virtual threads work differently, though heap/concurrency/carrier resources still matter.

**"Increasing the DB pool or Tomcat `maxThreads` only makes things faster."** More requests/threads inflate peak heap, queues, and native stacks while DB throughput may stay flat.

**"Restarting fixed the error so the root cause is solved."** Restarts wipe transient state; leaks/batches/retention will recur if code/config stay unchanged.

**"If Tomcat keeps running after OOME, the service is definitely safe."** One request thread may survive while state or pools are corrupted; use health checks and recovery policies.

**"To test, just force OOME in production."** Never. Synthetic OOMEs and heap stress tests belong strictly in isolated environments with quotas and authorization.

## 23. Memory and JVM Operations Checklist

### 23.1. Before an Incident

- [ ] Know Tomcat/JDK/GC versions, `-Xmx`, and actual cgroup/container memory limit.
- [ ] Maintain a memory budget for heap, Metaspace, direct/native, thread stacks, and margin.
- [ ] Monitor Heap/Metaspace/`BufferPool`/thread metrics, process RSS, and `OOMKilled` events.
- [ ] Have rotated GC logs with retention and secure file permissions.
- [ ] Have a plan to collect heap dumps/JFR/NMT during investigations.
- [ ] Know where JVM flags come from: `CATALINA_OPTS`, service wrappers, containers.
- [ ] Have SLOs/readiness checks, load tests, and canaries for memory/concurrency changes.
- [ ] Define bounded queues, cache limits, request size limits, and session size policies.
- [ ] Run leak tests on WAR redeployments and app-owned resource cleanup.

### 23.2. When an Error Occurs

- [ ] Capture verbatim detail messages/stack traces or OS `OOMKilled` reason with timestamps.
- [ ] Record node/Context/Host, artifact digest, deploy history, and traffic peaks.
- [ ] Distinguish Java heap errors, native thread/direct/Metaspace errors, fatal JVM crashes, and `OOMKilled`.
- [ ] Check after-GC heap, class counts, `BufferPool`, live threads, RSS, and container memory.
- [ ] Pick heap dump, NMT, JFR, thread dump, or native diagnostics according to the target.
- [ ] Avoid running heavy diagnostics if outage risk outweighs diagnostic value.
- [ ] Never leak heap dumps, JVM properties, JFR files, or `hs_err` logs containing sensitive data.
- [ ] Reduce impact via LB/draining/rate limiting/controlled rollback rather than blind cluster-wide restarts.

### 23.3. When Fixing and Rolling Out

- [ ] Form a hypothesis grounded in dumps/trends/traces, separating leaks from legitimate live sets.
- [ ] Fix the retention or allocation source rather than only raising limits.
- [ ] Recalculate native budgets whenever altering `-Xmx`/`MaxMetaspaceSize`/`MaxDirectMemorySize`/`-Xss`.
- [ ] Test concurrent requests, upload/report sizes, session counts, and redeployments.
- [ ] Verify GC pauses, p95/p99, RSS/container peaks, and dependency saturation.
- [ ] Canary-release, compare with control nodes, and keep rollback ready.
- [ ] Verify OOME diagnostic/dump flags still work without causing disk leaks.
- [ ] Update runbooks and alerts grounded in post-GC used/classloader/native trends.

### 23.4. Closing an Incident

- [ ] Document the causal timeline, trigger, and region-level memory evidence.
- [ ] Save the postmortem and assign owners for code fixes/monitoring gaps.
- [ ] Purge/store dumps per retention, audit, and PII policies.
- [ ] Revert high-overhead diagnostic flags if not needed long-term.
- [ ] Confirm memory headroom and SLOs under pre-incident equivalent load.
- [ ] Add automated tests in CI/staging to catch leak/classloader regressions.

## 24. Official References

- [Oracle JDK 21 — Troubleshooting Guide](https://docs.oracle.com/en/java/javase/21/troubleshoot/): `OutOfMemoryError` classification, memory leaks, JVM diagnostics, and fatal JVM errors.
- [Oracle JDK 21 — Troubleshoot Memory Leaks](https://docs.oracle.com/en/java/javase/21/troubleshoot/troubleshooting-memory-leaks.html): Java heap, Metaspace, Compressed Class Space, and native memory investigation.
- [Oracle JDK 21 — Native Memory Tracking](https://docs.oracle.com/en/java/javase/21/vm/native-memory-tracking.html): NMT mechanics, tracking scope limits, baseline/diff, and overhead.
- [Oracle JDK 21 — jcmd](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html): `GC.heap_dump`, `class_histogram`, `Thread.print`, `VM.native_memory`, JFR commands.
- [Oracle JDK 21 — java command options](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html): `Xmx`, `Xss`, JVM flags, `MaxRAMPercentage`, and garbage collector options.
- [Oracle JDK 21 — Java Management API](https://docs.oracle.com/en/java/javase/21/docs/api/java.management/java/lang/management/package-summary.html): `MemoryMXBean`, `MemoryPoolMXBean`, `ThreadMXBean`, `BufferPoolMXBean`.
- [Oracle JDK 21 — Java Flight Recorder](https://docs.oracle.com/en/java/javase/21/jfapi/): JVM events/diagnostics via the JFR API.
- [OpenJDK — JDK Flight Recorder](https://openjdk.org/jeps/328): JFR as an integrated profiler/telemetry engine.
- [Apache Tomcat 10.1 — Memory Leak Protection](https://tomcat.apache.org/tomcat-10.1-doc/config/listeners.html): `JreMemoryLeakPreventionListener` and lifecycle mitigation.
- [Apache Tomcat 10.1 — Class Loader How-To](https://tomcat.apache.org/tomcat-10.1-doc/class-loader-howto.html): Common/Webapp classloaders, isolation principles, and redeploy.
- [Apache Tomcat 10.1 — Memory Leak How-To](https://tomcat.apache.org/tomcat-10.1-doc/manager-howto.html#Finding_memory_leaks): Manager support for finding classloader leaks (access only when authorized).
- [Apache Tomcat 10.1 — HTTP Connector](https://tomcat.apache.org/tomcat-10.1-doc/config/http.html): `maxThreads`, `maxConnections`, and buffer/connection considerations.
- [Apache Tomcat 10.1 — Executor](https://tomcat.apache.org/tomcat-10.1-doc/config/executor.html): thread pools, queueing, and Executor configuration.
- [Jakarta Servlet 6.0 Specification](https://jakarta.ee/specifications/servlet/6.0/): lifecycle and request processing in a Servlet container.
- [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): memory limits, cgroups, and resource behavior.
- [Linux Kernel — Memory Control Group v2](https://docs.kernel.org/admin-guide/cgroup-v2.html): `memory.current`, `memory.max`, `memory.events`, and cgroup limits.

Flag syntax, diagnostic commands, defaults, GC behavior, class unloading, native memory accounting, and OOME detail messages vary by Java vendor, JDK version, OS, and Tomcat runtime. Examples favor HotSpot/JDK 21 and Tomcat 10.1; when running Tomcat 9/11, another JDK, or another container runtime, check documentation for the **exact version in operation**. Never run synthetic OOME test code on a production JVM.

**Conclusion:** An `OutOfMemoryError` must be diagnosed by **which region or limit actually failed**, not a vague sense that "Tomcat ran out of RAM." Heap space and GC overhead concern live objects/GC; Metaspace/Compressed Class Space concern class metadata/classloaders; direct buffers, native threads, and JNI draw from off-heap sources; container `OOMKilled` may generate no Java exception at all. Choose heap dumps, GC logs, classloader stats, `BufferPoolMXBean`, NMT, thread dumps, and cgroup evidence per case, then remediate with **workload limits, lifecycle cleanup, capacity planning, and verified rollouts**. Adding memory helps only when legitimate demand is confirmed and enough headroom remains for every other region.
