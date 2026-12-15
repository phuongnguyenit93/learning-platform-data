# Memory Allocation for Metaspace, Code Cache, and Stacks in Java Containers

> **Java 10 — Container Memory.** When running HotSpot in Docker or Kubernetes, **the heap is not all the memory the JVM uses**. Beyond the Java heap, the process uses **Metaspace** to store class metadata, **Code Cache** to hold JIT-generated machine code, **platform thread stacks**, along with direct buffers, GC structures, library native regions, and various system components. **`-Xmx` only limits the Java heap**, and does not carve out a guaranteed pool of "free RAM" for off-heap regions. Starting in Java 10, HotSpot gained container resource limit awareness; on modern JDKs, you must still manage the **entire memory footprint** below the cgroup limit. This lesson explains each region's role, which metrics to observe, how to calculate a budget with headroom, failure symptoms, and diagnostic workflows applicable to modern JDKs.

## 1. Objectives

After this lesson, you will be able to:

1. Distinguish **Java heap**, **non-heap memory per MXBeans**, **Metaspace**, **Compressed Class Space**, **JIT Code Cache**, **native thread stacks**, and other native allocations.
2. Understand why **`Runtime.maxMemory()`/`-Xmx` is not the cgroup hard limit** and why the OS can terminate the JVM even when the heap is not full.
3. Explain the roles of `-XX:MaxMetaspaceSize`, `-XX:MetaspaceSize`, `-XX:CompressedClassSpaceSize`, `-XX:ReservedCodeCacheSize`, and `-Xss` without confusing **reserved** with **committed** or **resident**.
4. Understand that class metadata has a lifecycle tied to class loaders, class unloading, and classloader retention/leak scenarios.
5. Understand that Code Cache serves JIT-compiled methods; a "CodeCache is full" warning does not mean the Java heap is out of space.
6. Understand that each **platform thread** stack has its own budget; increasing platform thread count or stack size can raise memory/address-space pressure.
7. Distinguish heap-backed virtual-thread stacks (Java 21+) from carrier platform thread native stacks, avoiding multiplying virtual thread count by `-Xss`.
8. Read observability sources accurately: `MemoryMXBean`, `MemoryPoolMXBean`, `BufferPoolMXBean`, `jcmd VM.metaspace`, `jcmd Compiler.codecache`, `jcmd VM.native_memory`, and Linux cgroup v2.
9. Understand that NMT tracks **HotSpot-internal** allocations but cannot substitute for cgroup `memory.current` or completely replace OS RSS/PSS.
10. Know that `OutOfMemoryError: Metaspace`, `unable to create native thread`, `StackOverflowError`, JIT code cache pressure, and Linux cgroup OOM kills have different causes and remedies.
11. Design a **memory budget** accounting for heap + Metaspace + Code Cache + thread stacks + direct buffers + GC/native/other plus **headroom**.
12. Run a complete Java 17+ program with **25 deterministic stdout lines**, using simulated data to practice budgeting.
13. Use a Java probe program and OS tools to measure a **real application** without confusing simulated data with real benchmarks.
14. Apply 16 exercises and a checklist to evaluate JVM configurations in containers on currently supported JDKs.

## 2. Java 10 Context: Container Awareness Does Not Mean Perfect Automatic Sizing of Every Memory Region

### 2.1. Where Did JVM Cgroup Awareness Come From?

**JDK 10**, through changes such as **JDK-8146115**, added support for detecting Linux container CPU/memory limits; HotSpot gained `-XX:+UseContainerSupport` and percentage-based heap sizing flags `MaxRAMPercentage`, `InitialRAMPercentage`, and `MinRAMPercentage`. These modern flags continue to be documented in **Oracle JDK 25**.

However, container detection means HotSpot **has more information** to choose defaults — it **does not automatically guarantee**:

- that all off-heap allocations stay within a fixed percentage;
- that the sum of all memory regions stays below the cgroup limit;
- that an application setting `-Xmx` equal to 100% of the limit will run safely;
- that third-party library native memory is automatically bounded by the JVM;
- that a CPU/memory limit change while the process is running automatically updates all internal settings;
- that cgroup `memory.max` can be bypassed via any JVM flag.

### 2.2. Visualizing "JVM RAM" Properly

```text
A Linux container (e.g., memory.max = 1 GiB)
┌──────────────────────────────────────────────────────────────┐
│ RAM accounted by cgroup: all tasks belonging to the cgroup   │
│                                                              │
│  ┌────────────────────────────────────────────────────────┐  │
│  │ JVM process                                            │  │
│  │                                                        │  │
│  │ Java heap                 -Xmx / MaxRAMPercentage      │  │
│  │ Metaspace + class space   -XX:MaxMetaspaceSize         │  │
│  │ JIT Code Cache            -XX:ReservedCodeCacheSize    │  │
│  │ Platform thread stacks    -Xss                         │  │
│  │ Direct NIO buffers        -XX:MaxDirectMemorySize      │  │
│  │ GC/compiler/native libs   additional allocations       │  │
│  └────────────────────────────────────────────────────────┘  │
│  Other processes, page cache/file-backed pages, kernel, ...  │
└──────────────────────────────────────────────────────────────┘
```

This is a **conceptual diagram**, not an exact sum of `reserved` values. On Linux, memory pages can be resident, shared, reclaimable, or file-backed; cgroups have their own accounting rules. A Java subsystem limit may be **reserved virtual address space**, not actual RAM currently in use.

### 2.3. Which Limit Governs What?

| Source | Meaning | Do not confuse with |
| --- | --- | --- |
| `-Xmx512m` | JVM heap has a maximum limit around 512 MiB | Does not cap total native + heap |
| `-XX:MaxRAMPercentage=50` | Basis for **automatic heap sizing** from JVM-detected RAM when no override applies | Does not mean all other components safely fit in the remaining 50% |
| `-XX:MaxMetaspaceSize=...` | Limits Metaspace class metadata | Does not limit GC, code cache, stacks, or direct buffers |
| `-XX:ReservedCodeCacheSize=...` | Ceiling on the code cache region for compiled code | Does not reflect resident RAM used |
| `-Xss1m` | Java stack size of a **platform thread**, platform-dependent | Not a strict 1 MiB of resident RAM multiplied per thread |
| cgroup v2 `memory.max` | Hard memory limit of the cgroup at that level | Not equivalent to `Runtime.maxMemory()` |
| cgroup v2 `memory.current` | Memory currently accounted by the controller, typically including items outside process heap | Not identical to NMT committed or JVM nonheap used |
| Linux `VmRSS` / `smaps_rollup` | Process resident memory metrics | Does not automatically cover all page cache or the entire cgroup |

**No single row above suffices to conclude a memory configuration is safe.** Inspect JVM flags, memory pool usage, cgroup counters, and the state of other container components together.

## 3. Four Metric Layers: Used, Reserved, Committed, Resident

A major cause of memory misunderstandings is using the single word **"used"** for different units and semantics.

### 3.1. Used — Actively Used by the Subsystem

For example, `MemoryUsage.getUsed()` on a memory pool describes how much memory **the subsystem reports as in use** via JMX, such as bytes of class metadata or compiled code.

Do not equate a "used" number directly to physical resident RAM right away. The JVM may retain free space inside committed chunks, and the OS manages residency separately.

### 3.2. Reserved — Virtual Address Space Set Aside

HotSpot can **reserve** a very large virtual address space range for future growth. For instance, **Compressed Class Space** on 64-bit HotSpot is commonly pre-reserved at a default size around **1 GiB** per Oracle JDK 25 docs.

**Reserving 1 GiB does not mean the JVM just consumed 1 GiB of the container's physical RAM.** RAM is only consumed as pages are committed/touched under actual OS accounting. Never take NMT's total reserved and compare it straight against `memory.max` to conclude an OOM is guaranteed.

### 3.3. Committed — Memory Committed by the VM/OS

