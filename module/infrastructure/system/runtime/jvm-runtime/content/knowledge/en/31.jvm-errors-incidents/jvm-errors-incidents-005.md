# Insufficient Direct Memory, Native Memory, or Thread Creation Capability

A JVM can encounter memory errors even when the Java heap still has ample space. The cause may lie in direct buffers, native allocations, thread stacks, Metaspace, code cache, or OS/container resource limits. Three commonly confused manifestations are:

- **Direct memory exhaustion:** the application cannot allocate additional direct buffers via NIO because it hit the direct memory limit or lacks suitable native memory.
- **Native/process memory exhaustion:** the JVM or native libraries cannot obtain more memory from the operating system, or the process/container hit its total limit.
- **Unable to create threads:** the JVM cannot create additional platform threads due to insufficient native memory/stack space or hitting OS/container thread/process limits.

These cases can occur together. For example, each platform thread requires stack and native bookkeeping; creating too many threads can exhaust process native memory. An application using many direct buffers can also hit the container memory limit even with low heap occupancy. Therefore, you cannot inspect only the heap graph and conclude sufficient memory remains.

This lesson belongs to the **JVM Errors and Incidents** chapter of the RUNTIME_JVM_RUNTIME module. The module explores JVM internals from class loading, bytecode execution, JIT, memory model, and GC to threading mechanisms and resource management; this lesson focuses on direct memory, native memory, and thread creation capability, along with distinguishing JVM limits from OS/container limits.

After this lesson, you will be able to:

- Distinguish Java heap, direct buffers, mapped buffers, and native memory.
- Identify OutOfMemoryError caused by direct buffer memory and native thread creation failures.
- Read DirectByteBuffer pool metrics using BufferPoolMXBean.
- Understand the scope and limits of MaxDirectMemorySize.
- Use Native Memory Tracking (NMT) to monitor HotSpot native memory groups.
- Distinguish native memory exhaustion from cgroup/container OOM kills.
- Investigate thread counts, stack sizes, PID limits, and OS resource limits.
- Understand the impact of platform threads and virtual threads on native resources.
- Locate direct-buffer leaks, native leaks, and thread leaks.
- Choose remediations based on evidence, then verify with metrics and workloads.

## 1. The Memory Picture of a JVM Process

The Java heap is only part of the memory footprint. A JVM process also uses multiple native memory regions managed by HotSpot, class loading, compilers, garbage collectors, threads, and native libraries.

~~~mermaid
flowchart TD
    A[JVM process memory] --> B[Java heap]
    A --> C[Native memory]
    C --> D[Metaspace]
    C --> E[JIT code cache]
    C --> F[Platform thread stacks]
    C --> G[GC and JVM internal structures]
    C --> H[Direct buffers / mapped regions]
    C --> I[JNI / native libraries / FFM]
    A --> J[OS and container accounting]
~~~

The diagram is a conceptual model. Specific categorization and accounting depend on JDK, OS, allocator, and container runtime. Some regions may be mapped or counted across multiple views such as virtual address space, committed memory, and resident set.

### 1.1. Regions to Distinguish

| Region | What it holds | Common tools/metrics |
|---|---|---|
| Java heap | Java objects and arrays. | GC logs, heap usage, heap dump. |
| Direct buffer memory | Off-heap memory used by NIO direct buffers. | BufferPoolMXBean, direct buffer metrics, MaxDirectMemorySize. |
| Mapped memory | Address ranges backed by mapped files or mapped buffer regions. | BufferPoolMXBean mapped pool, OS map/RSS metrics. |
| Metaspace | Class metadata. | Metaspace metrics, class loading/unloading, NMT. |
| Code cache | JIT-compiled code and VM code blobs. | Compiler/code cache diagnostics. |
| Thread stacks | Stacks for platform threads and native thread state. | Thread count, -Xss, OS process/thread metrics. |
| JNI/FFM/native libraries | Native allocations and memory segments. | NMT within tracked scope, native profilers, library metrics. |
| Process/container footprint | Total memory charged to the process by OS/container. | RSS, cgroup memory.current, container metrics. |

Do not sum metrics from multiple tools mechanically. For instance, direct buffer memory, mapped file pages, and RSS are calculated differently; a reserved region is not necessarily resident in RAM.

### 1.2. Reserved, Committed, and Resident

- **Reserved:** virtual address space set aside for a purpose.
- **Committed:** memory region prepared for use by the OS/JVM according to runtime mechanisms.
- **Resident (RSS):** pages currently present in RAM as reported by the OS.
- **Used:** portion treated as in use by the managing subsystem; exact meaning depends on the metric.

A large reserved address space does not mean the process is consuming that amount of physical RAM. Conversely, native allocations can drive up RSS/container usage while Java heap used stays flat.

## 2. Insufficient Direct Memory

Direct buffers are buffers whose contents reside outside the Java heap and are accessed via NIO APIs. They are useful when the I/O stack or native code can operate directly on that memory, eliminating some copy steps on suitable paths.

