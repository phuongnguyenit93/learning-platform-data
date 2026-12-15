# Container memory limits and process-wide budgeting in Java 27

A Java service running in Docker or Kubernetes can be terminated with **`OOMKilled` even when the heap chart has not reached `-Xmx`**. Conversely, an application can throw `java.lang.OutOfMemoryError: Java heap space` while the container still has plenty of memory left. These two phenomena are not contradictory: **the heap is only part of the JVM's memory**, whereas the container limit applies to all resources the kernel charges to the cgroup.

In **Java 27**, HotSpot detects Linux container resources by default, yet automatic detection **does not budget every component completely**. Operators must account for the Java heap, off-heap JVM memory, NIO direct buffers, native memory allocated by libraries, threads, page cache, and safety headroom.

This lesson belongs to the **JVM, memory, and garbage collection** chapter of **Java 27 and related topics**. It focuses on current HotSpot/JDK APIs and tools alongside Linux cgroup v2 and Kubernetes mechanics, avoiding removed JVM flags or legacy JDK heap-sizing habits.

## 1. Three distinct boundaries: heap, process, and container

Consider a Pod running a Java container with:

```text
Kubernetes memory limit:  2 GiB
JVM maximum heap (-Xmx):  1 GiB
Current Java heap used:   600 MiB
```

You cannot conclude the container is using only 600 MiB or has exactly 1,400 MiB free. At least three domains must be separated:

1. **JVM heap limit:** `-Xmx`, or the maximum size chosen automatically via JVM ergonomics. This caps space for **Java heap objects**, not the total process hard limit.
2. **Java process memory:** includes heap **plus** non-heap/native regions allocated, committed, and used by the process; at the OS level, tracked via RSS/working set or equivalent metrics.
3. **Container/cgroup-charged memory:** can include memory across **multiple processes in the same cgroup**, anonymous pages, page cache, memory-backed volumes, certain kernel memory, and other items per accounting rules.

Mental diagram:

```text
┌────────────────────────── container / cgroup ──────────────────────────┐
│  ┌────────────────────────── Java process ──────────────────────────┐  │
│  │  ┌────────── Java heap ──────────┐                               │  │
│  │  │ Objects, arrays, VT stack ... │                               │  │
│  │  └───────────────────────────────┘                               │  │
│  │  Metaspace, code cache, GC native, thread stacks, direct         │  │
│  │  buffers, FFM/JNI allocations, libc/native libraries ...         │  │
│  └──────────────────────────────────────────────────────────────────┘  │
│  Child processes (if any), charged page cache, tmpfs, kernel ...       │
└────────────────────────────────────────────────────────────────────────┘
                         ↑
           memory limit enforced at cgroup level
```

**Core rule:** `-Xmx=1g` **does not mean** the Java process uses at most 1 GiB, and `limit: 2Gi` **does not mean** 2 GiB is available for the Java heap.

## 2. Kubernetes memory request is not a memory limit

In Kubernetes:

| Setting | Primary role | What not to infer |
| --- | --- | --- |
| `resources.requests.memory` | Requested resource for scheduler placement; affects QoS/eviction | Not a hard memory cap on the container |
| `resources.limits.memory` | Memory limit enforced by kernel/container runtime | Not a heap-only limit |
| `-Xmx` or `-XX:MaxRAMPercentage` | Sets the Java heap ceiling in the JVM | Does not cap native regions |
| `-XX:MaxDirectMemorySize` | Caps a subset of NIO direct-buffer allocations | Does not cap all FFM/JNI/native memory |

A container with a 512 MiB request and 2 GiB limit can use **more than 512 MiB** if node resources and policies permit. Yet as usage nears the cgroup limit, the kernel may reclaim memory; if pressure persists, the container can be **OOM-killed**.

Memory-limit enforcement is **reactive**: do not expect the container to fail predictably at the exact allocation crossing one static byte count. Kernel reclaim, swap policy, and cgroup accounting decide when to kill.

### 2.1. Units must be written explicitly

```yaml
resources:
  requests:
    memory: "1Gi"
  limits:
    memory: "2Gi"
```

This is an **illustrative YAML snippet** inside a container's `resources` section, not a full Deployment manifest.

In Kubernetes:

- `1Gi` = 1,024 MiB (binary units).
- `1Mi` = 1,048,576 bytes.
- `M` and `G` are decimal suffixes, **different from** `Mi` and `Gi`.
- Never convert MiB mentally using `M` and expect both limits to match.

Depending on namespace policies like `LimitRange`, Kubernetes can also inject default requests/limits. When troubleshooting, inspect **the Pod's effective configuration after admission**, not only the initial YAML file.

## 3. Linux cgroup v2: source of truth for quotas and usage

On Linux with **cgroup v2**, commonly inspected files in the cgroup directory include:

| File | Meaning | Notes |
| --- | --- | --- |
| `memory.max` | Hard memory limit; `max` means unlimited at this cgroup level | An ancestor cgroup may still enforce a limit |
| `memory.current` | Memory **currently charged** to the cgroup and its descendants | Not synonymous with JVM-only RSS |
| `memory.peak` | Peak usage if supported by the kernel | Check counter lifecycle |
| `memory.events` | Counters such as `high`, `max`, `oom`, `oom_kill` | May include child cgroup events depending on file |
| `memory.events.local` | Local event counters for this cgroup | Useful when isolating inheritance |
| `memory.stat` | Breakdown of categories like `anon`, `file`, `kernel` | Do not mechanically sum every line |
| `memory.swap.max` | Cgroup swap limit policy | Does not replace `memory.max` |

