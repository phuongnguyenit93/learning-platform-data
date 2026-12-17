# Interpreting OutOfMemoryError Symptoms by Resource Region

## 1. Not Every OutOfMemoryError Is a Heap Leak

`OutOfMemoryError` (OOME) is a serious error indicating that the JVM or a runtime component cannot satisfy a resource allocation request. The error message usually hints at which resource region is exhausted, yet does not by itself prove the root cause is a memory leak.

An application can encounter OOME in many distinct scenarios:

- The Java heap lacks enough room for a new object.
- A requested array exceeds the maximum size supported by the JVM.
- GC runs almost continuously while reclaiming very little memory.
- Metaspace or compressed class space hits its limit.
- Direct buffers or native memory cannot be allocated.
- The operating system refuses to spawn additional native threads.
- The process fails to map additional memory regions.
- The container is terminated by the kernel for exceeding its memory limit before the JVM can throw an OOME.

The OOME message is a starting point to narrow the scope. Combine stack traces, JVM flags, GC logs, heap/native memory metrics, thread counts, and container figures to identify which resource actually ran out.

## 2. Quick Reference Table by Error Message

| Symptom or Message | Resource Region to Check First | Next Evidence |
|---|---|---|
| `Java heap space` | Java heap | Post-GC heap occupancy, heap dump, histogram, dominator tree |
| `GC overhead limit exceeded` | Java heap and GC cost | GC logs, allocation rate, live set, GC CPU |
| `Requested array size exceeds VM limit` | Array size and JVM limits | Allocation stack trace, input length, size math and overflow check |
| `Metaspace` | Off-heap class metadata | Class count, `ClassLoader`, metaspace usage, class unloading |
| `Compressed class space` | Region storing compressed class pointers | Class loading, `ClassLoader` retention, class space limit |
| `Direct buffer memory` | Direct/native buffers | `BufferPoolMXBean`, `MaxDirectMemorySize`, buffer lifecycle and pools |
| `unable to create native thread` | Native threads and OS limits | Thread count, stack size, process/PID limits, native memory |
| `Native memory allocation (malloc) failed` | Native memory or address space | NMT, RSS/cgroup, OS limits, native libraries |
| `Map failed` | Memory mapping or address space | Mapping count, address space, native memory, and OS error details |
| Container `OOMKilled` | Cgroup/container memory | `memory.events`, peak memory, kernel events, container status |

Exact messages can vary by JDK, collector, OS, and allocation path. Read the full exception, `Caused by` chain, stack trace, and logs immediately preceding the error; never search for only a short substring in logs.

## 3. `Java heap space`: Heap Cannot Satisfy Allocation

### 3.1. Meaning

`java.lang.OutOfMemoryError: Java heap space` indicates the JVM could not allocate an object on the Java heap as requested. GC may have already attempted reclamation yet failed to free sufficient contiguous/usable space.

Common causes:

- The genuine live set exceeds max heap.
- Object graphs are retained too long via caches, static collections, listeners, `ThreadLocal`s, sessions, or queues.
- A single request allocates a huge object or array.
- An allocation burst or rising concurrency pushes the working set over budget.
- Unbounded queues retain pending payloads and tasks.
- Max heap is configured too small for valid workloads.

This message does not confirm a leak. If the application processes a valid large batch or receives unexpectedly large payloads, the heap can run out without any objects being retained past their lifecycle.

### 3.2. Evidence to Collect

- Heap used, committed, and max right before the error.
- Heap occupancy after comparable GC cycles.
- Allocation rate and active request/task counts.
- GC logs, collection types, pauses, and bytes reclaimed.
- Heap dump or class histogram if safely collectable.
- Queue depth, cache size, session count, and payload sizes.

If post-GC heap rises steadily under steady load, investigate object retention. If heap rises with concurrency and drops when load subsides, it is likely a working set. If allocation rate is very high while live set is steady, the problem may be object churn and GC overhead.

### 3.3. Remediation Direction

