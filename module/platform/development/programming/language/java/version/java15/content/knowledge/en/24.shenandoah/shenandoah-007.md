# Shenandoah: Regions, Reserve Space, and Allocation Rate in Java 15+

## 1. Core problem: GC runs concurrently while the application keeps allocating

**Shenandoah GC** is HotSpot's low-pause garbage collector, using **regions** and performing many GC phases **concurrently** with application threads (also called *mutator threads*). Shenandoah became a production feature in **JDK 15** (JEP 379) and continues evolving in modern JDKs.

Three concepts must be examined together:

1. **Region:** the unit that divides the heap and manages object reclamation/relocation. Region size is chosen by HotSpot based on heap, mode, and implementation; it is **not the size of each individual object**.
2. **Reserve space (*reserve/headroom*):** space the collector needs to **relocate live objects (evacuation)** and allow mutators to keep allocating while GC runs. Not all free heap is dedicated to a single consumer.
3. **Allocation rate:** bytes per unit of time that application threads create, including very short-lived objects. If allocation outpaces GC reclamation and headroom runs out, Shenandoah may have to apply **pacing** or enter recovery mechanisms with longer pauses.

```text
Java application (mutators)
      |
      +---- allocate new objects (allocation) ----+
      |                                           |
      v                                           v
  Heap regions ----------------------------> free regions
      |                                           |
      +--- GC marking/evacuation/update ----------+
                (many concurrent steps)
                       |
                       +--> reclaim dead objects
                       +--> need space to receive evacuated live objects
                       +--> need headroom for ongoing allocations
```

**Key takeaway:** a service with a 1 GiB live set does not mean `-Xmx1g` suffices for stable Shenandoah execution. While the collector works, the application can still allocate hundreds of MiB/s, and evacuation needs space for live objects. Conversely, **total bytes allocated over several minutes** can be many times the heap size while the app runs smoothly because most objects die young and are reclaimed in time.

This lesson's goal is to understand and **measure** this relationship using logs and Java 17+ examples, without blindly applying fixed formulas or legacy JVM flags unverified on the target JDK.

## 2. What is a region in Shenandoah?

Shenandoah divides the Java heap into **contiguous memory regions of a fixed size for a given JVM run**. Regions are the primary unit when the collector marks, selects garbage-dense areas, relocates live objects, reclaims space, and manages free space.

Useful states/attributes when reading GC logs or studying Shenandoah internals:

| Concept | Role | Common misunderstanding to avoid |
|---|---|---|
| **Empty/free region** | Unused region available for a new allocation purpose | Not every empty region is immediately allocatable by mutators due to reserves |
| **Regular region** | Holds ordinary objects | One region can hold **many objects**, not “one object per region” |
| **Humongous object/region** | Object too large for regular threshold, occupying multiple contiguous regions | Does not mean “large object = 1 region”; leftover tail in the last region causes fragmentation |
| **Collection set (CSet)** | Set of regions GC selects to process/evacuate in a cycle | GC does not always relocate every object in the heap |
| **Evacuation** | Copies **live objects** out of selected regions to new locations | Relocation needs extra space; a garbage-heavy region does not mean all its bytes are instantly usable |
| **Reclaimed/free space** | Space freed once regions qualify for reuse | Do not directly add every “Free” number in logs as free heap for mutators |
| **Young/old affiliation** | In **generational Shenandoah**, regions relate to young/old generations | Do not apply this young/old split to `satb` single-generation |

In Shenandoah, a region can be selected into the **collection set** when it is expected to reclaim enough garbage to justify the cost of moving its live objects. A region with **little garbage and many live bytes** yields low return due to high evacuation cost.

### 2.1. Regions are not permanently assigned to a single Java thread

An application uses TLABs (thread-local allocation buffers) to accelerate allocation, yet TLAB is an allocation mechanism **inside the heap**, distinct from the meaning of a **region**. Never describe Shenandoah as “each region belongs to one application thread” or “changing thread count automatically changes region count” as a rule.

### 2.2. Region size depends on heap and JVM

**Never hard-code** a universal region size like 1 MiB or 4 MiB for all Shenandoah deployments. In a test on **OpenJDK Zulu 24.0.2, Windows, HotSpot**, with:

```bash
java -XX:+UseShenandoahGC -Xms64m -Xmx256m -Xlog:gc*=info -version
```

The GC log from running the full program printed:

```text
Heap Region Count: 1024
Heap Region Size: 256K
```

In that example, `1024 × 256 KiB = 256 MiB`, matching the 256 MiB maximum heap. This is an **observation of one specific version/build and heap bounds**, not a constant in the Java specification. A service with `-Xmx8g`, a different JDK, or a different configuration may choose a different region size.

Distinguish:

- **Reserved address space**: virtual address space reserved for the heap.
- **Committed memory**: memory committed from the OS to back JVM data.
- **Used/live bytes**: heap currently holding objects, with the live set being the portion still reachable.
- **Free space/regions**: space the collector can distribute, possibly split by **usage rights** between mutator and collector.

**Do not multiply `Heap Region Count` by `Heap Region Size` to infer total physical RAM consumed.** `-Xmx`, reserved space, committed heap, RSS, and container memory limits are distinct quantities.

## 3. Humongous allocations and fragmentation

A large object, such as a multi-MiB `byte[]`, can exceed the **regular** allocation threshold and be treated by Shenandoah as **humongous**. Classification depends on region size, object headers/alignment, and collector rules. In Shenandoah, objects large relative to region size can require **multiple contiguous regions**.

This causes several phenomena:

- An object can span regions without **filling the final region**, creating *internal fragmentation*.
- Total free bytes may be high yet **lack a sufficiently long contiguous chain of empty regions** for a humongous object.
- Changing heap/region size can route the exact same array size through a different allocation path.
- Many large, long-lived arrays can pressure the free-set, evacuation reserve, and GC cycles.

**Do not recommend “increasing region size” solely upon seeing humongous allocations.** First measure object-size distribution, retention, GC logs/heap profiles, and check whether buffers can be **streamed, chunked, or properly reused**.

Illustrative example of regions and fragmentation:

```text
Hypothetical region size: 256 KiB (an example)
Hypothetical object size: 600 KiB
→ may need 3 contiguous regions: 768 KiB of region space
→ unused remainder in the last region is fragmentation overhead

This is a model to understand the issue, NOT a contract
for every Shenandoah heap/layout/version.
```

Do not turn this example calculation into a rule that every 600 KiB object occupies exactly three regions on every JDK.

## 4. Why must the collector maintain reserve space?

Shenandoah performs **concurrent evacuation** in applicable modes, meaning live objects are relocated while the application continues running. Relocation **is not merely marking a region empty**: there must be space to place copies of live objects before source regions can be safely reclaimed.

Meanwhile, **mutators keep allocating** new objects.

```text
Free heap / free-set (conceptual model)
|
+-- Headroom for MUTATOR
|     Java code continues allocating new objects while GC runs
|
+-- Headroom / COLLECTOR RESERVE
|     space to hold live objects needing evacuation
|
+-- Portion not immediately allocatable due to
      fragmentation / region state / GC phase
```

Thus, **total free heap bytes** and **free bytes immediately available to mutators** may differ. Holding a collector reserve is **not “wasting memory”**; it prevents mutators from consuming all space before GC finishes relocating live objects.

### 4.1. Observing `Collector Reserve` in practice

Using the Java 17 example in section 10 with `-Xmx256m` on **OpenJDK Zulu 24.0.2**, logs included fields like:

```text
Free: 243M, ... Mutator Free: 972 Collector Reserve: 13312K, ...
```

**Interpretation:**

- `Free: 243M`: free-space info logged at that instant.
- `Mutator Free: 972`: in this tested Shenandoah build's log format, this is the **count of free regions reserved for mutators**, **not 972 MiB**.
- `Collector Reserve: 13312K`: reserve reported in **KiB** at that moment, **not 13.312% of heap**, nor a fixed default across all JVMs.
- `Max: 256K regular`: contiguous regular allocation limit per current free-set/log state, not `-Xmx`.

Log contents, field names, and units can vary across **SATB** and **generational Shenandoah**, JDK versions, and distributions. Never write a brittle whitespace-column parser and treat log label order as an immutable public API.

**Specifically:** the reserve is part of **GC planning**, not a promise that `new byte[13_312 * 1024]` will succeed or can consume the entire collector reserve.

### 4.2. Collection set must be sized against evacuation space

Suppose a GC cycle picks a collection set containing:

```text
CSet total bytes = 100 MiB
   ├── live bytes    = 30 MiB
   └── garbage bytes = 70 MiB
```

GC can reclaim roughly 70 MiB **after completing the required steps**, yet needs enough space to copy the **30 MiB live** portion (plus metadata/overhead, fragmentation, and safety margin). With very low headroom, picking an overly ambitious CSet can cause **evacuation failure**.

These numbers are strictly **conceptual**, not exact calculations for every cycle. The collector chooses the CSet via heuristics, live-data estimates, free-set state, and other constraints.

### 4.3. Reserve is neither `-Xms` nor `-Xmx`

- `-Xmx`: maximum Java heap cap.
- `-Xms`: initial/minimum heap size per JVM policy.
- **Evacuation/collector reserve**: internal headroom Shenandoah maintains to keep GC operating.
- **Native memory headroom**: RAM outside Java heap such as metaspace, thread stacks, direct buffers, JIT/code cache, and GC metadata.

Setting `-Xmx` right up to the container memory limit can get the process **OOMKilled** due to native memory even when Shenandoah has plenty of collector reserve inside the heap. Conversely, ample host RAM will not rescue a JVM hitting `-Xmx` with no free regions left.

## 5. What is allocation rate?

**Allocation rate** is the amount of object memory requested by the application over a time interval:

```text
allocation_rate = total_allocated_bytes / elapsed_seconds
```

For example, an application allocates **300 MiB** of new objects over **3 seconds**:

```text
allocation_rate ≈ 100 MiB/s
```

This is **not** the live-set growth rate. If those objects die immediately, GC still has to handle the allocation velocity, yet the live set barely grows. If the same 300 MiB stays reachable, heap occupancy increases roughly proportionally (subject to overhead/alignment and other objects).

| Quantity | Meaning | What is it used for? |
|---|---|---|
| **Allocation rate (MiB/s)** | Total object bytes created per second | Forecast allocation pressure during a GC cycle |
| **Allocation burst/spike** | Surge in rate over a brief window | Ensure headroom to absorb traffic peaks |
| **Live-set size** | Total still-reachable data | Determine memory un-reclaimable in the current cycle |
| **Reclaim rate** | Rate at which GC frees reusable space | Compare against concurrent allocation pressure |
| **Evacuation demand** | Live object bytes needing relocation | Plan collector reserve and CPU/memory bandwidth |
| **Mutator utilization** | CPU time / forward progress of app work | Evaluate concurrent GC / pacing trade-offs |
| **GC cycle duration** | Time from cycle start to completion | Estimate how long the app keeps allocating before new free space returns |
| **Allocation stall/pacing time** | Time app threads wait while allocating | Measure latency impact even when GC pauses are short |

