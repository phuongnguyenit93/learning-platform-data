# Memory Requests, Memory Limits, and Total Process Budgets

A Java process running inside a container uses many memory regions outside the Java heap: metaspace, code cache, thread stacks, direct buffers, garbage collector structures, the JIT compiler, native libraries, JNI allocations, memory-mapped files, and page cache charged by the cgroup. Therefore, setting `-Xmx` equal to the container's memory limit is a common configuration mistake: the heap may not be full yet the entire container hits the limit and gets killed by the kernel OOM killer.

Three concepts must be distinguished. Memory request is the amount of memory Kubernetes uses for scheduling and QoS calculation; memory limit is the cap enforced by the runtime via cgroups; and the JVM process budget is how that limit is allocated across the heap and other memory regions. The budget must include headroom for load fluctuations, native allocations, and OS memory accounting.

## 1. Memory Requests and Memory Limits in Containers

In Kubernetes, memory request and memory limit serve different purposes.

| Property | Role | What not to infer |
| --- | --- | --- |
| memory request | Used by the scheduler to decide whether a node has enough resources to place a Pod; also affects QoS and behavior under node memory pressure | Not a hard cap on the process |
| memory limit | Limit on memory the container is permitted to use per cgroups | Not the Java heap capacity |
| JVM heap maximum | Upper bound of the Java heap | Does not include all native/off-heap/process memory |
| Process RSS | Memory pages of the process currently resident | Not identical to cgroup memory usage |
| cgroup memory usage | Memory charged to the cgroup by the kernel | Not identical to heap used or RSS alone |

### 1.1. Memory Request

A request is the memory level a workload declares for the scheduler to calculate Pod placement capacity on a node. The scheduler sums the requests of already placed workloads and compares against allocatable resources.

Requests enable planned scheduling, yet do not restrict the process to using only that exact amount. A container can use more than its request if the node and cgroup limit permit. When a node experiences memory pressure, requests also factor into QoS evaluation and selecting workloads eligible for eviction.

A request is an amount of resources the scheduler counts against a node's allocatable capacity; it is not a region of physical RAM pinned exclusively for the container. Consequently, requests sustained below actual usage can overcommit a node even if individual containers have not exceeded their limits.

Do not set requests too low merely to increase Pod density. Low requests can overcommit nodes and leave applications vulnerable when memory pressure arises.

### 1.2. Memory Limit

The limit is enforced by the container runtime via cgroups. When memory usage approaches or exceeds the limit, the kernel can reclaim memory; if it cannot free enough, the cgroup can enter an OOM state and a process inside the cgroup gets killed.

This is the container's memory limit, not a dedicated limit for the Java heap alone. If a container runs multiple processes, every process in the same cgroup draws from that shared budget.

### 1.3. Kubernetes Manifest Example

~~~yaml
resources:
  requests:
    memory: "1536Mi"
  limits:
    memory: "2Gi"
~~~

The example above asks the scheduler to reserve 1536 MiB and caps the container at 2 GiB. It does not mean the JVM is permitted to use a 2 GiB heap. The JVM still needs native memory, and the container may also run auxiliary processes.

The `MiB` and `GiB` units in Kubernetes are binary units. When building budgets, use `MiB` consistently to avoid confusing decimal MB/GB with binary MiB/GiB.

### 1.4. QoS and Node Pressure

Kubernetes classifies Pods by QoS based on container requests/limits. For a Pod to be `Guaranteed`, every container in the Pod must declare both CPU and memory requests and limits, and request must equal limit for each resource. `Burstable` declares requests/limits without meeting `Guaranteed` criteria; `BestEffort` declares no CPU or memory requests/limits.

QoS affects priority order when a node runs short on resources, yet does not replace setting container limits and internal budgets. A Pod with a reasonable memory request can still be container-OOM-killed if it exceeds its own limit.

## 2. Cgroups Are Where Memory Limits Are Enforced