1. Identify classes/object graphs occupying large retained heap using histograms and the dominator tree.
2. Check paths to GC roots to locate retaining references.
3. Bound caches by size/weight, and bound queues and payloads.
4. Cut unnecessary allocations or process data via streaming/chunking instead of buffering everything on the heap.
5. Size concurrency appropriately for per-request memory footprints.
6. Increase `-Xmx` only when the live set is valid, memory limits have headroom, and measurements prove current heap is undersized.

Raising heap cannot fix a static map or listener holding objects forever. If the container lacks sufficient memory, raising `-Xmx` can cause the kernel to OOM-kill the process sooner.

## 4. `GC overhead limit exceeded`: GC Reclaims Too Little Relative to Cost

### 4.1. Meaning

`GC overhead limit exceeded` typically occurs when the JVM spends nearly all of its time in GC while recovering very little heap, leaving almost no useful CPU time for the application. On HotSpot, the default heuristic is commonly described as roughly 98% of time spent in GC recovering under 2% of heap across consecutive collections; exact details vary by JVM and configuration.

This usually signals that the heap is tightly pressed against the live set, allocation rate is excessive, or the application retains too many objects. It does not necessarily indicate a collector bug.

### 4.2. Distinguishing Causes

- **Live set near max heap:** many objects remain reachable due to leaks, oversized caches, or valid data exceeding budget.
- **High allocation rate:** the application creates excessive temporary objects, forcing continuous collections.
- **Growing backlog:** pending tasks/messages retain payloads and object graphs on the heap.
- **Improper heap sizing:** heap is too small for the working set and concurrency level.
- **Low CPU quota:** concurrent GC and application threads contend for CPU; processing slows and queues can grow further.

Read GC logs to check whether collections run back-to-back, how pre-/post-GC heap changes, and whether concurrent phases fail to keep up with allocations. Align timestamps with request rate, CPU throttling, queue depth, and latency.

### 4.3. Remediation Direction

Prioritize finding why the live set is large or allocation is excessive. Inspect heap dumps if retained heap is growing; use profilers/JFR to find allocation hotspots if object churn is high. Limit backlogs and concurrency to stop accumulating more objects. Only consider adjusting heap size or collectors after establishing a baseline and confirming memory headroom.

Do not disable `UseGCOverheadLimit` just to silence the error. Turning off the heuristic can leave the JVM spinning almost uselessly in GC for long periods, hanging requests and still running out of heap.

## 5. `Requested array size exceeds VM limit`: Array Exceeds Limit

This message indicates an array allocation request exceeds the maximum length supported by the JVM. This can happen even with plenty of free heap; the issue lies in array length limits or size calculations, not necessarily total heap exhaustion.

Common causes:

- Reading a length field from untrusted input and directly allocating an array.
- Integer overflow when multiplying element count by element size to compute byte counts.
- Merging multiple buffers or records into one massive array.
- Loading an entire file, response, or dataset into a single `byte[]`/`char[]`.
- Computing a new collection capacity without bounds checks.

Inspect the stack trace to locate `new byte[length]`, `new char[length]`, `Arrays.copyOf()`, or array-creating APIs. Verify the length source, units (bytes vs. elements), and arithmetic math.

Example of safe size validation:

```java
static int checkedByteLength(int itemCount, int bytesPerItem, int maxBytes) {
    if (itemCount < 0 || bytesPerItem <= 0) {
        throw new IllegalArgumentException("Invalid size");
    }

    long required = (long) itemCount * bytesPerItem;
    if (required > maxBytes) {
        throw new IllegalArgumentException("Payload exceeds configured limit");
    }
    return Math.toIntExact(required);
}
```

Cast to `long` before multiplying to avoid `int` overflow. The `maxBytes` limit must come from application policy and memory budgets. For large data, prefer streaming/chunking, pagination, or incremental processing instead of a single array.

## 6. `Metaspace`: Off-Heap Class Metadata

### 6.1. Meaning

Metaspace stores class metadata and related structures in native memory. Typical message:

```text
java.lang.OutOfMemoryError: Metaspace
```

This is not Java heap exhaustion. The heap may still have plenty of free room while Metaspace hits its limit, especially when `-XX:MaxMetaspaceSize` is configured.

Potential causes:

- The application or framework generates classes dynamically without bound.
- Hot redeploys leave old `ClassLoader`s uncollected.
- Proxies, bytecode generation, or scripting produce too many classes.
- `ClassLoader`s, threads, `ThreadLocal`s, static fields, or registries keep class metadata alive.
- `MaxMetaspaceSize` is set below valid application demand.

### 6.2. Evidence to Collect

- Metaspace used/committed and configured limit.
- Loaded and unloaded class counts and trends over time.
- Count and types of live `ClassLoader`s.
- Heap dump to inspect reference paths retaining `ClassLoader`s.
- GC logs to check whether class unloading occurs.
- JFR or runtime tooling to spot continuous class loading.

### 6.3. Remediation Direction

Locate uncollected `ClassLoader`s, threads/context class loaders retaining old deployments, unregistered listeners/drivers, or unbounded class generation. Shut down executors, unregister resources, and release registries on module lifecycle boundaries. Increase `MaxMetaspaceSize` only when class counts and usage are legitimate and the container still has native memory headroom.

Never treat increasing `-Xmx` as a fix for `Metaspace` OOME; those two memory regions use separate budgets.

## 7. `Compressed class space`: Class Pointer Region Exhausted

A message like:

```text
java.lang.OutOfMemoryError: Compressed class space
```

indicates that the space reserved for compressed class pointers is exhausted or cannot satisfy an allocation. This is a dedicated region tied to class metadata, not ordinary heap object space.

Investigate similarly to Metaspace: loaded class counts, `ClassLoader` counts, class unloading, dynamic class generation, and limits like `CompressedClassSpaceSize` if configured. Check compatibility between compressed class pointer options and JVM address space limits.

If class counts climb continuously, look for `ClassLoader` retention or unchecked class generation. If class counts are steady yet class space settings are too low, re-evaluate limits alongside the native memory budget. Do not raise limits in isolation if the container lacks headroom.

## 8. `Direct buffer memory`: Insufficient Direct Memory

Typical message:

```text
java.lang.OutOfMemoryError: Cannot reserve ... bytes of direct buffer memory
```

This error usually involves NIO-managed direct buffers, such as those created with `ByteBuffer.allocateDirect()`. It can happen even with free Java heap because direct memory has its own budget and resides off-heap.

Common causes:

- Allocating new direct buffers per request/task instead of reusing them.
- Unneeded buffers remaining reachable through queues, caches, callbacks, or views.
- Unbounded direct buffer pools or buffers not returned properly per lifecycle.
- Asynchronous operations still accessing buffers after the caller times out.
- `-XX:MaxDirectMemorySize` set below legitimate demand.
- Cleanup depending on GC so native regions are not reclaimed fast enough to match allocation rate.

### 8.1. Evidence to Collect

Read pools via `BufferPoolMXBean`:

```java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

for (BufferPoolMXBean pool : ManagementFactory.getPlatformMXBeans(
        BufferPoolMXBean.class)) {
    System.out.printf("%s count=%d used=%d capacity=%d%n",
            pool.getName(), pool.getCount(),
            pool.getMemoryUsed(), pool.getTotalCapacity());
}
```

Track `direct` and `mapped` pools over time. Correlate count, memory used, and total capacity with request concurrency, pool usage, RSS, and cgroup memory. Check JVM flags to confirm the effective `MaxDirectMemorySize`.

### 8.2. Remediation Direction

- Reuse large buffers rather than allocating continuously.
- Use bounded pools limiting total capacity, buffer count, and borrow wait time.
- Return buffers to the pool only after all operations and views stop using them.
- Handle cancellation so native I/O does not keep accessing returned buffers.
- Measure memory footprint directly and reserve headroom for heap, metaspace, stacks, and native libraries.
- Increase direct memory limits only when the workload genuinely requires that capacity and the container has enough memory.

