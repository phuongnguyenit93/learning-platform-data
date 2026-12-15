# G1 Region-Based Allocation

## 1. Lesson Objectives

The **Garbage-First Garbage Collector (G1 GC)** organizes the Java heap into many equal-sized **heap regions**, rather than treating Eden, Survivor, and Old as three large, contiguous, fixed physical areas. When the application creates objects, G1 uses suitable regions for allocation; when GC runs, G1 selects groups of regions to reclaim and **copies surviving objects** to destination regions before reusing the source regions.

This lesson focuses on the question **"How does G1 region-based allocation work?"** in the context of **G1 and NUMA**, including:

- What is a heap region? Why is a region different from a Java object or a TLAB?
- How are arrays and ordinary objects allocated in **Eden regions**?
- The role of the **Thread-Local Allocation Buffer (TLAB)**, the fast allocation path, and the allocation path when the TLAB does not have enough space.
- Distinguishing **Free, Eden, Survivor, Old**, and **Humongous regions**.
- What happens to regions when **Young GC** or **Mixed GC** selects them for reclamation?
- Why large objects have a special allocation path and how it relates to the **half-region threshold**?
- How G1 uses regions to improve **NUMA memory locality** management; what hardware/OS conditions does this feature require?
- Reading **Unified GC Logging** to see actual region counts and verifying with a Java 17+ program.

**Versions and currency:** G1 has long been a standard garbage collector and is used in modern JDKs. The **NUMA-aware memory allocation optimization for G1** appeared in **Java 14 (JEP 345)** and remains relevant on supported NUMA systems. The hands-on section uses **Java 17+ and currently supported HotSpot options**; it does not teach legacy logging such as `-XX:+PrintGCDetails` as the primary approach, and does not use legacy/preview features.

## 2. Core Concept: Heap Region

A G1 **heap region** is a **contiguous range in virtual address space** of the heap, with a fixed size within a running JVM. G1 divides the heap into many equal regions and manages their states.

Simplified diagram, **not an actual heap snapshot**:

~~~text
Java heap (virtual address space)
+------+------+------+------+------+------+------+------+
| Eden | Old  | Free | Eden | Surv | Old  | Hum. | Eden |
+------+------+------+------+------+------+------+------+
   R0     R1     R2     R3     R4     R5     R6     R7

R0 ... R7: each region has the same size.
Eden, Survivor, Old are sets of regions by role.
Regions of the same generation do not have to be adjacent.
~~~

Key points:

1. **A region is the unit of memory allocation and reclamation at G1's management level.** One region typically holds **many objects**, not "one object per region."
2. **Region size is chosen at JVM startup** based on configuration and maximum heap, unless explicitly specified with `-XX:G1HeapRegionSize=...`.
3. At any given time, a region may be empty or assigned to the **young/old generation**.
4. **Eden and Survivor are two roles belonging to the young generation**; Old belongs to the old generation; Humongous is dedicated to very large objects and is counted in the old generation.
5. A region can **change roles across GC cycles**, for example from Free to Eden, then reclaimed back to Free and later reassigned under a different role.
6. **Logical partitioning** is different from NUMA physical RAM pages. Knowing a region belongs to Eden does not allow you to deduce which NUMA node every memory page of that region resides on.

### 2.1. Is Region Size Always 1 MB or 32 MB?

**No.** HotSpot uses a heuristic to choose the size based on the heap (targeting around **2,048 regions** when favorable), and **automatically selected defaults** are typically in the MiB range, with a heuristic maximum of 32 MiB in current Oracle documentation. The set of **explicitly configurable** values may be wider depending on the JDK release. Therefore, do not memorize a rigid rule that "G1 can only have 1–32 MB" for all modern Java versions.

Region size can be requested with:

~~~bash
-XX:G1HeapRegionSize=2m
~~~

In a `java` command, this is a **JVM option**, not a standalone command. `2m` corresponds to **2 MiB = 2,097,152 bytes** under HotSpot's standard size interpretation.

- The value must conform to the rules of the JDK in use, typically a **power of 2** within the range supported by the JVM.
- Choosing too small increases the region count and metadata/remembered-set overhead.
- Choosing too large reduces flexibility when selecting regions for GC and **increases the humongous threshold**.
- **Do not tune `G1HeapRegionSize` just because you saw it in a tutorial.** Start with the ergonomic default, measure the real workload, and only then test controlled changes.

To know what region size the JVM **actually** selected, read the `Heap Region Size` line from the GC initialization log rather than inferring it from `-Xmx`.

## 3. Role of Each Region Type

| Region Type | What Does It Hold? | When Is It Used? | How Is It Reused? |
| --- | --- | --- | --- |
| **Free** | Region not currently used to hold live objects under an active role | G1 needs more space | Assigned as Eden, GC target region, Old, or other purposes |
| **Eden** | Most ordinary new objects | Java mutator threads are allocating | Young GC evacuates live objects, then frees the source region |
| **Survivor** | Young generation objects that survived GCs | When Young GC copies surviving objects | Subsequent GCs may copy them to a new Survivor or promote to Old |
| **Old** | Promoted or long-lived objects | When age/heuristics indicate objects belong in old generation | Mixed GC/Full GC and corresponding cleanup mechanisms |
| **Humongous** | Objects **greater than or equal to half a region** in size | Very large object allocation requested | Typically reclaimed via a separate mechanism; not evacuated like ordinary objects |