Example inspection inside a Linux container, **when the cgroup root is mounted at the common path**:

```sh
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.stat
```

If `memory.max` returns:

```text
2147483648
```

then the hard limit equals 2 GiB (2,147,483,648 bytes).

**Do not assume** every container exposes `/sys/fs/cgroup/memory.max` at that exact path. Verify the process's cgroup, mount path, ancestor cgroups, and whether cgroup v1 or v2 is active. On cgroup v1, file names and stats **differ**.

### 3.1. cgroup memory.current is not "heap in use"

`memory.current` can include:

- Anonymous memory of the process.
- File-backed pages/page cache charged to the cgroup.
- In-RAM filesystem data, such as `tmpfs`.
- Kernel structures per Linux accounting rules.
- Child or descendant processes billed to that cgroup.

Consequently, you can observe:

```text
JVM heap used:         750 MiB
JVM heap committed:    1,024 MiB
Java process RSS:      1,350 MiB
cgroup memory.current: 1,510 MiB
```

These numbers are **examples**, not a required ordering invariant. They measure **different quantities**. Page sharing, page cache, child processes, and kernel memory charging can all introduce gaps.

### 3.2. Ancestor cgroup limits

If a process's cgroup shows `memory.max=max` while an **ancestor cgroup** has a hard limit, the application still faces pressure/limits from the ancestor. Never conclude "the container has no limit" from a child-level file if the runtime arranges cgroup hierarchies differently.

Kubernetes also separates limits per container/Pod depending on configuration. **A sidecar in another container** typically gets its own cgroup limit; do not add a sidecar's RSS into the Java container's **container limit** as if they shared one cgroup. Still, total resources at the **Pod/node level** must be managed.

## 4. How does Java 27 detect containers?

On **Linux HotSpot**, `-XX:+UseContainerSupport` is **enabled by default**. The JVM reads supported container limits to infer available memory and CPUs, sizing the heap and certain runtime thread pools accordingly.

This helps, with clear limits:

1. The JVM must run on a build and platform supporting the relevant container-detection mechanism.
2. Observed JVM numbers can differ from YAML limits due to cgroup hierarchy, missing limits, or host configuration.
3. Container awareness guides **default** sizing; it is **not a governor on total RSS**.
4. If you set an explicit `-Xmx`, the JVM does not automatically shrink it simply because the container limit is lower.

Inspect inside the running Linux image:

```sh
java -version
java -XshowSettings:system -version
java -XshowSettings:vm -version
java -Xlog:os+container=trace -version
```

- `-XshowSettings:system` prints system/container metrics (Linux).
- `-XshowSettings:vm` prints VM settings, including heap values.
- `-Xlog:os+container=trace` diagnoses **how HotSpot detects** container CPU/memory; use trace level during investigation rather than leaving excessive logging on permanently.

Depending on container image, cgroup mounts, and permissions, not all diagnostic tools are present inside every image. Never pass `-XX:-UseContainerSupport` to "fix" heap sizing without identifying root cause: disabling container detection can make the JVM size against host RAM and increase `OOMKilled` risk.

## 5. Heap ergonomics: `-Xmx` and `-XX:MaxRAMPercentage`

When **`-Xmx` is omitted**, HotSpot applies *ergonomics* rules to compute maximum heap from detected resources and related flags.

Key flags:

| Flag | Meaning | Notes |
| --- | --- | --- |
| `-Xmx<size>` | Sets maximum Java heap size | Size from full-process budget, not full container limit |
| `-Xms<size>` | Sets initial/minimum heap size per JVM policy | Affects committed memory/GC |
| `-XX:MaxRAMPercentage=<percent>` | Sets heap ceiling as a share of JVM-detected available memory, subject to ergonomics constraints | Defaults to 25% on JDK 27 HotSpot |
| `-XX:InitialRAMPercentage=<percent>` | Influences auto-computed initial heap | Do not treat as an RSS cap |
| `-XX:MinRAMPercentage=<percent>` | Used in sizing rules for **small heaps** | Does not mean "minimum heap size" |
| `-XX:MaxRAM=<size>` | Affects RAM value used by heap ergonomics | Not an OS process memory limit |

Two alternative strategies for a 2 GiB container:

**Strategy A: explicit fixed heap ceiling**

```sh
java -Xms256m -Xmx1024m -jar app.jar
```

**Strategy B: percentage of JVM-detected memory**

```sh
java -XX:MaxRAMPercentage=50.0 -jar app.jar
```

If the JVM detects roughly 2 GiB and other heuristics allow, 50% yields **roughly** a 1 GiB heap. Still, **never treat this percentage multiplication as an exact guarantee** across all collectors, small heaps, architectures, or flag combinations.

**Never treat `-Xmx` and `MaxRAMPercentage` as two independent ceilings splitting a budget.** Once `-Xmx` is specified, it directly sets the maximum heap; percentage flags do not reduce it further.

### 5.1. The 25% default is not optimal for every service

