# Budgeting for Stacks, Metaspace, Code Cache, and Native Memory

When running Java in a container, the Java heap is only one portion of the memory footprint. The JVM also needs memory for class metadata, JIT-compiled machine code, platform thread stacks, direct buffers, GC/JIT structures, and other native components. JNI, FFM, native libraries, memory mappings, and the operating system allocator can also grow process memory even when the heap remains nearly constant.

If `-Xmx` is set to a large fraction of container memory, the process may hit the cgroup limit before the heap fills up. Conversely, if you shrink the heap to avoid OOM without identifying which memory group is actually growing, the application may spend more time in GC and still get OOM killed.

Budgets must be broken down by group:

- **Thread stacks:** stack space for platform threads, including stack frames, local variables, and native call frames.
- **Metaspace:** class and class loader metadata managed by HotSpot in native memory; compressed class space is the related region when compressed class pointers are used.
- **Code cache:** native memory storing JIT-compiled machine code along with related stubs/runtime code.
- **Other native memory:** direct buffers, JNI/FFM allocations, GC/JIT structures, native libraries, memory mappings, and off-heap allocations.
- **Container headroom:** allowance for workload fluctuations, page tables/kernel accounting, file cache, sidecars if sharing the cgroup, and items not fully captured by JVM metrics.

This lesson explains how these memory regions work, how to read reserved/committed/used/resident, how to select flags such as `Xss`, `MaxMetaspaceSize`, `ReservedCodeCacheSize`, and `MaxDirectMemorySize`, and how to build a measurement workflow to set `Xmx` safely within container limits.

## 1. Why Is an Off-Heap Budget Needed?

The Java heap is where the JVM allocates most Java objects. However, a Java process also has many other memory regions:

~~~text
Container memory limit
|
+-- Java heap
|
+-- Metaspace / compressed class space
|
+-- JIT code cache
|
+-- Platform thread stacks
|
+-- Direct and mapped buffers
|
+-- GC / JIT / JVM native structures
|
+-- JNI / FFM / native libraries
|
+-- Memory-mapped files / file cache / kernel accounting
|
+-- Sidecars or other processes in the same cgroup
|
+-- Safety headroom
~~~

This diagram illustrates the groups to account for, not a direct sum of metrics. Some metrics overlap in scope: resident heap pages appear in RSS; direct buffer pages can also appear in RSS; NMT committed does not mean resident; cgroup accounting may include file cache and kernel memory.

### 1.1. Heap Max Is Not the Process Memory Limit

Suppose a container has a 6 GiB memory limit and the JVM is configured with `Xmx=5 GiB`. Beyond the heap, the process may require:
- Metaspace and compressed class space.
- Code cache.
- Stacks for hundreds of platform threads.
- Direct buffers for network or file I/O.
- GC/JIT native structures.
- JNI/FFM and native libraries.

Total memory accounted by the cgroup can exceed 6 GiB even when heap used is only 3 GiB. The kernel may reclaim, throttle, or OOM kill the process before the JVM throws `Java heap space`.

### 1.2. Lowering Xmx Does Not Automatically Fix Native Memory Growth

If post-GC heap is stable yet RSS/cgroup memory continues to climb, lowering `Xmx` may not resolve the root cause. Check:
- Platform thread count and stack footprint.
- Metaspace and class/class loader counts.
- Code cache usage.
- Direct buffer pools.
- NMT categories.
- Native allocations from JNI/FFM.
- Memory mappings and file cache.

A sound budget starts with measurement, then allocates limits.

## 2. Reserved, Committed, Used, and Resident

These four concepts are frequently conflated.

| Concept | Meaning | Does Not Mean |
|---|---|---|
| Reserved | The JVM or process reserves a virtual address range | All pages are backed or currently in RAM |
| Committed | Memory region committed/backed per JVM/OS semantics | The entire region has been touched or is resident |
| Used | Portion currently counted as in use by the allocator or JVM | Number of physical pages currently in RAM |
| Resident (RSS) | Pages currently resident and mapped into the process | Memory exclusive to the process or total cgroup usage |

### 2.1. Reserved Address Space

The JVM may reserve a large virtual address range to give the heap, Metaspace, or code cache room to grow. Reserving typically does not consume an equal amount of physical RAM.

A 64-bit process can reserve virtual address space far larger than the container memory limit. That is not automatically a memory leak. However, address space is still finite, and mapping/fragmentation limits can still matter.

### 2.2. Committed Memory

Committed describes the amount of memory the JVM/allocator has committed to use according to a specific implementation. It may require OS backing, though not every page is necessarily resident at the same time.

When measuring, read each tool's exact semantics:
- NMT reports reserved/committed by HotSpot category.
- `MemoryMXBean` reports used/committed/max for heap or non-heap pools.
- The OS reports RSS/PSS and process committed/private bytes depending on platform.
- Cgroups report memory accounting for the process group.

Do not add NMT committed to RSS as two independent buckets.

### 2.3. Used Memory

Used has different meanings depending on the region:
- Heap used: heap space currently counted as used for objects.
- Metaspace used: metadata currently managed.
- Code cache used: code cache area currently holding code.
- Direct buffer `memoryUsed`: memory reported by the buffer pool.
- Thread stacks have no single universal `used` metric across all JVMs/OSes.

Some regions can have high committed yet low used; others can grow with thread count or class loader count.