### 3.1. Eden/Survivor/Old Are Not Three Rigid Address Ranges

Do not picture:

~~~text
[All Eden contiguous][All Survivor contiguous][All Old contiguous]
~~~

That is **not a condition G1 needs to maintain**. Eden, Survivor, and Old are **sets of regions** assigned their respective roles, and can be interleaved with other regions in the heap. This property allows G1 to resize the young generation flexibly by increasing/decreasing the **number of regions** without having to shift the boundary of a contiguous address range.

### 3.2. A Free Region Does Not Mean a Newly Created Java Object Gets an Entire Region to Itself

G1 manages allocation space at the region level, while individual object creation typically happens through a **TLAB** or the corresponding allocation path. One Eden region can hold multiple TLABs belonging to different Java threads as well as objects allocated directly outside a TLAB.

## 4. Allocation Flow of a Small Object

Example:

~~~java
StringBuilder builder = new StringBuilder();
byte[] small = new byte[4096];
~~~

This is **illustrative code placed inside a method**. Assuming typical HotSpot G1, small objects are created in the **young generation/Eden** unless compiler optimizations eliminate the need to allocate them on the heap.

Logical flow:

~~~text
Application: new SomeObject()
       |
       v
JIT / runtime determines whether heap allocation is needed?
       |
       +-- Can eliminate via escape analysis / scalar replacement:
       |      does not necessarily create a physical heap object
       |
       +-- Real allocation needed:
                |
                v
          Space available in thread's TLAB?
                |
       +--------+--------------------------+
       |                                   |
      Yes                                  No
       |                                   |
       v                                   v
 Fast allocation                       Request new TLAB /
 inside TLAB                           allocate outside TLAB
       |                                   |
       +---------------+-------------------+
                       |
                       v
                 Object in Eden
                       |
                       v
              Young GC later selects
              Eden regions to process
~~~

This is a **conceptual diagram**, not an exact bytecode trace for every machine. Actual allocation also depends on the C1/C2 JIT, CPU architecture, object size, heap pressure, and JVM configuration.

### 4.1. What Is a TLAB?

A **Thread-Local Allocation Buffer (TLAB)** is a portion of allocation space reserved for a single thread so it can quickly create small objects with less contention. A TLAB is typically carved out of an **Eden region**; when it runs out of space, the thread needs a new allocation buffer or must take a slower allocation path.

- A TLAB is **not a GC generation**, nor is it a **G1 region**.
- One Eden region can provide space for **multiple TLABs**.
- TLAB sizing and distribution are usually auto-tuned by HotSpot.
- Objects larger than what fits a TLAB may be allocated **outside a TLAB**, but **not every out-of-TLAB object is Humongous**.
- To inspect allocation rates and object creation sites, you can use **JFR allocation events** or suitable GC/JVM profiling; the number of `new` expressions in source code is not the actual allocation count after JIT optimizations.

**Avoid saying:** "each thread is given its own Eden region." More accurately, a thread can have its **own TLAB**, while G1 manages the **Eden regions** that serve as the backing supply for TLABs.

### 4.2. Why Is Allocation in Eden Fast?

On the typical fast path, HotSpot can advance a bump pointer within the remaining free space of the TLAB. Thus, most short-lived objects can be created quickly and later **reclaimed in batches by region** during Young GC instead of freeing each object back to an OS allocator as soon as it loses references.

An object such as `new byte[4096]` **has no standard Java API** to report the specific region containing it. GC logs show region-level statistics; JFR/diagnostics can help observe allocation pressure, but you should not advertise a simple Java method like `getRegion(object)` when none exists.

## 5. When Eden Runs Out of Space: G1 Assigns More Regions and Triggers Young GC

As the application continuously creates small objects:

1. Java threads consume their existing TLABs in Eden.
2. The runtime continues allocating TLABs/out-of-TLAB paths from available Eden space.
3. When needed, G1 **assigns additional Free regions as Eden regions** within the young generation management policy.
4. When a G1-computed threshold is reached, GC can trigger a **Young GC** to reclaim most of Eden and prepare space for the next wave of allocations.

**There is no hard rule** that "filling exactly 1 region" must trigger Young GC. The GC decision involves young-generation targets, free space, object allocation rate, predicted pause cost, and other conditions.

### 5.1. Dynamic Young Generation Sizing

G1 observes pause history and application activity to choose an amount of GC work aligned with the **pause time goal**. The number of Eden regions used between two GCs can vary across cycles.

For example, the flag:

~~~bash
-XX:MaxGCPauseMillis=200
~~~

sets a pause time **goal** for G1 to adjust its heuristics. It is **not a hard time limit** and does not promise every GC will stay under 200 ms. This is an optional configuration parameter that should not be changed without a measured problem.

Similarly, locking the young-generation size with inappropriate options can reduce G1's flexibility. In real operations, generally prefer **G1 defaults**, adjusting only after reading logs and verifying the impact on throughput/latency.

## 6. How Does Young GC Handle Source and Destination Regions?

**Evacuation** is the process by which G1 copies **live objects** from regions in the **Collection Set (CSet)** to destination regions, updates references, and then frees the source regions once successfully moved.

Conceptual diagram:

~~~text
Before Young GC:
  Eden R1:    [live A][garbage][live B][garbage]
  Eden R2:    [garbage][live C][garbage]
  Survivor:   [live D]
  Free:       [                  ] [                ]

After successful Young GC:
  New Survivor: [A][B][C] (objects eligible to stay in young)
  New/existing Old: [D]   (if object met promotion criteria)
  R1, R2 ...:   Free / reusable
~~~

This is only an **illustration**; whether an object goes to Survivor or Old depends on age, tenuring policy, destination space, and heuristics at GC time.

Points to remember:

- G1 **does not delete dead objects one by one** in Eden like C's `free(object)`. It identifies live objects to keep, **copies live objects**, and then reclaims the source region.
- Objects surviving one GC may move to Survivor; objects surviving long enough or meeting GC criteria may be **promoted** to Old.
- Once a source region has been processed successfully, it can return to **Free** for G1 to use in future allocations.
- GC threads can work **in parallel** during stop-the-world pauses to evacuate multiple regions.
- A Java object itself keeps its logical identity under Java semantics; GC is responsible for updating references after physically relocating the object.

### 6.1. The Collection Set Is the Set of Regions **to Reclaim**, Not the Set for New Allocations

In Young GC, the CSet consists of the young regions needing processing and related conditions. When **Mixed GC** occurs, G1 also selects suitable **old regions** to reclaim alongside young regions.

**Do not confuse `Collection Set` with the set of Free regions**: the CSet is the **source** for processing live objects and reclaiming space; Free regions can serve as the **destination** for copied objects and as future allocation supply.

### 6.2. What Does "Garbage-First" Mean?

G1 prioritizes regions estimated to **reclaim the most memory efficiently**, especially in Mixed GC, while balancing the workload against the pause target. An old region containing few live objects can be attractive to collect because the cost of copying surviving objects is lower than for a region nearly full of live objects.

However, **picking the most garbage-dense regions does not mean the entire CSet consists solely of those regions**. G1 must also process young regions, time constraints, inter-region reference connections, and special conditions.

## 7. Remembered Set: Why Can Region Groups Be Reclaimed Incrementally?

When collecting part of the heap, there may be references from **regions outside the CSet** pointing to an object inside the CSet:

~~~text
Old region O1                     Eden region E3 (selected for GC)
+------------------+             +--------------------+
| object A --------+------------>| object B (live)    |
+------------------+             +--------------------+
~~~

If GC only scanned references within E3, it could mistakenly treat B as unused. Therefore, G1 uses **Remembered Sets (RSet)** and write barrier/card tracking mechanisms to approximately track incoming reference locations from outside into regions being collected.

**Relevance to region allocation:**
- G1 can select a **subset of the heap** to reclaim without scanning every object in the old generation on every Young GC.
- RSets carry **memory/CPU overhead**, especially for applications that create many cross-region references.
- Merge Heap Roots / Scan Heap Roots / Object Copy timings can appear in `-Xlog:gc+phases=debug` when analyzing GC costs.

**Do not memorize internal RSet structures from an old JDK as a fixed API**: how G1 groups and manages RSets has been optimized across versions. At the application level, what matters is that **references from outside the CSet are still accounted for when moving objects**.

## 8. Humongous Objects: The **Exception to Eden Allocation**

An object whose **actual size is greater than or equal to half the region size** is treated by G1 as **humongous**. "Object size" here means the **heap size after layout calculation** (header, alignment, array elements, etc.), **not simply the element count** in source code.

Example when `G1HeapRegionSize = 2 MiB`:

~~~text
Region size          = 2,097,152 bytes
Half region          = 1,048,576 bytes
byte[1,200,000]      = object exceeds half a region
=> humongous
~~~

### 8.1. Where Are Humongous Objects Placed?

Unlike most new objects allocated in Eden:
- Humongous objects are allocated **directly in the old generation**.
- Each large object uses a **contiguous sequence of regions in address space**, often called the starting and continuing regions (*StartsHumongous* / *ContinuesHumongous* in VM terminology).
- Unused space in the **last region of the sequence** cannot be used to allocate other objects until the entire humongous allocation is reclaimed.
- G1 **usually does not evacuate humongous objects** via regular copying like small objects; it has its own liveness tracking and reclamation paths. Modern JDKs include **last-resort relocation cases during special Full GCs**, so do not teach the outdated claim "humongous objects can never move."

### 8.2. Example Calculating Required Regions

Suppose a humongous object is **about 5 MiB** and the region size is **2 MiB**:

~~~text
Object size ~5 MiB
Region size 2 MiB
ceil(5 / 2) = 3 regions
Uses ~6 MiB of contiguous region address space
The tail may have ~1 MiB unused
~~~

This is an **illustrative calculation**, because actual object size includes overhead and alignment, which can change the result near boundaries. G1 needs a **contiguous sequence in region address space** for a single humongous allocation.

### 8.3. Why Do Humongous Objects Matter?

- They can increase Old/Humongous region pressure even when many small objects die quickly in Eden.
- Requiring sufficiently large contiguous regions can lead to **fragmentation** and inefficient heap utilization.
- Humongous allocations can trigger an early concurrent mark cycle under certain conditions.
- Certain kinds of humongous objects (such as primitive arrays meeting appropriate conditions) can be **eagerly reclaimed** during GCs; this does not mean all humongous objects are reclaimed as quickly as Eden.
- Changing region size also shifts the humongous threshold, but **increasing region size does not automatically improve overall performance**.