On Linux, containers typically rely on cgroups for resource accounting and limits. Modern JVMs can read container memory limits to tune ergonomics, yet cgroups remain the final enforcement layer.

### 2.1. Cgroup v2

Commonly useful files in cgroup v2:

| File | Meaning |
| --- | --- |
| `memory.current` | Memory currently charged to the cgroup |
| `memory.max` | Hard limit of the cgroup; `max` indicates no hard limit set at this cgroup level |
| `memory.high` | Pressure threshold where the kernel begins more aggressive throttling/reclaim per configuration |
| `memory.peak` | Peak usage level if supported by the kernel |
| `memory.events` | Counters for events such as `high`, `max`, `oom`, and `oom_kill` |
| `memory.stat` | Usage breakdown, e.g., anon, file, kernel, and slab |

Example of reading inside a container if permissions and mounts permit:

~~~bash
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.stat
~~~

Actual cgroup paths may vary depending on runtime and namespace mounting. Do not assume every container shares the same layout.

### 2.2. Cgroup v1

On systems using cgroup v1, common file names include:
- `memory.usage_in_bytes`
- `memory.limit_in_bytes`
- `memory.stat`
- `memory.failcnt`
- `memory.oom_control`

File names and availability depend on kernel, hierarchy, and runtime. Identify the cgroup version before writing monitoring scripts.

### 2.3. Cgroup Memory Is Not Only the Java Heap

Cgroups can charge:
- Anonymous memory from heap and native allocations.
- File-backed page cache.
- Certain kernel memory and slab.
- Memory of other processes in the same cgroup.
- Memory mappings and resident pages per kernel accounting.

Thus, `memory.current` can exceed heap used plus the Java process's RSS. Inspect `memory.stat` to understand components rather than inferring OOM from a single number.

### 2.4. Working Set Is Not a Hard Limit

Some Kubernetes dashboards show working set or container memory usage from cAdvisor/runtime. Working set may exclude part of inactive file cache depending on the tool's formula. It is useful for monitoring, yet does not replace cgroup limits and event counters.

When investigating near the limit, cross-check:
- `memory.current` and `memory.max`.
- `memory.stat`.
- Process RSS.
- JVM heap/metaspace/direct buffer metrics.
- Container termination reason and OOM events.

## 3. Why Is `-Xmx` Not the Memory Limit?

`-Xmx` limits the maximum size of the Java heap. The process uses many other memory regions outside `-Xmx` control.

~~~text
Container memory limit
+------------------------------------------------------+
| Java heap                                            |
| Metaspace                                             |
| Code cache / JIT                                     |
| Thread stacks                                        |
| Direct / mapped buffers                              |
| GC and JVM native structures                         |
| JNI / native libraries / allocator                   |
| mmap and file-backed pages                           |
| Other processes and cgroup-charged memory            |
| Safety headroom                                      |
+------------------------------------------------------+
~~~

If the container limit is 2 GiB and `Xmx` is also 2 GiB, the heap alone can consume nearly the entire budget. Metaspace, direct memory, thread stacks, and native allocations will push the cgroup past its limit before the heap even reaches `Xmx`.

### 3.1. Heap Used, Committed, and Maximum

Distinguish between:
- Heap used: size currently occupied by objects.
- Heap committed: size the JVM has committed for the heap and made usable.
- Heap max: upper bound of the heap.

Heap max does not mean all of that size is resident in RSS. The JVM may reserve address space and commit gradually. However, as workload grows, the heap can commit more and raise cgroup usage.

### 3.2. Reserved, Committed, and Resident

These concepts differ:
- Reserved: address space held in advance; does not necessarily occupy physical memory.
- Committed: memory prepared by the JVM/OS for use; accounting depends on region type.
- Resident: pages currently present in physical memory.
- Cgroup charged: pages counted toward the cgroup budget per kernel accounting.