### 2.4. Resident Memory

RSS measures resident pages of a single process. RSS can include:
- Heap pages.
- Metaspace pages.
- Code cache pages.
- Touched thread stack pages.
- Direct buffer pages.
- Shared libraries and mapped files.

RSS does not tell you which pages belong to which JVM category without also using NMT, `smaps`, or a profiler. Summing RSS across multiple processes can also double-count shared pages.

### 2.5. Cgroup Memory

Cgroup `memory.current`/memory usage is scoped to a container or cgroup. It can include anonymous memory, file cache, kernel memory, and other processes in the same cgroup depending on kernel accounting.

Thus, cgroup memory can differ from the JVM process's RSS. If a pod contains multiple containers, distinguish the container cgroup from pod-level or parent cgroups.

## 3. Thread Stacks of Platform Threads

Each platform thread typically maps to an OS thread. An OS thread requires a stack to store:
- Java/native call frames.
- Local variables and operand-related frame data.
- Return addresses and register spills.
- Native function frames when traversing JNI or runtime code.
- Guard pages and stack management structures depending on OS/JVM.

### 3.1. Xss and Stack Size

The `Xss` flag sets the stack size per thread managed by HotSpot as configured. Example:

~~~shell
-Xss1m
~~~

If configured at 1 MiB and the process has 300 platform threads, total reserved stack space can be hundreds of MiB, not counting guard pages and other overhead. However, not all 300 MiB are resident; only touched pages appear in RSS.

The default size depends on OS, architecture, JDK, and vendor. Do not assume every platform uses 1 MiB. Verify the flag and measure on the target runtime.

### 3.2. Stack Too Small and StackOverflowError

Lowering `Xss` reduces the stack reservation per platform thread, but setting it too small can cause:
- `StackOverflowError` on deep call paths.
- Insufficient stack for native calls.
- Failures in frameworks/proxies/recursion paths.
- Crashes or unpredictable errors in native code if ABI/runtime assumptions are violated.

Do not shrink `Xss` merely to make RSS look smaller. Measure thread count, stack behavior, and call depth before changing it.

### 3.3. Thread Count Multiplied by Stack Size

An initial estimate:

~~~text
Platform thread stack reservation
  ≈ platform_thread_count × configured_stack_size
~~~

This estimates reserved stack space, not an exact RSS prediction. Actual committed/resident memory depends on touched stack pages, guard pages, OS behavior, and native calls.

Examples:
- 100 threads × 1 MiB ≈ 100 MiB reservation.
- 500 threads × 1 MiB ≈ 500 MiB reservation.
- 500 threads × 512 KiB ≈ 250 MiB reservation.

High thread counts also carry native thread metadata, scheduler overhead, TLS, file descriptors/sockets, and other resources.

### 3.4. Native Thread Creation Failure

The JVM may throw:

~~~text
java.lang.OutOfMemoryError: unable to create native thread
~~~

Possible causes:
- Insufficient native memory for stacks or thread structures.
- Cgroup or OS PID/thread limits.
- Process limits such as `ulimit` or service manager limits.
- Too many platform threads.
- `Xss` too large relative to thread count.
- Host unable to create additional tasks/threads.

Having plenty of free heap does not rule out this error. Check thread count, cgroup `pids.current`/`pids.max`, OS limits, `Xss`, and native memory.

### 3.5. Controlling Thread Pools

Reducing the number of threads is often more effective than blindly shrinking stack size:
- Use bounded executors.
- Bound queues.
- Set timeouts and cancellation.
- Avoid unbounded thread-per-request patterns.
- Shut down executors when their lifecycle ends.
- Monitor thread counts over time.
- Check for `ThreadLocal` retaining large objects.

For I/O-bound workloads, virtual threads can reduce the need for many platform threads, though concurrency toward databases and downstream services still needs limits.

## 4. Virtual Threads and Stack Budgeting

A virtual thread does not correspond to a dedicated platform thread per task. Virtual threads are scheduled onto carrier platform threads. A virtual thread's stack/continuation state is managed by the runtime and stored as stack chunks on the heap, growing and shrinking on demand.

This changes how budgeting works:
- Do not multiply virtual thread count by `Xss` as you would for platform threads.
- Carrier threads are still platform threads and have native stacks.
- Virtual thread stack chunks consume Java heap.
- Tasks retaining objects, buffers, and context still consume memory.
- Pinning or native/blocking interactions can keep carrier threads occupied depending on runtime conditions.
- A large number of virtual threads does not mean larger downstream capacity.

For instance, one million virtual threads waiting on I/O do not create one million OS thread stacks. However, if each task retains 16 KiB of object state, total retained heap can be huge. Virtual threads reduce thread scheduling overhead in certain workloads; they do not eliminate memory budgeting.

### 4.1. Carrier Threads

Carrier threads are the platform threads that execute virtual threads. The carrier count is typically much smaller than the virtual thread count, yet still needs monitoring:
- Carrier thread count.
- Carrier stack size.
- Scheduler parallelism.
- Blocking/pinning behavior.
- CPU quota.
- Task backlog.

Do not increase carrier counts without bound to drain queue backlogs; apply admission control and backpressure.

### 4.2. Virtual Thread Stack Chunks

Stack chunks are managed on the heap and resize with the call stack. They are not controlled directly by `Xss` the way platform thread native stacks are.