### 8.4. Distinguishing Three Scenarios

| Scenario | Common Allocation Path | Is It Humongous? |
| --- | --- | --- |
| Very small object | TLAB in Eden | No |
| Object larger than TLAB but smaller than humongous threshold | May be allocated outside TLAB in Eden | **Not necessarily** |
| Object with heap size ≥ half a region | Humongous / old generation | **Yes** |

**A common mistake:** "Not inside a TLAB means Humongous." These two boundaries are **different**: TLAB serves per-thread allocation speed, whereas the humongous threshold determines a special allocation path based on region size.

## 9. Region Allocation and NUMA: Two Different Layers

**NUMA (Non-Uniform Memory Access)** is an architecture in which a CPU accesses memory near its own node with different latency/bandwidth than memory on another node. On multi-NUMA-node machines, the placement of **physical memory pages** affects performance.

A G1 region is a **virtual address** range in the Java heap. The CPU/OS manages the mapping of physical pages underneath. Therefore:

- **A region does not equate to a NUMA node.**
- "Eden region" does not mean every page in the region always sits on the node of the thread reading it.
- GC can move objects within the heap, JVM threads can switch CPUs/nodes, and the OS can change memory placement.
- NUMA benefits **depend on the OS, topology, CPU affinity, JVM options, and workload**, and must be measured.

### 9.1. What Did JEP 345 Improve?

**JEP 345: NUMA-Aware Memory Allocation for G1 (Java 14)** extended G1's ability to **prefer distributing Eden regions by NUMA node** on supported systems. When a Java thread requests more Eden allocation space, G1 can try to pick a region near the node associated with the running thread/CPU to increase the likelihood of using local memory.

Conceptual diagram:

~~~text
             NUMA node 0                 NUMA node 1
          CPUs + local RAM            CPUs + local RAM
                |                           |
      Thread A running               Thread B running
                |                           |
       Requests Eden region          Requests Eden region
                |                           |
           G1 prefers                    G1 prefers
          Eden near node 0              Eden near node 1
                |                           |
         Allocates TLAB                 Allocates TLAB
                |                           |
         Small objects                  Small objects

Location preference (best effort), NOT a hard guarantee.
~~~

**Limitations to remember:**
- The initial scope of the enhancement focuses on **Eden / young allocation locality**, and **does not promise that all old, survivor, and humongous objects are always node-local**.
- When a node runs short of free regions, G1 can choose another region to sustain allocation.
- NUMA placement suggested by the JVM still depends on the OS's physical page policies/layout.
- On a machine with **one NUMA node**, these techniques have no clear "local vs remote" gap to optimize.
- Do not enable NUMA settings across the board without knowing that machines actually have multiple nodes and that the workload benefits.

### 9.2. How to Check on Real NUMA Linux

First, inspect the topology (if `numactl` is installed):

~~~bash
numactl --hardware
~~~

Then, in a **HotSpot/JDK environment supporting G1 NUMA** with multiple NUMA nodes, you can run a separate test:

~~~bash
java -XX:+UseG1GC -XX:+UseNUMA -Xlog:gc+heap+numa=debug -Xms2g -Xmx2g -jar app.jar
~~~

This is an **illustrative configuration command for a system that already has `app.jar` and sufficient RAM**, **not a benchmarked demo command**. `-XX:+UseNUMA` may be disabled or provide no benefit depending on the platform and JVM observability; `2g` is just an example heap size, not a universal standard. Specific tags can be checked via `java -Xlog:help` on the running JDK.

**Do not use `-Xlog:gc+numa=debug` blindly:** in tests on OpenJDK 21, the VM reported there is no `gc+numa` tag set and suggested `gc+heap+numa`. Always verify the actual logging syntax of your JDK version.

**Distinguish verification:** The lab in section 10 ran GC logs on a **single-NUMA-node** Linux environment. It **proves G1 region allocation**, **not NUMA performance improvement on a multi-node machine**. To conclude NUMA helps, you must benchmark on a real topology with consistent workload/affinity.

## 10. Java 17+ Hands-On Example: Seeing Eden, Survivor, Old, and Humongous in GC Logs

The program creates many **short-lived small arrays** and several **retained large arrays**. Set a small heap and an explicit region size so G1 gets opportunities to perform Young GCs while some large arrays exceed the humongous threshold.

**File: `G1RegionAllocationDemo.java`**

~~~java
import java.util.ArrayList;
import java.util.List;

public final class G1RegionAllocationDemo {
    public static void main(String[] args) {
        List<byte[]> temporary = new ArrayList<>();
        List<byte[]> large = new ArrayList<>();
        long verifiedBytes = 0;

        for (int round = 0; round < 48; round++) {
            temporary.clear();

            for (int i = 0; i < 160; i++) {
                byte[] block = new byte[32 * 1024];
                block[0] = (byte) round;
                temporary.add(block);
            }

            verifiedBytes += temporary.get(0).length;

            if (round % 8 == 0) {
                large.add(new byte[1_200_000]);
            }
        }

        System.out.println("Small arrays per round: 160");
        System.out.println("Rounds: 48");
        System.out.println("Retained large arrays: " + large.size());
        System.out.println("Verified bytes: " + verifiedBytes);
    }
}
~~~

