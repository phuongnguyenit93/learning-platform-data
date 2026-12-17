# Budgeting Thread Stacks, Metaspace, Code Cache, and Direct Memory

## 1. Why Does the Heap Not Represent All JVM Memory?

A JVM running in a container uses many memory regions beyond the Java heap. Besides objects allocated with `new`, the process uses thread stacks, metaspace for class metadata, code cache for JIT-compiled machine code, direct memory for I/O, and native regions allocated by the JVM, JNI, system libraries, or allocators.

Consequently, a container with a 2 GiB memory limit cannot simply set `-Xmx2g` and expect the JVM to run reliably. The heap may not be full yet the process can still be cgroup-OOM-killed because direct buffers, thread stacks, metaspace, native allocations, or file-backed memory push total memory charges past the limit.

In the RUNTIME_RESOURCE_MANAGEMENT module, CPU and memory management must account for the allocation, bounding, and reclamation lifecycles of threads, files, sockets, connection pools, and buffers. This lesson focuses on four native/JVM regions frequently overlooked in capacity planning: thread stacks, metaspace, code cache, and direct memory; how to inspect them in the JVM and containers; and how to budget total memory.

## 2. Memory Map of a JVM Process

A JVM process typically uses the following groups:

| Group | Contents | Example limits/observations |
|---|---|---|
| Java heap | Objects, arrays, and most application data | `-Xms`, `-Xmx`, heap used/committed |
| Thread stack | Stack frames, local variables, and call state per platform thread | `-Xss`, thread count, NMT Thread |
| Metaspace | Class metadata, method metadata, and related structures | `-XX:MaxMetaspaceSize`, Metaspace used/committed |
| Compressed class space | Class metadata in a separate address region when compressed class pointers are used | `-XX:CompressedClassSpaceSize` |
| Code cache | JIT-compiled machine code and certain stubs/runtime code | `-XX:ReservedCodeCacheSize` |
| Direct memory | `ByteBuffer`/direct buffers and certain off-heap regions | `-XX:MaxDirectMemorySize`, `BufferPoolMXBean` |
| JVM/native internals | GC structures, compiler, symbols, auxiliary class space, thread-local allocations, and runtime | Native Memory Tracking |
| JNI/native libraries | C/C++ allocations, TLS, compression, database drivers, and other libraries | NMT may not cover all of it |
| Memory mappings and file cache | Mapped files, shared libraries, page cache, and kernel-charged memory | RSS, `/proc`, cgroup memory stats |

This table is a conceptual map, not a direct arithmetic sum of metrics. Some regions reserve virtual address space up front yet commit or become resident only partially; shared libraries may be mapped across multiple processes; and cgroup memory accounting has specific rules for anonymous memory, file cache, and kernel memory.

## 3. Reserved, Committed, Used, and Resident Differ

When reading native memory figures, distinguish:

- **Reserved:** the JVM or allocator holds a virtual address range for potential future use. Does not mean the entire range occupies physical RAM.
- **Committed:** region backed by OS/JVM commitment for use according to that region's mechanism. Committed does not always mean all pages are resident.
- **Used:** portion currently holding data or actively in use per that region's metric.
- **RSS:** resident set size, the amount of process pages currently resident in RAM as reported by the kernel.
- **Container memory usage:** memory charged to the container/cgroup by cgroups; may include anonymous memory, file cache, and certain kernel charges depending on version/kernel.

Do not compare `-Xmx` with RSS and conclude the difference is a leak. Heap committed, native committed, mapped files, shared pages, and cgroup accounting can all diverge.

### 3.1. Why Can Reserved Be Large While RSS Is Low?

A thread stack may reserve a large address space region yet touch only a few pages. Direct buffers or metaspace may also have reserved capacity larger than what is actively used. Conversely, a native region can drive up RSS without appearing prominently in a Java heap histogram.

