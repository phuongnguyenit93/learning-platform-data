# Direct Memory Limits and Native Memory Outside Those Limits

The Java heap is not all the memory a Java process uses. Beyond the heap, the JVM and libraries can allocate native memory for direct buffers, metaspace, code cache, thread stacks, internal garbage collector structures, JNI, native libraries, and memory-mapped files.

A setting such as `-XX:MaxDirectMemorySize` only limits one specific allocation group: the memory of NIO direct buffers managed through the JDK's direct-buffer mechanism. It is not a limit on total off-heap memory and not a limit on process RSS. An application can use little Java heap yet still exceed its container memory limit due to direct buffers, thread stacks, metaspace, native allocations, or mapped files.

To diagnose accurately, distinguish at least four quantities:

- **Java heap:** Java object memory managed by GC and governed by `-Xmx`.
- **Direct-buffer memory:** native memory allocated for direct `ByteBuffer`s and governed by HotSpot's direct-memory limit.
- **Other native regions:** metaspace, code cache, thread stacks, GC/JIT structures, JNI, and native libraries; each group has its own management mechanism.
- **Process/container memory:** resident memory and operating system or cgroup accounting; this is where deployment limits are typically enforced.

This lesson focuses on explaining the exact scope of the direct-memory cap, native regions outside that cap, how to measure each group, and an investigation workflow when the heap stays low yet the process still uses a lot of memory.

## 1. Where Does a Java Process Use Memory?

A Java process has multiple memory regions with different lifecycles and management mechanisms. Do not equate all off-heap regions with direct memory.

| Region | What does it hold? | Common management mechanism or limit |
|---|---|---|
| Java heap | Objects, arrays, and Java data managed by GC | `-Xms`, `-Xmx`, and collector |
| Direct buffers | Native storage of NIO direct `ByteBuffer`s | `-XX:MaxDirectMemorySize` in HotSpot |
| Metaspace | Class metadata and class-loader related metadata | `-XX:MaxMetaspaceSize` if set |
| Compressed class space | Part of class metadata when compressed class pointers are used | Separate setting such as `CompressedClassSpaceSize` |
| Code cache | JIT-compiled machine code | `-XX:ReservedCodeCacheSize` |
| Platform thread stacks | Native stack for each platform/OS thread | `-Xss` and operating system limits |
| GC/JIT native structures | Marking metadata, remembered sets, compiler data, worker structures | JVM internal; not governed by `MaxDirectMemorySize` |
| JNI/native libraries | Allocations via `malloc`, `mmap`, or custom allocators | Library contract, allocator, and OS/container limits |
| Mapped files | File pages mapped into the process address space | Mapping size, address space, file, and OS |
| Foreign-memory segments | Native regions managed via Foreign Function & Memory API | `Arena`/lifecycle and native/OS limits, not direct-buffer cap |

The Java heap is usually reserved/committed from the process's virtual address space, so it also appears in some OS memory metrics. Still, the heap remains the GC-managed region subject to `-Xmx`. The term "off-heap" generally refers to regions outside the Java heap, not a claim that all such regions share a single common limit.

### 1.1. Diagram of Memory Groups

~~~mermaid
flowchart TD
    A["Java process"] --> B["Java heap"]
    A --> C["Native / off-heap"]
    A --> D["Memory-mapped regions"]
    B --> E["Objects and arrays"]
    E --> F["GC managed; -Xmx"]
    C --> G["Direct ByteBuffers"]
    C --> H["Metaspace / class space"]
    C --> I["Code cache"]
    C --> J["Platform thread stacks"]
    C --> K["GC, JIT, JNI, native libraries"]
    G --> L["Direct-buffer cap"]
    H --> M["Metaspace / class-space limits"]
    I --> N["Code-cache limit"]
    J --> O["-Xss and thread count"]
    K --> P["JVM, libraries, and OS"]
    D --> Q["Mapped files / address space"]
~~~

The diagram shows each group has its own mechanism. `MaxDirectMemorySize` sits solely on the direct `ByteBuffer` branch.

## 2. What Is Direct Memory?

Direct memory in the NIO context usually refers to native storage used by direct `ByteBuffer` instances. Unlike a heap `ByteBuffer`, a direct buffer's data resides outside the Java heap, while the `ByteBuffer` object and its management metadata remain a Java object on the heap.

Example:

~~~java
import java.nio.ByteBuffer;

ByteBuffer heapBuffer = ByteBuffer.allocate(1024 * 1024);
ByteBuffer directBuffer = ByteBuffer.allocateDirect(1024 * 1024);
~~~