### 10.1. Workload Explanation

- There are **48 rounds**, each creating **160 arrays of size 32 KiB**.
- `temporary.clear()` at the start of each round drops references held from the previous round, so many old arrays can become garbage.
- A `32 KiB` array is below the humongous threshold when the region size is 2 MiB, so it follows the normal allocation path (TLAB or out-of-TLAB depending on runtime).
- Every 8 rounds, the program retains a `new byte[1_200_000]` array in `large`. There are **6 large arrays** in total, each exceeding **half of a 2 MiB region**, making them humongous candidates.
- `verifiedBytes` adds 32 KiB per round, not total allocated bytes. The result is `48 * 32768 = 1_572_864` bytes.
- The goal is **observing region management and GC**, not production benchmarking or proving NUMA optimization.

### 10.2. Compile and Run

Use **JDK 17 or higher**, which supports HotSpot Unified Logging:

~~~bash
javac -encoding UTF-8 --release 17 G1RegionAllocationDemo.java

java -XX:+UseG1GC -Xms128m -Xmx128m -XX:G1HeapRegionSize=2m -Xlog:gc+init=info,gc+heap=info:file=g1-regions.log:uptime,level,tags G1RegionAllocationDemo
~~~

Option breakdown:

| Option | Role |
| --- | --- |
| `-XX:+UseG1GC` | Explicitly selects G1 (on many modern HotSpot builds G1 is already the default) |
| `-Xms128m -Xmx128m` | Sets initial and maximum heap to 128 MiB for the lab |
| `-XX:G1HeapRegionSize=2m` | Requests a 2 MiB region size |
| `-Xlog:gc+init=info,gc+heap=info:...` | Writes region size and GC region statistics to a file |
| `file=g1-regions.log` | Log file is written in the command's **working directory** |
| `uptime,level,tags` | Prints elapsed time, log level, and tags for easy correlation |

**Safety note:** Setting `-Xmx128m` is only to make GC easy to observe in the lab. Do not copy this tiny heap into production systems. How many GCs a run produces depends on the machine, JIT, OS, and JDK version; do not write tests asserting an exact GC count.

### 10.3. Program Stdout

**Exact stdout verified on OpenJDK 21, compiled with `--release 17`:**

~~~text
Small arrays per round: 160
Rounds: 48
Retained large arrays: 6
Verified bytes: 1572864
~~~

These four lines are computed from program logic. The program printing `6` large arrays **does not directly imply the number of Humongous regions is always 6**, because region counts depend on object size, GC state, and how the JVM manages them.

### 10.4. Finding the Relevant Lines in the Log

On Linux/macOS:

~~~bash
grep -E "Heap Region Size|Eden regions|Survivor regions|Old regions|Humongous regions" g1-regions.log
~~~

On Windows PowerShell:

~~~powershell
Select-String -Path g1-regions.log -Pattern "Heap Region Size|Eden regions|Survivor regions|Old regions|Humongous regions"
~~~

**Observed GC log excerpt**, for illustration only; timestamps and region counts may differ on your machine:

~~~text
[0.009s][info][gc,init] Heap Region Size: 2M
[0.054s][info][gc,heap] GC(0) Eden regions: 6->0(37)
[0.054s][info][gc,heap] GC(0) Survivor regions: 0->1(1)
[0.054s][info][gc,heap] GC(0) Old regions: 1->1
[0.054s][info][gc,heap] GC(0) Humongous regions: 1->1
[0.170s][info][gc,heap] GC(1) Eden regions: 37->0(36)
[0.170s][info][gc,heap] GC(1) Survivor regions: 1->2(5)
[0.170s][info][gc,heap] GC(1) Old regions: 1->1
[0.170s][info][gc,heap] GC(1) Humongous regions: 2->2
~~~

### 10.5. How to Read Each Line

**`Heap Region Size: 2M`**

- Confirms the requested region size was applied by the VM.
- From this, you can deduce the humongous object threshold is **roughly ≥ 1 MiB** for the test program.
- Do not rely solely on `byte[]` element count to determine the exact byte threshold, because object headers and alignment also apply.

**`Eden regions: 6->0(37)`**

- Before the pause, there were **6 Eden regions** in this statistic.
- After evacuation of that pause, **0 Eden regions** remained at log time.
- The number in parentheses **(37)** indicates **young/eden target sizing for the next cycle**, not "37 objects allocated," "37 regions just reclaimed," or "37 regions remaining free."
- The Eden region count can change across GCs according to heuristics.

**`Survivor regions: 0->1(1)`**

- Surviving objects were moved to Survivor as of the post-GC state (in the observed run).
- Not all surviving objects stay in Survivor forever; some may be promoted to Old.

**`Old regions: 1->1`**

- During that pause, the number of old regions did not change.
- This **does not prove** the old generation is completely inactive; it only states the region count of this type remained unchanged in the measurement.

**`Humongous regions: 1->1`**, then `2->2`

- The JVM is using Humongous regions for large objects.
- This is a **region count**, not a guarantee of the **number of Java objects**.
- If a single object spans multiple regions, even one object can raise this number by multiple units.
- How many regions are reclaimed or retained depends on liveness, GC timing, size, and heuristics.