Never use internal APIs or reflection to force-free direct buffers without verified ownership; doing so risks use-after-free or double-free bugs.

## 9. `unable to create native thread`: OS Refuses Thread Creation

Typical message:

```text
java.lang.OutOfMemoryError: unable to create native thread
```

The JVM cannot spawn another OS native thread. Java platform threads generally require a native thread and stack memory. This error can occur even when the heap has plenty of free room.

Common causes:

- The application spawns threads without bounds or creates a new thread per request.
- Long-blocked threads cause thread counts to pile up.
- Large `-Xss` stack sizes combined with high thread counts.
- User or OS process/thread limits reached.
- Cgroup PID limits or container limits reached.
- Insufficient native memory or virtual address space for stacks and thread structures.
- Thread counts climbing due to executors, schedulers, or libraries repeatedly spawning workers.

### 9.1. Evidence to Collect

- Thread count over time and thread dumps.
- Thread counts by name/pool and states (`RUNNABLE`, `BLOCKED`, `WAITING`).
- Stack traces to locate blocked threads and thread creation sites.
- `-Xss`, JVM flags, and executor settings.
- OS process/thread limits, and cgroup `pids.current` and `pids.max` if applicable.
- RSS, native memory, and container memory.

On Linux, inspect a process's thread count via `/proc/<pid>/status` (`Threads` field), process limits via `/proc/<pid>/limits`, and cgroup PID limits via `pids.current`/`pids.max` under cgroup v2.

### 9.2. Remediation Direction

- Use bounded thread pools with bounded queues.
- Avoid spawning a thread per request or per message.
- Set timeouts on I/O and potentially blocking work.
- Hunt down thread leaks, unclosed executors, or stalled tasks.
- Reduce `-Xss` only after auditing stack depth and testing to avoid `StackOverflowError`.
- Raise OS/PID limits only when application demand is valid and the host/container has enough CPU and memory.

Do not simply raise thread limits to mask uncontrolled thread creation. Adding threads increases stack memory, scheduler overhead, and lock contention.

## 10. `Native memory allocation (malloc) failed` and `Map failed`

### 10.1. Native Allocation Failed

The message may include details such as allocation size, memory region type, and failure reason:

```text
# Native memory allocation (malloc) failed to allocate ... bytes
```

The JVM or a native library could not allocate off-heap memory. Potential causes:

- Container memory limit or host memory is nearly exhausted.
- Native libraries/JNI allocate without freeing.
- Direct buffers, thread stacks, metaspace, or code cache grew.
- Address space is constrained or fragmented.
- OS limits, overcommit policy, or process limits.

Inspect the fatal error log (`hs_err_pid...log`) if generated by the JVM, particularly native memory sections, threads, VM arguments, and the failed allocation details. Use Native Memory Tracking (NMT) if enabled at JVM startup.

### 10.2. Native Memory Tracking

NMT must be enabled at JVM startup, for example:

```bash
-XX:NativeMemoryTracking=summary
```

Then it can be queried:

```bash
jcmd 24680 VM.native_memory summary
```

To compare changes over time:

```bash
jcmd 24680 VM.native_memory baseline
jcmd 24680 VM.native_memory summary.diff
```

NMT categorizes several JVM-managed native memory groups such as Java Heap, Class, Thread, Code, GC, and Internal. It has overhead and does not track every allocation made by third-party native libraries. If RSS rises without explanation from NMT, also examine native profilers, library metrics, and OS stats.

### 10.3. `Map failed`

A `Map failed` error usually involves memory mapping operations or virtual address space allocation. It can happen when mapping large files, hitting address space constraints, exceeding max mapping counts, or encountering OS refusal.

Check file/mapping sizes, open mapping counts, address space limits, native memory, filesystem limits, and OS error details. Do not assume this is a Java heap leak. If the application uses `MappedByteBuffer`, manage mapping lifetimes, file counts, and mapped region sizes within limits.