JDK 27 `java` documentation notes the default `MaxRAMPercentage=25`. That does not mean 25% fits every service: heap-heavy apps may need a larger share for heap, while apps heavy on JNI/FFM/direct buffers may need a **much smaller heap share**.

Choose based on **measured live set, peak heap, GC behavior, and off-heap/native memory**. Never blindly bump the default to 80–90% just because the service "runs Java."

### 5.2. Automatic collector choice does not solve OOM

Per JDK 27 GC guidance, HotSpot selects **G1** by default when no collector is specified. G1, ZGC, or others have their strengths, yet **every collector consumes resources beyond application payload**.

Switching collectors can shift **native/GC overhead, commit behavior, and latency**, without turning a container limit into a Java heap limit. Keep the default collector prior to tuning unless evidence calls for a change.

## 6. Memory budgets must cover the entire process

A practical planning model:

```text
M_limit
  >= M_heap
   + M_direct_buffers
   + M_class_metadata_and_code
   + M_thread_stacks
   + M_gc_and_other_native
   + M_extra_cgroup_charges
   + M_safety_headroom
```

Where:

- `M_limit` is the **effective cgroup/container limit** to respect.
- `M_heap` should target **peak committed heap**, not just post-GC heap used.
- `M_direct_buffers` budgets NIO direct buffers and similar inventoried regions.
- `M_class_metadata_and_code` covers metaspace, class metadata, and JIT code cache.
- `M_thread_stacks` covers platform thread stacks and related thread overhead.
- `M_gc_and_other_native` covers GC structures, compiler/runtime, malloc, native libraries, FFM/JNI allocations...
- `M_extra_cgroup_charges` covers charges outside the Java process when present, such as `tmpfs`, file cache, or child processes in the cgroup.
- `M_safety_headroom` absorbs bursts, estimation error, and operational variance.

**This is a budgeting model, not an accounting formula for summing raw dashboard metrics.** Some metrics **overlap** (e.g., direct buffers already sit inside RSS and certain native stats; committed heap also appears in NMT totals). To avoid double-counting, build estimates from **non-overlapping groups**, then verify against process/cgroup metrics.

## 7. Example budget breakdown for a 2 GiB container

Assume **one primary Java service**, no large native helper processes, and a memory limit of **2 GiB = 2,048 MiB**. Here is an **initial budget for load testing**, not a finalized production tuning recipe:

| Group | Illustrative budget |
| --- | ---: |
| Maximum Java heap | 1,024 MiB |
| NIO direct buffers | 192 MiB |
| Class metadata/metaspace | 160 MiB |
| JIT code cache and related areas | 96 MiB |
| Platform thread stacks and thread-native | 128 MiB |
| GC structures, JVM runtime, JNI/FFM/other native | 128 MiB |
| File cache, tmpfs, or charged auxiliary processes | 64 MiB |
| **Headroom** | **256 MiB** |
| **Total budget** | **2,048 MiB** |

These numbers add up to demonstrate **group-based planning**, not Java 27 defaults or hard guarantees that each group stays capped at its figure.

A JVM configuration to **test** could be:

```sh
java \
  -Xms256m \
  -Xmx1024m \
  -XX:MaxDirectMemorySize=192m \
  -jar app.jar
```

Notes:

- `-Xmx1024m` caps the heap, and `MaxDirectMemorySize=192m` caps a class of NIO direct-buffer allocations.
- **None of the flags above** puts a hard cap on **all** metaspace, thread stacks, GC overhead, FFM memory, or page cache.
- The row "Metaspace 160 MiB" is a **test budget estimate**, not a command to set `-XX:MaxMetaspaceSize=160m`. Capping too low arbitrarily can trigger `OutOfMemoryError: Metaspace`.
- If peak RSS/cgroup usage still nears 2 GiB, revise budgets and concurrency rather than assuming paper headroom holds.

### 7.1. Subtracting backward from the limit

An easier decision pattern:

```text
Limit:                                2048 MiB
Minus estimated non-heap/native/cache: 768 MiB
Minus desired headroom:                256 MiB
------------------------------------------------
Candidate heap budget to test:        1024 MiB
```

If real measurements show non-heap needs **1,050 MiB** at peak, a 1,024 MiB heap budget no longer fits. Adjust settings, cut usage, raise the container limit, or redesign task memory.

### 7.2. Heap ratio is a workload-driven decision

| Workload | What to consider |
| --- | --- |
| Simple API, many Java objects, little direct/native | Can allocate a relatively higher share to heap |
| Heavy TLS/network direct buffers | Reserve explicit direct/native budget; do not let heap take nearly everything |
| JNI, FFM, image/media native libraries | Measure native memory separately; `MaxDirectMemorySize` does not govern it all |
| Many platform threads | Budget stacks and runtime overhead |
| Many virtual threads | Stack chunks live mainly on heap, yet task-local objects, native I/O, and downstream resources still cost memory |
| Java agents, dynamic class loading, proxy/code gen | Monitor metaspace, code cache, and class loaders |
| `tmpfs` or memory-backed `emptyDir` | Count file-backed pages charged to the container/cgroup |

There is no "best heap percentage" that works everywhere.

## 8. Heap used, committed, maximum, and RSS: do not use interchangeably

At the JVM level, each metric has a specific meaning:

```text
Heap used       = memory occupied by Java objects per JVM statistics
Heap committed  = heap capacity the JVM has committed from the OS
Heap max        = ceiling the JVM may use for heap
Native reserved = virtual address range reserved, possibly uncommitted/untouched
RSS             = pages resident in RAM billed to a process by the OS
```

Example:

```text
Heap max:       1024 MiB
Heap committed:  768 MiB
Heap used:       420 MiB
Process RSS:     990 MiB
```

These four numbers **need not be equal**. Committed heap does not mean all pages are resident, and RSS can include **native, shared mappings, and heap pages**.

### 8.1. Reserved does not mean consumed memory

Native Memory Tracking (NMT) separates **reserved** from **committed**:

- `reserved`: **virtual address space** set aside for potential use.
- `committed`: memory the JVM has committed through its allocator.

Never add up `reserved` numbers and claim the process used that much real RAM. Conversely, high committed **is not an exact RSS measure** either: residency, sharing, page cache, and memory mappings all affect actual physical memory.

### 8.2. Use post-GC heap to evaluate live set

If the app runs GC regularly yet **post-GC heap used** creeps upward over time, real live data or retention is growing. If heap used stays steady while container memory rises, investigate native, direct, page cache, or helper processes.

A single measurement right after startup **is not enough**. Compare startup, warm-up, steady state, peak, and wind-down.

## 9. Off-heap memory components frequently overlooked

| Component | Usage example | Observation/limit |
| --- | --- | --- |
| Metaspace/class metadata | Classes, class loaders, framework proxies | NMT Class/Metaspace, class loading metrics; `MaxMetaspaceSize` if justified |
| Code cache | JIT-compiled code | NMT Code, `jcmd Compiler.codecache` where supported |
| GC native structures | Collector bookkeeping, marking/remsets, worker state | NMT GC; depends on collector and heap |
| Platform thread stacks | Request/worker/GC/JIT threads | NMT Thread, OS thread count; `-Xss` affects Java platform thread stacks |
| Direct `ByteBuffer` | Networking, NIO, framework buffers | `BufferPoolMXBean`, `MaxDirectMemorySize` |
| Memory-mapped files | `FileChannel.map`, native mappings | OS/process mappings, page cache, RSS/cgroup |
| FFM/JNI/native allocations | `Arena.allocate`, C libraries | NMT sees only JVM-tracked parts; OS/native profilers for external libs |
| Java agents/profilers | Instrumentation, tracing, sampling | Can grow heap, metaspace, or native |
| Auxiliary processes | Shell helpers, codecs, CLIs in same cgroup | OS/cgroup metrics |
| `tmpfs`/memory-backed volume | Temp files in RAM | `memory.stat`, volume size, quotas |

An important reality: **not every item in this table has a hard-cap JVM flag**. For third-party native code, you may need library configuration or application-level bounds.

## 10. Direct memory differs from FFM/JNI memory

JDK 27 docs describe `-XX:MaxDirectMemorySize` as capping total size of **NIO direct-buffer allocations** managed through relevant `java.nio` mechanisms.

Example:

```sh
java -Xmx1024m -XX:MaxDirectMemorySize=192m -jar app.jar
```

Do not assume this flag blocks:

- Memory allocated via `java.lang.foreign.Arena.allocate(...)`.
- `malloc` calls inside JNI/C libraries.
- Memory mappings/file cache in all forms.
- Metaspace, code cache, and platform thread stacks.

These areas have separate contracts. If an app uses FFM with many native segments, **lifetime management** (e.g., properly closing confined/shared `Arena`s) and bounding concurrent tasks/chunks matter more than setting a flag for NIO buffers.

### 10.1. Direct buffer metrics are not all native memory either

`BufferPoolMXBean` exposes `count`, `memoryUsed`, and `totalCapacity` for JVM-tracked buffer pools (such as `direct` or `mapped`).

However:

- Not every malloc/JNI/FFM allocation passes through these pools.
- `memoryUsed` and `totalCapacity` measure different quantities.
- Avoid adding direct buffer memory onto a native total that already includes it when building detailed breakdowns.

## 11. Threads and stack memory: platform vs. virtual

### 11.1. Platform thread stacks

A platform thread normally has a stack backed by an OS thread. Initial estimate:

```text
Stack budget ≈ number_of_platform_threads × per_thread_stack_footprint
```

Yet **actual footprint** does not necessarily equal `-Xss` times thread count because reserved, committed, and RSS differ; guard pages, native thread metadata, and overhead also exist.

`-Xss` configures HotSpot Java thread stack size. **Setting it too low** risks `StackOverflowError`; keeping many threads alive still carries overhead. When scaling concurrency, monitor thread counts and NMT Thread rather than heap alone.

### 11.2. Virtual thread stacks cannot be calculated like platform stacks

Virtual threads in modern Java store most **stack frames/stack chunks** as objects on the Java heap. Therefore, do not multiply `virtual thread count × -Xss` to estimate native memory.

Still, each virtual thread involves:

- Task metadata, state, objects, and stack chunks.
- Captured data, `ThreadLocal`/contexts if used.
- I/O state, futures, timeouts, buffers, or framework state.
- Downstream resources held or awaited by the task.