"Committed" in HotSpot reporting describes memory committed for a subsystem's operation under VM semantics. It is **not** a perfect measurement of kernel-resident physical pages.

For instance, NMT documentation notes that stacks can be marked committed in HotSpot while the OS has not necessarily committed/made resident all corresponding stack pages. Cross-check with RSS/PSS/cgroup when true footprint is the goal.

### 3.4. Resident — Actual Pages Currently in RAM per the OS

Process **RSS** measures resident pages mapped into the process; **PSS** apportions shared pages across processes. **cgroup `memory.current`** tracks memory attributed to the cgroup and its descendants per kernel rules, including anonymous memory, file/page cache, and some kernel memory.

Thus, you can observe:

```text
Reserved virtual address space: very large
Committed VM memory:            lower than reserved
Resident process RSS:           differs from committed
Cgroup memory.current:          also includes page cache/kernel/other processes
```

**There is no simple equality** `RSS = NMT committed = heap used + metaspace used + code cache used`. Presenting a total by adding metrics with different semantics constitutes double-counting and/or omission.

## 4. Metaspace: HotSpot's Storage for Class Metadata

### 4.1. What Does Metaspace Hold?

**Metaspace** is the HotSpot region for **metadata describing Java classes**, such as VM runtime structures representing classes, methods, and constant pools. In modern JDKs, class metadata is managed in **native memory**, not as ordinary Java objects inside the `-Xmx` heap.

**Do not lump everything class-related into Metaspace:** `java.lang.Class` objects, arrays, reflection objects, or application data can still live on the Java heap, while HotSpot native metadata lives in its managed area. A library may hold a `ClassLoader` object on the heap and thereby indirectly keep native metadata alive for classes loaded by that loader.

### 4.2. Metaspace Scales with Classes and Class Loaders

Metaspace tends to grow when:
- The application loads many classes from frameworks/libraries.
- Class loaders generate dynamic classes, bytecode, proxies, or instrumentation.
- The application hot-reloads repeatedly, or hosts multiple tenants/plugins with separate class loaders.
- Loaders are not garbage-collected/unloaded according to their lifecycle.

Class metadata can be reclaimed when classes/classloaders become eligible for **class unloading**, depending on GC, reachability, and environment. Metaspace is not specified as an "append-only cache that never shrinks"; however, steady growth across reloads signals a need to inspect retained `ClassLoader` references.

**Do not rely on `System.gc()` to guarantee immediate class unloading**, because GC behavior belongs to the JVM and can be disabled or tuned differently. If metadata grows per reload, investigate object retention/the classloader graph before raising the memory limit.

### 4.3. The `-XX:MaxMetaspaceSize` Flag

```bash
java -XX:MaxMetaspaceSize=256m -jar app.jar
```

This is a **sample command**, runnable only when a valid `app.jar` exists. The flag sets a **ceiling** on class metadata permitted by HotSpot, not a pinned amount of resident RAM.

Key considerations:
- Setting it too small can trigger **`java.lang.OutOfMemoryError: Metaspace`**.
- Setting it very large does not mean the JVM will consume that entire amount.
- Leaving it unset allows metadata to expand per demand and environment capacity, not an automatic safety cap protecting the whole cgroup.
- Raising the ceiling helps workloads with legitimately many classes, yet with a classloader leak it usually only **delays the error**.
- `MaxMetaspaceSize` does not cover GC structures, Code Cache, thread stacks, or native buffers.

**On modern JDKs, use `MaxMetaspaceSize` to bound class metadata; do not follow legacy PermGen guides.** HotSpot removed Permanent Generation for class metadata starting in JDK 8.

### 4.4. `-XX:MetaspaceSize` Is Not "Metaspace Max"

The `-XX:MetaspaceSize` flag relates to a **high-water-mark threshold** that prompts the JVM to consider a GC cycle to clean up class metadata. It is **not** synonymous with a hard maximum for Metaspace.

Example:

```text
-XX:MetaspaceSize=64m
-XX:MaxMetaspaceSize=256m
```

These are two distinct goals:
- `MetaspaceSize` influences the management/GC trigger threshold, adjustable by the runtime.
- `MaxMetaspaceSize` is the configured ceiling for class metadata.

Do not treat `64m` in the example as a guarantee that "Metaspace always uses 64 MiB". Do not force changes to `MetaspaceSize` without evidence of a GC/classloading bottleneck.

### 4.5. Compressed Class Space: 1 GiB Reserved Does Not Mean 1 GiB Physical

64-bit HotSpot has a **Compressed Class Space** region to represent class metadata under compressed class pointers. Per Oracle JDK 25, this region typically **reserves 1 GiB of virtual address space** and commits memory as classes actually need it. `-XX:CompressedClassSpaceSize` adjusts this region's size within support/implementation bounds.

Important points:
- **`reserved` 1 GiB is not added verbatim to `memory.current`.**
- `-XX:MaxMetaspaceSize` applies to the **corresponding total class metadata**, including committed compressed class space and other metadata areas per Javadoc/GC tuning docs.
- If more class metadata is needed, inspect both class space/Metaspace metrics and class/classloader counts before changing flags.
- Java SE 25 **deprecated the `UseCompressedClassPointers` flag** as HotSpot moves toward compressed mode only; do not recommend "turning off compressed pointers" as default memory tuning.
- Defaults and limits can change across JDKs/architectures, so consult documentation and diagnostics **for your exact release**.

### 4.6. Monitoring Metaspace with Real Tools

To inspect a running HotSpot JVM:

```bash
jcmd "$PID" VM.metaspace
jcmd "$PID" VM.classloader_stats
```

`VM.metaspace` has a `basic` option and other breakdown modes listed by `jcmd "$PID" help VM.metaspace`; some modes incur pause impact and should be used intentionally. `VM.classloader_stats` inspects class loaders and metadata statistics, useful when diagnosing classloader leaks.

In addition, `MemoryPoolMXBean` may report pools named like "Metaspace" and "Compressed Class Space", **but pool names are implementation details** and should not be hardcoded for safety logic or cgroup accounting.

## 5. Code Cache: Region for JIT Machine Code, Not Java Heap

### 5.1. What Is Code Cache?

The **JIT (Just-In-Time) compiler** converts hot Java methods worth optimizing into **native machine code** so the JVM can execute them efficiently. Code Cache is the HotSpot region reserved for compiled machine code and related structures.

Do not equate:
- Java `byte[]` or object caches on the heap.
- Application caches such as Caffeine/Redis.
- Operating system file cache.
- **JIT Code Cache** containing generated code.

They differ in purpose, lifecycle, limits, and measurement.

### 5.2. The `-XX:ReservedCodeCacheSize` Flag

```bash
java -XX:ReservedCodeCacheSize=128m -jar app.jar
```

This flag specifies the **code cache reserved capacity** limit per HotSpot. In Oracle Java SE 25 documentation, the default Code Cache can be **240 MiB** when tiered compilation is enabled under common conditions, but do not treat 240 MiB as mandatory resident RAM or an immutable default across every JVM/JDK.

Important:
- **`ReservedCodeCacheSize` is not a "total native memory cap".**
- The code cache can reserve a full virtual address range while committing/touching only a portion.
- Code cache can be **segmented** into multiple regions such as non-method, profiled, and non-profiled code, depending on JVM flags and version.
- Some compiled code can be swept/reclaimed when no longer used per JIT and code cache management.
- When code cache fills up or fragments, compilation/optimization can suffer; the JVM may emit warnings and restrict compilation.
- Setting it too small can hurt peak throughput or warmup; raising it unconditionally can increase native memory consumption, so measure.

### 5.3. Signs of Code Cache Pressure

Possible symptoms:
- Warning log `CodeCache is full. Compiler has been disabled.` or similar wording depending on HotSpot build.
- JIT compilation does not progress as expected.
- Warmup or steady-state throughput degrades after running for a while.
- Code heap usage metrics approach a segment's ceiling.
- `jcmd Compiler.codecache` shows layout/capacity/usage of code heaps.