Therefore, heap sizing remains critical for virtual-thread-heavy applications. If many waiting tasks each hold large local objects/references, the heap can grow even when platform thread count is low.

## 5. Metaspace and Class Metadata

Since JDK 8, HotSpot moved class metadata out of PermGen and manages it in native memory via Metaspace. Metaspace stores metadata for class loading, linking, and runtime type information.

Factors that grow Metaspace:
- Loading many classes.
- Frameworks generating proxies or generated classes.
- Dynamic language/runtime code generation.
- Plugin architectures.
- Many class loaders.
- Class loaders failing to be collected.
- Repeated redeploys/reloads while old loaders remain alive.

### 5.1. Class Loaders and Metadata Lifecycle

Metadata is tied to a class loader. When a class loader is no longer reachable and the JVM can unload the classes defined by that loader, the corresponding metadata can be reclaimed.

If a static registry, `ThreadLocal`, thread context class loader, callback, or global reference keeps a class loader alive, its class metadata cannot be unloaded.

An application server can grow Metaspace on every reload if old class loaders are retained by:
- Live threads.
- Executors or scheduled tasks.
- JDBC driver registrations.
- Logging frameworks.
- MBeans or listener registries.
- JNI global references.
- Caches holding `Class`, `Method`, or `ClassLoader`.

### 5.2. MaxMetaspaceSize

The flag:

~~~shell
-XX:MaxMetaspaceSize=512m
~~~

sets a limit on Metaspace. If set too low, the JVM may need to perform GC/class unloading more frequently or throw `OutOfMemoryError: Metaspace` when it cannot allocate further metadata.

If no limit is set, Metaspace is still constrained by native memory and process/container limits. It does not mean it can grow infinitely without consequence.

Choose the limit based on:
- Class count.
- Metaspace used/committed.
- Class loading/unloading rate.
- Number of class loaders.
- Framework/proxy generation.
- Headroom within the container.

### 5.3. Compressed Class Space

When compressed class pointers are used, HotSpot can reserve a separate compressed class space. A common flag is:

~~~shell
-XX:CompressedClassSpaceSize=1g
~~~

This value controls the size of the reserved compressed class space per HotSpot semantics; it does not mean 1 GiB is resident or committed upfront.

Compressed class space has its own limit and accounting related to Metaspace. During diagnosis, distinguish:
- Metaspace.
- Compressed class space.
- Reserved address space.
- Committed metadata memory.

Do not increase `CompressedClassSpaceSize` without evidence of class space exhaustion or supporting data.

### 5.4. Monitoring Class Loading and Metaspace

You can use:

~~~shell
jcmd <pid> VM.classloader_stats
jcmd <pid> GC.class_stats
jcmd <pid> VM.native_memory summary scale=MB
~~~

Some commands depend on JDK/build and may require flags or diagnostic support. Supplement with:
- `ClassLoadingMXBean` loaded/total/unloaded class counts.
- `MemoryPoolMXBean` for Metaspace and Compressed Class Space if exposed.
- GC logs for metadata threshold/class unloading.
- Heap dumps to trace reference paths keeping class loaders alive.

### 5.5. Signs of a Class Loader Leak

Common signs:
- Metaspace used increases after each redeploy.
- Loaded class count increases while unloaded class count stays low.
- Number of live class loaders grows.
- Heap dump contains many old loaders still reachable.
- Old generation contains registries/caches holding `Class` or `ClassLoader`.

Increasing `MaxMetaspaceSize` can delay OOME, but it does not fix a leak. Find the reference path keeping the loader alive and close plugin/application resources on undeploy.

## 6. JIT Code Cache

The JIT compiler compiles bytecode into machine code. The code cache is the native memory region HotSpot uses to store compiled machine code along with certain stubs/runtime code.

Code cache differs from Java heap:
- Java objects live in the heap.
- Compiled methods live in the code cache.
- JIT compiler threads consume additional native memory and CPU.
- Code cache can fill up even when the heap has plenty of space.

### 6.1. ReservedCodeCacheSize

A common flag:

~~~shell
-XX:ReservedCodeCacheSize=256m
~~~

This flag caps the code cache size reserved by HotSpot. `InitialCodeCacheSize` can control the initial size on supporting configurations.

Code cache typically grows/commits on demand. Reserved capacity does not mean the entire region is resident.

### 6.2. Code Cache Segmentation

With tiered compilation and segmented code cache, HotSpot can partition code cache into groups such as:
- Non-nmethods: stubs and runtime code not belonging to ordinary compiled Java methods.
- Profiled nmethods: compiled methods at tiers with profiling.
- Non-profiled nmethods: higher-optimized compiled methods not needing the same profiling data.

Names and partitioning depend on the JDK/HotSpot configuration. Read output from the actual runtime rather than assuming every build shares an identical layout.

### 6.3. Code Cache Full

When the code cache becomes full or nearly full:
- The JIT may struggle to allocate space for new compiled code.
- The code cache sweeper may evict unused code per runtime mechanisms.
- Compilation may be delayed or halted in certain situations.
- Performance may degrade because methods remain at lower tiers or the interpreter.
- The JVM may log warnings such as `CodeCache is full` or compiler disabled.

Do not conclude code cache is a bottleneck purely from high usage. Inspect compilation activity, sweeper, warnings, and performance.