Do not sum all reserved numbers as if they were RSS; nor ignore native committed memory merely because heap used is low.

## 4. Off-Heap Memory Regions

### 4.1. Metaspace

Metaspace stores class metadata and is allocated off-heap. The number of class loaders, dynamic proxies, generated classes, framework metadata, and classloader leaks can grow metaspace.

A limit can be set via:

~~~text
-XX:MaxMetaspaceSize=192m
~~~

This is only an example. Too low a limit can trigger `OutOfMemoryError: Metaspace`. If uncapped, metaspace remains indirectly bounded by process/container memory and native allocation capacity.

### 4.2. Code Cache and JIT

The JIT compiler compiles bytecode into native code and stores it in the code cache. It can be observed/configured with options such as:

~~~text
-XX:ReservedCodeCacheSize=128m
~~~

An appropriate value depends on the application, compiler mode, and JDK. Do not set it so low that the code cache fills up and degrades optimization.

### 4.3. Thread Stacks

Each platform thread has its own stack. The `-Xss` option affects per-thread stack size:

~~~text
-Xss512k
~~~

A conservative budget estimate can use:

~~~text
platform thread stack budget
    ≈ platform thread count × configured stack size
~~~

This is a planning envelope, not an exact RSS forecast. Stack pages may be committed on demand; guard pages and JVM/OS implementations also affect actual usage. Still, thousands of platform threads can create substantial native memory pressure.

For example, with `-Xss512k`, a 96 MiB budget corresponds to roughly 192 stacks under conservative multiplication. If the process spawns more platform threads, increase the budget or revisit thread count/stack size; do not use average thread counts and ignore peaks.

Virtual threads do not allocate a fixed native stack per task like platform threads; virtual thread stacks are managed via their own mechanism and reside largely on the heap. However, carrier threads still have stacks, and the object graphs of thousands of virtual tasks still consume heap.

### 4.4. Direct and Mapped Buffers

NIO direct buffers use native memory to support I/O. Mapped buffers map files into address space; accessed pages can be counted in memory accounting.

Direct/mapped pools can be observed via `BufferPoolMXBean` or JMX. A common limit for NIO direct memory is:

~~~text
-XX:MaxDirectMemorySize=256m
~~~

This limit is not a cap on all native memory. Libraries like Netty have their own allocators and configurations depending on version/implementation; JNI or native libraries can also allocate outside NIO direct buffer bounds.

### 4.5. GC and JVM Native Structures

The JVM requires native memory for:
- GC remembered sets, marking/card tables, and region metadata.
- Thread-local allocation buffers and runtime structures.
- Compiler, symbol table, and internal bookkeeping.
- Synchronization, safepoints, and runtime metadata.
- JVM service threads.

Costs vary by collector, heap size, thread count, region count, and JDK. Do not use a single fixed percentage for every application.

### 4.6. JNI and Native Libraries

Applications may allocate via JNI, `malloc`, or native libraries such as compression, cryptography, image processing, database drivers, and telemetry agents. These allocations may lie outside the Java heap and may not be fully tracked by all JVM tools.

Native libraries must have clear ownership and cleanup. A native leak can trigger cgroup OOM even when the heap graph does not grow.

### 4.7. `mmap`, File Cache, and Kernel Memory

File-backed mappings, file I/O, and page cache can contribute to cgroup memory. An application streaming large files or memory-mapping many segments can create pressure even with a small Java heap.

Cgroup accounting can also include certain kernel memory. Reserve headroom rather than allocating the entire limit to JVM-managed pools.

## 5. Building the Total Process Budget

Start from the container memory limit, then allocate across memory regions while preserving headroom.

A model:

~~~text
container memory limit
    >= heap budget
     + metaspace budget
     + code cache budget
     + thread stack budget
     + direct/mapped buffer budget
     + JVM/GC native budget
     + JNI/native library budget
     + file cache/kernel/other process budget
     + safety headroom
~~~