During investigations, inspect multiple metric layers together: JVM subsystem metrics, NMT, process RSS, and cgroup memory. Do not use a single number to represent the entire process.

## 4. Thread Stack: Memory Proportional to Thread Count

Each platform thread in the JVM has its own stack. The stack holds method stack frames, return addresses, local variables, and nested call state. Stacks are typically reserved when a thread is created and committed on demand depending on the JVM and OS.

With many threads, total stack space can become a major share of native memory. For example, 500 platform threads with a configured 1 MiB stack size yield about 500 MiB of stack address-space reservation by simple multiplication; actual committed/RSS usage may be lower, yet should not be ignored in budgeting.

### 4.1. `-Xss` Bounds Each Thread's Stack

Platform thread stack size can be set using:

    -Xss512k

or:

    -Xss1m

Lowering `-Xss` can reduce per-thread potential reservation/commit, yet too small a stack can cause `StackOverflowError`, especially with deep recursion, frameworks with long call chains, or native calls needing stack space.

Do not choose `-Xss` solely to save memory. Test with real workloads, deep call paths, exception paths, and active JNI/native libraries. Defaults depend on JVM, OS, and architecture.

### 4.2. Thread Count Is Also Bounded by the OS

Thread creation can fail even when plenty of Java heap remains. Limits can come from:
- Linux cgroup PID/thread limit (`pids.max`).
- User process/thread limit (`ulimit -u`, `RLIMIT_NPROC`).
- Kernel thread/PID capacity.
- Virtual address space and native memory.
- Stack reservation/commit.
- Container memory limit.
- Internal limits in the JVM or native libraries.

A common error is `OutOfMemoryError: unable to create native thread`. This is not necessarily a Java heap OOM; check thread count, stacks, cgroup PIDs, and native memory.

### 4.3. Counting Threads by Category

JVM thread count comprises multiple groups:
- Application/platform threads.
- GC threads.
- JIT compiler threads.
- VM service threads.
- Cleaner, reference handler, and notification threads.
- Framework, driver, and agent threads.

Counting only application-created threads can underestimate the actual total. Use `jcmd <pid> Thread.print` or thread dumps, `ThreadMXBean`, and `/proc/<pid>/status` to cross-check.

## 5. Platform Threads and Virtual Threads

Platform threads are typically bound to OS threads for their lifetime. Each has its own native stack and consumes kernel/JVM resources.

Virtual threads are lightweight threads managed by the Java runtime and mounted onto platform threads (carriers) when executing. Do not count a virtual thread as an OS thread with a full native stack. Nevertheless, virtual threads still retain Java state, continuation/stack chunks, and object contexts on the heap; when pinned or when code uses native/monitors per JDK conditions, carriers can be occupied longer than expected.

Virtual threads reduce the cost of running many concurrent tasks in certain blocking workloads, yet do not eliminate limits on:
- Database connection pools.
- Remote API concurrency.
- File descriptors and sockets.
- Heap holding continuations/request contexts.
- Native stacks of carrier platform threads.
- CPU capacity and downstream rate limits.

Semaphores, connection pool caps, admission control, and deadlines remain necessary. Do not use a large virtual thread count as an excuse to drop caps on in-flight work.

## 6. Metaspace: Where the JVM Stores Class Metadata

Metaspace stores class metadata such as class structures, method metadata, and related runtime data. In modern HotSpot, metaspace lives outside the Java heap and uses native memory.

Class metadata is typically tied to a class loader. When a class loader becomes unreachable and classes can be unloaded, the corresponding metadata can be reclaimed during appropriate class unloading/GC cycles.

### 6.1. Why Does Metaspace Grow?

Common causes:
- Applications dynamically generating classes continuously.
- Proxies, bytecode generation, or scripting creating many classes.
- Hot reloads/deploys creating new class loaders while old loaders remain referenced.
- `ThreadLocal`, static fields, callbacks, or registries holding objects from an old class loader.
- Frameworks/agents generating classes with caches lacking eviction.
- Class unloading not occurring or occurring too infrequently.