### 2.1. Creating a Direct Buffer

Example:

~~~java
import java.nio.ByteBuffer;

public final class DirectBufferExample {
    public static void main(String[] args) {
        ByteBuffer buffer = ByteBuffer.allocateDirect(16 * 1024 * 1024);
        buffer.putInt(42);
        buffer.flip();
        System.out.println(buffer.getInt());
    }
}
~~~

ByteBuffer.allocateDirect requests memory outside the heap. The ByteBuffer wrapper object itself is still a Java object on the heap; the buffer backing content resides in native memory managed by the JDK implementation.

Direct buffers are not automatically faster than heap buffers in every scenario. Benefit depends on the I/O path, copy count, data size, lifetime, and how the application uses buffers.

### 2.2. Signs of Direct Memory Exhaustion

A common HotSpot/NIO message looks like:

~~~text
java.lang.OutOfMemoryError: Cannot reserve ... bytes of direct buffer memory
(allocated: ..., limit: ...)
~~~

The message typically states the requested allocation, total accounted direct memory, and the direct memory limit. Exact wording depends on the JDK.

Possible causes include:

- Direct buffers stay reachable for too long.
- The application allocates new buffers faster than they are released.
- Unbounded pools or buffers not returned per lifecycle.
- Large buffers or burst allocations exceeding the limit.
- Multiple subsystems concurrently using direct buffers.
- Direct memory cap set lower than valid demand.
- Process already facing native memory pressure even though the direct pool has not reached its cap.

### 2.3. MaxDirectMemorySize

HotSpot supports the option:

~~~bash
java -XX:MaxDirectMemorySize=512m -jar app.jar
~~~

The 512 MiB value is only an example, not a default recommendation. This option caps direct-buffer allocations managed through the corresponding NIO mechanism; it does not cap all native allocations from JNI, native libraries, or every off-heap region.

If unspecified, the default value is determined by the runtime and may depend on JDK/implementation. Do not assume the direct-memory limit always equals Xmx across all vendors/versions. Check flags/runtime diagnostics and measure the actual Direct buffer pool.

Increasing MaxDirectMemorySize does not pre-allocate the entire region upfront, but it allows the process to consume more native memory when workload demands it. Evaluate alongside heap, Metaspace, code cache, thread stacks, native libraries, and the container memory limit.

### 2.4. Direct Memory Cap and Native Memory Exhaustion Differ

There are two scenarios:

1. The direct buffer pool hits MaxDirectMemorySize while the OS/container still has memory. NIO may reject allocations because the cap is reached.
2. The process/container runs out of native memory or cannot allocate a suitable region before the direct buffer cap is reached. Errors may appear in native allocations or thread creation even while the direct pool remains below its limit.

Always inspect both direct buffer pool metrics and process/container memory.

## 3. Monitoring Direct and Mapped Buffers

The JDK provides BufferPoolMXBean to read the counts and sizes of buffer pools exposed by the runtime.

### 3.1. Reading BufferPoolMXBean

~~~java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

public final class BufferPoolReport {
    public static void main(String[] args) {
        for (BufferPoolMXBean pool :
                ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
            System.out.printf(
                    "pool=%s count=%d memoryUsed=%d totalCapacity=%d%n",
                    pool.getName(),
                    pool.getCount(),
                    pool.getMemoryUsed(),
                    pool.getTotalCapacity());
        }
    }
}
~~~

Pools are commonly named direct and mapped, though names/details may vary by JDK. Check actual output.

Fields:

- getCount(): number of buffers in the pool as reported by the runtime.
- getMemoryUsed(): estimated memory currently used by the pool.
- getTotalCapacity(): total capacity of buffers in the pool.

Memory used and total capacity may differ due to alignment, page rounding, or implementation accounting. Do not assume the two values must be equal.

### 3.2. Exporting Metrics

Corresponding metrics can be exported:

- direct buffer count.
- direct buffer memory used.
- direct buffer total capacity.
- mapped buffer count.
- mapped memory used/capacity if exposed by the runtime.

Tag metrics with service instance, JVM start time, and workload. Track trends, peaks, and growth rates rather than inspecting a single snapshot.

### 3.3. Distinguishing Direct from Mapped

Direct buffers are typically created via ByteBuffer.allocateDirect. MappedByteBuffer is typically backed by a file region mapped into address space.

Mapped memory can increase virtual mappings and resident file-backed pages differently from direct buffer allocations. Do not assume MaxDirectMemorySize controls all mapped regions or that the mapped pool and direct pool share identical semantics.

Inspect BufferPoolMXBean, OS mappings, file descriptor usage, and the specific APIs used.

## 4. Direct Buffer Lifecycle and Memory Leaks

Direct buffers are not reclaimed in the exact same way as ordinary heap objects. The Java wrapper may become unreachable first, and only afterward does the runtime's cleanup/cleaner mechanism free the native region. Reclamation timing is not guaranteed immediately when a method returns.