- `allocate` creates a buffer with storage inside the Java heap.
- `allocateDirect` requests native storage to interact efficiently with certain I/O operations and native code.
- Both return a `ByteBuffer` object referenced by the application on the heap.
- Direct buffers have higher allocation and reclamation costs than heap buffers in many cases, so do not default to direct for all small data.

Direct buffers are useful when data passes to or from a native I/O layer and intermediate copies should be avoided. However, actual gains depend on the API, OS, driver, buffer size, and access pattern.

### 2.1. Direct Buffers Still Have an Object on the Heap

A direct `ByteBuffer` does not mean no Java object exists on the heap. The buffer object still holds `position`, `limit`, `capacity`, attachment, cleaner, or related metadata. Native storage is a separate data region.

Consequently, a heap dump can reveal many `DirectByteBuffer` objects without showing all the native bytes they manage as an ordinary heap byte array would. Combine heap analysis with `BufferPoolMXBean` and OS/native memory metrics.

### 2.2. Slice and Duplicate Can Share the Same Storage

Operations such as `slice`, `duplicate`, or read-only views typically create new buffer objects that share the original storage region. Do not sum the capacity of every view as though each view always owned an independent native region.

Conversely, a live view can maintain an attachment to the original buffer and extend the native storage's lifetime. When investigating direct memory, inspect the object graph and buffer pool metrics instead of only counting `ByteBuffer` objects in a heap dump.

## 3. What Does -XX:MaxDirectMemorySize Limit?

On HotSpot, `-XX:MaxDirectMemorySize` sets a limit on the amount of memory the NIO direct buffer allocation mechanism is allowed to reserve. This is an aggregate limit for the direct-buffer pool in the JVM, not a per-buffer limit.

Example:

~~~shell
java -XX:MaxDirectMemorySize=2g -jar service.jar
~~~

In this example, the application can reserve up to roughly 2 GiB of direct-buffer capacity per JDK accounting. It does not mean the entire process can only use 2 GiB of native memory, nor does it guarantee the OS will provide 2 GiB of physical memory.

### 3.1. Direct-Memory Cap Is Not a Total Off-Heap Cap

The following allocations are not automatically bounded by `MaxDirectMemorySize`:

- Metaspace and compressed class space.
- Code cache.
- Platform thread native stacks.
- Many internal GC and JIT structures.
- JNI allocations via `malloc`/`new` or custom allocators.
- Native allocations of third-party libraries.
- Memory-mapped files.
- Native segments allocated via the Foreign Function & Memory API.
- Other native regions managed by the runtime or OS.

A library can call `Unsafe` or JNI to allocate native memory without going through NIO direct-buffer accounting. In that case, raising or lowering `MaxDirectMemorySize` does not directly cap that memory.

### 3.2. Limit Is Per JVM, Not Per Request

The direct-buffer cap applies to pool allocations within one JVM. If an application has multiple components or libraries creating direct buffers, they share the same budget. One component can consume most of the cap and cause another component to fail even if the second component allocates little itself.

Nor is the cap a per-tenant or per-executor quota. If per-workload limits are required, the application must implement accounting, semaphores, or pools at the appropriate layer.

### 3.3. Default Value Must Be Checked per Runtime

If not specified explicitly, HotSpot typically sets the direct-memory maximum based on the maximum heap limit. The exact value and flag presentation depend on the JDK/vendor. Do not deduce the direct memory budget from a single line of `PrintFlagsFinal` without checking `BufferPoolMXBean` and runtime behavior.

Inspect flags:

~~~shell
java -XX:+PrintFlagsFinal -version
~~~

For a running process:

~~~shell
jcmd <pid> VM.flags -all
jcmd <pid> VM.version
~~~

If an application needs an explicit direct-memory budget, configure it explicitly, document it in deployment configuration, and verify startup flags on the target process.

## 4. Direct-Buffer Accounting and OutOfMemoryError

When allocating a direct buffer via `ByteBuffer.allocateDirect`, the JDK performs accounting before or during native storage allocation. If reserved direct-buffer capacity exceeds the limit, allocation can fail with an error such as:

~~~text
java.lang.OutOfMemoryError: Cannot reserve ... bytes of direct buffer memory
~~~

The message usually includes the requested size, total capacity used, and maximum limit. Exact wording varies by JDK.

### 4.1. Direct-Memory OOME Does Not Mean the Heap Is Full

A situation can arise where:

- Heap used is well below `-Xmx`.
- GC has few heap objects to reclaim.
- The direct-buffer pool has hit `MaxDirectMemorySize`.
- A new `allocateDirect` call fails.

In this case, increasing `-Xmx` is not a direct fix. Inspect the direct-buffer pool, buffer lifecycles, live buffer count, and the direct memory limit.

The JDK may attempt to process pending cleanups or trigger GC before concluding it cannot allocate. However, cleanup depends on buffers becoming unreachable and the `Cleaner`/`Reference` processing mechanism; there is no guarantee a buffer will be reclaimed immediately when the application needs it.

### 4.2. Cap Exhaustion and OS Memory Exhaustion Are Two Different Errors

Two situations can occur:

1. **Direct cap exhausted:** the JDK rejects an allocation because direct-buffer pool accounting reached maximum, even though the OS still has memory.
2. **Native/OS allocation failure:** the direct cap has not been reached, yet `malloc`/`mmap` or the OS cannot provide the needed memory/address space.

The second situation can produce a different `OutOfMemoryError`, a native allocation failure, or cause the process to be terminated by the OS/container OOM killer. Do not lump every memory failure under "direct memory full."

### 4.3. When Are Buffers Released?

A direct buffer releases native storage when its managed lifecycle ends. For direct buffers created via standard APIs, cleanup usually relies on `Cleaner` and reachability of the object/attachment.

Applications should not invoke internal APIs such as cleaners or `Unsafe` to force deallocation. They are not stable Java SE contracts and can change across JDKs.

Safe practices:

- Keep buffers scoped to where they are needed.
- Avoid caching direct buffers without bounds.
- Do not retain `slice`/`duplicate` longer than the underlying storage is needed.
- Close buffer-owning resources if a library provides lifecycle APIs.
- Use bounded pools with explicit buffer-return workflows when workloads require reuse.
- Do not rely on `System.gc()` as a deterministic release mechanism.

## 5. Direct Buffers and Mapped Buffers Are Two Separate Pools

NIO has both direct buffers and memory-mapped buffers. Both can consume native memory/address space, yet they are managed and observed via different pools.

### 5.1. Direct ByteBuffer

Example:

~~~java
ByteBuffer buffer = ByteBuffer.allocateDirect(8 * 1024 * 1024);
~~~

This is a direct-buffer allocation. Capacity of buffers in the `direct` pool is accounted under the JDK's direct-memory mechanism and governed by `MaxDirectMemorySize` on HotSpot.

### 5.2. MappedByteBuffer

Example:

~~~java
try (var channel = java.nio.channels.FileChannel.open(
        java.nio.file.Path.of("data.bin"),
        java.nio.file.StandardOpenOption.READ)) {
    var mapped = channel.map(
        java.nio.channels.FileChannel.MapMode.READ_ONLY,
        0,
        channel.size());
    // Read data from the mapped region.
}
~~~

`MappedByteBuffer` maps file contents into the process address space. It can occupy a large virtual address space, and accessed pages can become resident in RAM or be managed through the file-backed page cache.

Mapped buffers are tracked separately in `BufferPoolMXBean` under pool names `mapped` or `mapped - 'non-volatile memory'` depending on the runtime. They should not be added to or conflated with the `direct` pool. `MaxDirectMemorySize` is not the limit on total memory-mapped file size.

Mapped files have different constraints:

- File size and mapping range.
- Process virtual address space and 32/64-bit architecture.
- OS limits on mapping counts and file resources.
- Number of actually accessed pages and memory pressure.
- Mapping/unmapping lifecycle and file handles.

### 5.3. File Mapping Does Not Mean the Entire File Is in RAM

A large mapping does not necessarily make the whole file immediately resident in physical memory. The OS typically faults in pages on access and can evict them when needed. Therefore, mapped capacity and process RSS are two different numbers.

Mapped buffers can still create address space pressure, page faults, and container memory accounting impact. Observe the `mapped` pool, process RSS, page faults, and cgroup memory rather than relying solely on `MaxDirectMemorySize`.

## 6. Native Regions Outside the Direct-Memory Cap

### 6.1. Metaspace and Class Metadata

Metaspace stores class metadata in native memory. When an application loads many classes or keeps class loaders alive long-term, metaspace can grow. Class unloading can reclaim metadata when class loaders and classes become unreachable under runtime conditions.

Related flags:

~~~shell
-XX:MetaspaceSize=256m
-XX:MaxMetaspaceSize=1g
~~~