This is an operational budget, not an exact kernel accounting formula. Some regions may overlap in metrics or become committed/resident over time; the goal is to avoid setting heap and other caps above the total limit.

### 5.1. Example 2 GiB Container Budget

Suppose a container has a memory limit of 2 GiB = 2048 MiB. An illustrative budget:

| Item | Budget |
| --- | ---: |
| Java heap maximum | 900 MiB |
| NIO direct buffers | 256 MiB |
| Metaspace | 128 MiB |
| Platform thread stacks | 96 MiB |
| Code cache | 64 MiB |
| GC/JIT/JVM native structures | 160 MiB |
| JNI and native libraries | 128 MiB |
| `mmap`, page cache, kernel, and auxiliary processes | 128 MiB |
| Safety headroom | 188 MiB |
| **Total** | **2048 MiB** |

These numbers are only an example showing how to sum a budget. They must be replaced with measurements from the actual workload, JDK, collector, libraries, and thread count.

Headroom is not wasted pre-allocated memory. It is a buffer for bursts, page accounting, unmeasured native allocations, startup/compilation, GC transitions, and observation tolerances.

### 5.2. Do Not Set Every Cap Equal to Expected Usage

If metaspace is expected to use 128 MiB, setting `MaxMetaspaceSize` to exactly 128 MiB may be too tight. Check actual peak and add margin. Similarly, `MaxDirectMemorySize` does not cover all library direct/native allocations.

The budget is the total envelope; individual region caps need safety margins and must not sum past the container limit.

### 5.3. Account for Auxiliary Processes

If a container runs long-lived init/side processes, log shippers, or helper processes inside the same cgroup, their memory can also count against the container limit. In Kubernetes, sidecars are separate containers with separate resource limits, yet Pod-level capacity and node pressure still need Pod/node-level consideration.

Do not budget solely for the JVM if the cgroup contains multiple processes.

## 6. Choosing `Xmx` and JVM Ergonomics in Containers

Modern JVMs can detect container/cgroup limits on supported platforms and versions. The JVM can use those limits for heap ergonomics, though the JDK, flags, and actual runtime must be verified.

### 6.1. `MaxRAMPercentage`

One way to configure heap as a percentage of memory detected by the JVM:

~~~text
-XX:MaxRAMPercentage=45
~~~

This percentage computes maximum heap from the memory source the JVM considers available. It does not automatically reserve budget for metaspace, direct buffers, stacks, JNI, or page cache.

Do not assume the JVM's default percentage suits the workload. Verify via runtime flags and measure container usage.

### 6.2. `Xms` and `Xmx`

`-Xms` sets initial/minimum heap per JVM semantics; `-Xmx` sets maximum heap. An overly large `Xms` can raise startup/steady-state memory footprint and reduce adaptability in tight containers.

Choose `Xms` based on latency/GC requirements and how the JVM commits heap; it does not always have to equal `Xmx` in tightly memory-constrained environments.

### 6.3. `UseContainerSupport`

On JDKs/Linux with container awareness support, the JVM can read cgroup limits to adjust memory and CPU ergonomics. The `UseContainerSupport` flag and cgroup detection behavior depend on JDK/vendor/version.

Do not rely merely on the JVM starting cleanly. Check:
- How much memory the JVM detects.
- Actual max heap.
- CPU count/quota seen by the JVM.
- Cgroup version and mount path.
- Active flags.

You can use:

~~~bash
java -XX:+PrintFlagsFinal -version
~~~

And tools like `jcmd VM.flags` or `VM.info` depending on the JDK.

### 6.4. Do Not Let Heap Percentage Exhaust the Native Budget

If the container limit is 2 GiB and heap percentage is set too high, maximum heap can consume most of the limit. Remaining native allocations and cgroup-charged memory will lack headroom.

Pick `MaxRAMPercentage` after budgeting off-heap regions, not before and then trying to squeeze native memory into whatever remains.