### 4.1. Holding References Too Long

Example of an unbounded pool/cache retaining buffers:

~~~java
final class BufferRegistry {
    private static final List<ByteBuffer> BUFFERS = new ArrayList<>();

    static void retain(ByteBuffer buffer) {
        BUFFERS.add(buffer);
    }
}
~~~

If buffers remain inside a static collection, GC cannot consider the wrappers unreachable and the native regions remain held.

### 4.2. Pools Must Have Bounds and Ownership

A buffer pool must define:

- Maximum capacity and bucket sizes.
- Who owns a buffer at any point in time.
- When buffers are returned.
- Whether position/limit/contents are reset.
- How to handle consumers holding buffers too long.
- Behavior when the pool is exhausted: wait, reject, allocate temporarily, or apply backpressure.
- How to release the pool on service shutdown.

An unbounded pool merely converts allocation churn into retention growth.

### 4.3. Do Not Rely on System.gc()

System.gc() is only a hint asking the JVM to consider collection; it is not an API for immediate direct buffer deallocation and should not be used as a lifecycle mechanism.

Do not use reflection or internal JDK Unsafe cleaner APIs to force-free buffers in normal application code. Those approaches may be unsupported and easily cause use-after-free bugs if a buffer is still in use.

### 4.4. Explicit Native Memory Management

If the application manages native memory directly, prefer APIs with clear ownership/lifetimes:

- JNI code must follow symmetric allocate and free rules.
- Native resources must be closed/released by the proper owner.
- Foreign Function & Memory API on supported JDKs provides Arena/MemorySegment to scope lifetimes.
- File mappings require explicit lifecycles and mapping count limits.

Do not let native addresses escape their managed scope.

## 5. Native Memory Beyond Direct Buffers

Native memory is broader than direct memory. A JVM process can use native memory for:

- Metaspace and class metadata.
- JIT code cache.
- Thread stacks.
- GC data structures and internal runtime structures.
- Direct/mapped buffers.
- JNI/native libraries.
- Compression, cryptography, database drivers, and networking libraries.
- Foreign memory segments.
- Native allocators or memory-mapped regions created by the application.

Some allocations are tracked by HotSpot, while others are managed by native libraries or the OS. Therefore, no single metric covers every native allocation completely.

### 5.1. Signs of Native Memory Pressure

- RSS/process memory rises while heap used stays stable.
- Container memory.current approaches memory.max.
- Native allocations fail.
- Creating new threads fails.
- Process is terminated by the kernel/container OOM killer.
- Direct buffer pool does not grow proportionally with process memory growth.
- NMT shows a HotSpot native memory group growing over time.

These signs must be cross-checked. For example, RSS can rise from file-backed mapped pages or page cache; not every RSS increase is a native leak.

### 5.2. Free Java Heap Does Not Prove the Process Has Memory

Suppose:

- Xmx = 4 GiB.
- Heap used = 1.5 GiB.
- Direct buffers = 1 GiB.
- Thread stacks and native runtime = 1.5 GiB.
- Native libraries/mapped pages = 1.5 GiB.

Total process/container footprint can exceed 5 GiB even though the heap has over 2 GiB of capacity left. Numbers are illustrative only; actual accounting cannot be summed naively due to reserved/committed/RSS differences and page sharing.

### 5.3. Container Memory Limits

In containers, the kernel can limit total cgroup memory. The JVM may fail native allocations even before the heap reaches Xmx. If the limit is exceeded, the kernel/container runtime may kill the process instead of the JVM throwing a Java OutOfMemoryError with a stack trace.

With cgroup v2, commonly inspected files include:

- memory.current: memory currently charged to the cgroup.
- memory.max: memory limit.
- memory.events: counts of various memory events, including OOM-related counters.
- pids.current: current tasks/threads in the cgroup.
- pids.max: tasks/threads limit.

Mount paths and read permissions depend on container/runtime. Cgroup v1 uses different controller files.

## 6. Native Memory Tracking (NMT)

Native Memory Tracking is a HotSpot mechanism that tracks several native memory categories managed by the JVM. NMT is useful for seeing trends and which groups grow; it is not a tool that measures every native allocation in the process.

### 6.1. Enabling NMT at Startup

NMT must be enabled when the JVM starts:

~~~bash
java -XX:NativeMemoryTracking=summary -jar app.jar
~~~

Or at a more detailed level:

~~~bash
java -XX:NativeMemoryTracking=detail -jar app.jar
~~~

Detail generally incurs higher overhead than summary. Choose the level based on need and evaluate in an appropriate environment.

You cannot retroactively enable full NMT on an already-running JVM that was not started with this flag.

### 6.2. Viewing the Summary

~~~bash
jcmd <pid> VM.native_memory summary scale=MB
~~~

Output may contain reserved/committed values across categories such as Java Heap, Class, Thread, Code, GC, Compiler, Internal, and Other depending on the runtime.