Do not equate Code Cache full with `OutOfMemoryError: Java heap space`. These are two different subsystems requiring different diagnostics.

### 5.4. Inspecting Code Cache

```bash
jcmd "$PID" Compiler.codecache
jcmd "$PID" help Compiler.codecache
```

Output can list the code heaps, total used/free, and metadata. Command details vary by JDK; run `help` on your target JVM.

JMX `MemoryPoolMXBean` typically exposes one or more Code Cache/CodeHeap pools depending on segmentation; **do not assume a single pool named `"Code Cache"` across every JDK**. Instead of hardcoding, enumerate the `MemoryType.NON_HEAP` pools actually present.

### 5.5. Code Cache Usage and Class Metaspace Are Distinct KPIs

| Observation | Priority suspect | Measurement |
| --- | --- | --- |
| Classes continuously created/loaded; metaspace grows | `ClassLoader`/proxy/bytecode generation retention | `VM.metaspace`, `VM.classloader_stats`, JFR/heap analysis |
| Code Cache nearly full; JIT warnings | Code cache limit or fragmentation, compilation profile | `Compiler.codecache`, JFR/compiler logs |
| Heap used rises, GC does not free | Object retention or allocation rate | GC logs, heap dump/JFR (per policy) |
| Cgroup `memory.current` rises while heap/nonheap stay roughly flat | Direct buffers, native libs, page cache, kernel memory, or other processes | NMT + OS metrics + process maps/cgroup |
| JVM reports many threads then process becomes unstable | Stacks and native thread overhead, OS task limits | Thread count, NMT Thread, OS process/thread stats |

Do not stare at a single combined "nonheap used" chart and immediately blame Metaspace.

## 6. Java Thread Stacks: A Cost Scaling with Platform Threads

### 6.1. What Does a Stack Hold?

Each Java **platform thread** generally maps to an OS thread and has a **native stack** for call frames, native calls, and stack execution per the JVM/OS environment. A stack is not an object array directly countable inside the Java heap.

Stack size is also affected by:
- Architecture/OS, JVM version.
- Actual Java/VM/native call frames.
- `-Xss` or `-XX:ThreadStackSize` where supported.
- Thread type configuration, JDK internal threads, and runtime.
- Kernel stacks and other thread structures not captured by a simple multiplication.

### 6.2. `-Xss` and `-XX:ThreadStackSize`

```bash
java -Xss1m -jar app.jar
```

`-Xss1m` sets the Java thread stack size per options supported by HotSpot; `-XX:ThreadStackSize` has its own unit/syntax in the Oracle `java` launcher (size specified in KiB per flag docs).

**Do not say every platform thread immediately consumes 1 MiB of resident RAM upon creation.** A stack can reserve an address space range while only pages actually used/touched become resident in the OS. NMT stack reserved/committed, RSS, and kernel accounting are not a simple equality.

**There is no single immutable "default stack = 1 MiB"** across Linux AArch64, x64, macOS, Windows, and JDK distributions. The Oracle JDK 25 `java` manpage lists platform-specific default examples; check your exact runtime/OS.

### 6.3. Why Does Platform Thread Count Affect Native Memory?

Suppose 80 platform threads are planned with **1 MiB stack allowance** each. Planning model:

\[
80 \times 1 \mathrm{MiB}=80\ \mathrm{MiB}
\]

If increased to 120 threads:

\[
120\times1 \mathrm{MiB}=120\ \mathrm{MiB}
\]

The budget **increases by 40 MiB** for stack allowance, excluding thread descriptors, TLS/native bookkeeping, GC thread overhead, or workload memory pressure. **This is a planning allowance, not an RSS measurement.**

Although a thread stack may reserve more virtual address space than it holds resident, creating too many platform threads can still cause:
- `OutOfMemoryError: unable to create native thread`;
- `pthread_create` failures due to memory/OS task limits;
- High CPU context switching;
- Exhaustion of PID/thread limits in cgroup `pids.max`;
- Pressure on container memory and scheduling.

**Do not fix this by increasing `-Xmx`.** With too many platform threads, raising heap can actually starve native memory headroom.

### 6.4. `StackOverflowError` Differs from `OutOfMemoryError`

**`StackOverflowError`** typically occurs when a thread builds an overly deep call stack, such as recursion missing a base case. That does not mean "the cgroup is out of RAM".

Example:

```java
// DANGEROUS illustration: do not run in production.
static int recurse(int n) {
    return recurse(n + 1);
}
```

Do not use intentional stack overflow as a container memory benchmark. Fix the algorithm/recursion first, and only consider `-Xss` when a measured use case justifies it.

**`OutOfMemoryError: unable to create native thread`**, on the other hand, relates to failing to spawn a new thread, which can stem from native memory or OS/process limits; check thread count, cgroup `pids.max`, `ulimit`, native memory, and OS logs. These two errors must not be collapsed into one cause.

### 6.5. Virtual Threads Do Not Multiply `-Xss` per Virtual Thread

Starting in **Java 21**, virtual threads are a kind of Java `Thread` whose stack frames are stored in **heap-backed continuations** and mounted/unmounted onto **carrier platform threads**. Therefore:
- Do not multiply **1 million virtual threads × `-Xss1m` = 1 TiB native stacks** — that model is wrong.
- Virtual threads **still use memory**, mainly via objects/continuations/stack chunks in the heap plus business state.
- Carrier platform threads and some runtime threads still have native stacks.
- Virtual threads **do not erase cgroup `memory.max`** and do not automatically make unlimited concurrency trivial.
- When virtual-thread tasks retain many objects or deep stacks, heap/memory pressure can still climb.

**This lesson does not advise converting all platform threads to virtual threads just to dodge OOM.** Evaluate blocking I/O workloads, pinned operations, library behavior, thread locals, and the real application's CPU quota.

## 7. A 1 GiB Budget: Why `-Xmx512m` Is Not Enough to Conclude Safety

### 7.1. Illustrative Planning, Not a HotSpot Measurement

Suppose the cgroup hard memory limit is **1,024 MiB**. An engineering team budgets:

| Budget item | MiB | Nature |
| --- | ---: | --- |
| Heap allowance | 512 | Desired maximum for Java heap |
| Metaspace allowance | 160 | Class metadata allowance based on observed load |
| Code Cache allowance | 96 | Allowance for JIT code/segments, not a promised RSS figure |
| Platform thread stack allowance | 80 | 80 threads × 1 MiB **planning** |
| Direct buffers | 64 | Illustrative NIO buffer budget |
| GC/native/other | 96 | Other regions, libraries, and OS/process allowance |
| **Total planned** | **1,008** | 512+160+96+80+64+96 |
| **Headroom remaining** | **16** | 1,024−1,008 |

**A 16 MiB headroom out of 1 GiB is razor-thin for many real workloads**, because planned estimates do not cover all fluctuations, shared/page cache/kernel/cgroup factors vary, and they do not reflect exact peak memory. **Do not use this table as a recommended production configuration.**

### 7.2. Suppose Platform Threads Grow from 80 to 120

Keeping 1 MiB/thread allowance:

| Metric | 80 threads | 120 threads |
| --- | ---: | ---: |
| Stack planning allowance | 80 MiB | 120 MiB |
| Sum of other items | 928 MiB | 928 MiB |
| Total planned | 1,008 MiB | 1,048 MiB |
| Cgroup budget | 1,024 MiB | 1,024 MiB |
| Headroom | +16 MiB | **−24 MiB** |

In the model, the second setup exceeds the planned budget by **24 MiB**. That does not **by itself prove** the JVM will be OOM-killed, since these are not real resident figures. Yet it shows that **changing thread count alone significantly raises memory risk**, even when `-Xmx` stays constant.

### 7.3. "Max Heap + 3 Limits" Is Not an Exact OOM Sum