### 6.4. Inspecting the Code Cache

You can use:

~~~shell
jcmd <pid> Compiler.codecache
~~~

Additionally:
- JMX `MemoryPoolMXBean` may expose Code Cache pools.
- Unified logging/compiler diagnostics depending on JDK.
- NMT `Code` category for reserved/committed accounting.
- JFR compilation events help inspect JIT activity.

If code cache fills repeatedly, inspect workload method churn, dynamic class generation, compilation behavior, and flags before raising the limit.

## 7. Native Memory Beyond Metaspace and Code Cache

Native memory spans more than just JVM-managed regions. Common sources:

| Source | Example | How to Observe |
|---|---|---|
| Direct buffers | NIO `ByteBuffer.allocateDirect` | `BufferPoolMXBean` |
| Memory mapping | `FileChannel.map`, mapped buffers | Buffer pools, process mappings, `smaps` |
| JNI | `malloc`/`new` in native libraries | NMT if tracked, native profiler, library metrics |
| FFM | `Arena`/native segments and downcalls | Application instrumentation, native allocator metrics |
| GC structures | Remembered sets, mark bitmaps, region metadata | NMT `GC`, GC logs |
| JIT/compiler | Compiler structures and code cache | NMT `Compiler`/`Code`, compiler diagnostics |
| Thread stacks | OS thread stacks | Thread count, `Xss`, RSS/`smaps` |
| Native libraries | OpenSSL, compression, database clients | NMT if tracked, `smaps`, library tooling |
| Allocator overhead | libc `malloc` arenas, fragmentation | RSS/PSS, allocator-specific metrics |
| File cache/kernel | File-backed pages, sockets, kernel memory | Cgroup `memory.stat` and host metrics |

### 7.1. Direct Buffers

NIO direct buffers allocate off-heap memory to support I/O paths. They can be inspected via `BufferPoolMXBean`:

~~~java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

for (BufferPoolMXBean pool :
        ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
    System.out.println(
        pool.getName()
        + " count=" + pool.getCount()
        + " capacity=" + pool.getTotalCapacity()
        + " used=" + pool.getMemoryUsed()
    );
}
~~~

Pools are typically named `direct` and `mapped`. `totalCapacity` and `memoryUsed` can differ due to alignment/allocator overhead.

The flag:

~~~shell
-XX:MaxDirectMemorySize=768m
~~~

can cap direct buffer memory per JDK/HotSpot mechanisms. This flag does not restrict all native allocations from JNI, FFM, or third-party libraries.

### 7.2. JNI and FFM Allocations

JNI code can call `malloc`/`new` or use its own allocator. FFM allows managing native memory through `Arena` and `MemorySegment`, yet total native memory still needs lifecycle management.

Common bugs:
- Failing to free native allocations.
- `Arena` living longer than intended.
- Native pointers retaining references to closed regions.
- Unbounded buffer pools.
- Native libraries maintaining global caches.
- Allocations growing per request without shrinking.

Design clear ownership:
- Who allocates?
- Who frees?
- When does lifetime end?
- Which threads may access it?
- Can it close/cancel on shutdown?
- Are there total and per-request limits?

### 7.3. Memory Mapping

Memory-mapped files can occupy virtual address space and increase RSS/cgroup file accounting as pages are touched. Not every mapped byte becomes resident immediately.

Inspect process mappings and cgroup `memory.stat` to distinguish anonymous memory from file-backed memory. When using mapped buffers, define lifecycle, unmap semantics per JDK, and file sizes.

### 7.4. Allocator Fragmentation

Native allocators may retain arenas or pages after the application frees memory. Thus, freed native allocations do not guarantee RSS drops immediately.

If NMT or application metrics drop while RSS does not:
- Check allocator fragmentation/retention.
- Inspect memory mappings.
- Check page residency and cgroup accounting.
- Compare over time after idle periods.
- Use native allocator diagnostics if supported by the library.

Do not label this a leak before confirming allocations are still reachable/allocated. The allocator may simply be holding pages for reuse.

## 8. Native Memory Tracking

Native Memory Tracking (NMT) is a HotSpot mechanism that tracks certain JVM-managed native memory categories. NMT must be enabled when the JVM starts.

### 8.1. Enabling NMT

Summary level:

~~~shell
-XX:NativeMemoryTracking=summary
~~~

Detail level:

~~~shell
-XX:NativeMemoryTracking=detail
~~~

Detail can carry higher overhead. Evaluate overhead in a production-like environment before enabling widely.

### 8.2. Reading Summary

~~~shell
jcmd <pid> VM.native_memory summary scale=MB
~~~

NMT typically displays reserved and committed by categories such as:
- `Java Heap`.
- `Class`.
- `Thread`.
- `Code`.
- `GC`.
- `Compiler`.
- `Internal`.
- `Symbol`.
- `Arena Chunk`.
- `Module` and other categories depending on JDK.

This is HotSpot accounting, not RSS. The `Java Heap` category can overlap in scope with other heap metrics; do not double-count.

### 8.3. Baseline and Diff

Set a baseline:

~~~shell
jcmd <pid> VM.native_memory baseline
~~~

After a workload interval:

~~~shell
jcmd <pid> VM.native_memory summary.diff scale=MB
~~~