### 10.6. JFR Can Be Used to Supplement

In real systems, after seeing humongous allocations or allocation pressure in GC logs, you can use **Java Flight Recorder (JFR)** to find allocation sites/stack samples, allocations by class/thread, and notable GC pauses. JFR allocation events are typically **sampled/threshold-based**, meaning they do not record every single `new` allocation.

Different tools answer different questions:
- **GC log**: heap region counts, GC phases, and post-pause changes.
- **JFR**: allocation sites, GC pauses, and JVM behavior from a profiler perspective.
- **Application metrics**: RPS, latency, error rate, peak traffic, and business outcomes.

Do not conclude "increasing Humongous regions definitely means a memory leak" without knowing whether the objects are still live, cache sizes, batch sizes, and how long they are retained.

## 11. Trying a Different Region Size and Interpreting Properly

Extended exercise: keeping the source unchanged, try a 4 MiB region size on the same machine:

~~~bash
java -XX:+UseG1GC -Xms128m -Xmx128m -XX:G1HeapRegionSize=4m -Xlog:gc+init=info,gc+heap=info:file=g1-regions-4m.log:uptime,level,tags G1RegionAllocationDemo
~~~

Then:
- Region size is **4 MiB**.
- The humongous threshold is approximately **2 MiB**, higher than each `1_200_000`-byte array.
- Therefore, the large arrays in this demo are **no longer classified as humongous by size alone**; they are handled via the normal object path (possibly outside TLAB).
- The total number of regions in the 128 MiB heap decreases compared to the 2 MiB choice.

This is a **prediction from G1 rules**, not a promise that the entire GC log will be "better" or "faster" with 4 MiB. You must run and compare under the same workload, take multiple samples, and verify actual performance.

### 11.1. Why Tuning Region Size Has Two-Sided Effects

| Smaller Region Size | Larger Region Size |
| --- | --- |
| May increase flexibility in selecting regions to reclaim | May reduce region count / management metadata |
| Lower humongous threshold | Higher humongous threshold |
| Some medium-sized objects become humongous | Some previously humongous objects may no longer be |
| May increase per-region overhead | May increase the granularity of a reclamation/memory decision |
| Does not automatically guarantee shorter pauses | Does not automatically guarantee higher throughput |

Thus, to optimize, measure **p95/p99 latency, pause distribution, throughput, allocation rate, humongous allocation count, GC CPU, and memory usage**. A larger region size may reduce humongous allocations while increasing costs elsewhere.

## 12. Relationship Between Region Allocation and GC Metrics

| Observation in Logs/Metrics | What It May Suggest | What It Is Not Enough to Conclude |
| --- | --- | --- |
| Eden regions grow quickly between pauses | High allocation rate or adaptive young sizing | Definitely a memory leak |
| Larger Survivor regions after GC | Many objects survived Young GC | Objects will live forever |
| Old regions grow steadily over time | Promotion or Old/humongous allocations and heap pressure | 100% caused by an object leak |
| Many Humongous regions | Very large objects or many objects exceeding threshold | Definitely need to increase `G1HeapRegionSize` |
| Frequent Young GC pauses | Fast young generation turnover, allocation pressure | Every request suffers long pauses |
| Mixed GC appears | G1 is also reclaiming selected old regions | All of Old is scanned/compacted every time |
| Evacuation Failure appears | Failed to move all objects from CSet due to lack of space/pinning and related conditions | Java heap has 0 bytes free |
| Full GC occurs | An expensive fallback path when normal conditions are insufficient | Simply adding TLABs will fix it |
| Differing NUMA local/remote metrics | Possible placement/CPU affinity effects | Definitely a G1 bug if remote accesses exist |

### 12.1. What Does Evacuation Failure Mean?

Normally G1 needs **to-space** to copy live objects out of source regions. If there is not enough space (or in situations where objects are pinned), evacuation can partially fail. G1 has handling/retry mechanisms and may eventually need a Full GC if pressure is very high.

On modern JDKs, also note that **pinning and humongous handling** have evolved over time. Do not teach absolute claims based on older HotSpot releases such as "G1 can never reclaim a region with pinned objects under any circumstances" or "humongous objects never move."

### 12.2. When Should You Also Check Heap Sizing?

If an application has high throughput but the heap is constrained too tightly, it may constantly trigger Young GCs and promote many objects. However, **increasing `-Xmx` also has costs** and is no substitute for fixing designs that create too many objects. Look at all of:
- Live-set after GC.
- Allocation rate and promotion rate.
- Pause target, actual pauses, and GC CPU.
- Container memory limit / RSS, not just Java heap.
- Native/direct memory activity outside the Java heap if the application uses it.

## 13. How to Think About NUMA Locality When Benchmarking

This lesson does not recommend enabling `UseNUMA` by default everywhere. A credible benchmark should:

1. **Verify multiple NUMA nodes exist** and CPU/node topology is suitable.
2. Verify the JVM/OS supports **G1 NUMA-aware allocation** in the actual configuration.
3. Keep JDK version, G1, heap, workload, GC configuration, and warm-up consistent.
4. Set identical CPU affinity/thread placement if needed to reduce noise.
5. Run multiple trials of **baseline** and **candidate**, not just once.
6. Read throughput, p95/p99 latency, GC pauses, CPU utilization, memory bandwidth, and node locality data if available.
7. Check whether load on individual nodes or remote memory accesses changed adversely.
8. Only conclude there is a benefit when results are **consistently repeatable** and align with application goals.