**Tens of thousands of virtual threads are not free in memory.** If every task holds a large buffer or awaits a connection, heap/native/cgroup memory can climb fast.

## 12. Metaspace, class loading, JIT, and GC overhead

**Metaspace** manages class metadata outside the Java heap. Systems using many class loaders, dynamic proxies, or bytecode generation can grow metaspace even while heap used remains flat.

`-XX:MaxMetaspaceSize=<size>` caps metadata space per HotSpot contract; this is a **risky option** if set below real needs.

`-XX:MetaspaceSize` primarily relates to the threshold triggering garbage collection due to class metadata pressure; it **is not a hard cap** like `MaxMetaspaceSize`.

**Code cache** stores JIT-compiled machine code. **GC native structures** support the collector and can scale with heap layout and collector choice.

When budgeting:

1. Measure metaspace/class loading at steady state and after warm-up.
2. Add margin if the app uses agents or hot-reload/dynamic class loading.
3. Monitor NMT Code and GC instead of assuming overhead is always 10% of heap.
4. Never set ultra-low metaspace/code cache caps to "save RAM" without testing your workload.

## 13. Page cache, tmpfs, and memory-backed volumes

Container memory serves more than the Java process:

- Kernel-cached file-backed pages can be charged to the cgroup.
- `tmpfs` or memory-backed `emptyDir` in Kubernetes consumes memory counted against container/Pod limits per usage rules.
- A program writing temporary files in RAM can push `memory.current` up while Java heap used barely moves.

This matters for:

- HTTP uploads/downloads staging to temporary files.
- Extracting archives, build artifacts, generated reports.
- Image, video, or ML pipelines with intermediate files.
- Java services writing heap dumps, thread dumps, or profiler outputs onto RAM-backed filesystems.

Never treat "using files" as zero memory cost. At the same time, do not treat **all page cache as non-reclaimable**: the kernel can reclaim some clean file cache under pressure depending on page types and policy.

When using `emptyDir.medium: Memory`, consider setting `sizeLimit` and monitoring volume usage; a large RAM volume can trigger container OOM even while JVM heap remains modest.

## 14. Observing memory from inside Java via standard APIs

For lightweight, self-contained telemetry, use `MemoryMXBean` and `BufferPoolMXBean`. Neither measures the entire cgroup, yet both provide a helpful JVM view.

Create `MemoryBudgetProbe.java`:

```java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryUsage;
import java.util.List;

public final class MemoryBudgetProbe {

    private MemoryBudgetProbe() {}

    private static String mib(long bytes) {
        if (bytes < 0) {
            return "unknown";
        }
        return String.format("%.1f MiB",
                bytes / (1024.0 * 1024.0));
    }

    private static void showUsage(String label, MemoryUsage usage) {
        System.out.printf(
                "%s: used=%s, committed=%s, max=%s%n",
                label,
                mib(usage.getUsed()),
                mib(usage.getCommitted()),
                mib(usage.getMax())
        );
    }

    public static void main(String[] args) {
        Runtime runtime = Runtime.getRuntime();
        MemoryMXBean memory = ManagementFactory.getMemoryMXBean();

        System.out.println("Available processors: "
                + runtime.availableProcessors());
        System.out.println("Runtime.maxMemory(): "
                + mib(runtime.maxMemory()));

        showUsage("Heap", memory.getHeapMemoryUsage());
        showUsage("Non-heap", memory.getNonHeapMemoryUsage());

        List<BufferPoolMXBean> pools =
                ManagementFactory.getPlatformMXBeans(
                        BufferPoolMXBean.class);

        for (BufferPoolMXBean pool : pools) {
            System.out.printf(
                    "Buffer pool %s: count=%d, used=%s, capacity=%s%n",
                    pool.getName(),
                    pool.getCount(),
                    mib(pool.getMemoryUsed()),
                    mib(pool.getTotalCapacity())
            );
        }

        System.out.println("Heap used is not container memory!");
    }
}
```

Compile/run on JDK 27:

```sh
javac -encoding UTF-8 MemoryBudgetProbe.java
java -Xms128m -Xmx512m MemoryBudgetProbe
```

**Output depends on the environment**; for example, `Runtime.maxMemory()` may be close to 512 MiB, while `heap committed` and `heap used` normally differ. No exact output is fixed because figures vary with JDK build, class loading, heap ergonomics, and runtime timing.

### 14.1. Limitations of this measurement

`MemoryMXBean` does not cover all native allocations. `BufferPoolMXBean` does not measure all JNI/FFM memory. `Runtime.maxMemory()` is not "free memory in the container." Compare these numbers against:

- JVM NMT/GC metrics.
- OS process RSS and thread counts.
- cgroup `memory.current`, `memory.stat`, `memory.events`.
- Kubernetes Pod metrics/states across the workload lifecycle.

## 15. Native Memory Tracking (NMT): looking inside the JVM

**Native Memory Tracking** lets HotSpot report JVM-tracked memory areas: Java Heap, Class, Thread, Code, GC, Compiler, and other categories.

Enable at startup for diagnosis:

```sh
java -XX:NativeMemoryTracking=summary -jar app.jar
```

Or for deeper breakdown:

```sh
java -XX:NativeMemoryTracking=detail -jar app.jar
```

While the process runs, from an environment with `jcmd` and attach permissions:

```sh
jcmd -l
jcmd <pid> VM.native_memory summary
jcmd <pid> VM.native_memory baseline
jcmd <pid> VM.native_memory summary.diff
```

`<pid>` is a placeholder for the actual Java PID. `summary.diff` compares current usage against the baseline. Capture the baseline at a meaningful point such as **after warm-up**, then compare across load milestones.

**NMT is off by default.** Oracle notes NMT can incur noticeable performance/metadata overhead (docs cite roughly 5–10% in typical cases), so reserve it for investigative environments rather than leaving `detail` always on in production.

### 15.1. NMT does not measure total RSS

NMT tracks areas the JVM manages and accounts for; it **does not fully observe** memory allocated by third-party native code outside the JVM.

If:

```text
cgroup memory.current climbs
NMT committed stays nearly flat
```

check further for:

- JNI/C libraries calling `malloc`.
- Memory-mapped files and page cache.
- `tmpfs`/memory-backed volumes.
- Child processes.
- Divergence among committed, resident, and cgroup accounting.

**Do not subtract `RSS` from `NMT Total reserved` and call the gap a "memory leak."** Those two figures have different semantics.

## 16. jcmd, GC logs, and JVM flags

Common JDK 27 diagnostic commands:

```sh
jcmd <pid> VM.version
jcmd <pid> VM.flags
jcmd <pid> GC.heap_info
jcmd <pid> VM.native_memory summary
```

These commands **depend on JVM/JDK, attach permissions, and image tooling**. You can inspect supported commands with:

```sh
jcmd <pid> help
```

To inspect flags HotSpot resolves inside **the same container image/runtime**:

```sh
java -XX:+PrintFlagsFinal -version
```

In the output, check flags like `MaxHeapSize`, `InitialHeapSize`, `MaxRAMPercentage`, `UseContainerSupport`, and `MaxDirectMemorySize`. Some values are ergonomics-derived rather than explicitly passed; interpret them alongside container limits.

### 16.1. GC logs explain heap pressure

Example enabling GC logging with current Unified Logging:

```sh
java -Xlog:gc*:stdout:time,level,tags -Xmx1024m -jar app.jar
```

Watch:

- Pre-GC and post-GC heap used.
- GC frequency/cost.
- Peak heap occupancy.
- Pause times/throughput and relevant warnings.

GC logs **do not replace** cgroup metrics: `OOMKilled` can occur with zero `OutOfMemoryError` in GC logs, and a JVM can throw heap OOME before hitting cgroup `memory.max`.

## 17. Distinguishing Java OutOfMemoryError from container OOMKilled

These are two distinct failure modes:

| Signal | Typical meaning | Where to look |
| --- | --- | --- |
| `OutOfMemoryError: Java heap space` | Cannot allocate object within heap limit | Heap occupancy, GC, live set, `-Xmx` |
| `OutOfMemoryError: Metaspace` | Insufficient class metadata space under limit/conditions | Class loaders, dynamic generation, metaspace budget |
| `OutOfMemoryError: Direct buffer memory` | NIO direct-buffer allocation cannot be satisfied | NIO buffer pools, direct cap, cleanup/references |
| `unable to create native thread` or native allocation error | OS/native resource, thread/memory quota hit | Thread count, stacks, ulimit, native budget |
| Kubernetes `OOMKilled` | Kernel/runtime terminated process under cgroup memory pressure | `kubectl describe pod`, container last state, cgroup events |
| Exit code `137` | Usually indicates termination by SIGKILL (128 + 9) | **Not sufficient alone to prove OOM** |

**Java OOME** may be thrown by the JVM as an exception; the app may log a stack trace if able. **Container OOM kill** happens outside the JVM: the process can vanish abruptly, **with no heap dump or Java exception**.

### 17.1. Triage workflow when a Pod restarts

```sh
kubectl get pod <pod-name> -n <namespace>
kubectl describe pod <pod-name> -n <namespace>
kubectl logs <pod-name> -n <namespace> --previous
```

Replace angle-bracket placeholders with real names when running.

Check:

1. Do `Last State: Terminated` and `Reason: OOMKilled` appear?
2. What are the container's effective memory limit and request?
3. What were memory usage/working set/peak before restart?
4. Did the JVM log `OutOfMemoryError`, `GC overhead limit exceeded`, or native allocation failures?
5. Did temp files, native memory, task counts, or child processes spike?
6. Did a rollout, GC change, thread/concurrency tweak, native library, or class loading shift just before the incident?

When kernel-level proof is needed, inspect `memory.events` or node logs via authorized operations tooling. Do not assume every container image includes `kubectl` or permissions to read kernel logs.

## 18. Heap dumps and crash artifacts also consume resources

Current flags:

```sh
java \
  -XX:+HeapDumpOnOutOfMemoryError \
  -XX:HeapDumpPath=/var/diagnostics \
  -jar app.jar
```

Heap dumps can be huge, hold sensitive data, and consume disk or memory-backed filesystems. Always:

- Choose storage with sufficient capacity and data protection policies.
- Never write dumps into an unbounded `tmpfs`, worsening cgroup memory pressure.
- Never assume a dump is always written when the kernel sends SIGKILL.
- Enforce retention and access controls.