Read according to:

- Reserved: address space set aside.
- Committed: committed region.
- Differences across measurements.
- Categories growing abnormally over time.

### 6.3. Taking a Baseline and Diff

~~~bash
jcmd <pid> VM.native_memory baseline
~~~

After a workload interval:

~~~bash
jcmd <pid> VM.native_memory summary.diff scale=MB
~~~

Diff helps identify which memory categories grew between two points in time. Ensure workload and measurement duration are recorded for interpretation.

### 6.4. Detail Mode

If NMT detail was enabled at startup:

~~~bash
jcmd <pid> VM.native_memory detail
~~~

Detail can provide call-site information for allocations tracked by HotSpot. Output is large and overhead is higher; use selectively.

### 6.5. Limitations of NMT

NMT does not fully track:

- All third-party malloc/free calls.
- Native allocations from libraries not integrated with HotSpot tracking.
- All memory-mapped/file-backed regions in a way attributable to a Java owner.
- Complete kernel/container accounting.

Nor does NMT replace direct BufferPoolMXBean metrics or OS process memory metrics. If RSS grows while NMT does not explain it, investigate native libraries, JNI, mapped regions, and the OS.

## 7. Investigating Process/Container Memory on Linux

The following commands are Linux examples. Read permissions, cgroup layouts, and distros may differ.

### 7.1. Checking Process Memory and Thread Count

~~~bash
cat /proc/<pid>/status
~~~

Notable fields:

- VmSize: virtual memory size.
- VmRSS: resident set size.
- VmData: data segment as reported by the kernel.
- Threads: number of threads in the process.

You can also inspect:

~~~bash
ps -o pid,nlwp,rss,vsz,comm -p <pid>
~~~

NLWP is the number of lightweight processes/threads of the process according to ps.

### 7.2. Checking Process Limits

~~~bash
cat /proc/<pid>/limits
~~~

Check limits related to process/task count, address space, open files, and stack depending on system. Values from the current shell do not necessarily reflect limits of an already-running process; read /proc/<pid>/limits to inspect the specific process.

### 7.3. Checking Cgroup Memory

On cgroup v2, identify the process's cgroup from /proc/<pid>/cgroup, then read the files in the corresponding directory:

~~~bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
~~~

The example paths sit at the cgroup root; containers may have nested cgroup directories. Read the exact path indicated by the process's cgroup membership.

### 7.4. Checking Cgroup PID Limit

~~~bash
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max
~~~

If pids.current nears pids.max, creating new platform threads can fail even when ample memory remains. The cgroup PID controller counts tasks, which typically includes threads.

### 7.5. Checking Kernel/Container OOM

Check container status/events and kernel logs if permitted:

~~~bash
dmesg -T | grep -i -E 'oom|killed process'
~~~

In Kubernetes, inspect pod/container last state and reasons such as OOMKilled along with exit code. Exit 137 usually indicates the process received SIGKILL, though it does not by itself prove OOM; correlate cgroup events and node/kernel evidence.

## 8. Unable to Create Platform Threads

Platform threads in Java typically correspond to OS threads. The JVM must ask the OS to create a native thread and prepare stack/runtime state.

### 8.1. Common Error Message

An error may appear as:

~~~text
java.lang.OutOfMemoryError: unable to create native thread:
possibly out of memory or process/resource limits reached
~~~

This message does not mean only physical RAM is exhausted. The OS can reject thread creation because:

- The process/user hit thread/process limits.
- Cgroup pids.max was reached.
- systemd TasksMax or container PID limit was reached.
- Native memory or address space is insufficient for stacks and thread structures.
- The OS/kernel lacks suitable resources.
- Thread count grew without bounds.

### 8.2. Thread Stack and -Xss

Each platform thread has its own stack. Common option:

~~~bash
java -Xss512k -jar app.jar
~~~

512 KiB is only an example. Stack size affects address space/commit memory and call depth capacity. Actual stacks may be reserved/committed in OS/JVM-dependent ways.

Reducing -Xss can allow creating more threads in some cases, but too small a stack can cause StackOverflowError in code with deep recursion, large call chains, or native/JNI frames. Change only after measuring and testing real workloads.

### 8.3. Uncontrolled Thread Count Growth

Common causes:

- Creating a new Thread per request without limits.
- Executors creating unbounded threads or using unbounded queues.
- Threads blocked on long blocking I/O.
- Scheduled tasks or retries spawning more workers.
- Thread leaks from missing lifecycle shutdowns.
- Each tenant/plugin creating its own un-quotaed executor.

Thread leaks raise native stack memory, increase scheduling overhead, and eventually cause the OS to reject new threads.

### 8.4. Thread Dumps for Investigation

Capture a thread dump:

~~~bash
jcmd <pid> Thread.print -l
~~~

Or:

~~~bash
jstack -l <pid>
~~~

Depending on JDK and environment, jcmd is usually convenient. Count threads by name/pool prefix and group stack traces to find:

- Many threads waiting on the same queue or socket.
- Worker threads blocked for a long time.
- Threads belonging to executors that should have stopped.
- Many threads with the same call path being repeatedly created.
- Threads making no progress across multiple dumps.

A single dump is a snapshot. Take several dumps a few seconds apart during an incident to see which threads progress and which threads accumulate.

## 9. OS and Container Limits for Threads

### 9.1. Linux RLIMIT_NPROC

On Linux, RLIMIT_NPROC limits the number of processes/tasks per real user ID; threads are also counted as tasks in this context. Values can be configured via PAM, service managers, or shell limits.

Check:

~~~bash
ulimit -u
cat /proc/<pid>/limits
~~~

Shell values do not necessarily reflect the service process's limits if the service is launched by systemd/container runtime with different configurations.

### 9.2. systemd TasksMax

Services running under systemd may have task counts capped by TasksMax. Check the unit configuration and corresponding cgroup. Raise the limit only when the node has capacity and thread counts are bounded.

### 9.3. cgroup pids Controller

In containers, pids.max may be lower than host-wide limits. When reached, clone/thread creation can fail even when the host has plenty of RAM.

### 9.4. Windows and Other OSes

Windows does not use Linux cgroup/PID file layouts. Use Task Manager, Process Explorer, Performance Monitor, or system tools to observe thread count, commit charge, virtual memory, and process limits. Correlate JVM errors with OS event logs.

Do not apply Linux commands to Windows or assume all OSes share the same thread limits.

## 10. Platform Threads and Virtual Threads

Virtual threads (official feature in Java 21+) represent many concurrent tasks without requiring one OS thread per task. The JVM scheduler executes virtual threads on a set of carrier platform threads.

### 10.1. Virtual Threads Reduce One Type of Pressure

For supported blocking operations, a virtual thread can unmount from its carrier while waiting, allowing the carrier to run another virtual thread. This helps scale I/O-bound workloads without creating a matching number of platform threads.

### 10.2. Virtual Threads Do Not Eliminate All Limits

- Carrier threads are still OS threads.
- Database connections, HTTP connection pools, file descriptors, and downstream concurrency remain finite.
- Native calls or pinning scenarios can hold carriers in certain JDKs/operations.
- CPU-bound tasks still require CPU capacity.
- Native libraries may create their own threads.
- Too many in-flight tasks still consume heap, buffers, and request state.

Virtual threads reduce platform-thread-per-task cost; they do not make native memory or downstream capacity infinite.

### 10.3. Using Semaphores to Limit Dependency Concurrency

Example limiting concurrent operations to a dependency:

~~~java
import java.util.concurrent.Semaphore;

public final class RemoteGate {
    private final Semaphore permits = new Semaphore(40);

    public Result callRemote(Request request) throws InterruptedException {
        permits.acquire();
        try {
            return invokeRemote(request);
        } finally {
            permits.release();
        }
    }

    private Result invokeRemote(Request request) {
        return new Result();
    }
}
~~~

Real applications need appropriate timeouts/deadlines and cancellation added to this example. A Semaphore limits dependency concurrency; it does not manage thread pools or memory lifecycles.

### 10.4. Do Not Pool Virtual Threads Just for Reuse

Virtual-thread-per-task executors are a common pattern. Instead of limiting virtual thread count via pool size, bound genuinely scarce resources using semaphores, connection pools, or bulkheads. For CPU-intensive work, bound parallelism to CPU capacity.

## 11. Distinguishing Error Types by Symptom

| Symptom | Primary possibility | Evidence to collect |
|---|---|---|
| Cannot reserve direct buffer memory | Direct buffer cap or native allocation pressure | Direct BufferPoolMXBean, MaxDirectMemorySize, process/cgroup memory. |
| unable to create native thread | OS thread/PID limit or native memory/stack shortage | Thread count, pids.current/max, process limits, NMT, RSS. |
| Process OOMKilled with no Java OOME | Container/kernel memory limit | memory.events, pod/container state, kernel logs, RSS. |
| RSS rises while heap used is stable | Native/mapped/direct/thread/library memory | NMT diff, buffer pools, thread count, OS mappings. |
| Direct pool grows continuously | Buffer retention/leak or workload growth | BufferPoolMXBean trends, allocation paths, pool lifecycle. |
| Metaspace OOME | Class metadata/classloader retention | Metaspace stats, class loading/unloading, heap/classloader evidence. |
| Heap OOME | Java object retention/allocation | GC logs, heap dump, dominator tree. |

### 11.1. Direct Buffer OOME While Process Still Has Memory

If the DirectByteBuffer pool hit MaxDirectMemorySize, increasing Xmx will not help. Identify buffer lifecycles and the direct cap. If a valid workload requires more, evaluate raising the cap alongside the container memory budget.

### 11.2. Thread Creation Failure While Heap Has Free Space

