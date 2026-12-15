# Evaluating Impact on Heap, Cache Locality, and Deployment Density

## 1. Goal: Measuring the Real Benefits of Compact Object Headers

**Compact Object Headers (COH)** is a memory layout optimization in the **HotSpot JVM**: it reduces the metadata at the start of every ordinary Java object on 64-bit architectures from **12 bytes (96 bits)** in configurations with compressed class pointers, or **16 bytes (128 bits)** in some other configurations, down to **8 bytes (64 bits)**. Reducing per-object overhead across many objects can shrink the live dataset (**live set**), reduce data scanned/copied during GC, and help more objects sit closer together in CPU caches.

This lesson belongs to the **Compact Object Headers** chapter in module **JAVA_VERSION_JAVA24**, focusing squarely on the topic **"Evaluating Impact on Heap, Cache Locality, and Deployment Density"**. We learn not just how to toggle flags, but more importantly how to **estimate potential benefits, run controlled measurements, and determine system deployment capacity**.

> **Status updated as of November 29, 2026:** **JEP 450** introduced compact object headers in **JDK 24 as experimental**; **JEP 519** made them an **optional product feature in JDK 25** (JDK 26 remains opt-in); **JEP 534** **enabled compact headers by default starting in JDK 27**. This is a **JVM implementation** feature, not a preview language feature, and does not use `--enable-preview`. On JDK 27, normal operation requires **no extra enabling flag**; the opt-out flag `-XX:-UseCompactObjectHeaders` currently remains for comparison/regression testing, but Oracle plans to deprecate and later remove it in a future release. **Do not instruct new systems to copy the JDK 24 experimental flag pair**.

| JDK / Status | Correct Usage on 64-bit HotSpot | Notes |
| --- | --- | --- |
| **Java 24 — JEP 450, experimental** | `-XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders` | **Off** by default; use for historical reproduction and controlled evaluation |
| **Java 25 — JEP 519, product** | `-XX:+UseCompactObjectHeaders` | No unlock needed; **off** by default |
| **Java 26 — product** | `-XX:+UseCompactObjectHeaders` | Remains **opt-in** per the JDK 26 `java` manual |
| **Java 27 — JEP 534** | **On by default**; compare with `-XX:-UseCompactObjectHeaders` | Do not use legacy `UseCompressedClassPointers` to adjust layout; option is **obsolete** as of Java 27 |

