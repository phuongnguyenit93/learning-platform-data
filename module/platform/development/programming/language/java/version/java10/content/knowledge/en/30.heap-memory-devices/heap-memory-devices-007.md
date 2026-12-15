# Relationship Between `-Xms`, `-Xmx`, and the Collector When Placing the Java Heap on an Alternative Memory Device (Java 10+)

## 1. Problem: does moving the Java object heap to another memory remove heap limits?

In a conventional Java application, the JVM allocates the **Java object heap** on memory provided by the operating system, typically associated with DRAM. Certain specialized servers have **alternative memory devices** (for example, non-volatile memory devices such as NV-DIMMs exposed by the operating system as a filesystem supporting direct mapping). With HotSpot, the following option allows attempting to place the **object heap** on such a device:

```bash
java -XX:AllocateHeapAt=/mnt/pmem/heap \
     -Xms1g -Xmx4g \
     -XX:+UseG1GC \
     -jar app.jar
```

This command is only a **configuration template to understand the mechanism**. The `/mnt/pmem/heap` path, JAR, hardware, filesystem, and permissions must all be replaced with an environment that **genuinely supports it**. Do not run the command on a regular directory and conclude PMEM/NV-DIMM is being used.

**Main question:** when changing the object heap's allocation location using `-XX:AllocateHeapAt`, do the `-Xms`, `-Xmx` limits and garbage collector selection continue to have meaning?

**Answer:** Yes. Current Oracle Java SE 25 and 27 documentation still describes `-XX:AllocateHeapAt` and confirms that heap options such as `-Xmx`, `-Xms`, and **garbage collection**-related options continue operating as before. The memory-placement flag **does not replace** heap sizing flags and **does not disable GC**.

Three conceptually independent groups of responsibilities:

1. **`-XX:AllocateHeapAt`:** specifies **where** HotSpot attempts to place the Java object heap via memory mapping.
2. **`-Xms` and `-Xmx`:** specify the **initial/minimum heap** and the **maximum heap limit**.
3. **Garbage collector (GC):** determines **how to identify, reclaim, and organize Java objects** in the heap, with differing throughput, latency, and footprint characteristics.

**Do not confuse placement with capacity:** placing the heap on another device does not automatically raise `-Xmx4g` to the device's capacity, and having a 1 TiB device does not mean the JVM can use all 1 TiB if `-Xmx4g` is configured.

## 2. Java 10 origins and still-valid knowledge scope

The **Heap Allocation on Alternative Memory Devices** feature was introduced with **OpenJDK JEP 316** in Java 10. Its goal is to leverage a type of memory device that can be mapped into a process's address space like DRAM **without requiring changes to Java application code**.

**This is a HotSpot VM capability**, not Java 10 language syntax or a `ByteBuffer` API called directly by applications. On current JDKs, Oracle still documents `-XX:AllocateHeapAt` under *Advanced Runtime Options*; therefore, this lesson presents only understandings and options that still apply, without instructing use of removed collectors or legacy GC flags.

However, distinguish:

- **The flag remains documented** does not mean every JDK, OS, CPU architecture, and filesystem supports every deployment case.
- **Conventional storage devices** such as SSDs, hard disks, or NFS are not by default alternative memory devices meeting mapping requirements.
- A feature originating in Java 10 does not have to run on **JDK 10 whose regular update cycle has ended**. Use a still-supported JDK/HotSpot version and verify on the actual runtime platform.

This lesson focuses on the **relationship with heap sizing and GC**, rather than vendor-specific NVDIMM hardware configuration details.

## 3. The object heap is not all JVM memory

A Java process uses multiple memory areas:

```text
HotSpot Process
 |
 +-- Java object heap                   <-- location selectable via AllocateHeapAt
 |    +-- Java objects / arrays
 |    +-- Regions or generations managed by GC
 |
 +-- Metaspace / class metadata         <-- does not automatically move with object heap
 +-- Code cache / JIT-compiled code     <-- does not automatically move with object heap
 +-- Thread stacks                      <-- does not automatically move with object heap
 +-- GC/native bookkeeping              <-- may remain in other memory
 +-- Direct buffers / JNI / libc        <-- does not automatically move with object heap
 +-- OS page tables and other resources
```

Per Oracle documentation, when using `-XX:AllocateHeapAt`, **other memory structures** such as code heap, metaspace, and thread stacks **remain in DRAM**, rather than automatically migrating alongside the Java object heap.

This leads to three notes:

- Even if the heap is placed on a high-capacity device, **DRAM is still required** for other components.
- `-Xmx` is **not** a limit on total process memory/RSS.
- Increasing heap capacity **does not automatically** resolve native memory exhaustion, excessive thread counts, or OOMKills in containers.

**Do not assume non-volatile memory persists Java objects:** the Java heap remains a runtime-managed region with GC and process lifetime semantics. `AllocateHeapAt` does not turn the object graph into a database or a store recoverable after restart.