Count platform threads, check pids.max, RLIMIT_NPROC, TasksMax, and stack/native memory. Free heap does not indicate whether the OS can still create threads.

### 11.3. Container OOMKilled Without JVM Logging OOME

The kernel can kill the process before the JVM has a chance to create an exception or flush logs. Check container status, memory.events, and node logs; compare memory.current against memory.max.

## 12. Native Memory Tracking and OS Metrics Do Not Replace Each Other

NMT helps track certain allocations managed by HotSpot. OS/cgroup metrics reflect memory under OS accounting. BufferPoolMXBean reflects buffer pools exposed by the JVM.

These three perspectives complement one another:

| Question | Evidence source |
|---|---|
| Is the direct buffer pool growing? | BufferPoolMXBean direct/mapped. |
| Which HotSpot native memory group is growing? | NMT summary/detail/diff. |
| How much are process RSS/virtual size growing? | /proc, OS process metrics. |
| Is the container near its memory limit? | cgroup memory.current/max/events. |
| Is thread count rising? | Thread dump, /proc status, OS process tools. |
| Has the cgroup PID limit been reached? | pids.current/max. |
| Which native library allocation is growing? | Native profiler/library instrumentation; NMT may not cover it. |

If OS RSS rises while NMT does not increase proportionally, that does not prove NMT is wrong; allocations may fall outside HotSpot's tracking scope.

## 13. Incident Investigation Workflow

1. **Record exact error:** full OOME message, stack trace, timestamp, and JVM exit status.
2. **Identify affected region:** direct buffer, native memory, thread creation, heap, or Metaspace.
3. **Record runtime details:** JDK vendor/version, startup flags, OS/container, and resource limits.
4. **Read heap metrics:** heap used/committed/max and GC logs to rule out or confirm heap pressure.
5. **Read direct pools:** count, memoryUsed, and totalCapacity for direct/mapped.
6. **Read NMT:** summary and diff if NMT was enabled.
7. **Read process/container:** RSS, virtual size, memory.current/max/events.
8. **Read thread/PID:** thread count, thread dumps, pids.current/max, process limits.
9. **Establish trends:** compare baseline with failure time; locate continuously growing categories or bursts.
10. **Identify owner/lifecycle:** who creates buffers/threads/native allocations and who is responsible for releasing/shutting them down?
11. **Test one targeted change:** cap concurrency, fix releases, raise caps with justification, or adjust OS/container limits.
12. **Run extended load tests:** observe memory/thread counts across multiple workload cycles.
13. **Confirm recovery:** error disappears, resource usage stabilizes, and process retains headroom.

## 14. Remediation by Root Cause

| Root cause | Remediation direction | What to verify |
|---|---|---|
| Direct buffers retained too long | Fix ownership/reference lifecycle; bound caches/pools. | Direct pool usage drops or stabilizes after workload. |
| Direct cap below demand | Recalculate MaxDirectMemorySize and total memory budget. | Does not exceed container limit; direct OOME does not recur. |
| Unbounded buffer pool | Bounded pool, backpressure, eviction, and close lifecycle. | Capacity/pending wait is bounded. |
| JNI/native leak | Audit allocate/free, native library versions, and ownership. | Native profiler/NMT/OS trends stabilize. |
| FFM segments not closed | Use Arena/scope and try-with-resources appropriately. | Segment lifetimes end at the right time. |
| Thread leak | Shut down executors, schedulers, plugin threads; fix lifecycles. | Thread count returns to baseline after workload/redeploy. |
| Creating too many platform threads | Bounded executors or appropriate virtual threads; cap dependencies. | Thread count, queues, and downstream concurrency stabilize. |
| Stack too large | Evaluate -Xss in staging and call depth. | No StackOverflowError; native footprint fits budget. |
| PID limit too low | Adjust cgroup/systemd/OS limits when host has capacity. | pids.current has headroom and memory remains safe. |
| Container memory limit too low | Recalculate heap + native budget or raise limit with justification. | Not OOMKilled and node has capacity. |

### 14.1. Do Not Only Raise Limits

Increasing MaxDirectMemorySize, Xss/PID limits, or container memory can hide symptoms temporarily without fixing leaks or unbounded growth. Before raising limits, know which resource is growing, its growth rate, owner, and remaining headroom.

### 14.2. Do Not Blindly Reduce Xss

Too small a stack size can turn a thread creation failure into StackOverflowError or hard-to-diagnose native failures. Measure call depth and test code with recursion, framework proxies, reflection, and JNI.

### 14.3. Do Not Spawn More Threads When Downstream Is Saturated

If request threads are waiting on DB/HTTP, increasing thread counts can raise in-flight requests and pressure on dependencies. Limiting concurrency and setting deadlines can be more effective.

## 15. Foreign Function & Memory API and Native Lifecycles

Starting in JDK 22, the Foreign Function & Memory (FFM) API became a standard API for working with native memory and native functions. Earlier JDKs had incubator/preview versions with different contracts.