Steady metaspace growth after every redeploy signals the need to investigate classloader retention rather than merely raising the cap to hide the symptom.

### 6.2. `-XX:MaxMetaspaceSize`

A limit can be configured:

    -XX:MaxMetaspaceSize=192m

As metaspace approaches the limit, the JVM may perform GC/class unloading to reclaim unused metadata. If insufficient metadata can be reclaimed, the application can encounter `OutOfMemoryError: Metaspace`.

Setting the limit too low prevents startup or causes failures when creating new classes/proxies. Base the cap on post-warm-up baseline, class counts, frameworks, agents, hot deploys, and peak load.

### 6.3. Compressed Class Space

When compressed class pointers are enabled, the JVM may use a separate compressed class space region. `-XX:CompressedClassSpaceSize` sets this region's size in JVMs supporting that option.

Do not mechanically add `MaxMetaspaceSize` and `CompressedClassSpaceSize` as two completely independent pools if the implementation accounts for class space within the metaspace limit. Check NMT and documentation for the exact JVM build to understand actual reservation/commit.

## 7. Classloader Leaks and Diagnosing Metaspace

A class loader cannot be reclaimed if references remain from:
- Static registries or singletons.
- `ThreadLocal` on long-lived threads.
- Thread context class loaders.
- Uncancelled timers, executors, or listeners.
- JDBC drivers or logging/plugin registries.
- Caches holding `Class`, `Method`, proxies, or instances.
- Native code holding global references to Java objects.

Across redeploys, new class loaders are created while old ones stay alive; metaspace grows cycle after cycle.

Investigation steps:
1. Monitor Metaspace used/committed after warm-up and after each redeploy.
2. Use class histograms or classloader statistics if supported by the JVM.
3. Capture a heap dump to trace reference paths retaining the class loader.
4. Inspect thread context class loaders and `ThreadLocal`s.
5. Confirm executors/timers/listeners from old deployments have shut down.
6. Inspect agents, proxy generators, and dynamic class caches.

`MaxMetaspaceSize` only sets a bound. It does not fix classloader leaks.

## 8. Code Cache: Memory for JIT Machine Code

The JVM JIT compiler compiles hot bytecode into machine code for performance. Compiled code and certain runtime stubs are stored in the code cache, typically outside the Java heap.

When the code cache fills up, the JVM may lack space for new compilations. Depending on JVM/version and configuration, the compiler may throttle back or stop compiling certain methods; performance can degrade even with ample heap free.

### 8.1. `-XX:ReservedCodeCacheSize`

Example:

    -XX:ReservedCodeCacheSize=128m

This is the reservation limit of the code cache in HotSpot JVMs supporting this flag. `-XX:InitialCodeCacheSize` can adjust the initial size. Confirm flag names/semantics per JVM vendor and version.

Setting it too low can fill the code cache in applications with many methods, frameworks, proxies, or heavy JIT workloads. Setting it too high increases reservations and can impact the container's memory budget.

### 8.2. Monitoring Code Cache

Code cache can be observed via:
- `jcmd <pid> Compiler.codecache`.
- JMX `MemoryPoolMXBean` for code cache pools if exposed by the JVM.
- JFR compilation/code cache events.
- JVM logs related to compiler/code cache.

Track used, max, free, and post-warm-up growth trends. Do not conclude a code cache leak solely from high reservation; inspect used space and compilation status.

### 8.3. Code Cache Is Not Metaspace

Metaspace stores class metadata; code cache stores JIT machine code. Growing class counts can indirectly increase compilation, yet the two regions have separate limits and symptoms. Diagnose by the proper subsystem instead of lumping everything into "native memory."

## 9. Direct Memory: Off-Heap Memory for Buffers