Never take:

```text
total = -Xmx + -XX:MaxMetaspaceSize
      + -XX:ReservedCodeCacheSize
      + platformThreads * -Xss
```

and call it **"exact JVM RSS"**. Those components can be **maximums** or **reserved virtual capacities**, not simultaneous committed/resident usage. Conversely, that formula **omits** direct buffers, GC native memory, symbol/string tables, JIT compiler working memory, runtime libraries, memory-mapped files, page cache, socket buffers, and sidecar processes.

A budget table is helpful for identifying **headroom and risk**, yet must be **calibrated against real peak/steady measurements**.

### 7.4. Headroom Thresholds Must Be Workload-Driven

No "always keep 20%" ratio is guaranteed by Java SE for every workload. It depends on:
- Peak load and concurrent request count.
- Platform thread count and native integrations.
- Dynamic classes/classloaders count.
- JIT warmup and code cache growth.
- GC phases, class loading, and burst allocations.
- Other processes/sidecars in the same cgroup.
- Page cache, kernel, and swap policies.
- `memory.max`, `memory.high`, `memory.swap.max` per Linux runtime.

Good practice is measuring **p95/p99/peak memory** appropriately, alerting on cgroup stats, and tuning `-Xmx`/native caps with a **verified safety margin**. Do not promise that applying a fixed percentage prevents every OOM type.

## 8. Standalone Java Lab: Calculating Metaspace, Code Cache, and Stack Budgets

### 8.1. Purpose and Scope

This program **does not attempt to allocate until OOM**, does not spawn hundreds of threads, and requires no container. It computes a **simulated model** with integer MiB inputs so learners see:

- A 512 MiB heap does not mean the whole JVM only needs 512 MiB.
- Metaspace, Code Cache, direct buffers, and stacks must be budgeted.
- Adding 40 threads increases planned stack allowance.
- A model can go over budget without implying RSS already exceeded it.
- Negative/zero budget inputs and arithmetic overflow are rejected.

**Code runs on JDK 17+**; needs no external libraries, prints no live JVM measurements, and produces **25 deterministic stdout lines**.

### 8.2. File `ContainerMemoryBudgetLab.java`

```java
public class ContainerMemoryBudgetLab {
    // All numbers in the record are PLANNING values, in MiB.
    record Budget(
            long limitMiB,
            long heapMiB,
            long metaspaceMiB,
            long codeCacheMiB,
            long directMiB,
            long otherMiB,
            long platformThreads,
            long stackAllowanceMiB) {

        Budget {
            if (limitMiB <= 0 || heapMiB < 0 || metaspaceMiB < 0
                    || codeCacheMiB < 0 || directMiB < 0
                    || otherMiB < 0 || platformThreads < 0
                    || stackAllowanceMiB < 0) {
                throw new IllegalArgumentException(
                        "invalid planning inputs");
            }
        }

        long stacksMiB() {
            return Math.multiplyExact(
                    platformThreads, stackAllowanceMiB);
        }

        long plannedMiB() {
            long total = 0;
            for (long part : new long[]{
                    heapMiB, metaspaceMiB, codeCacheMiB,
                    directMiB, otherMiB, stacksMiB()}) {
                total = Math.addExact(total, part);
            }
            return total;
        }

        long remainingMiB() {
            return Math.subtractExact(limitMiB, plannedMiB());
        }
    }

    static void rejection(String label, Runnable action) {
        try {
            action.run();
            System.out.println(label + ": false");
        } catch (IllegalArgumentException ex) {
            System.out.println(label + ": true");
        }
    }

    public static void main(String[] args) {
        Budget base = new Budget(
                1024, 512, 160, 96, 64, 96, 80, 1);
        Budget crowded = new Budget(
                1024, 512, 160, 96, 64, 96, 120, 1);

        System.out.println(
                "container limit MiB: " + base.limitMiB());
        System.out.println(
                "heap planning MiB: " + base.heapMiB());
        System.out.println(
                "metaspace planning MiB: " + base.metaspaceMiB());
        System.out.println(
                "code cache planning MiB: " + base.codeCacheMiB());
        System.out.println(
                "direct buffers planning MiB: " + base.directMiB());
        System.out.println(
                "other planning MiB: " + base.otherMiB());
        System.out.println(
                "platform threads: " + base.platformThreads());
        System.out.println(
                "stack allowance per platform thread MiB: "
                        + base.stackAllowanceMiB());
        System.out.println(
                "aggregate planned stack MiB: " + base.stacksMiB());
        System.out.println(
                "total planned MiB: " + base.plannedMiB());
        System.out.println(
                "remaining planning MiB: " + base.remainingMiB());
        System.out.println(
                "plan fits within limit: "
                        + (base.remainingMiB() >= 0));

        System.out.println(
                "crowded platform threads: "
                        + crowded.platformThreads());
        System.out.println(
                "crowded planned stack MiB: "
                        + crowded.stacksMiB());
        System.out.println(
                "crowded total planned MiB: "
                        + crowded.plannedMiB());
        System.out.println(
                "crowded over limit MiB: "
                        + Math.max(0, -crowded.remainingMiB()));
        System.out.println(
                "crowded plan fits: "
                        + (crowded.remainingMiB() >= 0));
        System.out.println(
                "extra thread stack allowance MiB: "
                        + (crowded.stacksMiB() - base.stacksMiB()));

        // These assertions EXPLAIN the contract,
        // NOT OS metrics of the running machine.
        System.out.println("stack allowance equals RSS: false");
        System.out.println(
                "code cache reservation equals RSS: false");
        System.out.println(
                "metaspace cap covers all native memory: false");

        rejection("zero limit rejected",
                () -> new Budget(0, 0, 0, 0, 0, 0, 0, 0));
        rejection("negative threads rejected",
                () -> new Budget(1024, 0, 0, 0, 0, 0, -1, 1));

        try {
            new Budget(
                    Long.MAX_VALUE, 0, 0, 0, 0, 0,
                    Long.MAX_VALUE, 2).plannedMiB();
            System.out.println("arithmetic overflow detected: false");
        } catch (ArithmeticException ex) {
            System.out.println("arithmetic overflow detected: true");
        }

        System.out.println(
                "synthetic planning, not measured RSS: true");
    }
}
```

### 8.3. Compile and Run

```bash
javac ContainerMemoryBudgetLab.java
java ContainerMemoryBudgetLab
```

### 8.4. Exact Stdout — 25 Lines

```text
container limit MiB: 1024
heap planning MiB: 512
metaspace planning MiB: 160
code cache planning MiB: 96
direct buffers planning MiB: 64
other planning MiB: 96
platform threads: 80
stack allowance per platform thread MiB: 1
aggregate planned stack MiB: 80
total planned MiB: 1008
remaining planning MiB: 16
plan fits within limit: true
crowded platform threads: 120
crowded planned stack MiB: 120
crowded total planned MiB: 1048
crowded over limit MiB: 24
crowded plan fits: false
extra thread stack allowance MiB: 40
stack allowance equals RSS: false
code cache reservation equals RSS: false
metaspace cap covers all native memory: false
zero limit rejected: true
negative threads rejected: true
arithmetic overflow detected: true
synthetic planning, not measured RSS: true
```

**Verified 25 lines** on modern Java. The calculations use fixed fixtures so they do not depend on CPU, Docker, JDK vendor, or your machine's memory.

### 8.5. Explaining the Output by Group

**Lines 1–8:** hypothetical 1 GiB budget and separate allowances for heap, Metaspace, Code Cache, direct buffers, "other", and 80 platform threads.

**Lines 9–12:** 80 threads × 1 MiB = 80 MiB stack allowance; total planned 1,008 MiB; 16 MiB headroom; the arithmetic check states the planned total **does not exceed** the hard budget. That does **not** prove OS `memory.current` will stay below the limit.