Sources: [JEP 450](https://openjdk.org/jeps/450), [JEP 519](https://openjdk.org/jeps/519), [JEP 534](https://openjdk.org/jeps/534), [Oracle JDK 24 Migration Guide](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html), [Oracle JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html).

**Expected outcome:** You will be able to distinguish **header bytes** from **object bytes**, identify suitable workloads, build A/B experiments testing heap/GC/CPU/RSS, interpret results for containers, and assess compatibility when upgrading JDKs.

## 2. Which Bytes Are Actually Compacted?

### 2.1. Traditional Header and 64-Bit Header

In common 64-bit HotSpot configurations prior to JDK 27, each object contains:

1. **Mark word** (typically 8 bytes): carries internal information such as lock state, `identityHashCode`, GC object age, and control bits.
2. **Class pointer** (typically 4 bytes when compressed): tells the JVM which class the object belongs to.
3. **Instance fields**: program data, placed after the header and subject to padding/alignment.

Compact headers combine the **compressed class pointer** with mark word metadata into **one 64-bit word**. This changes runtime information encoding without altering Java signatures, `equals`/`hashCode`, `synchronized` rules, or `Object.getClass()` contracts.

```text
64-bit HotSpot (illustrative, not a JVM layout standardized by the JLS)

Traditional, with compressed class pointer:
┌──────────────────────────────────────────────────────────┐
│ mark word: 8 bytes │ klass pointer: 4 bytes │ fields ... │
└──────────────────────────────────────────────────────────┘
         header = 12 bytes, before alignment/padding

Compact object headers:
┌─────────────────────────────────────────────────┐
│ combined header: 8 bytes │ fields ...           │
└─────────────────────────────────────────────────┘
         header = 8 bytes, before alignment/padding
```

A compact header holds compressed class ID bits, hash/age, locking/GC flags, and reserved bits. Encoding the class pointer more tightly imposes a runtime limit on how many classes can be loaded: **up to roughly 4 million distinct classes** per the [Oracle GC Tuning Guide Java 27](https://docs.oracle.com/en/java/javase/27/gctuning/other-considerations.html). This is not a limit on *instances*: applications can still create millions or billions of objects of a single class if heap permits.

**Scope limitation:** Byte counts and bit structures are **64-bit HotSpot** details, not guarantees that every JVM vendor, architecture, or object alignment configuration behaves identically. Array headers also include **length**, so an array's total physical header is not simply 8 bytes. Other factors like compressed ordinary object pointers (`UseCompressedOops`), `@Contended`, GC type, field layout, and object alignment also affect final instance size.

### 2.2. Why "4-Byte Header Reduction" Does Not Mean Every Object Shrinks by 4 Bytes

HotSpot aligns object sizes to **object alignment**, commonly defaulting to **8 bytes**. The true metric is:

```text
shallow object size ≈ alignUp(header bytes + field layout bytes, alignment)
```

This formula is only a **teaching approximation**: reality includes inter-field padding, inherited fields, array length, `@Contended`, and field reordering. For an object whose header shrinks by 4 bytes, final savings may be **0 or 8 bytes** due to alignment rounding—not necessarily 4.

Assuming a 64-bit JVM, compressed ordinary references, 8-byte alignment, **no unusual overhead**, and simple classes:

| Sample Instance | Old Header + Data | Old Shallow Size | New Header + Data | New Shallow Size | Difference |
| --- | --- | ---: | --- | ---: | ---: |
| `class Empty {}` | 12 + 0 | 16 B | 8 + 0 | 8 B | **8 B** |
| `class Single { int x; }` | 12 + 4 | 16 B | 8 + 4 | 16 B | **0 B** |
| `record Pair(int x, int y) {}` | 12 + 8 | 24 B | 8 + 8 | 16 B | **8 B** |
| `class Wide { long value; }` | 12 + 8 | 24 B | 8 + 8 | 16 B | **8 B** |
| Empty object array | 12 + 4-byte length | 16 B | 8 + 4-byte length | 16 B | **0 B** |

These numbers are **conditional estimates**, not a "standard size table" for every JVM. To inspect real instances, use **Java Object Layout (JOL)** or observe GC/class histograms on **the exact JVM and options**. Do not write product unit tests asserting an object always has a 16-byte shallow size.

With `Pair`, 2 million live objects can save **roughly 16 million bytes** in shallow sizes alone; with 2 million `Single` instances, direct alignment savings may be **0**. Hence **a large object count alone is insufficient to claim major savings**: you need the size distribution across each class group.

## 3. Heap Impact: From One Object to the Live Set

### 3.1. Estimating Total Savings Properly

Suppose the heap holds groups of objects with counts `N₁, N₂, …` and before/after shallow sizes for group *i* are `S_old(i)` and `S_compact(i)`:

```text
estimated_saved_bytes = Σ Nᵢ × [S_old(i) - S_compact(i)]
estimated_saved_ratio = estimated_saved_bytes / total_live_heap_bytes_before
```

**This is an estimate over the live dataset**, excluding effects on fragmentation, promotion, GC policies, TLABs, metaspace, code cache, direct/off-heap buffers, and native stacks. Do not multiply "4 bytes × every object allocated per second" and claim permanent heap reduction: short-lived objects collected rapidly do not necessarily sit in the **live set** at measurement time.

For example, a cache holding 8 million `Pair(int,int)` nodes might shrink node instances alone by **about 64 MB** (8 million × 8 bytes) under section 2's example config. Yet if the same system holds 1 GB of `byte[]`/`ByteBuffer` payloads, the percentage reduction across the **entire application** will be much lower. Workloads retaining many small records, map entries, or graph nodes usually have stronger potential than workloads dominated by a few huge primitive arrays.

### 3.2. Workloads That Typically Benefit More vs. Less

| Workload Type | Reason | Conditional Expectation |
| --- | --- | --- |
| Millions of small DTOs/records, linked nodes, AST nodes, object wrappers | Header accounts for a large share of each instance | **High potential** if alignment actually reduces shallow size |
| Caches using `HashMap`/`ConcurrentHashMap` with many entries and domain objects | Many small instances kept alive long-term | Can reduce retained heap, GC scanning, and pointer chasing |
| Deserialization pipelines creating many message objects | Each message produces many instances and transient nodes | Can lower both allocation rate (bytes/sec) and GC workload |
| Mostly a few huge `byte[]`, `int[]`, `double[]` arrays | Header is negligible compared to payload | **Low proportional impact** |
| Heavy off-heap data like `ByteBuffer.allocateDirect`/FFM `MemorySegment` | Payload lives outside Java heap object headers | Shrinks only Java heap wrapper/metadata objects, not native payload directly |
| Applications dominated by network, database, or logging I/O | Bottleneck is unrelated to object size | Business latency cannot be expected to drop automatically |
| Native-image / non-HotSpot runtimes | Object layout depends on implementation | Must measure separately; `UseCompactObjectHeaders` may not exist |

COH does not give objects fewer Java fields; it only reduces **metadata**. For apps already using primitive arrays, columnar layouts, or off-heap storage to avoid creating many small objects, **marginal benefit may be small**. Never redesign data structures blindly without checking a heap histogram first.

### 3.3. Look at GC, Not Just Total Heap

When live-set bytes and allocations shrink, the JVM can:

- Fit **more objects** within the same heap limit, easing collection pressure.
- Copy/scan **fewer bytes** during certain GC phases and increase useful data density per memory page.
- Potentially reduce **GC frequency, total GC CPU**, or improve pause times in suitable workloads.

Yet there is no guarantee every metric improves together. GC depends on the **collector** (G1, ZGC, Parallel…), heap sizing, object ages, allocation churn, remembered sets, pause targets, and CPU. Some GC phases scale mainly with **object or reference counts** rather than byte volume. Therefore, **measure heap used, live set, allocated bytes/sec, GC count, P95/P99 pauses, and GC CPU** under identical configs.

## 4. Cache Locality: Why Can Smaller Data Be Faster?

**Cache locality** here means the likelihood that Java object data fits cleanly within **CPU cache lines** (often 64 bytes on many systems) or sits near each other on memory pages. It does **not** mean Redis application caches, business object caches, **CDS archives**, or Java 24's **AOT class-loading cache**.

### 4.1. Basic Model

Suppose several `Pair` instances sit contiguously in memory or an allocator accesses objects together frequently:

```text
Idealized example, inspecting shallow sizes only, ignoring reference pointers:

64-byte memory region:
  Old 24 B Pair: [Pair 24] [Pair 24] [16 bytes remaining]
  New 16 B Pair: [Pair 16] [Pair 16] [Pair 16] [Pair 16]
```

In this idealized view, 4 compact objects "fit" inside 64 bytes instead of 2 whole legacy objects. **This is not a guarantee** that the JVM places objects in the same cache line: the Java heap has fragmentation, page boundaries, GC relocation, TLABs, references spanning distant regions, and varying alignment needs.

When an algorithm traverses millions of object nodes, smaller memory **can**:

- Reduce data loaded into L1/L2/L3 caches and DRAM.
- Reduce CPU cache misses, TLB pressure, or required memory bandwidth.
- Improve throughput on certain **memory-bound** tasks and improve CPU sharing across co-located workloads.

However, trade-offs exist: the JVM must decode class identity from the compact header, locking/GC forwarding paths change, and gains may be masked by branch prediction, JIT inlining, CPU-bound arithmetic, or I/O. The working set might also already fit in cache before enabling COH, making locality gains small. Base conclusions on **throughput, CPU, hardware counters (when available)**, and realistic functional tests.

### 4.2. Do Not Equate Cache Locality with Application Cache Hit Ratio

If a business data cache holds 10 million entries, enabling compact headers **does not inherently increase the caching algorithm's hit rate**. It can reduce RAM consumed by those same 10 million entries; afterward, the system *might* retain more entries within the same heap and thereby raise hit ratio **if** eviction policies or heap budgets are adjusted. These are two separate layers of effect and must be measured independently.

## 5. Deployment Density: Turning Heap Savings into Host/Container Capacity

**Deployment density** answers: *"On the same node/VM, how many replicas can run safely?"* or *"With the same replica count, can we lower memory limits without increasing failures?"*

### 5.1. Smaller Heap Does Not Mean Proportional RSS/Container Memory Drop

A Java process's memory comprises multiple regions:

```text
Process memory / container charge (simplified)
  ├── Java heap: live objects, free/committed heap, fragmentation
  ├── Metaspace and class metadata
  ├── Code cache, JIT, CDS mapping
  ├── Thread stacks, direct buffers, FFM/native allocations
  ├── GC native structures, libraries, memory-mapped files
  └── Other OS/container structures and overhead
```

With a **fixed** `-Xmx`, lower live heap can yield **extra headroom** and fewer GCs, yet **not necessarily** lower RSS immediately because the JVM may retain already-committed heap pages. With dynamic heap sizing, appropriate GC, and container settings, HotSpot can return some pages to the OS, though extent and speed depend on the collector and workload.

Therefore, distinguish:

- **Heap used**: Java heap bytes currently counted as in use.
- **Heap committed/capacity**: heap space the JVM has committed, which may exceed the live set.
- **RSS / container working set**: actual RAM charged by the OS/container to the process, including non-heap components.
- **Memory limit** (`-Xmx` and cgroup/container limit): two separate mechanisms; container OOM kills trigger on **total charge**, not live heap alone.

Lowering `-Xmx`/container limits prematurely can raise GC pressure, worsen tail latency, or even cause OOMs despite smaller object headers.

### 5.2. Node Capacity Calculation Example — Hypothetical Numbers Only

Suppose a node allocates **4 GiB** of real RAM for application replicas *after* subtracting OS/kubelet/daemon usage and a safety buffer. Before enabling COH, each replica uses **420 MiB** steady-state RSS; after enabling and measuring, **380 MiB** RSS at identical throughput, GC, and latency targets.

```text
Theoretical capacity before: floor(4096 / 420) = 9 replicas
Theoretical capacity after:  floor(4096 / 380) = 10 replicas
```

The numbers **420/380 MiB are hypothetical to illustrate the arithmetic**, not JEP measurements or a guaranteed 40 MiB savings per service. **In practice, keep headroom** for bursts, rolling deployments, sidecars, network/native buffers, and CPU. A node may have enough memory for 10 replicas yet lack CPU or DB connections for 10 replicas. Increasing deployment density is only valid after **load testing and observing RSS/container OOMs, GC, CPU, and P99 latency** at the new density.

### 5.3. Two Deployment Strategies

| Strategy | When Appropriate | What to Check |
| --- | --- | --- |
| **Keep `-Xmx` and container limits**, bank extra headroom | Services sensitive to spikes/GC prioritizing safety | Live heap, GC pauses, failover, OOMs, and p99 under load |
| **Gradually reduce `-Xmx`/memory requests/limits** | Significant measured RSS drop and need to cut node costs | GC frequency, allocation peaks, native headroom, OOM kills, actual density |

Never treat "enabling compact headers" as a substitute for investigating memory leaks. An unbounded cache will still exhaust the heap—it will simply take **slightly longer** to hit the ceiling.

## 6. Reproducible Lab: Retaining Millions of Small Objects

To observe alignment effects clearly, write a program using **only standard Java**, without preview APIs. We store instances in an array so the JIT cannot eliminate all objects as non-escaping allocations.

Create `HeaderDensityLab.java`:

```java
public class HeaderDensityLab {
    record Pair(int left, int right) { }

    // Hold strong references after the allocation loop completes.
    private static volatile Object[] retained;

    public static void main(String[] args) throws Exception {
        int count = args.length == 0 ? 2_000_000 : Integer.parseInt(args[0]);
        if (count < 1) {
            throw new IllegalArgumentException("count must be positive");
        }

        Object[] items = new Object[count];
        long checksum = 0;
        for (int i = 0; i < count; i++) {
            Pair pair = new Pair(i, i + 1);
            items[i] = pair;
            checksum += pair.left();
        }
        retained = items;

        System.out.printf("count=%d, checksum=%d, pid=%d%n",
                count, checksum, ProcessHandle.current().pid());
        System.out.println("Objects are retained. Press Enter to exit.");
        System.in.read();

        // Keep data used; do not rely on System.gc() for measurement.
        System.out.println(((Pair) retained[count - 1]).right());
    }
}
```

`HeaderDensityLab` is neither a throughput benchmark nor a real-world application: it simply creates **an identical live set** to make inspecting shallow sizes, instance counts, heap occupancy, and JVM flags easy. The large array also consumes memory for references; the savings **of `Pair` objects alone** differ from the change across **the entire heap**.

### 6.1. Running Baseline Comparison on JDK 24

Compile:

```bash
javac --release 24 HeaderDensityLab.java
```

Start two processes **sequentially**, not concurrently if machine RAM is limited. In the first terminal:

```bash
# Baseline: JDK 24 compact headers off by default;
# no need to explicitly pass the locked experimental option.
java -Xms256m -Xmx256m HeaderDensityLab
```

After recording measurements and pressing Enter to stop, open another terminal:

```bash
# Treatment: JDK 24 experimental compact headers
java -Xms256m -Xmx256m -XX:+UnlockExperimentalVMOptions -XX:+UseCompactObjectHeaders HeaderDensityLab
```

Use **the exact same `.class` binary, JDK 24 build, heap, GC, input data, and environment**. Both processes must be measured at the same lifecycle point (after printing "Press Enter"), because measuring one during startup and the other after GC renders the comparison meaningless.

**Theoretical expectation** for 2 million `Pair(int,int)` objects, alignment, and compressed pointers per section 2's example:

```text
Old Pair: 2,000,000 × 24 bytes = 48,000,000 bytes
New Pair: 2,000,000 × 16 bytes = 32,000,000 bytes
Shallow instance savings ≈ 16,000,000 bytes (~15.3 MiB)
```

This is **not fixed program output** and **not a claim that a 256 MiB heap drops by 15.3 MiB RSS**. The reference array, other runtime objects, object alignment, and GC also contribute.

### 6.2. Running A/B on Current JDK (Java 27)

Java 27 enables compact headers **by default**, so the control flips:

```bash
javac --release 27 HeaderDensityLab.java

# JDK 27 default: compact headers on
java -Xms256m -Xmx256m HeaderDensityLab

# Same JDK 27, temporarily off for comparison/regression testing
java -Xms256m -Xmx256m -XX:-UseCompactObjectHeaders HeaderDensityLab
```

**`-XX:+UnlockExperimentalVMOptions` is unnecessary on JDK 27**, and `--enable-preview` is unnecessary on any version just to use COH. The opt-out flag is only temporary HotSpot support, **announced by Oracle for future deprecation and potential removal**. In JDK 27 CI, do not set the opt-out flag as a permanent default just because it was the Java 24 baseline.

### 6.3. Inspecting Class Histograms and JVM Flags

Because the program waits for input, open another terminal and run these **JDK tools** with the printed PID:

```bash
jcmd <PID> VM.flags
jcmd <PID> GC.heap_info
jcmd <PID> GC.class_histogram
```

Locate the instance count and total shallow bytes of `HeaderDensityLab$Pair` in the histogram (nested class names may use internal syntax). Compare **bytes/count** at equal counts; you can expect roughly 24 B → 16 B per `Pair` in the illustrative config. `GC.class_histogram` is a **diagnostic operation that can trigger safepoints or GC**, so use it only during testing; never invoke it repeatedly in production just to poll metrics.

Verify flags at process start or via a dedicated check invocation:

```bash
java -XX:+PrintFlagsFinal -version
```

Find `UseCompactObjectHeaders` in the output (on Linux/macOS pipe through `grep UseCompactObjectHeaders`; in PowerShell use `Select-String UseCompactObjectHeaders`). **Pass the exact same flags** as the workload if concluding whether a flag is on/off, and better yet read `jcmd <PID> VM.flags -all` from **the measured process itself**. Do not use `Runtime.totalMemory()-freeMemory()` alone to prove header byte savings: that measurement is heavily influenced by GC and heap ergonomics.

## 7. Controlled Performance Benchmarking

### 7.1. Two Distinct Types of Experiments

1. **Micro/memory-layout experiment:** confirms instance sizes, live object counts, heap used, and allocated bytes. `HeaderDensityLab` serves this role.
2. **Load test / production-like benchmark:** confirms **cache locality, throughput, CPU, GC, tail latency, and RSS/container density** under real workloads.

Do not extrapolate "16 MB fewer shallow bytes" into "16% higher throughput". To evaluate CPU/microbenchmarks, use **JMH** with a workload performing real reads/traversals, proper warmup, and dead-code elimination guards. When suitable OS tooling is available, you may capture **hardware counters** (LLC misses, cycles, instructions, memory bandwidth), though this is **optional** and you should not infer causation from a single counter.

### 7.2. Recommended A/B Procedure

| Element | Fairness Requirement |
| --- | --- |
| **JDK** | Same vendor/release/build/architecture **within each A/B pair**; toggle only `UseCompactObjectHeaders` |
| **Application** | Same artifact/JAR/dependencies, input data, record counts, and random seeds if used |
| **GC/heap** | Same collector, `-Xms`/`-Xmx`, object alignment, CPU quotas, and container limits |
| **JIT/warmup** | Sufficient warmup, identical measurement duration and iteration counts |
| **Control** | Separate A/B processes, alternating run order multiple times to avoid warm page-cache bias |
| **Metrics** | Live heap, allocated MB/s, GC events/pauses, throughput, p95/p99, CPU, RSS/PSS, container working set |
| **Reporting** | Medians/percentiles, cross-run variance, hardware/JDK/flags; never just one heap snapshot |

**GC logging example:**

```bash
# Add to both A and B; change only the filename and UseCompactObjectHeaders
java -Xms512m -Xmx512m -Xlog:gc*,safepoint=info:file=gc.log:time,uptime,level,tags -jar app.jar
```

Note that this command **illustrates enabling logging**; to test COH, add the appropriate flag for your JDK from section 1 and run the same test. On real JVMs you can use JFR to record GC/allocation events and analyze them in JDK Mission Control. **Do not** assume verbose full GC logging has zero overhead; evaluate logging configurations suited for production.

**Native Memory Tracking** (NMT) can help explain why heap improves without total memory dropping proportionally:

```bash
# NMT is a separate HotSpot option that must be enabled at JVM startup
java -XX:NativeMemoryTracking=summary -jar app.jar

# While the process is running:
jcmd <PID> VM.native_memory summary
```

NMT reports groups of **native allocations**; it does not replace **RSS/PSS** and does not report per-object Java shallow sizes. For containers, inspect cgroup/OS metrics and orchestrator resources under identical workloads/limits.

### 7.3. Experimental Pitfall: JDK 24 CDS Archives

Oracle JDK 24 release notes state that **CDS archives for compact headers are not pre-packaged in Oracle JDK 24 distributions**. Therefore, comparing JDK 24 startup with/without COH may actually compare **different CDS modes**, not just header layout.

When your goal is **isolating header layout impact** in short experiments, consider disabling CDS for **both** processes via `-Xshare:off` and documenting that condition. When your goal is **evaluating production startup**, use proper vendor-supported CDS archives/layouts (potentially generating archives in an isolated test JDK environment) and measure true startup paths. **Never overwrite CDS archives in a production JDK just to run a lab**.

This is a clear example of why **"same JDK version" does not guarantee a fair A/B test** if a flag implicitly alters another feature simultaneously.

## 8. Compatibility, Limits, and Operational Risks

### 8.1. Class Count Limit

Compact headers use a compressed class identifier inside the object header. The [Oracle GC Tuning Guide JDK 27](https://docs.oracle.com/en/java/javase/27/gctuning/other-considerations.html) documents a limit of **4 million distinct loaded classes** in compact mode. Most ordinary applications rarely approach this; however, agents, tooling, continuous dynamic class generation, polyglot runtimes, or multi-classloader platforms may need assessment. **Do not confuse this with a 4 million object limit**.

### 8.2. Synchronization, Identity Hash, and Layout-Reading Tools

COH changes how **header metadata is arranged**, without changing Java contracts:

- `System.identityHashCode(object)` and `Object.hashCode` continue following Java semantics; hash values do not imply a fixed byte offset in the object.
- `synchronized`/monitors, `wait`, and `notify` retain Java Memory Model semantics. **JEP 491 — virtual threads not pinning on monitors from JDK 24** is a separate change, not a prerequisite for COH.
- Tools relying on **internal offsets, unsafe object-header layouts**, SA/JVMTI, and native code assumptions may need updates. Never read `mark word`/klass pointers via hard-coded offsets, or use reflection/`Unsafe` to mutate headers.

COH is not used via `import` or a dedicated Java API; ordinary Java source needs no modification. If a library depends on internal object layout, retest it on the specific JDK.

### 8.3. Garbage Collectors, Pointer Flags, and AOT/CDS

- **GC:** compatibility with G1, Parallel, ZGC, or other collectors **depends on release/build**. Do not copy Java 24 experimental warnings directly to JDK 27. Run `java -XX:+PrintFlagsFinal -version` and load-test on the actual collector/flags.
- **Compressed class pointers:** `-XX:+UseCompressedClassPointers` was deprecated in Java 25 and is **obsolete in Java 27**; JDK 27 always compresses class pointers inside Java objects. **Do not** suggest using this flag to toggle compact headers; use `UseCompactObjectHeaders` while supported by the JDK.
- **CDS/AOT:** CDS archives depend on header layout; JEP 483 class-loading/linking caches can also carry version/config constraints. Whenever changing JDKs or header layouts, regenerate/verify matching artifacts rather than blindly reusing old caches/archives.
- **Other VMs:** HotSpot-specific flags may not exist on OpenJ9 or other runtimes. Verify vendor/VM details in the target environment.

### 8.4. Sensible Rollout Path from Java 24 to 27

| Situation | Decision to Consider |
| --- | --- |
| Application currently on **JDK 24** wanting historical impact data | A/B with `UnlockExperimentalVMOptions + UseCompactObjectHeaders`, archive results, and do not treat JDK 24 as a long-term production target |
| Application running **JDK 25/26** | Optionally enable the product flag after benchmarking across relevant GCs and critical code paths |
| Currently **upgrading to JDK 27** | **Compact is default**; test the rollout. If clear regressions arise needing isolation, temporarily A/B with `-XX:-UseCompactObjectHeaders`; do not keep this workaround indefinitely without a plan |
| Small-object-heavy apps under RAM/GC pressure | Prioritize measuring heap histograms, live set, allocations, and RSS; usually strong candidates |
| Apps dominated by CPU arithmetic, native buffers, or large arrays | Header savings may be minor; prioritize optimizing the true bottleneck |
| Systems generating millions of dynamic classes or relying on VM layout | Validate class ID limits and native/profiling tool compatibility before rollout |

**Especially for JDK 27:** Oracle release notes also announce G1 becoming the default GC across environments (JEP 523). If upgrading **across JDK releases**, differences between Java 24 and Java 27 cannot be attributed solely to JEP 534: many GC, JIT, runtime, and library changes occur too. To measure **COH's isolated impact**, run **A/B within JDK 27 itself** rather than comparing Java 24 vs. Java 27 wholesale.

## 9. Analysis Exercises: Three Different Systems

### 9.1. Service A — Domain Entity Cache

A service retains **5 million small objects** in maps/graphs and has high live-set heap usage. Histograms show many classes around 16–32 B per object. You should:

1. Measure total shallow bytes/counts across the largest class groups.
2. Use JOL or same-JDK A/B measurements to determine **which classes save 0 B and which save 8 B**.
3. Measure GC CPU, allocated bytes/sec, latency under load, and container RSS.
4. If gains are steady, consider retaining heap limits as headroom first before reducing memory requests.

### 9.2. Service B — Video/Binary Processing

An application retains many large `byte[]` arrays, `DirectByteBuffer`s, or `MemorySegment`s. Despite high request rates, payload is mainly raw data. COH may shrink **wrapper objects** yet leave payload bytes virtually untouched. Evaluate ROI before cutting memory limits; **never** extrapolate from object-dense benchmarks to native/binary workloads.

### 9.3. Service C — P99-Sensitive Backend

An API whose p99 response time is database-bound sees heap drop 10% under COH while p99 stays flat. That is **not a failure** if the initial goal was RAM savings or deployment density; nor is it grounds to claim "COH boosts throughput". If choosing to increase replicas/node, re-test concurrency, CPU, network, and connection pools; never exceed downstream capacity.

## 10. Evaluation and Operational Rollout Checklist

1. **Confirm exact version:** JDK 24 experimental, 25/26 opt-in product, JDK 27 **default on**. Do not use `--enable-preview` for COH.
2. **Read object layouts:** distinguish 12/16-byte legacy headers, 8-byte compact headers, array length, instance fields, and 8-byte alignment.
3. **Pick representative workloads:** object-dense vs. arrays/off-heap, long-lived vs. short-lived; ensure benchmarks prevent JIT allocation elimination.
4. **Measure on the same JDK:** toggle only the header flag; hold GC/heap/container limits and other JVM options fixed.
5. **Verify shallow sizes:** use JOL/histograms and sum properly instead of `4 B × object count`.
6. **Measure memory across layers:** live heap, allocation rate, GC, RSS/PSS/container working set, native memory, and OOM events.
7. **Verify locality with evidence:** check throughput/CPU/hardware counters on memory-bound workloads; do not infer cache misses directly from header size.
8. **Evaluate real deployment density:** reserve headroom for peaks, sidecars, CPU, and downstream services; roll out incrementally.
9. **Audit compatibility:** generated classes, native tooling, layout/identity assumptions, collectors, and CDS/AOT caches; test on the exact JDK build/vendor.
10. **Respect newer JDK roadmaps:** on Java 27 no enabling flag is needed; use the opt-out flag only temporarily for regression testing given Oracle's deprecation/removal plans.

## 11. Official References by Version

1. [OpenJDK — JEP 450: Compact Object Headers (Experimental)](https://openjdk.org/jeps/450): 64-bit header design and **JDK 24 experimental** status.
2. [Oracle JDK 24 — Significant Changes](https://docs.oracle.com/en/java/javase/24/migrate/significant-changes-jdk-24.html) and [Oracle JDK 24 Release Notes](https://www.oracle.com/java/technologies/javase/24-relnote-issues.html): experimental flags, header sizes, and JDK 24 CDS archive notes.
3. [OpenJDK — JEP 519: Compact Object Headers](https://openjdk.org/jeps/519): **product feature as of JDK 25**; opt-in without experimental unlock.
4. [Oracle Java 25 — GC Tuning: Compact Object Headers](https://docs.oracle.com/en/java/javase/25/gctuning/other-considerations.html) and [Oracle `java` manual JDK 26](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html): enabling the product flag and class limits.
5. [OpenJDK — JEP 534: Compact Object Headers by Default](https://openjdk.org/jeps/534): **enabled by default on JDK 27**.
6. [Oracle JDK 27 Release Notes](https://www.oracle.com/java/technologies/javase/27-relnote-issues.html): `UseCompactObjectHeaders` enabled by default, opt-out scheduled for future deprecation, `UseCompressedClassPointers` obsolete.
7. [Oracle JDK 27 — GC Tuning: Other Considerations](https://docs.oracle.com/en/java/javase/27/gctuning/other-considerations.html): compact headers and the **4 million loaded classes** limit.
8. [Inside Java — JDK 27 Runtime Updates](https://inside.java/2026/09/12/jdk-27-runtime-updates/) and [Performance Improvements in JDK 27](https://inside.java/2026/09/28/performance-update-jdk27/): evaluating memory/GC/CPU and interpreting benchmarks.
9. [OpenJDK — JEP 491: Synchronize Virtual Threads without Pinning](https://openjdk.org/jeps/491) and [JEP 483: Ahead-of-Time Class Loading & Linking](https://openjdk.org/jeps/483): two separate Java 24 improvements, **not** identical to Compact Object Headers.