`ByteBuffer.allocateDirect()` creates a direct buffer, commonly used for native I/O and pipelines aiming to eliminate extra copies. Direct buffers do not live in the Java heap like regular byte arrays, yet consume native memory and have lifecycles managed through the JVM/`DirectByteBuffer` implementation.

Example:

    ByteBuffer buffer = ByteBuffer.allocateDirect(1024 * 1024);

The buffer has a 1 MiB capacity. If an application creates many buffers without bounds or holds references too long, direct memory can spike while heap usage still appears low.

### 9.1. `-XX:MaxDirectMemorySize`

A cap can be set for direct buffer allocations managed by the JVM's mechanism:

    -XX:MaxDirectMemorySize=256m

This flag does not limit all native/off-heap memory. JNI, `Unsafe`, the Foreign Function & Memory API, Netty/native allocators, `mmap`, and many C libraries can allocate native memory through their own mechanisms.

Therefore, do not assume `MaxDirectMemorySize=256m` means the process cannot use more than 256 MiB off-heap.

### 9.2. Direct Buffer Lifecycle

A direct buffer needs a clear lifecycle:
- Allocate or borrow from a pool.
- Use within the owning operation.
- Do not let views/duplicates/slices escape the lease.
- Return to the pool or drop references upon completion.
- Zero sensitive data if policy requires.
- Track total capacity and retained buffer counts.

`clear()` only resets position/limit; it does not zero bytes and does not free direct memory. Dropping references also does not guarantee immediate native memory reclamation; timing depends on GC/cleaners/JVM implementation.

### 9.3. `ByteBuffer` Views and Shared Backing Storage

`slice()`, `duplicate()`, and read-only views typically share backing storage with the original buffer. If the original buffer is returned to a pool while a view remains in use, a new borrower can overwrite data the old view is still reading.

The lease must outlive all consumers/views. If independent long-lived data is needed, copy into memory owned by the consumer.

## 10. Distinguishing Direct Buffers from Other Native Allocations

Common sources of native memory:
- `DirectByteBuffer` from `allocateDirect()`.
- Netty pooled/unpooled allocators.
- JNI `malloc`/`new`.
- `Unsafe` or Foreign Memory API.
- Memory-mapped files.
- TLS/compression/database native libraries.
- Thread stacks and JVM runtime structures.

Not every source is bounded by `MaxDirectMemorySize`, and not every source appears completely in `BufferPoolMXBean`.

If direct buffer metrics are flat while RSS rises, inspect NMT, native allocators, `mmap`, JNI, and cgroup file memory. If NMT cannot account for all RSS, check native libraries and the OS.

## 11. Total Container Memory Budget

The container memory limit applies to the cgroup, not only the Java heap. A budget must include:
- Heap max/committed.
- Thread stacks.
- Metaspace and compressed class space.
- Code cache.
- Direct memory.
- GC/JIT/JVM native structures.
- JNI/native libraries and allocator fragmentation.
- Mapped files, file cache, and kernel memory charges.
- Sidecars or other processes if inside the same cgroup.
- Safety margin for bursts and shutdown.

Do not set `-Xmx` equal to the container memory limit. If the heap consumes the entire limit, the JVM has no room left for thread stacks, direct buffers, metaspace, and native runtime overhead.

### 11.1. Example 2 GiB Budget

The following table is only an initial planning example for a service; replace numbers with measurements from your workload and exact cgroup accounting:

| Item | Illustrative budget |
|---|---:|
| Java heap max (`-Xmx`) | 900 MiB |
| Direct buffer cap | 192 MiB |
| Metaspace cap | 160 MiB |
| Code cache reserve | 96 MiB |
| Thread stack planning envelope | 256 MiB |
| GC/JIT/JVM/JNI/native library/allocator headroom | 240 MiB |
| OS/file cache/safety margin | 204 MiB |
| **Total** | **2,048 MiB** |

For example, the 256 MiB stack envelope may correspond to 256 platform threads at `-Xss1m` as a rough reservation figure. Actual committed/RSS usage may differ. Reserved regions also do not necessarily add directly to cgroup `memory.current`; this table serves as a conservative envelope so nothing is left unbudgeted.