**Note:** Running tests on a machine with only NUMA node 0 **cannot measure locality improvements between two nodes**. Enabling `-XX:+UseNUMA` while seeing no NUMA events in logs does not mean all objects are local; check support and topology.

## 14. Common Mistakes and How to Fix Them

### Mistake 1 — "One region holds one object"

**Wrong:** a region is G1's management unit; small objects can share a TLAB/Eden region. One humongous object can also span **multiple regions**.

**Fix:** distinguish three levels: **object → TLAB/allocation path → G1 region**.

### Mistake 2 — "Eden is a single contiguous memory range"

**Wrong:** in G1, Eden is a **set of regions**, often non-contiguous.

**Fix:** when reading `Eden regions: N->M`, think of the **number of regions serving the Eden role**, not a single boundary between Eden and Old.

### Mistake 3 — "New objects are always in Eden"

**Wrong if taken as an absolute:** humongous objects are allocated **directly in the old generation**. Additionally, the JIT can eliminate heap allocation for non-escaping objects.

**Fix:** say that **most ordinary objects requiring heap allocation** are allocated in Eden, except humongous objects and special optimizations/paths.

### Mistake 4 — "TLAB and region are the same thing"

**Wrong:** a TLAB is a thread-local allocation buffer, usually carved from Eden regions.

**Fix:** read documentation on `UseTLAB` and GC TLAB diagnostics; do not equate one TLAB with one Eden region.

### Mistake 5 — "Out-of-TLAB means humongous"

**Wrong:** an object can be too large for a TLAB yet **smaller than half a region** and still be allocated via the normal path.

**Fix:** check **two distinct thresholds**: TLAB-size policy and the humongous half-region rule.

### Mistake 6 — "Humongous objects are allocated in Eden and promoted like small objects"

**Wrong:** humongous objects have a **direct old/humongous allocation path**.

**Fix:** inspect `Humongous regions` in GC logs; consider large-array characteristics and data layout.

### Mistake 7 — "Humongous objects never move on any JDK"

**Inaccurate for modern HotSpot:** there are **last-resort Full GC** scenarios involving moving humongous objects.

**Fix:** understand the general rule (not evacuated like small objects) and current exceptions, avoiding absolute statements based on historical docs.

### Mistake 8 — "Being chosen for the CSet means the region is freed immediately"

**Wrong:** live objects must be processed, copied, and have their references updated before the source region can be reused.

**Fix:** distinguish **CSet source regions** from **destination/to-space regions** and evacuation failure cases.

### Mistake 9 — "G1 always meets the pause target"

**Wrong:** `MaxGCPauseMillis` is a **soft goal**, dependent on workload and memory pressure.

**Fix:** measure actual pause distribution; consider concurrency, heap size, RSets, humongous objects, and workload.

### Mistake 10 — "Enabling NUMA puts every object on the local node"

**Wrong:** G1 NUMA-aware allocation is a placement-preferring optimization when supported; thread migration, memory pressure, and the OS can affect placement.

**Fix:** measure on a real NUMA machine rather than guessing from a single JVM option.

### Mistake 11 — "JVM logging shows the exact location of every Java object"

**Wrong:** `gc+heap` provides region-level statistics, not a simple public object → region map.

**Fix:** combine GC logs with JFR/heap profiling when needed, without leaking production data in dumps.

### Mistake 12 — "Having 6 humongous arrays means there are definitely 6 Humongous regions"

**Wrong:** region count depends on size and liveness; a single object can occupy multiple regions.

**Fix:** read the log numbers separately and estimate via **object heap size / region size** if predicting region counts.

## 15. Exercises and Answers

### Exercise 1 — Region Classification

You have regions `R0=Eden`, `R1=Old`, `R2=Free`, `R3=Survivor`. A thread creates many small objects and needs more Eden space.

**Question:** What can G1 use `R2` for?

**Answer:** G1 can **assign Free region R2 as Eden** to provide more allocation space, depending on policy and available space. Do not think of a thread creating one object and taking all of R2; R2 can hold many objects/TLABs.

### Exercise 2 — Calculating the Humongous Threshold

If the region size is **4 MiB**, is an object with a heap size of **3 MiB** humongous?

**Answer:** **Yes**, because half a region is **2 MiB** and `3 MiB ≥ 2 MiB`. The object is handled via the humongous/old path rather than normal allocation in Eden.

### Exercise 3 — Predicting Region Count

An object has a heap size of **9 MiB**, and the region size is **4 MiB**. At least how many contiguous regions are needed?

**Answer:** `ceil(9/4) = 3` regions, totaling 12 MiB of region capacity; the remainder of the region chain may remain wasted until the object is reclaimed.

### Exercise 4 — Explaining Eden Logs

~~~text
Eden regions: 10->0(22)
~~~

**Question:** Were 22 objects just created?

**Answer:** **No**. This line reports the **Eden region count**: 10 before GC, 0 after GC, and 22 in parentheses relates to the young/eden target/configuration for the next phase, not an object count.