**Do not use `Runtime.totalMemory() - freeMemory()` divided by time** as the allocation rate. That expression measures *observed heap used*, skewed by GC/commits and missing short-lived objects allocated and collected between samples.

In production, monitor **thread allocation metrics**, JFR Allocation events, GC logs/telemetry, and heap profiling. Section 10 includes a test that **counts `byte[]` allocations requested in code** to illustrate rate; that figure **does not represent all JVM allocations**.

## 6. Relationship between allocation rate, cycle duration, and reserve space

Shenandoah tries to finish concurrent GC before mutators exhaust the free space allotted to them. A simple mental model:

```text
additional bytes allocated during a cycle
    ≈ allocation_rate × gc_cycle_duration

required headroom (rough planning estimate)
    ≥ bytes app may allocate while GC runs
      + required evacuation/rebuild reserve
      + safety margin for bursts and fragmentation
```

**This is an intuitive formula, not HotSpot's exact sizing algorithm.** In reality, GC may reclaim some space mid-cycle, allocation rates fluctuate, live sets shift, promotion/humongous objects have special needs, and heuristics learn from GC history.

### 6.1. Conditional numerical example

Suppose during a high-load window:

- Allocation rate: **120 MiB/s**.
- One cycle takes **0.5 seconds** to complete.
- During that window, mutators may allocate roughly **60 MiB** of objects.
- GC needs roughly **20 MiB** more to evacuate live objects.
- Assumed safety margin: **30 MiB**.

```text
Example headroom need ≈ 60 + 20 + 30 = 110 MiB
```

If only 45 MiB of headroom is available when the cycle starts, the workload **risks** pacing/stalls/recovery, even though the heap “looks not quite full yet.” If allocation jumps to **240 MiB/s** without cycle duration shrinking, allocations during the cycle alone reach about **120 MiB**.

**Do not treat 110 MiB as a fixed JVM tuning constant.** The evacuation and safety figures here are hypothetical for explanation; measure your real application and peak traffic.

### 6.2. Why does *peak* rate matter more than average?

A service averaging 40 MiB/s yet spiking to 400 MiB/s for 100 ms creates around **40 MiB** in a very short burst. History-based heuristics may need **spike tolerance/headroom** to avoid being caught off guard.

Therefore, when benchmarking, observe:

- **MiB/s averaged per minute** and over short windows.
- Allocations per request, per batch, per thread, and across traffic bursts.
- Concurrent mark/evac/update durations and GC cycle counts.
- Pacing stalls and cycles forced into recovery.
- Correlation with p99/p99.9 latency and throughput.

If you average over 10 minutes alone, a spike causing a GC failure can be completely hidden.

## 7. How does Shenandoah decide when GC starts?

The collector uses **heuristics** to balance starting early vs late, collection set size, and preserving free heap/headroom. Per Java SE 26 documentation, there are:

- **`-XX:ShenandoahGCHeuristics=adaptive`**: default in Shenandoah; estimates from GC history and free space to maintain headroom while GC runs.
- **`static`**: starts cycles based on fixed free-space thresholds per that heuristic's logic.
- **`compact`**: collects more frequently to reclaim promptly, potentially costing more CPU/throughput.

**Important for newer releases:** in **generational Shenandoah**, JDK 26 documentation states **only `adaptive` is supported**. Do not copy `static`/`compact` flags from older guides into a generational configuration expecting them to be valid.

Typical selection command:

```bash
java -XX:+UseShenandoahGC -Xmx256m -cp . ShenandoahAllocationDemo
```

On JDK 26, if only `UseShenandoahGC` is passed without a mode, the `java` manual notes **`ShenandoahGCMode=satb` (single-generation) is the default**. To use generational on a **supporting JDK 25+ HotSpot build**, explicitly request:

```bash
java -XX:+UseShenandoahGC -XX:ShenandoahGCMode=generational -Xmx256m -cp . ShenandoahAllocationDemo
```

Do not assume generational is the default in **JDK 26**, and do not extrapolate **ZGC**'s evolution onto Shenandoah. Always check exact `java -version`, `VM.flags`, `-Xlog:gc+init`, and vendor docs.

## 8. Pacing, allocation failure, and recovery

When allocation accelerates too quickly, the concurrent collector may **fail to free enough regions in time**. Shenandoah responds based on situation/mode; the key is recognizing escalating severity.

### 8.1. Pacing: controlled throttling of allocations

**Shenandoah pacing** can make an application thread **wait briefly on the allocation path** to give GC extra time to complete, instead of letting mutators drain all headroom.

```text
Allocation rate rises / free headroom shrinks
         |
         +--> Pacer throttles mutator allocation pace
                   |
                   +--> GC continues concurrent work
                   +--> if headroom suffices: resume normally
                   +--> if insufficient: risk of allocation failure
```

This mechanism reduces the risk of worse failures, yet **pacing is itself latency experienced on the application thread**. A service with **very low GC pauses** can still suffer latency spikes from pacing.

In tested OpenJDK 24 logs, lines appeared like:

```text
Pacer for Idle. Initial: 5242K, Alloc Tax Rate: 1.0x
```

Phases like `Pacer for Mark` also exist. This line shows the pacer being logged; **`Alloc Tax Rate` is not a Java allocation unit in MiB/s**, so do not interpret `1.0x` as the app allocating 1 MiB/s.

### 8.2. Allocation failure and recovery collections