## 7. Setting Caps on Critical Regions

The following illustrative flags are not a universal configuration for every application:

~~~text
-Xms512m
-Xmx900m
-XX:MaxMetaspaceSize=128m
-XX:MaxDirectMemorySize=256m
-XX:ReservedCodeCacheSize=64m
-Xss512k
~~~

Before applying:
- Confirm the JDK and collector support the options.
- Measure peak class metadata.
- Measure direct buffer usage and native library allocations.
- Measure platform thread count.
- Check stack depth and recursion.
- Check whether Netty/drivers/agents have separate allocator caps.
- Load test inside the exact container limit.

Not all native memory has a corresponding JVM flag cap. Some regions can only be controlled through library configuration, application concurrency, or total container limits.

## 8. Observing Memory from Both the JVM and the Container

No single metric suffices to conclude a process is safe. Combine observation layers.

### 8.1. Heap

Monitor:
- Heap used, committed, and max.
- Old generation occupancy.
- Allocation rate.
- GC frequency and pauses.
- Promotion rate.
- Post-GC live set.

Heap near `Xmx` after GC can signal heap pressure; yet low heap does not prove the container has enough memory.

### 8.2. Direct and Mapped Buffers

`BufferPoolMXBean` reports count, total capacity, and memory used for JVM-exposed buffer pools. Monitor direct and mapped separately.

With Netty, check allocator metrics per version and configuration. A pooled allocator may retain memory regions for reuse after buffers are released; usage/reserved memory may not drop immediately.

### 8.3. Native Memory Tracking

Native Memory Tracking (NMT) can be enabled at JVM startup:

~~~text
-XX:NativeMemoryTracking=summary
~~~

Then use:

~~~bash
jcmd <pid> VM.native_memory summary
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff
~~~

NMT incurs overhead and does not track every allocation from every native library. It is useful for categorizing JVM native regions, yet must be cross-checked against RSS, cgroups, and library-specific metrics.

### 8.4. Thread Count and Stacks

Monitor:
- Platform thread count.
- Virtual thread count if the workload uses them.
- Thread states.
- Thread creation rate.
- Native thread creation failures.
- Stack size configuration.
- Thread dumps during starvation.

A surge in threads can push native memory up even when the heap is stable.

### 8.5. Cgroup and Process

Cross-check:
- `memory.current` and `memory.max`.
- `memory.events` and OOM kill counters.
- `memory.stat`: anon/file/kernel/slab.
- Process RSS and virtual size.
- Heap/direct/metaspace.
- Container restart count and termination reason.

When Kubernetes reports `OOMKilled`, check container `state`/`lastState` and events. Exit code 137 typically indicates `SIGKILL` but does not by itself prove cgroup OOM; cross-check `OOMKilled` and cgroup/kernel events.

## 9. Distinguishing OutOfMemory Types

| Symptom | Region involved | Signals to check |
| --- | --- | --- |
| `Java heap space` | Heap | Heap dump, live set, allocation, and GC |
| `GC overhead limit exceeded` | Heap/GC pressure | Continuous GC reclaiming very little |
| `Direct buffer memory` | NIO direct memory | `BufferPoolMXBean`, direct memory cap, `ByteBuf` lifecycle |
| `Metaspace` | Class metadata | Classloader count, dynamic class generation, `MaxMetaspaceSize` |
| `Unable to create native thread` | Native thread/resource limit | Thread count, `Xss`, PID limit, memory, `ulimit` |
| Container `OOMKilled` | Cgroup/container total | `memory.current`/`max`/`events`, native/heap/RSS |
| Native library allocation failure | Native memory | NMT, library metrics, RSS, allocator profiling |

Java `OutOfMemoryError` usually gives the JVM a chance to throw an exception and optionally write a heap dump if configured. A cgroup OOM kill can terminate the process immediately without the JVM having time to create a heap dump or run shutdown hooks.