Diff helps locate growing categories. For example:
- `Thread` grows with platform thread count.
- `Class` grows with dynamic class loading.
- `Code` grows as JIT compilation increases.
- `GC` grows with collector structures or heap configuration.

Take the baseline after startup stabilizes and record timestamps. A diff without a proper baseline can mislead interpretation.

### 8.4. Limits of NMT

NMT does not fully track:
- All `malloc`/`new` from JNI code.
- All native library allocators.
- Kernel memory.
- File cache.
- Certain allocations from third-party runtimes.
- All types of memory mappings.

Low NMT does not prove the process has no native memory growth. If RSS/cgroup grows yet NMT cannot explain it, check `smaps`, allocator metrics, `BufferPoolMXBean`, and native library instrumentation.

## 9. Reading JVM and OS Metrics Together

### 9.1. JVM Metrics

Useful sources:
- `MemoryMXBean`: heap and non-heap usage.
- `MemoryPoolMXBean`: individual heap/non-heap pools such as Metaspace and Code Cache per runtime.
- `BufferPoolMXBean`: direct and mapped buffers.
- `ThreadMXBean`: platform thread count and peak count.
- `ClassLoadingMXBean`: loaded/total/unloaded class counts.
- `jcmd`: heap, classloader, compiler, and NMT diagnostics.
- JFR: allocation, compilation, thread, GC, and custom events.

### 9.2. Linux Process Metrics

You can inspect:

~~~shell
grep -E 'VmRSS|VmHWM|VmSize|Threads' /proc/<pid>/status
cat /proc/<pid>/smaps_rollup
~~~

`smaps_rollup` can provide RSS, PSS, private/shared pages, and other details depending on the kernel.

### 9.3. Cgroup v2 Metrics

~~~shell
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.peak
cat /sys/fs/cgroup/memory.stat
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max
~~~

Paths may differ when the process is in a nested cgroup. Read the exact cgroup path and parent limits.

### 9.4. Windows Metrics

On Windows, useful metrics can include:
- Process Private Bytes.
- Working Set.
- Virtual Bytes.
- System committed bytes and commit limit.
- Thread count.
- Handle count.

Windows Working Set does not mean the same thing as Kubernetes/cAdvisor working set. Private Bytes, Working Set, and JVM committed also have distinct semantics. Cross-reference with Windows tooling and the specific runtime.

## 10. Building a Container Memory Budget

A budget must start from the actual memory limit, then allocate across heap and off-heap groups.

### 10.1. Conceptual Formula

~~~text
Container memory limit
  >= Java heap working budget
   + Metaspace / compressed class space budget
   + Code cache budget
   + Platform thread stack budget
   + Direct / mapped buffer budget
   + Other JVM and native allocations
   + File cache / kernel / other cgroup processes
   + Safety headroom
~~~

This is a planning allocation model, not a formula for directly adding RSS, NMT, and JMX metrics. When measuring, avoid double-counting regions already included in RSS or cgroup accounting.

### 10.2. Budget Example for an 8 GiB Container

Suppose a service has an 8 GiB memory limit. After measuring a representative workload, the operations team sets an initial budget:

| Group | Illustrative Budget |
|---|---:|
| Max Java heap | 4.00 GiB |
| Metaspace and class metadata | 0.45 GiB |
| Code cache | 0.25 GiB |
| Platform thread stacks | 0.35 GiB |
| Direct/mapped buffers | 0.75 GiB |
| GC/JIT/JVM and other native libraries | 0.75 GiB |
| File cache/kernel/auxiliary processes in same cgroup | 0.45 GiB |
| Safety headroom | 1.00 GiB |
| **Total** | **8.00 GiB** |

This is an illustrative example, not a recommended default ratio. The budget must be replaced with actual peak measurements and JDK/OS behavior.

An initial configuration to consider:

~~~shell
-Xmx4g
-Xss1m
-XX:MaxMetaspaceSize=460m
-XX:ReservedCodeCacheSize=256m
-XX:MaxDirectMemorySize=768m
-XX:NativeMemoryTracking=summary
~~~

These limits do not form a hard guarantee that the process always stays below 8 GiB:
- `Xmx` is heap maximum, not resident heap.
- `MaxMetaspaceSize` caps Metaspace but does not describe all class-related native allocations.
- `ReservedCodeCacheSize` is a code cache capacity limit.
- `MaxDirectMemorySize` applies only to direct buffer memory per JDK mechanisms.
- `Xss` is stack size for platform threads; thread counts and resident pages still vary.
- JNI/FFM/native libraries and OS accounting still need measurement.

### 10.3. Estimating Stack Budget

Suppose there are 200 platform threads and `Xss=1 MiB`:
- Stack reservation is approximately 200 MiB.
- Guard pages and thread metadata increase total native footprint further.
- Resident stack pages may be lower than reservation if many stacks have not been touched deeply.
- Native calls or deep call paths can make more stack pages resident.

If thread count climbs to 600, reservation can grow to roughly 600 MiB. Check thread pool sizing before raising `Xss` or the container limit.

### 10.4. Headroom Is Not Disposable Excess

Headroom covers:
- Traffic bursts and allocation spikes.
- Class loading or JIT compilation after deploys.
- GC/native structures changing with workload.
- Memory mappings and file cache.
- Kernel accounting and socket buffers.
- Sidecars or other processes if sharing the cgroup.
- Temporary increases when rollouts have overlapping old/new replicas.