## 4. What does `-XX:AllocateHeapAt` actually do?

Current HotSpot syntax:

```text
-XX:AllocateHeapAt=path
```

This option specifies a **path on a filesystem exposed by the operating system for a memory device**. The JVM uses **memory mapping** to place the object heap region on that device.

Oracle states that suitable devices must have **DRAM-like semantics**, including **atomic operations**, so the Java object heap can reside there without requiring application code modifications.

Some filesystems support **direct access (DAX)** so memory-mapped memory maps directly to device memory rather than passing through the conventional page cache. This is a property of **platform + device + filesystem + mount configuration**, not something automatically present merely because a path exists.

**Accurate distinction:**

| Technology/entity | Enough to conclude the object heap runs on alternative memory? |
| --- | --- |
| NV-DIMM / device with appropriate memory semantics, OS exposing matching mapping | **Possibly**, after configuration and verification |
| DAX filesystem mounted and permitting suitable mapping | **Possibly**, depending on JDK/OS/device |
| A directory in `/tmp` | **No**; path names do not prove memory type |
| Conventional SSD/HDD | **No**; block storage does not become RAM with atomic semantics |
| `java.nio.MappedByteBuffer` in app code | **No**; separate file-mapping API, does not move the object heap |
| Larger `-Xmx` | **No**; raising the size limit does not change heap placement |
| Sufficient host DRAM | **No**; that is capacity, not a placement directive |

**The path in the example is symbolic only**. Before real testing, operations should verify filesystem/PMEM standards per vendor, check access permissions and JDK support, and avoid running arbitrary write/mapping experiments on a filesystem holding important data.

## 5. `-Xms`: minimum bound and initial size of the Java heap

Option:

```bash
java -Xms1g -jar app.jar
```

`-Xms` sets the **initial/minimum Java heap** size under the HotSpot launcher contract. Many guides explain simply that "the heap starts at 1 GiB"; that is helpful shorthand, though it must be distinguished from **all physical pages having been touched and actually allocated**.

Example when running with a heap on an alternative memory device:

```bash
java -XX:AllocateHeapAt=/mnt/pmem/heap \
     -Xms1g -Xmx4g \
     -jar app.jar
```

**Meaning:**

- The JVM's object heap is requested to be placed at a suitable alternative-memory path.
- `-Xms1g` sets the initial/minimum heap level.
- `-Xmx4g` sets the maximum heap limit.
- As load fluctuates, GC/HotSpot may **adjust the committed or used portion of the heap** within allowed policy bounds, depending on collector and other flags.

`-Xms` **does not** mean the application has already created Java objects occupying 1 GiB. `MemoryUsage.getUsed()` may be only a few MiB right after startup.

An important device consideration: a larger `-Xms` can increase commit/touch demand and initialization time; **actual cost depends on how HotSpot, the OS, and the device map/commit**. There is no guarantee startup will be faster simply by increasing Xms.

## 6. `-Xmx`: heap ceiling, not actual used capacity

Option:

```bash
java -Xmx4g -jar app.jar
```

`-Xmx` (equivalent to `-XX:MaxHeapSize`) sets the **maximum heap**. It caps the Java object heap regardless of whether that region sits on DRAM or a supported alternative memory device.

With:

```bash
java -XX:AllocateHeapAt=/mnt/pmem/heap \
     -Xms1g -Xmx4g \
     -jar app.jar
```

things that **do not** happen merely because `AllocateHeapAt` is present:

- `-Xmx` does not automatically expand to the entire NV-DIMM capacity.
- Cgroup/container memory limits (if present) do not automatically vanish.
- The JVM does not ignore `OutOfMemoryError` conditions.
- A GC is not allowed to allocate Java objects past the heap ceiling just because storage still has room.
- Metaspace, code cache, and thread stacks are not automatically counted **inside** the 4 GiB object heap.

**Measurement warning:** `-Xmx4g` is the configured level; when observed via `Runtime.maxMemory()` or `MemoryMXBean`, effective bytes may differ slightly due to the collector, alignment, heap regions, and how the API reports values. Configuring the ceiling is not a promise that an API measurement equals literally 4 GiB in every HotSpot build.

If the device lacks space or mapping/commit fails, the JVM may fail to start or encounter allocation errors later. Setting a high `-Xmx` **does not create device capacity**.

## 7. The `-Xms` and `-Xmx` relationship does not change when changing heap placement

A simple decision table:

| Configuration | Heap sizing contract | Meaning when using `AllocateHeapAt` |
| --- | --- | --- |
| Neither `-Xms` nor `-Xmx` given | VM picks values via ergonomics, environment, and GC | Still must calculate heap and check device capacity |
| `-Xms1g -Xmx4g` | Initial/minimum ~1 GiB, maximum ~4 GiB | Places the Java heap within that range at the specified location |
| `-Xms4g -Xmx4g` | Heap configured with equal initial and maximum | Reduces automatic shrink/expand flexibility; does not force Java data to consume all 4 GiB |
| `-Xms5g -Xmx4g` | Initial exceeds maximum | **Invalid configuration**; JVM cannot satisfy it |
| `-Xms1g` without `-Xmx` | Explicit minimum/initial, VM-chosen ceiling | Do not assume maximum = initial |
| Only `-Xmx4g` | Explicit maximum; VM-chosen initial | Do not assume initial equals 4 GiB |