If the service needs more threads or direct buffers, take that capacity from another budget item or increase the container limit in a controlled manner. Do not max out every cap and expect all subsystems to hit peak simultaneously without headroom.

### 11.2. Per-Replica and Fleet Budgets

If each pod has a 2 GiB memory limit and 30 pods are deployed, the fleet can require up to 60 GiB of cgroup memory, excluding sidecars/daemons and platform components. Downstream connections/threads also scale with replica count.

Capacity planning must examine both per-container and fleet-wide totals. Scaling out does not reduce total system memory or connection demand.

## 12. Cgroup Memory and Container Awareness

In Linux containers, cgroups constrain process group resources. With cgroup v2, common files include:
- `memory.max`: hard memory limit of the cgroup.
- `memory.current`: memory currently charged.
- `memory.high`: pressure/throttling/reclaim threshold before the hard limit.
- `memory.events`: events such as `high`, `max`, `oom`, and `oom_kill`.
- `memory.stat`: breakdown of anonymous, file, and certain memory types.
- `pids.max` and `pids.current`: limit/count of processes and threads accounted in the cgroup.

Actual paths depend on mount namespaces, cgroup drivers, and container runtimes. In cgroup v1, file names and semantics differ.

### 12.1. JVM Container Support

Modern JVMs can detect container limits when container support is enabled. HotSpot can use memory/CPU limits to compute ergonomic defaults such as heap sizing or processor count.

Do not assume every JDK vendor/build behaves identically. Confirm:
- JDK version and vendor.
- Container support flags/diagnostic output.
- `Runtime.getRuntime().maxMemory()` or `-XshowSettings:system`.
- Actual cgroup memory/PID limits.
- Whether heap flags override ergonomic defaults.

The JVM detecting a memory limit does not mean it automatically budgets every native subsystem properly.

### 12.2. `MaxRAMPercentage` and Heap Sizing

`-XX:MaxRAMPercentage` can set maximum heap as a percentage of memory detected by the JVM. This remains a heap target, not a percentage for the entire JVM process.

Example:

    -XX:MaxRAMPercentage=50

If a container has 2 GiB, max heap may be computed around 1 GiB per JVM rules and other constraints. The remainder must still suffice for native memory, stacks, metaspace, code cache, direct buffers, and OS charges.

Measure actual max heap after JVM startup; do not infer it from the container limit while ignoring ergonomics and other flags.

## 13. Native Memory Tracking (NMT)

Native Memory Tracking is a HotSpot feature to track certain JVM-managed native memory categories. Enable at JVM startup:

    -XX:NativeMemoryTracking=summary

Or at a more detailed level:

    -XX:NativeMemoryTracking=detail

NMT carries memory/CPU overhead and does not cover every native allocation made by external libraries. Choose the appropriate level for diagnostic environments; verify overhead before leaving it permanently enabled on latency-sensitive workloads.

### 13.1. Reading the Summary

Use:

    jcmd <pid> VM.native_memory summary scale=MB

This shows reserved/committed by category such as Java Heap, Class, Thread, Code, GC, Compiler, Internal, Symbol, and others depending on the JVM.

NMT summary shows which category grew; it does not always pinpoint the exact object or call site.

### 13.2. Baseline and Diff

After warm-up, take a baseline:

    jcmd <pid> VM.native_memory baseline

After a load interval or redeploy:

    jcmd <pid> VM.native_memory summary.diff scale=MB

Comparing diffs helps catch abnormal growth in Thread, Class, Code, GC, or Internal.

Run the same workload and lifecycle phase for meaningful comparisons. If the baseline is taken before warm-up, normal JIT/class loading can look like a leak.

### 13.3. NMT Does Not Explain All RSS