### 15.1. Arena Manages Lifetimes

Example allocating scoped memory:

~~~java
import java.lang.foreign.Arena;
import java.lang.foreign.MemorySegment;
import java.lang.foreign.ValueLayout;

public final class NativeSegmentExample {
    public static void main(String[] args) {
        try (Arena arena = Arena.ofConfined()) {
            MemorySegment segment = arena.allocate(1024);
            segment.set(ValueLayout.JAVA_BYTE, 0, (byte) 42);
            byte value = segment.get(ValueLayout.JAVA_BYTE, 0);
            System.out.println(value);
        }
    }
}
~~~

When try-with-resources exits, Arena is closed and segments within that scope are no longer valid. Choose confined/shared arenas according to your thread-access model and target JDK API.

### 15.2. JNI Ownership

JNI code must clearly specify:

- Which function allocates memory.
- Which side owns the pointer.
- Who calls free and when.
- Whether pointers may be retained by Java across callbacks.
- What happens on exceptions or cancellation.

Do not retain native pointers after the owner has freed the memory region. Use-after-free and double-free can cause crashes outside Java exception mechanisms.

### 15.3. Memory-Mapped Files

Mapped buffers can retain file mappings and file resources. Limit mapping counts, manage file channel lifecycles, and avoid keeping mappings longer than necessary. Direct unmapping mechanisms depend on JDK/API; avoid relying on internal cleaner APIs.

## 16. Monitoring and Alerting

Track these metric groups:

| Group | Metrics |
|---|---|
| Heap | used, committed, max, post-GC occupancy, GC time. |
| Direct buffers | direct count, memory used, total capacity. |
| Mapped buffers | mapped count, memory used/capacity if available. |
| Native memory | NMT committed/reserved by category, process RSS. |
| Container | memory.current/max/events, OOM counters. |
| Threads | platform thread count, peak count, thread start/failure rate. |
| PID limits | pids.current/max, systemd TasksMax, or OS limits. |
| Application | request rate, concurrency, queue depth, latency, errors. |

### 16.1. Trend-Based Alerting

Alerts can combine:

- Direct pool usage continuously climbing or near cap.
- RSS rising while heap stays stable.
- NMT category rising without returning to baseline.
- Thread count rising without dropping after workload.
- pids.current near pids.max.
- memory.current near memory.max.
- Native allocation/thread creation errors.

Set thresholds according to workload and container size. One fixed percentage does not fit every application.

### 16.2. JFR and Thread Events

JFR can capture thread start/end, parks, CPU samples, and runtime events depending on JDK/profile. Verify event availability with:

~~~bash
jcmd <pid> JFR.start name=resource-pressure settings=profile duration=120s filename=resource-pressure.jfr
jfr summary resource-pressure.jfr
jfr metadata resource-pressure.jfr
~~~

JFR is not a general-purpose profiler for every third-party native malloc. Use NMT, OS/cgroup metrics, and native profilers as needed.

## 17. Common Misconceptions

| Misconception | Correct understanding |
|---|---|
| Free heap means the process has memory. | Native memory, direct buffers, stacks, and container limits can still be exhausted. |
| MaxDirectMemorySize caps all off-heap memory. | It applies to direct-buffer allocations through that mechanism, not all JNI/native allocations. |
| Raising Xmx fixes direct buffer OOME. | Xmx controls Java heap, not the direct memory cap. |
| RSS equals total Java heap used. | RSS also includes native memory, stacks, mappings, and other regions. |
| Reserved memory already consumes all physical RAM. | Reserved is address space; committed/resident are different views. |
| NMT sees every native allocation. | NMT tracks instrumented HotSpot groups, not all native libraries. |
| A direct buffer is freed as soon as a local variable leaves scope. | The wrapper must become unreachable, and cleanup is not guaranteed immediately. |
| System.gc() is how you free direct memory. | Timing is unguaranteed and it is not a lifecycle strategy. |
| Native thread OOME always means physical RAM is exhausted. | PID/thread limits, stack/address space, or kernel resources can also cause the failure. |
| Reducing Xss is always safe. | Too small a stack can cause StackOverflowError or native failures. |
| Virtual threads have no resource limits. | Carrier threads, heap, native resources, and downstream capacity remain finite. |
| OOMKilled always leaves a Java OutOfMemoryError in logs. | The kernel can SIGKILL the process before the JVM logs an exception. |
| Enlarging thread pools fixes queue backlogs. | If downstream is slow, more threads can amplify load. |

## 18. Diagnostic Checklist