## 11. Container `OOMKilled` Differs from Java OOME

In container environments, the kernel can terminate a process when its cgroup exceeds its memory limit. When that happens, the JVM may get no chance to construct and log an `OutOfMemoryError`.

Common symptoms:

- The container or pod shows `OOMKilled` status.
- The process exits via SIGKILL; exit code 137 is common in containers.
- Java logs contain no corresponding OOME because the process was killed externally.
- Cgroup memory reached or hit the limit at the moment of the incident.

Exit code 137 simply indicates the process was typically terminated by signal 9 in Linux/container environments; the exit code alone does not prove OOM with certainty. Confirm using container status, cgroup events, and kernel logs.

With cgroup v2, these files can provide evidence:

```bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.peak
```

File names and permissions depend on how the container is mounted. `memory.events` can report `oom` and `oom_kill` counts; `memory.peak` shows peak memory if supported by the kernel. In Kubernetes, check container status and pod events to confirm `OOMKilled`.

### 11.1. Whole-Process Memory Budgeting

Container memory is not just the heap. An overall budget must account for:

- Java heap.
- Metaspace and compressed class space.
- Code cache and GC structures.
- Platform thread stacks.
- Direct/mapped buffers and native libraries.
- JNI, profilers/agents, and memory mappings.
- Memory of side/helper processes inside the same cgroup.
- Headroom for bursts and operational variance.

Never set `-Xmx` equal to the entire container memory limit. If the heap still has free room yet the container gets `OOMKilled`, investigate native/off-heap regions and other components rather than looking only at heap dashboards.

## 12. Errors Easily Confused with OutOfMemoryError

Not every resource-related failure is an OOME:

| Symptom | Error Type | What to Check |
|---|---|---|
| `StackOverflowError` | Thread stack overflow from deep recursion or call frames | Recursion, call loops, `-Xss`; distinct from heap OOME |
| `Too many open files` / `EMFILE` | File descriptor/process limit | Unclosed files/sockets, `ulimit`, descriptor count |
| Connection pool timeout | Unable to borrow a connection within timeout | Active/idle counts, pending borrowers, connection leaks, query latency |
| Thread pool rejection | Executor refuses additional tasks | Queue capacity, active workers, arrival/service rates |
| Container CPU throttling | Exhausted CPU quota within period | CPU quota, throttling, runnable threads; not a direct OOME |

These errors can still trigger backlogs, rising object retention, or downstream OOMEs later. Distinguish the initial symptom from cascading effects.

## 13. Triage Workflow When OOME Strikes

### Step 1: Capture the Exact Error

- Save the full OOME message, stack trace, and `Caused by`.
- Record timestamp, PID, process uptime, build ID, JDK, and JVM flags.
- Determine whether the process threw OOME itself or was killed by the kernel/container.
- Record active requests/tasks, traffic, and recent deployment events.

### Step 2: Identify the Resource Region

Classify by message: heap, array, metaspace/class space, direct buffer, native thread, native allocation, or memory mapping. If there is no OOME yet the container restarted, check `OOMKilled`/cgroups first.

### Step 3: Collect Corresponding Evidence

| Region | Priority Evidence |
|---|---|
| Heap | GC logs, heap info, heap dump, class histogram, dominator tree |
| Metaspace/class space | Class count, `ClassLoader`, metaspace metrics, class unloading |
| Direct buffers | `BufferPoolMXBean`, `MaxDirectMemorySize`, direct pool usage |
| Native threads | Thread dump, thread count, `-Xss`, OS/PID limits |
| Native memory | NMT, RSS, cgroup, fatal error log, native profiler |
| Container | `memory.current`/peak/events, `OOMKilled` status, kernel events |

### Step 4: Find Root Cause Instead of Only Raising Limits

Correlate figures with request rate, concurrency, payload sizes, queues, caches, sessions, and dependencies. Determine whether resource growth stems from valid load, object retention, allocation bursts, undersized configuration, or OS limits.

### Step 5: Remediate and Verify