In practice, the heap requires:

```text
initial/minimum <= maximum
```

If initial exceeds maximum, HotSpot typically **fails to start**; it does not pull capacity from PMEM and permit a heap beyond the limit.

### Why sometimes set `-Xms` equal to `-Xmx`?

This can help certain workloads keep heap size steady and reduce resize churn from growth/shrink. However, it can:

- Increase memory/commit requirements at startup.
- Lengthen startup if many heap pages are pre-touched.
- Waste elasticity for an application that rarely needs a large heap.
- Make mapping/initialization on an alternative device more sensitive to device capacity and performance.

**There is no rule requiring "`Xms=Xmx` when using `AllocateHeapAt`".** Oracle docs state heap options continue operating as before; choosing equal or distinct values must be based on workload, GC, and device conditions.

## 8. GC manages the object heap as before

GC is the component deciding **when to collect**, **which objects are alive**, and **how to reclaim/reorganize the heap**. The `AllocateHeapAt` option changes where the **object heap region** is placed, rather than forcing the application to manually `free()` Java objects.

Example:

```java
byte[] payload = new byte[1024 * 1024];
payload[0] = 42;
```

This is an illustrative snippet inside a method. When `payload` and all other references to the array are no longer used, the collector handles it according to GC policy; the application does not get a `free(payload)` API because the heap resides on NV-DIMM.

Oracle Java SE 25/27 documentation states that **GC-related flags continue working as before** in the alternative heap model. This means collector selection and GC goals remain meaningful, for example:

```bash
java -Xms1g -Xmx4g \
     -XX:+UseG1GC \
     -XX:MaxGCPauseMillis=200 \
     -jar app.jar
```

When adding `-XX:AllocateHeapAt=/mnt/pmem/heap` on a supporting JVM, the meaning of **heap bounds** and **GC goals** does not turn into a persistent storage or file-management mechanism.

**However, do not infer that every collector/VM/OS supports every alternative heap configuration.** Platforms may have constraints on page mapping, address structures, and specific GC modes; verify compatibility on the **exact JDK build/GC + hardware**. "GC flags continue to work" does not mean latency or throughput matches DRAM.

## 9. Choose a collector by application goals, not device name

Current collectors in HotSpot:

| Collector | Typical flag | Primary optimization target | Notes in the alternative heap context |
| --- | --- | --- | --- |
| **G1** | `-XX:+UseG1GC` | Balance throughput and pause goal | Measure pauses, region sizing, concurrent work when accessing the device |
| **Parallel GC** | `-XX:+UseParallelGC` | Throughput with parallel stop-the-world phases | Scan/copy speed may be sensitive to device bandwidth and latency |
| **Serial GC** | `-XX:+UseSerialGC` | Simplicity, low footprint for fitting workloads | Not suitable by default for very large heaps |
| **ZGC** | `-XX:+UseZGC` on supported releases | Low latency, concurrent GC | Verify support and mapping requirements of GC/JDK version; **do not assume** compatibility with every memory device |
| **Shenandoah** | `-XX:+UseShenandoahGC` on supported releases | Pause reduction via concurrent work | Not present in every distribution; verify support |

**Warning:** this table is a **guide to selecting collectors in modern HotSpot**, **not a proof that every collector can use `AllocateHeapAt` on all hardware**. If a VM rejects a collector flag or a combination fails, use a vendor-supported collector/VM/hardware combination.

GCs already removed from newer JDKs **must not be included in recommended configurations**. Also avoid picking a collector merely because an old Java 10 tutorial used a different collector.

### How far does "the collector works as before" go?

- Java objects remain GC-managed.
- Heap size flags and GC flags retain their normal roles.
- Application code needs no modifications to free objects.
- GC still performs marking, evacuation, compaction, etc., as suited to the algorithm.

**Not guaranteed:**

- Unchanged pause times.
- Unchanged GC throughput.
- Every allocation path touching only alternative memory.
- Zero DRAM usage.
- Every collector sharing the same support matrix and minimum heap.
- Freedom from device capacity, mapping, or alignment failures.

These are vital boundaries when deploying to production.

## 10. Memory bandwidth, latency, and impact on GC

Placing the heap on non-DRAM memory can expand capacity, yet **access latency and device bandwidth** may differ from DRAM. GC also reads/writes objects and related metadata, so hardware differences can affect:

- Allocation throughput.
- Speed of copying/evacuating live objects.
- Time to mark/scan the object heap.
- Concurrent GC CPU/bandwidth pressure.
- Pause latency and request tail latency.
- Ability to keep application threads running while concurrent GC operates.
- Native DRAM demand for metaspace, JIT, and other VM data.