`MetaspaceSize` is an initial threshold tied to triggering metadata resizing/GC; it is not a hard maximum. `MaxMetaspaceSize` is the upper cap if configured.

Metaspace is not bounded by `MaxDirectMemorySize`. If you encounter a Metaspace error, investigate class loading, class loader leaks, proxy generation, and class counts rather than raising the direct-memory cap.

### 6.2. Code Cache

The JIT compiler generates machine code and stores it in the code cache. This space is native memory controlled by separate code-cache flags such as `ReservedCodeCacheSize`.

~~~shell
-XX:ReservedCodeCacheSize=256m
~~~

A full code cache can cause the JVM to restrict further compilation or affect JIT behavior. It is not direct-buffer exhaustion. Use the appropriate command such as:

~~~shell
jcmd <pid> Compiler.codecache
~~~

### 6.3. Platform Thread Stacks

Each platform thread typically needs a native stack. Total stack memory depends on thread count and stack size.

If there are $N$ platform threads and the configured maximum stack size is near $S$, the virtual address space reserved for stacks can be on the order of $N \times S$, though actual committed/resident memory does not necessarily equal that figure.

Common flag:

~~~shell
-Xss1m
~~~

Reducing `Xss` can lower per-thread stack reservations but increases the risk of `StackOverflowError` if the stack is too small. Measure thread count, call depth, and native frames before tuning.

Virtual threads use stack chunks managed by the JVM and stored in the heap when unmounted; carrier platform threads still have native stacks. Thus, switching to virtual threads can significantly alter the native stack profile, without eliminating all native memory.

### 6.4. GC and JIT Native Structures

The garbage collector requires metadata, mark bitmaps, remembered-set data, region tables, worker state, and other structures. The JIT compiler also requires compiler thread stacks, intermediate representations, and temporary compilation memory.

These regions do not fall under `MaxDirectMemorySize`. They depend on the collector, heap layout, worker count, workload, and JVM version.

### 6.5. JNI and Native Libraries

JNI code or native libraries can allocate with `malloc`, `calloc`, `new`, `mmap`, or custom allocators. They can retain memory longer than Java object lifetimes if lifecycles are mismanaged.

`MaxDirectMemorySize` is not a quota for arbitrary native calls. A library can consume massive native memory even when the direct-buffer pool is nearly empty.

If a library exposes `create`/`destroy` or `allocate`/`free` APIs, ensure lifecycle pairs are balanced. A heap dump may not reveal native allocations untethered to Java objects.

### 6.6. Foreign Function & Memory API

Since JDK 22, the Foreign Function & Memory API has been finalized to manage native memory and native interoperability more safely than many older internal APIs.

Conceptual example:

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;

try (Arena arena = Arena.ofConfined()) {
    MemorySegment segment = arena.allocate(1024);
    // Use segment within the arena scope.
}
~~~

`Arena` defines the lifetime of native regions. When the arena is closed, segments belonging to it are freed per the API contract, provided no valid accesses remain in progress.

Native segments allocated via FFM are not part of the NIO direct-buffer pool and are not subject to `MaxDirectMemorySize` merely because they reside off-heap. They still consume process native memory and are subject to OS/container limits.

## 7. Table Distinguishing Limits

| Flag/mechanism | Primary scope | Does not limit |
|---|---|---|
| `-Xmx` | Maximum Java heap | Direct buffers, metaspace, stacks, JNI, mapped files |
| `-XX:MaxDirectMemorySize` | Direct-buffer allocation pool | All other native allocations and mapped-file capacity |
| `-XX:MaxMetaspaceSize` | Metaspace | Direct buffers, code cache, stacks |
| `-XX:CompressedClassSpaceSize` | Compressed class space when used | Other native regions |
| `-XX:ReservedCodeCacheSize` | Code cache | Direct buffers and JNI allocations |
| `-Xss` | Stack size per platform thread | Total other native memory |
| FFM `Arena` lifetime | Native regions owned by the arena | Native memory allocated outside the arena |
| Container memory limit | Container memory accounting | Does not ensure balanced JVM distribution across regions |

There is no single JVM flag equivalent to "max off-heap memory." To bound total process/container memory, configure container/OS limits and preserve headroom for all JVM regions plus native libraries.

## 8. BufferPoolMXBean: Measuring Direct and Mapped Buffers

The JDK provides `BufferPoolMXBean` to observe buffer pools. They can be retrieved via `ManagementFactory`:

~~~java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