Related flags like `-XX:+ExitOnOutOfMemoryError` help automated restart policies, though they **are not a cure for memory bugs**. When changing OOME behavior, verify availability contracts, restart policies, and logging/dumping in the real environment.

## 19. Memory optimization must account for concurrency

A service with `-Xmx1024m` might run fine at 100 concurrent requests and get `OOMKilled` at 20,000 requests. Causes can include:

- Each request holding a 64 KiB buffer, session objects, or cached responses.
- Many virtual threads awaiting downstream I/O while retaining request bodies and task-local data.
- NIO direct buffers scaling with connection counts.
- Growing connection pools, TLS/session state, or native I/O.
- Large temp files/stream buffers in `tmpfs`.

Rough illustration:

```text
20,000 concurrent requests × 64 KiB buffered/request
  = 1,250 MiB of theoretical buffered data
```

This figure is **pure payload math**, excluding object headers, metadata, and copies. It shows why tweaking `-Xmx` alone cannot fix a concurrency model retaining too much data.

Countermeasures:

1. Cap request/response sizes and buffering.
2. Bound concurrency to **downstream capacity** and memory budget.
3. Apply backpressure/admission control at ingress boundaries.
4. Stream data rather than buffering whole payloads in RAM where suitable.
5. Close native/FFM/file/connection resources on exact lifetimes.
6. Load-test at production-like concurrent requests and queue depths.

### 19.1. CPU quota indirectly affects RAM too

Throttled CPUs can slow down GC/worker threads, delaying request completion and increasing in-flight work. Thus, CPU throttling can inflate **live objects and in-flight tasks**, even though each individual request uses no extra memory.

When investigating memory pressure, correlate CPU limits/throttling, request latency, queue depth, GC logs, and downstream latency together.

## 20. Two-pass sizing strategy

**Pass 1 — budget before running:**

1. Read the actual Pod/container memory limit and request.
2. Verify JDK 27 container detection works properly.
3. Pick a heap ceiling leaving room for native/non-heap/cache.
4. Inventory native components: direct buffers, FFM, JNI, stacks, agents.
5. Reserve headroom for peaks and rollout variance.

**Pass 2 — validate under load measurements:**

1. Warm up until class loading and JIT stabilize.
2. Measure heap used/committed/max, NMT committed, direct buffers, RSS, and cgroup `memory.current`.
3. Measure peaks at target load and bursts across multiple intervals, not a single sample.
4. Track `memory.events`, GC latency, throughput, and post-load memory recovery.
5. If heap starves while native has plenty of spare room, consider adjusting heap. If native/cgroup climbs, do not just raise heap.
6. Tune container limits/requests and concurrency together; check scheduling fit and cost.
7. Save configurations, charts, and load conditions as baselines for future rollouts.

Proper tuning means **finding a sustainable set of limits**, not merely scraping through one benchmark run.

## 21. Diagnostic flowchart when memory exceeds expectations

```text
Service slow / restarting / memory rising
              │
              ▼
   Container OOMKilled?
        ┌─────┴─────┐
       Yes          No
        │            │
        ▼            ▼
 Compare cgroup   Java OOME?
 peak vs limit     ┌─────┴─────┐
        │         Yes          No
        ▼          │            │
  Heap high?       ▼            ▼
  ├─ Yes → GC,   Read OOME   Measure heap, NMT,
  │  live set,   type        direct, RSS,
  │  Xmx         (heap,      cgroup trend
  └─ No →        meta,           │
     native,     direct...)      ▼
     direct,       │        Check growth vs
     tmpfs,       ▼         throughput /
     page cache, Pick       time / tasks
     child proc  right
                 subsystem
```

Measure **the right memory domain** before changing JVM flags. If the culprit is memory-backed files or native allocations, raising `-Xmx` can even make the container get `OOMKilled` sooner.

## 22. Common mistakes

| Mistake | Consequence | Fix |
| --- | --- | --- |
| Setting `-Xmx=container limit` | Leaves zero budget for JVM native/OS charges | Reserve non-heap, native, and headroom |
| Reading `heap used` as RSS | Misses committed heap and off-heap areas | Use JVM + OS + cgroup metrics |
| Thinking `MaxRAMPercentage` caps whole process | Native allocations still exceed budget | Budget whole process; measure cgroup |
| Assuming `request.memory` is a hard cap | Misunderstands scheduling/QoS | Distinguish request from limit |
| Setting `-XX:-UseContainerSupport` to "cure" OOM | JVM may size against host RAM | Verify proper container detection |
| Assuming every container has a fixed cgroup v2 path | Monitoring scripts fail across environments | Detect actual mount/cgroup path |
| Equating `memory.current` with Java RSS | Misses page cache/child process differences | Inspect `memory.stat` and process metrics |
| Summing NMT Total + RSS + direct memory | Double-counts memory | Group cleanly; use NMT for drill-down |
| Reading NMT reserved as RAM consumed | Confuses virtual address space with resident RAM | Separate reserved/committed/RSS |
| Assuming NMT sees all JNI/native malloc | Misses external allocations | Combine OS/native profilers |
| Using `MaxDirectMemorySize` to cap FFM | Off-heap outside NIO keeps growing | Manage Arena/native memory by scope |
| Confusing `MaxMetaspaceSize` with `MetaspaceSize` | Picks wrong limit | Read each flag's documented purpose |
| Setting ultra-low `-Xss` for all threads | `StackOverflowError`/harder debugging | Measure platform threads; tune with tests |
| Multiplying virtual threads × `-Xss` for native stacks | Wrong memory model | Count VT stack chunks and task data on heap |
| Raising `-Xmx` while `memory.current` nears limit | Increases `OOMKilled` risk | Find native/cache cause and raise limit if needed |
| Assuming exit 137 is always `OOMKilled` | Could be SIGKILL from another cause | Check Last State/cgroup events/node logs |
| Expecting a Java stack trace on kernel OOM kill | May leave no exception or dump | Use kernel/cgroup/Kubernetes evidence |
| Writing heap dumps into `tmpfs` carelessly | Can consume container memory budget | Pick safe storage and quotas |
| Testing one request instead of bursts | Misses peak buffer/task memory | Load-test at realistic concurrency |
| Assuming every GC collector has equal native overhead | Bad native/latency estimates | Measure per actual collector and JDK |
| Using one fixed heap ratio for all services | Starves native memory on native-heavy apps | Base ratios on each service's memory profile |