### 9.1. A Heap Dump Does Not Explain Every Container OOM

Heap dumps describe objects on the Java heap. They do not fully show:
- Native `malloc` from libraries.
- Thread stacks.
- Off-heap direct memory.
- File cache and kernel charges.
- Memory of other processes in the cgroup.

If the heap dump shows no leak yet the container still OOMs, expand the investigation to native memory and cgroups.

### 9.2. Exit Codes and Restarts

When a process receives `SIGKILL`, shells/container runtimes typically report exit code 137. Check termination reason `OOMKilled`, events, and cgroup counters before concluding. Pod eviction due to node pressure is a different mechanism from a container exceeding its memory limit.

## 10. Memory Requests Should Be Based on Actual Usage

Requests should reflect the memory a workload requires under normal operation and representative load, accounting for peaks and stability.

Approach:
1. Run a representative workload through startup, warm-up, and steady state.
2. Measure cgroup usage, working set, RSS, and JVM pools.
3. Record peaks across batch/GC cycles.
4. Evaluate memory during autoscaling and rolling updates.
5. Choose a request aligned with expected usage and scheduling goals.
6. Check node allocatable capacity and total workload requests.
7. Adjust after observing production.

Do not use `Xmx` as the memory request. `Xmx` is the heap ceiling; requests must reflect actual container/process footprint.

## 11. Memory Limits and Headroom During GC or Load Spikes

Memory usage can spike abruptly in situations such as:
- Heap commits or allocation bursts.
- Concurrent GC needing native structures.
- Class loading/JIT warm-up.
- Many threads created at once.
- Direct buffer bursts.
- Large file mappings or page cache.
- Agents/telemetry/native libraries increasing allocations.
- Batch jobs running concurrently with request traffic.

If the budget sits right up against the limit, a brief peak can trigger an OOM kill. Headroom must be reserved for peaks and accounting fluctuations, not just averages.

### 11.1. Do Not Spend the Entire Limit on Caps

Caps for heap/direct/metaspace/code cache are individual ceilings. Their sum must not equal the container limit while ignoring thread stacks, JVM native memory, page cache, and safety margin.

A safe configuration often keeps heap maximum considerably below the limit to leave room for native memory and fluctuations.

### 11.2. Startup Has a Different Footprint from Steady State

Startup may load classes, create threads, compile code, open connections, and populate caches. Warm-up can produce peaks different from steady state. Measure cold start, warm-up, peak traffic, and shutdown; do not measure only after the service has stabilized long-term.

## 12. Sidecars, Multiple Processes, and Pod Budgets

If the JVM shares a container with auxiliary processes, the container cgroup accounts for the memory of all processes inside that container. If a Pod has separate sidecar containers, each container typically has its own requests/limits; the Pod must still be scheduled and operated based on the sum of container resources.

For example:
- Application JVM container: 2 GiB limit.
- Log/metrics sidecar: 256 MiB limit.
- Proxy sidecar: 512 MiB limit.

Total Pod demand exceeds 2 GiB even though the JVM container limit is 2 GiB. Do not merge separate container limits into one shared heap budget; allocate properly per container and verify Pod/node capacity.

## 13. Procedure for Investigating Rising Container Memory

1. Confirm actual container limit and request.
2. Check cgroup version, `memory.current`, `memory.max`, and `memory.events`.
3. Inspect `memory.stat` to distinguish anon, file, and kernel/slab.
4. Check heap used/committed/max and post-GC live set.
5. Check metaspace, code cache, and direct/mapped buffer pools.
6. Check thread count, stack size, and PID limits.
7. Enable/read NMT if configured.
8. Compare process RSS and auxiliary process memory.
9. Determine whether peaks happen at startup, batch, GC, traffic bursts, or shutdown.
10. Change one budget/limit at a time and re-run load tests.

### 13.1. Low Heap but High Cgroup Memory