**Do not promise "heap on PMEM is always faster"**; the original motivation mainly opens a **capacity/cost/topology** option for devices with suitable memory semantics. Performance must be verified on real hardware and workloads.

Example benchmark design:

```text
Config A: HotSpot + G1 + DRAM heap
Config B: same HotSpot + G1 + AllocateHeapAt to supported device

Keep identical:
  - Java version and GC flags
  - -Xms, -Xmx
  - CPU, NUMA policy, container limits
  - workload, live data volume, allocation rate
  - warmup conditions, iteration counts, measured metrics

Compare:
  - throughput and p95/p99 latency
  - GC pause/event counts
  - allocation rate and promoted bytes
  - device memory pressure/capacity
  - DRAM and native memory footprint
```

If you change both the GC and heap placement in the same experiment, it is very hard to identify what caused any performance difference.

## 11. Off-heap DRAM areas still require budgeting

Suppose an alternative device has 256 GiB capacity and you configure:

```bash
java -XX:AllocateHeapAt=/mnt/pmem/heap \
     -Xms32g -Xmx128g \
     -jar app.jar
```

Do not infer that such a JVM needs only negligible DRAM. Even though the object heap may be placed on the device, **metaspace, code heap, and thread stacks** remain in DRAM per documentation, alongside other VM and native resources.

Potential risks include:

- Thousands of threads increasing total stack demand.
- Numerous classloaders/dynamic proxies generating class metadata.
- Frameworks or native libraries using direct buffers/Unsafe/JNI off-heap.
- Heap dumps or profiling adding filesystem/memory pressure.
- OS page tables and file mappings consuming resources.
- The JVM needing native memory to organize the collector and runtime regions.

**The `-Xmx` limit is not a fence around total RSS.** If a container/pod enforces a memory limit, total memory charged to the cgroup also depends on kernel memory accounting and device mapping mechanics. Do not assume "heap on PMEM will be excluded from cgroup memory limits".

Capacity planning aims to determine **both memory device and DRAM/native budgets**, rather than simply acquiring/provisioning a large device and raising `-Xmx`.

## 12. Differences between reserved, committed, used, and maximum heap

A common source of confusion when debugging `-Xms/-Xmx` is lumping every memory figure into one.

| Term | Meaning |
| --- | --- |
| **Reserved virtual address space** | Address space set aside so mappings/heap can expand |
| **Committed heap** | Portion of the heap made available by the VM for allocation per its memory accounting contract |
| **Used heap** | Portion of the heap actually holding object data as measured by the JVM |
| **Maximum heap** | Heap ceiling determined by the JVM/GC from flags and other limits |
| **Physical/device memory used** | Actual state on the OS/device, which can differ from committed or mapped byte counts |

In Java:

```java
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;

MemoryUsage heap =
        ManagementFactory.getMemoryMXBean().getHeapMemoryUsage();

long initialBytes = heap.getInit();
long usedBytes = heap.getUsed();
long committedBytes = heap.getCommitted();
long maximumBytes = heap.getMax();
```

These are illustrative statements **inside a method**, not a standalone Java file.

**Note:** `getInit()` and `getMax()` can return `-1` if a field is undefined per the `MemoryUsage` contract. On typical HotSpot they report valid values, yet general telemetry code must handle the "undefined" case rather than assuming every JVM returns positive numbers.

**What these APIs do NOT say:** `getMax()` or `getCommitted()` **does not reveal whether the object heap resides on NV-DIMM/DAX or DRAM**. They describe memory size/management, not hardware placement evidence.

## 13. Why does `-Xmx128m` sometimes not show exactly 128 MiB in the Java API?

On **Azul Zulu OpenJDK 24.0.2, HotSpot Windows x64**, three collectors were tested **on regular memory** with the same flags:

```bash
java -Xms32m -Xmx128m -XX:+UseG1GC -XshowSettings:vm -version

java -Xms32m -Xmx128m -XX:+UseParallelGC -XshowSettings:vm -version

java -Xms32m -Xmx128m -XX:+UseSerialGC -XshowSettings:vm -version
```

`-XshowSettings:vm` in all three cases **reported**:

```text
Min. Heap Size: 32.00M
Max. Heap Size: 128.00M
```

However, a check using `MemoryMXBean.getHeapMemoryUsage()` with the same flags yielded:

| Collector | `getInit()` in MiB | `getMax()` in MiB (integer division) |
| --- | ---: | ---: |
| G1 | 32 | 128 |
| Parallel | 32 | 114 |
| Serial | 32 | 123 |

This does not mean `-Xmx` was ignored. Collectors differ in how they organize young/old generations, survivor spaces, regions reported through `MemoryUsage`, and rounding. The **effective maximum reported by the Java API** may not match the exact byte count of the command-line flag across every collector.

**Lesson:** when diagnosing:

- Read the **configured JVM flags** (`-Xms/-Xmx`).
- Read the **heap levels chosen by the VM** (`-XshowSettings:vm`, `-XX:+PrintFlagsFinal`).
- Read the **actual heap reported by the API** (`MemoryMXBean`, `Runtime.maxMemory()`).
- Identify the **active collector**, as some figures reflect how the collector partitions the heap.

Do not take a discrepancy of a few MiB between the API and `-Xmx` as proof that `AllocateHeapAt` failed. The numbers above were measured **without an alternative-memory device**, so they **only verify the semantics and observability of sizing/GC flags**, not placement.

## 14. Complete Java 17+ program: checking heap and collector

This lesson provides a Java program using only standard management APIs to **inspect the heap and GC selected by the JVM**. It **does not require an NV-DIMM** to compile/run, because heap placement is a HotSpot startup configuration.

Create the file `AlternativeHeapLimitsProbe.java`:

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.management.MemoryUsage;
import java.util.List;

public class AlternativeHeapLimitsProbe {

    static long mib(long bytes) {
        return bytes / (1024L * 1024L);
    }

    public static void main(String[] args) {
        MemoryUsage heap =
                ManagementFactory.getMemoryMXBean()
                        .getHeapMemoryUsage();

        List<String> collectors =
                ManagementFactory.getGarbageCollectorMXBeans()
                        .stream()
                        .map(GarbageCollectorMXBean::getName)
                        .sorted()
                        .toList();

        System.out.println(
                "initialHeapMiB=" + mib(heap.getInit()));
        System.out.println(
                "maximumHeapMiB=" + mib(heap.getMax()));

        System.out.println(
                "usedWithinCommitted="
                        + (heap.getUsed() <= heap.getCommitted()));

        System.out.println(
                "committedWithinMax="
                        + (heap.getCommitted() <= heap.getMax()));

        System.out.println(
                "hasCollector=" + !collectors.isEmpty());
        System.out.println(
                "collectors=" + collectors);

        if (heap.getInit() <= 0
                || heap.getMax() < heap.getInit()
                || heap.getUsed() < 0
                || heap.getUsed() > heap.getCommitted()
                || heap.getCommitted() > heap.getMax()
                || collectors.isEmpty()) {
            throw new AssertionError(
                    "Heap/GC state is inconsistent");
        }

        System.out.println("tests=PASS");
    }
}
```

Compile with JDK 17 or newer:

```bash
javac --release 17 AlternativeHeapLimitsProbe.java
```

Run on **regular memory** first:

```bash
java -Xms32m -Xmx128m \
     -XX:+UseG1GC \
     AlternativeHeapLimitsProbe
```

Verified output on **Azul Zulu OpenJDK 24.0.2 / HotSpot Windows x64**:

```text
initialHeapMiB=32
maximumHeapMiB=128
usedWithinCommitted=true
committedWithinMax=true
hasCollector=true
collectors=[G1 Concurrent GC, G1 Old Generation, G1 Young Generation]
tests=PASS
```

**How to read it:**

1. `initialHeapMiB=32`: matches the configured initial heap in this specific case.
2. `maximumHeapMiB=128`: G1 reports an effective max heap of 128 MiB in this run.
3. `usedWithinCommitted=true`: used heap does not exceed committed.
4. `committedWithinMax=true`: committed heap does not exceed the effective maximum reported by the collector.
5. `hasCollector=true`: the JVM has collectors reported via the management API.
6. `collectors=[...]`: confirms the GC components announced by this HotSpot; names may differ on other JDKs.
7. `tests=PASS` appears only when all heap state invariants hold.

With Parallel/Serial GC, the program may print different collector names and max heap values; **do not hardcode G1 output as expected across all VMs**. This program uses **Java 17** APIs and has no external libraries.

**Important:** `AlternativeHeapLimitsProbe` **has no way from these APIs to confirm the heap resides on alternative memory**. External observation from HotSpot/OS and filesystem/device verification are required.

## 15. How to test `-XX:AllocateHeapAt` on a real platform?

Once operations confirms there is a **device + filesystem supporting mapping**, proper permissions, and a HotSpot build supporting the flag, the test command is:

```bash
java -XX:AllocateHeapAt=/mnt/pmem/heap \
     -Xms1g -Xmx4g \
     -XX:+UseG1GC \
     -Xlog:gc*=info \
     AlternativeHeapLimitsProbe