for (BufferPoolMXBean pool :
        ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
    System.out.printf(
        "%s count=%d capacity=%d memoryUsed=%d%n",
        pool.getName(),
        pool.getCount(),
        pool.getTotalCapacity(),
        pool.getMemoryUsed());
}
~~~

Fields:

- `getName`: pool name, typically `direct`, `mapped`, and potentially `mapped - 'non-volatile memory'`.
- `getCount`: number of buffers recorded by the pool.
- `getTotalCapacity`: total capacity of buffers in the pool.
- `getMemoryUsed`: estimated memory used by the pool; may differ from total capacity.

Units are bytes. Metrics can change as buffers are created, views are managed, or storage is cleaned up.

### 8.1. JMX ObjectName

Pools are typically exposed via MBeans such as:

~~~text
java.nio:type=BufferPool,name=direct
java.nio:type=BufferPool,name=mapped
~~~

Exact names depend on pools present in the runtime. They can be read via JConsole, VisualVM, JMX exporters, or Java code.

### 8.2. Capacity and memoryUsed Are Not Identical

`TotalCapacity` describes the capacity usable by the application across buffers in the pool. `MemoryUsed` is the memory metric reported by the pool. The two numbers can differ due to alignment, page rounding, implementation, and overhead.

Do not use `totalCapacity` as an exact RSS measurement. Nor should you add the `direct` pool and `mapped` pool together and treat the sum as total process native memory.

## 9. Native Memory Tracking (NMT)

Native Memory Tracking is a HotSpot feature that tracks several native memory categories managed by the JVM. NMT can classify reserved and committed memory into categories such as `Java Heap`, `Class`, `Thread`, `Code`, `GC`, `Compiler`, `Internal`, `Symbol`, `Native Memory Tracking`, and others depending on the JDK.

NMT must be enabled at JVM startup:

~~~shell
-XX:NativeMemoryTracking=summary
~~~

Or at a more detailed level:

~~~shell
-XX:NativeMemoryTracking=detail
~~~

The `detail` level records call-site information and incurs higher overhead than `summary`. NMT cannot be fully enabled retroactively for an already running process that started without NMT.

### 9.1. Viewing Summary

~~~shell
jcmd <pid> VM.native_memory summary scale=MB
~~~

You can view details:

~~~shell
jcmd <pid> VM.native_memory detail scale=MB
~~~

NMT generally distinguishes:

- **Reserved:** address space reserved by the JVM.
- **Committed:** portion committed/backed per JVM management.
- **Used:** usage reported in certain categories or structures; semantics depend on the category.

Reserved does not mean physical RAM used. Committed does not necessarily equal RSS. NMT and OS memory metrics measure different aspects.

### 9.2. Baseline and Diff

To find native memory categories growing over time:

~~~shell
jcmd <pid> VM.native_memory baseline
~~~

After a load interval:

~~~shell
jcmd <pid> VM.native_memory summary.diff scale=MB
~~~

Diff highlights which categories grew between two snapshots. If `Class` grows, investigate class loading/metaspace. If `Thread` grows, check thread counts and stacks. If `Code` grows, check JIT/code cache. If `Other` or `Internal` grows, drill down with `detail` and combine other tools.

### 9.3. NMT Is Not an Inventory of Total RSS

NMT tracks memory managed and instrumented by the JVM. It does not track every allocation from third-party native libraries or every region created by code outside the JVM. Allocations from JNI/native libraries may not appear fully in NMT.

Therefore:

- Low NMT does not prove the process uses no native memory.
- NMT committed does not equal process RSS.
- Do not mechanically sum NMT and `BufferPoolMXBean` because metrics may describe overlapping perspectives.
- When RSS grows while NMT fails to explain it, check JNI, allocators, `mmap`, file mappings, and OS metrics.

## 10. Measuring Process Memory at the Operating System Level

To understand total process memory, read OS/container metrics.

### 10.1. Linux

Useful sources:

~~~shell
cat /proc/<pid>/status
cat /proc/<pid>/smaps_rollup
pmap -x <pid>
~~~

Fields of interest:

- `VmRSS`: resident set size per proc status.
- `RssAnon`: resident anonymous pages.
- `RssFile`: resident file-backed pages.
- `RssShmem`: resident shared pages.
- `Private_Dirty`/`Shared_Clean` in `smaps`: separates private/shared pages and dirty/clean states.
- Per-region mappings: heap, stacks, shared libraries, file mappings, or anonymous `mmap`.

In containers, check cgroup memory:

~~~shell
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
~~~