NMT tracks allocations along paths instrumented by HotSpot. Native libraries calling `malloc`, memory mapping, or custom allocators directly may not show up fully. If RSS/cgroup usage grows while NMT stays flat, check:
- JNI/native libraries.
- Netty or third-party allocators.
- `mmap` and mapped files.
- `libc` arenas/fragmentation.
- File cache/kernel charges.
- Shared memory and sidecars in the same cgroup.

## 14. Common Diagnostic Commands

Useful HotSpot/JDK commands:

    jcmd <pid> VM.native_memory summary scale=MB
    jcmd <pid> VM.native_memory baseline
    jcmd <pid> VM.native_memory summary.diff scale=MB
    jcmd <pid> Thread.print
    jcmd <pid> Compiler.codecache
    jcmd <pid> VM.classloader_stats
    jcmd <pid> GC.class_histogram

Commands may vary by JDK vendor/version and attach permissions. Running inside containers or namespaces may require the exact PID, user, and attach permissions.

Cross-check with the OS:
- `/proc/<pid>/status`: `VmRSS`, `VmSize`, `Threads`.
- `/proc/<pid>/smaps_rollup`: RSS/PSS and breakdown if permitted.
- `/sys/fs/cgroup/memory.current`, `memory.max`, `memory.stat`, `memory.events`.
- `/sys/fs/cgroup/pids.current`, `pids.max`.

Do not run heap histograms or detailed diagnostics excessively in production without evaluating overhead.

## 15. Symptom-Based Diagnosis

| Symptom | Region to check | Signals/clues |
|---|---|---|
| `unable to create native thread` | Thread stack, PID limit, native memory | Thread count, `pids.current`, NMT Thread |
| `OutOfMemoryError: Metaspace` | Metaspace/class loader | Metaspace used, class count, loader retention |
| Code cache full / compilation warning | Code cache/JIT | Used/free code cache, compiler activity |
| `OutOfMemoryError: Direct buffer memory` | Direct memory | `BufferPoolMXBean`, direct cap, buffer lifecycle |
| Heap has room yet container `OOMKilled` | Native/off-heap/cgroup | RSS, `memory.current`, NMT, `memory.stat` |
| RSS rises while NMT stays flat | Native library/`mmap`/file cache | `smaps`, allocators, JNI, and cgroup stats |
| Thread count rises after each deploy | Thread/classloader lifecycle | Thread dump, context classloader, executor shutdown |
| Direct memory rises under load and does not drop | Buffer retention/pool | Pool metrics, lease leaks, stale views, cleaner lifecycle |

Do not conclude a leak from a single snapshot. Collect a post-warm-up baseline, track trends under identical workloads, and check whether memory returns to a plateau after load subsides.

## 16. Thread Stack Budgets and Controlling Thread Growth

Initial estimate:

    stack reservation envelope ≈ platform thread count × -Xss

This is a capacity planning calculation, not an exact RSS forecast. Some threads commit less stack than reserved; native calls and deep call stacks can increase committed size.

Control thread growth via:
- Thread pools with maximum sizes.
- Bounded queues and rejection policies.
- Avoiding creating a new thread per request.
- Bounding concurrency per dependency.
- Shutting down executors when components stop.
- Avoiding thread leaks from timers, listeners, drivers, and redeploys.
- Using virtual threads when workloads fit, while still bounding downstream resources.

If thread count keeps rising, inspect thread names, stack traces, and owners. Do not merely shrink `-Xss` to hide a thread leak.

## 17. Metaspace Budgets and Class Unloading

To budget metaspace:
- Measure class count and Metaspace used/committed after warm-up.
- Measure growth when loading new modules/plugins/tenants.
- Verify class unloading after redeploy or plugin unload.
- Bound class generation and proxy caches.
- Clean up `ThreadLocal`, thread context class loaders, and listeners.
- Set `MaxMetaspaceSize` with headroom for peak class loading.
- Monitor compressed class space if compressed class pointers are enabled.