- What are the full error message and stack trace?
- Did the JVM log a direct buffer memory OOME or unable to create native thread?
- What are the JDK vendor/version and startup flags?
- Are heap used/committed/max actually hitting limits?
- What are BufferPoolMXBean direct/mapped count, memoryUsed, and totalCapacity?
- Is MaxDirectMemorySize explicitly set or using a runtime default?
- Is NMT enabled; which category grew between baseline and incident?
- What are process RSS/VmSize and container memory.current/max?
- Did memory.events show increasing OOM counters?
- What are current and peak thread counts?
- Do pids.current/max, RLIMIT_NPROC, and TasksMax have headroom?
- Do thread dumps show thread leaks or prolonged blocking?
- Do direct buffers/pools have clear ownership and release lifecycles?
- Do JNI/native/FFM allocations have symmetric allocate/free or close?
- Was there a workload burst or concurrency spike before the incident?
- Was the change verified with a long-running load test?

## 19. Hands-On Exercise: Triaging a Native Resource Incident

The goal is to determine whether a failure belongs to direct memory, native/process memory, or platform thread creation capability.

### 19.1. Record the Baseline

In staging, record:

- JDK vendor/version and JVM flags.
- Heap used/committed/max.
- Direct/mapped BufferPoolMXBean metrics.
- Thread count.
- Process RSS/virtual size.
- Container memory and PID limits.
- NMT summary if enabled.

### 19.2. Create a Bounded Direct Buffer Workload

Write a test allocating direct buffers of various sizes, intentionally retain references, and observe pool metrics. Run in a separate test process with an intentionally small direct memory limit. Do not run memory exhaustion tests on production.

Launch example:

~~~bash
java -XX:MaxDirectMemorySize=64m -jar direct-buffer-lab.jar
~~~

The 64 MiB value is for lab use only. Observe when pool usage nears the cap and the message when allocations are rejected.

### 19.3. Observe NMT and Process Metrics

Launch a test JVM with:

~~~bash
-XX:NativeMemoryTracking=summary
~~~

Capture baseline and diff:

~~~bash
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary scale=MB
~~~

After the workload, run summary.diff and compare with RSS/cgroup. Note which groups NMT tracks and any unexplained difference.

### 19.4. Observe Thread Creation

In a test environment with safe PID limits, create platform threads under a bounded workload and monitor:

- Thread count.
- pids.current/max.
- RSS and native memory.
- Stack size.
- Errors when starting threads.

Do not attempt unbounded thread creation or impact shared hosts.

### 19.5. Write Conclusions

For each experiment, record:

- Error message.
- JVM/OS/container limits.
- Direct pool metrics.
- NMT summary/diff.
- RSS/cgroup metrics.
- Thread count/PID usage.
- Root cause.
- Remediation.
- Results after re-running the same workload.

## 20. Self-Check

**Scenario 1:** Java heap still has 2 GiB free, yet allocateDirect throws Cannot reserve direct buffer memory. What should you inspect?

**Hint:** BufferPoolMXBean direct usage, MaxDirectMemorySize, and process/container native memory.

**Scenario 2:** The direct pool is still below its cap, yet the process is OOMKilled. What could be the cause?

**Hint:** Native libraries, thread stacks, mapped pages, or other regions pushing cgroup memory past its limit.

**Scenario 3:** The JVM throws unable to create native thread while heap used is low. What should you check?

**Hint:** Thread count, pids.current/max, RLIMIT_NPROC, TasksMax, stack size, and native memory headroom.

**Scenario 4:** NMT does not increase while RSS climbs steadily. What can you conclude?

**Hint:** You cannot conclude a HotSpot leak yet. Check native libraries/JNI, mapped regions, and OS accounting because NMT does not cover all allocations.

**Scenario 5:** A direct buffer wrapper's local variable leaves scope. Is native memory freed immediately?

**Hint:** Not guaranteed. The wrapper must become unreachable and cleanup/cleaner runs according to runtime lifecycle.

**Scenario 6:** Lowering Xss allowed more threads to be created, but StackOverflowError later appeared. Why?

**Hint:** The stack budget became lower than the call depth/recursion demand of the workload.

**Scenario 7:** Virtual threads are used, yet the DB pool still runs out of connections. Why?

**Hint:** Virtual threads do not increase database connection capacity; concurrency to dependencies still needs to be bounded.

**Scenario 8:** The container exited with exit 137 without a Java OOME. What evidence should you look for?

**Hint:** Container OOMKilled state, cgroup memory.events, memory.current/max, and kernel logs.

## Conclusion

Insufficient direct memory, native memory, and thread creation capability are three distinct manifestations of resource pressure outside the Java heap. Direct buffer OOME must be cross-checked against BufferPoolMXBean and MaxDirectMemorySize; native memory pressure requires looking at NMT alongside RSS and cgroup memory; native thread creation failures require checking thread counts, stack sizes, PID limits, and OS resources. NMT only tracks instrumented HotSpot categories, while direct buffers, JNI/native libraries, mapped regions, and container accounting require additional metric sources. Platform threads consume OS threads and stack resources; virtual threads reduce the number of carriers needed for many blocking tasks without removing CPU, native memory, or downstream pool limits. Identify the true resource owner, measure trends across identical workloads, fix lifecycles/concurrency before raising limits, and verify the process retains headroom after changes.