Possibilities:
- Direct buffers or Netty allocator.
- Native/JNI allocations.
- Thread stacks.
- Mapped files/page cache.
- Metaspace/code cache.
- Auxiliary processes or kernel charges.

Do not increase `Xmx` in this situation. First identify which memory region is growing.

### 13.2. High Heap and Cgroup Near Limit

Possibilities:
- Heap budget is too large.
- Live set grew or there is a leak.
- Allocation bursts triggered heap commits.
- Native budget was omitted.
- Thread/direct memory grew concurrently.

Inspect post-GC live set, allocation rate, GC logs, and off-heap regions before deciding whether to raise or lower `Xmx`.

### 13.3. Container OOM Without JVM Logging `OutOfMemoryError`

The kernel may have killed the process before the JVM detected or handled an allocation failure. Check `OOMKilled`, `memory.events`, node pressure, and cgroup accounting. A heap dump may not exist because the JVM never had a chance to write one.

## 14. Common Pitfalls

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Setting `Xmx` equal to container limit | Native memory pushes cgroup past limit | Budget every region plus headroom |
| Treating request as a hard cap | Misunderstanding scheduling and runtime enforcement | Distinguish request from limit |
| Monitoring only heap used | Missing direct/native/page cache | Monitor cgroup and JVM pools |
| Summing reserved memory as RSS | Misestimating footprint | Distinguish reserved/committed/resident |
| Ignoring thread stacks | Native memory grows with thread count | Bound threads and budget `Xss` |
| Setting `MaxDirectMemorySize` and assuming all native memory is capped | JNI/Netty/native allocators can still allocate separately | Check allocator/library configs |
| Leaving no safety headroom | Short peaks cause OOM kills | Keep margin and test bursts |
| Using heap dumps to diagnose every OOM | Missing native/cgroup charges | Combine NMT, RSS, and cgroup |
| Raising requests to fix container OOM | Does not alter hard limit | Adjust limit and process budget |
| Relying on exit code 137 to conclude OOM | May confuse `SIGKILL` with other causes | Check `OOMKilled` and kernel/cgroup events |
| Ignoring auxiliary processes | Container budget underestimated | Measure all processes in cgroup |
| Measuring only steady state | Missing startup/warmup/batch peaks | Measure the entire lifecycle |

## 15. JVM/Container Budgeting Checklist

- [ ] Identify each container's memory request and memory limit.
- [ ] Identify cgroup v1/v2 and actual accounting paths.
- [ ] Do not set `Xmx` equal to memory limit.
- [ ] Budget heap, metaspace, code cache, and thread stacks.
- [ ] Budget direct/mapped buffers and native allocators.
- [ ] Account for JNI, JVM/GC/JIT structures, and native libraries.
- [ ] Account for file cache, kernel charges, and auxiliary processes.
- [ ] Keep safety headroom for bursts and measurement tolerances.
- [ ] Check `UseContainerSupport` and JVM ergonomics per JDK.
- [ ] Verify `MaxRAMPercentage`, `Xms`, `Xmx`, and runtime caps.
- [ ] Measure heap, direct/mapped pools, metaspace, threads, and NMT.
- [ ] Measure cgroup `memory.current`/`max`/`events`/`stat` and RSS.
- [ ] Distinguish Java `OutOfMemoryError` from cgroup OOM kills.
- [ ] Measure startup, warm-up, steady state, peak traffic, and shutdown.
- [ ] Load test inside exact container limits and expected replica counts.

Memory requests help Kubernetes schedule; memory limits are cgroup boundaries; and `Xmx` bounds only the Java heap. A stable JVM in a container requires budgeting heap, metaspace, code cache, thread stacks, direct/mapped buffers, GC/JIT, JNI/native libraries, file cache, and auxiliary processes while keeping headroom. By measuring both JVM pools and cgroup accounting alongside OOM events, operations teams can separate heap pressure from native/container pressure and set limits suited to real workloads.