**Lines 13–18:** raising platform threads from 80 to 120 raises stack allowance from 80 to 120 MiB; total planned becomes 1,048 MiB, exceeding 1,024 MiB by **24 MiB**.

**Lines 19–21:** emphasizes that stack allowance and code cache reservation are **not exact resident numbers**, and a Metaspace cap does not cover all native memory.

**Lines 22–24:** input validation: zero limit, negative thread count, and overflowing multiplication are rejected. This is the model's policy, not the Java VM throwing errors automatically when configuring such scenarios.

**Line 25:** all data is **synthetic planning**, not HotSpot/JFR/NMT or Linux cgroup measurements.

## 9. Real Java Probe: Memory Pools, Buffer Pools, and Thread Count

### 9.1. When Is a Probe Needed?

`ContainerMemoryBudgetLab` teaches the math but does not observe a container. To gather data from a **running** JVM, you can use Java SE APIs:

- `ManagementFactory.getMemoryMXBean()`: heap/nonheap memory usage.
- `ManagementFactory.getMemoryPoolMXBeans()`: heap/nonheap pools exposed by the implementation.
- `ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)`: managed buffer pools, including direct buffers when available.
- `ManagementFactory.getThreadMXBean()`: platform thread statistics provided by the MXBean.

**Limitation:** `MemoryMXBean.getNonHeapMemoryUsage()` does not measure **all native memory**; thread stacks, native libraries, OS page cache, and other allocations are not necessarily included in this sum. Exact pool lists and names depend on HotSpot/JDK. Do not compute `memory.current` by adding those JMX metrics together.

### 9.2. Example `JvmMemoryProbe.java`

```java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryPoolMXBean;
import java.lang.management.MemoryType;
import java.lang.management.MemoryUsage;
import java.util.Comparator;
import java.util.Locale;

public class JvmMemoryProbe {
    static String mib(long bytes) {
        return bytes < 0 ? "undefined"
                : String.format(
                        Locale.ROOT, "%.1f",
                        bytes / (1024.0 * 1024.0));
    }

    public static void main(String[] args) {
        MemoryUsage heap =
                ManagementFactory.getMemoryMXBean()
                        .getHeapMemoryUsage();
        MemoryUsage nonheap =
                ManagementFactory.getMemoryMXBean()
                        .getNonHeapMemoryUsage();

        System.out.println("heap used MiB: "
                + mib(heap.getUsed()));
        System.out.println("heap committed MiB: "
                + mib(heap.getCommitted()));
        System.out.println("heap max MiB: "
                + mib(heap.getMax()));
        System.out.println("nonheap used MiB: "
                + mib(nonheap.getUsed()));
        System.out.println("nonheap committed MiB: "
                + mib(nonheap.getCommitted()));

        ManagementFactory.getMemoryPoolMXBeans().stream()
                .filter(p -> p.getType() == MemoryType.NON_HEAP)
                .sorted(Comparator.comparing(
                        MemoryPoolMXBean::getName))
                .forEach(p -> {
                    MemoryUsage usage = p.getUsage();
                    if (usage != null) {
                        System.out.println("pool " + p.getName()
                                + " used MiB: "
                                + mib(usage.getUsed()));
                    }
                });

        ManagementFactory.getPlatformMXBeans(
                BufferPoolMXBean.class).stream()
                .sorted(Comparator.comparing(
                        BufferPoolMXBean::getName))
                .forEach(p ->
                        System.out.println(
                                "buffer pool " + p.getName()
                                + " memory used MiB: "
                                + mib(p.getMemoryUsed())));

        System.out.println("live platform thread count: "
                + ManagementFactory.getThreadMXBean()
                        .getThreadCount());
    }
}
```

Compile/run:

```bash
javac JvmMemoryProbe.java
java JvmMemoryProbe
```

**There is no fixed stdout for this probe:** pool names, thread count, and memory levels depend on JDK/GC/OS/flags. It measures **the probe process itself**, and cannot automatically read total memory of another service unless JMX/JFR/JVM diagnostics are integrated or the code runs inside that service.

### 9.3. Do Not Use One Metric as a Substitute for All

If `nonheap used=100 MiB`, you cannot conclude:
- "all remaining native memory is 100 MiB";
- "container limit minus heap used minus 100 is safe headroom";
- "80 platform thread stacks are fully counted inside nonheap";
- "the VM's direct-buffer cap covers native allocations of all libraries".

`MemoryMXBean` is a convenient source for **JVM-managed pools**, not a meter for all memory used by the kernel/cgroup.

## 10. Diagnostics with `jcmd`, Native Memory Tracking, and Linux Cgroups

### 10.1. Enabling NMT at Startup

To investigate native memory on HotSpot:

```bash
java -XX:NativeMemoryTracking=summary \
     -Xmx512m \
     -jar app.jar
```