When the free-set can no longer satisfy an allocation/evacuation request, Shenandoah may transition to **degenerated GC** (a *stop-the-world* recovery step reusing progress from the ongoing cycle) and, if still unable to recover, to **Full GC**. Exact behavior and sequence depend on mode/JDK/build, so inspect logs from the real deployment.

This is a condition worth investigating:

- `-Xmx` lacks headroom for live set and spikes.
- Concurrent GC falls behind due to CPU quota or excessive allocation speed.
- Many long-lived objects prevent collection sets from reclaiming much space.
- Humongous allocations/fragmentation and contiguous region demands.
- Unbounded queues, caches, retention, or memory leaks.

**Do not treat Full GC as normal Shenandoah operation expected regularly.** If degenerated/full cycles occur frequently, examine workload and configuration rather than blindly raising GC thread counts or tweaking random thresholds.

### 8.3. Pacing is not the same as a GC pause

| Phenomenon | Nature | Measurement signal |
|---|---|---|
| **GC safepoint/pause** | JVM pauses application threads for a phase | GC pause event/log, safepoint metrics |
| **Pacing delay** | An application thread is throttled during allocation | Pacer/ergo logs, latency and thread behavior |
| **Allocation failure** | Insufficient suitable regions available at that instant | GC logs with failure/recovery |
| **Degenerated GC** | Stop-the-world recovery | Degenerated event, pause increase |
| **Full GC** | Broader collection with large pauses | Full GC logs and latency spike |
| **OOM / OOMKilled** | JVM heap or total process/container memory exhausted | Exceptions and OS/container events |

Measuring **only a single GC pause time column** fails to capture pacing delays and time when the application stalls without advancing.

## 9. Choose current JDKs and modes rather than relying on outdated docs

ZGC and Shenandoah are **two different collectors**. ZGC making generational its sole mode in JDK 24 **does not** mean Shenandoah removed `satb` mode.

| JVM version/type | Applicable interpretation |
|---|---|
| **Java 15 HotSpot** | Shenandoah became production (JEP 379); historical milestone, not recommended for new deployments on EOL releases |
| **JDK 17 LTS** | Shenandoah is used; mode/GC flags may differ from newer JDKs. Check build/vendor |
| **JDK 21 LTS** | Shenandoah supported per distribution; do not assume modern generational features apply automatically |
| **JDK 24** | Tested Zulu/HotSpot build ran `UseShenandoahGC`, defaulting to `ShenandoahGCMode=satb`; log showed 256K regions at `-Xmx256m` |
| **Supporting JDK 25/26 HotSpot** | Generational Shenandoah is a production mode since JDK 25 (JEP 521), selectable explicitly; **JDK 26 manual still defaults to `satb`** |
| **Non-HotSpot JVMs** | Do not assume `-XX:+UseShenandoahGC` is a portable JVM option |

Example checking actual mode:

```bash
java -XX:+UseShenandoahGC -XX:+PrintFlagsFinal -version
```

Look for `ShenandoahGCMode`, `ShenandoahGCHeuristics`, and `UseShenandoahGC` in the output. You can also run:

```bash
java -XX:+UseShenandoahGC -Xlog:gc+init=info -version
```

The init log can show mode and region size. Never force **old preview experimental generational flags** onto JDKs that already have the production mode, and do not assume every distribution shares identical mode support based purely on language version.

## 10. Runnable Java 17+ example: total allocation, live set, and rate

This example is designed to:

- Allocate a controlled volume of **short-lived objects**: 3,072 arrays of `byte[64 KiB]`, totaling **192 MiB** allocated over time.
- Retain **192 arrays of `byte[64 KiB]`** in an `ArrayList`, keeping **12 MiB** of payload reachable until the end of `main`.
- Allocate **204 MiB** of payload total, which **does not** mean all 204 MiB reside in the heap simultaneously.
- Compute the **observed allocation rate** of the demo loop via `System.nanoTime()`; printing the rate can be toggled with `-DshowRate=true`.
- Verify **whether a `GarbageCollectorMXBean` name contains “Shenandoah”** on the tested HotSpot build.
- Print **6 deterministic output lines** when `showRate` is disabled.

The `64 KiB` arrays are small relative to the **256K region observed in the test environment**, so they do not intentionally trigger humongous allocations. On other JDKs/heaps, large-object thresholds may differ. `lastTemporary` is a `volatile` field, publishing allocated arrays outside the loop so the JIT is less likely to eliminate the allocations as unobservable local variables.

### 10.1. Source file `ShenandoahAllocationDemo.java`