```

This is only an **illustrative deployment command, not an experimental test result from this lesson**. Success also depends on:

- The path being a suitable filesystem/device region, not an arbitrary directory.
- The OS being able to memory-map and the device supporting atomic/memory semantics.
- Sufficient space, mapping space, and access permissions per configuration.
- The flag being supported by the HotSpot/OS build.
- The chosen collector and heap organization being compatible with the mapping mechanism.
- Other flags (NUMA, large pages, JIT, modules, GC) not conflicting.

**Do not assume the JVM will fall back to DRAM if mapping fails.** With an explicitly requested placement option, **check exit codes and logs**; the JVM may refuse to start or encounter allocation errors. If the application needs a business-level fallback mechanism, build a controlled launch/deployment strategy rather than assuming behavior.

### Should you use `-Xms4g -Xmx4g` immediately when testing?

Not necessarily. If the device/FS has not been verified for capacity/commit, setting a large initial size can make a test resource-heavy or prevent startup. Start with sizing appropriate to test rules, then scale up with control. Do not let a copy-pasted example replace production capacity planning.

## 16. How to see the actually selected GC and GC logs

Basic diagnostic command:

```bash
java -Xms32m -Xmx128m \
     -XX:+UseG1GC \
     -Xlog:gc*=info \
     AlternativeHeapLimitsProbe
```

GC log lines may record information such as:

```text
[info][gc] Using G1
[info][gc,init] Heap Initial Capacity: ...
[info][gc,init] Heap Max Capacity: ...
```

This is an **example log shape**, not fixed output across every JDK; exact contents depend on collector and version. When the JVM prints specific levels, parse by tag/level rather than hardcoding exact English sentences.

Additional useful HotSpot options:

```bash
java -Xms32m -Xmx128m \
     -XX:+PrintFlagsFinal \
     -version
```

Look for flags:

```text
InitialHeapSize
MinHeapSize
MaxHeapSize
AllocateHeapAt
UseG1GC
UseParallelGC
UseSerialGC
```

Verified on JDK 24: `AllocateHeapAt` still appears in `-XX:+PrintFlagsFinal`. That **confirms the flag is present in the tested HotSpot build**, **not** that an NV-DIMM/DAX device is available.

To specifically diagnose mapping location, combine:

- HotSpot startup errors/logs when using the flag.
- Mount/device information from the operating system.
- Process memory mappings via suitable OS tools.
- Device/NUMA metrics when available.
- Observability markers established by the platform team.

**Do not rely solely on `Runtime.maxMemory()` or the GC name in logs** to conclude where the heap resides.

## 17. How does `-XX:+AlwaysPreTouch` interact?

`-XX:+AlwaysPreTouch` is a current HotSpot option instructing the JVM to **pre-touch heap pages** per memory initialization policy so pages become ready for the application.

```bash
java -Xms1g -Xmx4g \
     -XX:+AlwaysPreTouch \
     -jar app.jar
```

When considering pairing it with alternative memory:

- Startup cost may increase from pre-touching many heap pages.
- Pre-touching can expose device capacity/latency issues earlier.
- Impact varies by page count, GC, page size, OS, and device.
- It does not mean the Java heap already holds 1 GiB of application object data.
- It does not replace measuring memory mappings or checking GC behavior.

**Do not enable pre-touch by default just to "make `AllocateHeapAt` run faster".** It is a trade-off that must be benchmarked against startup time, footprint, and real request latency.

## 18. Small heap, large heap, and different GCs: measure before deciding

Choosing `-Xms/-Xmx` requires considering the application's live set, object allocation rate, and GC strategy.

### Live set and allocation rate

- **Live set**: the set of objects still alive after GC that cannot be reclaimed immediately.
- **Allocation rate**: new objects/bytes created per unit of time.
- **GC headroom**: remaining capacity needed for the collector to work efficiently, handle evacuation, allocation bursts, and algorithm-specific overhead.

If `-Xmx` sits right next to the live set with no headroom, GC can spend tremendous effort or even hit OOME, even while the alternative-memory device still has hundreds of GiB free. **Upgrading device capacity does not change `-Xmx`**, so the problem still occurs.

Conversely, setting `-Xmx` enormously larger than the live set merely because a large device exists can inflate footprint/mappings and alter GC decisions. There is no single optimal ratio for all applications.

### Two collector selection policy examples

**Throughput target** (only an option to benchmark):

```bash
java -Xms2g -Xmx8g \
     -XX:+UseParallelGC \
     -jar app.jar
```

**Balanced pause/latency target** (only an option to benchmark):

```bash
java -Xms2g -Xmx8g \
     -XX:+UseG1GC \
     -XX:MaxGCPauseMillis=200 \
     -jar app.jar