## 23. Checklist before releasing Java 27 in containers

1. **Know the container's effective memory limit?** Check Pod config post-admission and cgroup limits.
2. **Does JDK detect container limits properly?** Verify `-XshowSettings:system` and HotSpot container logs.
3. **Using fixed `-Xmx` or percentage?** Do not mix the two strategies carelessly.
4. **How does max heap compare to container limit?** Is room left for native/GC and headroom?
5. **Estimated metaspace, code cache, direct buffers, and stacks?** Measure instead of guessing from heap.
6. **Does the app use FFM/JNI or mmap?** Manage lifetimes and watch OS metrics.
7. **Are there memory-backed volumes or helper processes?** Account for their charges.
8. **What are peak platform/virtual thread counts and concurrency?** Monitor task-local buffers, queues, and downstream waits.
9. **Are GC logs and NMT available when investigating?** Know NMT's overhead.
10. **Are cgroup `memory.current`, `peak`, and `events` collected?** Align timestamps with JVM metrics.
11. **Distinguished Java OOME from kernel OOM kill?** Have an evidence-collection playbook?
12. **Do heap dumps/crash files go to safe storage?** Avoid adding memory pressure to RAM.
13. **Tested under burst load and after warm-up?** Peak memory can appear after class loading/JIT.
14. **Left headroom for rollouts, traffic shifts, and measurement variance?** Never plan right up against the limit.
15. **Tested with the exact image/JDK/collector/container runtime?** Host tests do not replace container tests.
16. **Alerting on both cgroup memory pressure and heap occupancy?** A heap-only dashboard is insufficient.

**Conclusion:** In Java 27, a container's memory limit is a **budget for every resource charged to the cgroup**, whereas `-Xmx` controls only the **Java heap**. A reliable workflow is: **verify cgroup limit → pick sensible heap → reserve room for native/non-heap and page cache → measure at peak → keep headroom**. Only after knowing which memory domain grows should you tune GC or related JVM flags.

## 24. Official documentation and references

- [The `java` Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): `-Xmx`, `-Xms`, `-XshowSettings:system`, `-XX:MaxRAMPercentage`, `-XX:+UseContainerSupport`, `-XX:MaxDirectMemorySize`, `-XX:MaxMetaspaceSize`, `-XX:NativeMemoryTracking`, container logs.
- [Java SE 27 Garbage Collection Tuning Guide — Ergonomics](https://docs.oracle.com/en/java/javase/27/gctuning/ergonomics.html): default collector/heap selection and behavior-based tuning principles.
- [Java SE 27 Troubleshooting Guide — Diagnostic Tools](https://docs.oracle.com/en/java/javase/27/troubleshoot/diagnostic-tools.html): NMT categories, reserved/committed, `jcmd`, and memory usage analysis.
- [Java SE 27 Troubleshoot Memory Leaks](https://docs.oracle.com/en/java/javase/27/troubleshoot/troubleshooting-memory-leaks.html): enabling NMT, baseline/summary.diff, and limits regarding off-JVM allocations.
- [The `jcmd` Command — JDK 27](https://docs.oracle.com/en/java/javase/27/docs/specs/man/jcmd.html): `VM.flags`, `GC.heap_info`, and `VM.native_memory`.
- [`java.lang.management.MemoryMXBean` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.management/java/lang/management/MemoryMXBean.html): heap/non-heap memory usage.
- [`java.lang.management.BufferPoolMXBean` — Java SE 27 API](https://docs.oracle.com/en/java/javase/27/docs/api/java.management/java/lang/management/BufferPoolMXBean.html): NIO buffer pool count, memory used, and capacity.
- [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): requests, limits, cgroup/OOM kills, and page cache/tmpfs.
- [Kubernetes — Assign Memory Resources to Containers and Pods](https://kubernetes.io/docs/tasks/configure-pod-container/assign-memory-resource/): Mi/Gi units, scheduling, and OOMKilled examples.
- [Linux kernel documentation — Control Group v2](https://docs.kernel.org/admin-guide/cgroup-v2.html): `memory.max`, `memory.current`, `memory.stat`, `memory.events`, and cgroup accounting.