```java
import java.lang.management.GarbageCollectorMXBean;
import java.lang.management.ManagementFactory;
import java.lang.ref.Reference;
import java.util.ArrayList;
import java.util.List;
import java.util.Locale;

public final class ShenandoahAllocationDemo {
    private static final int KIB = 1024;
    private static final int MIB = KIB * KIB;
    private static volatile byte[] lastTemporary;

    public static void main(String[] args) {
        boolean shenandoahActive = ManagementFactory
                .getGarbageCollectorMXBeans().stream()
                .map(GarbageCollectorMXBean::getName)
                .anyMatch(name -> name.toLowerCase(Locale.ROOT).contains("shenandoah"));

        int shortLivedBlocks = 3072;
        int retainedBlocks = 192;
        int bytesPerBlock = 64 * KIB;
        List<byte[]> retained = new ArrayList<>();
        long checksum = 0L;
        long started = System.nanoTime();

        for (int i = 0; i < shortLivedBlocks; i++) {
            byte[] block = new byte[bytesPerBlock];
            block[0] = (byte) i;
            lastTemporary = block; // Ensures actual allocations remain observable.
            checksum += Byte.toUnsignedInt(block[0]);
        }

        for (int i = 0; i < retainedBlocks; i++) {
            byte[] block = new byte[bytesPerBlock];
            block[0] = (byte) i;
            retained.add(block); // A small, intentionally retained live set.
        }

        long elapsedNanos = System.nanoTime() - started;
        long totalBytes = (long) (shortLivedBlocks + retainedBlocks) * bytesPerBlock;
        double elapsedSeconds = Math.max(elapsedNanos / 1_000_000_000.0, 0.000_000_001);
        double observedRateMiBps = (totalBytes / (double) MIB) / elapsedSeconds;

        System.out.println("collectorIsShenandoah=" + shenandoahActive);
        System.out.println("shortLivedMiB=" + ((long) shortLivedBlocks * bytesPerBlock / MIB));
        System.out.println("retainedMiB=" + ((long) retainedBlocks * bytesPerBlock / MIB));
        System.out.println("totalAllocatedMiB=" + (totalBytes / MIB));
        System.out.println("allocationRatePositive=" + (observedRateMiBps > 0));
        System.out.println("checksum=" + checksum);

        if (Boolean.getBoolean("showRate")) {
            System.out.printf(Locale.ROOT, "observedAllocationRateMiBps=%.1f%n",
                    observedRateMiBps);
        }
        Reference.reachabilityFence(retained);
    }
}
```

All APIs are available in **Java 17**. The program **does not call `System.gc()`** because that API does not force a specific GC cycle to start or finish and is unnecessary for testing allocation behavior.

### 10.2. Compile and run

In the directory containing the file (saved as UTF-8):

```bash
javac --release 17 -encoding UTF-8 ShenandoahAllocationDemo.java
java -XX:+UseShenandoahGC -Xms64m -Xmx256m -cp . ShenandoahAllocationDemo
```

**Exact verified stdout** on **OpenJDK Zulu 24.0.2 Windows, HotSpot**:

```text
collectorIsShenandoah=true
shortLivedMiB=192
retainedMiB=12
totalAllocatedMiB=204
allocationRatePositive=true
checksum=391680
```

Explanation:

- `collectorIsShenandoah=true`: a GC MXBean name contains `Shenandoah`. This check **fits the tested HotSpot**, not an API guarantee that every JVM uses identical bean names.
- `shortLivedMiB=192`: `3072 × 64 KiB = 192 MiB`. Short-lived arrays are replaced in `lastTemporary` and become reclaimable once unreachable.
- `retainedMiB=12`: `192 × 64 KiB = 12 MiB`; the `List` still references these arrays. `Reference.reachabilityFence(retained)` ensures the list remains reachable until that point.
- `totalAllocatedMiB=204`: total **byte-array payload** explicitly created by both loops. Excludes object headers, `ArrayList` internals, class/JIT overhead, or library/JVM allocations.
- `allocationRatePositive=true`: dividing by a positive elapsed interval yields a positive rate; not a formal benchmark number.
- `checksum=391680`: 3,072 iterations equal 12 full cycles of 256 byte values; `12 × (0 + 1 + ... + 255) = 391680`. Remains constant across runs of the same source.

**Do not interpret 204 MiB as heap used at program exit.** Many short-lived arrays are no longer reachable; actual heap occupancy depends on which GC phases ran and other objects.

### 10.3. Printing the measured rate for the run

Run with the property defined by the demo:

```bash
java -XX:+UseShenandoahGC -Xms64m -Xmx256m -DshowRate=true -cp . ShenandoahAllocationDemo
```

Output includes the **6 lines above**, plus a line such as:

```text
observedAllocationRateMiBps=2739.9
```

**`2739.9` is merely the outcome of one specific run on the test machine**, not an expected constant, not Shenandoah throughput, and not a maximum speed guarantee. Re-running can produce higher or lower values due to JIT warm-up, CPU, OS scheduling, platform, and GC cycle count. It is also an **allocation rate computed from bytes explicitly allocated in code**, differing from whole-process allocation metrics.

The calculation in code is:

```java
double elapsedSeconds = Math.max(elapsedNanos / 1_000_000_000.0, 0.000_000_001);
double observedRateMiBps = (totalBytes / (double) MIB) / elapsedSeconds;
```

This is an **illustrative excerpt** from the class and cannot compile standalone without variable declarations. Never take a single number from a brief micro-run to size a whole cluster. Longer runs, warm-up, concurrency, real payloads, and percentile analysis are required.

### 10.4. Comparing with a non-Shenandoah collector

```bash
java -Xms64m -Xmx256m -cp . ShenandoahAllocationDemo
```

On the tested Zulu 24 JVM, `collectorIsShenandoah=false`; the byte counts and checksum remained identical. **A `false` result does not identify whether the other collector is G1 or Serial**; it only means the demo found no bean name containing Shenandoah.

GC is selected at **JVM startup**; you cannot switch Shenandoah↔G1 mid-run via `System.setProperty`. To compare, start **two separate processes** with explicit settings and measure latency/throughput under a fair workload.

## 11. Reading GC logs: regions, free-set, reserve, and pacer

With the compiled program, run and write logs to a file:

```bash
java -XX:+UseShenandoahGC -Xms64m -Xmx256m -Xlog:gc*=info:file=shenandoah-gc.log:uptime,level,tags -cp . ShenandoahAllocationDemo
```

In **PowerShell**:

```powershell
java '-XX:+UseShenandoahGC' '-Xms64m' '-Xmx256m' '-Xlog:gc*=info:file=shenandoah-gc.log:uptime,level,tags' -cp . ShenandoahAllocationDemo
```

The GC log is written to `shenandoah-gc.log` in the working directory; application stdout remains the 6 lines above. If the JVM lacks write permissions for the log file, grant access or pick an appropriate path—**do not assume GC did not run**.

### 11.1. Real signals observed

In a run on **OpenJDK Zulu 24.0.2**, the log contained lines such as (timestamps and minor fields omitted):

```text
Using Shenandoah
Heap Region Count: 1024
Heap Region Size: 256K
Free: 243M, ... Mutator Free: 972 Collector Reserve: 13312K, ...
Pacer for Idle. Initial: 5242K, Alloc Tax Rate: 1.0x
```

This is an **observed excerpt**, not a verbatim contiguous block guaranteed on every run. Each line belongs to a **different phase/level/tag** in the GC log. Distinguish:

- `Heap Region Size: 256K`: region sizing for that specific run.
- `Mutator Free: 972`: count of mutator-free regions in that snapshot per the tested HotSpot build's format.
- `Collector Reserve: 13312K`: collector reserve at that point in time.
- `Pacer for Idle...`: pacing information, not the app's MiB/s rate.
- `Using Shenandoah`: confirms the runtime selected the collector.

Changing `-Xmx`, running another workload, switching `ShenandoahGCMode`, or upgrading JDK can **completely change these numbers**. Never turn `Collector Reserve=13312K` into a universal production rule for any 256 MiB heap on any JDK.

### 11.2. What lines to look for when the application slows down

Across many Shenandoah versions, look for indicators of:

- **GC trigger / heuristics**: why cycles started (free threshold, learning, allocation pressure).
- **Concurrent marking**: collector tracing reachable objects.
- **Collection set / evacuation**: chosen regions and live bytes needing relocation.
- **Free regions / reserve**: mutator headroom vs collector reserve.
- **Pacing**: mutators being throttled when allocation runs too fast.
- **Allocation Failure / Degenerated / Full GC**: signs the collector could not finish in time within available free space.
- **Humongous**: large objects, contiguous region demand, and fragmentation.
- **Pause time / safepoint**: measuring stop-the-world phases separately from pacing delays.

Use `-Xlog:help` to see which tags/levels your **actual running JDK supports**:

```bash
java -Xlog:help
```

Do not hard-code a tag set from JDK 15 assuming JDK 26 shares the exact log format. Modern examples use **unified logging**, not legacy `-XX:+PrintGCDetails` flags.

### 11.3. Log levels and cost

`-Xlog:gc=info` is fairly compact; `-Xlog:gc*=info` can produce **considerable output** on init, free-set, and ergonomics. `debug/trace` levels should be used deliberately because they add overhead, file size, and log-processing load.

In production, configure **log rotation/retention, disk quotas, read permissions**, and protect indirect sensitive info. If you only need proof that Shenandoah is running, `-Xlog:gc=info` combined with `jcmd` usually suffices without writing gigabytes of debug logs.

## 12. Do not confuse “free heap” with “OS free memory”

Memory seen from Java has multiple layers:

```text
Cgroup / process RAM
      |
      +-- Java heap (<= -Xmx)
      |       +-- used/live data
      |       +-- free regions/space
      |       +-- collector/mutator reserves inside heap
      |
      +-- native memory
              +-- metaspace/class metadata
              +-- code cache/JIT
              +-- thread stacks
              +-- direct buffers/JNI
              +-- GC native structures and other components
```

`Runtime.getRuntime().maxMemory()` reports a **heap maximum**; `MemoryMXBean` and `MemoryPoolMXBean` expose used/committed/max of JVM-published memory pools. **No standard Java Management API** requires every Shenandoah provider to publish **Region Size** or **Collector Reserve** as immutable properties. Those numbers generally come from **GC init/free logs** or VM-specific tooling.

A container having 200 MiB of free memory does not mean Shenandoah has 200 MiB of free heap: that memory is **outside the JVM**. Conversely, `OutOfMemoryError: Java heap space` does not mean the machine ran out of physical RAM.

If `-Xmx` is set too close to the container memory limit, total RSS plus native buffers can trigger an **OOMKilled** event even while the collector still has free heap regions. Leave **native headroom** outside the Java heap.

## 13. Three scenarios to interpret correctly

### Scenario A — High allocation, low live set

An HTTP endpoint creates many short-lived DTOs, JSON trees, or buffers yet responds rapidly:

- **Allocation rate** can be very high (hundreds of MiB/s).
- **Live set** can remain small.
- Shenandoah must still reclaim continuously and may consume substantial GC CPU.
- If high spikes occur without enough headroom, pacing can still strike despite having no memory leak.

Priority actions: profile allocation hotspots, avoid unnecessary object creation, consider buffer reuse **where safe and worthwhile**, batch/stream payloads, and keep sufficient headroom.

### Scenario B — Moderate allocation, steadily growing live set

An unbounded cache or queue holds references longer than expected:

- Allocation rate may be only moderate.
- Yet the live set keeps rising and free regions shrink.
- Evacuation/cset struggles to reclaim bytes because too many objects remain live.
- Adding GC workers cannot fix a memory leak or unbounded cache.

Priority actions: profile retention (controlled JFR/heap dumps), cap caches/queues, add eviction policies, drop stale references, and apply backpressure. If **live set approaches `-Xmx`**, every collector will struggle.

### Scenario C — Humongous objects and fragmentation