File names differ between cgroup v1 and v2. `memory.current` can include anonymous memory, file cache, and some kernel memory belonging to the cgroup, so it is not identical to a single process's RSS.

### 10.2. Windows

On Windows, you can use:

- Task Manager to inspect process Memory/Working Set.
- Resource Monitor to inspect commit and working set.
- Performance Monitor with counters `Process\Private Bytes`, `Working Set`, and `Virtual Bytes`.
- Windows Performance Recorder/Analyzer for deeper allocation and memory commit analysis.

Working Set reflects resident pages; Private Bytes describes privately committed memory per Windows accounting; Virtual Bytes is address space. They are not directly equivalent to Java heap used or direct-buffer capacity.

### 10.3. Container Limits

Container memory limits apply at the cgroup/container runtime layer. A process can keep heap below `-Xmx` and still be OOM-killed because of:

- Growing direct buffers.
- Growing metaspace or code cache.
- Many platform threads and stacks.
- Native library allocations.
- File-backed page cache/mappings raising cgroup memory.
- Other processes in the same cgroup consuming memory.

Maintain headroom between `-Xmx` and the container limit. Base the headroom ratio on NMT, direct/mapped pools, thread counts, native libraries, and real workloads.

## 11. Diagnosing Low Heap with High Process Memory

A common scenario:

~~~text
Java heap used:       2.1 GiB
Java heap max:        8.0 GiB
Direct buffer pool:   3.0 GiB
Metaspace:            0.4 GiB
Process RSS:          7.2 GiB
Container limit:      8.0 GiB
~~~

These figures are illustrative only. The heap has plenty of headroom yet the process is near its memory limit due to other regions. Raising `Xmx` could increase container OOM risk.

### 11.1. Step 1: Confirm the Type of OOM or Memory Pressure

Distinguish:

- `OutOfMemoryError: Java heap space`.
- `OutOfMemoryError: Cannot reserve ... bytes of direct buffer memory`.
- `OutOfMemoryError: Metaspace`.
- Native memory allocation failure.
- Container `OOMKilled` or OS OOM killer.
- Process killed without any Java exception.

The error type points to which allocator or limit may be involved. Check container events and system logs when a process disappears unexpectedly.

### 11.2. Step 2: Read Heap Metrics

Use JMX, GC logs, or the command:

~~~shell
jcmd <pid> GC.heap_info
~~~

If heap used and live set are stable while RSS grows, shift focus to native memory and mappings. Heap dumps help find objects holding direct buffers or caches, but cannot replace native memory metrics.

### 11.3. Step 3: Read Direct and Mapped Pools

Use `BufferPoolMXBean` or a JMX exporter to collect:

- Direct count, capacity, `memoryUsed`.
- Mapped count, capacity, `memoryUsed`.
- Trends over time and against request load.

If the direct pool rises continuously, locate components retaining buffers or pools not returning buffers. If the mapped pool rises, inspect mapping lifecycles and open file/region counts.

### 11.4. Step 4: Read NMT

Enable NMT on the next reproduction startup if not already enabled. Capture a baseline and take diffs under load. Compare `Thread`, `Class`, `Code`, `GC`, `Compiler`, `Internal`, and `Other`.

If NMT does not explain the RSS growth, that can point to allocations outside NMT's scope. Continue checking native libraries, JNI, mapped files, and OS mappings.

### 11.5. Step 5: Correlate OS/Container

Compare RSS, private bytes, cgroup memory, and page mappings. Identify whether the growth is anonymous, file-backed, or shared. If cgroup memory grows while process RSS does not grow proportionally, inspect file cache or other processes in the same cgroup.

## 12. Direct-Buffer Exhaustion Investigation Workflow

When encountering `Cannot reserve direct buffer memory`:

1. Record JDK vendor/version and all VM flags.
2. Determine the actual `MaxDirectMemorySize`.
3. Collect `BufferPoolMXBean` direct count, total capacity, and `memoryUsed`.
4. Determine buffer sizes and allocation frequency.
5. Find buffers retained in queues, caches, request contexts, or the object graph.
6. Check whether `slice`/`duplicate`/attachments extend storage lifetimes.
7. Check whether pools are bounded and return buffers in `finally`.
8. Correlate with a heap dump to find reachable direct buffer objects.
9. Inspect process RSS, NMT, and container memory for native headroom.
10. Increase `MaxDirectMemorySize` only if the container has enough memory headroom and the allocation is genuinely required.
11. Re-measure direct capacity, allocation rate, GC/cleanup, RSS, and error rate.

