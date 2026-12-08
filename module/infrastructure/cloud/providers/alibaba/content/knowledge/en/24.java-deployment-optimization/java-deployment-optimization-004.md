# Evaluating GC, Heap, Metaspace, and Native Memory for Java Applications on Alibaba Cloud

## Learning Objectives

After this lesson, learners can:

1. Map out the memory layout of a **HotSpot JVM** process: Java heap, metaspace, compressed class space, code cache, direct/mapped buffers, thread stacks, JVM internal/GC structures, and native library memory.
2. Correctly distinguish **used, committed, reserved, max, RSS/RES, cgroup `memory.current`, and container memory working set**; never sum them into a meaningless total.
3. Read signals of **young/mixed/full GC, allocation rate, promotion, post-GC old-gen occupancy, pause time, throughput, and CPU overhead**, including observability differences between G1 and ZGC.
4. Select an appropriate GC for Spring Boot applications on **Alibaba Cloud ECS, ACK, or SAE** based on the actual JDK, heap size, p95/p99 latency, CPU, and cost rather than a generic "best flags" list.
5. Diagnose **`java.lang.OutOfMemoryError: Java heap space`**, **`Metaspace`**, **`Direct buffer memory`**, **`unable to create native thread`**, and **ACK `OOMKilled`** as distinct failure mechanisms.
6. Use **`jcmd`, JFR, GC unified logging, heap histograms/dumps, `MemoryMXBean`, `BufferPoolMXBean`, and Native Memory Tracking (NMT)** safely under controlled conditions.
7. Recognize the limitations of NMT, heap dumps, and ARMS: JNI/native allocators, memory-mapped pages, file caches, and thread stacks are not fully visible in standard JVM non-heap panels.
8. Build a safe **memory budget** balancing heap, off-heap, metaspace, stacks, code cache, agents, GC structures, and auxiliary processes under the Pod/cgroup memory limit.
9. Correlate data across **ARMS JVM Monitoring, Managed Service for Prometheus, SLS, CloudMonitor, and ACK events**, avoiding mistaking a flat heap chart for an OOM-proof container.
10. Practice a before-and-after measurement workflow, build alerts/runbooks, tune configurations, and weigh cost trade-offs when adding resources or changing GC.

> **Scope:** This lesson primarily illustrates **OpenJDK/HotSpot Java 21** and Java/Spring Boot applications deployed on Alibaba Cloud. Differences in flags and metrics across OpenJDK 17, 21, 23, 24, 25, GraalVM Native Image, and other JVM distributions must be verified on the target runtime. Example memory sizes, timings, RPS, and costs are **illustrative values for learning**, not Alibaba Cloud defaults or SLAs.

## 1. Why Watching Only "Heap Used 60%" Is Insufficient

In the **CLOUD_PROVIDERS_ALIBABA** module, learners practice operating applications across ECS, ACK, containers, serverless, and services such as OSS, RDS, Tair, and MSE. A Spring Boot service may use:

- Spring MVC/Tomcat with large numbers of request threads;
- JDBC/HikariCP and TLS connections to RDS/Redis/Tair;
- Netty, Reactor, gRPC, or OSS SDKs using **direct buffers**;
- Hibernate, Jackson, Spring proxies, and dynamic bytecode generating substantial class metadata;
- ARMS Java agent, OpenTelemetry, JNI, or libraries with native allocations;
- G1/ZGC and the JIT compiler consuming both CPU and memory.

A Pod with a **2 GiB** memory limit, configured with **`-Xmx1536m`** and showing only **900 MiB heap used** post-GC, can still be killed by Linux cgroup `OOMKilled` when total container memory exceeds 2 GiB.

~~~mermaid
flowchart TB
    APP["Java application / Spring Boot"] --> JVM["HotSpot JVM process"]
    JVM --> HEAP["Java heap: application objects"]
    JVM --> META["Metaspace + class space"]
    JVM --> CODE["JIT code cache"]
    JVM --> GC["GC / VM internal structures"]
    JVM --> THREADS["Platform-thread stacks"]
    JVM --> DIRECT["Direct/mapped buffers"]
    JVM --> JNI["JNI / native libraries / malloc"]
    JVM --> MISC["Allocator, TLS, profiling agents"]
    HEAP --> CGROUP["Container cgroup memory limit"]
    META --> CGROUP
    CODE --> CGROUP
    GC --> CGROUP
    THREADS --> CGROUP
    DIRECT --> CGROUP
    JNI --> CGROUP
    MISC --> CGROUP
    SIDECAR["Sidecar / other container processes / cache"] --> CGROUP
~~~

This diagram shows **contributing sources**, not an exact sum of counters: some virtual memory regions are reserved without being resident, and monitoring tools have overlapping or differing scopes. **Sidecars in separate containers may have separate memory limits; Pod/cgroup quotas and accounting depend on Kubernetes/cgroup configuration.** Do not blindly add sidecar RSS into the JVM container's limit if they run in separate cgroups.

### 1.1. Three First Questions During an Incident

| Question | Evidence Needed | Premature Conclusion to Avoid |
| --- | --- | --- |
| Did the JVM throw an **OutOfMemoryError**? | Application logs, exception text, heap dump if generated | No heap dump = no OOM |
| Was the container **OOMKilled**? | Pod `lastState`/exit code/events, cgroup `memory.events` | Full heap is guaranteed to be the cause |
| Is the host/Pod slow because of GC? | GC logs/JFR, pause distribution, allocation, CPU, request latency | Higher GC count = GC is broken |

**Java OOME** happens when a runtime allocation region cannot satisfy a request. **Linux OOM kill** can send SIGKILL when the cgroup or node runs out of memory, typically **without a Java exception or chance to write a heap dump**.

### 1.2. Choosing the Right Metric for Each Goal

| Goal | Suitable Metric / Tool | Notes |
| --- | --- | --- |
| Observe object pressure | Post-GC heap used, allocation rate, histogram/JFR | Pre-GC heap used includes uncollected garbage |
| Inspect heap cap | `-Xmx` / `MemoryMXBean` max / VM flags | Not equivalent to Pod limit |
| Inspect JVM native footprint | NMT, metaspace, direct buffers, thread counts | NMT misses some third-party JNI allocations |
| Inspect **process resident memory** | `/proc/PID/status`, `/proc/PID/smaps_rollup`, `top` RSS | Does not always equal total NMT committed |
| Inspect **cgroup quota-charged memory** | cgroup `memory.current`, `memory.stat`, `memory.events` | Includes file cache/kernel charges depending on cgroup |
| Check `OOMKilled` events | Kubernetes Pod events / last termination reason | Check Pod/container OOM separately from node OOM |
| Measure user-visible impact | ARMS request p95/p99, errors, throughput | Correlate with JVM/Pod timelines |

## 2. JVM Memory Map: Heap and Off-Heap Regions

### 2.1. Java Heap

The heap holds objects and arrays in managed Java memory governed by the collector. In **G1**, the heap is divided into **regions** acting as young (eden/survivor), old, or humongous. Reachable Java objects are **live**; unreachable objects become candidates for reclamation in a suitable collection.

Key counters:

- **Heap used:** bytes currently occupying the heap, including uncollected garbage—**not strictly the live set**.
- **Heap committed:** memory committed by the JVM for the heap; may exceed used.
- **Heap max:** max heap allowed by JVM ergonomics/`-Xmx`; not all memory is necessarily allocated or resident.
- **Live set / post-GC occupancy:** approximates surviving objects after relevant collector cycles; inspect across multiple cycles rather than one snapshot.

~~~text
Memory used  <== <= memory committed <= memory max (if max is defined)
Memory committed does not necessarily equal process RSS.
Memory max (-Xmx) is not the limit of the entire Java process.
~~~

Measure **the curve shape across multiple GC cycles**, not just pre-GC heap used. If heap grows with RPS and drops back to baseline, that can be completely normal. If **old/live occupancy after major/mixed/concurrent collections** climbs steadily under constant workload, investigate retention/leaks.

### 2.2. Metaspace and Compressed Class Space

**Metaspace** is a native-memory area primarily storing class metadata (HotSpot Java 8+). When **compressed class pointers** are enabled, the JVM maintains a **Compressed Class Space** for class metadata; a large *reserved address space* does not mean resident bytes.

Sources of metaspace growth:

- The application loads more legitimate classes;
- Frameworks generate proxies/subclasses (Spring AOP, Hibernate, Byte Buddy, cglib, dynamic scripting);
- Hot-reload or plugin systems create **new `ClassLoader`s** while references to old loaders remain retained;
- Runtime instrumentation or Java agents increase class footprint;
- Massive library/class counts in a monolith or fat JAR.

**OOME: Metaspace** occurs when metaspace cannot expand or allocate, including hitting **`-XX:MaxMetaspaceSize`**. However, **raising `MaxMetaspaceSize` does not fix a classloader leak**; it only delays the failure or increases Pod memory pressure.

### 2.3. Code Cache, Compiler, and GC Structures

The HotSpot JIT compiler stores generated machine code in the **code cache**. This sits outside the Java heap and has bounds like **`-XX:ReservedCodeCacheSize`**. When the code cache nears exhaustion, the JVM may throttle or disable compilation, degrading throughput and latency.

Garbage collectors require extra native structures such as card tables, remembered sets, marking/relocation metadata, and worker thread resources. Selecting G1 vs. ZGC and sizing `Xmx` affect **not only the heap**, but also native overhead and CPU.

### 2.4. Direct Buffers, Mapped Memory, and JNI

**`java.nio.ByteBuffer.allocateDirect()`**, Netty, and many transports manage native/off-heap memory to reduce copies or speed up I/O. Java `BufferPoolMXBean`s report JDK-managed **direct/mapped buffer pools**; they **do not include every** native allocation from Netty, JNI, or third-party `malloc`.

- **`-XX:MaxDirectMemorySize`** applies to **certain JDK NIO direct buffer allocations**; it is not a hard cap for all `malloc`/native code.
- Memory-mapped files can hold huge virtual mappings; resident pages and page-cache accounting depend on workload and OS.
- JNI libraries, compression/image codecs, DNS/TLS/allocators, and profiling agents can allocate native memory outside full visibility of JVM `MemoryMXBean`s and NMT.

### 2.5. Thread Stacks and Native Threads

Each **platform thread** typically requires stack memory sized by **`-Xss`** and the OS, plus native thread structures. Surging thread counts raise RSS, virtual address space, and cgroup pressure even when heap stays flat.

Java **virtual threads** (Java 21) do not map 1:1 to dedicated OS thread stacks. Virtual-thread continuations and objects carry their own costs while carrier/platform threads still exist. **Never multiply `-Xss` × virtual thread count** to estimate native stack memory.

### 2.6. Commonly Overlooked Regions

| Category | When Suspect | Tools |
| --- | --- | --- |
| Java heap | Retained objects, caches/listeners/queues | JFR, heap dump/MAT |
| Metaspace/Class | Dynamic proxies, classloader leaks | `jcmd VM.metaspace`, class stats, NMT |
| Code cache | JIT code nearing limit | JMX code cache, `jcmd codecache` |
| Direct buffers | Netty/gRPC/OSS streaming, pooled buffers | `BufferPoolMXBean`, Netty metrics, NMT/allocator |
| Thread stacks | Thread-per-request/executor leaks | `ThreadMXBean`, `jcmd Thread.print`, `ps` |
| JNI/malloc | Native libraries, TLS/codecs | RSS/smaps, native/allocator profilers |
| Memory-mapped data | Search/index/cache, large mmap files | `/proc/PID/smaps_rollup`, `memory.stat` |
| Agents/profilers | ARMS/OTel instrumentation, profiling | Agent metrics, NMT baseline/compare |

## 3. Distinguishing Memory Numbers: Used, Committed, Reserved, RSS, and cgroup

### 3.1. `MemoryUsage` in the Java Management API

Per **`java.lang.management.MemoryUsage`**, each memory pool exposes:

| Field | Meaning | Caveat |
| --- | --- | --- |
| **init** | Initial size requested by the JVM | Does not necessarily reflect RSS |
| **used** | Bytes currently used in the JVM region | Heap used may include uncollected garbage |
| **committed** | Bytes guaranteed/committed by the JVM for that region | Does not equal resident physical RAM |
| **max** | Maximum allocation limit if defined | Can return **-1** (undefined) |

Never compute usage % if `max=-1`. For example, metaspace has no finite `max` unless capped; dashboards often plot `committed` instead of `max`.

### 3.2. Reserved Virtual Memory Is Not RSS

~~~text
NMT sample (simulated):

Total: reserved=5,500 MB, committed=1,450 MB
Java Heap: reserved=2,048 MB, committed=900 MB
Class: reserved=1,050 MB, committed=120 MB
Thread: reserved=500 MB, committed=50 MB
... Other, GC, Code, Compiler, Arena Chunk, Internal ...

Linux /proc/<PID>/status:
VmRSS = 1,300,000 kB
~~~

**Do not add 5.5 GB of reserved virtual memory into the Pod's "RAM in use."** The JVM reserves large virtual address ranges for compressed class space, heap, and code, while only a fraction is committed and only part of committed memory is resident.

### 3.3. Process RSS / RES

**Resident Set Size (RSS)** is the physical page footprint currently resident in a process's address space, including shared mappings per process accounting. Not every RSS page is private physical memory belonging solely to that process.

Linux inspection sources:

~~~bash
# Run inside the authorized ECS/ACK container using the real PID.
cat /proc/1/status | grep -E 'VmRSS|VmSize|VmData|VmStk|Threads'
cat /proc/1/smaps_rollup
ps -o pid,rss,vsz,nlwp,comm -p 1
~~~

**PID 1** is the JVM only when the container entrypoint launches Java directly as PID 1. If the entrypoint is a shell or supervisor, locate the actual Java PID rather than reading the shell's memory.

### 3.4. cgroup Memory in ACK

Under Linux **cgroup v2**, the container's cgroup typically exposes:

~~~bash
cat /sys/fs/cgroup/memory.max
cat /sys/fs/cgroup/memory.current
cat /sys/fs/cgroup/memory.peak
cat /sys/fs/cgroup/memory.events
cat /sys/fs/cgroup/memory.stat
~~~

These files **depend on runtime, mount namespace, and cgroup version**; on cgroup v1, look for equivalents such as **`memory.limit_in_bytes`** and **`memory.usage_in_bytes`**. Do not hardcode cgroup v2 paths across every node.

| cgroup v2 Value | How to Interpret |
| --- | --- |
| **`memory.max`** | Memory limit; may read **`max`** if no hard limit is set |
| **`memory.current`** | Total memory currently charged to this cgroup |
| **`memory.peak`** | Peak cgroup charge (if kernel supports it) |
| **`memory.events: oom_kill`** | Cgroup OOM kills occurred; inspect deltas and timelines |
| **`memory.stat: anon/file/slab`** | Breakdown of anonymous pages, page cache, and kernel allocations |

Cross-check **cgroup `memory.current` / working set**, process RSS, and JVM counters. They do not match numerically because caches, kernel accounting, side processes, shared pages, and cgroup scopes differ.

### 3.5. A Planning Heuristic, Not a Monitoring Equality

When **budgeting** a Java container:

\[
L_{\mathrm{container}}
\gt H_{\mathrm{peak,committed}}
+ M_{\mathrm{meta}}
+ M_{\mathrm{class/code/GC}}
+ M_{\mathrm{direct/native}}
+ M_{\mathrm{threads}}
+ M_{\mathrm{agents}}
+ M_{\mathrm{other}}
+ \mathrm{safety\ margin}.
\]

Here **L** is the memory limit and the M terms are **non-overlapping** estimated demands within the same cgroup. This is a **capacity planning heuristic**—do not blindly sum numbers from two dashboards without removing overlapping scopes. Specifically, **NMT "total committed" already includes heap, metaspace, code, and threads**—never add NMT total to heap again.

**Key target:** cgroup charge and peak memory **must remain below the limit with adequate headroom**; application SLOs must still pass under peak traffic and rolling updates, not merely survive startup.

## 4. GC in Java 21: Mechanics, Selection, and Misconceptions

### 4.1. GC Is Part of Application Overhead

Garbage collection automatically finds and reclaims unused objects. While eliminating manual free bugs, GC **does not eliminate**:

- Retention leaks: caches/collections/listeners holding objects indefinitely;
- High object allocation rates from JSON parsing, ORMs, buffers, and temporary strings;
- Native memory leaks from JNI or direct buffers;
- Thread leaks, unbounded queues, or connection pool leaks;
- Latency from safepoints, object copying, concurrent marking, or CPU saturation.

A larger heap can reduce collection frequency while increasing RSS and **RAM/Pod scheduling costs**. A smaller heap saves reservation but risks constant GC or OOME. **Measure end-to-end efficiency.**

### 4.2. Young, Old, Live Set, Allocation Rate

In **G1**, regions are partitioned into:

- **Eden:** most newly allocated objects.
- **Survivor:** objects surviving a number of young collections.
- **Old:** long-lived/promoted objects, or humongous regions.
- **Humongous:** objects larger than or equal to roughly **half a G1 region size**, allocated across one or more humongous regions.

~~~mermaid
flowchart LR
    ALLOC["Allocation"] --> EDEN["Eden regions"]
    EDEN --> YOUNG{"Young GC"}
    YOUNG -- "Dead" --> FREE["Reclaim"]
    YOUNG -- "Alive" --> SURV["Survivor regions"]
    SURV -- "Age / pressure" --> OLD["Old regions"]
    OLD --> MIX["Mixed / concurrent collection"]
    BIG["Large object"] --> HUM["Humongous regions"]
    HUM --> MIX
~~~

**A high Young GC count alone does not indicate a problem.** Under high throughput and allocation, frequent short young collections are often preferable to rare, very long Full GCs.

### 4.3. G1 Is a Sensible Starting Point on JDK 21

In HotSpot Java 21, **G1 GC is the default collector for common server setups**. G1 balances throughput and stop-the-world pause durations via phased collections and a pause-time target.

Key reminders from the Oracle **G1 GC Tuning Guide**:

- **`-XX:MaxGCPauseMillis=200`** is a **soft goal** in reference configurations, **not an SLA or hard upper bound**.
- With high live data and high allocation/promotion rates, G1 can still hit long pauses or Full GCs.
- **`-Xmn` and `-XX:NewRatio`** or fixing young generation size can undermine G1's ability to self-tune pause targets. Do not blindly copy legacy CMS/Parallel GC flags.
- G1 needs CPU cycles for concurrent marking and GC worker threads; ACK CPU throttling degrades G1 performance as well.
- Humongous allocations can trigger heap fragmentation and premature marking cycles.

Initial JDK 21 lab configuration example:

~~~bash
java \
  -XX:+UseG1GC \
  -Xms512m -Xmx1024m \
  -XX:MaxGCPauseMillis=200 \
  -Xlog:gc*,safepoint:stdout:time,uptime,level,tags \
  -jar app.jar
~~~

**This is a lab starting point**, not a universal Pod template. Measure defaults before setting `MaxGCPauseMillis`; **do not lower the target to 5 ms** without benchmark proof, as throughput and CPU overhead can worsen.

### 4.4. ZGC Across JDK Versions

**ZGC** performs most work concurrently to minimize stop-the-world pauses, trading off CPU, allocation headroom, and memory footprint. Do not assume all ZGC versions behave identically:

| JDK | ZGC Characteristics to Know |
| --- | --- |
| **Java 17** | ZGC exists, but **not Generational ZGC (JEP 439)** |
| **Java 21** | Introduces **Generational ZGC** (JEP 439); confirm/enable via its release flag |
| **Java 23** | Generational mode becomes ZGC default under **JEP 474** |
| **Java 24+** | Non-generational ZGC mode removed under **JEP 490** |

Example on **JDK 21** to benchmark Generational ZGC:

~~~bash
java \
  -XX:+UseZGC -XX:+ZGenerational \
  -Xms512m -Xmx1024m \
  -Xlog:gc*:stdout:time,uptime,level,tags \
  -jar app.jar
~~~

On **JDK 24/25**, do not blindly copy `-XX:+ZGenerational`; generational mode is the sole remaining ZGC mode. Across JDK builds/vendors, flags may be deprecated, removed, or prevent startup; check `java -XX:+PrintFlagsFinal -version` and release notes.

**Do not choose ZGC solely for lower GC pauses** if throughput drops, CPU throttling rises, cgroup memory hits its limit, or business p99 fails to improve.

### 4.5. Parallel/Serial GC and Other Collectors

| GC | Key Characteristics | Typical Use Cases |
| --- | --- | --- |
| **G1** | Balanced latency/throughput, generational, concurrent phases | Most Spring Boot services in Java 21 labs |
| **ZGC** | Low-latency, mostly concurrent; CPU/memory trade-offs | Strict pause-sensitive SLOs with ample headroom |
| **Parallel** | Throughput-focused; collection pauses can be longer | Batch jobs or workloads prioritizing total throughput |
| **Serial** | Single GC thread, minimal footprint | Small JVMs / constrained CPUs where appropriate |
| **Shenandoah** | Low-pause collector in certain JDK distributions/builds | Only when supported by vendor/build and benchmarked |

**No single GC fits every workload**; verify availability and flags on your exact runtime build and architecture. On Java 21, do not propose **CMS**: it was removed in JDK 14.

### 4.6. Differences in GC Event Duration

In **ARMS JVM Monitoring**, Alibaba Cloud distinguishes:

- For collectors other than ZGC/Shenandoah, many GC duration charts reflect **STW pause durations**.
- For **ZGC/Shenandoah**, **Pauses** measure STW intervals, whereas **Cycles** measure total concurrent GC cycle duration—**not that the application stopped for the entire cycle**.

If a ZGC cycle lasts 800 ms while STW pauses are only a few milliseconds, **never** report an 800 ms event as "800 ms application pause latency." Always check throughput, CPU, and request p99.

### 4.7. Fair GC Comparisons

An A/B test of G1 vs. ZGC is valid only when holding constant:

1. **JDK build/vendor/version** (except what is under test), architecture, and container image.
2. Heap budget / cgroup memory limit valid for both collectors.
3. Pod CPU requests/limits, replica count, and warm-up/JIT state.
4. Payload mix, RPS, concurrency, cache hit rates, and dataset size.
5. Downstream network/RDS/Tair p95 latency during the same period.
6. JFR/ARMS instrumentation and logging overhead.
7. Outcomes measured: API p95/p99, GC STW p99, allocation rate, GC CPU, peak RSS, throughput, OOM/restarts, and **cost per 1,000 requests**.

A collector that cuts GC pauses without improving API latency may not justify changing production. Conversely, when already **CPU-throttled**, adding concurrent GC workers can steal CPU from request threads.

## 5. Reading GC Logs Like an Investigation, Not Just Counting Full GCs

### 5.1. Enabling Unified Logging Safely

Java 9+ uses **unified JVM logging**. Java 21 G1 example:

~~~bash
java \
  -Xms512m -Xmx1g -XX:+UseG1GC \
  '-Xlog:gc*,safepoint:file=/var/log/myapp/gc.log:time,uptime,level,tags:filecount=5,filesize=20M' \
  -jar /app/app.jar
~~~

For ephemeral containers without a persistent writable log directory, use:

~~~bash
java -Xmx1g \
  '-Xlog:gc*:stdout:time,uptime,level,tags' \
  -jar /app/app.jar
~~~

**Never enable `-Xlog:all=trace` in production**: log volume and CPU overhead can be massive, inflating SLS ingestion bills. If writing to files, manage filesystem permissions, disk/quotas, rotation, and shipping; logs in ephemeral container filesystems disappear when Pods are deleted.

### 5.2. Anatomy of a Sample GC Log Line

~~~text
[2026-11-29T10:02:15.123+0700][125.456s][info][gc]
GC(42) Pause Young (Normal) (G1 Evacuation Pause) 768M->520M(1024M) 31.5ms
~~~

This is an **illustrative log**, not captured from a live JVM. Components:

- **GC(42)**: event ID.
- **Pause Young / G1 Evacuation Pause**: GC type and cause.
- **768M → 520M**: pre- and post-pause heap occupancy per log format.
- **(1024M)**: logged committed/capacity at that point per collector output format.
- **31.5ms**: pause/event duration; does not equal p99 request latency.

**Do not conclude from one log line that live heap = 520M permanently**, because regions/objects are also reclaimed in mixed/concurrent phases and as workload shifts.

### 5.3. Patterns to Recognize

| Log / Metric Pattern | Hypothesis | Next Step |
| --- | --- | --- |
| Frequent Young GCs, short pauses | High allocation rate or small heap | Check throughput/CPU and JFR allocation hotspots |
| Post-GC old occupancy rises steadily | Retention/leak or growing working set | Heap dump, GC roots, compare traffic |
| Prolonged Mixed GCs | High old-region live data | Inspect G1 phase logs, promotion, humongous allocations |
| **Pause Full (G1 Compaction Pause)** | Collector falling behind; pressure/fragmentation | Inspect pre-Full-GC logs, heap vs. live set |
| **Evacuation Failure** | Insufficient free destination regions to copy objects | Heap pressure, promotion rate, sizing/tuning |
| Humongous allocation spikes | Large arrays/buffers trigger early marking | JFR allocations, payload caps, streaming |
| Long ZGC cycles with tiny pauses | Concurrent GC work | Measure CPU/throughput; do not treat cycle as STW |
| Normal GC logs while RSS climbs | Native/direct/threads/JNI/caches | NMT, cgroup/process memory |

### 5.4. GC Performance Indicators

Practical indicators:

| Metric | Interpretation | Caveat |
| --- | --- | --- |
| **GC pause p95/p99** | Distribution of STW pause times | Do not equate with API p99 |
| **GC throughput** | Useful application time vs. GC overhead | Concurrent collectors incur CPU work beyond STW pauses |
| **Allocation rate** | Bytes of new objects per second | High rate does not automatically mean leak |
| **Promotion rate** | Bytes promoted from young to old | High rate increases old-gen pressure |
| **Post-GC old occupancy** | Occupied/retained bytes after relevant cycles | Compare across multiple cycles under steady load |
| **Full GC count/duration** | Whole-heap reclamation events | One Full GC does not automatically require raising `Xmx` |
| **Container memory peak** | Memory charge approaching limit | Linked to `OOMKilled`, beyond heap |
| **CPU throttling** | Cgroup CPU quota throttling CPU work | Slows both GC and request handling |

A heuristic for **STW overhead** over a measurement window is:

\[
R_{\mathrm{STW}} \approx
\frac{\sum \text{GC STW pause durations}}{\text{window wall-clock duration}}.
\]

For example, 1.2 seconds of total GC STW over 60 seconds → roughly **2% wall-time pause fraction**. This is **not** the percentage of CPU spent on GC when concurrent phases run, and other safepoints can also pause the application.

### 5.5. Do Not Use `System.gc()` as a Casual Test

`System.gc()` only requests the JVM to consider collection; it **does not guarantee** a specific collection type or immediate return of native/OS RAM. Under some configs, explicit GC triggers significant pauses; calling it in production endpoints to "free RAM" is an anti-pattern.

When running heap dumps/histograms, some commands force a safepoint or full collection beforehand. Always record **the exact command run, timestamp, impact, and whether it altered metrics**.

### 5.6. When to Fix Code Instead of GC Flags?

- Response builders constructing a `List` of millions of DTOs → use streaming/pagination and hard caps.
- Caches lacking TTL/`maxSize` → configure eviction policies, bounded/weak caches where fitting.
- Large JSON payload parsing creating huge temporary Strings → streaming JSON/deserialization, fewer copies.
- ORMs loading entire result sets → query paging/streaming and proper fetch sizes.
- Unbounded queues / pending `CompletableFuture`s → bounded concurrency and backpressure.
- Repeated Hibernate/Spring proxy generation → reuse factories, fix classloader lifecycles.

**Change GC only after measuring**; many issues stem from **allocation patterns and retention**, not the collector.

## 6. Heap Diagnostics: Using `jcmd`, JFR, and Heap Dumps at the Right Time

### 6.1. Preparation Before Gathering Evidence

On an authorized ECS/ACK lab or target process:

~~~bash
java -version
jcmd -l
jcmd 1 VM.version
jcmd 1 VM.command_line
jcmd 1 VM.flags
jcmd 1 GC.heap_info
~~~

**Replace PID 1 with the actual Java PID.** `jcmd` requires **JDK diagnostic tools** and compatible attach privileges; JRE/minimal images often lack `jcmd`, and Kubernetes `securityContext`/PID namespaces can block attach. Do not bake JDK debug tools and root privileges into production images solely for convenience; use debug image variants or ephemeral debug workflows approved by security.

Note that **`VM.command_line` can reveal arguments or system properties containing secrets** if misconfigured. Retain only redacted output and restrict who can execute diagnostics.

### 6.2. Heap Histogram: Seeing Object Types Consuming Heap

~~~bash
# Consider High impact; run with proper approval.
jcmd 1 GC.class_histogram

# Depending on investigation goal: -all includes uncollected objects.
jcmd 1 GC.class_histogram -all
~~~

Per JDK 21 `jcmd`, **`GC.class_histogram` has high impact** on large heaps; by default it may force a collection/safepoint, while `-all` counts unreachable objects and changes interpretation. Histograms show **class, instance count, and shallow bytes**, not why objects remain retained.

Condensed example:

~~~text
 num     #instances        #bytes      class name
   1       1100000      95000000      [B
   2        240000      58000000      java.lang.String
   3         95000      18000000      java.util.HashMap$Node
...
~~~

**Simulated figures.** High byte-array counts are normal during file/JSON processing; compare against a same-load baseline and trace **retaining references** before calling it a leak.

### 6.3. Heap Dumps to Find Dominators and GC Roots

~~~bash
# Lab only or per incident/change approval; requires disk space.
jcmd 1 GC.heap_dump /var/diagnostics/java-heap-20261129.hprof

# Java 21: -all skips forcing a full GC before dumping,
# but includes unreachable objects, altering analysis.
jcmd 1 GC.heap_dump -all /var/diagnostics/java-heap-all.hprof
~~~

**Both commands are high impact**: they can pause the app while dumping, write gigabytes to disk, spike I/O, exhaust Pod ephemeral storage, and even push the container over its memory limit via page cache. **Never run casually** in production; verify:

1. Acceptable heap size, disk quota, and pause duration.
2. A private, secure volume with ample space; never write dumps to world-readable paths.
3. Access restrictions and retention TTLs; heap dumps commonly contain **tokens, sessions, PII, request payloads, and caches**.
4. Offline analysis with **Eclipse Memory Analyzer (MAT)** or an approved tool.
5. Inspect **Dominator Tree**, **Retained Heap**, and paths to **GC Roots**; never conclude from shallow size alone.
6. Compare multiple dumps under equivalent loads, noting whether dumping triggered GC and altered heap state.

The **Dominator tree** reveals objects/structures keeping most of the heap alive. For instance, a static `ConcurrentHashMap` holding millions of `UserSession`s may be the root cause; shrinking `-Xmx` will not break that reference.

### 6.4. Automatic Dump on Java Heap OOME

Example JVM startup flags:

~~~bash
java \
  -Xms512m -Xmx1024m \
  -XX:+HeapDumpOnOutOfMemoryError \
  -XX:HeapDumpPath=/var/diagnostics \
  -XX:+ExitOnOutOfMemoryError \
  -jar app.jar
~~~

Explanation:

- `HeapDumpOnOutOfMemoryError` instructs HotSpot to write a heap dump on **eligible Java `OutOfMemoryError`s**; it does not guarantee dumps for every failure mode.
- `HeapDumpPath` must be writable, adequately quota-sized, and securely managed.
- `ExitOnOutOfMemoryError` exits the app on eligible OOMEs so the orchestrator can restart it per policy; **it does not fix data corruption or guarantee transaction rollback**.
- On **cgroup `OOMKilled`**, the kernel may SIGKILL immediately **without giving the JVM a chance to handle OOME, dump, or run shutdown hooks**.

**Never auto-upload heap dumps to public OSS buckets.** When shipping dumps to OSS, use a private bucket, least-privilege RAM role, encryption, lifecycle retention, auditing, and an approved secure-transfer workflow.

### 6.5. Java Flight Recorder (JFR) for Allocations and GC Events

JFR captures JVM, thread, allocation, GC, and runtime events with configurable detail. Java 21 example:

~~~bash
# Record a 2-minute window; never run unbounded without disk/retention policies.
jcmd 1 JFR.start name=memory-lab settings=profile duration=2m \
  filename=/var/diagnostics/memory-lab.jfr

jcmd 1 JFR.check
~~~

Open the file in **Java Mission Control (JMC)** or an approved JFR tool. Inspect:

- **Allocation in new TLAB / outside TLAB** or allocation samples;
- Hot method call stacks driving allocations;
- GC pause events, heap summaries, allocation/copy/promotion pressure;
- Thread allocation stats and active thread counts;
- Safepoints, CPU, locks, and correlation with request latency.

**`settings=profile` incurs higher overhead than `default`**, and JFR allocation profiling is sampled/aggregated depending on event types; do not assume recorded allocation samples equal exact byte-for-byte totals. Measure impact in staging and avoid unbounded production recordings.

### 6.6. Is the Heap Truly Growing?

A sound investigation sequence:

1. Mark a **warm-up** window; do not mistake initial classloading/JIT for a leak.
2. Record RPS, payload mix, cache size, and **post-GC old/live occupancy** every few minutes.
3. Compare occupancy at **matching GC points**, never comparing "early post-GC" against "late pre-GC."
4. Track allocation/GC throughput and CPU.
5. If post-GC baseline climbs steadily under constant load, capture JFR or a heap dump in lab/canary.
6. Trace retained objects/GC roots and fix caches/listeners/streams/collections.
7. Re-test post-fix under identical load long enough to confirm old-gen plateaus again.

### 6.7. Application Retention Leak Example

~~~java
import java.util.Map;
import java.util.concurrent.ConcurrentHashMap;

public final class UnboundedCacheExample {
    // Illustrative anti-pattern: no TTL, maxSize, or eviction.
    private static final Map<String, byte[]> CACHE =
        new ConcurrentHashMap<>();

    public static void store(String key, byte[] payload) {
        CACHE.put(key, payload);
    }
}
~~~

If every request inserts a new key into `CACHE`, live heap grows unboundedly. **Fix with a bounded cache using appropriate TTL, max size, or weight**, rather than letting OOME act as eviction. For large datasets, consider **Tair** as an external cache while still enforcing key TTLs, serialization size limits, and network/cost budgets.

### 6.8. Do Not Use Heap Dumps to Explain Every OOM

| Incident | How Does a Heap Dump Help? | Priority Additional Tools |
| --- | --- | --- |
| Java heap OOME | Usually helpful for finding retained objects | GC logs, JFR, MAT |
| Metaspace OOME | Can reveal `ClassLoader` roots | `VM.metaspace`/`show-loaders`, class loading |
| Direct buffer OOME | Shows `ByteBuffer` wrappers, not all native bytes | `BufferPoolMXBean`, NMT, Netty allocator |
| Unable to create native thread | Usually unhelpful | Thread count, `-Xss`, pids/cgroup, ulimit |
| ACK `OOMKilled`, flat heap | Dump may not exist | cgroup `memory.current`/`stat`, RSS, NMT |
| Third-party JNI leak | Heap dump usually misses main source | Native allocator profiling, smaps/RSS |

## 7. Metaspace: Class Loading, ClassLoader Retention, and Code Cache

### 7.1. When Is Metaspace Growth Normal?

In Spring Boot, startup can load tens of thousands of classes across dependencies, auto-configurations, proxies, Hibernate/Jackson, and libraries. The JVM may also load classes lazily after warm-up.

**Normal pattern:** metaspace committed/used rises at startup, then plateaus or shifts slightly; loaded class counts stabilize with occasional class unloading after appropriate collections.

**Pattern requiring investigation:** loaded class counts, metaspace used/committed, and classloader counts climb steadily over hours **despite steady traffic** or after each script reload/compile. Potential causes:

- ClassLoader leak: static singletons, `ThreadLocal`s, thread pools, or listeners retaining old classloaders;
- Per-request dynamic proxy generation instead of caching/reusing;
- Unbounded Groovy/Janino/bytecode generation per payload;
- Repeated deployments/hot reloads allocating new loaders;
- Agent instrumentation growth or unusual classloader isolation.

### 7.2. `MetaspaceSize` Is Not a Fixed Memory Size

| Flag | Explanation | Note |
| --- | --- | --- |
| **`-XX:MetaspaceSize`** | Initial threshold related to triggering metadata collection / class unloading | Not "initial reserved metaspace = exact N MiB" |
| **`-XX:MaxMetaspaceSize`** | Runtime cap on metaspace/class metadata | Setting too low can trigger OOME: Metaspace |
| **`-XX:CompressedClassSpaceSize`** | Caps compressed class space when active | Reserved virtual space does not equal RSS |
| **`-XX:+ClassUnloading`** | Enables class unloading per collector when supported | Unloads classes only if classloader/classes become unreachable |

**Do not start with `MaxMetaspaceSize=128m` to "save memory"** on a dependency-heavy Spring Boot app without measuring. If cgroup limits are tight, include metaspace in the budget; arbitrarily capping it too tight creates **new outages**, not optimizations.

### 7.3. Tools for Measuring Classes and ClassLoaders

~~~bash
# Java 21, proper attach permissions, use actual PID.
jcmd 1 VM.metaspace basic
jcmd 1 VM.metaspace show-loaders
jcmd 1 VM.metaspace show-loaders show-classes
jcmd 1 Compiler.codecache
~~~

Per JDK 21 `jcmd`, **`VM.metaspace basic`** can print summaries without a safepoint; detailed `show-loaders`/`show-classes` carries **higher impact and massive output**, especially in class-heavy apps. Never run `show-classes` continuously in latency-sensitive production.

### 7.4. Analyzing a Hypothetical ClassLoader Leak

~~~text
After 10 minutes:
  Loaded classes:       18,000
  ClassLoaders:            140
  Metaspace used:        160 MB

After 2 hours (same traffic pattern):
  Loaded classes:       98,000
  ClassLoaders:          2,800
  Metaspace used:        650 MB
~~~

**Simulated numbers.** Questions to ask:

1. Which package/plugin owns the new `ClassLoader`s? Are they closed/deregistered?
2. Are `ThreadLocal`s or static maps retaining references to classes/loaders?
3. Is bytecode/proxy generation running per request?
4. Is class unloading functioning as expected?
5. Is metaspace committed growing continuously, or only fragmentation/reservation?
6. Is the app doing repeated "hot deployments," or did an agent version change?

### 7.5. Signs of Code Cache Issues

When the code cache fills up, warnings appear and JIT compilation may be disabled or paused. The app keeps running, but throughput and latency degrade due to interpreter/JIT fallback.

Check with:

~~~bash
jcmd 1 Compiler.codecache
jcmd 1 Compiler.queue
jcmd 1 VM.flags
~~~

**Do not confuse code cache with application caches (Caffeine/Tair).** Code cache stores JIT-compiled machine code and is unaffected by clearing business caches.

### 7.6. Class Metadata and Heap Interact

`ClassLoader`s are Java objects on the heap, while their class metadata lives in native metaspace. A heap dump reveals **GC roots retaining a classloader**, while NMT/`VM.metaspace` quantifies **metadata memory**. Fixing a classloader leak requires **both views**, not tweaking a single JVM flag.

### 7.7. Fixes by Root Cause

| Root Cause | Proper Fix | Risky Band-Aid |
| --- | --- | --- |
| Unbounded proxy generation | Cache generated classes by valid signature, reuse factories | Raise `MaxMetaspaceSize` endlessly |
| Unclosed custom `ClassLoader` | Clear references, thread pools, listeners | Hourly restarts without investigation |
| `ThreadLocal` retaining loader | Call `remove()`/clean up per lifecycle | Repeated `System.gc()` |
| Agent instrumentation bloat | Test/upgrade agent compatibility, trim unneeded instrumentation | Disable all observability with no replacement |
| Legitimately large class count | Size metaspace accurately, prune unused dependencies | Set an overly tight cap |

## 8. Native Memory Tracking, Direct Buffers, and What Goes "Missing" from Heap Charts

### 8.1. What NMT Can and Cannot Do

**Native Memory Tracking (NMT)** is a HotSpot feature categorizing **JVM-managed native memory**, such as Java Heap, Class, Thread, Code, GC, Compiler, Internal, Symbol, and JDK-specific groups.

**Critical limitation per Oracle:** NMT **does not track all native allocations in third-party native code/JNI**, many JDK native libraries, or report full physical RSS. Therefore:

- NMT heap reserved/committed **does not equal heap used**.
- NMT total committed **does not equal process RSS or cgroup memory**.
- NMT will miss native leaks inside allocators not managed by HotSpot.
- NMT adds **roughly 5–10% overhead per Oracle** under certain conditions; measure before enabling broadly.

### 8.2. Enabling NMT at JVM Startup

~~~bash
# Lab/staging: summary has less detail/overhead than detail.
java \
  -XX:NativeMemoryTracking=summary \
  -Xmx1024m \
  -jar app.jar
~~~

During an approved investigation:

~~~bash
# Requires starting the JVM with -XX:NativeMemoryTracking=detail first.
java -XX:NativeMemoryTracking=detail -Xmx1024m -jar app.jar
~~~

**You cannot turn NMT on from `off` in a running JVM via `jcmd`.** `jcmd VM.native_memory shutdown` can stop tracking, not enable it. If a JVM started with `NMT=off`, using NMT requires restarting/rolling out with the startup flag; reduce risk using a **canary replica**.

### 8.3. Measuring Summary, Baseline, and Diff

~~~bash
jcmd 1 VM.native_memory summary scale=MB
jcmd 1 VM.native_memory baseline

# After a representative load interval:
jcmd 1 VM.native_memory summary.diff scale=MB

# Only when started with detail and approved:
jcmd 1 VM.native_memory detail scale=MB
jcmd 1 VM.native_memory detail.diff scale=MB
~~~

Taking a baseline immediately after JVM startup can mislead because **classloading and JIT** are still warming up. Create the baseline **after warm-up** and compare under matching RPS, cache state, batch schedules, and memory pressure.

### 8.4. Reading NMT Categories

~~~text
Native Memory Tracking (illustrative, NOT a real JVM capture):

Total: reserved=5120MB, committed=1420MB
- Java Heap (reserved=2048MB, committed=1024MB)
- Class (reserved=1090MB, committed=160MB)
- Thread (reserved=410MB, committed=42MB)
- Code (reserved=240MB, committed=54MB)
- GC (reserved=120MB, committed=105MB)
- Compiler (reserved=10MB, committed=10MB)
- Internal/Other/NMT/... (remaining categories)
~~~

Meaning:

- **Java Heap:** reservation usually follows max heap; committed expands/shrinks per collector.
- **Class:** often shows large compressed class space reservation with small committed bytes.
- **Thread:** reserved stack address space can exceed pages actually touched.
- **Code/GC:** code cache and collector structures tied to JVM selection/flags.
- **Other/Internal:** do not label every entry a "mysterious leak"; inspect baseline diffs.

Never sum `Class reserved + heap reserved + thread reserved` and claim the container needs that much RAM. NMT categories vary by **HotSpot version/build**; labels may differ.

### 8.5. Direct Memory Can Be Huge Even When Heap Is Small

Example Netty/gRPC/OSS streaming service:

~~~text
Heap used after GC:       600 MiB
Heap committed:           900 MiB
Direct BufferPool used:   450 MiB
Metaspace committed:      130 MiB
Thread stacks, Code, GC, allocator ... further usage
Container memory.current: 1.85 GiB of 2 GiB limit
~~~

**Simulated numbers.** Do not "treat" this by raising `Xmx` to 1.5 GiB: that pushes the container into OOM sooner. Investigation steps:

1. `BufferPoolMXBean`: check direct pool **`memoryUsed`/`totalCapacity`/`count`** trends.
2. Netty pooled allocator metrics and leak detection in **lab** if supported.
3. In-flight gRPC/HTTP requests, concurrency, and streaming payload caps.
4. `RefCounted` buffer lifecycles: is `release()` always called across ownership transfers?
5. JNI/native allocators and NMT diffs if direct pools do not explain everything.
6. RSS/cgroup `anon`/`file`/`slab` and file cache effects.

### 8.6. `MaxDirectMemorySize` Does Not Cap Every Off-Heap Allocation

Example:

~~~bash
java -Xmx1g -XX:MaxDirectMemorySize=256m -jar app.jar
~~~

In HotSpot, this limit governs NIO direct buffer allocations. Libraries calling `Unsafe.allocateMemory`, JNI `malloc`, or custom native allocators **are not automatically bounded by it**. For Netty, verify `io.netty.maxDirectMemory` and the allocator behavior of your **exact Netty version**, rather than assuming it always mirrors `MaxDirectMemorySize`.

### 8.7. Native Thread Exhaustion

Suppose a Java process throws:

~~~text
java.lang.OutOfMemoryError:
  unable to create native thread: possibly out of memory or process/resource limits reached
~~~

Possible causes:

- Insufficient native memory or virtual address space for platform thread stacks;
- `ulimit -u`, cgroup `pids.max`, or host process limits;
- Unbounded executors spawning threads, or blocking I/O never releasing workers;
- Thread stack size too large for the thread count;
- Resource pressure from co-located processes.

Checks:

~~~bash
ps -o pid,nlwp,rss,vsz,comm -p 1
cat /proc/1/status | grep -E 'Threads|VmRSS|VmStk'
cat /sys/fs/cgroup/pids.current
cat /sys/fs/cgroup/pids.max
jcmd 1 Thread.print
~~~

Not every environment mounts `pids.*` at that exact path. **Do not slash `-Xss` drastically**: `StackOverflowError` may appear, and platform vs. virtual threads behave differently. Prefer bounded executors, backpressure, and right-sized thread counts.

### 8.8. When NMT Does Not Explain Rising RSS

If NMT categories stay flat while RSS/cgroup memory climbs:

1. Verify **NMT is enabled** and baselines share the same workload.
2. Check `/proc/PID/smaps_rollup` (**`Rss`/`Private_Dirty`/`Anonymous`** per kernel version).
3. Check cgroup `memory.stat` (`anon`/`file`/`slab`) to see if I/O is growing the file cache.
4. Inspect direct buffer pools, mmap, JNI/native libraries, and profiling agents.
5. Check Linux allocator arenas/fragmentation and native `malloc` if authorized profilers exist.
6. Check other processes in the same container (shell/supervisor) and co-located Pods on the node.
7. Never take "`RSS - NMT committed`" as an exact byte count of a native leak, since accounting scopes differ.

**Valid conclusion:** "There is resident memory unexplained by current NMT/JMX counters; native allocations and cgroup breakdowns must be measured." **Invalid conclusion:** "100% of that gap is definitely a JNI leak."

## 9. JVM Memory Budgeting Across Alibaba Cloud ECS, ACK, and SAE

### 9.1. ECS: JVM as an OS Process

On an **ECS VM**, the JVM shares memory with OS page cache, agents, logging pipelines, ops tools, and other processes. Without a tight cgroup limit, JVM ergonomics size against host/environment memory; never let the heap claim all ECS RAM.

Example: an 8 GiB ECS running **one** Spring Boot service:

- Size heap to live-set, p99, and GC load—not 6–7 GiB by default;
- Leave room for OS, page cache, TLS, native threads, metaspace, direct buffers, and ARMS/monitoring agents;
- If one ECS runs **multiple JVMs**, sum worst-case capacity per process plus shared OS overhead;
- Check **systemd memory limits, ulimit, and cgroup membership**; 8 GiB host RAM does not guarantee the service lacks a stricter unit limit.

### 9.2. ACK: Memory Request, Limit, and `OOMKilled`

In Kubernetes/ACK:

- **`requests.memory`** guides scheduler placement and relates to resource reservation/billing depending on the platform;
- **`limits.memory`** sets the hard cap at the container/cgroup; exceeding it risks `OOMKilled`;
- **QoS class** derives from container requests/limits, affecting eviction order under node pressure;
- **Node OOM** and **container cgroup OOM** are distinct failure conditions;
- Rising **Pod restart count** alone does not prove OOM: it could be liveness failures, process exits, or node drains/rollouts.

**Lab-only** manifest example:

~~~yaml
apiVersion: apps/v1
kind: Deployment
metadata:
  name: java-memory-lab
spec:
  replicas: 2
  selector:
    matchLabels:
      app: java-memory-lab
  template:
    metadata:
      labels:
        app: java-memory-lab
    spec:
      containers:
        - name: app
          image: registry.example.invalid/java-memory-lab:21-v1
          resources:
            requests:
              cpu: "500m"
              memory: "1536Mi"
            limits:
              cpu: "2"
              memory: "2Gi"
          env:
            - name: JAVA_TOOL_OPTIONS
              value: >-
                -XX:+UseG1GC
                -Xms512m
                -Xmx1024m
                -XX:MaxDirectMemorySize=192m
                -Xlog:gc*:stdout:time,uptime,level,tags
          ports:
            - name: http
              containerPort: 8080
          readinessProbe:
            httpGet:
              path: /actuator/health/readiness
              port: http
            periodSeconds: 5
~~~

**Do not deploy this manifest to production** without tailoring images, probes, ServiceAccounts, and requests. `-Xmx1024m` caps the heap at 1 GiB; it **does not cap the entire process at 1 GiB**. Nor does `MaxDirectMemorySize` cap every native library.

### 9.3. Sample Budget for a 2 GiB Container Limit

| Budget Line Item | MiB | Verification Source |
| --- | ---: | --- |
| Heap peak budget (`-Xmx`) | 1,024 | `VM.flags`/`HeapMXBean`/GC logs |
| Direct NIO buffer budget | 192 | `BufferPoolMXBean`/Netty metrics |
| Metaspace/class budget | 160 | `VM.metaspace`, ARMS |
| Platform threads/stacks | 96 | Thread count, NMT, `-Xss` |
| Code cache + GC structures + agents | 176 | NMT, JMX, agent metrics |
| Cache/kernel accounting + minor auxiliary work | 128 | cgroup `memory.stat` |
| **Unallocated safety margin** | **272** | Headroom vs. cgroup memory peak |
| **Container hard limit** | **2,048** | `memory.max` / Pod spec |

This is a **hypothetical capacity planning exercise**, not a sum of measured counters and not a guarantee that each item stays within its row. Native footprints depend on workload and allocators. **Measured cgroup peak under real load** determines whether the budget holds.

**For buffer-heavy Netty/gRPC apps**, direct budgets may need to be much larger, requiring smaller heaps or larger Pods. **For object-heavy batch ETL**, heap may take most of the budget. Never apply a "heap is always 70% of Pod memory" rule universally.

### 9.4. `Xmx` vs. `MaxRAMPercentage`

On Java 21 HotSpot:

~~~bash
# Fixed max heap in lab:
java -Xms512m -Xmx1024m -jar app.jar

# Or size max heap relative to the container memory limit detected by the JVM:
java -XX:MaxRAMPercentage=50 -jar app.jar
~~~

**These are alternatives**—do not set fixed `-Xmx` and expect `MaxRAMPercentage` to dynamically scale the heap with Pod limits. `-Xmx` takes precedence over percentage-based sizing. Container-awareness (**`-XX:+UseContainerSupport`**) is enabled by default on modern Linux HotSpot, though you should verify the JDK runtime, cgroup version, and metrics detected.

Verify with:

~~~bash
java -XshowSettings:system -version
java -XX:+PrintFlagsFinal -version | grep -E 'MaxHeapSize|UseContainerSupport|MaxRAMPercentage'
jcmd 1 VM.flags
~~~

`XshowSettings:system` prints container details on supporting runtimes; non-matching JDKs/vendors may show different fields. **Never infer container `memory.limit` by looking at the ECS node's RAM size.**

### 9.5. Should You Set `Xms` Equal to `Xmx`?

Setting **`-Xms=-Xmx`** commits/targets full heap sizing upfront, reducing resizing and warm-up variance, but:

- It can hold a higher committed footprint than needed during idle load;
- It raises memory demand when many replicas start concurrently or during rolling updates;
- It does not automatically force RSS = `Xmx` immediately unless pages are touched / `AlwaysPreTouch` is enabled;
- In tightly capped Pods, it leaves less native headroom early on.

**`-XX:+AlwaysPreTouch`** touches heap pages at startup, increasing startup time and initial RSS; enable only after measuring. For autoscaling or spiky workloads, allowing the heap to grow and shrink can save RAM; there is no universal answer.

### 9.6. CPU Limits Alter GC Behavior

Suppose a Pod has a **500m CPU limit**, and G1 runs concurrent marking/GC workers while the app handles high RPS. CPU throttling slows both GC and request handling:

- GC pauses lengthen under CPU contention;
- ZGC concurrent phases may fail to keep pace with allocation rates;
- Request threads and Netty event loops lose throughput;
- p99 rises even with plenty of free heap.

Inspect **cgroup CPU throttling**, CPU requests/limits, GC worker activity, and load. **Raising `-Xmx` does not fix CPU throttling.**

### 9.7. Rolling Updates, HPA, and Memory

If a Deployment has `replicas=10` and `maxSurge=25%`, roughly **13 Pods** may exist concurrently during a rollout (rounded per Kubernetes rules). Total memory requests rise with Pod count; ensure nodes have headroom. Each Pod enforces its own memory limit; adding replicas **does not raise a single Pod's memory limit**.

With HPA:

- Scaling on **memory utilization** can mislead when committed heap/RSS stays high after traffic drops;
- Scaling replicas when memory rises from a cache/classloader leak merely multiplies the leak and cost;
- Prefer scaling on request rate, CPU, or relevant custom metrics;
- Watch readiness/warm-up and load spikes when many Pods boot together.

### 9.8. SAE and Managed Environments

On **Serverless App Engine (SAE)** or other managed runtimes, the UI/spec restricts vCPU/RAM and manages startup parameters, logging, and diagnostics differently from self-managed ACK.

1. Confirm the exact **JDK/vendor/version** running in SAE.
2. Check actual memory specs and **how container memory limits/cgroups apply**.
3. Use platform-supported JVM config mechanisms (`JAVA_TOOL_OPTIONS`/startup commands per docs).
4. Use ARMS/application metrics and managed logs for diagnosis; do not assume SSH/`jcmd` is always available.
5. When heap dumps/JFR are needed, verify SAE's **diagnostic capabilities, retention, and security policies** rather than assuming writable local disks.
6. Measure cost per instance, CPU/memory profiles, and cold starts.

**A managed platform does not eliminate OOMs.** RAM quotas still constrain the combined footprint of your workload and JDK.

## 10. Alibaba Cloud Observability: Connecting JVM Metrics to Containers and User SLOs

### 10.1. What Does ARMS JVM Monitoring Measure?

Per **Alibaba Cloud ARMS JVM Monitoring** (updated 2026), JVM monitoring can provide:

- **GC instantaneous/cumulative counts and durations** (young/full/cycle depending on collector);
- **Heap memory** and young/old/eden/survivor pools where supported by the collector;
- **Metaspace size**, **non-heap used/committed**, and related pools;
- **Direct buffer usage/size**;
- **JVM thread counts/states**, loaded classes, and extended metrics depending on agent version.

Much of this comes via **JMX `MemoryMXBean`/`MemoryPoolMXBean`/`BufferPoolMXBean`**, so it **does not cover** VM thread stacks, all JNI allocations, or cgroup page-cache/kernel charges. **ARMS heap + non-heap is not process RSS.**

### 10.2. Sample Metric Names in 2026 ARMS Documentation

| Documented Metric Name | Suggested Use |
| --- | --- |
| `arms_jvm_mem_used_bytes` | Heap/non-heap/pool used by labels |
| `arms_jvm_mem_committed_bytes` | Committed memory by pool/area |
| `arms_jvm_mem_max_bytes` | Max reported by JVM; handle `-1`/undefined properly |
| `arms_jvm_mem_usage_ratio` | Ratio where max is meaningful |
| `arms_jvm_gc_total` | GC counts by type/cause |
| `arms_jvm_threads_count` | Thread states/counts |
| `arms_jvm_buffer_pool_used_bytes` | Direct/mapped buffer pool used |
| `arms_jvm_buffer_pool_total_bytes` | Direct/mapped total capacity |
| `arms_class_load_loaded` | Total class loading |

Labels and availability vary by **ARMS agent version**; verify in your instance's docs/metric explorer before wiring alerts. Never sum metrics with overlapping area/ID labels.

### 10.3. Correlating ARMS and Prometheus/ACK

~~~mermaid
flowchart LR
    JVM["ARMS Java agent / JMX"] --> J["Heap, Metaspace, GC, Direct, Threads"]
    PROM["ACK Prometheus/cAdvisor/cgroup"] --> C["Container working set/RSS, CPU throttling, OOM"]
    APP["ARMS trace / SLS request logs"] --> S["API p95/p99, errors, throughput"]
    J --> DASH["Unified incident timeline"]
    C --> DASH
    S --> DASH
~~~

Align counters by **timestamp, Pod UID/container ID, version, Region/AZ, resource requests/limits, and RPS**. If ARMS shows 700 MiB JVM heap while Prometheus reports 1.8 GiB working set in a 2 GiB Pod, do not assume "ARMS is broken"; differing measurement scopes are expected.

### 10.4. Memory Working Set Is Not VmRSS

In Prometheus/cAdvisor, `container_memory_working_set_bytes` typically reflects memory usage excluding reclaimable inactive file cache per implementation—**not simply `VmRSS`**. It may include active file cache and other kernel charges. Alibaba Cloud also notes that ARMS JVM metrics and Prometheus container metrics measure different quantities.

To assess proximity to OOM:

- Inspect **`memory.current` / `memory.max`** for the exact cgroup;
- Inspect `memory.stat` (`anon`/`file`/`slab`) and page-cache pressure;
- Inspect `container_memory_rss` and `working_set` if available;
- Check other processes sharing the same cgroup;
- Check `memory.events` (`oom_kill`) and Pod `lastState`.

### 10.5. Diagnostic Dashboard Matrix

| Pattern | ARMS Heap/GC | Metaspace / Direct | Container | Hypothesis |
| --- | --- | --- | --- | --- |
| Heap retention | Post-GC old used climbs | Relatively flat | RSS climbs | Object retention / cache |
| Native/direct leak | Heap flat | Direct or NMT Other climbs | RSS climbs | Direct / JNI / native |
| Metaspace leak | Heap flat / slight rise | Metaspace, classes/loaders climb | RSS climbs | Classloader / proxy |
| Thread leak | Heap nearly flat | Threads climb | RSS/pids climb | Executor / platform threads |
| File cache | Heap/native flat | No clear rise | `memory.stat file` climbs | I/O / mmap / cache |
| GC thrash | High GC, high old occupancy | Varies | CPU climbs, latency climbs | Heap pressure / allocation |
| CPU throttle | GC duration rises | May stay flat | CPU throttled climbs | Tight CPU quota |
| `OOMKilled` | May miss last point | Snapshot may be missing | `memory.events` + `lastState` | Container/node memory cap |

### 10.6. Alerts Should Track Both Causes and Impact

An **illustrative** alert set that requires tuning:

| Signal | Sample Trigger | Action |
| --- | --- | --- |
| ACK `OOMKilled` | Any new event on critical production Pods | Incident response, distinguish node vs. cgroup |
| Memory working set | >85% of limit sustained for 5 min | Check RSS/cgroup/heap/native trends |
| Post-GC heap | Baseline climbs steadily across windows | Leak investigation; do not blindly restart |
| GC pause p99 | Exceeds service latency budget | Inspect GC logs/JFR |
| Full GC / GC overhead | Abnormal spike | Check old-gen/humongous/allocations |
| Metaspace/classes | Fails to plateau post-warm-up | Classloader analysis |
| Direct buffer pool | Sustained growth near budget | Inspect Netty/`ByteBuffer`/JNI |
| Threads/pids | Approaches `pids.max` or system quotas | Executor/thread leak check |
| Application p99/errors | SLO breach alongside GC/memory anomaly | Prioritize user impact |

**The 85% threshold is only a lab hint.** Workloads with spiky working sets or large file caches should alert on limit headroom, growth slope, `memory.events`, and reclaimable ratios rather than a single static percentage.

### 10.7. Avoid Overloading Diagnostics

ARMS agents, JFR, NMT, verbose GC logging, and heap dumps **all incur CPU, RAM, disk, or network overhead**. Enabling everything simultaneously on a Pod with 100 MiB headroom left can itself trigger OOM. Choose the **least invasive first**, capture a baseline, cap duration, and use canaries where needed.

## 11. Runbook: Classifying Java OOME, ACK `OOMKilled`, and GC Latency

### 11.1. Investigation Decision Tree

~~~mermaid
flowchart TD
    A["Java latency spike / restarts / memory alert"] --> B{"ACK reports OOMKilled?"}
    B -- "Yes" --> C["Inspect cgroup memory + Pod lastState/events"]
    B -- "No" --> D{"Java OutOfMemoryError in logs?"}
    D -- "Yes" --> E{"OOME type?"}
    D -- "No" --> F{"GC pause/p99 anomaly?"}
    E -- "Java heap space" --> HEAP["Heap post-GC + JFR/heap dump"]
    E -- "Metaspace" --> META["ClassLoader + VM.metaspace"]
    E -- "Direct buffer" --> DIRECT["Buffer pools + Netty + NMT"]
    E -- "Native thread" --> THREAD["Threads + pids/ulimit"]
    C --> G{"Heap pressure explains charge?"}
    G -- "Yes" --> HEAP
    G -- "No" --> NATIVE["RSS/smaps + cgroup stat + NMT"]
    F -- "Yes" --> GC["GC logs + CPU throttling + allocation"]
    F -- "No" --> OTHER["Network/dependencies/locks/CPU or rollout"]
    HEAP --> VERIFY["Fix + controlled load test + SLO check"]
    META --> VERIFY
    DIRECT --> VERIFY
    THREAD --> VERIFY
    NATIVE --> VERIFY
    GC --> VERIFY
    OTHER --> VERIFY
~~~

### 11.2. Step 1 — Confirm Which Pod Restarted and Why

Example on a lab ACK cluster:

~~~bash
# Replace namespace / Pod with resources you are authorized to operate.
kubectl get pods -n shop-lab -o wide
kubectl describe pod java-memory-lab-abc123 -n shop-lab
kubectl logs java-memory-lab-abc123 -n shop-lab -c app --previous
kubectl top pod -n shop-lab --containers
~~~

Run only with approved kubeconfig/namespace access; **Pod names are placeholders**. `kubectl top` relies on metrics-server/monitoring; `--previous` returns logs only if a terminated container exists. Logs and events have short retention, so capture metadata before rollouts/restarts erase traces.

Inspect in `kubectl describe`:

~~~text
Last State: Terminated
Reason:     OOMKilled
Exit Code:  137
Restart Count: 4
~~~

**Exit 137** is typical for SIGKILL; **alone it does not prove `OOMKilled`** without reason/events/cgroup/kernel logs. Manually killing a process also produces exit 137.

### 11.3. Step 2 — Measure Exact Container Memory

If the Pod is still running under cgroup v2:

~~~bash
kubectl exec -n shop-lab java-memory-lab-abc123 -c app -- \
  cat /sys/fs/cgroup/memory.current
kubectl exec -n shop-lab java-memory-lab-abc123 -c app -- \
  cat /sys/fs/cgroup/memory.max
kubectl exec -n shop-lab java-memory-lab-abc123 -c app -- \
  cat /sys/fs/cgroup/memory.events
~~~

`cat` may not exist in minimal/distroless images; do not use that as a reason to escalate to root. Read container metrics via **ACK / Managed Service for Prometheus** when `exec` is unavailable. Adapt paths for cgroup v1 or other kernels.

### 11.4. Step 3 — Record Exact JVM Flags of the Failing Pod

~~~bash
jcmd 1 VM.command_line
jcmd 1 VM.flags
jcmd 1 GC.heap_info
jcmd 1 VM.metaspace basic
~~~

**Do not assume the JVM is PID 1.** If `jcmd` is absent from the image, follow approved JDK debug tooling procedures or rely on pre-enabled ARMS/JFR/GC logs. Do not casually install tools into live production containers.

### 11.5. Step 4 — Classify the Failure

| Symptom | What to Investigate | What Not to Do Prematurely |
| --- | --- | --- |
| `OutOfMemoryError: Java heap space` | Post-GC old live set, retained objects, caches/queues | Raise Pod limit endlessly |
| `OutOfMemoryError: GC overhead limit exceeded` | GC running almost non-stop reclaiming little; live data near heap limit | Disable `UseGCOverheadLimit` to mask the error |
| `OutOfMemoryError: Metaspace` | ClassLoader counts, generated classes, `MaxMetaspaceSize` | Raise metaspace indefinitely |
| `OutOfMemoryError: Direct buffer memory` | Buffer pools, Netty refcounts, `MaxDirectMemorySize` | Raise `Xmx` higher |
| `OutOfMemoryError: unable to create native thread` | Platform threads, `pids.max`, `ulimit`, `-Xss` | Leave thread pools unbounded |
| **ACK `OOMKilled`** without Java stacktrace | Cgroup limit/`anon`/`file`, RSS, native memory, kernel OOM | Expect `HeapDumpOnOutOfMemoryError` to always produce a file |
| High GC pause p99, heap not full | CPU throttling, mixed/full GC, safepoints, allocations | Switch to ZGC immediately |
| ARMS heap flat while RSS rises | Direct/JNI/metaspace/threads/file cache | Conclude the app has no leak |
| Page cache climbs during OSS uploads | File I/O / mmap / disk cache accounting | Blame page cache on a Java heap leak |

### 11.6. Step 5 — Build a Shared Timeline

A solid incident record includes:

~~~text
UTC:                 2026-11-29 09:00:00Z
Region / AZ:         approved-lab / zone-a
Service + version:   checkout-service / image-digest
JDK build:           21.x / vendor info
GC:                  G1 / JVM flags
Pod:                 namespace + Pod UID + container ID
Pod memory limit:    2048 MiB
Heap max:            1024 MiB
Heap used after GC:  690 MiB
Container current:   1930 MiB
RSS:                 1580 MiB
Native tracking:     summary enabled, baseline from warm-up
ARMS p99:            850 ms → 2900 ms
Restart reason:      OOMKilled
~~~

**Simulated figures.** Add deploy times, HPA scaling, traffic shifts, RDS/Tair latency, JVM GC events, direct buffers, classes, threads, and GC CPU. Synchronize UTC timestamps; avoid blaming GC when RDS p99 spiked at the exact same moment.

### 11.7. Step 6 — Escalate from Least Invasive to High Impact

1. ARMS/CloudMonitor/Prometheus/SLS trends, logs, and events.
2. JVM flags, JMX heap/thread pools, `jcmd VM.native_memory summary` if NMT is enabled.
3. A short JFR recording on a **canary** or approved target.
4. `jcmd VM.metaspace show-loaders` or detailed NMT diff when indicated.
5. `GC.class_histogram` / heap dump when needed after assessing pause, disk, and PII risks.
6. Native allocator / JNI profiling or `smaps_rollup` when JVM tools fall short.
7. Only then adjust `Xmx`/GC/native caps via canary + rollback.

**Never run three high-impact tools concurrently on a Pod hugging its memory limit.** Diagnostic collection itself can skew results or trigger OOM.

### 11.8. Step 7 — Mitigation and Root-Cause Fix

Mitigations may include:

- Reducing concurrency, in-flight payload size, batch/page size, or object allocation rates;
- Trimming cache capacities or setting TTLs (watch cache-miss impact on Tair/RDS);
- Throttling ingress via MSE Gateway/ALB/app when the data plane is overloaded;
- **Temporarily** raising Pod memory if node capacity/cost allow and evidence supports it;
- Cordoning/taking a suspect Pod out of traffic to capture diagnostics safely;
- Rolling back a release that introduced a memory regression;
- Fixing buffer releases, classloader lifecycles, or unbounded executors;
- Cleaning up orphan resources post-incident per policy.

**Do not blindly delete Pods or roll out restarts before capturing evidence for recurring errors**, yet do not leave a failing Pod harming users either. Balance availability with incident coordination.

### 11.9. Incident Closure Criteria

Never declare "fixed" just because a Pod restarted and memory temporarily dropped. Verify:

1. API p95/p99 and error rates return to SLO under equivalent load.
2. Post-GC heap, metaspace, direct, native, and cgroup growth plateaus again.
3. `OOMKilled`/restarts stay absent across meaningful traffic cycles and rollouts.
4. GC pause distributions and CPU throttling remain stable.
5. NMT/JFR/heap dump evidence confirms the root fix—or documents temporary mitigation with an owner.
6. Memory requests/limits and HPA capacity remain sound for peak load.
7. No dumps or JFR files containing secrets remain in unprotected paths.
8. Postmortem, regression tests, alerts, and clear rollback/roll-forward plans exist.

## 12. Security, Reliability, and Cost of Memory Tuning

### 12.1. Memory Diagnostics Are Sensitive Data

Heap dumps, JFR recordings, and thread dumps can expose:

- HTTP headers, access tokens, cookies/session IDs;
- Customer records, SQL query parameters, cached responses;
- Runtime system properties, file paths, and environment variables;
- Class names, code paths, and internal service endpoints;
- Native stacks revealing library versions or sensitive configs.

**Operational requirements:** role-based access (RAM/Kubernetes RBAC), secure collection, encryption at rest and in transit, retention TTLs, incident audits, and redaction before sharing. When shipping dumps to OSS, use **private buckets, KMS/SSE, and least-privilege roles**. Never upload dumps containing production PII to public services or paste raw snippets into wide issue trackers.

### 12.2. JMX/Actuator and Remote Diagnostics

With Spring Boot Actuator:

~~~yaml
management:
  endpoints:
    web:
      exposure:
        include: health,info,metrics,prometheus
  endpoint:
    health:
      probes:
        enabled: true
~~~

This is an **`application.yaml` fragment**; the `prometheus` endpoint requires the Micrometer Prometheus registry dependency and **must be restricted via network/RBAC/auth** per environment. Never expose `/actuator/heapdump`, `/actuator/env`, or remote JMX debug ports publicly. Even `/actuator/prometheus` can reveal hostnames, versions, and labels.

**Liveness must not fail solely because heap is high or a downstream is slow**: restarting all Pods simultaneously causes retry storms and cold starts, compounding outages. Readiness can step out if the process genuinely cannot meet business SLOs, with hysteresis to prevent flapping.

### 12.3. ECS/ACK/SAE Costs Go Beyond `Xmx`

| Decision | Benefit | Cost / Trade-Off |
| --- | --- | --- |
| Raise memory limit/requests | Lower OOM risk, more heap/native headroom | Higher node scheduling/compute cost; lower bin-packing density |
| Raise `Xmx` within same Pod | Less heap pressure for large live sets | Tighter direct/native headroom, higher `OOMKilled` risk |
| Add replicas | Lowers per-instance load if balanced well | Total CPU/RAM, RDS connections, network, ARMS/SLS |
| Switch to ZGC for pauses | Can improve tail latency | CPU/GC footprint/throughput trade-offs |
| Detailed GC logs | Granular events, easier Full GC diagnosis | SLS ingestion, disk, parsing/retention cost |
| NMT `detail` | Native categories and callsites | ~5–10% reference overhead, runtime/disk diagnostics |
| JFR `profile` | Allocation/stack/GC/CPU visibility | CPU, disk, privacy exposure |
| Heap dumps | Retained objects and GC roots | High pause impact, PII risk, multi-GB storage |
| More in-JVM caching | Cuts RDS/Tair/network calls | Heap pressure, GC/p99, larger Pods |
| Move cache to Tair | Shared cache, smaller heap | Network latency and managed service billing |

### 12.4. Measuring Cost per Unit of Useful Work

Instead of picking only the "cheapest hourly instance," evaluate:

\[
\mathrm{Cost\ per\ 1000\ successful\ requests}
=
\frac{\mathrm{total\ cost\ in\ window}}
{\mathrm{successful\ requests\ in\ window}}
\times 1000.
\]

For batch workloads, track **cost per job or per GiB processed**. Total cost includes compute/ACK nodes/SAE, ARMS/SLS, disk/OSS dump storage, network egress, and downtime/incident overhead.

A ZGC setup that cuts p99 by 30% while raising CPU cost 70% may pay off for strict payment latency SLOs, yet make no sense for background ETL. Tie decisions to **business SLOs + cost budgets**, not GC logs alone.

### 12.5. Change Management Workflow for JVM Flags

Before production:

1. Record **JDK vendor/build/version**, current garbage collector, Pod size, and CPU limit.
2. Capture active JVM flags from the running process, not just Git manifests.
3. Establish a baseline under matching traffic over 30–60 minutes or full peak/job cycles.
4. Change **one hypothesis group** at a time: heap sizing **or** GC choice **or** native caps—avoid changing all flags at once.
5. Canary 1–2 replicas or a small representative slice of traffic.
6. Monitor peak memory, GC p99, application p99, `OOMKilled`/restarts, CPU throttling, and cost.
7. Roll back by container image digest/manifest/config if SLOs regress.
8. Verify cleanup/retention of memory dumps, JFR, and GC logs post-canary.

**Never upgrade major JDK versions, switch GCs, and shrink memory limits in the same change** and then try to attribute a regression.

## 13. Case Studies: Same "Rising Memory," Five Different Causes

### 13.1. Case A — Heap Retention from an Unbounded Cache

Assume **`inventory-service`** on ACK, Java 21 G1, Pod limit 2 GiB, `Xmx` 1 GiB. After shipping stock snapshot caching:

| Time After Deploy | Post-GC Old/Heap Used | Direct Pool | Container Working Set | GC Pause p99 |
| --- | ---: | ---: | ---: | ---: |
| 10 minutes | 360 MiB | 64 MiB | 880 MiB | 25 ms |
| 30 minutes | 530 MiB | 64 MiB | 1,050 MiB | 47 ms |
| 60 minutes | 770 MiB | 65 MiB | 1,380 MiB | 130 ms |
| 90 minutes | 940 MiB | 65 MiB | 1,620 MiB | 500 ms |

**Simulated numbers**, not a production benchmark. The cache holds references to every old `SKUId` without TTL or size bounds.

**Diagnosis:**

1. ARMS shows post-GC old/heap baseline climbing, not merely pre-GC spikes.
2. G1 logs show more frequent mixed/Full GCs reclaiming less each cycle.
3. JFR allocations point to cache entry creation and byte arrays;
4. Heap dump/MAT locates a `ConcurrentHashMap` holding most retained heap, rooted by a static singleton;
5. Compare RPS and cache cardinality before vs. after;
6. Bound the cache by **entry count/weight + TTL** instead of keeping every SKU forever;
7. Load test for 2–3 hours to verify old-gen plateaus and p99 recovers.

**Wrong fix:** switching to ZGC to "eliminate the memory leak." No GC can reclaim reachable objects.

### 13.2. Case B — Flat Heap Yet ACK Reports `OOMKilled`

Assume **`media-service`** ingests files via Netty/gRPC, writes to OSS, and streams chunks. Pod 2 GiB, `Xmx` 1 GiB.

| Metric | Pre-Incident | Near OOM |
| --- | ---: | ---: |
| Post-GC heap used | 590 MiB | 630 MiB |
| Heap committed | 830 MiB | 840 MiB |
| ARMS direct pool used | 160 MiB | 600 MiB |
| NMT Class/Code/Thread committed | 260 MiB | 270 MiB |
| cgroup `memory.current` | 1,350 MiB | 2,040 MiB |
| `memory.events oom_kill` | 0 | 1 |
| Java OOME stacktrace | None | None |
| Pod `lastState` | Running | `OOMKilled` |

**Do not conclude `2,040 MiB - (840+600+270) = 330 MiB` is an exact JNI leak**, because NMT, ARMS, and cgroup metrics have non-identical scopes plus page cache and shared pages.

Strong hypothesis is native/direct buffer pressure:

1. Request concurrency and in-flight streaming rose;
2. Direct pool usage climbed over the same window;
3. Check Netty allocator/leak detection per version in lab;
4. Audit `ByteBuf.release()` and resource lifecycles on errors/cancellations;
5. Check payload caps, backpressure, and HTTP/OSS client pools;
6. Inspect `memory.stat anon/file` to rule out caches/mmap;
7. Replace unbounded buffering with bounded streaming and proper releases;
8. Re-measure peak memory and throughput before shrinking Pod limits.

**Wrong fix:** raising `Xmx` from 1 GiB to 1.5 GiB inside the same 2 GiB Pod limit. That leaves **even less native headroom**.

### 13.3. Case C — Metaspace/ClassLoader Leak After Reloads

Assume **`rule-evaluator-service`** compiles expressions into Java classes per internal rule update:

~~~text
After boot:
  Metaspace used       140 MiB
  Loaded classes       20,000
  ClassLoaders            120

After 200 reloads:
  Metaspace used       480 MiB
  Loaded classes       85,000
  ClassLoaders          2,100

After 500 reloads:
  Metaspace used       760 MiB
  Loaded classes      160,000
  ClassLoaders          5,500
~~~

Simulated figures. The process can throw **`OutOfMemoryError: Metaspace`** if it hits a cap or native pressure while object heap remains unexhausted.

**Investigation:**

- ARMS Metaspace/loaded classes rise steadily after every reload;
- `jcmd VM.metaspace show-loaders` reveals many surviving loaders;
- Heap dump locates `ThreadLocal`s or static maps retaining classloaders;
- Audit listener registration/deregistration and executor thread shutdowns;
- Fix lifecycle: reuse compiled classes, cache boundedly, or unload loaders/threads on rule change.

**Wrong fix:** merely raising `-XX:MaxMetaspaceSize` to keep the app alive longer without breaking references holding classloaders.

### 13.4. Case D — CPU Throttling Inflating GC Pauses Without a Heap Leak

Assume **`order-service`** Pod has 500m CPU, 2 GiB RAM; after RPS triples:

- Post-GC heap oscillates stably between 500–650 MiB;
- GC pause p99 jumps from 20 ms to 130 ms;
- CPU throttling ratio spikes sharply;
- Request latency p99 triples;
- Zero OOME/`OOMKilled`; native memory flat.

**Verification:**

1. Compare Pod CPU throttled periods/time against GC pauses;
2. Inspect runnable/blocked request threads and JFR CPU allocations;
3. Benchmark the same workload with a 2-core CPU limit and **identical heap**;
4. If GC p99 and API p99 drop with extra CPU headroom, CPU contention was the driver;
5. Adjust sizing/HPA/request policies, and trim allocations if hot paths create excessive garbage.

**Wrong fix:** adding `-XX:MaxGCPauseMillis=5` to "force 5 ms GCs." G1's goal is soft, and the collector still needs CPU cycles.

### 13.5. Case E — Memory Rising from Page Cache, Not Java Object Leaks

Assume a batch service reads large NAS-mounted files or uses mmap indexes:

- ARMS heap/direct pools stay nearly flat;
- NMT summary barely moves;
- cgroup `memory.stat file` rises with I/O bytes;
- cgroup `memory.current` climbs while `memory.stat anon` stays flat;
- RSS may include file-backed resident pages (mmap) depending on access pattern.

Actions:

1. Check reclaimable inactive file pages, memory pressure, and OOM events.
2. Audit mmap lifecycles and open file handles;
3. Re-measure after I/O finishes and cache is reclaimed;
4. Bound file-reading concurrency/buffer sizes if cache pressure becomes dangerous;
5. Never declare a "JVM leak" solely because working set climbed.

### 13.6. Quick Tool Selection by Symptom

| Scenario | First Tool | Follow-Up if Insufficient |
| --- | --- | --- |
| Post-GC heap grows | ARMS heap/GC + allocation JFR | Heap dump + MAT dominators |
| Full GC and p99 climb | Unified GC logs + CPU | JFR allocations, heap dump |
| Metaspace/classes climb | ARMS Metaspace + `VM.metaspace` | Heap dump GC roots / `ClassLoader` |
| Direct pool climbs | `BufferPoolMXBean` + Netty metrics | NMT, native allocators |
| Thread count climbs | `ThreadMXBean` + `Thread.print` | `pids.max`, heap retaining threads |
| RSS rises while JVM counters stay flat | cgroup stat + `smaps_rollup` | NMT diff / native profiler |
| `OOMKilled` without Java OOME | Pod events + `memory.current`/`events` | Node kernel logs, ARMS/traces |
| CPU throttling + GC pauses | Prometheus CPU throttling + GC logs | Re-benchmark CPU requests/limits |

### 13.7. Lessons from the Cases

**A single surface symptom does not determine root cause.** High Pod memory can stem from live heap, native buffers, class metadata, thread stacks, file caches, or a combination. Raising `Xmx` helps Case A briefly yet worsens Case B; shrinking `Xmx` frees native headroom in Case B yet triggers heap OOME in Case A. Decisions require **two independent sources: JVM metrics and OS/cgroup metrics**, paired with business SLOs.

## 14. Comprehensive Lab: Controlled JVM Memory Measurement and Tuning

### 14.1. Environment and Scope

Learners are given a hypothetical Java/Spring Boot app deployed on **Alibaba Cloud ACK or ECS**, with an API reading RDS/Tair and writing OSS. The lab has two tiers:

**Tier A – Offline/local JVM lab:** run a small Java program with **bounded** allocations, collect GC logs/JFR/NMT without needing a cloud account or AccessKeys.

**Tier B – Optional Alibaba Cloud:** view ARMS, ACK/Prometheus, and cgroup metrics in an **authorized lab namespace**. Never create/stop/delete ECS instances or alter production Pods just to demonstrate OOM.

| Requirement | Illustrative Setup |
| --- | --- |
| OS | Linux dev VM/container or lab ECS |
| Java | OpenJDK/HotSpot 21 JDK (includes `javac`/`jcmd`/JFR) |
| GC baseline | G1 |
| Offline `Xmx` | 128 MiB (solely for the small bounded program below) |
| Direct memory test | Up to ~8 MiB |
| NMT | `summary` in a dedicated measurement run |
| Recording window | 30–60 seconds |
| ACK lab | 2 GiB limit Pod, only if authorized |
| Cloud costs | **Not required to incur spend** to complete offline |
| Secrets/PII | **Never use real data** |

**Never run unbounded stress tests or force JVM OOMs on shared machines.** OOME/`OOMKilled` questions can be analyzed from simulated fixtures; this lab **does not require intentionally killing Pods**.

### 14.2. Task A — Record Baseline and Targets

Record:

~~~text
Application name:
JDK vendor / version:
GC selected:
Pod/ECS memory and CPU limit:
Xms / Xmx / MaxRAMPercentage:
MaxDirectMemorySize:
NativeMemoryTracking:
ARMS agent version:
Expected RPS and traffic mix:
SLO p95/p99:
Allowed diagnostic overhead:
Owner and cleanup date:
~~~

Assume **API p99 must stay under 500 ms** at 100 requests/s in the lab; this is not an Alibaba Cloud SLA. The goal is lowering pauses and memory while preserving business correctness.

### 14.3. Task B — Create a Bounded Java Program

Example **`MemoryFootprintLab.java`** in your personal practice project (not a file to be created by Worker STEP 4):

~~~java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryMXBean;
import java.lang.management.MemoryUsage;
import java.nio.ByteBuffer;
import java.util.ArrayList;
import java.util.List;

public final class MemoryFootprintLab {
    public static void main(String[] args) throws Exception {
        List<byte[]> heapBlocks = new ArrayList<>();
        List<ByteBuffer> directBlocks = new ArrayList<>();

        // 32 * 256 KiB = 8 MiB heap payload (bounded).
        for (int i = 0; i < 32; i++) {
            heapBlocks.add(new byte[256 * 1024]);
        }

        // 8 * 1 MiB = 8 MiB direct NIO buffer capacity (bounded).
        for (int i = 0; i < 8; i++) {
            ByteBuffer direct = ByteBuffer.allocateDirect(1024 * 1024);
            direct.put(0, (byte) i);
            directBlocks.add(direct);
        }

        MemoryMXBean bean = ManagementFactory.getMemoryMXBean();
        print("after allocation", bean.getHeapMemoryUsage());

        // Brief pause so learners can run jcmd/JFR in the lab.
        Thread.sleep(30_000);

        heapBlocks.clear();
        directBlocks.clear();
        print("after releasing references", bean.getHeapMemoryUsage());
        Thread.sleep(15_000);
    }

    private static void print(String stage, MemoryUsage heap) {
        System.out.printf("%s: used=%d committed=%d max=%d%n",
            stage, heap.getUsed(), heap.getCommitted(), heap.getMax());
    }
}
~~~

**Do not call `System.gc()` as a mandatory test step.** After `clear()`, memory is merely *eligible* for reclamation; heap used and RSS need not drop immediately. Direct buffers also depend on JDK cleaner/GC lifecycles; do not assume a leak merely because memory stays elevated immediately after clearing references.

### 14.4. Task C — Compile/Run and Capture GC Logs

~~~bash
javac MemoryFootprintLab.java
java \
  -Xms32m -Xmx128m \
  -XX:+UseG1GC \
  -XX:NativeMemoryTracking=summary \
  -Xlog:gc*,safepoint:stdout:time,uptime,level,tags \
  MemoryFootprintLab
~~~

With a 128 MiB heap, the program retains ~8 MiB of byte arrays (plus small objects) and 8 MiB direct. **There is no guarantee total memory equals exactly 16 MiB**, since JVM bootstrap, class metadata, and GC overhead add their own footprint.

Requirements:

- Record Java version, chosen GC, max heap, and NMT enabled.
- Inspect GC logs for young pauses and pause durations.
- Compare `after allocation` vs. `after releasing references`.
- Distinguish Java heap used from direct buffer capacity.

### 14.5. Task D — Measure with `jcmd` While Running

In another terminal, get the PID via `jcmd -l` (never attach to someone else's PID):

~~~bash
jcmd -l
jcmd 12345 VM.flags
jcmd 12345 GC.heap_info
jcmd 12345 VM.native_memory summary scale=MB
jcmd 12345 VM.metaspace basic
jcmd 12345 Compiler.codecache
~~~

**`12345` is a placeholder PID that must be replaced.** Note the program runs ~45 seconds; increase sleep slightly in the lab if needed without making it infinite. Because NMT was enabled at startup, `VM.native_memory` works.

Record reserved/committed for Heap, Class, Thread, and Code. Do not sum all reserved numbers to guess RSS.

### 14.6. Task E — Native Memory Tracking Baseline and Diff

In a fresh run or while the program remains alive long enough:

~~~bash
jcmd 12345 VM.native_memory baseline
# Record after further allocations or warm-up:
jcmd 12345 VM.native_memory summary.diff scale=MB
~~~

Interpret **deltas from baseline**, never comparing two environments with different JVM flags. Take baselines post-warm-up on longer-lived servers; very short runs cannot establish meaningful native trends.

### 14.7. Task F — `BufferPoolMXBean` in Java

Add buffer-pool printing to the lab program:

~~~java
import java.lang.management.BufferPoolMXBean;
import java.lang.management.ManagementFactory;

for (BufferPoolMXBean pool :
    ManagementFactory.getPlatformMXBeans(BufferPoolMXBean.class)) {
    System.out.printf(
        "pool=%s count=%d used=%d capacity=%d%n",
        pool.getName(), pool.getCount(),
        pool.getMemoryUsed(), pool.getTotalCapacity());
}
~~~

This is a **method-body fragment** (place imports at the top of the Java file). Compare direct buffer capacity before/after allocation, and note `pool.getMemoryUsed()` may differ from `totalCapacity` due to allocator accounting.

**`BufferPoolMXBean` reflects only JVM/JDK-exposed buffer pools**, not all native libraries or JNI.

### 14.8. Task G — JFR Allocation and GC Recording

During a run long enough to capture:

~~~bash
jcmd 12345 JFR.start name=memory-lab settings=profile \
  duration=30s filename=/tmp/memory-lab.jfr
jcmd 12345 JFR.check
~~~

Open the JFR file in **JMC**. Inspect allocation samples, GC pauses, thread activity, and code loading without opening remote JVM diagnostic ports. `-Xlog:gc*` and JFR offer two perspectives that should be aligned by timestamp.

### 14.9. Task H — Heap Histogram/Dump (Optional and Conditional)

Run only on the verified bounded program:

~~~bash
jcmd 12345 GC.class_histogram
jcmd 12345 GC.heap_dump /tmp/memory-lab.hprof
~~~

These commands have **high impact**; even for small labs, ensure disk space and zero real sensitive data. In real projects, heap dump files can exceed heap used; never treat dump file size as an exact measure of live heap.

Task: locate `[B`, `java.nio.DirectByteBuffer`, or wrapper classes in the histogram, and explain why the direct payload does not count directly toward Java heap bytes.

### 14.10. Task I — Analyze a Simulated Metaspace Chart

Given the time series:

| Time | Metaspace Used | Loaded Classes | ClassLoader Count |
| --- | ---: | ---: | ---: |
| 09:00 | 130 MiB | 18,000 | 90 |
| 10:00 | 180 MiB | 25,000 | 220 |
| 11:00 | 260 MiB | 40,000 | 600 |
| 12:00 | 390 MiB | 65,000 | 1,400 |

Answer:

1. Does rising class loading **prove a leak**? Why are traffic and reload context needed?
2. How does `VM.metaspace show-loaders` help?
3. Do a classloader's GC roots live on the heap or in native metadata?
4. Why does increasing `MaxMetaspaceSize` 10x not count as fixing the issue?

### 14.11. Task J — Analyze `OOMKilled` from an ACK Fixture

Given simulated data:

~~~text
Pod container limit:        2048 MiB
OOM event:                  true
Heap used after GC:         720 MiB
Heap max:                  1024 MiB
Direct buffer pool used:    580 MiB
Metaspace committed:        170 MiB
Thread count:               600
cgroup memory.current:     2046 MiB
memory.stat file:           160 MiB
Exit:                       137, reason OOMKilled
~~~

Requirements:

- Explain why a heap dump may be absent.
- Propose **three evidence sources** outside the heap.
- Estimate a rough upper bound for stack reservation from `-Xss` (if known), without **calling it exact RSS**.
- Explain the risk of raising `Xmx` to 1536 MiB in a Pod still capped at 2048 MiB.

### 14.12. Task K — 2 GiB Budget Exercise

Using the table in section 9.3, propose a revised budget if the workload needs 320 MiB of direct buffers while the Pod limit remains 2048 MiB. Learners may:

- Lower `Xmx` if live-set/GC performance allows;
- Trim direct buffering via streaming/backpressure or per-connection caps;
- Raise the container limit **only if** benchmarks prove it is required and budget allows;
- Reduce thread count / stack overhead;
- Rebalance the margin, **without dropping the safety margin to 0**.

Submit a table of MiB line items and verification metrics—not just "heap=70%" without measurements.

### 14.13. Task L — Comparing G1 and ZGC on JDK 21

If the environment provides JDK 21 supporting Generational ZGC, run the same memory program or a Spring Boot lab with:

~~~bash
# Baseline:
java -XX:+UseG1GC -Xmx128m MemoryFootprintLab

# Benchmark ZGC only if JDK supports it; may require larger heap/headroom.
java -XX:+UseZGC -XX:+ZGenerational -Xmx128m MemoryFootprintLab
~~~

**`128m` is only a JVM flag smoke test, NOT a fair production ZGC benchmark**: tiny heaps may not suit ZGC. Performance conclusions require realistic heap/CPU budgets, sustained RPS, p99, allocations, RSS, and cost. If the JVM reports unsupported flags or refuses to start, record **NOT SUPPORTED** rather than silently dropping flags and comparing a different collector mode.

### 14.14. Task M — ARMS/ACK Dashboard Correlation (Cloud Optional)

If an authorized ACK/ARMS lab is available:

1. Check namespace/Deployment/Pod versions and CPU/memory requests/limits.
2. In ARMS → Application Monitoring → JVM Monitoring, inspect heap/metaspace/direct/GC/threads.
3. In Managed Service for Prometheus / ACK Monitoring, inspect working set, RSS, CPU throttling, and restart/OOM events.
4. Pick a synthetic request endpoint at bounded RPS and inspect ARMS p95/p99.
5. Align timestamps, Pod UID, and trace IDs, and explain why JVM vs. Pod numbers differ.
6. Never attach live debuggers or download production heap dumps without approval.

Without cloud access/ARMS, submit a **dashboard layout with simulated data** marked **NOT RUN** for cloud tests; never claim live measurements.

### 14.15. Task N — Cost and Operational Evaluation

Complete the table:

| Option | Memory Request/Limit | Expected GC p99 | CPU/RPS | Estimated Cost | Hypothesis |
| --- | --- | --- | --- | --- | --- |
| Baseline G1 | 1.5/2 GiB | Fill in | Fill in | Fill in | Measured |
| Reduce allocations | 1.5/2 GiB | Fill in | Fill in | Fill in | Code fix |
| Increase heap/Pod | 2/3 GiB | Fill in | Fill in | Fill in | Only if live set is large |
| Switch to ZGC | 1.5/2 GiB or suitable size | Fill in | Fill in | Fill in | CPU/memory trade-off |
| Cut native buffering | 1.5/2 GiB | Fill in | Fill in | Fill in | Buffer pooling/backpressure |

**Never invent Alibaba Cloud per-GiB pricing**: prices vary by Region, ECS/ACK/SAE SKU, billing model, node capacity, ARMS/SLS, and traffic. Without a pricing calculator, enter "estimate pending" with explicit assumptions.

### 14.16. Task O — Verification and Cleanup

Before wrapping up:

- Compare GC logs/JFR/heap/NMT from the same test workload and version.
- Record **post-GC heap, metaspace trend, direct pool, RSS, cgroup peak, GC STW p99, and API p99**.
- Never mark PASS if memory dropped while API success rate also fell.
- Stop test programs and clean up JFR/HPROF/GC files securely per retention rules.
- Revoke temporary debug permissions and remove owned temporary ECS resources if any.
- Never delete shared ACK namespaces or another team's MSE/ARMS data.
- Clearly mark **NOT RUN** tests so simulated exercises are never mistaken for live benchmarks.

### 14.17. Required Report Deliverables

| Deliverable | Pass Condition |
| --- | --- |
| Architecture | JVM memory regions → cgroup/Pod accounting |
| JVM metadata | Vendor/JDK/GC/flags, `Xmx`, Pod memory/CPU limits |
| GC evidence | Time-aligned logs/JFR, pause/throughput interpretation |
| Heap analysis | Used vs. committed vs. max, post-GC trend |
| Metaspace | Classloader/class trends, `VM.metaspace` interpretation |
| Native memory | NMT summary/diff, limitations, and direct buffers |
| Container | RSS/`memory.current`/`stat`/`events`, `OOMKilled` vs. Java OOME |
| Sizing | Memory budget with margin, no double-counted counters |
| Observability | ARMS + Prometheus + SLS tied to business SLO |
| Safety | Zero secrets/PII, no production stressing |
| Cost | Impact of requests/limits, replicas, diagnostics |
| Verification | Same workload before/after, explicit PASS / NOT RUN |

**Passes when root causes are properly classified with verified evidence and safe change proposals.** Fails if you merely run `jcmd` and conclude raising `Xmx` or cutting `-Xss` suffices.

## 15. Common Mistakes in JVM Memory Optimization

| Mistake | Consequence | Right Approach |
| --- | --- | --- |
| Treating `heap used` as total JVM RAM | Misses direct/JNI/metaspace/stacks | Combine JMX, RSS, cgroups, NMT |
| Treating NMT `reserved` as real RAM | Inflated estimates from virtual address space | Separate reserved/committed/RSS |
| Adding NMT total committed + Java heap committed | Double-counts heap | Know which regions NMT already includes |
| ARMS heap + non-heap = process RSS | Omits native stacks/JNI/file caches | Read cgroup and process metrics |
| Container working set equals exact `VmRSS` | Scopes/cgroups/caches differ | Analyze `memory.current`/`stat`/`smaps` |
| High pre-GC heap used → leak | May just be uncollected garbage | Check post-GC trend under steady load |
| High Young GC count → bad GC | May be healthy allocation with short pauses | Check p99, CPU, throughput |
| Few Full GCs → no memory leak | Native/metaspace can still leak | Monitor all memory regions |
| ZGC cycle duration = full app pause | Misreads STW impact | Separate cycles from pauses |
| G1 `MaxGCPauseMillis` is a hard SLA | Expects <=200 ms unconditionally | Treat as a soft tuning goal |
| Fixing `Xmn`/`NewRatio` on G1 | Breaks G1's young-gen self-tuning | Start with defaults |
| Switching to ZGC without measuring CPU | Tail latency/throughput may regress | A/B benchmark p99 and cost |
| Passing `-XX:+ZGenerational` on every JDK | Flag removed/changed across releases | Check JDK 21 vs. 24+ |
| Using CMS on Java 21 | Collector removed | Choose a supported collector |
| Setting `Xmx` equal to Pod limit | Leaves zero room for native memory | Build a budget with safety margin |
| Setting `Xmx` = 70% everywhere | Triggers OOM on Netty or wastes RAM | Size by workload and native metrics |
| Raising `Xmx` to fix a direct memory leak | Worsens cgroup pressure | Fix buffers/allocators/backpressure |
| Raising `MaxMetaspaceSize` endlessly | Classloader leak persists | `VM.metaspace` + GC roots |
| Treating `MetaspaceSize` as a memory cap | Misunderstands GC threshold | Distinguish from `MaxMetaspaceSize` |
| 1 GiB compressed class reserved = 1 GiB resident | Wrong RAM sizing | Read committed and RSS |
| Slashing `Xss` for 1,000 threads | `StackOverflowError` and runtime crashes | Bounded executors and profiling |
| Assuming every virtual thread owns an OS stack | Misestimates footprint | Separate virtual vs. carrier threads |
| Assuming `MaxDirectMemorySize` caps all `malloc` | JNI/`Unsafe` allocators bypass it | Inspect native allocators |
| Expecting RSS to drop the instant Buffer refs clear | GC/Cleaner/allocator hasn't released yet | Track trends and lifecycles |
| Expecting NMT to catch every JNI allocation | Misses third-party native leaks | `smaps` / native profilers |
| Enabling NMT on a live JVM via `jcmd` | Fails when `NMT=off` | Startup flag + canary restart |
| Enabling NMT `detail` on every prod Pod | Performance and cost overhead | Use `summary`/canary as needed |
| Assuming heap dumps have no impact | Long pauses, disk, PII, OOM risk | Require high-impact approval |
| No heap dump = no OOM | Cgroup SIGKILL skips dumping | Check Pod events/`memory.events` |
| Uploading heap dumps to public OSS | Exposes PII and tokens | Private bucket, KMS, TTL/RAM |
| Histogram shallow bytes = retained bytes | Misidentifies memory retainers | MAT dominators / GC roots |
| Calling `System.gc()` in endpoints to shrink RSS | Pauses app without guaranteeing OS return | Fix memory lifecycles |
| Enabling `-Xlog:all=trace` | CPU, disk, and SLS bill spikes | Targeted GC logs with rotation |
| Running `jcmd` as root in minimal prod images | Expands privileges/attack surface | Debug images/approvals/ARMS |
| Assuming `/proc/1` is always Java | PID 1 may be a shell | Find the actual Java PID |
| Checking only Pod memory on Java OOME | Heap OOME can happen below Pod limit | Combine OOME type and cgroup |
| Checking only JVM heap on Pod `OOMKilled` | Misses native memory/file cache | Inspect cgroup + native metrics |
| Exit 137 = guaranteed `OOMKilled` | Other SIGKILL causes also exit 137 | Check `lastState`/events/kernel logs |
| Scaling HPA to cure a native leak | Multiplies leak across replicas | Fix leak, add limits/rollback |
| Failing liveness on high heap | Triggers restart storms | Alert/controlled readiness and SLOs |
| Changing CPU/memory/GC flags in one PR | Impossible to isolate effects | Change one hypothesis via canary |
| Comparing GC p99 across different RPS | Unfair benchmark | Match load mix, CPU, and JDK |
| Omitting JDK vendor/build on dashboards | Flags/collectors differ | Record runtime build on dashboards |
| Reporting prod PASS from simulated lab | Leads to bad capacity decisions | Label `NOT RUN`/assumptions clearly |
| Ignoring ARMS/SLS/dump storage costs | Post-incident bill surprises | Track cost per request and retention |
| Optimizing GC pause while ignoring business errors | Fail-fast/throughput degrades | Use end-to-end success SLOs |

## 16. Self-Check Questions

**1. What is the Java heap?**

The managed memory region holding Java objects and arrays controlled by GC. Heap is **part** of total JVM/container memory and excludes many native allocations.

**2. How do heap used and committed differ?**

Used is memory currently occupied in the heap; committed is memory the JVM has reserved/committed from the OS for heap use and can exceed used. Neither directly equals process RSS.

**3. Does heap max equal the Pod memory limit?**

No. Heap max is governed by `-Xmx` or ergonomics/`MaxRAMPercentage`; Pod limits also cover metaspace, stacks, direct buffers, code cache, GC, agents, and cgroup charges.

**4. Is NMT reserved memory RAM currently in use?**

No. Reserved is virtual address space set aside ahead of time, not necessarily committed or resident. Never add reserved space into active Pod memory usage.

**5. Why is ARMS heap + non-heap smaller than RSS?**

JMX does not track all VM thread stacks or JNI/native libraries, and RSS uses different OS accounting; use NMT and process/cgroup metrics to explain the gap.

**6. Can `MemoryUsage` have `max=-1`?**

Yes. `max=-1` means no maximum limit is defined; never compute usage percentages as if `-1` were a finite cap.

**7. Does 90% heap right before GC indicate a memory leak?**

No. Uncollected garbage sits in `used`. Compare old/live occupancy **after relevant GC cycles** under steady workloads over time.

**8. Are frequent Young GCs definitely bad?**

No. Under high allocation rates, frequent short young GCs can be completely acceptable if API SLOs, throughput, and CPU remain healthy.

**9. Why does G1 `MaxGCPauseMillis=200` not guarantee every pause is ≤200 ms?**

It is a soft goal; actual pauses depend on live set size, object copying, CPU availability, and workload behavior.

**10. How is a G1 humongous object defined?**

In G1, an object is typically treated as humongous when its size is **greater than or equal to roughly half a G1 region**, triggering special allocation/reclamation and potential fragmentation/mark pressure.

**11. What does a Full GC mean in a G1 investigation?**

Usually a stop-the-world whole-heap compaction that can take significant time. Inspect log causes like evacuation failure, old occupancy, and humongous objects rather than reflexively raising `Xmx`.

**12. Is ZGC cycle duration the time the JVM stopped handling requests?**

No. ZGC does most work concurrently. Separate cycles from STW pauses, and monitor CPU and application latency.

**13. Which flags test Generational ZGC on Java 21?**

On supporting HotSpot builds: `-XX:+UseZGC -XX:+ZGenerational`. Verify JDK vendor/build and do not copy into JDK 24+.

**14. What key ZGC change happened in Java 24+ compared to Java 21?**

Non-generational ZGC was removed under JEP 490; generational is the sole remaining ZGC mode. Do not assume old flags remain valid.

**15. Why are GC throughput and STW pause fraction not the same number?**

Concurrent GC uses CPU alongside the application; STW fraction counts only paused wall time, missing concurrent GC CPU work.

**16. What does a heap histogram show?**

Instance counts and shallow bytes per class; it does not directly reveal why objects stay reachable or a root object's retained heap.

**17. What are Dominator Tree and GC Roots used for?**

Pinpointing structures keeping large heaps alive and the reference paths blocking reclamation—essential for finding retention leaks.

**18. Why can heap dumps be dangerous in production?**

They can cause long pauses, spike CPU/disk/memory, and expose PII/tokens/caches. Require approval, proper storage/permissions, encryption, and retention limits.

**19. Does `HeapDumpOnOutOfMemoryError` always produce a dump on ACK `OOMKilled`?**

No. A cgroup OOM kill can SIGKILL the JVM before Java throws an OOME or runs the dump handler.

**20. What does Metaspace store?**

Class metadata in HotSpot native memory; it grows with class loading and is not freed while classloaders remain reachable.

**21. How do `MetaspaceSize` and `MaxMetaspaceSize` differ?**

`MetaspaceSize` relates to the threshold triggering GC/class unloading on metadata pressure; `MaxMetaspaceSize` caps metaspace size. Setting the cap too low causes OOME even in healthy apps.

**22. What do steadily climbing Metaspace used and `ClassLoader` counts suggest?**

Possible classloader retention leak or unmanaged dynamic class generation. Inspect `VM.metaspace show-loaders` and heap GC roots rather than concluding from a single snapshot.

**23. What does Code Cache store?**

Primarily JIT-compiled machine code outside the Java heap. Filling it degrades compilation and throughput.

**24. Does `ByteBuffer.allocateDirect` live in the heap?**

The wrapper object sits on the heap, while the backing buffer sits in native/off-heap memory. Thus heap used can remain flat while direct pool memory climbs.

**25. Does `MaxDirectMemorySize` bound all JNI `malloc` calls?**

No. It bounds only certain JDK NIO direct allocations; native libraries with their own allocators can exceed it.

**26. How can a thread-per-request executor cause native memory pressure?**

Many platform threads reserve/commit stack pages and native thread structures, constrained further by `pids`/ulimit/cgroup limits. Bound executors and monitor thread counts.

**27. Can you multiply `-Xss` by virtual thread count for native memory?**

No. Virtual threads do not hold 1:1 OS stacks like platform threads; carrier threads and heap continuations have different costs.

**28. Can Native Memory Tracking be enabled after JVM startup?**

NMT is enabled via startup flag `-XX:NativeMemoryTracking=summary|detail`. It cannot be turned on from `off` via `jcmd`; restart/canary with the flag.

**29. Does NMT detect every native leak?**

No. NMT tracks HotSpot-managed memory and misses full allocations in third-party code, JNI, and some JDK libraries. Supplement with RSS/cgroup/smaps/allocator profiling.

**30. If NMT shows reserved 4 GiB and committed 1 GiB, is the Pod using 4 GiB RAM?**

No. Reserved virtual address space is not physical resident memory. Check cgroup `memory.current` and process RSS.

**31. What do NMT `baseline` and `summary.diff` help with?**

Tracking growth across memory categories since a baseline, useful for native footprint growth. Capture baselines after warm-up and compare under identical workloads.

**32. Which `jcmd` command shows metaspace by classloader?**

`jcmd <PID> VM.metaspace show-loaders`; adding `show-classes` yields more detail with much larger output and impact.

**33. What separates `OOMKilled` from Java heap OOME?**

`OOMKilled` is an OS/cgroup kill due to memory pressure/limits; Java heap OOME is a managed-heap allocation failure. `OOMKilled` may leave no Java stacktrace or heap dump.

**34. When seeing exit code 137, what else must you check?**

Kubernetes `lastState` reason, Pod events, and cgroup `memory.events`/kernel logs. Exit 137 alone does not prove `OOMKilled`.

**35. Are Kubernetes memory request and memory limit the same?**

No. Request drives scheduling/reservation; limit is the cgroup hard cap. Define both based on SLAs and node capacity.

**36. In a 2 GiB limit Pod, should you set `Xmx` to 2 GiB?**

Usually no, as metaspace, direct memory, thread stacks, GC/code cache, agents, and cgroup overhead need headroom. Size from a measured budget.

**37. Why does HPA scaling out Pods not always cure a memory leak?**

If every Pod leaks, adding replicas multiplies processes, memory, and cost while the leak persists and stresses nodes.

**38. Why do ARMS and Prometheus Pod memory numbers differ?**

ARMS JVM metrics rely mainly on JMX, whereas Prometheus/ACK container metrics read from cgroup/cAdvisor, capturing native memory, caches, and kernel charges with different accounting.

**39. When is changing GC worthwhile?**

When baselines and controlled same-load benchmarks prove another collector improves **application SLOs** (p95/p99/success) with acceptable CPU/RSS/throughput/cost—not just shorter GC pauses.

**40. What marks a JVM memory investigation complete?**

Root cause classified across heap/metaspace/native/container, corroborated by JVM and OS/cgroup evidence, safe canary rollout, no SLO/GC/peak-memory regressions, secured logs/dumps, and documented runbook/rollback.

## 17. Glossary

| Term | Definition |
| --- | --- |
| **JVM** | Java Virtual Machine executing Java bytecode |
| **HotSpot** | Dominant JVM implementation in OpenJDK/Oracle JDK |
| **JDK** | Java Development Kit containing compiler, runtime, and diagnostic tools |
| **JRE** | Java Runtime Environment; minimal images may omit `jcmd` |
| **Java heap** | Managed memory region holding Java objects/arrays governed by GC |
| **Heap used** | Occupied heap memory, which may include uncollected garbage |
| **Heap committed** | Heap bytes committed by the JVM for use |
| **Heap max / `Xmx`** | Maximum heap size configured via JVM sizing |
| **`Xms`** | Initial heap size configured on JVM startup |
| **`MaxRAMPercentage`** | Percentage of detected memory used to compute max heap |
| **`UseContainerSupport`** | JVM feature honoring cgroup/container resource limits |
| **Reserved memory** | Virtual address space set aside ahead of use |
| **Committed memory** | Memory the JVM has committed/backed for a region |
| **RSS/RES** | Resident Set Size of a process |
| **PSS** | Proportional Set Size dividing shared resident pages proportionally |
| **cgroup** | Linux control groups limiting and accounting process resources |
| **`memory.current`** | cgroup v2 current memory charge |
| **`memory.max`** | cgroup v2 hard memory limit or `max` |
| **`memory.stat`** | cgroup v2 breakdown of `anon`/`file`/`slab`/... |
| **`memory.events`** | cgroup v2 events such as `high`, `oom`, `oom_kill` |
| **Working Set** | Container metric estimating active memory per exporter implementation |
| **`OOMKilled`** | Process terminated by OS/cgroup due to memory pressure/limit |
| **`OutOfMemoryError` (OOME)** | Java error thrown when JVM cannot allocate memory/resources |
| **Garbage Collection (GC)** | Reclamation of unreachable Java objects |
| **GC pause / STW** | Interval where JVM threads pause for GC/safepoints |
| **Safepoint** | Point where JVM stops/synchronizes threads for a VM operation |
| **G1 GC** | Garbage-First region-based collector |
| **ZGC** | Low-latency collector executing most phases concurrently |
| **Generational ZGC** | ZGC separating young/old generations, per JDK version |
| **Parallel GC** | Throughput-oriented collector using parallel worker threads |
| **Serial GC** | Single-threaded GC collector |
| **Shenandoah** | Low-pause GC dependent on JDK build availability |
| **Eden/Survivor/Old** | Regions/generations in generational garbage collectors |
| **Humongous Object** | Large object exceeding G1 region size threshold |
| **Mixed GC** | G1 collection of young and selected old regions |
| **Full GC** | Whole-heap GC operation typically incurring long pauses |
| **Allocation rate** | Rate of new object allocation |
| **Promotion rate** | Rate of objects promoted young → old |
| **Live set** | Reachable objects surviving relevant collections |
| **Post-GC occupancy** | Heap/old occupancy immediately following a GC event |
| **GC Roots** | Reference roots keeping objects alive |
| **Dominator Tree** | Graph structure identifying objects retaining large heap subtrees |
| **Retained Heap** | Bytes freed if an object and all objects it dominates are collected |
| **Heap Dump / HPROF** | Snapshot of Java heap objects for offline analysis |
| **Java Mission Control (JMC)** | Tool for inspecting JFR recordings and JVM profiling |
| **JFR** | Java Flight Recorder, capturing JVM runtime events |
| **`jcmd`** | Diagnostic command tool sending commands to attachable JVMs |
| **`MemoryMXBean`** | JMX API for heap/non-heap memory usage |
| **`MemoryPoolMXBean`** | JMX API per individual memory pool |
| **`BufferPoolMXBean`** | API reporting JDK buffer pools like direct/mapped |
| **Native Memory Tracking (NMT)** | HotSpot tracking of internal JVM/VM native allocations |
| **Metaspace** | Native memory storing class metadata |
| **Compressed Class Space** | Native/virtual space for class pointers under HotSpot config |
| **ClassLoader Leak** | Retained references preventing classloaders/classes from unloading |
| **Code Cache** | Native memory storing JIT-compiled machine code |
| **JIT** | Just-in-Time compiler inside the JVM |
| **Direct Buffer** | Off-heap `ByteBuffer` memory allocated via NIO |
| **Mapped Buffer** | File-backed mapped memory via OS virtual memory |
| **JNI** | Java Native Interface for calling native code |
| **Platform Thread** | Java thread backed 1:1 by an OS/native thread |
| **Virtual Thread** | Java 21 lightweight thread distinct from platform thread stacks |
| **`-Xss`** | Requested stack size for Java platform threads |
| **Netty Pooled Allocator** | Buffer allocator/reuser for Netty network I/O |
| **CPU Throttling** | Cgroup CPU quota throttling tasks out of CPU time |
| **ARMS** | Alibaba Cloud Application Real-Time Monitoring Service |
| **SLS** | Alibaba Cloud Simple Log Service |
| **Managed Service for Prometheus** | Managed metrics/alerting stack for Alibaba Cloud/Kubernetes |
| **CloudMonitor** | Alibaba Cloud resource monitoring service |
| **ACK** | Alibaba Cloud Container Service for Kubernetes |
| **ECS** | Alibaba Cloud Elastic Compute Service |
| **SAE** | Alibaba Cloud Serverless App Engine |
| **RAM** | Resource Access Management for identity/permissions |
| **OSS SSE/KMS** | Server-side encryption at rest for OSS with managed keys |
| **HPA** | Kubernetes Horizontal Pod Autoscaler |
| **Readiness/Liveness** | Probes indicating traffic eligibility vs. need to restart process |
| **SLO/p95/p99** | Service objectives and tail latency percentiles |
| **Canary Release** | Limited rollout validating changes before broad promotion |
| **Cost per Request** | Compute/monitoring cost per successful request |

## 18. Deployment and Operations Handoff Checklist

| Check | Pass Criteria |
| --- | --- |
| Runtime | JDK vendor/build/version, architecture, and GC flags recorded |
| SLO | API p95/p99 and GC pause/throughput baselines under representative load |
| Memory limit | Cgroup/Pod limits verified with native memory headroom |
| Heap | `Xms`/`Xmx` or `MaxRAMPercentage` clear with no conflicting policies |
| Non-heap | Metaspace, code cache, direct buffers, and threads evaluated |
| GC | G1/ZGC/collector benchmarked under matching CPU/heap/workload |
| Logs | GC logs rotated with retention, not overly verbose |
| Diagnostics | JFR/NMT/heap dumps have approval, bounded duration, access control |
| ACK | `OOMKilled`/events, `memory.stat`/working set/RSS on dashboards |
| ARMS | Heap/metaspace/direct/GC/threads correlated with request latency |
| Security | HPROF/JFR protected as sensitive data |
| Capacity | Accounts for startup, peak, rolling updates, HPA, and sidecars |
| Cost | Compute/memory/ARMS/SLS/OSS diagnostic costs estimated |
| Resilience | Readiness/liveness do not trigger restart storms on slow GC |
| Release | Canary/rollback thresholds and owners defined |
| Evidence | Before/after metrics, redacted artifacts, transparent `NOT RUN` markers |

## Official References

The references below were used to verify terminology and behavior on **HotSpot JDK 21** and Alibaba Cloud/Kubernetes, reviewed in **2026**. **All flags, metric names, cgroup files, JVM collectors, diagnostic capabilities, and console procedures must be verified against your exact JDK vendor/version, Linux kernel, Alibaba Cloud product/Region, and agent version before production deployment.**

### A. Oracle Java / HotSpot GC and Memory

1. [Oracle Java 21 – The java Command: heap, GC, container memory, and serviceability flags](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html).
2. [Oracle Java 21 – The jcmd Command: GC.heap_info, histogram, heap_dump, VM.metaspace, VM.native_memory, JFR](https://docs.oracle.com/en/java/javase/21/docs/specs/man/jcmd.html).
3. [Oracle Java 21 – Native Memory Tracking: summary, detail, baseline/diff, and limitations](https://docs.oracle.com/en/java/javase/21/vm/native-memory-tracking.html).
4. [Oracle Java 21 – Diagnostic Tools: jcmd, JFR, and heap dump](https://docs.oracle.com/en/java/javase/21/troubleshoot/diagnostic-tools.html).
5. [Oracle Java 21 – Troubleshoot Memory Leaks, HotSpot NMT limitations](https://docs.oracle.com/en/java/javase/21/troubleshoot/troubleshooting-memory-leaks.html).
6. [Oracle Java 21 – Garbage-First (G1) Garbage Collector](https://docs.oracle.com/en/java/javase/21/gctuning/garbage-first-g1-garbage-collector1.html).
7. [Oracle Java 21 – Garbage-First GC Tuning](https://docs.oracle.com/en/java/javase/21/gctuning/garbage-first-garbage-collector-tuning.html).
8. [Oracle Java 21 – MemoryUsage used/committed/max definitions](https://docs.oracle.com/en/java/javase/21/docs/api/java.management/java/lang/management/MemoryUsage.html).
9. [Oracle Java 21 – MemoryMXBean heap and non-heap accounting](https://docs.oracle.com/en/java/javase/21/docs/api/java.management/java/lang/management/MemoryMXBean.html).
10. [Oracle Java 21 – BufferPoolMXBean, direct/mapped buffer metrics](https://docs.oracle.com/en/java/javase/21/docs/api/java.management/java/lang/management/BufferPoolMXBean.html).

### B. ZGC Versions and JDK Changes

11. [OpenJDK JEP 439 – Generational ZGC, introduced in Java 21](https://openjdk.org/jeps/439).
12. [OpenJDK JEP 474 – Generational ZGC default in Java 23](https://openjdk.org/jeps/474).
13. [OpenJDK JEP 490 – Remove Non-Generational ZGC, Java 24](https://openjdk.org/jeps/490).
14. [Oracle Java 24 Migration – Significant Changes, ZGC mode removal](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html).

### C. Alibaba Cloud ARMS, CloudMonitor, and ACK

15. [Alibaba Cloud ARMS – JVM Monitoring: heap, non-heap, metaspace, direct buffer, GC, and threads](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/jvm-monitoring).
16. [Alibaba Cloud ARMS – JVM metrics: source, metric names, and labels (09/2026)](https://www.alibabacloud.com/help/en/arms/application-monitoring/developer-reference/jvm-metrics).
17. [Alibaba Cloud ARMS – Common Application Monitoring metrics](https://www.alibabacloud.com/help/en/arms/application-monitoring/developer-reference/application-monitoring-metrics).
18. [Alibaba Cloud Cloud Monitor – JVM memory details: unmeasured JMX regions and RSS/cgroup differences](https://www.alibabacloud.com/help/en/cms/cloudmonitor-2-0/developer-reference/jvm-monitoring-memory-details-1).
19. [Alibaba Cloud ARMS – View monitoring details for each application instance](https://www.alibabacloud.com/help/en/arms/application-monitoring/user-guide/instance-monitoring).
20. [Alibaba Cloud ACK – Pod troubleshooting, OOMKilled, and node/cgroup OOM](https://www.alibabacloud.com/help/en/ack/ack-managed-and-ack-dedicated/support/pod-troubleshooting).

### D. Kubernetes, Linux cgroups, and Spring Boot

21. [Kubernetes – Resource management for Pods and containers](https://kubernetes.io/docs/concepts/configuration/manage-resources-containers/).
22. [Kubernetes – Debugging running Pods](https://kubernetes.io/docs/tasks/debug/debug-application/debug-running-pod/).
23. [Linux Kernel Documentation – Control Group v2: memory.current/max/stat/events](https://docs.kernel.org/admin-guide/cgroup-v2.html).
24. [Spring Boot – Production-ready Actuator Metrics](https://docs.spring.io/spring-boot/reference/actuator/metrics.html).
25. [Spring Boot – Production-ready Endpoints and exposure/security](https://docs.spring.io/spring-boot/reference/actuator/endpoints.html).

### Summary

**Java memory evaluation must begin by separating regions and metrics properly.** Heap used, post-GC live occupancy, metaspace, direct/mapped buffers, thread stacks, code cache, NMT committed, process RSS, and cgroup `memory.current` **cannot substitute for one another**. Use **GC logs/JFR** for allocations and pauses/throughput; **`jcmd`/heap dumps/MAT** for retained objects and classloader roots; and **NMT** for HotSpot-managed native regions while remembering NMT misses third-party JNI/native allocations. On **Alibaba Cloud ACK/ECS/SAE**, size JVM heap within the **full container/VM memory budget**, verify **`OOMKilled` vs. Java `OutOfMemoryError`**, and correlate ARMS with Prometheus/CloudMonitor/SLS and **user p95/p99**. Adjust GC/heap/metaspace/direct flags only with a baseline, canary, safety margin, cost estimate, and rollback plan; **cutting GC pauses while losing data or triggering Pod `OOMKilled` is not a successful optimization**.