Do not design budgets right up to 100% of the memory limit. A container running normally at steady state can still OOM during bursts or rollouts.

## 11. Selecting Limits for Each Region

### 11.1. Xss

Choose based on:
- Actual platform thread count.
- Call depth and framework stack usage.
- Native/JNI call requirements.
- `StackOverflowError` history.
- Native thread creation limits.

Changing `Xss` requires testing deep recursion, framework interceptors, native code, and shutdown paths. Shrinking stack saves reservation but raises stack overflow risk.

### 11.2. MaxMetaspaceSize

Choose based on:
- Metaspace used/committed at steady state.
- Peak class loading during startup/rollout.
- Dynamic proxy/class generation.
- Plugin/reload behavior.
- Class unloading rate.
- Growth trend in soak tests.

Setting the cap too low can trigger OOME or raise GC pressure. Do not set a cap to mask a class loader leak.

### 11.3. CompressedClassSpaceSize

Adjust only when there is evidence class space is the constraint. Check compressed class pointers and JVM output. A larger reserve does not require committing all memory immediately, yet it still affects address space planning.

### 11.4. ReservedCodeCacheSize

Size sufficiently for workload, compiler behavior, and JDK. Monitor:
- Used/committed code cache.
- Free capacity.
- `CodeCache` full warnings.
- Compilation disabled events.
- Sweeper activity.
- JIT compilation rate.

A code cache that is too small can hurt performance. One that is too large reserves address space and skews memory planning if reserved is mistaken for resident.

### 11.5. MaxDirectMemorySize

Choose based on total direct buffer capacity, concurrent I/O, and buffer lifecycle. Monitor `BufferPoolMXBean` count/capacity/memoryUsed.

If direct buffer usage grows continuously, look for leaks or pool retention. Raising the cap only delays failure if allocations are never released.

### 11.6. JNI/FFM Native Allocations

These regions typically need dedicated quotas/application-level accounting. Design:
- Maximum allocation per request.
- Maximum total allocation.
- Arena/resource scope.
- Deterministic close/free.
- Metrics for bytes allocated/freed.
- Timeouts and cancellation.
- Native allocator diagnostics.

Do not assume `Xmx` or `MaxDirectMemorySize` constrains JNI/FFM allocations.

## 12. Symptom-Based Diagnostic Workflow

### 12.1. Heap Stable yet RSS Grows

Possibilities:
- Metaspace growing.
- Thread count growing.
- Direct buffers growing.
- JNI/native allocations growing.
- File-backed mappings or allocator retaining pages.

Check:
1. Post-GC heap.
2. NMT baseline/diff.
3. `BufferPoolMXBean`.
4. Thread count and `Xss`.
5. `ClassLoadingMXBean` and classloader stats.
6. `smaps_rollup` and cgroup `memory.stat`.
7. Native library metrics.

### 12.2. Metaspace Grows After Every Redeploy

Possibilities:
- Old class loader remains reachable.
- Thread or `ThreadLocal` retains context class loader.
- Static registry/listener not deregistered.
- Plugin resources not closed.

Check:
- `VM.classloader_stats`.
- Loaded/unloaded class counts.
- Heap dump and Path to GC Roots.
- Metaspace used/committed trend.
- Redeploy cycles in soak tests.

### 12.3. Code Cache Nearly Full

Possibilities:
- `ReservedCodeCacheSize` too small.
- Workload generates substantial dynamic code.
- Compilation churn.
- Code cache sweeper not freeing fast enough for the workload.

Check:
- `Compiler.codecache`.
- JMX Code Cache pool.
- JFR compilation events.
- Unified compiler logs when needed.
- `CodeCache` full warnings.

Raise the limit only after verifying container headroom and behavior.

### 12.4. OOME Unable to Create Native Thread

Check:
- Thread count and growth.
- `Xss`.
- `pids.current`/`pids.max`.
- `ulimit` or service manager limits.
- NMT `Thread` category.
- CPU quota and executor queues.

A heap dump may not explain native thread creation failures. Thread dumps and OS/cgroup process limits are typically more informative.

### 12.5. Direct Buffer Memory OOME

Check:
- `BufferPoolMXBean` direct pool.
- `MaxDirectMemorySize`.
- Buffer count/capacity/used.
- Pool release/eviction.
- Netty or framework allocator metrics if used.
- RSS/cgroup current.

The heap may have plenty of space because direct buffers reside off-heap.

## 13. Diagnostic Collection Commands

### 13.1. JVM Flags and Heap

~~~shell
jcmd <pid> VM.version
jcmd <pid> VM.flags -all
jcmd <pid> GC.heap_info
~~~

### 13.2. Threads and Class Loaders

~~~shell
jcmd <pid> Thread.print
jcmd <pid> VM.classloader_stats
~~~

Some commands depend on JDK/vendor and attach permissions. Use `jcmd help` to verify available commands.

### 13.3. Code Cache and NMT

~~~shell
jcmd <pid> Compiler.codecache
jcmd <pid> VM.native_memory summary scale=MB
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff scale=MB
~~~

NMT must be enabled from startup. If not enabled, full historical accounting cannot be retrieved retroactively.

### 13.4. GC Logging and JFR

JDK 9+ can enable GC logging:

~~~shell
-Xlog:gc*=info,safepoint=info:file=/diagnostics/gc.log:time,uptime,level,tags
~~~

JFR can monitor allocation, compilation, GC, threads, and custom application events. Store recordings on a persistent volume or dump periodically so data is not lost if the container is killed.

### 13.5. Linux Process and Cgroup

~~~shell
grep -E 'VmRSS|VmHWM|VmSize|Threads' /proc/<pid>/status
cat /proc/<pid>/smaps_rollup
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.stat
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max
~~~

Read the exact cgroup path from the process. Example paths may differ in nested cgroups or cgroup v1.

## 14. Practical Scenarios

### 14.1. Service with 1,000 Platform Threads

Container limit 4 GiB, `Xmx=2 GiB`, `Xss=1 MiB`. Thread count rises to 1,000.

Estimated stack reservation can reach roughly 1 GiB, excluding guard pages, thread metadata, and native resources. If many stack pages are touched, RSS can rise substantially.

Remediation:
1. Determine why thread count is high.
2. Inspect thread dumps and executor configuration.
3. Bound pools and queues.
4. Evaluate virtual threads if the workload is primarily blocking I/O.
5. Do not lower `Xss` before testing stack depth and native calls.
6. Recalculate the memory budget.

### 14.2. Metaspace Grows After Every Plugin Reload

Signs:
- Post-GC heap used is nearly flat.
- Metaspace increases after each reload.
- Class loader count grows.
- Unloaded class count stays low.

Remediation:
1. Capture `VM.classloader_stats`.
2. Use a heap dump to find references retaining loaders.
3. Check `ThreadLocal`, thread context class loader, static registries, and listeners.
4. Close executors, deregister drivers/listeners, and clear references on unload.
5. Run a soak test across many reload cycles.

### 14.3. Code Cache Full in a Service with Generated Classes

Signs:
- Logs contain `CodeCache is full`.
- Compiler warnings or compilation disabled.
- Heap has plenty of room.
- Latency/throughput shifts after running for a while.

Remediation:
1. Capture `Compiler.codecache`.
2. Inspect JMX Code Cache pool.
3. Identify dynamic code generation and compilation churn.
4. Inspect `ReservedCodeCacheSize` and JDK flags.
5. Assess headroom before increasing capacity.
6. Benchmark warm-up and steady state after the change.

### 14.4. Direct Buffer OOME While Heap Has Free Space

Signs:
- `OutOfMemoryError: Cannot reserve ... bytes of direct buffer memory`.
- Heap used is low.
- `BufferPoolMXBean` direct `memoryUsed` is near the limit.
- RSS/cgroup memory grows.

Remediation:
1. Measure direct pool count/capacity/used.
2. Check `MaxDirectMemorySize`.
3. Inspect framework allocator metrics.
4. Inspect buffer release and reference lifecycle.
5. Limit buffer pools/concurrency.
6. Raise the cap only if the container has measured native headroom.

## 15. Pre-Deployment Checklist

### Thread Stacks
- [ ] Platform thread count and peak count have been measured.
- [ ] `Xss` has been verified on the exact JDK/OS.
- [ ] Thread pools and queues are bounded.
- [ ] Virtual thread state is distinguished from carrier stacks.
- [ ] `pids`/thread limits have been checked.
- [ ] `StackOverflowError` and native call paths have been tested.

### Metaspace
- [ ] Metaspace used/committed and peak have been measured.
- [ ] Class loading/unloading trend has been observed.
- [ ] Class loader lifecycle has a clear owner.
- [ ] Generated classes/proxies are included in the budget.
- [ ] `MaxMetaspaceSize` is set only based on evidence.
- [ ] Compressed class space has been checked if compressed class pointers are used.

### Code Cache
- [ ] Code cache capacity and usage are monitored.
- [ ] `Compiler.codecache` or JMX pool has been inspected.
- [ ] `CodeCache` full warnings are monitored.
- [ ] `ReservedCodeCacheSize` fits the workload and headroom.

### Native Memory
- [ ] Direct/mapped buffer pools are monitored.
- [ ] `MaxDirectMemorySize` is accounted for in the budget.
- [ ] JNI/FFM ownership and release are explicit.
- [ ] NMT is enabled if diagnostics are needed.
- [ ] RSS/PSS and cgroup memory are cross-checked.
- [ ] File cache, kernel, and sidecars are accounted for.
- [ ] Headroom exists for bursts and rollouts.

## 16. Common Misconceptions

| Misconception | Accurate Understanding |
|---|---|
| `Xmx` is all of the JVM's memory | Heap is only one region in the process/container |
| Reserved equals RSS | Reserved is address space; RSS is resident pages |
| Committed equals resident | Committed and resident have different semantics |
| Each platform thread costs exactly `Xss` RAM | `Xss` primarily describes stack sizing; actual resident pages and overhead vary |
| Virtual threads each need a dedicated `Xss` native stack | Virtual thread stack chunks are managed in the heap; carrier threads have native stacks |
| Lowering `Xss` is always safe | Can cause `StackOverflowError` or native stack problems |
| Metaspace is inside the Java heap | Metaspace is native memory in HotSpot |
| Increasing `MaxMetaspaceSize` fixes a class loader leak | It only delays the limit; you must find reachable loaders |
| `CompressedClassSpaceSize` is immediately resident memory | It is a capacity/reservation region per JVM semantics |
| Code cache belongs to the heap | Compiled machine code resides in native code cache |
| Code cache full means heap full | The two regions are independent |
| `MaxDirectMemorySize` limits all native allocations | It applies only to direct buffers per JDK mechanisms |
| NMT is all native memory | NMT does not fully track JNI/native libraries/kernel/file cache |
| Rising RSS definitely means a Java leak | It can stem from stacks, mappings, allocators, native code, or file cache |
| NMT committed can be added to RSS | The two metrics can describe the same memory at different scopes |
| A heap dump explains every OOM | Heap dumps do not fully describe native allocations or cgroup accounting |
| Container memory limit can all be used for heap | You must budget for native memory, kernel accounting, and headroom |