Fix lifecycle/retention, bound queues/pools, cut allocations, tune concurrency, or adjust budgets after confirming root cause. Re-run representative workloads, observe resource metrics, and confirm continuous growth is gone.

## 14. Safely Collecting Heap Dumps and OOME Logs

With HotSpot, you can configure:

```bash
-XX:+HeapDumpOnOutOfMemoryError
-XX:HeapDumpPath=/var/tmp/java-heap-dumps
```

The JVM will attempt to write a heap dump on heap-related OOME within runtime capabilities. Ensure the path exists, is writable, and has sufficient disk space. Heap dumps can rival heap size and contain sensitive data; enforce access controls, retention limits, and deletion procedures per policy.

Heap dumps are most helpful for heap OOME. For direct memory, native thread, or native allocation failures, a heap dump may not explain the exhausted region and dumping itself consumes resources. Never treat a heap dump as the sole evidence for every OOME category.

Options such as `-XX:+ExitOnOutOfMemoryError` or `-XX:+CrashOnOutOfMemoryError` can define process behavior upon OOME, depending on JDK. Choose a restart/crash policy intentionally and verify log/dump capture before enabling it. A JVM that has thrown OOME may be in an unreliable state to keep serving requests; do not catch `OutOfMemoryError` broadly and assume normal execution can safely continue.

## 15. Common Handling Mistakes

- **Treating every OOME as a heap leak:** the message may point to direct memory, metaspace, or native threads. Classify the region before investigating.
- **Immediately increasing `-Xmx`:** can trigger container `OOMKilled` or mask retention. Budget the whole process.
- **Watching only heap dashboards:** native memory and direct buffers can climb while heap is flat. Measure RSS, NMT, and `BufferPoolMXBean`.
- **Treating exit code 137 as sole proof of OOM:** confirm via cgroup events and container status.
- **Ignoring OS/PID limits:** `unable to create native thread` can result from OS limits even with free heap.
- **Disabling the GC overhead limit:** can leave the JVM burning CPU in GC without restoring processing capacity.
- **Raising `MaxDirectMemorySize` without auditing pools:** can merely delay direct memory exhaustion and push the container into OOM.
- **Taking repeated heap dumps when near exhaustion:** dumping requires extra resources and can worsen the incident.
- **Continuing to serve traffic after OOME without assessment:** runtime structures or resources may already be inconsistent.

## 16. OOME Investigation Checklist

- Saved the full message, stack trace, timestamp, and JDK version?
- Did the process throw OOME itself, or was it killed by the kernel/container?
- Does the message point to heap, metaspace, direct buffers, native threads, or native allocations?
- What are heap used/committed/max and post-GC occupancy?
- Are allocation rate, live set, queue depth, and concurrency growing?
- Are direct/mapped buffer pools growing abnormally?
- Are class counts, `ClassLoader`s, and metaspace climbing continuously?
- Are thread counts, stack sizes, and PID limits approaching caps?
- Have RSS, cgroup memory, memory events, and native allocations been correlated?
- Can heap dumps/NMT/fatal error logs be collected safely with sufficient disk space?
- Does the fix address the root cause and has it been verified under a representative workload?

## 17. Conclusion

An `OutOfMemoryError` message usually identifies which resource region the JVM failed to allocate from, though it does not pinpoint the root cause by itself. `Java heap space` and `GC overhead limit exceeded` point to heap/GC; `Metaspace` and `Compressed class space` point to class metadata; `Direct buffer memory` points to direct memory; `unable to create native thread` points to thread stacks and OS limits; `Native memory allocation failed` or `Map failed` warrant checking native memory and address space.

Container `OOMKilled` is a distinct case: the kernel can terminate the JVM before Java ever logs an OOME. Combine the error message with GC logs, heap dumps, NMT, `BufferPoolMXBean`, thread dumps, and cgroup metrics to identify the exact exhausted region. Adjust heap, direct memory, thread, or container limits only after understanding legitimate demand, resource lifecycles, and whole-process headroom.