```

When attaching `-XX:AllocateHeapAt=...` to each configuration, verify that the collector and device combo is actually supported before inferring outcomes. Do not treat `MaxGCPauseMillis=200` as an **absolute guarantee** of pauses under 200 ms; it is a guiding goal for supporting collectors.

## 19. Common misconceptions

| Misconception | Why it is wrong | Right approach |
| --- | --- | --- |
| "`AllocateHeapAt` automatically raises `-Xmx` to the device size." | It selects where the heap is placed, not its maximum | Configure `-Xmx` separately, measure capacity |
| "Heap on PMEM means `-Xms` is unnecessary." | Initial/minimum heap is still governed by JVM/sizing flags | Choose Xms for startup/workload |
| "Heap on PMEM automatically disables GC." | GC still manages Java objects | Verify GC and logs per JDK |
| "With NV-DIMM, `-Xmx` needs no ceiling." | Devices have capacity and GC has headroom requirements | Capacity planning and clear limits |
| "`-Xmx` equals process RSS." | RSS includes many off-heap regions | Observe heap + native + OS memory |
| "`-Xms4g` means the app uses 4 GiB of objects." | Initial/committed differs from used | Use MemoryMXBean, GC logs |
| "Different GCs report the exact same max heap bytes." | Layouts/survivors/rounding differ | Distinguish flag from API value |
| "Every GC works with every alternative-memory filesystem." | Support depends on JDK/OS/collector/device | Test the real combination |
| "`MaxGCPauseMillis=200` is a hard SLA." | It is a GC target, not a hard bound | Measure p95/p99 pauses |
| "Picking an ordinary directory gives DAX/NV-DIMM." | A path does not prove memory semantics | Verify device/mount |
| "Mapped file means Java objects are persisted." | GC/VM heap is not a persistent object database | Use genuine durable storage |
| "Just printing `Runtime.maxMemory` proves the heap is on PMEM." | The API only reports heap level, not placement | Pair OS mappings/VM logs |
| "Native/metaspace regions all move to PMEM too." | Oracle states those regions remain in DRAM | Budget DRAM/native memory |
| "Raising Xmx fixes every OOME." | May be a leak, native OOM, or device mapping failure | Classify the error and profile |
| "Large `-Xms` always makes startup faster." | Pre-touch/commit and device can make startup costlier | Benchmark by workload |
| "A Java 10 topic requires JDK 10 to use." | The flag remains documented on modern JDKs | Pick a maintained JDK |
| "GC flags keep working means performance equals DRAM." | Memory latency/bandwidth can differ | Run A/B benchmarks with the same collector |

## 20. Controlled deployment scenario

Suppose an analytics service has a large live set and wants to evaluate a new memory device for extra capacity. The process should not start by launching with an arbitrary `-Xmx`. Instead:

1. **Define the objective:** lack of DRAM capacity, GC pauses, throughput, or hardware cost?
2. **Choose a still-supported runtime**, confirming HotSpot has `AllocateHeapAt`.
3. **Verify OS/FS/device** provide suitable memory mapping and atomic semantics.
4. **Pick a collector** already stable in the baseline and compatible with the placement method.
5. **Set `-Xms/-Xmx` appropriately** for live set, allocation bursts, and GC headroom, not mechanically by device size.
6. **Measure the native DRAM budget**: metaspace, code heap, stacks, buffers, and other VM overhead.
7. **Run the DRAM baseline**, recording GC logging/JFR and latency/throughput metrics.
8. **Run the alternative heap with identical flags** changing only placement; verify it actually maps to the right device.
9. **Test startup and resource failures**, capacity, permissions, mapping failures, and deployment portability.
10. **Re-measure when upgrading JDK/GC** since behavior and support can change across builds.

Only when measurements demonstrate real benefit on a real workload should long-term operation be considered. **Do not make specialized hardware technology the universal default for every Java service.**

## 21. Self-check exercises

### Question 1: explain three flags

```bash
java -XX:AllocateHeapAt=/mnt/pmem/heap \
     -Xms2g -Xmx8g \
     -XX:+UseG1GC -jar app.jar