An application frequently allocates large arrays, media buffers, or batch payloads:

- Single allocations may require multiple contiguous regions.
- Space inside the final region can be wasted.
- The free-set may show plenty of total bytes yet lack contiguous regions or eligible regions for that purpose.

Priority actions: inspect object-size histograms, eliminate sudden oversized objects, stream/chunk where business logic permits, and check `humongous`/fragmentation logs. Do not blindly raise `ShenandoahRegionSize` or set options absent in the current JDK.

## 14. How to handle pacing or allocation failures

**Prioritized investigation sequence** before touching advanced flags:

1. **Confirm the exact running JVM**: `java -version`, `-XX:+UseShenandoahGC`, `satb`/generational mode, and `ShenandoahGCHeuristics`.
2. **Inspect GC logs timestamp-aligned with latency spikes**: are there pacing, allocation failures, degenerated, or full GCs?
3. **Measure live set and allocation rate** under production-like load; separate peak from average.
4. **Assess heap headroom**: does `-Xmx` leave space for both concurrent allocations and collector evacuation?
5. **Check CPU quota/saturation**: concurrent collectors need real CPU; CPU throttling stretches GC cycles.
6. **Check fragmentation/humongous allocations**: are large objects retained long or causing allocation failures?
7. **Inspect native/container memory**: does `-Xmx` plus non-heap exceed the container limit?
8. **Reduce allocation/retention in code** where feasible, before raising heap within budget.
9. **Benchmark changing one variable per trial**; record configs, GC logs, p95/p99/p99.9, throughput, and memory footprint.
10. **Keep controlled rollback ready** if heap or collector changes worsen outcomes.

The **required heap reserve cannot be stated as a universal percentage** for all applications. It depends on instantaneous allocation rate, live set, GC cycle duration, spike rate, region utilization, fragmentation, and concurrency.

### Flags you may encounter in Shenandoah documentation

`ShenandoahAllocSpikeFactor`, free-space thresholds, `ShenandoahPacing`, and `ShenandoahEvacReserve` are names seen in Shenandoah documentation or implementation generations. **Copying a list of such flags into startup commands is not recommended**: they can vary in support scope, defaults, experimental/diagnostic status, or even cease to exist in a given version/mode.

Current operational practice is to let **adaptive heuristics** manage coordination first, then inspect flags **published by your target JVM**:

```bash
java -XX:+UseShenandoahGC -XX:+PrintFlagsFinal -version
```

If an advanced tuning knob is genuinely required, consult documentation/source for that exact **JDK build and mode** and verify with `-Xlog:gc*=info`. **Never** pass `-XX:+UnlockExperimentalVMOptions` routinely just to run production Shenandoah; older experimental generational setups are not modern defaults.

## 15. Small experiment to observe the effect of heap headroom

Using `ShenandoahAllocationDemo.java`, run **each in a separate process**:

```bash
# Baseline heap sufficiently wide for the demo
java -XX:+UseShenandoahGC -Xms64m -Xmx256m -cp . ShenandoahAllocationDemo

# Smaller heap configuration increasing reclaim pressure (lab use only)
java -XX:+UseShenandoahGC -Xms32m -Xmx128m -Xlog:gc=info -cp . ShenandoahAllocationDemo

# Larger heap configuration with the same demo payload
java -XX:+UseShenandoahGC -Xms128m -Xmx512m -Xlog:gc=info -cp . ShenandoahAllocationDemo
```

**These commands do not promise identical outputs/GC cycles.** They vary **heap headroom** for the same workload; compare GC logs, cycle counts, pacing, and run time. Do not deliberately shrink `-Xmx` to induce severe memory pressure outside an isolated lab, and never in production.

Confounding factors:

- JIT warm-up/class loading keeps a short program from representing a production benchmark.
- CPU load, NUMA/OS scheduling, and page commits vary.
- GC ergonomics may automatically adjust region sizes/GC timing when `-Xmx` changes.
- Excessive stdout/GC logging can alter throughput.
- Object allocations inside `ArrayList`, the JVM, and libraries are not included in the 204 MiB self-counted payload.

Hence **do not interpret 2–3 short runs as proof that ZGC, Shenandoah, or G1 is better**. Production decisions require repeatable workload benchmarks reporting p99 latency, throughput, CPU, RSS, heap pressure, and meaningful GC statistics.

## 16. Common pitfalls and how to handle them

| Symptom | Potential misinterpretation | What to do |
|---|---|---|
| `-XX:+UseShenandoahGC` fails to start | “Every Java 17/21/25 has it” | Check HotSpot/JDK vendor, OS/architecture, and actual build |
| Log says `Heap Region Size: 256K` | “Every Shenandoah region is 256 KiB” | Check heap size/JDK/mode of the exact process |
| `Mutator Free: 972` | “972 MiB free remaining” | Check units; in the tested build that is **region count** |
| `Collector Reserve: 13312K` | “The app is allowed to use the reserve too” | Reserve is for GC/evacuation; not an app buffer |
| Heap used is low yet pacing occurs | “Collector is definitely broken” | Measure allocation spikes, free-set, GC cycle time, and CPU |
| GC pauses are low yet request p99 is high | “Cannot be GC” | Check pacing/allocation stalls and non-GC bottlenecks |
| Many Full GC/Degenerated GCs | “This is normal for Shenandoah” | Investigate headroom, retention, humongous, CPU quota, and spikes |
| Many 64 KiB objects | “Each object occupies exactly 64 KiB in heap” | Account for object headers/alignment; use JFR/GC logs for real footprint |
| Total allocated 204 MiB, max heap 256 MiB | “End of program must use 204 MiB heap” | Total allocated ≠ live set ≠ final used heap |
| `rateMiBps` differs across two runs | “Code is buggy because number isn't fixed” | Rate is time-based, varying with machine/JIT/GC/load |
| `ShenandoahGCMode=generational` fails on old JDK | “The collector disappeared” | Use modes supported by that JDK; check JEP 521 / JDK 25+ |
| Thinking JDK 26 defaults to generational | Confused with ZGC or newer proposals | Java SE 26 manual documents default `satb` |
| Parser cannot find free/reserve fields | Log schema/tags changed | Inspect version-specific logs/metrics; avoid brittle parsing |
| `-Xmx` equals container memory limit | “Reserve is inside heap so total RAM is safe” | Leave native headroom outside heap and measure RSS |
| `System.gc()` doesn't print expected events | “Shenandoah isn't working” | Check GC startup logs, `VM.flags`, and MXBeans; don't force `System.gc()` |