### Exercise 5 — What Benefit Does a TLAB Provide?

**Question:** Why doesn't G1/HotSpot need a global lock for every small object creation?

**Answer:** Java threads typically allocate quickly in their **own TLAB**, reducing contention on the common allocation path. When a TLAB runs out of space, the runtime requests another allocation buffer or uses the appropriate fallback path.

### Exercise 6 — Why Doesn't Mixed GC Only Collect Eden?

**Answer:** Mixed GC still processes the young generation while also selecting suitable **old regions** based on liveness data and predicted efficiency. This allows G1 to reclaim Old incrementally rather than cleaning the entire old generation every time.

### Exercise 7 — Distinguishing NUMA Improvements from Region Size Changes

You benchmark on a server with **only one NUMA node**, enable `UseNUMA`, and see a 1% throughput difference.

**Question:** Can you conclude G1 optimized remote memory latency via NUMA?

**Answer:** **No**. A single node has no remote node distinction to test. You need to investigate benchmark noise, JIT, load, and GC/heap settings; testing on an appropriate multi-node topology is required to establish NUMA-local placement effects.

### Exercise 8 — Designing a Region Size Experiment

A program creates many `byte[1_200_000]`; with a 2 MiB region size there are Humongous regions, while at 4 MiB they no longer exceed the threshold.

**Question:** Should you conclude the application is definitely faster with 4 MiB?

**Answer:** **No**. Reducing humongous allocations can help, but a larger region size also affects reclamation granularity/cost, region count, and memory waste. You must measure throughput/latency/pauses on a real workload before choosing.

## 16. G1 Allocation Investigation Checklist

- [ ] Verified that the JVM actually uses **G1** (not inferred from defaults of another environment).
- [ ] Checked actual **Heap Region Size** in the `gc+init` log.
- [ ] Collected **Eden/Survivor/Old/Humongous** region counts across several GCs.
- [ ] Distinguished **region counts** from **Java object counts**.
- [ ] Understood that allocation mostly goes through **Eden/TLAB**, while oversized objects use the humongous path.
- [ ] Checked actual pause targets without treating them as hard guarantees.
- [ ] Inspected allocation rate, survivor occupancy, promotion, and old live-set.
- [ ] Distinguished Young GC, Mixed GC, Full GC, and evacuation failure.
- [ ] Did not tune `G1HeapRegionSize` or `-Xmx` based on a single log alone.
- [ ] For NUMA, checked **OS, CPU topology, JDK support, and affinity**.
- [ ] Compared NUMA performance only with sufficient baseline/candidate samples on the same workload.
- [ ] For root cause analysis, combined GC logs with **JFR and application metrics**, not just region counts.

## 17. Key Takeaways

- G1 divides the Java heap into **equal-sized regions**; the Eden, Survivor, and Old sets are **not required to be contiguous** in heap addresses.
- Most new objects requiring heap allocation are created in **Eden**, typically via a **TLAB** for fast thread-local allocation.
- When more Eden is needed, G1 can assign Free regions to the young generation; management is based on **region counts** and **pause-time heuristics**.
- When Young GC or Mixed GC occurs, G1 **evacuates live objects**, updates references (assisted by RSets), and frees the **source regions**.
- Objects with a heap size **≥ half a region** are treated as **humongous** and allocated directly in old/humongous regions, potentially spanning multiple contiguous regions.
- **The TLAB threshold and the humongous threshold are two different concepts**. Not every object allocated outside a TLAB is humongous.
- **JEP 345 (Java 14)** added NUMA-aware selection of **Eden regions** on supported systems, though placement is only a preference, not an absolute guarantee for individual objects.
- You can observe behavior using **`-Xlog:gc+init=info,gc+heap=info`**, reading `Eden regions`, `Survivor regions`, `Old regions`, `Humongous regions`, and applying real measurements before tuning.

**Official, currently applicable sources:**
- [Oracle JDK 25 — Garbage-First (G1) Garbage Collector](https://docs.oracle.com/en/java/javase/25/gctuning/garbage-first-g1-garbage-collector1.html): heap layout, region allocation, collection set, humongous objects, ergonomic sizing.
- [Oracle JDK 21 — Garbage-First (G1) Garbage Collector](https://docs.oracle.com/en/java/javase/21/gctuning/garbage-first-g1-garbage-collector1.html): region definitions, Young/Mixed GC, and terminology.
- [Oracle JDK 24 — Troubleshoot Performance Issues Using Flight Recorder](https://docs.oracle.com/en/java/javase/24/troubleshoot/troubleshoot-performance-issues-using-jfr.html): TLAB, object allocation, and observation with JFR.
- [JEP 345 — NUMA-Aware Memory Allocation for G1](https://openjdk.org/jeps/345): NUMA-aware allocation mechanism for G1 since Java 14.
- [Oracle Java 14 Release Notes](https://www.oracle.com/java/technologies/javase/14-relnote-issues.html): describes `-XX:+UseNUMA` usage and Eden/Old/Humongous boundaries.
- [OpenJDK JEP 423 — Region Pinning for G1](https://openjdk.org/jeps/423): pinning improvements for G1 in modern JDKs.
- [Oracle JDK 21 — `java` launcher options](https://docs.oracle.com/en/java/javase/21/docs/specs/man/java.html): JVM flags and Unified GC Logging.