```

**Question:** which flag selects the device, which caps the heap, and which chooses the collector?

**Answer:** `AllocateHeapAt` chooses the location of the **Java object heap**. `-Xms2g` sets initial/minimum heap, `-Xmx8g` sets maximum heap. `-XX:+UseG1GC` requests the G1 collector on supporting builds. Three separate groups of responsibilities that do not cancel each other out.

### Question 2: large storage, small heap ceiling

**Question:** a suitable device has 512 GiB capacity, yet `-Xmx4g`. Can the JVM automatically use 512 GiB for the Java object heap?

**Answer:** No. `-Xmx4g` remains the heap limit; device capacity does not override that setting. Moreover, capacity must still consider permissions, filesystem, mapping, and off-heap DRAM regions.

### Question 3: is the collector turned off?

**Question:** when the object heap sits on a non-DRAM device, are Java objects no longer collected by GC?

**Answer:** False. Java objects continue to be collected under the chosen GC mechanism; GC flags retain their normal roles. Only the **memory mapping location** of the heap region is changed. Do not assume every GC is supported on every device.

### Question 4: Xms and used

**Question:** `-Xms1g`, and after startup `MemoryUsage.getUsed()` reports 12 MiB. Is this a bug?

**Answer:** No. Initial/minimum heap and **used object bytes** differ. The runtime can reserve/commit heap space before the app has allocated corresponding live data.

### Question 5: API max heap lower than flag

**Question:** `-Xmx128m`, yet `MemoryMXBean.getHeapMemoryUsage().getMax()` is 114 MiB on one collector. Can you claim the JVM ignored the flag?

**Answer:** No. Distinguish the command-line value from the effective heap value reported by the collector, heap layout, and rounding. In the JDK 24 experiment, Parallel GC reported 114 MiB even while the launcher still displayed a configured max heap of 128 MiB.

### Question 6: heap on another device yet short on DRAM

**Question:** why does the application still need host RAM when the object heap moved to NV-DIMM?

**Answer:** Metaspace, code heap, thread stacks, and many native areas **do not automatically move along** with the object heap. A DRAM budget and off-heap monitoring are still required.

### Question 7: proving placement

**Question:** `AlternativeHeapLimitsProbe` prints `maxHeapMiB=128` and `tests=PASS`. Does that prove the heap resides on a DAX filesystem?

**Answer:** No. It confirms heap accounting/collector state. You must inspect runtime flags alongside OS mappings, mounts/devices, and startup logs to confirm placement.

### Question 8: when is `Xms=Xmx` not a good choice?

**Question:** an application has a low live set, highly variable workload, very startup-sensitive behavior, and a memory device that is slow during pre-touch. Should `-Xms8g -Xmx8g` be the default?

**Answer:** Insufficient justification. That configuration can raise startup/capacity overhead. Try an `Xms` matched to initial load and let the collector manage commitment within `Xmx`, measuring throughput/latency/memory by workload.

## 22. Quick checklist before using a heap on alternative memory

1. Confirm a **current JDK** and that HotSpot has the `-XX:AllocateHeapAt` flag.
2. Identify the exact **memory device + filesystem** permitting mapping with required semantics.
3. Confirm **heap placement** via OS mappings/logs; do not look only at `-Xmx`.
4. Keep **`-Xms` and `-Xmx`** within an intentional capacity budget.
5. Never set `-Xms > -Xmx`.
6. Do not equate initial heap with used heap or physical footprint.
7. Remember that **metaspace/code heap/stacks still need DRAM**.
8. Check the **selected collector**, logging, and support matrix on the exact JDK/OS.
9. Do not assume G1, Parallel, ZGC, and Shenandoah share identical mapping/latency support.
10. Measure **GC pauses, throughput, allocation rate, live set**, and native memory.
11. Do not equate `-Xmx` with total RSS/cgroup limits.
12. Check filesystem capacity, permissions, and startup consequences if mapping is unavailable.
13. Avoid overusing `AlwaysPreTouch` without measuring startup costs.
14. Evaluate the DRAM baseline and alternative-memory version with the **same GC/heap flags**.
15. Do not use `AllocateHeapAt` expecting Java object persistence.
16. Re-test when changing **JDK build, collector, or firmware/OS/device**.
17. Use consistent deployment configuration and have a rollback plan if the device is unsupported.
18. Prioritize measurable benefits rather than picking solely by technology name.

## Conclusion

When using `-XX:AllocateHeapAt` on a supported platform and **alternative memory device**, HotSpot can **relocate the Java object heap**, while the **meaning of `-Xms`, `-Xmx`, and GC options remains unchanged**:

- `-Xms` controls the **initial/minimum heap**.
- `-Xmx` controls the **maximum heap**.
- GC continues collecting Java objects according to the chosen collector and parameters.
- Metaspace, code heap, thread stacks, and other native regions still need DRAM; placement neither creates persistence nor lifts all memory limits.

Do not confuse **device capacity**, **heap limits**, **used heap**, and **mapping location**. These are four distinct pieces of information that must be observed with the right tools. Current Java SE 25/27 documentation still covers this feature, so it can be studied and verified on actively maintained JDKs; specific conclusions about performance or support must rest on **real device/collector testing**, not merely the output of a Java program.

## Official references

- [Oracle Java SE 25 — `java` launcher, `-XX:AllocateHeapAt`, `-Xms`, `-Xmx`, and GC options](https://docs.oracle.com/en/java/javase/25/docs/specs/man/java.html): relationship between placement, heap bounds, GC, and DRAM areas outside the heap.
- [Oracle Java SE 27 — `java` launcher](https://docs.oracle.com/en/java/javase/27/docs/specs/man/java.html): contract and documented HotSpot flags.
- [OpenJDK JEP 316 — Heap Allocation on Alternative Memory Devices](https://openjdk.org/jeps/316): Java 10 design origin, goal of object heap mapping without altering application code.
- [Java SE 25 — `MemoryUsage`](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/MemoryUsage.html): init/used/committed/max and undefined values.
- [Java SE 25 — `MemoryMXBean`](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/MemoryMXBean.html): Java heap management metrics.
- [Java SE 25 — `GarbageCollectorMXBean`](https://docs.oracle.com/en/java/javase/25/docs/api/java.management/java/lang/management/GarbageCollectorMXBean.html): observing collectors and GC metrics.
- [Oracle Java SE 25 — Garbage-First Garbage Collector Tuning](https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-garbage-collector-tuning.html): selecting and tuning GC by workload.
- [Oracle Java SE 25 — Native Memory Tracking](https://docs.oracle.com/en/java/javase/25/vm/native-memory-tracking.html): observing native memory outside the Java heap.