If the application uses plugins or hot reload, test across multiple load/unload cycles. A single clean startup will not uncover a classloader leak that surfaces after 20 redeploys.

## 18. Code Cache Budgets and JIT Warm-Up

Code cache must accommodate JIT-compiled methods and runtime stubs. Different workloads have different hot method counts; frameworks/proxy generation and agents also affect it.

Monitor code cache after warm-up and during peak workloads. If the code cache fills:
- Identify which pool/segment filled if exposed by the JVM.
- Check compilation logs/JFR.
- Check compiled and deoptimized method counts.
- Verify whether agents/instrumentation generate excessive compiled code.
- Adjust `ReservedCodeCacheSize` after measuring, rather than raising indefinitely.

Enlarging the code cache increases compilation headroom yet shrinks the budget available for other native subsystems.

## 19. Direct Memory Budgets and Pool Ownership

Setting a direct memory cap is only one layer of defense. Applications still need pool/allocator budgets covering:
- Maximum pooled bytes.
- Maximum buffer capacity.
- Maximum concurrent leases.
- Maximum retained idle bytes.
- Maximum payload size.
- Allocation rate and reuse rate.
- Timeout/lease duration.
- Shutdown cleanup.

When returning buffers:
- Confirm the operation and all views have finished.
- Reset state per contract.
- Zero sensitive data if needed.
- Hold no stale references.
- Discard damaged buffers or those exceeding retention budgets.
- Track active/idle bytes and lease age.

Do not let a pool retain every buffer ever allocated. Idle pools need maximum bytes/entries and eviction policies.

## 20. Example JVM Configuration in a Container

An illustrative configuration for a 2 GiB container:

    java \
      -Xms512m \
      -Xmx900m \
      -Xss1m \
      -XX:MaxMetaspaceSize=160m \
      -XX:ReservedCodeCacheSize=96m \
      -XX:MaxDirectMemorySize=192m \
      -XX:NativeMemoryTracking=summary \
      -jar app.jar

This is not a default configuration to copy blindly into production. Adjust values according to:
- Platform thread count and stack depth.
- Class/framework/agent counts.
- Post-warm-up code cache usage.
- Direct buffer peaks and pool retention.
- JNI/native library allocations.
- GC collector and native overhead.
- Cgroup memory limit and safety margin.

If the container limit changes, recalculate the entire budget. A fixed `-Xmx` may overlook smaller container limits in other environments.

### 20.1. Post-Startup Verification

Verify:
- The JVM accurately detects the container memory limit.
- Actual max heap matches expectations.
- NMT categories sit at reasonable baselines.
- Thread count stays within PID/thread budgets.
- Metaspace and code cache have headroom.
- Direct buffer pools stay within caps.
- `memory.current` maintains safety margin below `memory.max`.
- No OOM events or PID limit events occur.

## 21. Testing Capacity and Failure Boundaries

Tests should include:
- Increasing platform threads to design limits and measuring RSS/stack/native memory.
- Triggering thread bursts to verify `unable to create native thread` handling and alerts.
- Loading/unloading classloaders across multiple cycles to confirm metaspace plateaus.
- Generating dynamic classes/proxies under peak load.
- Warming up JIT and monitoring code cache usage.
- Allocating direct buffers up to budget and confirming bounded allocation.
- Returning/reusing buffers and checking leases, stale views, and zeroization.
- Comparing heap usage, NMT, RSS, and cgroup memory.
- Simulating JNI/native allocations or `mmap` to identify what NMT misses.
- Restarting containers and confirming post-startup memory baselines.
- Running stress tests under real memory limits, not only large hosts.
- Monitoring `memory.events`, OOM kills, and PID limits throughout tests.

Tests must include both steady state and bursts; measure after warm-up and after load drops. Do not treat a single forced GC as proof that a memory leak is fixed.

## 22. Investigation Procedure When Containers Approach OOM

When `memory.current` nears `memory.max`:

1. Confirm the exact cgroup/container and memory limit.
2. Inspect `memory.events`, `memory.stat`, and `memory.current` trends.
3. Read heap used/committed/max.
4. Read NMT summary and diff if enabled.
5. Check thread count, stack settings, and `pids.current`.
6. Check Metaspace, class counts, and classloader retention.
7. Check code cache used/free.
8. Check direct buffer pools and allocator metrics.
9. Cross-check RSS/PSS, `mmap`, JNI/native libraries, and file cache.
10. Determine whether the subsystem grows over time or scales with load.
11. Apply appropriate caps: thread pools, direct pools, metaspace/code cache caps, or payload budgets.
12. Preserve safety margin and monitor after traffic returns to normal.

If a process is `OOMKilled` before the JVM writes a heap dump or logs, rely on cgroup events, container runtime metrics, previously collected NMT/logs, and appropriate core/diagnostic data. Do not wait for an OOM to turn on basic observability.

## 23. Common Mistakes

1. Setting `-Xmx` equal to the entire container memory limit.
2. Treating the heap as all of the JVM's memory.
3. Summing reserved memory as if all of it were resident.
4. Ignoring thread stacks when spawning many platform threads.
5. Shrinking `-Xss` too far and triggering `StackOverflowError`.
6. Counting only application threads while ignoring JVM/GC/JIT/driver threads.
7. Assuming virtual threads consume no memory or need no concurrency caps.
8. Raising `MaxMetaspaceSize` to mask a classloader leak.
9. Confusing metaspace with code cache.
10. Setting code cache too low and starving JIT of space.
11. Thinking `MaxDirectMemorySize` caps all native allocations.
12. Thinking `clear()` frees or zeroes direct buffers.
13. Letting `slice`/`duplicate` escape buffer leases.
14. Looking only at heap histograms when RSS rises.
15. Assuming NMT covers all JNI/native library allocations.
16. Failing to monitor cgroup memory and PID limits.
17. Failing to budget memory for file cache/kernel/sidecars.
18. Testing only on hosts rather than under real container limits.
19. Setting per-replica caps while forgetting fleet totals.
20. Failing to save a post-warm-up NMT baseline for comparison.

## 24. Design and Operations Checklist

Before deploying a JVM in containers, verify:

- Heap max is lower than the container memory limit and leaves native headroom.
- Thread stack budget is calculated from platform thread count and `-Xss`.
- OS PID/thread limits are checked alongside JVM thread counts.
- Virtual threads are budgeted by heap/context and carrier threads, not confused with OS threads.
- Metaspace has a baseline, headroom, and an appropriate `MaxMetaspaceSize`.
- Classloader unloading is tested across redeploy/plugin lifecycles.
- Compressed class space is understood per JVM version/flags.
- Code cache suffices for JIT workloads and has used/free metrics.
- Direct memory has a cap and dedicated allocator/pool budgets.
- JNI, `Unsafe`, FFM, `mmap`, and native libraries are accounted outside direct buffer caps.
- Reserved/committed/used/RSS/cgroup usage are not conflated.
- NMT is enabled at an appropriate level when diagnostics are needed.
- `jcmd`, thread dumps, and cgroup metrics can be collected inside containers.
- `memory.current`, `memory.max`, `memory.events`, and `pids.current` are monitored.
- Safety margin exists for native allocations, file cache, and bursts.
- Capacity is calculated per replica and across the fleet.
- Stress tests run under production-like memory/PID limits.
- Alerts fire before hitting OOM/PID exhaustion.

Thread stacks, metaspace, code cache, and direct memory all sit outside the Java heap yet compete for the same process/container budget. `-Xmx` does not constrain them; each region needs its own cap, metric, and lifecycle. Reserve native headroom, monitor NMT alongside RSS/cgroups, bound threads and buffer pools, check classloader/JIT growth, and stress test under real container limits to avoid scenarios where the heap has free space yet the process is OOM-killed.