On Bash/sh, trailing `\` continues lines. On PowerShell, put the command on one line or use PowerShell's continuation syntax. Replace `app.jar` with a real artifact.

Per Oracle JDK 25:
- `NativeMemoryTracking=off` is the default.
- `summary` collects VM memory groups such as Class, Code, Thread, and GC.
- `detail` adds callsite/virtual memory region detail, with potentially higher overhead.
- **NMT must be enabled when the JVM starts**; it cannot be turned on completely from `off` via `jcmd` alone.
- NMT adds overhead; Oracle docs mention **roughly 5–10%** in some cases. Never turn NMT on in only one candidate of an A/B throughput benchmark and blame the app config for the overhead.

### 10.2. Useful `jcmd` Commands

With a **real PID** and proper attach permissions:

```bash
jcmd "$PID" help
jcmd "$PID" VM.flags
jcmd "$PID" VM.metaspace
jcmd "$PID" VM.classloader_stats
jcmd "$PID" Compiler.codecache
jcmd "$PID" VM.native_memory summary scale=MB
jcmd "$PID" VM.native_memory baseline
jcmd "$PID" VM.native_memory summary.diff scale=MB
```

**Important conditions:**
- `VM.native_memory` only has data when NMT was enabled.
- `baseline` must run before `summary.diff`; the diff output shows changes **since the baseline**, not current totals.
- `jcmd help` verifies whether commands exist on that JVM/version.
- Attaching may require the same user/permissions, PID namespace, or container configuration allowing it.
- Some commands can trigger a pause or overhead; avoid running during sensitive benchmarks without knowing the impact.

**Do not equate NMT `Thread reserved` with RSS stacks.** NMT has coverage limits and specific reserved/committed reporting rules, especially for stacks and CDS.

### 10.3. NMT Does Not See Everything

Oracle JDK 25 documents that NMT tracks memory used by HotSpot JVM, **not completely covering**:
- Native allocations in certain **JDK class libraries**.
- Third-party native code.
- Full memory data of the **CDS archive**.
- File/page cache and kernel memory accounted by the OS in the cgroup.

Thus if NMT total differs from `memory.current`, that **does not by itself prove NMT or the JVM is buggy**. The two tools measure different scopes.

### 10.4. cgroup v2: `memory.max`, `memory.current`, and Events

In a Linux container with cgroup v2 mounted at the common path:

```bash
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.stat
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.peak
```

**The paths above are only common examples.** Cgroup namespaces, mount layouts, cgroup membership, and hierarchy depth can differ; inspect `/proc/self/cgroup`, `/proc/self/mountinfo`, and ancestors to determine the exact scope.

According to the Linux kernel:
- `memory.max` is the hard limit of **that cgroup**, expressed in bytes or `max` if no cap is set at that level.
- `memory.current` is memory currently used by the cgroup/descendants per controller rules (bytes).
- `memory.peak` is accounted peak; reset behavior can vary by kernel version and file descriptor operations.
- `memory.high` is a pressure/throttling/reclaim threshold, **not a hard kill limit**.
- `memory.events` contains counters such as `low`, `high`, `max`, `oom`, and `oom_kill` (kernel-dependent); observe deltas.
- `memory.stat` breaks down anonymous, file cache, kernel/slab, socket buffers, page tables, and related kernel charges.

**Do not say `memory.current` equals the exact sum `-Xmx + MaxMetaspaceSize + ReservedCodeCacheSize + N×Xss`.** These quantities have different types and involve shared, mapped, and reclaimable pages.

### 10.5. cgroup v1 and Kubernetes

Some environments still use cgroup v1, with files such as:
- `memory.limit_in_bytes`.
- `memory.usage_in_bytes`.
- `memory.failcnt` or related OOM notification mechanisms, depending on controller/kernel.
- Controller-specific mount paths.

This is **compatibility knowledge** for diagnosing legacy v1 systems, not a recommendation for new legacy deployments. On Kubernetes, `resources.limits.memory` is normally translated into the container's cgroup memory limit, yet you must verify the **actual runtime and Pod/container scope**, especially if sidecars, other processes, and ancestor cgroups exist.

If a container is OOMKilled, collect:
- Pod status/events and termination reason from orchestration.
- `memory.events`/`oom_kill` delta.
- Memory peak, working set, and `memory.stat`.
- JVM logs, NMT, JFR/heap metrics prior to kill, if available.
- Platform thread count, metaspace/code cache/class count.
- Native allocations and file-cache/sidecar impact.

Do not look solely at `-Xmx` and ignore off-heap causes.

### 10.6. How Do RSS and PSS Help?

Linux `/proc/<PID>/smaps_rollup` can report:
- `Rss`: resident mappings of the process, including shared pages that may be counted multiple times across processes.
- `Pss`: proportional share of resident pages divided by the number of mappers.
- `Private_Clean`/`Private_Dirty`: private pages of the process per kernel.

When a node runs multiple JVMs sharing a CDS/AOT archive, summing RSS can **double-count shared mappings**; PSS is better suited to evaluating the footprint of multiple JVMs when read permissions and scope suffice. However, cgroup `memory.current` also includes kernel/file cache/other process accounting, so it is not automatically identical to total PSS.

## 11. Distinguishing Five Common Memory Errors

| Symptom | Usually involved mechanism | First thing to check |
| --- | --- | --- |
| `java.lang.OutOfMemoryError: Java heap space` | Heap insufficient for object allocation, or object retention/GC behavior | `-Xmx`, heap used/GC logs/heap dump when permitted |
| `java.lang.OutOfMemoryError: Metaspace` | Class metadata hit limit / cannot allocate more | `VM.metaspace`, `MaxMetaspaceSize`, classloader stats |
| `OutOfMemoryError: unable to create native thread` | Cannot create OS/platform thread | Thread counts, `pids.max`, OS resource caps, native memory |
| `StackOverflowError` | A single thread's call stack is too deep | Recursion, stack traces, `-Xss`, and algorithm |
| Code cache warning/restricted compilation | JIT Code Cache nearly full/fragmented | `Compiler.codecache`, `ReservedCodeCacheSize`, JIT metrics |
| Container OOMKilled / SIGKILL | OS/cgroup out of memory per kernel rules | `memory.events`, `memory.current/peak`, orchestration events, RSS/PSS |

**A process can be killed by the kernel without having time to throw `OutOfMemoryError` or print a Java stack trace**; a cgroup OOM kill happens **outside Java's exception-catching logic**. Exit code 137 is common in some Docker/Kubernetes setups after `SIGKILL`, yet an exit code **alone is insufficient** to pinpoint the exact cause without OS/cgroup evidence.

### 11.1. When Is Raising `-Xmx` Counterproductive?

Suppose a container has a 1 GiB limit, `-Xmx512m`, and Metaspace/Code Cache/stacks/direct buffers already consume substantial memory. Raising `-Xmx` to 800 MiB may reduce GC in some workloads, **but shrinks native headroom** and raises OOMKilled risk.

Rule:
1. Identify which error/metric hit its limit.
2. If the heap is genuinely insufficient, consider adjusting heap or container limit alongside optimizing object retention/GC.
3. If Metaspace/Code Cache/threads are the cause, raising heap **will not fix that region**.
4. If total cgroup pressure is high, adjust the budget or deployment architecture after measuring.

### 11.2. When to Raise `MaxMetaspaceSize`?

Helpful when:
- The workload legitimately generates/loads many classes and the class count stabilizes per need.
- The current ceiling is lower than genuine demand.
- The container still has enough total memory headroom after the change.

Does not by itself solve:
- A classloader leak.
- A native library memory leak.
- Heap OOME.
- Excessive OS threads.
- CodeCache full.

To investigate a classloader leak, compare `VM.classloader_stats` over time or use heap/JFR analysis where permitted, watching class count and metadata alongside lifecycle.

### 11.3. When to Adjust `ReservedCodeCacheSize`?

Consider when:
- `jcmd Compiler.codecache` shows code heaps near the ceiling or under pressure.
- Code cache full warnings appear.
- Warmup/throughput impact has been measured.
- Container headroom exists for expansion.

Do not shrink Code Cache too low just to "save RAM" if JIT code needs space; performance can drop easily. Conversely, raising it unconditionally when usage is low brings no benefit.

### 11.4. When to Adjust `-Xss` or Platform Thread Count?

If there are too many threads:
- Prioritize shrinking unnecessary thread pool sizes.
- Inspect blocking behavior, queueing, concurrency architecture, and `pids.max` limits.
- For I/O-heavy loads, consider virtual threads/async design if the JDK/framework fits.
- Only lower `-Xss` after inspecting recursion depth and stack traces; too low a value can cause `StackOverflowError` on deep call paths.
- Measure thread stack reserved/committed and resident rather than treating a number on paper as "guaranteed physical RAM savings".

## 12. Controlled Tuning Process for Real Containers

### 12.1. Step 1 — Define Scope

Record:
- JDK distribution, feature/update/build, and HotSpot flags.
- Container image/OS architecture, libc if relevant, memory controller version.
- `memory.max` (and ancestor limits), `memory.high`, swap policy.
- Heap flags (especially `-Xmx`, `MaxRAMPercentage`).
- Metaspace/Class Space, Code Cache, stack flags.
- Platform thread count, virtual threads if used, worker pool sizing.
- Number of processes/sidecars in the same cgroup.
- Peak load, traffic/requests, class loading profile.

Do not start with "what is the optimal JVM config" before knowing which metric you are optimizing: **OOM rate, startup, p99 latency, throughput, or cost/replica**.

### 12.2. Step 2 — Observe Baseline

Measure at least:
- Heap used/committed/max and GC pressure.
- Metaspace used/committed, loaded classes/class loaders.
- Code Cache used/committed/capacity.
- Thread count and native memory Thread category.
- Direct buffers if relevant, GC/native subsystem overhead.
- cgroup `memory.current`/`peak` and `memory.events`.
- Process RSS/PSS if supported by the environment.
- p95/p99 latency, throughput, error rate.

**Measure at the right milestones:** after startup, after warmup, at steady load, at peak/burst, and after multiple hot reloads if applicable. A snapshot at the start of `main` does not reflect warm-state Code Cache and Metaspace.

### 12.3. Step 3 — Change Exactly One Variable

Examples:
- Change `-Xmx` from 512m to 448m in the same 1 GiB container to evaluate GC/heap pressure vs. native headroom, without simultaneously changing GC, CPU, and framework version.
- Keep `-Xmx` fixed and adjust `MaxMetaspaceSize` if evidence shows class metadata hitting its ceiling.
- Change `ReservedCodeCacheSize` if JIT code cache is genuinely nearly full.
- Shrink worker pool size if there are too many platform threads for an I/O or CPU-bound workload.
- Raise the **container memory limit** if total demand is verified, instead of tweaking JVM flags to "beat" the cgroup.

Numbers are **experimental examples**, not recommended default production settings.

### 12.4. Step 4 — Repeat and Evaluate

Run multiple trials, controlling:
- Same workload and input dataset.
- Same JDK/version, GC, core count, CPU quota/memory limits.
- Same warmup, app container image, external dependencies.
- Same process/thread counts and logging overhead.
- Same sampling discipline for `memory.current`/JFR/NMT/OS.

A change is considered beneficial when:
- It reduces OOM kills or headroom pressure as intended.
- It does not degrade latency/throughput SLOs beyond tolerance.
- It introduces no new Metaspace/stack/code cache errors.
- Gains repeatably exceed noise.

**Do not look at "RSS was lower once" and conclude the JVM is better tuned**; file cache, GC timing, CDS shared pages, and warmup can make snapshots fluctuate.

## 13. Common Mistakes

| Mistake | Why it is wrong | How to fix |
| --- | --- | --- |
| "`-Xmx=memory.max` is a safe configuration" | Leaves no headroom for native/OS memory | Reserve margin based on measurements |
| "Metaspace lives completely inside the heap" | Class metadata is primarily native memory | Measure NMT Class/Metaspace separately |
| "Java 10 still uses Permanent Generation for metadata" | No longer applies on modern JDKs | Use the Metaspace model |
| "`MetaspaceSize` is a hard max" | It is a high-water-mark/GC trigger | Use `MaxMetaspaceSize` to cap metadata |
| "Compressed Class Space reserved 1 GiB means +1 GiB resident immediately" | Virtual reservation != physical usage | Read committed/used/OS metrics |
| "Disable compressed class pointers to save memory" | Uncompressed can cost more; flag deprecated in JDK 25 | Keep modern mode, measure real demand |
| "`ReservedCodeCacheSize=128m` means 128 MiB resident Code Cache" | Ceiling/reserved differs from resident | Read `Compiler.codecache`/NMT/OS |
| "Code Cache full is Java heap OOME" | It is the JIT code subsystem | Inspect compiler/codecache |
| "`-Xss1m` times 80 threads is exactly 80 MiB RSS" | Stack reservation ≠ resident | Use for planning, measure NMT/OS |
| "Every virtual thread has a 1 MiB native stack" | Virtual thread stacks live in heap-backed continuations | Distinguish carriers vs. virtuals |
| "`StackOverflowError` means the container is out of RAM" | Usually call stack too deep | Investigate recursion/stack limit |
| "Unable to create native thread means heap is exhausted" | Can be native memory or PID/task limit | Check OS pids, thread count |
| "`MemoryMXBean.getNonHeapMemoryUsage` equals all native memory" | Excludes some native/OS allocations | Use NMT and OS metrics |
| "`jcmd VM.native_memory` equals `memory.current`" | Different coverage/units; misses file cache/kernel/native libs | Combine tools according to scope |
| "NMT can be enabled anytime on a running JVM" | Must be enabled at startup | Set `NativeMemoryTracking` from the start |
| "Only enable NMT on the candidate benchmark" | Adds asymmetric overhead | Diagnose separately or enable on both |
| "Checking that heap used < limit is enough" | Cgroup includes many other components | Monitor `memory.current`/`peak`/`events` |
| "No Java OOME means no OOMKill" | Kernel can kill from outside the JVM | Check cgroup/orchestrator |
| "`memory.max=max` guarantees no limit" | Ancestor/host can still constrain | Check hierarchy and quotas |
| "Raising `MaxMetaspaceSize` fixes every classloader leak" | Only delays failure while data keeps growing | Fix retention/lifecycle |
| "Setting Code Cache tiny always increases available RAM" | Can restrict JIT and drop throughput | Benchmark separately |
| "All native memory is just meta+code+stack" | Also direct/GC/compiler/native libs/shared pages | Budget completely |
| "A `reserved` number in NMT = OOM amount" | Reserved address space differs from committed/resident | Choose the right metric |
| "Substitute a process PSS for cgroup memory" | Different scopes | Report process vs. container group clearly |

## 14. Exercises and Solutions

### Exercise 1 — Heap Cap and Container Hard Limit

**Prompt:** A container has `memory.max=1 GiB`, and the JVM runs `-Xmx512m`. Can you assert total process memory is less than 512 MiB?

**Answer:** No. `-Xmx` only bounds the Java heap. Metaspace, JIT Code Cache, platform stacks, direct buffers, GC/native libs, and kernel/file cache/other processes can also be accounted by the cgroup.

### Exercise 2 — Function of Metaspace

**Prompt:** An application generates many dynamic classes; why does Metaspace grow even when Java heap used does not grow proportionally?

**Answer:** Class metadata uses native memory in HotSpot Metaspace. Java heap and class metadata are separate items. Inspect class/classloader counts and class unloading.

### Exercise 3 — Metaspace Flags

**Prompt:** Does `-XX:MetaspaceSize=64m` set a 64 MiB ceiling on class metadata?

**Answer:** No. `MetaspaceSize` is a GC/high-water-mark threshold; `-XX:MaxMetaspaceSize` is the flag HotSpot provides to limit metadata.

### Exercise 4 — Compressed Class Space Reserved

**Prompt:** The JDK reports 1 GiB `compressed class space reserved`, yet cgroup `memory.current` is low. Is that a contradiction?

**Answer:** No. Reserved is virtual address space, not 1 GiB of committed or resident RAM. Measure used/committed and OS memory.

### Exercise 5 — JIT Code Cache

**Prompt:** Code Cache is reported nearly full and the app slows during warmup while the heap still has plenty of space. Should you raise `-Xmx` first?

**Answer:** No. Inspect `jcmd Compiler.codecache` and JIT behavior, then evaluate Code Cache size/configuration. Raising the heap does not directly address a code heap limit.

### Exercise 6 — Cost of Thread Stacks

**Prompt:** 80 platform threads budgeted at 1 MiB/thread: what is the stack allowance? Does it equal RSS?

**Answer:** 80 MiB per the planning model. **Not** exact RSS because virtual reservation and actual touched/resident pages differ.

### Exercise 7 — Increasing Thread Count

**Prompt:** Increasing from 80 to 120 platform threads, still budgeting 1 MiB/thread. How does the stack budget change?

**Answer:** Increases by 40 MiB, from 80 to 120 MiB. Plus thread structure and native library overhead.

### Exercise 8 — 1 GiB Budget

**Prompt:** Planned heap 512, metaspace 160, code cache 96, stack 80, direct 64, other 96 MiB. Total and headroom?

**Answer:** 1,008 MiB, headroom `1024−1008=16 MiB`. Very thin; do not treat as a safe production memory guarantee.

### Exercise 9 — When Threads Increase

**Prompt:** Items in Exercise 8 stay the same, but stack increases to 120 MiB. By how much does the budget go over?

**Answer:** Total 1,048 MiB, exceeding 1 GiB by **24 MiB**. That is a planning overbudget, not a conclusion that OS RSS will rise by exactly 40 MiB.

### Exercise 10 — Why Is `nonheap used` Insufficient?

**Prompt:** `MemoryMXBean.getNonHeapMemoryUsage` returns 130 MiB; is that the sum of all native memory?

**Answer:** No. Thread stacks, direct buffers/native libs, and OS page cache do not necessarily appear in pools counted by JMX. Use NMT + appropriate OS metrics.

### Exercise 11 — Native Memory Tracking

**Prompt:** Which flag must be added from startup to use `jcmd VM.native_memory summary`?

**Answer:** Add `-XX:NativeMemoryTracking=summary` (or `detail` if truly needed) when launching the JVM. Per Oracle docs, NMT cannot be newly enabled completely via `jcmd` on an already running process.

### Exercise 12 — NMT vs. Cgroup

**Prompt:** NMT committed is lower than `memory.current`. Is that proof HotSpot miscounted?

**Answer:** Insufficient. NMT does not cover all JDK/native libraries/CDS archives; the cgroup also includes page cache/kernel/other processes. Read each tool's scope and semantics.

### Exercise 13 — `OutOfMemoryError: Metaspace`

**Prompt:** A service hot-reloads repeatedly and class loaders remain referenced; `OOME: Metaspace` occurs. Does simply raising `MaxMetaspaceSize` fix the root cause?

**Answer:** Usually not. It may delay the incident. Investigate classloader retention, loaded/unloaded class counts, dynamic proxy generation, and application/plugin lifecycle.

### Exercise 14 — `StackOverflowError`

**Prompt:** Java performs infinite recursion and throws `StackOverflowError`. Did Kubernetes OOMKill the container?

**Answer:** Not necessarily; this is a thread stack error. Inspect the stack trace and recursion/algorithm, then check OS memory events if other evidence exists.

### Exercise 15 — Virtual Threads

**Prompt:** With 100,000 virtual threads and `-Xss1m`, should you straight-up budget 100,000 MiB of native stacks?

**Answer:** No. Virtual-thread stacks are stored in heap-backed continuations and run on carrier platform threads. They still have heap footprint and other overheads; do not naively multiply `-Xss` by virtual-thread count.

### Exercise 16 — Concluding from cgroup `memory.events`

**Prompt:** The JVM logged no `OutOfMemoryError`, yet the Pod reported `OOMKilled` and `memory.events.oom_kill` increased. What should you do?

**Answer:** Inspect the OS/cgroup kill, `memory.current`/`peak`/`stat`, Pod events, previously collected heap/nonheap/NMT data, and native/sidecar usage. The kernel can kill before Java logs an OOME; do not label every OOMKill a heap leak.

## 15. Deployment Checklist

- [ ] Use a supported JDK; do not bring legacy PermGen guidance into Java 10+.
- [ ] Know that since Java 10 HotSpot supports container memory awareness, while cgroups remain the source of enforcement.
- [ ] Distinguish `-Xmx` heap limit from total cgroup `memory.max`.
- [ ] Account for Metaspace, Compressed Class Space, JIT Code Cache, and native platform thread stacks.
- [ ] Do not sum `reserved` as **physical RAM used**.
- [ ] Understand VM `committed` does not always equal process RSS/cgroup current.
- [ ] Use `-XX:MaxMetaspaceSize` for metadata caps; `MetaspaceSize` is a GC threshold.
- [ ] Understand Compressed Class Space can reserve ~1 GiB virtual without making 1 GiB resident.
- [ ] Do not recommend disabling compressed class pointers in JDK 25 to optimize memory.
- [ ] Use `-XX:ReservedCodeCacheSize` intentionally; inspect `Compiler.codecache`.
- [ ] Interpret Code Cache full as JIT compilation pressure, not Java heap OOME.
- [ ] Use `-Xss` and thread count as planning inputs; **do not treat the product as exact RSS**.
- [ ] Do not multiply native thread stack allowance by virtual-thread count.
- [ ] When using JDK 17+ monitoring, remember `MemoryMXBean` nonheap is not total native memory.
- [ ] Observe `VM.metaspace`, `VM.classloader_stats`, and `Compiler.codecache` where permitted.
- [ ] If NMT is needed, enable it at startup and understand its overhead and coverage limitations.
- [ ] Do not compare NMT committed directly to cgroup `memory.current` as the same quantity.
- [ ] Read cgroup v2 `memory.max`, `memory.current`, `memory.peak`, `memory.stat`, and `memory.events` accurately.
- [ ] Verify cgroup membership/ancestor limits and container sidecars when needed.
- [ ] Diagnose Java heap OOME, Metaspace OOME, unable native thread, `StackOverflowError`, and cgroup `OOMKilled` via distinct flows.
- [ ] When budgeting, reserve headroom from peak memory measurements rather than a universal guaranteed percentage.
- [ ] Run `ContainerMemoryBudgetLab.java` and verify the **25 lines of simulated stdout**.
- [ ] Run `JvmMemoryProbe.java` on an appropriate application and accept that output varies by JDK/workload.
- [ ] Run controlled experiments when changing flags, and protect latency/throughput SLOs.

## 16. Conclusion

**Metaspace, JIT Code Cache, and platform thread stacks are all memory items that must be counted when a JVM runs under a container RAM limit.** They are not bounded solely by `-Xmx`. Metaspace holds class metadata and ties to classloader lifecycles; Code Cache holds JIT-compiled native code; platform-thread stacks depend on thread count, `-Xss` settings, and OS conditions. They have their own flags and monitoring tools.

To avoid OOM in containers:
1. Treat **`memory.max` and ancestor limits** as the hard limits at the OS level.
2. Budget **heap + native/nonheap + other processes/kernel/page cache + headroom**, distinguishing planning numbers from resident usage.
3. Observe **JMX/`MemoryPoolMXBean`s, `jcmd`/NMT, and Linux cgroup metrics** within each tool's proper scope.
4. Diagnose by **actual symptoms** before raising or lowering `-Xmx`, `MaxMetaspaceSize`, `ReservedCodeCacheSize`, or `-Xss`.
5. Re-test during startup, warmup, and peak load on a currently supported JDK.

These principles **still apply in modern Java** building on JDK 10's container awareness; do not rely on the removed Permanent Generation model, do not treat reserved memory as resident RAM, and do not recommend outdated flags that are no longer suitable.

## 17. Official References

- [Oracle JDK 10 Release Notes — Container-Aware JVM](https://www.oracle.com/java/technologies/javase/10-relnote-issues.html): JDK-8146115, `UseContainerSupport`, and `MaxRAMPercentage` introduced in the Java 10 era.
- [Oracle Java SE 25 — Other Considerations: Class Metadata](https://docs.oracle.com/en/java/javase/25/gctuning/other-considerations.html): Metaspace, class metadata, Compressed Class Space, reserved/committed/used, and `MaxMetaspaceSize`.
- [Oracle Java SE 25 — The java Command](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): `-Xmx`, `MaxRAMPercentage`, `MetaspaceSize`, `MaxMetaspaceSize`, `ReservedCodeCacheSize`, `-Xss`, `MaxDirectMemorySize`, `NativeMemoryTracking`, and container flags.
- [Oracle Java SE 25 — Native Memory Tracking](https://docs.oracle.com/en/java/javase/25/vm/native-memory-tracking.html): `jcmd VM.native_memory`, NMT off/summary/detail, overhead, and scope limits.
- [Oracle Java SE 25 — Diagnostic Tools](https://docs.oracle.com/en/java/javase/25/troubleshoot/diagnostic-tools.html): NMT memory categories and categorizing native memory issues.
- [Oracle Java SE 25 — jcmd](https://docs.oracle.com/en/java/javase/25/docs/specs/man/jcmd.html): `VM.metaspace`, `VM.classloader_stats`, `Compiler.codecache`, `VM.native_memory`.
- [Oracle JDK 25 Release Notes](https://www.oracle.com/java/technologies/javase/25-relnote-issues.html): `UseCompressedClassPointers` flag deprecated and compressed class space/reservation.
- [Linux Kernel — Control Group v2](https://docs.kernel.org/admin-guide/cgroup-v2.html): `memory.max`, `memory.current`, `memory.peak`, `memory.high`, `memory.stat`, and `memory.events`.
- [Kubernetes — Resource Management for Pods and Containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/): memory requests/limits, container resource enforcement.
- [Oracle Java SE 25 — MemoryMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/MemoryMXBean.html): heap/nonheap usage and API limits.
- [Oracle Java SE 25 — MemoryPoolMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/MemoryPoolMXBean.html): JVM pool usage, `HEAP`/`NON_HEAP` types.
- [Oracle Java SE 25 — BufferPoolMXBean](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/BufferPoolMXBean.html): managed direct/mapped buffer pools.
- [OpenJDK JEP 444 — Virtual Threads](https://openjdk.org/jeps/444): Java 21 virtual threads, contrasted with platform-thread native stacks.