If the direct pool hits its cap while all buffers are legitimately in use, you may need to raise the cap or reduce concurrency/buffer size. If buffers are retained unexpectedly, raising the cap only delays failure and makes the container more likely to OOM.

## 13. Designing a Container Memory Budget

Do not set `Xmx` equal to the container memory limit. Budget for other regions:

~~~text
Container memory limit
    |
    +-- Java heap (Xmx)
    +-- Direct buffers
    +-- Metaspace / class space
    +-- Code cache
    +-- Platform thread stacks
    +-- GC / JIT / JVM native structures
    +-- JNI / native libraries / FFM
    +-- Mapped pages and OS-accounted regions
    +-- Headroom for bursts and allocator overhead
~~~

One planning approach:

1. Measure peak heap committed/used in representative workloads.
2. Measure peak direct and mapped buffer pools.
3. Measure NMT committed per category.
4. Measure platform thread counts and stack behavior.
5. Measure RSS/private bytes and cgroup memory at peak hours.
6. Identify native allocations outside NMT.
7. Reserve headroom for bursts, deploy overlap, and page/allocator overhead.
8. Choose `Xmx` and direct caps so all groups can coexist within the container limit.

Do not sum metrics with different semantics like NMT committed, `BufferPool` `memoryUsed`, and RSS into one naive total. They can overlap or measure different aspects. Use them to break down trends and cross-check against OS limits.

### 13.1. Illustrative Budget Example

Suppose a container has a 10 GiB limit. Representative measurements show:

| Group | Expected peak |
|---|---:|
| Java heap committed | 5.5 GiB |
| Direct buffer pool | 1.5 GiB |
| Metaspace and class space | 0.5 GiB |
| Code cache and JVM native | 0.5 GiB |
| Platform thread stacks | 0.4 GiB |
| JNI/native libraries and mappings | 0.7 GiB |
| Headroom | 0.9 GiB |
| Planned total | 10.0 GiB |

This is a budgeting example, not a default formula. Verify actual measurements and avoid double-counting groups. If heap committed grows toward `Xmx` or direct memory bursts, tune based on concurrent peaks rather than isolated peaks alone.

## 14. Ways to Reduce Native-Memory Pressure

### 14.1. Bound Direct Buffers Intentionally

Set `MaxDirectMemorySize` to protect the process from unbounded direct-buffer allocations. However, too low a cap can cause failures under legitimate load. Choose a value grounded in peak direct capacity and headroom.

### 14.2. Reduce Buffer Size or Concurrency

If each request allocates large buffers, concurrent request count multiplied by capacity can create very high peaks. You can:

- Reduce buffer size.
- Use streaming instead of buffering entire payloads.
- Limit how many requests hold buffers simultaneously.
- Return buffers to pools as soon as operations finish.
- Avoid copying payloads multiple times.
- Apply backpressure when downstream is slow.

### 14.3. Use Bounded Buffer Pools

Direct buffer pools can reduce repeated allocation costs but must enforce strict bounds. An unbounded pool merely turns allocation churn into retained native memory.

Monitor:
- Total capacity currently leased.
- Idle capacity inside the pool.
- New allocation count.
- Buffer wait count.
- Buffer hold duration.
- Buffers retained after timeouts or exceptions.

### 14.4. Manage Native Resources by Ownership

With JNI, FFM, or native libraries, explicitly define which component owns an allocation and who must free it. Use `try`/`finally`, `AutoCloseable`, or `Arena` where supported by the API.

A native region lacking a referencing Java object does not mean the OS frees it immediately; lifecycle depends on the allocator and owning API.

### 14.5. Control Platform Thread Counts

Large thread counts increase stack reservations and native runtime overhead. Use bounded pools for platform threads, check for thread leaks, and set `Xss` appropriately. Do not lower `Xss` across the board without knowing stack depths and native call requirements.

## 15. Essential Tools and Commands

| Goal | Tool |
|---|---|
| Identify JDK and flags | `java -version`, `jcmd VM.version`, `jcmd VM.flags -all` |
| Inspect heap | `jcmd GC.heap_info`, GC logs, JMX `MemoryMXBean` |
| Inspect direct/mapped pools | `BufferPoolMXBean`, JMX |
| Inspect JVM native memory | NMT, `jcmd VM.native_memory summary`/`detail` |
| Compare native memory over time | `VM.native_memory baseline` and `summary.diff` |
| Inspect code cache | `jcmd Compiler.codecache` |
| Inspect threads | `jcmd Thread.print -l` |
| Inspect OS resident memory | `/proc/<pid>/status`, `smaps_rollup`, `pmap`, PerfMon |
| Inspect container memory | cgroup `memory.current`, `memory.max`, `memory.events` |
| Inspect allocation/GC timeline | JFR, GC unified logging |