## 17. Decision Workflow

1. **Identify limits:** capture the actual container memory limit and cgroup path.
2. **Record runtime identity:** JDK vendor/build, OS, architecture, container runtime.
3. **Measure heap:** used/committed/max, post-GC live set, and allocation rate.
4. **Measure threads:** platform thread count, peak count, `Xss`, and PID limits.
5. **Measure Metaspace:** used/committed, class loading/unloading, and class loader count.
6. **Measure code cache:** capacity, used, committed, and compiler warnings.
7. **Measure direct buffers:** count, total capacity, and `memoryUsed`.
8. **Enable/read NMT:** summary/diff by category if enabled at startup.
9. **Read process metrics:** RSS/PSS, mappings, and thread count.
10. **Read cgroup metrics:** current, peak, `memory.stat`, `memory.events`, and `pids`.
11. **Distinguish reserved/committed/resident:** avoid double-counting.
12. **Build the budget:** heap + off-heap regions + OS/cgroup accounting + headroom.
13. **Adjust one variable:** `Xmx`, `Xss`, Metaspace cap, code cache cap, direct buffer cap, or pool size.
14. **Re-benchmark:** startup, steady state, burst, soak, and shutdown.
15. **Verify incident behavior:** OOME, OOM kill, thread creation failure, and code cache exhaustion.
16. **Document verified configuration:** store flags, baseline metrics, and workload bounds.

## 18. Key Takeaways

- Java heap is not the entire memory footprint of a JVM or container.
- Distinguish reserved address space, committed memory, used memory, and resident pages.
- Platform threads require native stacks; stack reservation scales with thread count and `Xss`.
- `Xss` set too small can cause `StackOverflowError` or native call failures.
- Virtual threads use stack chunks in the heap and run on carrier platform threads; do not multiply virtual thread count by `Xss`.
- High thread counts also consume native metadata, PID slots, scheduler, and other resources.
- Metaspace stores class metadata in native memory; class loader lifecycle determines unloadability.
- `MaxMetaspaceSize` caps Metaspace but does not fix class loader leaks.
- Compressed class space has separate capacity/reservation; do not equate it with resident memory.
- Code cache stores compiled machine code and stubs; `ReservedCodeCacheSize` caps capacity.
- Code cache full can restrict compilation and hurt performance even when heap has space.
- Direct buffers live off-heap; `BufferPoolMXBean` helps monitor direct/mapped pools.
- `MaxDirectMemorySize` does not limit all JNI/FFM/native allocations.
- NMT tracks selected HotSpot native categories, not all process or cgroup memory.
- RSS/PSS, NMT, JMX, and cgroup metrics have different scopes; do not sum them mechanically.
- Budget for heap, stacks, Metaspace, code cache, buffers, native libraries, kernel/file cache, and safety headroom.
- Set `Xmx` after measuring native footprint and peak memory; do not allocate the entire container limit to heap.
- Diagnose stable heap with rising RSS using NMT, classloader stats, thread count, `BufferPoolMXBean`, `smaps`, and cgroup metrics.
- Benchmark startup, steady state, bursts, soak, and rollouts to confirm the budget.

When a JVM in a container approaches its memory limit, decompose the footprint by region before changing `Xmx`. Thread stacks depend on platform thread count and `Xss`; Metaspace depends on class metadata and class loader lifecycle; code cache depends on JIT compilation; native memory also includes buffers, JNI/FFM, libraries, and OS accounting. Cross-reference reserved/committed/used against RSS and cgroup metrics, then reserve headroom for bursts. This approach prevents OOM kills, native thread failures, and performance degradation from exhausting code cache or Metaspace.

## References

- Java launcher and JVM options: https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html
- HotSpot Virtual Machine Guide: https://docs.oracle.com/en/java/javase/25/vm/
- Native Memory Tracking: https://docs.oracle.com/en/java/javase/25/vm/native-memory-tracking.html
- Java Memory Management APIs: https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/package-summary.html
- BufferPoolMXBean: https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/BufferPoolMXBean.html
- Java Thread API: https://docs.oracle.com/en/java/javase/25/docs/api/java.base/java/lang/Thread.html
- Java Virtual Threads guide: https://docs.oracle.com/en/java/javase/25/core/virtual-threads.html
- Linux cgroup v2 memory controller: https://docs.kernel.org/admin-guide/cgroup-v2.html
- Linux proc process status: https://man7.org/linux/man-pages/man5/proc_pid_status.5.html
- Linux proc smaps: https://man7.org/linux/man-pages/man5/proc_pid_smaps.5.html