**One failure symptom is rarely proof of a single root cause.** Allocation failures can stem from retention, allocation speed, fragmentation, CPU quota, policy/mode, or a combination of factors.

## 17. Testing and QA before production deployment

- [ ] Verify JDK/vendor/VM **inside the real container/host**, ensuring `-XX:+UseShenandoahGC` is supported.
- [ ] Explicitly choose the mode; on JDK 26 **`satb` is default**, and generational is an explicit choice on supporting builds.
- [ ] Verify `-XX:ShenandoahGCHeuristics=adaptive` and version-appropriate flags; never copy old experimental flags.
- [ ] Record region size/count from the **GC init log** rather than hard-coding a number.
- [ ] Measure **heap occupancy/live set**, total allocations, and **allocation rate** under peak load.
- [ ] Measure **mutator free**, **collector reserve**, and free-set conditions from the JVM's logs.
- [ ] Search for pacing, allocation failures, and Degenerated/Full GC, correlating timestamps with p99 spikes.
- [ ] Inspect humongous objects/fragmentation when handling many large arrays/buffers.
- [ ] Size `-Xmx` headroom for the collector plus **native/container memory**.
- [ ] Benchmark across multiple concurrency levels and **bursty allocations**, not just steady throughput.
- [ ] Monitor **application latency** percentiles, CPU, throughput, errors, and RSS.
- [ ] Configure proper log rotation/retention without leaving debug/trace GC logging on indefinitely.
- [ ] In unit tests, never assert **fixed** GC cycle counts or pause durations; verify invariants instead of log snapshots.
- [ ] Verify reproducibility of the demo with Java 17+ `javac --release 17`, matching the 6 deterministic stdout lines.
- [ ] Have a rollback plan ready if CPU/RAM usage or latency misses targets.

## 18. Summary: Region + reserve + rate must be viewed together

A **region** is Shenandoah's heap management unit. Regions are selected into a **collection set**, live objects can be **evacuated**, and source region space can then be reclaimed. Because concurrent GC works **in parallel with mutator allocations**, Shenandoah needs **headroom** for both the application and collector reserve.

**Allocation rate** measures how many new object bytes are created per second, **not** how fast the live set grows. When the rate or spikes outrun the time the collector needs to reclaim/evacuate, the application can hit **pacing** and, more severely, **allocation failures / degenerated / full GC**. To resolve this, accurately measure live set, rate, region utilization, reserve, and CPU headroom before tuning flags.

For **JDK 26**, current core commands are:

```bash
java -XX:+UseShenandoahGC -Xms64m -Xmx256m -Xlog:gc*=info:file=shenandoah-gc.log:uptime,level,tags -cp . ShenandoahAllocationDemo
```

On **OpenJDK Zulu 24.0.2**, the lesson's example compiled cleanly with `javac --release 17` and ran successfully with Shenandoah. Lines like `Region Size=256K`, `Collector Reserve=13312K`, and `Pacer` are **helpful observations from the test environment**, not fixed Java parameters. Whenever changing JDK, heap, mode, or OS, re-inspect **GC logs and runtime flags**.

### Official documentation and current sources

- [Oracle Java SE 26 — `java` command: ShenandoahGCMode/Heuristics, UseShenandoahGC, Xlog](https://docs.oracle.com/en/java/javase/26/docs/specs/man/java.html): primary reference confirming `satb`, generational mode, and `adaptive` heuristic in JDK 26.
- [OpenJDK JEP 379 — Shenandoah: A Low-Pause-Time Garbage Collector (Production)](https://openjdk.org/jeps/379): production milestone in JDK 15.
- [OpenJDK JEP 521 — Generational Shenandoah](https://openjdk.org/jeps/521): generational feature promoted to production in JDK 25.
- [OpenJDK Shenandoah — GC project wiki](https://wiki.openjdk.org/display/shenandoah/Main): explains regions, heuristics, pacing, evacuation reserve, and failure modes; **parts of the wiki reflect older implementations**, so verify against the target JDK manual before copying flags.
- [OpenJDK HotSpot — Shenandoah source code (FreeSet)](https://github.com/openjdk/jdk/blob/master/src/hotspot/share/gc/shenandoah/shenandoahFreeSet.cpp): mutator/collector free-set partitioning in modern implementations.
- [Oracle Java SE 26 — `GarbageCollectorMXBean`](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/GarbageCollectorMXBean.html), [`ManagementFactory`](https://docs.oracle.com/en/java/javase/26/docs/api/java.management/java/lang/management/ManagementFactory.html): APIs for observing GC in Java.