Some commands exist only on HotSpot or vary by JDK. Use the process's `help` before running diagnostic commands:

~~~shell
jcmd <pid> help
jcmd <pid> VM.native_memory
~~~

NMT must be enabled at JVM startup. Thread dumps, heap dumps, or JFR can introduce overhead and large files; choose appropriate timing and size limits.

## 16. Common Misconceptions

| Misconception | Accurate understanding |
|---|---|
| `MaxDirectMemorySize` caps all off-heap memory | It caps the NIO direct-buffer pool in HotSpot |
| Increasing `Xmx` solves direct-buffer OOME | Direct-buffer cap and heap cap are two separate limits |
| Direct buffers have no object on the heap | The `ByteBuffer` object and metadata still reside on the heap |
| Direct capacity equals RSS | Capacity and `memoryUsed` are pool accounting; RSS is measured by the OS |
| `MappedByteBuffer` is under the same direct cap | Mapped buffers are tracked separately; mappings have different OS/address-space limits |
| Metaspace lies inside direct memory | Metaspace is native memory with its own limits |
| Thread stacks count toward `MaxDirectMemorySize` | Platform thread stacks have their own mechanisms like `Xss` |
| JNI `malloc` is bounded by `MaxDirectMemorySize` | Arbitrary native allocations do not pass through direct-buffer accounting |
| NMT equals total native memory | NMT only tracks JVM-instrumented regions, not every native allocation |
| NMT committed equals RSS | Reserved/committed and resident set are different measurements |
| `System.gc` immediately frees direct buffers | Cleaner/Reference lifecycles are not deterministic mechanisms for applications |
| Creating a buffer view always allocates a new native region | `slice`/`duplicate` typically share the original storage |
| Container OOM is always Java heap OOM | Containers can OOM due to direct, native, stacks, mappings, or file cache |
| Larger direct cap is always better | The cap must fit within the container budget and not mask leaks |

## 17. Key Takeaways

- Java heap, direct buffers, mapped files, and other native allocations are distinct groups.
- `-XX:MaxDirectMemorySize` limits the NIO direct-buffer allocation pool, not total off-heap or process RSS.
- The `DirectByteBuffer` object still lives on the heap; native storage lives off-heap.
- Direct-buffer exhaustion can happen even when the heap has plenty of free space.
- `MappedByteBuffer` is tracked via the `mapped` pool and governed by address space/OS limits; it is not identical to the direct-buffer cap.
- Metaspace, code cache, platform thread stacks, GC/JIT structures, JNI, and native libraries have separate limits/lifecycles.
- Foreign Function & Memory API uses `Arena` to manage native segments; those allocations do not automatically belong to the direct-buffer pool.
- `BufferPoolMXBean` measures direct/mapped count, capacity, and `memoryUsed`.
- NMT is useful for categorizing JVM native memory, but is not an inventory of total process RSS or third-party JNI/native allocations.
- Correlate NMT, `BufferPoolMXBean`, heap metrics, OS RSS, and container memory; do not mechanically sum metrics with different semantics.
- When designing container budgets, reserve headroom for native memory, thread stacks, mappings, and bursts.
- To reduce native-memory pressure, control lifecycles, buffer sizes, concurrency, pools, and native ownership before raising limits.

When the heap stays low while a Java process approaches its memory limit, measure direct and mapped buffer pools, NMT categories, thread stacks, native libraries, and OS/container accounting. `MaxDirectMemorySize` answers only part of the question; understanding each limit's scope helps distinguish direct-buffer exhaustion from native-memory growth and prevents tuning the heap or direct cap in the wrong place.

## References

- Java launcher options, including `MaxDirectMemorySize` and VM options: https://docs.oracle.com/en/java/javase/24/docs/specs/man/java.html
- `BufferPoolMXBean` API: https://docs.oracle.com/en/java/javase/24/docs/api/java.management/java/lang/management/BufferPoolMXBean.html
- `jcmd` command reference: https://docs.oracle.com/en/java/javase/24/docs/specs/man/jcmd.html
- Native Memory Tracking: https://docs.oracle.com/en/java/javase/24/vm/native-memory-tracking.html
- JEP 454 — Foreign Function & Memory API: https://openjdk.org/jeps/454
